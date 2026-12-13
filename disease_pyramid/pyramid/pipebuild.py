"""管线 v2：原始记录 → 名录（资产与别名）→ 条目（资产 × 适应证，带阶段时间线）→ 变化 → 评估。

- 原始记录：research/pipeline/<公司>/<系列>_<日期>.json，每份公司披露文件一份（采集程序或 pipeline-record 写），只增不改。
- 规则：config/pipeline_rules.json（名字和适应证的规范化、来源系列的性质、去重阈值）；人工裁定：ruling 实体，优先于规则。
- build()：按日期顺序读全部原始记录，确定性地算出 asset / pipe / pipechange；规则或裁定改了就整体重算。
- review()：列出需要人确认的冲突（别名冲突、疑似同一资产、疑似重复适应证、阶段倒退、未再列出、来源打架、读取质量）。
"""
import glob
import hashlib
import json
import os
import re
from collections import Counter, defaultdict

from .indications import Resolver, low, norm, slug
from .pipeline import EVENTS, PHASE_ORDER, area_of, mod_of, phase_of

RESEARCH = os.path.join('research', 'pipeline')
STATUS_ZH = {'active': '在研', 'approved': '已上市', 'unlisted': '未再列出', 'stopped': '已终止'}
TYPE_ZH = {'alias-conflict': '别名冲突', 'same-asset?': '疑似同一资产', 'dup-indication?': '疑似重复适应证', 'regression': '阶段倒退',
           'unlisted': '未再列出', 'source-conflict': '来源说法不一', 'quality': '读取质量'}


def _rank(p):
    return PHASE_ORDER.index(p) if p in PHASE_ORDER else -1


def load_rules(root):
    with open(os.path.join(root, 'config', 'pipeline_rules.json'), encoding='utf-8') as f:
        return json.load(f)


# ---------------------------------------------------------------- 原始记录
def series_kind(series, rules):
    sk = rules['series_kind']
    if series in sk.get('series', {}):
        return sk['series'][series]
    suf = series.split(':', 1)[-1]
    return sk['suffix'].get(suf, 'update')


_NOTE = re.compile(r'(地区|试验|原文阶段)：([^；]+)')


def _row(r):
    """v1（导入表格式）和 v2（原始字段）两种原始记录统一成一种。"""
    g = lambda k: norm(r.get(k)) or ''
    out = {'asset': g('asset'), 'code': g('code'), 'inn': g('inn'), 'brand': g('brand'), 'ind': g('indication'), 'ph_raw': g('phase_raw') or g('phase'),
           'region': g('region'), 'mech': g('mechanism'), 'partner': g('partner'), 'trial': g('trial'), 'quote': g('quote'),
           'event': low(g('event')), 'note': g('note'), 'stopped': low(g('status')) in ('removed', 'discontinued', 'stopped', 'terminated', 'stop')}
    for k, v in _NOTE.findall(out['note']):
        if k == '地区' and not out['region']:
            out['region'] = v.strip()
        elif k == '试验' and not out['trial']:
            out['trial'] = v.strip()
        elif k == '原文阶段':
            out['ph_raw'] = v.strip()
    out['ph'] = phase_of(g('phase')) or phase_of(out['ph_raw'])
    if out['event']:
        out['note'] = re.sub(r'；?(地区|试验|原文阶段)：[^；]+', '', out['note']).strip('；')
    return out


def load_docs(root, rules):
    docs = []
    for path in sorted(glob.glob(os.path.join(root, RESEARCH, '*', '*.json'))):
        if os.path.basename(path).startswith('_'):
            continue
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
        co = os.path.basename(os.path.dirname(path))
        series = d.get('series') or '%s:%s' % (co, os.path.basename(path).rsplit('_', 1)[0])
        src = d.get('source') or {}
        kind = d.get('kind') or series_kind(series, rules)
        rows = [_row(r) for r in d.get('rows') or []]
        docs.append({'path': os.path.relpath(path, root), 'co': co, 'series': series, 'kind': kind, 'date': src.get('date') or '',
                     'src': {k: src.get(k, '') for k in ('url', 'title', 'date', 'kind')}, 'rows': rows,
                     'dropped': d.get('dropped') or {}, 'scope': d.get('scope')})
    pri = rules['priority']
    docs.sort(key=lambda d: (d['date'], pri.get(d['kind'], 9), d['series']))
    return docs


# ---------------------------------------------------------------- 名字
# 商标、脚注符号。PDF 抽文字时 ® 常变成 ª（BMS 季报的“OPDIVOª”“milvexianª”），脚注写成 ^；
# ™ 有时直接连在商品名后面写成“TM”（“AugtyroTM”“KisunlaTM”），只认“小写字母 + TM”结尾，不碰全大写的代号。
_TM = re.compile(r'[®™©*†‡§ªº^]')
_TM_TXT = re.compile(r'(?<=[a-z])TM\b')
_FOOT = re.compile(r'(?:\s*\((?:\d{1,2}|[a-z])\))+$')
_CODE = re.compile(r'^[a-z]{1,6}\d{2,}[a-z]?$')
_TRIAL = re.compile(r'^(?:[A-Z]{5,}|e?[A-Z][A-Za-z]*-[A-Za-z0-9-]+|[A-Z]{3,}[a-z]+|[A-Z][a-z]+[A-Z0-9][A-Za-z0-9-]*)$')
_CODE_RAW = re.compile(r'^[A-Z]{1,6}-?\d{2,}[A-Z]?$')


def clean_name(s):
    s = _TM_TXT.sub('', _TM.sub('', norm(s) or ''))
    if s.count('(') > s.count(')'):                       # 原文换行截断的“OpdualagTM (nivolumab”：括号里没抄全（原文是“nivolumab and relatlimab”），
        s = re.sub(r'\s*\([^()]*$', '', s)                 # 不当别名，去掉，免得把组合药并进单药
    s = _FOOT.sub('', s).strip()
    s = re.sub(r'^(?:a|an|the)\s+', '', s, flags=re.I)
    return re.sub(r'\s+', ' ', s).strip(' ,;')


