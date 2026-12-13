"""适应证层：药物 × 疾病（分型）× 治疗线 × 联合用药 × 美国/中国状态 × 关键试验 × 来源。

- import_rows：把外部调研结果（CSV / JSON，例如本地 ChatGPT 的输出）校验后并入 data/indications.json
- sync：把适应证同步回药物的 inds（药物由此接到金字塔顶层）和 phase
- brief：按疾病生成调研任务书（带当前可用的 id 清单），交给任何调研者
"""
import csv, datetime, hashlib, io, json, os, re
from collections import defaultdict
from .store import key_of
from pathlib import Path
import sys

_repo = Path(__file__).resolve().parents[2]
if (_repo / "master/bridge.py").exists():
    if str(_repo) not in sys.path:
        sys.path.insert(0, str(_repo))
    from master.bridge import LegacyDrugs
else:
    LegacyDrugs = None

COLS = ['drug', 'drug_name', 'drug_en', 'drug_mod', 'disease', 'disease_name', 'disease_area', 'subtype', 'setting', 'population',
        'partners', 'partners_text', 'us_status', 'us_date', 'cn_status', 'cn_date', 'trial', 'nct', 'sources', 'conf', 'note']
OFFICIAL = ('fda.gov', 'nmpa.gov.cn', 'cde.org.cn', 'clinicaltrials.gov', 'chictr.org.cn', 'ema.europa.eu', 'nejm.org', 'thelancet.com',
            'jamanetwork.com', 'ascopubs.org', 'annalsofoncology.org', 'nature.com', 'sec.gov', 'cninfo.com.cn', 'hkexnews.hk',
            'accessdata.fda.gov', 'dailymed.nlm.nih.gov', 'nih.gov', 'pmda.go.jp', 'gov.cn', 'businesswire.com', 'prnewswire.com')

SETTING_SYN = {
    'neoadj': ['neoadjuvant', 'neo-adjuvant', '新辅助', '术前'],
    'periop': ['perioperative', 'peri-operative', '围手术期', '围术期'],
    'adj': ['adjuvant', '辅助', '术后辅助'],
    'consol': ['consolidation', 'post-crt', 'after chemoradiation', '巩固', '放化疗后'],
    'l1': ['1l', 'first-line', 'first line', 'frontline', 'treatment-naive', 'untreated', '一线', '初治'],
    'maint': ['maintenance', '维持'],
    'l2': ['2l', '2l+', 'second-line', 'second line', 'previously treated', 'pretreated', 'refractory', 'relapsed', '二线', '经治', '后线'],
    'l3': ['3l', '3l+', 'third-line', 'third line', 'later-line', '三线', '三线及以后'],
    'any': ['any', 'unspecified', 'not specified', '未限定', '不限'],
    'tx': ['treatment', 'treat', 'management', 'chronic weight management', 'glycemic control', '治疗', '体重管理', '血糖控制'],
    'risk': ['risk reduction', 'cv risk reduction', 'cardiovascular risk reduction', 'outcomes', '风险降低', '降低风险', '心血管获益'],
    'prev': ['prevention', 'prophylaxis', '预防'],
}
STATUS_SYN = {
    'approved': ['approved', 'full approval', 'regular approval', 'traditional approval', 'marketed', '已批准', '批准', '获批', '常规批准', '上市'],
    'accel': ['accelerated', 'accelerated approval', 'conditional', 'conditional approval', '加速批准', '附条件批准', '有条件批准'],
    'filed': ['filed', 'submitted', 'nda', 'bla', 'snda', 'sbla', 'under review', 'accepted', 'pdufa', '已申报', '申报', '受理', '审评中', '递交'],
    'p3': ['p3', 'phase 3', 'phase iii', 'ph3', 'iii期', 'iii 期', '3期', '三期', 'phase 3 positive', 'phase 3 ongoing'],
    'failed': ['failed', 'negative', 'missed', '失败', '阴性', '未达主要终点'],
    'withdrawn': ['withdrawn', 'voluntarily withdrawn', '撤回', '撤市', '退市'],
    'crl': ['crl', 'complete response letter', 'rejected', 'not approved', '不予批准', '未获批'],
    'none': ['none', 'n/a', 'na', '-', '—', '无', '未开展', '未申报', ''],
}


