"""公司管线（pipe）与季度变化（pipechange）。

- 一条管线条目 = 公司 × 资产 × 适应证（× 地区），记当前阶段、机制、领域、合作方、首次 / 最近出现的季度和来源。
- import_pipeline：导入一家或几家公司的管线。snapshot=True 表示文件是这家公司这一期公布的完整管线
  （大公司每季度的管线文件）：上一期有、这一期没有的条目记为“移出”。snapshot=False 用于零星更新
  （例如用户在对话里告诉的小公司变化）：只新增或修改，移出要在 status 列写 removed。
- 每次导入和上一期比较，变化（新进入、阶段推进、退回、移出、重新出现）记进 pipechange，页面上按季度列出。
- 资产按通用名、代码、商品名对到已有药物；适应证按名称对到已有疾病。对不上的照样记下（管线条目不要求是金字塔里的药物）。
外部来的每一行都要过核对：公司必须已有，阶段写法必须认识，没有来源链接的只能记 conf=C。
"""
import datetime
import re

from .indications import Resolver, low, norm, slug
from .deals_trials import companies, find_company, sources_of

PIPE_COLS = ['company', 'asset', 'code', 'inn', 'brand', 'drug', 'indication', 'disease', 'phase', 'region', 'mechanism', 'modality',
             'area', 'partner', 'since', 'status', 'source', 'source_title', 'source_kind', 'conf', 'note', 'event']
PHASE_ORDER = ['preclin', 'p1', 'p2', 'p3', 'filed', 'approved']
PIPE_PHASE = [
    ('approved', r'^(?:approved|launched|marketed|上市|已上市|获批|已获批)$|^(?:p4|phase\s*(?:4|iv)(?![0-9iv])|(?:iv|4|四)\s*期)'),
    ('filed', r'^(?:filed|submitted|submission|registration|under review|regulatory review|nda|bla|maa|申报|申报中|已申报|上市申请|nda/bla)'),
    ('p3', r'^(?:p3|phase\s*(?:3|iii)(?![0-9i])|(?:iii|3|三)\s*期)'),
    ('p2', r'^(?:p2|phase\s*(?:2|ii)(?![0-9i])|(?:ii|2|二)\s*(?:/\s*(?:iii|3)\s*)?期)'),
    ('p1', r'^(?:p1|phase\s*(?:1|i)(?![0-9i])|(?:i|1|一)\s*(?:/\s*(?:ii|2)\s*)?期|phase\s*0)'),
    ('preclin', r'^(?:preclin|preclinical|ind-enabling|discovery|临床前)'),
]
# 期间里写的 “Phase 2/3”“I/II 期” 取较低的阶段（保守），原文写在 note 里方便核对
MOD_SYN = {'sm': ['small molecule', 'sm', '小分子'], 'pep': ['peptide', 'pep', '多肽'], 'ab': ['antibody', 'mab', 'monoclonal antibody', 'bispecific', 'protein', 'biologic', 'ab', '抗体', '双抗', '蛋白'],
           'adc': ['adc', 'antibody-drug conjugate', 'antibody drug conjugate', '偶联'], 'na': ['sirna', 'rnai', 'antisense', 'oligonucleotide', 'aso', 'na', '寡核苷酸'],
           'mrna': ['mrna'], 'gene': ['gene therapy', 'gene editing', 'aav', 'gene', '基因治疗', '基因编辑'], 'cell': ['cell therapy', 'car-t', 'car t', 'cell', '细胞治疗'],
           'rad': ['radioligand', 'radiopharmaceutical', 'rlt', 'rad', '放射性']}
