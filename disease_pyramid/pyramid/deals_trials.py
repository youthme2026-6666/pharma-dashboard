"""权益交易（deal）与临床试验结果（trial）：导入、种子、调研任务书。

- import_deals：一行一笔交易（药物、出让方、受让方、类型、地区、权益、日期、金额、来源）。
- import_trials：一行一个终点；同名同药的行合成一项试验（多个终点）。
- seed_trials：把适应证里写过的关键试验名、研究记录里能读出的 HR / 中位数，整理成试验条目（结果待补的标 conf=C）。
- brief_company / brief_trials：生成调研任务书，交给外部调研者（例如本地 ChatGPT），结果再用上面两个命令导入。
外部来的每一行都要过核对：药物 / 公司 / 疾病必须能对上已有 id，枚举值必须合法，没有来源的只能记 conf=C。
"""
import datetime
import re
from collections import defaultdict

from .indications import Resolver, SET_MAP, fuzzy, low, norm, parse_date, slug, read_rows  # noqa: F401

DEAL_COLS = ['drug', 'drug_name', 'licensor', 'licensee', 'type', 'territory', 'rights', 'date', 'status', 'upfront', 'milestones', 'currency',
             'royalty', 'equity', 'disease', 'sources', 'conf', 'note']
TRIAL_COLS = ['name', 'nct', 'drug', 'drug_name', 'partners', 'comparator', 'disease', 'subtype', 'setting', 'population', 'phase', 'design', 'n', 'status',
              'readout', 'endpoint', 'primary', 'arm', 'control', 'diff', 'unit', 'hr', 'ci_lo', 'ci_hi', 'p', 'ep_note', 'ep_date', 'sources', 'conf', 'note',
              'cells', 'arm_rx', 'ctrl_rx', 'region', 'extra', 'expect', 'expect_note']
TYPE_SYN = {'license': ['license', 'licensing', 'in-license', 'out-license', '授权', '许可', '授权许可', '对外授权', '引进'], 'codev': ['co-development', 'codev', '共同开发', '合作开发'],
            'cocomm': ['co-commercialization', 'cocomm', '共同商业化', '联合推广'], 'acquire': ['acquisition', 'acquire', 'merger', '收购', '并购'],
            'option': ['option', '选择权', '期权'], 'promote': ['promotion', 'distribution', '推广', '经销', '代理'], 'royalty': ['royalty', 'royalty monetization', '特许权']}
TERR_SYN = {'global': ['global', 'worldwide', '全球'], 'exJP': ['exjp', 'ex-japan', 'worldwide except japan', '日本以外', '全球（日本除外）'],
            'exKR': ['exkr', 'ex-korea', 'worldwide except korea', '韩国以外', '全球（韩国除外）'], 'CA': ['ca', 'canada', '加拿大'], 'exCN': ['ex-china', 'exchina', 'excn', 'outside china', 'rest of world ex china', '中国以外', '大中华区以外', '海外'],
            'US': ['us', 'usa', 'united states', '美国'], 'EU': ['eu', 'europe', '欧洲', '欧盟'], 'JP': ['jp', 'japan', '日本'],
            'CN': ['cn', 'greater china', '大中华区', '中国（含港澳台）', '中国含港澳台'], 'mainland': ['mainland china', 'china mainland', 'china', '中国', '中国大陆'],
            'KR': ['kr', 'korea', 'south korea', '韩国'], 'row': ['row', 'rest of world', 'other', '其他', '其他地区']}
RIGHT_SYN = {'dev': ['dev', 'development', 'r&d', '研发', '开发'], 'mfg': ['mfg', 'manufacturing', '生产', '制造'], 'comm': ['comm', 'commercialization', 'commercial', '商业化', '销售']}
DSTAT_SYN = {'active': ['active', 'ongoing', '有效', '进行中', ''], 'pending': ['pending', 'announced', '待完成', '待交割'], 'terminated': ['terminated', 'ended', 'returned', '终止', '已终止', '退回']}
TSTAT_SYN = {'positive': ['positive', 'met', 'met primary endpoint', '阳性', '达到', '达到主要终点'], 'mixed': ['mixed', 'partially met', '部分达到', '部分阳性'],
             'negative': ['negative', 'failed', 'not met', '阴性', '失败', '未达到', '未达到主要终点'], 'ongoing': ['ongoing', 'recruiting', 'active', '进行中', '在研'],
             'terminated': ['terminated', 'stopped', 'discontinued', '终止', '提前终止']}