def official(url):
    """来源是不是官方网站：监管机构、试验登记、期刊、交易所披露，或药企自己的网站（域名里有公司名的常见写法）。"""
    host = re.sub(r'^https?://', '', str(url or '')).split('/')[0].lower()
    if any(host == d or host.endswith('.' + d) for d in OFFICIAL):
        return True
    return bool(re.search(r'(pharma|bio|therapeutics|lilly|novonordisk|merck|msd|pfizer|astrazeneca|roche|novartis|gsk|sanofi|bms|abbvie|amgen|gilead|'
                          r'takeda|daiichisankyo|astellas|bayer|boehringer|jnj|janssen|beigene|beone|innovent|hengrui|hansoh|akeso|zailab|hutch-med|'
                          r'cspc|sinobiopharm|kelun|junshi|remegen)', host))


def norm(s):
    return re.sub(r'\s+', ' ', str(s or '')).strip()


def low(s):
    return norm(s).lower()


def build_syn(table):
    m = {}
    for k, arr in table.items():
        m[k] = k
        for a in arr:
            m[low(a)] = k
    return m


SET_MAP, STA_MAP = build_syn(SETTING_SYN), build_syn(STATUS_SYN)
NOISE = re.compile(r'\b(fda|nmpa|us|usa|cn|china|ema)\b|美国|中国|国家药监局|[()（）:：,，.。]', re.I)


def fuzzy(m, s):
    """先精确匹配；再去掉“FDA / 美国”等前缀；最后按包含关系取最长的同义词。"""
    k = low(s)
    if k in m:
        return m[k]
    k2 = low(NOISE.sub(' ', k))
    if k2 in m:
        return m[k2]
    for syn in sorted((x for x in m if len(x) >= 2), key=len, reverse=True):
        if syn in k2:
            return m[syn]
    return None


def parse_date(s):
    s = norm(s)
    if not s:
        return None, None
    s2 = s.replace('/', '-').replace('.', '-').replace('年', '-').replace('月', '-').replace('日', '').strip('-')
    m = re.match(r'^(\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?$', s2)
    if not m:
        for fmt in ('%b %d, %Y', '%B %d, %Y', '%d %b %Y', '%d %B %Y', '%b %Y', '%B %Y'):
            try:
                d = datetime.datetime.strptime(s, fmt)
                return (d.strftime('%Y-%m-%d') if '%d' in fmt else d.strftime('%Y-%m')), None
            except ValueError:
                pass
        return None, f'日期“{s}”看不懂（写 YYYY、YYYY-MM 或 YYYY-MM-DD）'
    y, mo, d = m.groups()
    out = y + (f'-{int(mo):02d}' if mo else '') + (f'-{int(d):02d}' if d else '')
    if not (1900 < int(y) < 2100) or (mo and not 1 <= int(mo) <= 12) or (d and not 1 <= int(d) <= 31):
        return None, f'日期“{s}”不合法'
    return out, None


def year_of(d):
    return int(d[:4]) if d else None


# ------------------------------------------------------------------ 名称解析
class Resolver:
    def __init__(self, db):
        self.db = db
        al = db.aliases.get('ids', {})
        self.master = LegacyDrugs("pyramid_drugs", (r["id"] for r in db.recs["drug"])) if LegacyDrugs else None
        self.drug_names = defaultdict(set)
        for r in db.recs['drug']:
            for nm in (r.get('id'), r.get('name'), r.get('en'), r.get('asset')):
                if nm:
                    self.drug_names[low(nm)].add(r['id'])
        for old, new in al.get('drug', {}).items():
            self.drug_names[low(old)].add(new)
        self.dis_names = defaultdict(set)
        for k in ('disease', 'catalog'):
            for r in db.recs[k]:
                for nm in (r.get('id'), r.get('name'), r.get('en')):
                    if nm:
                        self.dis_names[low(nm)].add((k, r['id']))
            for old, new in al.get(k, {}).items():
                self.dis_names[low(old)].add((k, new))

    def drug(self, *cands, company=None):
        for c in cands:
            if not norm(c):
                continue
            hit = set(self.drug_names.get(low(c), ()))
            if self.master:
                co = self.master.maps.get("pyramid_companies", {}).get(company)
                hit.update(self.master.resolve(c, co))
            if len(hit) == 1:
                return next(iter(hit)), None
            if len(hit) > 1:
                return None, f'“{c}”对应多个药物：{", ".join(sorted(hit))}，请在 drug 列写准确 id'
        return None, None

    def disease(self, *cands):
        for c in cands:
            if not norm(c):
                continue
            hit = self.dis_names.get(low(c)) or set()
            if len(hit) == 1:
                return next(iter(hit))[1], None
            if len(hit) > 1:
                return None, f'“{c}”对应多个疾病：{", ".join(sorted(x[1] for x in hit))}'
        return None, None

    def subtype(self, dis, c):
        c = norm(c)
        if not c:
            return None, None
        S = self.db.idx['subtype']
        for k in (c, f'{dis}:{c}'):
            if k in S:
                if S[k]['dis'] != dis:
                    return None, f'分型 {k} 属于 {S[k]["dis"]}，不属于 {dis}'
                return k, None
        hits = [s['key'] for s in self.db.recs['subtype'] if s['dis'] == dis and low(c) in (low(s['name']), low(s.get('target')), low(s['id']))]
        if len(hits) == 1:
            return hits[0], None
        opts = [f'{s["key"]}（{s["name"]}）' for s in self.db.recs['subtype'] if s['dis'] == dis]
        return None, f'{dis} 下没有分型“{c}”。可用：{"、".join(opts) or "（无）"}；或先 add subtype'