AREA_RULES = [  # (领域, 适应证或公司写的领域里出现的词)；先看适应证（更具体），再看公司的领域；血液肿瘤归肿瘤
    ('onc', r'oncolog|cancer|tumou?r|carcinoma|lymphoma|leuka?emia|myeloma|melanoma|sarcoma|glioma|nsclc|sclc|neoplas|myelodysplastic|肿瘤|癌|瘤|白血病|淋巴'),
    ('meta', r'metabol|diabet|obes|weight|mash|nash|steatohep|lipodystroph|hypoglyc|代谢|糖尿病|肥胖|减重|脂肪肝'),
    ('cv', r'cardi|heart|hypertens|lipid|cholesterol|atheroscl|thromb|stroke|amyloid cardiomyopathy|lp\(a\)|心血管|心衰|高血压|血脂|血栓'),
    ('neuro', r'neuro|alzheimer|parkinson|schizophren|depress|psychiat|epilep|migraine|pain|sclerosis lateral|als\b|huntington|神经|精神|阿尔茨海默|帕金森|抑郁|癫痫|偏头痛|疼痛'),
    ('inf', r'infect|vaccin|virus|viral|hiv|hepatitis b|hbv|rsv|influenza|covid|bacteria|antibiot|fung|感染|疫苗|病毒|乙肝|流感'),
    ('imm', r'immun|inflamm|respirat|asthma|copd|dermatitis|psoria|lupus|arthritis|colitis|crohn|ibd|urticaria|sjögren|sjogren|myasthenia|免疫|炎|呼吸|哮喘|银屑病|狼疮|关节炎'),
    ('rare', r'rare|hemat|haemat|hemophil|haemophil|sickle|thalass|anemia|anaemia|pnh|duchenne|fabry|gaucher|罕见|血友病|贫血|血液'),
]
STATUS_SYN = {'active': ['', 'active', 'ongoing', '在研', '进行中'], 'removed': ['removed', 'discontinued', 'stopped', 'terminated', '移出', '终止', '停止', '撤出']}
KIND_ZH = {'new': '新进入管线', 'up': '阶段推进', 'down': '阶段退回', 'removed': '移出管线', 'back': '重新出现', 'event': '研发事件'}
EVENTS = {'approval': '获批', 'filing': '递交上市申请', 'readout+': '读出达标', 'readout-': '读出未达标', 'start': '启动试验',
          'stop': '终止', 'other': '其他'}
SRC_KINDS = ('company', 'sec', 'ctgov', 'report', 'manual')


ROMAN = str.maketrans({'Ⅰ': 'I', 'Ⅱ': 'II', 'Ⅲ': 'III', 'Ⅳ': 'IV'})


def phase_of(s):
    t = low((s or '').translate(ROMAN))
    for pid, rx in PIPE_PHASE:
        if re.search(rx, t, re.I):
            return pid
    return None


def mod_of(s):
    t = low(s)
    if not t:
        return None
    for mid, arr in MOD_SYN.items():
        if t in [low(a) for a in arr]:
            return mid
    for mid in ('adc', 'mrna', 'rad', 'cell', 'gene', 'na', 'pep', 'sm', 'ab'):        # 顺序：先认更具体的
        if any(low(a) in t for a in MOD_SYN[mid]):
            return mid
    return None


def area_of(*texts):
    for t in texts:
        t = low(t)
        if not t:
            continue
        for aid, rx in AREA_RULES:
            if re.search(rx, t, re.I):
                return aid
    return 'other'


def asset_names(row):
    """资产的候选名：通用名、代码、商品名，以及 asset 列里括号、斜杠分开的各部分。"""
    out = []
    for k in ('inn', 'code', 'brand', 'asset'):
        v = norm(row.get(k))
        if v:
            out.append(v)
            out += [norm(x) for x in re.split(r'[()（）/,，;；+]', v) if norm(x) and norm(x) != v]
    return list(dict.fromkeys(out))


def asset_key(row, drug, known):
    """同一个资产每期写法可能不同（这期只写代码，下期写“通用名（代码）”）：对到金字塔药物的用药物 id；
    否则只要任何一个名字（通用名、代码、商品名、括号内外各部分）和这家公司已有条目相同，就沿用那个键。"""
    if drug:
        return drug
    for nm in asset_names(row):
        if low(nm) in known:
            return known[low(nm)]
    first = re.split(r'[()（）/,，;；]', norm(row.get('asset')) or '')[0]
    return slug(norm(row.get('inn')) or norm(row.get('code')) or first or norm(row.get('asset')))


def known_names(db, co):
    out = {}
    for p in db.recs['pipe']:
        if p['co'] == co:
            k = p['id'].split('.')[1]
            for nm in asset_names(p):
                out.setdefault(low(nm), k)
    return out


def item_id(co, akey, ind, region):
    return '.'.join(x for x in (co, akey, slug(ind)[:40], slug(region) if region else '') if x)