def name_key(s):
    t = low(clean_name(s))
    t = re.sub(r'\b([a-z]{1,6})[\s-]+(\d{2,}[a-z]?)\b', r'\1\2', t)            # LY-3437943 / MK 1022 → ly3437943 / mk1022
    t = re.sub(r'^([a-z]{5,}(?: [a-z]+)?)-[a-z]{4}$', r'\1', t)                  # 生物制品的四字母后缀：efsitora alfa-gobe → efsitora alfa
    return re.sub(r'\s+', ' ', t).strip()


def is_inn(nk, rules):
    if not nk or _CODE.match(nk) or not re.match(r'^[a-z][a-z\- ]+$', nk):
        return False
    ws = nk.split()
    return any(w.endswith(tuple(rules['inn_stems'])) for w in ws) or ws[0] == 'insulin' or (len(ws) == 2 and ws[1] in ('alfa', 'beta', 'pegol', 'vedotin'))


def name_type(raw, rules):
    nk = name_key(raw)
    if _CODE.match(nk.replace(' ', '')) and re.search(r'\d', nk):
        return 'code'
    if is_inn(nk, rules):
        return 'inn'
    if re.match(r'^[A-Z][a-z]', clean_name(raw)) and ' ' not in clean_name(raw):
        return 'brand'
    return 'other'


def _short_of(x, y):
    """“arlo-cel”是“arlocabtagene autoleucel”的简称，“dato-dxd”是“datopotamab deruxtecan”的简称。"""
    m = re.match(r'^([a-z]{3,6})-([a-z]{2,5})$', x)
    if not m or not y.startswith(m.group(1)):
        return False
    return y.endswith(m.group(2)) or any(w.startswith(m.group(2)[0]) for w in y.split()[1:])


def _strip_trial(s):
    s = re.sub(r'\s+[A-Z]{4,}(?:-[A-Za-z]+)?\s+\d{1,2}$', '', s)            # “tozorakimab FRONTIER 3”
    toks = s.split(' ')
    while len(toks) > 1 and toks[-2] not in ('+', '/', 'and', 'with') and _TRIAL.match(toks[-1]) and not _CODE_RAW.match(toks[-1]):
        toks.pop()
    return ' '.join(toks)


def split_asset(raw, rules):
    """资产原文 → (主药的各个名字, 组合用药)。
    “Tirzepatide (Mounjaro, Zepbound)”→ 三个名字；“Imfinzi + Imjudo”→ 主药 Imfinzi、组合 Imjudo；
    “Breztri/Trixeo”→ 两个商品名；“baxdrostat/dapagliflozin”（两个通用名）→ 复方，一个名字。"""
    stop = set(rules['name_stop'])
    s = clean_name(raw)
    parts = [p for p in re.split(r'\s*(?:\+/-|\+|±|\bplus\b|\bin combination with\b|\bcombined with\b|\bwith\b|\band\b)\s*', s, flags=re.I) if p.strip()]
    if not parts:
        return [], []
    lead, combos = parts[0].strip(), [clean_name(p) for p in parts[1:]]
    words = lead.split()
    while len(words) > 1 and low(words[-1]) in stop:
        words.pop()
    lead = _strip_trial(' '.join(words))
    inner = re.findall(r'[(（]([^()（）]*)[)）]', lead)
    base = re.sub(r'\s*[(（][^()（）]*[)）]', '', lead).strip()
    names = [base or lead] + [x.strip() for g in inner for x in re.split(r'[,;，；]', g) if x.strip()]
    out = []
    for n in names:
        if '/' in n:
            ps = [p.strip() for p in n.split('/') if p.strip()]
            out += [n] if all(is_inn(name_key(p), rules) for p in ps) else ps
        else:
            out.append(n)
    keep = []
    for n in out:
        nk = name_key(n)
        if len(nk) >= 2 and nk not in stop and not re.match(r'^(?:a|an|the|and|or|of|with)$', nk):
            keep.append(clean_name(n))
    combos = [c for c in combos if name_key(c) not in stop and len(name_key(c)) >= 2]
    return list(dict.fromkeys(keep)), combos


def row_names(row, rules):
    names, combos = split_asset(row['asset'], rules) if row['asset'] else ([], [])
    for k in ('inn', 'code', 'brand'):
        if row.get(k):
            n2, _ = split_asset(row[k], rules)
            names += n2
    return list(dict.fromkeys(names)), combos


class _UF:
    def __init__(self):
        self.p = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def members(self):
        out = defaultdict(list)
        for x in list(self.p):
            out[self.find(x)].append(x)
        return out


# ---------------------------------------------------------------- 适应证
def _compile(rules):
    if '_c' in rules:
        return rules['_c']
    fac = rules['facets']
    c = {'generic': [re.compile(x, re.I) for x in rules.get('asset_generic', {}).get('patterns', [])],
         'junk': [re.compile(x, re.I) for x in rules.get('ind_junk', {}).get('patterns', [])],
         'facets': [(g, lab, re.compile(rx, re.I)) for g in ('line', 'setting', 'marker', 'population') for lab, rx in fac[g]],
         'filler': [re.compile(r'\b' + f + r'\b' if re.match(r'\w', f) else f, re.I) for f in rules['ind_filler']],
         'abbrev': [(re.compile(r'(?<![\w-])' + re.escape(k) + r'(?![\w-])', re.I), v) for k, v in sorted(rules['abbrev'].items(), key=lambda kv: -len(kv[0]))],
         # 全称 → 缩写（金字塔里有的病只登记了缩写，比如 copd）
         'rev': {re.sub(r'\s+disease$', '', low(v)).strip(): k for k, v in rules['abbrev'].items()},
         'mods': set(rules.get('ind_modifiers', {}).get('words', []))}
    rules['_c'] = c
    return c


def split_ind(raw):
    """“Obesity, osteoarthritis, OSA”→ 三个适应证；“HR+, HER2- breast cancer”不拆（逗号分开的是标志物）。"""
    parts = [p.strip() for p in re.split(r'\s*[;；]\s*|\s*,\s*(?![^()]*\))', raw or '') if p.strip()]
    if len(parts) < 2:
        return [raw]
    if any(re.search(r'\b(?:oral|injectable|inhibitor|agonist|antagonist|antibody|therapy|vaccine|designed|targeting|formulation|subcutaneous|intravenous)\b', p, re.I) for p in parts):
        return [raw]                          # 逗号分开的是药物描述（“oral, Type II JAK2 inhibitor for …”），不是几个适应证
    for p in parts:
        core = re.sub(r'\b(?:hr|her2|er|pr|pd-l1|egfr|alk|kras|brca)\s*[+-]?(?:positive|negative|low)?', '', p, flags=re.I)
        if len(re.sub(r'[^a-zA-Z一-鿿]', '', core)) < 3:
            return [raw]
    return parts