def slug(s):
    s = low(s)
    s = re.sub(r'[^a-z0-9]+', '_', s).strip('_')
    return s[:40] or 'x'


def ident(rec):
    return (rec['drug'], rec['dis'], rec.get('sub') or '', rec['setting'], tuple(sorted(rec.get('partners') or [])), low(rec.get('partnersText')),
            low(rec.get('population')))


def make_id(db, rec):
    base = f"{rec['drug']}.{(rec.get('sub') or rec['dis']).replace(':', '-')}.{rec['setting']}"
    if rec.get('partners'):
        base += '.' + '+'.join(p.split('_')[-1][:12] for p in sorted(rec['partners']))
    base = re.sub(r'[^A-Za-z0-9_.:\-+]', '_', base).replace('+', '-')
    i, k = base, 2
    while i in db.idx['indication']:
        i = f'{base}.{k}'; k += 1
    return i


def conf_for(sources, wanted):
    if not sources:
        return 'C'
    if wanted in ('A', 'B', 'C'):
        return wanted
    return 'B'


# ------------------------------------------------------------------ 读取
def read_rows(path):
    with open(path, encoding='utf-8-sig') as f:
        raw = f.read()
    if path.lower().endswith('.json'):
        data = json.loads(raw)
        return data if isinstance(data, list) else data.get('rows', [])
    dialect = csv.excel_tab if (path.lower().endswith('.tsv') or raw.split('\n', 1)[0].count('\t') > raw.split('\n', 1)[0].count(',')) else csv.excel
    rows = list(csv.DictReader(io.StringIO(raw), dialect=dialect))
    return [{(k or '').strip().lower(): (v or '').strip() for k, v in r.items()} for r in rows]