PHASE_SYN = {'p3': ['p3', 'phase 3', 'phase iii', 'iii期', 'iii 期', '3期', '三期'], 'p2': ['p2', 'phase 2', 'phase ii', 'ii期', 'ii 期', '2期', '二期'],
             'p1': ['p1', 'phase 1', 'phase i', 'i期', '1期', '一期'], 'p2p3': ['p2/3', 'phase 2/3', 'ii/iii期', 'p2p3'], 'p4': ['p4', 'phase 4', 'iv期', '上市后']}


def syn_map(table):
    m = {}
    for k, arr in table.items():
        m[k.lower()] = k
        for a in arr:
            m[low(a)] = k
    return m


TYPE_M, TERR_M, RIGHT_M, DSTAT_M, TSTAT_M, PHASE_M = map(syn_map, (TYPE_SYN, TERR_SYN, RIGHT_SYN, DSTAT_SYN, TSTAT_SYN, PHASE_SYN))


def many(m, s):
    out, bad = [], []
    for p in re.split(r'[;；,，、/|+]', s or ''):
        if not norm(p):
            continue
        v = m.get(low(p)) or fuzzy(m, p)
        (out if v else bad).append(v or norm(p))
    return sorted(set(out)), bad


def num(s):
    s = norm(s).replace(',', '')
    if not s:
        return None, None
    m = re.match(r'^[<>≈~]?\s*(-?\d+(?:\.\d+)?)', s)
    if not m:
        return None, f'“{s}”不是数字'
    return float(m.group(1)), None


def companies(db):
    m = defaultdict(set)
    for c in db.recs['company']:
        for nm in (c.get('id'), c.get('name'), c.get('en')):
            if nm:
                m[low(nm)].add(c['id'])
    return m


def find_company(db, cm, s, create):
    s = norm(s)
    if not s:
        return None, '公司为空'
    hit = cm.get(low(s)) or set()
    if len(hit) == 1:
        return next(iter(hit)), None
    if len(hit) > 1:
        return None, f'“{s}”对应多家公司：{"、".join(sorted(hit))}'
    if create:
        cid = slug(s)
        if cid in db.idx['company']:
            cid += '_2'
        db.add('company', {'id': cid, 'name': s, 'en': s if re.match(r'^[\x00-\x7f]+$', s) else '', 'region': '', 'roleType': 'pharma', 'tracked': False})
        cm[low(s)].add(cid); cm[cid].add(cid)
        return cid, None
    return None, f'找不到公司“{s}”。填已有 id（python3 pyr.py ls company --grep …），或加 --create-companies 新建'


def sources_of(row):
    return [u for u in re.split(r'\s*\|\s*|\s+', row.get('sources') or '') if u.startswith('http')]