def ind_key(text, R, rules):
    """适应证原文 → (规范键, 疾病 id, 限定词, 核心词)。"""
    c = _compile(rules)
    t = ' ' + low(_TM.sub('', text or '')) + ' '
    t = _FOOT.sub('', t.strip()) + ' '
    for a, b in rules.get('spelling', {}).get('map', []):
        t = t.replace(a, b)                                                 # 英式拼写 → 美式（haemoglobinuria）
    t = re.sub(r"[\u2018\u2019']s\b", 's', t)                          # alzheimer's → alzheimers
    t = re.sub(r'[\u2010-\u2015]', '-', t)
    t = re.sub(r'\(\s*["“”]?([^()]{1,12}?)["“”]?\s*\)', lambda m: ' ' if m.group(1).strip() in rules['abbrev'] or re.match(r'^[a-z]{2,6}$', m.group(1).strip()) and m.group(1).strip() not in ('maintenance', 'adjuvant') else ' ' + m.group(1) + ' ', t)   # “Obstructive Sleep Apnea (OSA)”“Venous thromboembolism ("VTE")”
    t = re.sub(r'\((?:u\.?s\.?|eu|japan|jp|china|cn|global|ex-u\.?s\.?)(?:\s*(?:and|,|/)\s*(?:u\.?s\.?|eu|japan|jp|china|cn))*\)', ' ', t)   # 地区括号：“FOP (U.S. and EU)”
    for rx, v in c['abbrev']:
        t = rx.sub(' ' + v + ' ', t)
    facets = set()
    for g, lab, rx in c['facets']:
        if rx.search(t):
            facets.add(lab)
            t = rx.sub(' ', t)
    for rx in c['filler']:
        t = rx.sub(' ', t)
    core = re.sub(r'[()\[\],;:]', ' ', t)
    core = re.sub(r'\b(?:or|and|the|of|in|with|who|are|is|not|candidates|for|a|an|to|adult|adults|patients?|people|disease|mutant|mutated|mutation|'
                  r'positive|negative|expressing|overexpressing|amplified|positive)\b', ' ', core)
    core = re.sub(r'\b(?:hr|her2|er|pr)\s*[+-]', ' ', core)
    core = re.sub(r'(?<![\w.])\d{1,2}(?:st|nd|rd|th)\b-?|(?<![\w.])\d{1,2}-(?=\s|$)|(?<=\s)-(?=\s)', ' ', core)   # 线数拆剩下的“2nd-”“2-”（“type 2 diabetes”不动）
    core = re.sub(r'\s+', ' ', core).strip(' -')
    words = core.split()
    while len(words) > 1 and words[0] in c['mods']:
        words.pop(0)
    bare = ' '.join(words)
    dis = None
    for cand in (core, core + ' disease', re.sub(r's$', '', core), re.sub(r's\b', '', core) + ' disease', c['rev'].get(core),
                 bare, bare + ' disease', c['rev'].get(bare), low(text)):
        if cand:
            dis = R.disease(cand)[0]
            if dis:
                break
    base = dis or ('x:' + (slug(core)[:48] or slug(text)[:48]))
    return base + ('|' + ','.join(sorted(facets)) if facets else ''), dis, facets, core


def _tokens(s):
    return {w for w in re.findall(r'[a-z0-9一-鿿]+', s or '') if len(w) > 1 or w.isdigit()}


# ---------------------------------------------------------------- 归并
def _continue_rewordings(d, items, seen, changes, same_ind, rules):
    """同一系列的新一份清单里，一条老适应证不见了、同一资产下又冒出一条写法相近的新适应证（同一疾病、限定词只差“晚期”，
    或核心词很像）：当成换了写法，接着老条目往下记，不算“新增 + 未再列出”。一对一，取最像的。"""
    loose = set(rules.get('reword', {}).get('loose_facets', ['advanced']))
    gone = [it for it in items.values() if it['co'] == d['co'] and d['series'] in it['_ser'] and it['id'] not in seen
            and it['status'] in ('active', 'approved') and it['last'] < d['date']]
    fresh = [it for it in items.values() if it['co'] == d['co'] and it['id'] in seen and len(it['hist']) == 1
             and it['hist'][0][0] == d['date'] and it['hist'][0][2] == d['series']]
    pairs = []
    for o in gone:
        for n in fresh:
            if o['aid'] != n['aid']:
                continue
            diff = set(o['_facets']) ^ set(n['_facets'])
            if not diff <= loose:
                continue
            j = _jac(_tokens(o['_core']), _tokens(n['_core']))
            same_dis = bool(o.get('dis') and o['dis'] == n.get('dis'))
            if same_dis or j >= 0.6:
                pairs.append((j + same_dis - 0.2 * len(diff), o['id'], n['id']))
    used = set()
    for _, oid, nid in sorted(pairs, reverse=True):
        if oid in used or nid in used:
            continue
        used.update((oid, nid))
        o, n = items[oid], items.pop(nid)
        changes[:] = [c for c in changes if c.get('pipe') != nid]
        same_ind[o['aid']][n['ikey']] = o['ikey']
        if n['phase'] != o['phase'] and not (o.get('_ev') and _rank(n['phase']) < _rank(o['phase'])):
            kind = 'up' if _rank(n['phase']) > _rank(o['phase']) else 'down'
            changes.append(dict(id='%s.%s.w%s' % (d['co'], d['date'], hashlib.md5(oid.encode()).hexdigest()[:8]), co=d['co'], as_of=d['date'], kind=kind, series=d['series'],
                                src=d['src'].get('url', ''), pipe=oid, aid=o['aid'], asset=o['asset'], ind=n['ind'], to=n['phase'],
                                note='写法变了：' + o['ind'], **{'from': o['phase']}))
            o.update(phase=n['phase'], since=d['date'], status='approved' if n['phase'] == 'approved' else 'active')
        o['hist'].append([d['date'], o['phase'], d['series']])
        o.update(ind=n['ind'], last=d['date'], src=n.get('src', o.get('src')), series=n.get('series', o.get('series')))
        for k in ('regions', 'combos', 'trials'):
            o[k] += [x for x in n[k] if x not in o[k]]
        o['_ser'] |= n['_ser']
        o['_docs'] |= n['_docs']
        o['_quotes'] = (o['_quotes'] + n['_quotes'])[-6:]
        seen.add(oid)