def _rank(p):
    return PHASE_ORDER.index(p) if p in PHASE_ORDER else -1


def import_pipeline(db, rows, by='', as_of='', snapshot=False, force=False, scope=''):
    """返回 (报告行, 新增 ids, 更新 ids, 拒绝数)。只改内存，由调用方保存。
    snapshot：这份文件是这家公司这一期的完整管线（scope 给出时只对同一来源系列的条目算移出）；
    已获批的条目从清单里消失不算移出（公司表格通常只列“近期获批”）。
    带 event 列的行是研发事件（获批、递交、读出、终止…）：只记进变化，不新建、不改条目。"""
    scope = norm(scope)
    R, cm = Resolver(db), companies(db)
    today = datetime.date.today().isoformat()
    as_of = norm(as_of) or today
    rep, new, upd, rejected = [], [], [], 0
    seen = {}                                   # 公司 -> 这次出现的条目 id
    changes = []
    by_id = {p['id']: p for p in db.recs['pipe']}
    had = {p['co'] for p in db.recs['pipe']}     # 导入前已有管线的公司；没有的是第一次导入
    known = {}                                  # 公司 -> {资产的各个名字: 键}
    events = []
    this_run, orig = {}, {}                     # 这次导入已经处理过的条目；它们导入前的阶段
    for n, row in enumerate(rows, start=2):
        row = {k: norm(v) for k, v in row.items()}
        if row.get('event'):
            ev = _event(db, cm, row, n, as_of, by, R, known)
            if isinstance(ev, str):
                rejected += 1
                rep.append(ev)
            else:
                events.append(ev)
            continue
        errs = []
        co, e = find_company(db, cm, row.get('company'), False)
        if e:
            errs.append(e)
        if not (row.get('asset') or row.get('inn') or row.get('code')):
            errs.append('asset / inn / code 至少填一个')
        ind = row.get('indication') or ''
        if not ind:
            errs.append('indication 为空')
        ph = phase_of(row.get('phase'))
        if not ph:
            errs.append(f'阶段“{row.get("phase")}”不认识（可用：Phase 1/2/3、Registration / Filed、Approved、临床前，或 I/II/III 期）')
        st = next((k for k, arr in STATUS_SYN.items() if low(row.get('status')) in [low(a) for a in arr]), None)
        if st is None:
            errs.append(f'status“{row.get("status")}”不认识（active / removed）')
        kind = low(row.get('source_kind')) or ('manual' if not row.get('source') else 'company')
        if kind not in SRC_KINDS:
            errs.append(f'source_kind“{row.get("source_kind")}”不认识（可用：{" / ".join(SRC_KINDS)}）')
        urls = sources_of({'sources': row.get('source')})
        conf = (row.get('conf') or '').upper() or ('A' if urls and kind == 'company' else 'B' if urls else 'C')
        if conf not in ('A', 'B', 'C'):
            errs.append(f'conf“{row.get("conf")}”不对（A / B / C）')
        if conf in ('A', 'B') and not urls:
            errs.append('标为 A / B 却没有来源链接')
        if errs:
            rejected += 1
            rep.append(f'第 {n} 行 拒绝：' + '；'.join(errs))
            continue
        region = row.get('region') or ''
        drug = row.get('drug') if row.get('drug') and db.get('drug', row.get('drug')) else None
        if not drug:
            drug = R.drug(*asset_names(row))[0]
        if co not in known:
            known[co] = known_names(db, co)
        akey = asset_key(row, drug, known[co])
        for nm in asset_names(row):
            known[co].setdefault(low(nm), akey)
        iid = item_id(co, akey, ind, region)
        dis = None
        if row.get('disease'):
            dis = R.disease(row['disease'])[0]
        if not dis:
            dis = R.disease(ind)[0]
        if not snapshot and iid not in by_id and dis:
            # 零星更新（季报、对话）常换个写法说同一个适应证（“obesity”与“Obesity(1)”）：同一资产、同一疾病、同一地区的已有条目就算同一条。
            # 整期导入不这样合并：同一张表里“一线乳腺癌”“辅助乳腺癌”是两条。
            same = [p['id'] for p in db.recs['pipe'] if p['co'] == co and p['id'].split('.')[1] == akey and p.get('dis') == dis
                    and (p.get('region') or '') == region]
            if len(same) == 1:
                iid = same[0]
        rec = {'id': iid, 'co': co, 'asset': row.get('asset') or row.get('inn') or row.get('code'), 'code': row.get('code') or '', 'inn': row.get('inn') or '',
               'brand': row.get('brand') or '', 'drug': drug, 'ind': ind, 'dis': dis, 'phase': ph, 'region': region, 'mech': row.get('mechanism') or '',
               'mod': mod_of(row.get('modality')) or mod_of(row.get('mechanism')), 'area': row.get('area') or '',
               'areaId': area_of(ind, row.get('area'), row.get('mechanism')), 'partner': row.get('partner') or '', 'since': row.get('since') or '',
               'status': st, 'src': {'url': urls[0] if urls else '', 'title': row.get('source_title') or '', 'date': as_of, 'kind': kind},
               'conf': conf, 'by': by, 'checked': today, 'note': row.get('note') or '', 'scope': scope if snapshot else ''}
        if re.search(r'/', row.get('phase') or ''):
            rec['note'] = ('；'.join(x for x in (rec['note'], f'原文阶段：{row.get("phase")}') if x))
        rec = {k: v for k, v in rec.items() if v not in (None, '')}
        if iid in this_run:
            # 同一份文件里同一条出现两次（例如既在 II 期表又在 III 期表）：取较高的阶段，不算变化
            cur = this_run[iid]
            if _rank(ph) > _rank(cur.get('phase')):
                cur['phase'] = ph
                was, back = orig[iid]
                changes[:] = [c for c in changes if c[1] != iid]
                if was is None:
                    changes.append((co, iid, cur, 'new', None, ph))
                elif back:
                    changes.append((co, iid, cur, 'back', None, ph))
                elif was != ph:
                    changes.append((co, iid, cur, 'up' if _rank(ph) > _rank(was) else 'down', was, ph))
            continue
        old = by_id.get(iid)
        if old and old.get('conf') == 'A' and conf == 'C' and not force:     # 有来源的新消息可以更新官方条目，没来源的不行
            rep.append(f'第 {n} 行 跳过：{iid} 已有官方来源（A），这一行没有来源（C）；确实要覆盖加 --force')
            continue
        if st == 'removed':
            if old and old.get('status') != 'removed':
                old.update(status='removed', removed=as_of, checked=today)
                changes.append((co, iid, old, 'removed', old.get('phase'), None))
                upd.append(iid)
            continue
        seen.setdefault(co, set()).add(iid)
        if old:
            rec['ind'] = old.get('ind', rec['ind']) if iid != item_id(co, akey, ind, region) else rec['ind']   # 按疾病合并的：保留原来的写法
            was, back = old.get('phase'), old.get('status') == 'removed'
            orig[iid] = (was, back)
            rec['first'] = old.get('first') or as_of
            rec['last'] = as_of
            merged = {k: v for k, v in old.items() if k != 'removed'}     # 这一行没写的字段（代码、机制、合作方…）沿用原来的
            merged.update(rec)
            old.clear()
            old.update(merged)
            this_run[iid] = old
            if back:
                changes.append((co, iid, old, 'back', None, ph))
            elif was != ph:
                changes.append((co, iid, old, 'up' if _rank(ph) > _rank(was) else 'down', was, ph))
            upd.append(iid)
        else:
            rec['first'] = rec['last'] = as_of
            orig[iid] = (None, False)
            db.add('pipe', rec)
            by_id[iid] = rec
            this_run[iid] = rec
            changes.append((co, iid, rec, 'new', None, ph))
            new.append(iid)
    if snapshot:
        for co, ids in seen.items():
            for p in db.recs['pipe']:
                if p['co'] == co and p['id'] not in ids and p.get('status') != 'removed' and p.get('phase') != 'approved' \
                        and (not scope or p.get('scope', '') == scope):
                    p.update(status='removed', removed=as_of, checked=today)
                    changes.append((co, p['id'], p, 'removed', p.get('phase'), None))
                    upd.append(p['id'])
    first_import = {co for co in seen if co not in had}
    counts = {}
    for ev in events:
        ev['id'] = f'{ev["co"]}.{as_of}.{len([c for c in db.recs["pipechange"] if c["co"] == ev["co"] and c["as_of"] == as_of]) + 1}'
        db.add('pipechange', ev)
        counts['event'] = counts.get('event', 0) + 1
    for co, iid, p, kind, a, b in changes:
        if kind == 'new' and co in first_import:
            continue                            # 第一次导入这家公司：不把整张管线记成“新进入”
        k = f'{co}.{as_of}.{len([c for c in db.recs["pipechange"] if c["co"] == co and c["as_of"] == as_of]) + 1}'
        db.add('pipechange', {k2: v for k2, v in {'id': k, 'co': co, 'as_of': as_of, 'pipe': iid, 'asset': p.get('asset'), 'ind': p.get('ind'),
                                                   'kind': kind, 'from': a, 'to': b, 'src': (p.get('src') or {}).get('url', '')}.items() if v})
        counts[kind] = counts.get(kind, 0) + 1
    if counts:
        rep.append('变化：' + '，'.join(f'{KIND_ZH[k]} {v}' for k, v in counts.items()))
    if first_import:
        rep.append('第一次导入（不记“新进入”）：' + '、'.join(sorted(first_import)))
    matched = sum(1 for i in new + upd if (by_id.get(i) or {}).get('drug'))
    if new or upd:
        rep.append(f'对到已有药物 {matched} / {len(set(new + upd))} 条')
    return rep, new, sorted(set(upd)), rejected