# ------------------------------------------------------------------ 导入
def import_rows(db, rows, by='', default_conf='', create_drugs=False, create_diseases=False, force=False):
    """返回 (报告行列表, 新增 ids, 更新 ids, 拒绝数, 冲突数)。只修改 db 内存，由调用方决定是否保存。"""
    R = Resolver(db)
    mods = {m['id'] for m in db.taxonomy['mods']}
    areas = {a['id'] for a in db.taxonomy['areas']}
    rep, new_ids, upd_ids, rejected, conflicts = [], [], [], 0, 0
    by_ident = {ident(r): r for r in db.recs['indication']}
    today = datetime.date.today().isoformat()
    for n, row in enumerate(rows, start=2):
        row = {k: norm(v) for k, v in row.items()}
        errs, warns = [], []
        # 药物
        drug, e = R.drug(row.get('drug'), row.get('drug_en'), row.get('drug_name'))
        if e:
            errs.append(e)
        elif not drug:
            nm = row.get('drug_name') or row.get('drug') or row.get('drug_en')
            if create_drugs and row.get('drug_mod') in mods and nm:
                did = row.get('drug') if re.match(r'^[a-z0-9_]+$', row.get('drug') or '') else slug(row.get('drug_en') or nm)
                if did in db.idx['drug']:
                    did = did + '_2'
                db.add('drug', {'id': did, 'name': row.get('drug_name') or nm, 'en': row.get('drug_en') or '', 'mod': row['drug_mod'],
                                'phase': 'p3', 'inds': [], 'targets': [], 'techs': [], 'cos': [], 'src': f'import:{by or "external"}'})
                R.drug_names[low(did)].add(did); R.drug_names[low(nm)].add(did)
                drug = did
                warns.append(f'新建药物 drug:{did}（还缺靶点、技术、公司：python3 pyr.py show drug:{did}）')
            else:
                errs.append(f'找不到药物“{nm}”。填已有 id（python3 pyr.py ls drug --grep …），或加 drug_mod 列并用 --create-drugs 新建'
                            + (f'（drug_mod 可选：{", ".join(sorted(mods))}）' if create_drugs else ''))
        # 疾病
        dis, e = R.disease(row.get('disease'), row.get('disease_name'))
        if e:
            errs.append(e)
        elif not dis:
            nm = row.get('disease_name') or row.get('disease')
            if create_diseases and row.get('disease_area') in areas and nm:
                cid = row.get('disease') if re.match(r'^[a-z0-9_]+$', row.get('disease') or '') else slug(nm)
                db.add('catalog', {'id': cid, 'name': row.get('disease_name') or nm, 'area': row['disease_area']})
                R.dis_names[low(cid)].add(('catalog', cid)); R.dis_names[low(nm)].add(('catalog', cid))
                dis = cid
                warns.append(f'新建疾病目录 catalog:{cid}（记得加入疾病组：python3 pyr.py link group:<组> members {cid}）')
            else:
                errs.append(f'找不到疾病“{nm}”。填已有 id（python3 pyr.py ls catalog --grep … / ls disease），或加 disease_area 列并用 --create-diseases 新建')
        sub = None
        if dis:
            sub, e = R.subtype(dis, row.get('subtype'))
            if e:
                errs.append(e)
        st = fuzzy(SET_MAP, row.get('setting'))
        if not st:
            errs.append(f'治疗线“{row.get("setting")}”不认识。可用：{", ".join(SETTING_SYN)}')
        regions = {}
        for rg in ('us', 'cn'):
            s_raw, d_raw = row.get(f'{rg}_status'), row.get(f'{rg}_date')
            s = fuzzy(STA_MAP, s_raw)
            if s is None:
                errs.append(f'{rg}_status“{s_raw}”不认识。可用：{", ".join(STATUS_SYN)}')
                continue
            d, e = parse_date(d_raw)
            if e:
                errs.append(f'{rg}_date：{e}')
            if s != 'none' or d:
                regions[rg] = {'status': s, **({'date': d} if d else {})}
                if s in ('approved', 'accel') and not d:
                    warns.append(f'{rg} 已批准但没有日期')
        if not regions:
            errs.append('us_status 和 cn_status 都是空的')
        partners, ptext = [], [row.get('partners_text')] if row.get('partners_text') else []
        for p in re.split(r'[;；、+]|\s\+\s', row.get('partners') or ''):
            if not norm(p):
                continue
            pid, e = R.drug(p)
            if pid:
                partners.append(pid)
            else:
                ptext.append(norm(p))
                warns.append(f'联合用药“{norm(p)}”不是已有药物，记入文字')
        srcs = [u for u in re.split(r'\s*\|\s*|\s+', row.get('sources') or '') if u.startswith('http')]
        if not srcs:
            warns.append('没有来源链接 → conf=C（未核实）')
        if errs:
            rejected += 1
            rep.append(f'✗ 第 {n} 行 {row.get("drug_name") or row.get("drug")} · {row.get("disease_name") or row.get("disease")} · {row.get("setting")}：' + '；'.join(errs))
            continue
        rec = {'drug': drug, 'dis': dis}
        if sub:
            rec['sub'] = sub
        rec['setting'] = st
        if row.get('population'):
            rec['population'] = row['population']
        if partners:
            rec['partners'] = sorted(set(partners))
        if ptext:
            rec['partnersText'] = '；'.join(ptext)
        rec.update(regions)
        if row.get('trial'):
            sid = row['trial'] if row['trial'] in db.idx['study'] else next((s['id'] for s in db.recs['study'] if low(s['name']) == low(row['trial'])), None)
            if sid:
                rec['trial'] = sid
            rec['trialName'] = row['trial']
        if row.get('nct'):
            rec['nct'] = row['nct']
        if srcs:
            rec['sources'] = [{'url': u} for u in srcs]
        rec['conf'] = conf_for(srcs, row.get('conf') or default_conf)
        if rec['conf'] == 'A' and not force:
            rec['conf'] = 'B'
            warns.append('外部导入最高记为 B；核对官方来源后再 set conf=A')
        if by:
            rec['by'] = by
        rec['checked'] = today
        if row.get('note'):
            rec['note'] = row['note']
        old = by_ident.get(ident(rec))
        if old:
            diffs, fills, merged = [], [], {}
            for rg in ('us', 'cn'):
                a, b = old.get(rg) or {}, rec.get(rg) or {}
                if not b:
                    continue
                if not a:
                    merged[rg] = b; fills.append(f'{rg} 新增 {b["status"]} {b.get("date", "")}'); continue
                da, db_ = a.get('date') or '', b.get('date') or ''
                same_status = a.get('status') == b.get('status')
                compatible = not da or not db_ or da.startswith(db_) or db_.startswith(da)
                if same_status and compatible:
                    if len(db_) > len(da):
                        merged[rg] = dict(a, date=db_); fills.append(f'{rg} 日期补全 {da or "—"} → {db_}')
                else:
                    diffs.append(f'{rg}: {a.get("status")} {da} → {b.get("status")} {db_}')
                    merged[rg] = b
            if diffs and old.get('conf') == 'A' and not force:
                conflicts += 1
                rep.append(f'⚠ 第 {n} 行与已核对（A）的 {old["id"]} 不一致，未覆盖：' + '；'.join(diffs) + '（核对后加 --force 覆盖）')
                merged = {rg: v for rg, v in merged.items() if not any(d.startswith(rg) for d in diffs)}
                for rg, v in merged.items():
                    old[rg] = v
                continue
            for rg, v in merged.items():
                old[rg] = v
            diffs += fills
            seen = {s['url'] for s in old.get('sources') or []}
            old['sources'] = (old.get('sources') or []) + [s for s in rec.get('sources') or [] if s['url'] not in seen]
            for f in ('trial', 'trialName', 'nct', 'partnersText', 'note', 'by'):
                if rec.get(f) and not old.get(f):
                    old[f] = rec[f]
            if old.get('conf') != 'A':
                old['conf'] = min(old.get('conf', 'C'), rec['conf'])
            old['checked'] = today
            upd_ids.append(old['id'])
            rep.append(f'~ 第 {n} 行 更新 {old["id"]}' + (f'（{"；".join(diffs)}）' if diffs else '（状态一致，补充来源）') + (f' · {"；".join(warns)}' if warns else ''))
        else:
            rec = {'id': make_id(db, rec), **rec}
            db.add('indication', rec)
            by_ident[ident(rec)] = rec
            new_ids.append(rec['id'])
            rep.append(f'+ 第 {n} 行 新增 {rec["id"]}' + (f' · {"；".join(warns)}' if warns else ''))
    return rep, new_ids, upd_ids, rejected, conflicts