def build(db, root, rules=None):
    """返回 dict(asset=[...], pipe=[...], pipechange=[...], meta=...)；不写数据，由 pyr.py 写。"""
    rules = rules or load_rules(root)
    R = Resolver(db)
    docs = load_docs(root, rules)
    rulings = db.recs.get('ruling', [])
    ignore = [(r['co'], low(r['a'])) for r in rulings if r['type'] == 'ignore-row']

    # 1) 资产：并查集（同一行里的名字、同一个金字塔药物、裁定），裁定说“不是同一个”的不合并
    uf, forbid, conflicts = _UF(), set(), []
    for r in rulings:
        if r['type'] == 'different-asset' and r.get('b'):
            forbid.add((r['co'], frozenset((name_key(r['a']), name_key(r['b'])))))
    def blocked(co, a, b):
        ra, rb = uf.find((co, a)), uf.find((co, b))
        if ra == rb:
            return False
        ma = [m[1] for m in list(uf.p) if uf.find(m) == ra]
        mb = [m[1] for m in list(uf.p) if uf.find(m) == rb]
        return any((co, frozenset((x, y))) in forbid for x in ma for y in mb)

    def union(co, a, b, why):
        if a == b:
            return
        if forbid and blocked(co, a, b):
            conflicts.append((co, a, b, why))
            return
        ra, rb = uf.find((co, a)), uf.find((co, b))
        if ra != rb:
            uf.p[ra] = rb

    seen_names = defaultdict(Counter)          # (公司, 名字键) -> 原文写法计数
    name_drug = defaultdict(set)
    first_last = {}
    row_meta = []                              # (doc, row, 名字键列表, 组合)
    cc = _compile(rules)
    for d in docs:
        for row in d['rows']:
            if any(co == d['co'] and a in low(row['quote'] + ' ' + row['asset']) for co, a in ignore):
                continue
            if any(rx.search(row['asset']) for rx in cc['generic']) and not re.search(r'[A-Z]{1,6}-?\d{2,}', row['asset']):
                continue                       # “Pre-clinical targets that …”“Opt-in right for programs …”：不是具体资产
            if row['ind'] and (any(rx.search(row['ind'].strip()) for rx in cc['junk']) or name_key(row['ind']) == name_key(row['asset'])):
                row = dict(row, ind='')
            names, combos = row_names(row, rules)
            keys = []
            for n in names:
                k = name_key(n)
                keys.append(k)
                seen_names[(d['co'], k)][n] += 1
                uf.find((d['co'], k))
                dr = R.drug(n, company=d['co'])[0]
                if dr:
                    name_drug[(d['co'], k)].add(dr)
                fl = first_last.setdefault((d['co'], k), [d['date'], d['date']])
                fl[0], fl[1] = min(fl[0], d['date']), max(fl[1], d['date'])
            row_meta.append((d, row, keys, combos))
    for r in rulings:
        if r['type'] == 'same-asset' and r.get('b'):
            union(r['co'], name_key(r['a']), name_key(r['b']), '裁定')
    for d, row, keys, _ in row_meta:
        for k in keys[1:]:
            union(d['co'], keys[0], k, '同一行')
    by_drug = defaultdict(list)
    for (co, k), ds in name_drug.items():
        if len(ds) == 1:
            by_drug[(co, next(iter(ds)))].append(k)
    for (co, _), ks in by_drug.items():
        for k in ks[1:]:
            union(co, ks[0], k, '同一金字塔药物')

    clusters = uf.members()
    assets, aid_of, used = {}, {}, set()
    for root_k, mem in sorted(clusters.items(), key=lambda kv: (kv[0][0], sorted(m[1] for m in kv[1]))):
        co = root_k[0]
        keys = sorted(m[1] for m in mem)
        drugs = sorted({x for k in keys for x in name_drug.get((co, k), ())})
        raw = {k: seen_names[(co, k)].most_common(1)[0][0] for k in keys if seen_names[(co, k)]}
        typed = [(raw.get(k, k), name_type(raw.get(k, k), rules)) for k in keys]
        cnt = {k: sum(seen_names[(co, k)].values()) for k in keys}
        pick = None
        for t in ('inn', 'brand', 'code', 'other'):
            c = [k for k, (n, ty) in zip(keys, typed) if ty == t]
            if c:
                pick = sorted(c, key=lambda k: (-cnt[k], len(k), k))[0]
                break
        disp = raw.get(pick, pick)
        aid = '%s.%s' % (co, drugs[0] if len(drugs) == 1 else (slug(disp)[:40] or 'x'))
        n = 2
        while aid in used:
            aid = '%s.%s_%d' % (co, slug(disp)[:36], n)
            n += 1
        used.add(aid)
        inns = sorted({name_key(nm) for nm, ty in typed if ty == 'inn'})
        inns = [x for x in inns if not any(x != y and (x in y or y in x or _short_of(x, y) or _short_of(y, x)) for y in inns)]
        if len(drugs) > 1 or len(inns) > 1:
            conflicts.append((co, keys, drugs, inns))
        fl = [first_last[(co, k)] for k in keys if (co, k) in first_last]
        assets[aid] = {'id': aid, 'co': co, 'name': disp, 'names': [[n, t] for n, t in sorted(set(typed))], 'drug': drugs[0] if len(drugs) == 1 else None,
                       'first': min(f[0] for f in fl) if fl else '', 'last': max(f[1] for f in fl) if fl else '', '_keys': keys, '_drugs': drugs, '_inns': inns}
        for k in keys:
            aid_of[(co, k)] = aid

    # 2) 条目与变化：按日期顺序
    same_ind = defaultdict(dict)               # 资产 -> {规范键: 并入的规范键}
    for r in rulings:
        if r['type'] == 'same-indication' and r.get('b'):
            ak = aid_of.get((r['co'], name_key(r.get('asset') or '')))
            if ak:
                ka, kb = ind_key(r['a'], R, rules)[0], ind_key(r['b'], R, rules)[0]
                same_ind[ak][ka] = kb
    items, changes, per_series, quality = {}, [], {}, []
    seq = Counter()
    approvals = defaultdict(list)          # 资产 → 业绩公告里的获批（日期、适应证核心词、疾病）

    def change(d, kind, it=None, **kw):
        seq[(d['co'], d['date'])] += 1
        rec = {'id': '%s.%s.%d' % (d['co'], d['date'], seq[(d['co'], d['date'])]), 'co': d['co'], 'as_of': d['date'], 'kind': kind,
               'series': d['series'], 'src': d['src'].get('url', '')}
        if it:
            rec.update(pipe=it['id'], aid=it['aid'], asset=it['asset'], ind=it['ind'])
        rec.update({k: v for k, v in kw.items() if v not in (None, '', [])})
        changes.append(rec)

    by_doc = defaultdict(list)
    for d, row, keys, combos in row_meta:
        by_doc[id(d)].append((row, keys, combos))
    for d in docs:
        rows = by_doc.get(id(d), [])
        if d['kind'] == 'events':
            for row, keys, combos in rows:
                if not keys:
                    continue
                aid = aid_of[(d['co'], keys[0])]
                ik = ind_key(row['ind'], R, rules) if row['ind'] else (None, None, set(), '')
                it = items.get('%s.%s' % (aid, slug(ik[0] or '')[:60])) if ik[0] else None
                if not it and row['ind']:
                    # 事件里的适应证写法和清单不同：同一资产下词语最接近、且明显好于第二名的那一条
                    sc = sorted(((_jac(_tokens(ik[3]), _tokens(x['_core'])) + (0.3 if ik[1] and x.get('dis') == ik[1] else 0), x['id'])
                                 for x in items.values() if x['aid'] == aid), reverse=True)
                    if sc and sc[0][0] >= 0.5 and (len(sc) == 1 or sc[0][0] - sc[1][0] >= 0.15):
                        it = items[sc[0][1]]
                ev = row['event'] if row['event'] in EVENTS else 'other'
                if ev == 'approval' and row['ind']:
                    approvals[aid].append((d['date'], ik[3], ik[1], d['series']))
                change(d, 'event', it, aid=aid, asset=assets[aid]['name'], ind=row['ind'] or None, event=ev, to=row['ph'], region=row['region'],
                       note=row['note'], quote=row['quote'][:400])
                # 公司业绩公告里的获批 / 递交是两份年报之间最新的信息：只往上推条目阶段（不往下），并记一笔
                new_ph = 'approved' if ev == 'approval' else 'filed' if ev == 'filing' else None
                if it and it['status'] != 'stopped' and new_ph and _rank(new_ph) > _rank(it['phase']):
                    it.update(phase=new_ph, status='approved' if new_ph == 'approved' else 'active', since=d['date'], _ev=d['date'])
                    it['hist'].append([d['date'], new_ph, d['series']])
            continue
        seen = set()
        snapshot = d['kind'] == 'snapshot'
        prev = per_series.get(d['series'])
        for row, keys, combos in rows:
            if not keys or not row['ind']:
                continue
            aid = aid_of[(d['co'], keys[0])]
            a = assets[aid]
            for ind in split_ind(row['ind']):
                key, dis, facets, core = ind_key(ind, R, rules)
                key = same_ind.get(aid, {}).get(key, key)
                iid = '%s.%s' % (aid, slug(key)[:60])
                it = items.get(iid)
                if row['stopped']:
                    if it and it['status'] != 'stopped':
                        change(d, 'stopped', it, **{'from': it['phase']}, quote=row['quote'][:400])
                        it.update(status='stopped', since=d['date'], last=d['date'])
                    continue
                ph = row['ph']
                if not ph:
                    continue
                if it is None:
                    it = items[iid] = {'id': iid, 'co': d['co'], 'aid': aid, 'asset': a['name'], 'drug': a['drug'], 'ind': ind, 'ikey': key, 'dis': dis,
                                       'phase': ph, 'status': 'approved' if ph == 'approved' else 'active', 'first': d['date'], 'last': d['date'],
                                       'since': d['date'], 'hist': [], 'regions': [], 'combos': [], 'trials': [], '_ser': set(), '_core': core,
                                       '_facets': sorted(facets), '_quotes': [], '_docs': set()}
                    baseline = snapshot and prev is None
                    if not baseline:
                        change(d, 'new', it, to=ph, quote=row['quote'][:400])
                elif iid in seen:
                    if _rank(ph) > _rank(it['phase']):       # 同一份文件里重复出现：取较高阶段
                        it['phase'] = ph
                        if it['hist'] and it['hist'][-1][0] == d['date']:
                            it['hist'][-1][1] = ph
                    continue
                else:
                    was, st = it['phase'], it['status']
                    if st in ('unlisted', 'stopped'):
                        change(d, 'back', it, to=ph, **{'from': was})
                        it.update(status='approved' if ph == 'approved' else 'active', since=d['date'])
                    elif ph != was:
                        if _rank(ph) < _rank(was) and it.get('_ev'):
                            ph = was                           # 阶段是业绩公告推上去的，清单还写着旧阶段：不算倒退
                        elif not (it['last'] == d['date'] and _rank(ph) < _rank(was)):
                            change(d, 'up' if _rank(ph) > _rank(was) else 'down', it, to=ph, **{'from': was}, quote=row['quote'][:400])
                            it.update(phase=ph, since=d['date'], status='approved' if ph == 'approved' else 'active')
                    it['ind'] = ind
                seen.add(iid)
                it['last'] = d['date']
                if not it['hist'] or it['hist'][-1][1] != it['phase'] or it['hist'][-1][0] != d['date']:
                    it['hist'].append([d['date'], ph, d['series']])
                for k, v in (('regions', row['region']), ('combos', combos), ('trials', row['trial'])):
                    for x in (v if isinstance(v, list) else [v]):
                        if x and x not in it[k]:
                            it[k].append(x)
                for k, v in (('mech', row['mech']), ('partner', row['partner'])):
                    if v:
                        it[k] = v
                it['src'] = dict(d['src'], date=d['date'])
                it['series'] = d['series']
                it['_ser'].add(d['series'])
                it['_docs'].add(d['path'])
                if len(it['_quotes']) < 6:
                    it['_quotes'].append([d['date'], d['series'], row['quote'][:300], d['src'].get('url', '')])
        if snapshot:
            cnt = Counter(r['ph'] for r, _, _ in rows if r['ph'])
            # 披露范围：列了至少 min_rows 条的最低阶段，到申报为止（年报叙述里零星提到的早期项目不算）
            need = max(rules['scope'].get('min_rows', 3), rules['scope'].get('min_share', 0.1) * sum(cnt.values()))
            full = [p for p in ('preclin', 'p1', 'p2', 'p3') if cnt[p] >= need]
            lo = _rank(full[0]) if full else _rank('p3')
            scope = {p for p in PHASE_ORDER if lo <= _rank(p) <= _rank('filed')}
            scope = set(d['scope']) if d.get('scope') else scope
            scope = set(rules['scope']['series'].get(d['series'], scope))
            n_prev = prev['n'] if prev else 0
            broken = bool(n_prev) and len(seen) < rules['scope'].get('min_kept', 0.4) * n_prev
            if prev is not None and not broken:          # 读坏了的一份（行数骤减）不用来判断谁不见了
                _continue_rewordings(d, items, seen, changes, same_ind, rules)
                for it in list(items.values()):
                    if (it['co'] == d['co'] and d['series'] in it['_ser'] and it['id'] not in seen and it['status'] == 'active'
                            and it['phase'] in scope and it['last'] < d['date']):
                        # 清单里不见了，但两份清单之间业绩公告说它获批了 → 是“上市”不是“未再列出”
                        ok = [e for e in approvals.get(it['aid'], []) if it['first'] <= e[0] <= d['date'] and (
                              (it.get('dis') and e[2] == it['dis']) or _jac(_tokens(e[1]), _tokens(it['_core'])) >= 0.4)]
                        if ok:
                            e = max(ok)
                            change(d, 'up', it, to='approved', **{'from': it['phase']}, note='据 %s %s 的获批公告' % (e[3], e[0]))
                            it.update(phase='approved', status='approved', since=e[0])
                            it['hist'].append([e[0], 'approved', e[3]])
                            continue
                        change(d, 'unlisted', it, **{'from': it['phase']})
                        it.update(status='unlisted', since=d['date'])
            if n_prev and len(seen) < 0.6 * n_prev:
                quality.append((d, '行数从上一份的 %d 条降到 %d 条%s' % (n_prev, len(seen), '，没有用它判断“未再列出”' if broken else '')))
            if not broken:
                per_series[d['series']] = {'n': len(seen), 'date': d['date']}
        kept, drop = len(rows), sum(d['dropped'].values())
        if kept + drop >= 10 and drop > 0.3 * (kept + drop):
            quality.append((d, '原文核对丢弃了 %d / %d 行' % (drop, kept + drop)))

    # 3) 资产补充：机制、形态、领域、条目数
    for a in assets.values():
        its = [x for x in items.values() if x['aid'] == a['id']]
        a['n'] = len(its)
        mech = next((x.get('mech') for x in sorted(its, key=lambda x: x['last'], reverse=True) if x.get('mech')), None)
        if mech:
            a['mech'] = mech
        a['mod'] = mod_of(mech) or (db.get('drug', a['drug']) or {}).get('mod') if a.get('drug') else mod_of(mech)
        areas = Counter(area_of(x['ind'], x.get('mech')) for x in its)
        if areas:
            a['areaId'] = areas.most_common(1)[0][0]
        part = next((x.get('partner') for x in its if x.get('partner')), None)
        if part:
            a['partner'] = part
    for it in items.values():
        it['areaId'] = area_of(it['ind'], it.get('mech'))
        it['mod'] = assets[it['aid']].get('mod')
        it['conf'] = 'A' if (it.get('src') or {}).get('kind') in ('sec', 'company', 'report') else 'B' if (it.get('src') or {}).get('url') else 'C'
    meta = {'docs': docs, 'conflicts': conflicts, 'quality': quality, 'assets_full': assets, 'items_full': items, 'rulings': rulings}
    clean = lambda r: {k: v for k, v in r.items() if not k.startswith('_') and v not in (None, '', [], set())}
    return {'asset': [clean(a) for a in assets.values()], 'pipe': [clean(i) for i in items.values()], 'pipechange': changes, 'meta': meta}