def _event(db, cm, row, n, as_of, by, R, known):
    """一行研发事件 -> pipechange 记录（或拒绝原因）。对得上已有条目（同一资产、同一适应证）就连上。"""
    errs = []
    co, e = find_company(db, cm, row.get('company'), False)
    if e:
        errs.append(e)
    if not (row.get('asset') or row.get('inn') or row.get('code')):
        errs.append('asset / inn / code 至少填一个')
    ev = low(row.get('event'))
    if ev not in EVENTS:
        errs.append(f'event“{row.get("event")}”不认识（可用：{" / ".join(EVENTS)}）')
    ph = phase_of(row.get('phase')) if row.get('phase') else None
    if row.get('phase') and not ph:
        errs.append(f'阶段“{row.get("phase")}”不认识')
    if errs:
        return f'第 {n} 行 拒绝：' + '；'.join(errs)
    drug = R.drug(*asset_names(row))[0]
    if co not in known:
        known[co] = known_names(db, co)
    akey = asset_key(row, drug, known[co])
    ind = row.get('indication') or ''
    iid = item_id(co, akey, ind, row.get('region') or '') if ind else None
    pipe = iid if iid and db.get('pipe', iid) else None
    if not pipe and ind:
        pipe = item_id(co, akey, ind, '') if db.get('pipe', item_id(co, akey, ind, '')) else None
    urls = sources_of({'sources': row.get('source')})
    rec = {'co': co, 'as_of': as_of, 'pipe': pipe, 'asset': row.get('asset') or row.get('inn') or row.get('code'), 'ind': ind,
           'kind': 'event', 'event': ev, 'to': ph, 'region': row.get('region') or '', 'src': urls[0] if urls else '',
           'note': row.get('note') or ''}
    return {k: v for k, v in rec.items() if v}


def summary(db, co):
    """一家公司的管线概况：按阶段计数、按领域计数、最近一期的变化。"""
    items = [p for p in db.recs['pipe'] if p['co'] == co and p.get('status') != 'removed']
    by_phase = {ph: sum(1 for p in items if p['phase'] == ph) for ph in PHASE_ORDER}
    by_area = {}
    for p in items:
        by_area[p.get('areaId', 'other')] = by_area.get(p.get('areaId', 'other'), 0) + 1
    ch = [c for c in db.recs['pipechange'] if c['co'] == co]
    last = max((c['as_of'] for c in ch), default=None)
    assets = len({p.get('drug') or slug(p.get('inn') or p.get('code') or p['asset']) for p in items})
    return {'items': len(items), 'assets': assets, 'by_phase': by_phase, 'by_area': by_area,
            'as_of': max((p.get('last', '') for p in items), default=None), 'changes_as_of': last,
            'changes': [c for c in ch if c['as_of'] == last]}