# ------------------------------------------------------------------ 同步回药物
RANK = {'approved': 6, 'accel': 5, 'filed': 4, 'p3': 3}
TO_PHASE = {6: 'approved', 5: 'approved', 4: 'filed', 3: 'p3'}
PH_RANK = {'approved': 6, 'filed': 4, 'p3': 3, 'p2': 2, 'p1': 1, 'preclin': 0, 'out': -1, 'stopped': -2}


def best(ix):
    return max([RANK.get((ix.get(rg) or {}).get('status'), 0) for rg in ('us', 'cn')] + [0])


def first_year(ix):
    ys = [year_of((ix.get(rg) or {}).get('date')) for rg in ('us', 'cn') if (ix.get(rg) or {}).get('status') in ('approved', 'accel')]
    ys = [y for y in ys if y]
    return min(ys) if ys else None


def plan_sync(db):
    """计算药物 inds / phase 应有的样子。返回 [(drug_id, 新 inds, 新 phase, 说明)]。

    规则（与 1.1 数据一致）：
    - 某个疾病（分型）在某地区已批准或加速 / 附条件批准 → 一条 {dis, sub, year: 该地区最早获批年份, region: US / CN}；
    - 某个疾病（分型）只有 III 期、申报 → 一条 {dis, sub, year: None, region: ''}；
    - 已有的 inds 一律保留、不改年份（region 写成 "CN+US" 的旧条目算同时覆盖两地），只补缺的条目。
    """
    by_drug = defaultdict(list)
    for ix in db.recs['indication']:
        by_drug[ix['drug']].append(ix)
    out = []
    for did, arr in by_drug.items():
        r = db.get('drug', did)
        if not r:
            continue
        approved, other = {}, {}
        for x in arr:
            if best(x) < 3:
                continue
            k = (x['dis'], x.get('sub'))
            hit = False
            for rg in ('us', 'cn'):
                v = x.get(rg) or {}
                if v.get('status') in ('approved', 'accel'):
                    y = year_of(v.get('date'))
                    key = k + (rg.upper(),)
                    cur = approved.get(key, 'none')
                    approved[key] = y if cur == 'none' else (min(cur, y) if cur and y else (cur or y))
                    hit = True
            if not hit:
                other[k] = True
        inds = [dict(i) for i in r.get('inds') or []]
        notes = []

        def find(dis, sub, region):
            for i in inds:
                if i.get('dis') != dis or (i.get('sub') or None) != (sub or None):
                    continue
                regs = [g for g in str(i.get('region') or '').split('+') if g]
                if region is None or region in regs:
                    return i
            return None
        for (dis, sub, rg), y in sorted(approved.items(), key=lambda kv: (str(kv[0]), str(kv[1]))):
            i = find(dis, sub, rg)
            if i is None:
                inds.append({'dis': dis, 'sub': sub, 'year': y, 'region': rg})
                notes.append(f'+{sub or dis} {rg}')
            # 已有条目不改：旧条目的年份可能是人工核对过的更早批准（例如吉非替尼 2003 年的首次加速批准）
        for (dis, sub) in other:
            if any((dis, sub) == k[:2] for k in approved):
                continue
            if find(dis, sub, None) is None:
                inds.append({'dis': dis, 'sub': sub, 'year': None, 'region': ''})
                notes.append(f'+{sub or dis}')
        b = max([best(x) for x in arr] + [0])
        phase = r.get('phase')
        if b >= 3 and PH_RANK.get(phase, 0) < b and TO_PHASE[b] != phase:
            notes.append(f'phase {phase}→{TO_PHASE[b]}'); phase = TO_PHASE[b]
        if inds != (r.get('inds') or []) or phase != r.get('phase'):
            out.append((did, inds, phase, '、'.join(notes)))
    return out