def _jac(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


# ---------------------------------------------------------------- 评估
def _iid(*parts):
    return hashlib.sha1('|'.join(str(p) for p in parts).encode('utf-8')).hexdigest()[:8]


def review(res, rules):
    """冲突清单。每条：id（稳定，便于在 issue 里跟踪）、类型、公司、标题、证据、建议、可直接执行的裁定命令。"""
    meta, out = res['meta'], []
    assets, items = meta['assets_full'], meta['items_full']
    ev = lambda it: [{'date': q[0], 'series': q[1], 'quote': q[2], 'url': q[3]} for q in it['_quotes'][:3]]
    for c in meta['conflicts']:
        if len(c) == 4 and isinstance(c[1], list):
            co, keys, drugs, inns = c
            aid = next((a for a, x in assets.items() if x['co'] == co and x['_keys'] == keys), None)
            what = ('对到多个金字塔药物：' + '、'.join(drugs)) if len(drugs) > 1 else ('出现了多个通用名：' + '、'.join(inns))
            quotes = [q for it in items.values() if it['aid'] == aid for q in it['_quotes'][:1]][:3]
            out.append({'id': _iid('alias', co, *keys), 'type': 'alias-conflict', 'co': co, 'aid': aid,
                        'title': '%s 的名字被归成一个资产，但%s' % (assets[aid]['name'] if aid else keys[0], what),
                        'names': [assets[aid]['names'] if aid else keys],
                        'evidence': [{'date': q[0], 'series': q[1], 'quote': q[2], 'url': q[3]} for q in quotes],
                        'suggest': '如果其实是两个药，回复“不是”，我把它们分开', 'pair': {'a': inns[0] if len(inns) > 1 else keys[0], 'b': inns[1] if len(inns) > 1 else keys[-1]},
                        'cmd': 'add ruling --json \'{"co":"%s","type":"different-asset","a":"%s","b":"%s","by":"<确认人>","note":"<依据>"}\'' % (co, inns[0] if len(inns) > 1 else keys[0], inns[1] if len(inns) > 1 else keys[-1])})
        else:
            co, a, b, why = c
            out.append({'id': _iid('blocked', co, a, b), 'type': 'alias-conflict', 'co': co, 'title': '“%s”和“%s”在原文里同时出现（%s），但裁定说不是同一个；已按裁定分开' % (a, b, why),
                        'evidence': [], 'suggest': '确认裁定仍然成立', 'cmd': ''})
    # 疑似重复适应证
    by_asset = defaultdict(list)
    for it in items.values():
        if it['status'] != 'stopped':
            by_asset[it['aid']].append(it)
    th = rules['dup']['jaccard']
    diff_ind = defaultdict(set)              # 裁定过“不是同一个”的两条适应证，以后不再提示
    for r in meta.get('rulings', []):
        if r['type'] == 'different-indication' and r.get('b'):
            for a in assets.values():
                if a['co'] == r['co'] and name_key(r.get('asset') or '') in a['_keys']:
                    diff_ind[a['id']].add(frozenset((low(r['a']), low(r['b']))))
    for aid, its in by_asset.items():
        for i in range(len(its)):
            for j in range(i + 1, len(its)):
                x, y = its[i], its[j]
                if x['_docs'] & y['_docs']:
                    continue                          # 同一份文件里分开列的两条：公司自己就当成两条
                if x['status'] in ('unlisted', 'stopped') and y['status'] in ('unlisted', 'stopped'):
                    continue                          # 两条都已经不在清单上了：合不合并不影响现在的样子，不打扰
                fx, fy = set(x['_facets']), set(y['_facets'])
                tx, ty_ = _tokens(x['_core']), _tokens(y['_core'])
                same_dis = x.get('dis') and x.get('dis') == y.get('dis') and (fx <= fy or fy <= fx)
                jac = _jac(tx, ty_)
                cont = len(tx & ty_) / min(len(tx), len(ty_)) if tx and ty_ else 0
                if not ((same_dis) or (jac >= th and fx == fy) or (cont >= 0.99 and fx == fy and min(len(tx), len(ty_)) >= 2)):
                    continue
                if frozenset((low(x['ind']), low(y['ind']))) in diff_ind.get(aid, ()):
                    continue
                out.append({'id': _iid('dup', x['id'], y['id']), 'type': 'dup-indication?', 'co': x['co'], 'aid': aid,
                            'title': '%s：“%s”（%s）和“%s”（%s）可能是同一个适应证' % (assets[aid]['name'], x['ind'], STATUS_ZH.get(x['status'], ''), y['ind'], STATUS_ZH.get(y['status'], '')),
                            'evidence': ev(x)[:1] + ev(y)[:1],
                            'suggest': '是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）', 'pair': {'asset': assets[aid]['name'], 'a': x['ind'], 'b': y['ind']},
                            'cmd': 'add ruling --json \'{"co":"%s","type":"same-indication","asset":"%s","a":"%s","b":"%s","by":"<确认人>"}\'' % (x['co'], assets[aid]['name'], x['ind'], y['ind'])})
    # 阶段倒退（同一来源系列里阶段变低）
    for it in items.values():
        h = it['hist']
        for (d1, p1, s1), (d2, p2, s2) in zip(h, h[1:]):
            if s1 == s2 and _rank(p2) < _rank(p1):
                out.append({'id': _iid('reg', it['id'], d2), 'type': 'regression', 'co': it['co'], 'aid': it['aid'],
                            'title': '%s · %s：%s 的 %s 写 %s，%s 写 %s' % (it['asset'], it['ind'], s1, d1, p1, d2, p2),
                            'evidence': ev(it), 'suggest': '多半是读错或换了适应证；看原文后决定是否忽略那一行（ignore-row 裁定）', 'cmd': ''})
                break
    import datetime as _dt
    newest = max((d['date'] for d in meta['docs'] if d['date']), default='')
    recent = (_dt.date.fromisoformat(newest) - _dt.timedelta(days=450)).isoformat() if newest else ''
    # 未再列出：只列近 15 个月里、III 期或申报中的（更早的、早期的只在页面上显示，不逐条请人确认）
    for it in sorted(items.values(), key=lambda x: -_rank(x['phase'])):
        if it['status'] == 'unlisted' and _rank(it['phase']) >= _rank('p3') and it['since'] >= recent:
            out.append({'id': _iid('unl', it['id'], it['since']), 'type': 'unlisted', 'co': it['co'], 'aid': it['aid'],
                        'title': '%s · %s（%s）在 %s 的清单里不见了，没看到终止的说法' % (it['asset'], it['ind'], it['phase'], it['since']),
                        'evidence': ev(it)[-1:], 'suggest': '知道已终止就回复“终止”；换了名字或适应证写法请告诉我新的写法', 'cmd': '',
                        'pair': {'asset': it['asset'], 'a': it['ind']}})
    # 疑似同一资产（代码改成了通用名，但没有哪份文件把两个名字写在一起）：只有代码的资产全部“未再列出”后 15 个月内，
    # 同公司首次出现一个只有通用名 / 商品名（没有自己代码）的资产，而且有一条适应证几乎一样、阶段不低于原来的
    # 宽泛的适应证（“solid tumours”）不能当改名的依据；新资产一出现就是已上市的也不算；一个代码只配一个新名字（双方互为最佳）
    broad = re.compile(rules.get('rename', {}).get('broad', r'^$'), re.I)
    cands = []
    for a in assets.values():
        if a['name'] and name_type(a['name'], rules) == 'code' and a['n']:
            mine = [it for it in items.values() if it['aid'] == a['id']]
            if mine and all(it['status'] == 'unlisted' for it in mine):
                gone = max(it['last'] for it in mine)
                until = (_dt.date.fromisoformat(gone) + _dt.timedelta(days=450)).isoformat()
                for b in assets.values():
                    if b['co'] != a['co'] or b['id'] == a['id'] or not b['first'] or not (gone < b['first'] <= until):
                        continue
                    if any(t == 'code' for _, t in b['names']):
                        continue
                    theirs = [it for it in items.values() if it['aid'] == b['id']]
                    if not theirs or all(it['hist'] and it['hist'][0][1] == 'approved' for it in theirs):
                        continue
                    hit = [(x, y) for x in mine for y in theirs if _rank(y['phase']) >= _rank(x['phase']) and not broad.search(y['_core'] or '') and (
                        x['ikey'] == y['ikey'] or (x.get('dis') and x.get('dis') == y.get('dis') and x['_facets'] == y['_facets'])
                        or _jac(_tokens(x['_core']), _tokens(y['_core'])) >= 0.8)]
                    if hit:
                        score = len(hit) + sum(2 for x, y in hit if x['ikey'] == y['ikey']) - abs(len(mine) - len(theirs)) * 0.1
                        cands.append((score, a, b, gone, hit))
    best_a, best_b = {}, {}
    for c in cands:
        if c[0] > best_a.get(c[1]['id'], (-1,))[0]:
            best_a[c[1]['id']] = c
        if c[0] > best_b.get(c[2]['id'], (-1,))[0]:
            best_b[c[2]['id']] = c
    for c in cands:
        score, a, b, gone, hit = c
        if best_a[a['id']] is not c or best_b[b['id']] is not c:
            continue
        x, y = hit[0]
        out.append({'id': _iid('rename', a['id'], b['id']), 'type': 'same-asset?', 'co': a['co'], 'aid': a['id'],
                    'title': '%s（最后出现 %s）可能改名成了 %s（首次出现 %s）：都有“%s”%s' % (
                        a['name'], gone, b['name'], b['first'], y['ind'], '等 %d 条适应证' % len(hit) if len(hit) > 1 else ''),
                    'evidence': ev(x)[-1:] + ev(y)[:1], 'suggest': '是同一个就回复“合并”，不是就回复“不是”', 'pair': {'a': a['name'], 'b': b['name']},
                    'cmd': 'add ruling --json \'{"co":"%s","type":"same-asset","a":"%s","b":"%s","by":"<确认人>","note":"<依据>"}\'' % (a['co'], a['name'], b['name'])})
    # 来源说法不一：同一天不同来源阶段不同
    for it in items.values():
        by_day = defaultdict(set)
        for dte, ph, ser in it['hist']:
            by_day[dte].add((ser, ph))
        for dte, v in by_day.items():
            if len({p for _, p in v}) > 1:
                out.append({'id': _iid('src', it['id'], dte), 'type': 'source-conflict', 'co': it['co'], 'aid': it['aid'],
                            'title': '%s · %s：%s 几个来源说法不同（%s）' % (it['asset'], it['ind'], dte, '；'.join('%s %s' % x for x in sorted(v))),
                            'evidence': ev(it), 'suggest': '以完整清单为准；需要的话忽略错的那一行', 'cmd': ''})
    for d, msg in meta['quality']:
        out.append({'id': _iid('q', d['path']), 'type': 'quality', 'co': d['co'], 'title': '%s %s：%s' % (d['series'], d['date'], msg),
                    'evidence': [{'date': d['date'], 'series': d['series'], 'quote': '', 'url': d['src'].get('url', '')}],
                    'suggest': '检查这份文件的抽取（换了格式、表格没读全）', 'cmd': ''})
    order = list(TYPE_ZH)
    out.sort(key=lambda x: (order.index(x['type']), x['co'], x['title']))
    return out


def _latest(i):
    return max((e.get('date') or '' for e in i.get('evidence', [])), default='')


def review_md(issues, res, per_type=15):
    """评估结果写成 markdown（GitHub issue 正文）：先汇总，再按类型列具体条目和建议。"""
    meta = res['meta']
    items = meta['items_full']
    st = Counter(it['status'] for it in items.values())
    lines = ['# 管线核对清单', '',
             '共 %d 份原始文件、%d 个资产、%d 条资产 × 适应证（在研 %d、已上市 %d、未再列出 %d、已终止 %d）。' % (
                 len(meta['docs']), len(res['asset']), len(items), st['active'], st['approved'], st['unlisted'], st['stopped']), '']
    cnt = Counter(i['type'] for i in issues)
    lines.append('待确认：' + '；'.join('%s %d' % (TYPE_ZH[t], cnt[t]) for t in TYPE_ZH if cnt[t]) if issues else '待确认：无')
    lines += ['', '回复方式：在这个 issue 下评论，一行一条，写编号加处理意见，例如“a1b2c3d4 合并”“e5f6a7b8 不是”“0c1d2e3f 终止”。'
              '“合并 / 是同一个”“不是 / 分开 / 保持”会自动转成裁定并重算；其他意见我看到后处理。', '']
    shown = 0
    for t in TYPE_ZH:
        sub = sorted((i for i in issues if i['type'] == t), key=_latest, reverse=True)   # 每类最多列 per_type 条，最近的在前
        if not sub:
            continue
        lines += ['## %s（%d%s）' % (TYPE_ZH[t], len(sub), '，先列最近的 %d 条' % per_type if len(sub) > per_type else ''), '']
        for i in sub[:per_type]:
            shown += 1
            lines.append('- [ ] `%s` **%s**' % (i['id'], i['title']))
            for e in i.get('evidence', [])[:2]:
                if e.get('quote'):
                    lines.append('  - %s %s：“%s” %s' % (e['date'], e['series'], e['quote'][:200].replace('\n', ' '), ('[原文](%s)' % e['url']) if e.get('url') else ''))
                elif e.get('url'):
                    lines.append('  - [%s %s](%s)' % (e['series'], e['date'], e['url']))
            lines.append('  - 建议：%s' % i['suggest'])
        lines.append('')
    if shown < len(issues):
        lines.append('还有 %d 条没列出，见仓库里的 disease_pyramid/research/pipeline/_review.json。' % (len(issues) - shown))
    return '\n'.join(lines) + '\n'