# ---------------------------------------------------------------- 权益交易
def import_deals(db, rows, by='', create_companies=False, force=False):
    R, cm = Resolver(db), companies(db)
    rep, new, upd, rejected = [], [], [], 0
    today = datetime.date.today().isoformat()
    existing = {(d['drug'], d['licensor'], d['licensee'], d['type'], tuple(d['territory'])): d for d in db.recs['deal']}
    for n, row in enumerate(rows, start=2):
        row = {k: norm(v) for k, v in row.items()}
        errs = []
        drug, e = R.drug(row.get('drug'), row.get('drug_name'))
        if not drug:
            errs.append(e or f'找不到药物“{row.get("drug_name") or row.get("drug")}”')
        lor, e1 = find_company(db, cm, row.get('licensor'), create_companies)
        lee, e2 = find_company(db, cm, row.get('licensee'), create_companies)
        errs += [x for x in (e1, e2) if x]
        if lor and lor == lee:
            errs.append('出让方与受让方是同一家公司')
        tp = TYPE_M.get(low(row.get('type'))) or fuzzy(TYPE_M, row.get('type'))
        if not tp:
            errs.append(f'交易类型“{row.get("type")}”不认识（可用：{", ".join(TYPE_SYN)}）')
        terr, bad1 = many(TERR_M, row.get('territory'))
        rights, bad2 = many(RIGHT_M, row.get('rights'))
        if not terr or bad1:
            errs.append(f'地区写法不对：{row.get("territory")}（可用：{", ".join(TERR_SYN)}）')
        if not rights or bad2:
            errs.append(f'权益写法不对：{row.get("rights")}（可用：dev 研发 / mfg 生产 / comm 商业化）')
        st = DSTAT_M.get(low(row.get('status'))) or fuzzy(DSTAT_M, row.get('status')) or ('active' if not row.get('status') else None)
        if not st:
            errs.append(f'状态“{row.get("status")}”不认识')
        d, e = parse_date(row.get('date'))
        if e:
            errs.append(e)
        up, e = num(row.get('upfront'))
        ms, e3 = num(row.get('milestones'))
        errs += [x for x in (e, e3) if x]
        dis = None
        if row.get('disease'):
            dis, e = R.disease(row['disease'])
            if not dis:
                errs.append(e or f'找不到疾病“{row["disease"]}”')
        if errs:
            rejected += 1
            rep.append(f'✗ 第 {n} 行 {row.get("drug_name") or row.get("drug")}：' + '；'.join(errs))
            continue
        srcs = sources_of(row)
        rec = {'drug': drug, 'licensor': lor, 'licensee': lee, 'type': tp, 'territory': terr, 'rights': rights, 'status': st}
        for k, v in (('date', d), ('upfront', up), ('milestones', ms), ('currency', row.get('currency')), ('royalty', row.get('royalty')),
                     ('equity', row.get('equity')), ('dis', dis), ('note', row.get('note'))):
            if v not in (None, ''):
                rec[k] = v
        rec['sources'] = [{'url': u} for u in srcs]
        rec['conf'] = 'C' if not srcs else ('A' if force and row.get('conf') == 'A' else 'B')
        rec['by'], rec['checked'] = by, today
        key = (drug, lor, lee, tp, tuple(terr))
        old = existing.get(key)
        if old:
            if old.get('conf') == 'A' and not force and any(old.get(k) != rec.get(k) for k in ('status', 'date', 'upfront', 'milestones')):
                rep.append(f'⚠ 第 {n} 行与已核对（A）的 {old["id"]} 不一致，未覆盖（核对后加 --force）')
                continue
            seen = {s['url'] for s in old.get('sources') or []}
            for k, v in rec.items():
                if k == 'sources':
                    old['sources'] = (old.get('sources') or []) + [s for s in v if s['url'] not in seen]
                elif k != 'conf' and v not in (None, ''):
                    old[k] = v
            if old.get('conf') != 'A':
                old['conf'] = min(old.get('conf', 'C'), rec['conf'])
            upd.append(old['id']); rep.append(f'~ 第 {n} 行 更新 {old["id"]}')
        else:
            base = re.sub(r'[^A-Za-z0-9_.\-]', '_', f'{drug}.{lee}.{tp}')
            i, k = base, 2
            while i in db.idx['deal']:
                i = f'{base}.{k}'; k += 1
            rec = {'id': i, **rec}
            db.add('deal', rec); existing[key] = rec
            new.append(i); rep.append(f'+ 第 {n} 行 新增 {i}')
    return rep, new, upd, rejected