def apply_sync(db, plan):
    for did, inds, phase, _ in plan:
        r = db.get('drug', did)
        r['inds'] = inds
        r['phase'] = phase


# ------------------------------------------------------------------ 调研任务书
BRIEF_HEAD = """# 调研任务书：{title}

> 生成于 {today}，由 `python3 pyr.py brief` 按当前数据生成。把这份文件整个交给调研者（人或模型）。

## 要做什么

查清下面这些疾病里，**每个药物在每个治疗场景下**在**美国（FDA）**和**中国（NMPA）**的真实状态，
收录范围：已批准（含加速 / 附条件）、已申报、III 期（进行中或已读出）、III 期失败、撤回。I/II 期不收。

一个药物用于多个疾病、或同一疾病的多个分型 / 治疗线 / 联合方案时，**每种组合单独一行**。联合方案只写一行，挂在主药名下，
其它药写进 partners。

## 输出格式（严格遵守，否则无法导入）

输出一个 CSV（第一行是表头，逗号分隔，含逗号的字段用英文双引号包起来），列如下：

| 列 | 必填 | 写法 |
|---|---|---|
| drug | ✓ | 下方“已有药物”里的 id；新药物写英文通用名小写下划线（如 zipalertinib） |
| drug_name | 新药物必填 | 中文名或商品名 |
| drug_en | | 英文通用名 |
| drug_mod | 新药物必填 | 药物形态：{mods} |
| disease | ✓ | 下方“疾病”里的 id；新疾病写英文小写下划线 |
| disease_name | 新疾病必填 | 中文名 |
| disease_area | 新疾病必填 | 领域：{areas} |
| subtype | | 下方“分型”里的 key（如 nsclc:egfr）；没有合适的留空并在 note 说明 |
| setting | ✓ | {settings} |
| population | | 人群限定，如 “PD-L1 TPS≥50%”“≥12 岁”“伴肥胖” |
| partners | | 联合用药，多个用分号隔开；尽量用已有药物 id |
| partners_text | | 化疗等不需要单独建药物的部分，如 “含铂化疗” |
| us_status / cn_status | 至少一个 | {statuses} |
| us_date / cn_date | 已批准时必填 | YYYY-MM-DD（查不到日写 YYYY-MM） |
| trial | | 关键试验名，如 FLAURA2 |
| nct | | NCT 号 |
| sources | ✓ | 来源链接，多个用 ` | ` 隔开。优先：FDA 批准公告 / 说明书、NMPA 或 CDE 公告、公司新闻稿、ClinicalTrials.gov、正式论文 |
| conf | | 留空即可（导入时自动判定） |
| note | | 任何不确定之处：例如“中国日期只查到月份”“该试验已读出阳性但未申报” |

## 规则

1. **每一行都要有来源链接。** 查不到来源的宁可不写，或在 note 写“未找到来源”。不要凭记忆补日期。
2. 美国用 FDA 的批准日期；加速批准写 accel，转为常规批准后写 approved 并在 note 注明两个日期。
3. 中国用 NMPA 批准日期；附条件批准写 accel。
4. 撤回、失败、未获批也要写（这是竞争格局的一部分）。
5. 同一个药在同一场景下、只是人群限定不同（如 PD-L1≥50% 单药 vs ≥1% 单药），分成两行。
6. 不要改动下面清单里的 id 拼写。

## 疾病

{diseases}

## 分型（subtype 列只能填这些 key）

{subtypes}

## 已有药物（drug 列优先用这些 id）

{drugs}

## 已有的适应证（{nix} 条；请核对并补充，结果里重复出现没关系，导入时自动合并）

{existing}
"""