# ---------------------------------------------------------------- 临床试验结果
def import_trials(db, rows, by='', force=False):
    R = Resolver(db)
    rep, new, upd, rejected = [], [], [], 0
    today = datetime.date.today().isoformat()
    groups = defaultdict(list)
    for n, row in enumerate(rows, start=2):
        row = {k: norm(v) for k, v in row.items()}
        groups[(low(row.get('name')), low(row.get('drug') or row.get('drug_name')))].append((n, row))
    by_key = {(low(t['name']), t['drug']): t for t in db.recs['trial']}
    for (_, _), items in groups.items():
        n, head = items[0]
        errs = []
        if not head.get('name'):
            errs.append('试验名为空')
        drug, e = R.drug(head.get('drug'), head.get('drug_name'))
        if not drug:
            errs.append(e or f'找不到药物“{head.get("drug_name") or head.get("drug")}”')
        dis, e = R.disease(head.get('disease'))
        if not dis:
            errs.append(e or f'找不到疾病“{head.get("disease")}”')
        sub = None
        if dis and head.get('subtype'):
            sub, e = R.subtype(dis, head['subtype'])
            if e:
                errs.append(e)
        st = fuzzy(SET_MAP, head.get('setting'))
        if not st:
            errs.append(f'治疗线“{head.get("setting")}”不认识')
        ph = PHASE_M.get(low(head.get('phase'))) or fuzzy(PHASE_M, head.get('phase'))
        if not ph:
            errs.append(f'阶段“{head.get("phase")}”不认识')
        ts = TSTAT_M.get(low(head.get('status'))) or fuzzy(TSTAT_M, head.get('status'))
        if not ts:
            errs.append(f'结果状态“{head.get("status")}”不认识（可用：{", ".join(TSTAT_SYN)}）')
        rd, e = parse_date(head.get('readout'))
        if e:
            errs.append(e)
        eps = []
        for m, row in items:
            if not row.get('endpoint'):
                continue
            ep = {'name': row['endpoint']}
            if row.get('primary'):                 # 留空 = 不改（只补日期或备注的行不能把已有的“主要终点”冲掉）
                ep['primary'] = low(row.get('primary')) in ('yes', 'y', 'true', '1', '是', '主要')
            if low(row.get('arm')) in ('nr', 'not reached', '未达到', 'ne'):
                ep['arm_nr'] = True          # 试验组中位未达到：不填数值，页面画成越过刻度的箭头
                row = dict(row, arm='')
            for k in ('arm', 'control', 'diff', 'hr', 'ci_lo', 'ci_hi'):
                v, e = num(row.get(k))
                if e:
                    errs.append(f'第 {m} 行 {k}：{e}')
                elif v is not None:
                    ep[k] = v
            if None not in (ep.get('arm'), ep.get('control'), ep.get('diff')) and abs(ep['arm'] - ep['control'] - ep['diff']) > 0.15:
                errs.append(f'第 {m} 行 diff 与两组中位数之差不一致')   # diff 只在没公布两组中位数时单独填
            if ep.get('hr') is not None and not (0 < ep['hr'] < 5):
                errs.append(f'第 {m} 行 HR={ep["hr"]} 不合理')
            if ep.get('ci_lo') is not None and ep.get('ci_hi') is not None and not ep['ci_lo'] <= ep.get('hr', ep['ci_lo']) <= ep['ci_hi']:
                errs.append(f'第 {m} 行 置信区间与 HR 不一致')
            for k, src in (('unit', 'unit'), ('p', 'p'), ('note', 'ep_note')):
                if row.get(src):
                    ep[k] = row[src]
            if row.get('ep_date'):                  # 这个终点结果公布的日期（晚于首次读出时填，如后来的 OS）
                d, e = parse_date(row['ep_date'])
                if e:
                    errs.append(f'第 {m} 行 ep_date：{e}')
                else:
                    ep['date'] = d
            eps.append(ep)
        tags = {}                                   # 战场字段（可选）：和 tag-trials 同样的写法与核对
        if drug and dis and st:
            from . import arenas as AR
            a = AR.arena_of(db, {'dis': dis, 'sub': sub, 'setting': st})
            if head.get('cells'):
                c, e = AR.parse_cells(head['cells'])
                if e or not a:
                    errs.append(e or '写了 cells，但没有战场对应它的疾病 + 分型 + 治疗线')
                else:
                    errs += AR.cells_problems(a, c)
                    tags['cells'] = c
            for f in ('arm_rx', 'ctrl_rx'):
                if head.get(f):
                    r, e = AR.find_regimen(db, head[f])
                    errs += [e] if e else []
                    tags[f] = r
            for f in ('region', 'extra', 'expect', 'expect_note'):
                if head.get(f):
                    tags[f] = head[f]
            errs += AR.trial_problems(tags)
        if errs:
            rejected += 1
            rep.append(f'✗ 第 {n} 行起 {head.get("name")}：' + '；'.join(errs))
            continue
        partners = [p for p in (R.drug(x)[0] for x in re.split(r'[;；、+]', head.get('partners') or '') if norm(x)) if p]
        srcs = sorted({u for _, row in items for u in sources_of(row)})
        rec = {'name': head['name'], 'drug': drug, 'dis': dis, 'setting': st, 'phase': ph, 'status': ts}
        for k, v in (('nct', head.get('nct')), ('partners', sorted(set(partners)) or None), ('comparator', head.get('comparator')), ('sub', sub),
                     ('population', head.get('population')),
                     ('design', head.get('design')), ('readout', rd), ('note', head.get('note'))):
            if v not in (None, ''):
                rec[k] = v
        rec.update(tags)
        nv, _ = num(head.get('n'))
        if nv:
            rec['n'] = int(nv)
        if eps:
            rec['endpoints'] = eps
        rec['sources'] = [{'url': u} for u in srcs]
        rec['conf'] = 'C' if not srcs else ('A' if force and head.get('conf') == 'A' else 'B')
        rec['by'], rec['checked'] = by, today
        old = by_key.get((low(rec['name']), drug))
        if old:
            if old.get('conf') == 'A' and not force and old.get('endpoints') and eps and _ep_conflict(old['endpoints'], eps):
                rep.append(f'⚠ 第 {n} 行起 {rec["name"]} 与已核对（A）的结果不一致，未覆盖（核对后加 --force）')
                continue
            for k, v in rec.items():
                if k == 'endpoints':
                    old['endpoints'] = _merge_eps(old.get('endpoints') or [], v)
                elif k == 'sources':
                    seen = {s['url'] for s in old.get('sources') or []}
                    old['sources'] = (old.get('sources') or []) + [s for s in v if s['url'] not in seen]
                elif k != 'conf' and v not in (None, ''):
                    old[k] = v
            if old.get('conf') != 'A':
                old['conf'] = min(old.get('conf', 'C'), rec['conf'])
            upd.append(old['id']); rep.append(f'~ 第 {n} 行起 更新 {old["id"]}（{len(eps)} 个终点）')
        else:
            base = re.sub(r'[^A-Za-z0-9_.\-]', '_', slug(rec['name']) or 'trial')
            i, k = base, 2
            while i in db.idx['trial']:
                i = f'{base}.{k}'; k += 1
            rec = {'id': i, **rec}
            db.add('trial', rec); by_key[(low(rec['name']), drug)] = rec
            new.append(i); rep.append(f'+ 第 {n} 行起 新增 {i}（{len(eps)} 个终点）')
    return rep, new, upd, rejected


def _ep_conflict(a, b):
    idx = {low(e['name']): e for e in a}
    for e in b:
        o = idx.get(low(e['name']))
        if o:
            for k in ('hr', 'arm', 'control'):
                if o.get(k) is not None and e.get(k) is not None and abs(o[k] - e[k]) > 1e-6:
                    return True
    return False


def _merge_eps(a, b):
    out = {low(e['name']): dict(e) for e in a}
    for e in b:
        k = low(e['name'])
        out[k] = {**out.get(k, {}), **{kk: vv for kk, vv in e.items() if vv not in (None, '')}}
    return list(out.values())


# ---------------------------------------------------------------- 种子：已有的试验名与研究记录
RES = re.compile(r'(\d+(?:\.\d+)?)\s*(?:vs\.?|对比|比)\s*(\d+(?:\.\d+)?)\s*(mo|个月|月|%|kg|周)?', re.I)
HR = re.compile(r'HR\s*[=:：]?\s*(\d?\.\d+)(?:\s*[（(]\s*95%\s*CI\s*[:：]?\s*(\d?\.\d+)\s*[–\-~至]\s*(\d?\.\d+))?', re.I)
EPN = re.compile(r'(m?PFS|m?OS|ORR|pCR|EFS|DFS|iDFS|DoR|cORR|MFS|HbA1c|体重)', re.I)