def brief(db, dis_ids, title='', focus='', drug_ids=None):
    T = db.taxonomy
    dis_ids = [d for d in dis_ids if d in db.idx['disease'] or d in db.idx['catalog']]
    if drug_ids:
        drugs = [db.get('drug', d) for d in drug_ids if db.get('drug', d)]
    else:
        drugs = [r for r in db.recs['drug'] if any(x.get('dis') in dis_ids for x in r.get('inds') or [])
                 or any(ix['drug'] == r['id'] and ix['dis'] in dis_ids for ix in db.recs['indication'])]
    rows = []
    for d in dis_ids:
        r = db.get('disease', d) or db.get('catalog', d)
        rows.append(f'- `{d}` {r["name"]}' + (f'（{r.get("en")}）' if r.get('en') else ''))
    subs = [f'- `{s["key"]}` {s["name"]}' + (f' — {s["target"]}' if s.get('target') else '') for s in db.recs['subtype'] if s['dis'] in dis_ids]
    dl = [f'| `{r["id"]}` | {r["name"]} | {r.get("en") or ""} | {r["mod"]} | {r.get("phase")} |' for r in sorted(drugs, key=lambda r: r['id'])]
    ex = [ix for ix in db.recs['indication'] if (ix['drug'] in drug_ids if drug_ids else ix['dis'] in dis_ids)]
    exl = [f'- `{ix["drug"]}` · {ix.get("sub") or ix["dis"]} · {ix["setting"]}' + (f' · +{"/".join(ix["partners"])}' if ix.get('partners') else '')
           + ''.join(f' · {rg.upper()} {(ix.get(rg) or {}).get("status")} {(ix.get(rg) or {}).get("date", "")}' for rg in ('us', 'cn') if ix.get(rg))
           for ix in ex]
    head = BRIEF_HEAD
    if focus:
        head = head.replace('## 输出格式', '## 本次重点\n\n' + focus.replace('{', '{{').replace('}', '}}') + '\n\n## 输出格式', 1)
    return head.format(
        title=title or '、'.join((db.get('disease', d) or db.get('catalog', d))['name'] for d in dis_ids),
        today=datetime.date.today().isoformat(),
        mods=' / '.join(f'{m["id"]}（{m["name"]}）' for m in T['mods']),
        areas=' / '.join(f'{a["id"]}（{a["name"]}）' for a in T['areas']),
        settings=' / '.join(f'{s["id"]}（{s["name"]}）' for s in T['settings']),
        statuses=' / '.join(f'{s["id"]}（{s["name"]}）' for s in T['regstatus']),
        diseases='\n'.join(rows), subtypes='\n'.join(subs) or '（无）',
        drugs='| id | 名称 | 英文 | 形态 | 当前阶段 |\n|---|---|---|---|---|\n' + '\n'.join(dl) if dl else '（无）',
        nix=len(ex), existing='\n'.join(exl) or '（无）')


def template_csv():
    return ','.join(COLS) + '\n'