def parse_result(metric, value):
    """研究记录里的一条结果文字 → 终点 {name, arm, control, unit, hr, ci_lo, ci_hi}（读不出就返回 None）。"""
    m = EPN.search(metric or '') or EPN.search(value or '')
    if not m:
        return None
    name = m.group(1)
    name = name[1:] if name.lower().startswith('m') and name[1:].upper() in ('PFS', 'OS') else name
    ep = {'name': name.upper() if name.lower() != '体重' else '体重', 'primary': '次要' not in (metric or '')}
    r = RES.search(value or '')
    if r:
        ep['arm'], ep['control'] = float(r.group(1)), float(r.group(2))
        unit = r.group(3) or ''
        ep['unit'] = {'个月': 'mo', '月': 'mo'}.get(unit, unit or ('%' if name.upper() in ('ORR', 'PCR') else ''))
    h = HR.search(value or '')
    if h:
        ep['hr'] = float(h.group(1))
        if h.group(2):
            ep['ci_lo'], ep['ci_hi'] = float(h.group(2)), float(h.group(3))
    return ep if len(ep) > 2 else None


def seed_trials(db):
    """返回 (新增数, 说明)：适应证里出现过的试验名 → 试验条目（结果待补）；研究记录里能读出的结果直接填上。"""
    have = {(low(t['name']), t['drug']) for t in db.recs['trial']}
    names = lambda s: [norm(x) for x in re.split(r'[;；]', s or '') if norm(x)]
    studies = {low(s['name']): s for s in db.recs['study']}
    added = 0
    for ix, nm in ((ix, nm) for ix in db.recs['indication'] for nm in names(ix.get('trialName'))):
        if (low(nm), ix['drug']) in have or len(nm) > 40 or '桥接' in nm:
            continue
        best = max([(ix.get(g) or {}).get('status') or '' for g in ('us', 'cn')], key=lambda s: {'approved': 5, 'accel': 4, 'filed': 3, 'p3': 2, 'failed': 1}.get(s, 0))
        st = {'approved': 'positive', 'accel': 'positive', 'filed': 'positive', 'failed': 'negative', 'withdrawn': 'negative', 'crl': 'mixed'}.get(best, 'ongoing')
        rec = {'name': nm, 'drug': ix['drug'], 'dis': ix['dis'], 'setting': ix['setting'], 'phase': 'p3', 'status': st}
        if ix.get('sub'):
            rec['sub'] = ix['sub']
        if ix.get('nct') and len(names(ix.get('trialName'))) == 1:
            rec['nct'] = ix['nct']
        if ix.get('partners'):
            rec['partners'] = ix['partners']
        s = studies.get(low(nm))
        eps = []
        if s:
            rec['study'] = s['id']
            for r in s.get('results') or []:
                ep = parse_result(r.get('metric'), r.get('value'))
                if ep:
                    eps.append(ep)
            if s.get('arms') and ' vs ' in s['arms']:
                rec['comparator'] = s['arms'].split(' vs ', 1)[1].strip()
        if eps:
            rec['endpoints'] = _merge_eps([], eps)
        rec['sources'] = ([{'url': x['url']} for x in (s or {}).get('sources') or [] if x.get('url')] or ix.get('sources') or [])[:3]
        rec['conf'] = 'B' if eps and rec['sources'] else 'C'
        rec['by'], rec['note'] = 'seed', '由适应证的关键试验名生成' + ('；结果取自研究记录' if eps else '；结果待补')
        base = re.sub(r'[^A-Za-z0-9_.\-]', '_', slug(nm) or 'trial')
        i, k = base, 2
        while i in db.idx['trial']:
            i = f'{base}.{k}'; k += 1
        db.add('trial', {'id': i, **rec})
        have.add((low(nm), ix['drug']))
        added += 1
    with_res = sum(1 for t in db.recs['trial'] if t.get('endpoints'))
    return added, f'试验共 {len(db.recs["trial"])} 项，其中 {with_res} 项已有结构化结果'


# ---------------------------------------------------------------- 调研任务书
DEAL_BRIEF = """# 调研任务书：{title} · 药物权益

> 生成于 {today}，由 `python3 pyr.py brief-deals` 生成。交给调研者（人或模型），结果用 `python3 pyr.py import-deals 结果.csv --by <调研者>` 导入。

## 要做什么
列出下面这些公司的药物上**所有对外或引进的权益交易**：授权许可（含对外授权、引进）、共同开发、共同商业化、收购、选择权、推广经销、特许权使用费交易。
重点是两类权益：**研发权益**（谁负责、谁拥有哪些地区的开发权）与**商业化权益**（哪些地区由谁卖、怎么分成）。终止的交易也要写（状态写 terminated）。

## 输出格式（CSV，第一行表头）
| 列 | 写法 |
|---|---|
| drug | 下方清单里的药物 id（没有的写通用名，并在 drug_name 写中文名） |
| licensor | 权益出让方（通常是原研），写下方公司 id 或公司英文名 |
| licensee | 权益受让方 / 合作方 |
| type | {types} |
| territory | 受让方拿到的地区，多个用分号：{terrs} |
| rights | 受让方拿到的权益，多个用分号：dev（研发）; mfg（生产）; comm（商业化） |
| date | 签约日期 YYYY-MM-DD |
| status | active / pending / terminated |
| upfront / milestones / currency | 首付款、里程碑总额（单位：百万），币种 USD / CNY / EUR |
| royalty | 销售分成的原文描述，如“两位数梯度分成” |
| disease | 只限某疾病时填疾病 id |
| sources | 来源链接（公司公告、交易所披露、SEC 8-K、新闻稿），多个用 ` | ` 隔开 |
| note | 不确定之处 |

规则：每行必须有来源；金额以公告为准，不要估算；同一药物在不同地区分别授权给不同公司时分成多行。

## 公司
{companies}

## 这些公司的药物
{drugs}

## 已有的交易（{n} 笔；请核对并补充）
{existing}
"""

TRIAL_BRIEF = """# 调研任务书：{title} · 关键临床结果

> 生成于 {today}，由 `python3 pyr.py brief-trials` 生成。结果用 `python3 pyr.py import-trials 结果.csv --by <调研者>` 导入。

## 要做什么
补齐下面每项试验的**主要终点与关键次要终点的结果**，并补充清单里没有、但对同类比较重要的 III 期试验（同疾病、同分型、同治疗线）。
页面会把同一“疾病 × 分型 × 治疗线 × 终点”的试验排在一起比较（风险比和中位数），所以终点名、单位要统一。

## 输出格式（CSV，一行一个终点；同一试验多行，试验信息每行重复）
| 列 | 写法 |
|---|---|
| name | 试验名，如 FLAURA |
| nct | NCT 号 |
| drug | 试验药 id（清单里有的用 id） |
| partners | 联合用药，分号隔开 |
| comparator | 对照组原文，如“吉非替尼或厄洛替尼” |
| disease / subtype / setting | 疾病 id / 分型 key / 治疗线（{settings}） |
| population | 人群，如“非鳞 NSCLC，PD-L1 不限”“PD-L1 TPS ≥1%” |
| phase | p3 / p2 / p2p3 |
| design / n | 设计、入组人数 |
| status | positive（达到主要终点）/ mixed / negative / ongoing / terminated |
| readout | 主要结果公布日期 |
| endpoint | PFS / OS / ORR / pCR / EFS / DFS / DoR / HbA1c / 体重 …（统一用这些写法） |
| primary | 是否主要终点：yes / no |
| arm / control / unit | 试验组、对照组数值和单位（mo 月、% 百分比、kg、pp 百分点）；中位未达到写 NR |
| ep_date | 这个终点的结果哪天公布（比如 OS 晚于 PFS 公布时填）；不填 = 试验首次读出日期 |
| diff | 只公布了“中位数延长 X 个月”、没公布两组各自中位数时，填 X；两组都有时留空 |
| hr / ci_lo / ci_hi / p | 风险比与 95% 置信区间、p 值 |
| ep_note | 这个终点的说明（剂量组、第几周、哪次分析） |
| note | 整个试验的说明 |
| sources | 来源：期刊论文、会议摘要、公司公告、ClinicalTrials.gov |
| cells | （可选，有临床战场时）按入组条件覆盖的病人格子，如 `pdl1=low,high; hist=nsq`；全部覆盖写 `all`。轴和值见 data/arenas.json |
| arm_rx / ctrl_rx | （可选）试验组 / 对照组方案的归类 id（data/regimens.json），同一对照写同一个 id |
| region | （可选）入组地区：global / cn / asia / us / eu / jp |
| expect / expect_note | （进行中的试验）预计读出：YYYY-MM / YYYY-Q1…Q4 / YYYY-H1、H2 / >YYYY，并写明口径（如“ClinicalTrials.gov 预计主要完成日期”“申办方：H1 2027”）；没公布就只写 expect_note |

规则：数值只抄原文，不换算；中位数未达到写 note “未达到”并留空数值；同一终点有多次分析时写最新的正式分析并在 note 注明数据截止日期。

## 已有的试验（{n} 项）
{existing}
"""


def brief_deals(db, company_ids, title=''):
    T = db.taxonomy
    cos = [c for c in db.recs['company'] if c['id'] in company_ids]
    drugs = [r for r in db.recs['drug'] if any(x.get('c') in company_ids for x in r.get('cos') or [])]
    ex = [d for d in db.recs['deal'] if d['licensor'] in company_ids or d['licensee'] in company_ids]
    return DEAL_BRIEF.format(
        title=title or '、'.join(c['name'] for c in cos), today=datetime.date.today().isoformat(),
        types=' / '.join(f'{x["id"]}（{x["name"]}）' for x in T['dealtypes']), terrs='; '.join(f'{x["id"]}（{x["name"]}）' for x in T['territories']),
        companies='\n'.join(f'- `{c["id"]}` {c["name"]}' + (f'（{c["en"]}）' if c.get('en') else '') for c in cos),
        drugs='| id | 名称 | 英文 | 阶段 | 公司角色 |\n|---|---|---|---|---|\n' + '\n'.join(
            f'| `{r["id"]}` | {r["name"]} | {r.get("en") or ""} | {r.get("phase")} | {"、".join((x.get("c") or "") + ":" + (x.get("role") or "") for x in r.get("cos") or [])} |' for r in drugs),
        n=len(ex), existing='\n'.join(f'- `{d["drug"]}` {d["licensor"]} → {d["licensee"]} · {d["type"]} · {"/".join(d["territory"])} · {d.get("date", "")}' for d in ex) or '（无）')


def brief_trials(db, dis_ids, title=''):
    T = db.taxonomy
    ex = [t for t in db.recs['trial'] if t['dis'] in dis_ids]
    lines = []
    for t in sorted(ex, key=lambda t: (t['dis'], t.get('sub') or '', t['setting'], t['name'])):
        eps = '；'.join(f'{e["name"]}{" " + str(e.get("hr")) if e.get("hr") is not None else ""}' for e in t.get('endpoints') or []) or '结果待补'
        lines.append(f'- {t["name"]} · `{t["drug"]}` · {t.get("sub") or t["dis"]} · {t["setting"]} · {t["status"]} · {eps}')
    return TRIAL_BRIEF.format(title=title or '、'.join(dis_ids), today=datetime.date.today().isoformat(),
                              settings=' / '.join(x['id'] for x in T['settings']), n=len(ex), existing='\n'.join(lines) or '（无）')
