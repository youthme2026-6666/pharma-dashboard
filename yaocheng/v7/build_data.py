#!/usr/bin/env python3
"""v7 data: one space, three tiers sharing polar coordinates.
angle = technology lane, radius (u) = position on the R&D -> market chain; tiers: tech (top) / materials / companies (base).
Writes v7/data.json."""
import json, math, os, re, sys, hashlib, collections, datetime
H = os.path.dirname(os.path.abspath(__file__))
SP = os.path.dirname(H)
sys.path.insert(0, os.path.join(H, 'cur'))
from materials import M as MATS
from suppliers import S as SUPS
from archive import E as ARCH_E, F as FRAMES, R as RELS, W as WORKFLOW, CAVEATS, A as ART_ROLE
from dossiers import D as DOSS

ld = lambda p: json.load(open(os.path.join(SP, p), encoding='utf-8'))
P = ld('data/PHARMA.json'); C = ld('data/CITY.json'); V = ld('data/V5.json'); V6 = ld('v6/data.json')
ARTS = ld('yjs_articles.json'); GEO = ld('geo/geo.json')

def rnd(key, k=0):
    h = hashlib.md5((key + ':' + str(k)).encode()).hexdigest()
    return int(h[:8], 16) / 0xffffffff

# ---------------- lanes & chain bands
LANE_ORDER = ['sm_pep', 'ab_conj', 'na_mrna', 'gene_cell', 'pre_model', 'cmc_form', 'ai_comp', 'omics_dx']
LANE_W = {'sm_pep': 64, 'ab_conj': 64, 'na_mrna': 44, 'gene_cell': 38, 'pre_model': 24, 'cmc_form': 46, 'ai_comp': 42, 'omics_dx': 38}
assert sum(LANE_W.values()) == 360
LSHORT = {'ai_comp': 'AI 与计算', 'omics_dx': '组学与诊断', 'sm_pep': '小分子与多肽', 'ab_conj': '抗体与偶联', 'na_mrna': '核酸与 mRNA',
          'gene_cell': '基因与细胞', 'pre_model': '临床前模型', 'cmc_form': '制造与给药'}
pill = {p['id']: p for p in P['techPillars']}
lanes = []; a = -LANE_W['sm_pep']
for lid in LANE_ORDER:
    w = LANE_W[lid]; p = pill[lid]
    lanes.append(dict(id=lid, n=LSHORT[lid], full=p['name'], en=p['en'], color=p['color'], desc=p['desc'], a0=math.radians(a), a1=math.radians(a + w)))
    a += w
LANE = {l['id']: l for l in lanes}
STG = {  # u ranges (inner bands wider: annulus area grows with radius)
 'tgt': (0.10, 0.26), 'hit': (0.26, 0.42), 'lead': (0.42, 0.58), 'pre': (0.58, 0.65), 'ec': (0.65, 0.69), 'piv': (0.69, 0.72), 'reg': (0.72, 0.73),
 'cmc': (0.73, 0.76), 'ds': (0.76, 0.83), 'dp': (0.83, 0.87), 'qa': (0.87, 0.90), 'dist': (0.90, 0.93), 'dx': (0.93, 0.96), 'acc': (0.96, 0.98), 'pt': (0.98, 1.0)}
BANDS = [dict(id='disc', n='发现', sub='靶点 · 苗头 · 先导', st=['tgt', 'hit', 'lead'], u0=0.10, u1=0.58),
         dict(id='pre', n='临床前', sub='安评 · 模型', st=['pre'], u0=0.58, u1=0.65),
         dict(id='clin', n='临床', sub='试验 · 注册', st=['ec', 'piv', 'reg'], u0=0.65, u1=0.73),
         dict(id='mfg', n='生产', sub='工艺 · 原液 · 制剂 · 放行', st=['cmc', 'ds', 'dp', 'qa'], u0=0.73, u1=0.90),
         dict(id='deliv', n='交付', sub='流通 · 诊断 · 支付 · 患者', st=['dist', 'dx', 'acc', 'pt'], u0=0.90, u1=1.0)]
stage_name = {s['id']: s['name'] for s in P['stages']}
TIER = dict(tech=dict(y=60, R=100), mat=dict(y=16, R=134), co=dict(y=-30, R=168))
U_BIO, U_PHARMA = 1.045, 1.115  # company rim rows for drug owners

def polar(theta, u, R): return [round(R * u * math.sin(theta), 2), round(R * u * math.cos(theta), 2)]
def topolar(x, z, R): return math.atan2(x, z), math.hypot(x, z) / R

def relax(items, R, iters=70, strength=0.5):
    """items: dict with x,z,r, lane bounds (a0,a1), u bounds (u0,u1); push apart, keep inside wedge."""
    for it in range(iters):
        moved = 0
        for i in range(len(items)):
            A_ = items[i]
            for j in range(i + 1, len(items)):
                B = items[j]
                dx = B['x'] - A_['x']; dz = B['z'] - A_['z']; d = math.hypot(dx, dz) or 1e-6
                m = (A_['r'] + B['r']) * 1.12
                if d < m:
                    f = (m - d) / d * strength * 0.5
                    A_['x'] -= dx * f; A_['z'] -= dz * f; B['x'] += dx * f; B['z'] += dz * f; moved += 1
        for o in items:
            th, u = topolar(o['x'], o['z'], R)
            a0, a1 = o['a0'], o['a1']
            # unwrap angle near wedge
            mid = (a0 + a1) / 2
            while th - mid > math.pi: th -= 2 * math.pi
            while th - mid < -math.pi: th += 2 * math.pi
            pad = min((a1 - a0) * 0.18, (o['r'] * 1.05) / max(R * u, 1e-3))
            th = min(max(th, a0 + pad), a1 - pad)
            u = min(max(u, o['u0']), o['u1'])
            o['x'], o['z'] = R * u * math.sin(th), R * u * math.cos(th)
        if not moved: break

# ---------------- techs
TECH_DOMS = ('tech', 'science', 'method')
subdirs = collections.defaultdict(list)
for s in P['techSubdirs']: subdirs[s['pillar']].append(s['id'])
nodes = [n for n in P['nodes'] if n['dom'] in TECH_DOMS]
TID = {n['id'] for n in nodes}
drugs6 = V6['tree']['drugs']
DR = {d['id']: d for d in drugs6}
tech_drugs = collections.defaultdict(list)
for d in drugs6:
    for t in d['techs']:
        if t in TID: tech_drugs[t].append(d['id'])
tech_items = []
groups = collections.defaultdict(list)
for n in nodes: groups[(n['pillar'], n['stage'])].append(n)
for (ln, st), arr in groups.items():
    L = LANE[ln]; u0, u1 = STG[st]; subs = subdirs[ln]
    arr.sort(key=lambda n: (n.get('year') or 2000, n['id']))
    for k, n in enumerate(arr):
        si = subs.index(n['subDir']) if n.get('subDir') in subs else len(subs) // 2
        w = (L['a1'] - L['a0']) / max(1, len(subs))
        th = L['a0'] + (si + 0.5) * w + (rnd(n['id'], 1) - 0.5) * w * 0.7
        u = u0 + (k + 0.5) / len(arr) * (u1 - u0) + (rnd(n['id'], 2) - 0.5) * (u1 - u0) * 0.25
        r = {1: 2.5, 2: 2.0, 3: 1.6, 4: 1.3}.get(n.get('imp', 3), 1.5)
        x, z = polar(th, u, TIER['tech']['R'])
        tech_items.append(dict(n=n, x=x, z=z, r=r, a0=L['a0'], a1=L['a1'], u0=max(0.05, u0 - 0.004), u1=u1 + 0.004))
relax(tech_items, TIER['tech']['R'], iters=90)

# dossier lookup
dos_of = {}
for d in DOSS:
    dos_of[d['id']] = d['id']
    for a_ in d.get('alias', []): dos_of.setdefault(a_, d['id'])

# materials: tech -> materials
mat_ids = [m['id'] for m in MATS]
tech_mats = collections.defaultdict(list)
for m in MATS:
    m['tx'] = [t for t in m['tx'] if t in TID]
    for t in m['tx']: tech_mats[t].append(m['id'])

techs = []
for it in tech_items:
    n = it['n']; cp = n.get('cp') or {}
    techs.append(dict(id=n['id'], n=n['name'], en=n.get('en', ''), st=n['stage'], ln=n['pillar'], sub=n.get('subDir', ''), y=n.get('year'),
                      ap=bool(n.get('approx')), imp=n.get('imp', 3), pre=[p for p in n.get('pre', []) if p in TID], d=n.get('desc', ''), kind=n.get('kind', ''),
                      dom=n['dom'], cp=dict(n=cp.get('n', 0), n1=cp.get('n1', 0), top=(cp.get('top') or [])[:4]),
                      p=[round(it['x'], 2), round(it['z'], 2)], dr=tech_drugs.get(n['id'], []), mt=tech_mats.get(n['id'], []),
                      dos=dos_of.get(n['id'], '')))
# successors
succ = collections.defaultdict(list)
for t in techs:
    for p in t['pre']: succ[p].append(t['id'])
for t in techs: t['nx'] = succ.get(t['id'], [])

# ---------------- suppliers / companies
SUPD = {s['id']: s for s in SUPS}
MERGE = {'thermo': 'thermo', 'lonza': 'lonza', 'illumina': 'illumina_mgi', 'merckkgaa': 'merckkgaa', 'sartorius': 'sartorius', 'crl': 'charles_river',
         'cryoport': 'cryoport', 'ypsomed': 'tofflon_ypsomed', 'schrodinger': 'schrodinger', 'acro': 'acro_sino', 'nanomicro': 'nanomicro_lepure',
         'opm': 'opm_excell', 'wuxi_apptec': 'wuxi_apptec', 'wuxi_bio': 'wuxi_bio', 'wuxi_xdc': 'wuxi_xdc', 'insilico': 'insilico', 'danaher': 'danaher'}
PARENT = {'cytiva': 'danaher', 'aldevron': 'danaher', 'pall': 'danaher', 'beckman': 'danaher', 'idt': 'danaher', 'abcam': 'danaher', 'sciex': 'danaher', 'pni': 'danaher',
          'polyplus': 'sartorius', 'olink': 'thermo', 'catalent': 'novo', 'novartis_rlt': 'novartis', 'daiichi_self': 'daiichi', 'kactus': 'biocytogen'}
ALIAS = {'lilly_tunelab': 'lilly', 'novartis': 'novartis', 'moderna': 'moderna', 'biontech': 'biontech', 'az': 'az', 'lilly': 'lilly', 'takeda': 'takeda',
         'madrigal': 'madrigal', 'novo': 'novo', 'hengrui': 'hengrui'}
def cid(x):
    if x in MERGE: return MERGE[x]
    if x in ALIAS: return ALIAS[x]
    return x

core = V['K']; peers = V['peers']
BIG = {'novartis', 'bms', 'jnj', 'bi', 'bayer', 'gsk', 'menarini', 'recordati', 'ono', 'yuhan', 'qilu'}
def peer_grp(k, p):
    role = p.get('role'); reg = p.get('region')
    if role in ('cxo', 'infra', 'platform'): return 'cxo'
    if reg == 'cn': return 'china'
    return 'pharma' if k in BIG else 'biotech'
# (lane, u or row, frac within lane)
PLACE = {
 'az': ('sm_pep', 'P', .86), 'merck': ('ab_conj', 'P', .22), 'roche': ('ab_conj', 'P', .50), 'pfizer': ('sm_pep', 'P', .40), 'lilly': ('sm_pep', 'P', .62),
 'daiichi': ('ab_conj', 'P', .70), 'akeso': ('ab_conj', 'B', .38), 'hengrui': ('sm_pep', 'P', .20), 'novo': ('sm_pep', 'P', .52), 'madrigal': ('sm_pep', 'B', .55),
 'amgen': ('ab_conj', 'P', .36), 'alnylam': ('na_mrna', 'B', .52), 'abbvie': ('ab_conj', 'P', .08), 'takeda': ('ab_conj', 'P', .84), 'biogen': ('na_mrna', 'B', .80),
 'vertex': ('sm_pep', 'B', .30), 'ionis': ('na_mrna', 'B', .30), 'gilead': ('sm_pep', 'P', .08), 'moderna': ('na_mrna', 'B', .12),
 'wuxi_apptec': ('sm_pep', .76, .955), 'lonza': ('cmc_form', .80, .50), 'thermo': ('cmc_form', .76, .78),
 'ribo': ('na_mrna', 'B', .68), 'insilico': ('ai_comp', .46, .55), 'novartis': ('gene_cell', 'P', .50), 'bms': ('ab_conj', 'P', .60), 'jnj': ('ab_conj', 'P', .94),
 'bi': ('sm_pep', 'P', .74), 'bayer': ('sm_pep', 'P', .30), 'merckkgaa': ('cmc_form', .78, .30), 'gsk': ('sm_pep', 'P', .96), 'menarini': ('sm_pep', 'B', .70),
 'pharmamar': ('sm_pep', 'B', .82), 'betta': ('sm_pep', 'B', .12), 'allist': ('sm_pep', 'B', .20), 'dizal': ('sm_pep', 'B', .40), 'hutchmed': ('sm_pep', 'B', .48),
 'yuhan': ('sm_pep', 'B', .62), 'nuvation': ('sm_pep', 'B', .90), 'blueprint': ('sm_pep', 'B', .04), 'biontech': ('na_mrna', 'P', .30), 'recordati': ('sm_pep', 'P', .12),
 'ono': ('ab_conj', 'B', .62), 'qilu': ('sm_pep', 'P', .25), 'hygtia': ('ab_conj', 'B', .86), 'wuxi_bio': ('ab_conj', .79, .05), 'samsung_bio': ('ab_conj', .81, .28),
 'charles_river': ('pre_model', .615, .35), 'iqvia': ('ai_comp', .70, .75), 'danaher': ('cmc_form', .79, .18), 'sartorius': ('cmc_form', .80, .62),
 'illumina_mgi': ('omics_dx', .18, .45), 'acro_sino': ('ab_conj', .34, .25), 'nanomicro_lepure': ('cmc_form', .81, .86), 'tofflon_ypsomed': ('cmc_form', .85, .50),
 'opm_excell': ('cmc_form', .79, .08), 'schrodinger': ('ai_comp', .36, .40), 'cryoport': ('cmc_form', .915, .45), 'arrowhead': ('na_mrna', 'B', .40),
 'wuxi_xdc': ('ab_conj', .82, .12),
}
ARCH_PLACE = {  # archive entities without material placement
 'ntra': ('omics_dx', .94, .55), 'gh': ('omics_dx', .94, .7), 'grail': ('omics_dx', .95, .35), 'adpt': ('omics_dx', .93, .85), 'tem': ('ai_comp', .975, .55),
 'burning': ('omics_dx', .95, .5), 'shihe': ('omics_dx', .95, .62), 'amoy': ('omics_dx', .94, .78), 'geneplus': ('omics_dx', .95, .42), 'nuohui': ('omics_dx', .95, .25),
 'fsz': ('omics_dx', .94, .9), 'kunyuan': ('omics_dx', .95, .15), 'yidu': ('ai_comp', .985, .7), 'lingke': ('ai_comp', .985, .82),
 'insitro': ('ai_comp', .34, .25), 'recursion': ('ai_comp', .37, .7), 'iambic': ('ai_comp', .42, .15), 'isomorphic': ('ai_comp', .30, .5), 'chai': ('ab_conj', .30, .45),
 'generate': ('ab_conj', .40, .6), 'anthropic': ('ai_comp', .26, .35), 'openai': ('ai_comp', .26, .7), 'biomap': ('ai_comp', .44, .85), 'tengmai': ('ai_comp', .48, .2),
 'hongbo': ('ai_comp', .52, .45), 'derui': ('sm_pep', .50, .5), 'hxsz': ('ab_conj', .36, .7), 'sanofi': ('ab_conj', 'P', .30), 'arcturus': ('na_mrna', 'B', .92),
 'lifecore': ('cmc_form', .86, .78), 'kodiak': ('ab_conj', 'B', .18), 'vaxcyte': ('ab_conj', 'B', .52), 'hanyu': ('sm_pep', 'B', .78), 'ganli': ('sm_pep', 'B', .66),
 'chuanning': ('cmc_form', .79, .92), 'cathay': ('cmc_form', .79, .96), 'abogen': ('na_mrna', 'B', .22), 'walvax': ('na_mrna', 'B', .62), 'cansino': ('na_mrna', 'B', .72),
 'weisijin': ('na_mrna', 'B', .86), 'shenxin': ('na_mrna', 'B', .96), 'stemirna': ('na_mrna', 'B', .05), 'everest': ('na_mrna', 'B', .45), 'kanghong': ('ab_conj', 'B', .10),
 'remegen': ('ab_conj', 'B', .28), 'bloomage': ('cmc_form', .78, .30), 'haohai': ('cmc_form', .78, .40), 'furui': ('omics_dx', .935, .05), 'zhifei': ('ab_conj', 'B', .70),
 'kangtai': ('ab_conj', 'B', .78), 'wantai': ('ab_conj', 'B', .94), 'jwt': ('gene_cell', 'B', .35),
}
def u_of(row):
    if row == 'P': return U_PHARMA
    if row == 'B': return U_BIO
    return row

cos = {}
def add_co(id_, **kw):
    if id_ in cos: cos[id_].update({k: v for k, v in kw.items() if v is not None}); return cos[id_]
    cos[id_] = dict(id=id_, **kw); return cos[id_]

# boxes: core + peers + extra
for k in core:
    sc = V['scope'][k]; c6 = V6['cos'][k]
    add_co(k, n=sc['zh'], en=c6.get('en', ''), kind='box', tier='core', grp=sc['grp'], r=('cn' if k in ('akeso', 'hengrui', 'wuxi_apptec') else 'ov'), lat=sc['lat'], lon=sc['lon'], city=sc['city'])
PEER_GEO = {'ribo': (31.38, 120.98, '昆山'), 'insilico': (22.32, 114.17, '香港'), 'novartis': (47.56, 7.59, '巴塞尔'), 'bms': (40.35, -74.66, '普林斯顿'), 'jnj': (40.49, -74.45, '新不伦瑞克'),
 'bi': (49.97, 8.06, '殷格翰'), 'bayer': (51.03, 7.0, '勒沃库森'), 'merckkgaa': (49.87, 8.65, '达姆施塔特'), 'gsk': (51.51, -0.13, '伦敦'), 'menarini': (43.77, 11.25, '佛罗伦萨'),
 'pharmamar': (40.66, -3.77, '马德里'), 'betta': (30.27, 120.15, '杭州'), 'allist': (31.23, 121.47, '上海'), 'dizal': (31.49, 120.31, '无锡'), 'hutchmed': (22.28, 114.16, '香港'),
 'yuhan': (37.57, 126.98, '首尔'), 'nuvation': (40.75, -73.99, '纽约'), 'blueprint': (42.36, -71.08, '剑桥（麻省）'), 'biontech': (50.0, 8.27, '美因茨'), 'recordati': (45.46, 9.19, '米兰'),
 'ono': (34.69, 135.5, '大阪'), 'qilu': (36.65, 117.0, '济南'), 'hygtia': (22.54, 114.06, '深圳'), 'wuxi_bio': (31.49, 120.31, '无锡'), 'samsung_bio': (37.39, 126.64, '仁川'),
 'charles_river': (42.55, -71.17, '威尔明顿（麻省）'), 'iqvia': (35.9, -78.86, '三角研究园'), 'danaher': (38.9, -77.04, '华盛顿'), 'sartorius': (51.54, 9.93, '哥廷根'),
 'illumina_mgi': (32.72, -117.16, '圣迭戈'), 'acro_sino': (39.9, 116.4, '北京'), 'nanomicro_lepure': (31.3, 120.6, '苏州'), 'tofflon_ypsomed': (47.06, 7.62, '布格多夫'),
 'opm_excell': (31.23, 121.47, '上海'), 'schrodinger': (40.75, -73.99, '纽约'), 'cryoport': (36.03, -86.78, '布伦特伍德'), 'arrowhead': (34.15, -118.14, '帕萨迪纳'),
 'wuxi_xdc': (31.49, 120.31, '无锡')}
for k, p in peers.items():
    la, lo, city = PEER_GEO.get(k, (None, None, ''))
    add_co(k, n=p['n'], en=p.get('en', ''), kind='box', tier='peer', grp=peer_grp(k, p), r=('cn' if p.get('region') == 'cn' else 'ov'), lat=la, lon=lo, city=city,
           one=p.get('one', ''), listing=p.get('listing', ''), hq=p.get('hq', ''))
add_co('wuxi_xdc', n='药明合联', en='WuXi XDC Cayman Inc.', kind='box', tier='peer', grp='cxo', r='cn', lat=31.49, lon=120.31, city='无锡',
       one='偶联药物（ADC 等）一体化 CRDMO，药明生物旗下', listing='HKEX: 02268', hq='中国 江苏无锡')
cos['insilico']['grp'] = 'china'

# chips: suppliers & archive entities
for s in SUPS:
    if s['id'] in MERGE: continue
    add_co(s['id'], n=s['n'], en=s.get('en', ''), kind='chip', r=s['r'], parent=PARENT.get(s['id']))
for e in ARCH_E:
    i = cid(e['id'])
    if i in cos: continue
    add_co(i, n=e['n'], en=e.get('en', ''), kind='chip', r=e['r'])
add_co('jwt', n='药明巨诺', en='JW Therapeutics', kind='chip', r='cn', parent='wuxi_apptec')
add_co('biocytogen', n='百奥赛图', kind='chip', r='cn') if 'biocytogen' not in cos else None

# material supplier lists -> canonical ids
for m in MATS:
    sup = []
    for side, lst in (('ov', m.get('fx', [])), ('cn', m.get('dm', []))):
        for row in lst:
            sid = cid(row[0]); note = row[1] if len(row) > 1 else ''; ev = row[2] if len(row) > 2 else ''
            if sid not in cos: print('WARN missing supplier', row[0], 'in', m['id'])
            sup.append([sid, side, note, ev])
    m['sup'] = sup

# placement
def lane_frac_theta(ln, frac):
    L = LANE[ln]; return L['a0'] + (L['a1'] - L['a0']) * frac
co_mats = collections.defaultdict(list)
for m in MATS:
    for s in m['sup']: co_mats[s[0]].append(m['id'])
MAT = {m['id']: m for m in MATS}
def mat_u(m):
    u0, u1 = STG[m['stg']]; return (u0 + u1) / 2
co_items = []
for c in cos.values():
    i = c['id']
    if i in PLACE: ln, row, frac = PLACE[i]; u = u_of(row); th = lane_frac_theta(ln, frac)
    elif i in ARCH_PLACE: ln, row, frac = ARCH_PLACE[i]; u = u_of(row); th = lane_frac_theta(ln, frac)
    elif co_mats.get(i):
        cnt = collections.Counter(MAT[mm]['lane'] for mm in co_mats[i]); ln = cnt.most_common(1)[0][0]
        ms = [MAT[mm] for mm in co_mats[i] if MAT[mm]['lane'] == ln]
        u = sum(mat_u(mm) for mm in ms) / len(ms) + (rnd(i, 3) - 0.5) * 0.05
        idxs = [mat_ids.index(mm['id']) for mm in ms]
        frac = 0.15 + 0.7 * rnd(i, 4)
        th = lane_frac_theta(ln, frac)
    else:
        print('WARN unplaced company', i); ln, u, th = 'cmc_form', 0.8, lane_frac_theta('cmc_form', rnd(i, 5))
    c['ln'] = ln; c['u'] = round(u, 3)
    if c['kind'] == 'box':
        mc = None
        if i in V6['cos']: mc = (V6['cos'][i].get('cap') or {}).get('mcap')
        c['mcap'] = mc
        size = 2.3 + 1.05 * math.log10((mc or (60 if c.get('grp') == 'pharma' else 12)) + 1)
        if c.get('tier') == 'peer': size *= 0.86
        c['s'] = round(size, 2); rad = size * 0.8
    else:
        c['s'] = 1.0; rad = 1.5
    L = LANE[ln]
    x, z = polar(th, u, TIER['co']['R'])
    lo_u = (u - 0.06) if c['kind'] == 'chip' else u - 0.03
    co_items.append(dict(c=c, x=x, z=z, r=rad, a0=L['a0'], a1=L['a1'], u0=max(0.06, lo_u), u1=min(1.2, u + 0.06)))
relax(co_items, TIER['co']['R'], iters=120, strength=0.6)
for it in co_items: it['c']['p'] = [round(it['x'], 2), round(it['z'], 2)]

# materials placement
mat_items = []
by_cell = collections.defaultdict(list)
for m in MATS: by_cell[(m['lane'], m['stg'])].append(m)
for (ln, st), arr in by_cell.items():
    L = LANE[ln]; u0, u1 = STG[st]
    for k, m in enumerate(arr):
        frac = (k + 0.5) / len(arr)
        th = L['a0'] + (L['a1'] - L['a0']) * (0.12 + 0.76 * frac)
        u = (u0 + u1) / 2 + (rnd(m['id'], 6) - 0.5) * (u1 - u0) * 0.5
        x, z = polar(th, u, TIER['mat']['R'])
        mat_items.append(dict(m=m, x=x, z=z, r=3.3, a0=L['a0'], a1=L['a1'], u0=max(0.06, u0 - 0.05), u1=min(1.0, u1 + 0.05)))
relax(mat_items, TIER['mat']['R'], iters=90)
for it in mat_items: it['m']['p'] = [round(it['x'], 2), round(it['z'], 2)]

# companies: materials supplied, techs touched (via drugs for owners; via materials for suppliers)
for c in cos.values():
    c['mt'] = sorted(set(co_mats.get(c['id'], [])), key=mat_ids.index)
co_drugs = collections.defaultdict(list)
for d in drugs6:
    for cc in d['cos']:
        k = cid(cc[0]) if isinstance(cc, list) else cid(cc)
        co_drugs[k].append(d['id'])
for c in cos.values():
    c['dr'] = co_drugs.get(c['id'], [])
    tx = collections.Counter()
    for did in c['dr']:
        for t in DR[did]['techs']:
            if t in TID: tx[t] += 1
    for mm in c['mt']:
        for t in MAT[mm]['tx']: tx[t] += 0.5
    c['tx'] = [t for t, _ in tx.most_common(14)]

# families
FAM = [dict(id='wuxi', n='药明系', m=['wuxi_apptec', 'wuxi_bio', 'wuxi_xdc', 'jwt'], note='同一创始人体系：药明康德（小分子与 TIDES）、药明生物（生物药）、药明合联（偶联药）、药明巨诺（细胞治疗）'),
       dict(id='danaher', n='丹纳赫系', m=['danaher', 'cytiva', 'pall', 'beckman', 'idt', 'aldevron', 'abcam', 'sciex', 'pni'], note='生物工艺、生命科学工具与诊断平台'),
       dict(id='thermo', n='赛默飞系', m=['thermo', 'olink'], note='试剂、仪器、CDMO（Patheon）与蛋白组（Olink）'),
       dict(id='sartorius', n='赛多利斯系', m=['sartorius', 'polyplus'], note='生物工艺耗材与转染试剂'),
       dict(id='biocytogen', n='百奥赛图系', m=['biocytogen', 'kactus'], note='恺佧生物由百奥赛图间接持股（据研究僧）'),
       dict(id='acro', n='百普赛斯体系', m=['acro_sino', 'hongene'], note='兆维科技依托百普赛斯体系（据研究僧）'),
       dict(id='novo', n='诺和诺德系', m=['novo', 'catalent'], note='诺和诺德收购 Catalent 灌装产能')]
for f in FAM:
    f['m'] = [x for x in f['m'] if x in cos]
    for x in f['m']: cos[x]['fam'] = f['id']

# geo positions for boxes (policy mode)
LB = GEO['LB']
def gx(lon):
    if lon <= LB[0][0]: return LB[0][1] + (lon - LB[0][0]) * 2
    for i in range(len(LB) - 1):
        a_, xa = LB[i]; b_, xb = LB[i + 1]
        if lon <= b_: return xa + (lon - a_) / (b_ - a_) * (xb - xa)
    a_, xa = LB[-1]; return xa + (lon - a_) * 2
gz = lambda lat: -(lat - GEO['LAT0']) * GEO['KZ']
city = collections.defaultdict(list)
for c in cos.values():
    if c['kind'] != 'box' or c.get('lat') is None: continue
    key = (round(c['lat'] * 2) / 2, round(c['lon'] * 2) / 2)
    city[key].append(c)
for (la, lo), arr in city.items():
    cx, cz = gx(lo), gz(la); n = len(arr)
    arr.sort(key=lambda c: -(c.get('mcap') or 0))
    for k, c in enumerate(arr):
        if n == 1: c['g'] = [round(cx, 2), round(cz, 2)]
        else:
            ang = k / n * 2 * math.pi + 0.6; rr = 3.4 + 0.9 * n
            c['g'] = [round(cx + rr * math.cos(ang), 2), round(cz + rr * math.sin(ang), 2)]
# relax geo a bit
gitems = [c for c in cos.values() if c.get('g')]
for _ in range(80):
    for i in range(len(gitems)):
        for j in range(i + 1, len(gitems)):
            A_, B = gitems[i], gitems[j]
            dx = B['g'][0] - A_['g'][0]; dz = B['g'][1] - A_['g'][1]; d = math.hypot(dx, dz) or 1e-6
            m = (A_['s'] + B['s']) * 0.72
            if d < m:
                f = (m - d) / d * 0.25
                A_['g'][0] -= dx * f; A_['g'][1] -= dz * f; B['g'][0] += dx * f; B['g'][1] += dz * f
for c in gitems: c['g'] = [round(c['g'][0], 2), round(c['g'][1], 2)]

# ---------------- company detail (boxes)
KEEP = ['one', 'structure', 'segments', 'cap', 'fin', 'mkt', 'mktPeriod', 'loe', 'pipe', 'ai', 'pol', 'people', 'tin', 'tout', 'deals', 'part', 'hist', 'comp', 'talent', 'serv', 'prodSummary', 'ev', 'listing', 'hq']
detail = {}
for k in core:
    c6 = V6['cos'][k]; d = {f: c6.get(f) for f in KEEP}
    if d.get('cap') and d['cap'].get('series'):
        s = d['cap']['series']; d['cap']['series'] = [round(x, 1) for x in s[::3]]
    fin = d.get('fin') or {}
    if fin:
        fin = dict(fin); fin.pop('q', None)
        if 'quarters' in fin: fin['quarters'] = fin['quarters'][-8:]
        d['fin'] = fin
    detail[k] = d

# LOE year parse
def loe_year(s):
    m = re.findall(r'(20\d\d)', s or ''); return int(m[0]) if m else None
for k, d in detail.items():
    for l in d.get('loe') or []: l['yr'] = loe_year(l.get('us')) or loe_year(l.get('eu'))

# ---------------- talent: CITY careers
pid_co = {p['id']: p['co'] for p in C['people']}
people = {}
for p in C['people']:
    people[p['id']] = dict(id=p['id'], co=cid(p['co']), n=p['name'] + (('（' + p['zh'] + '）') if p.get('zh') else ''), t=p.get('title', ''), role=p.get('role', ''),
                           tier=p.get('tier', 2), rep=p.get('rep', ''), since=p.get('since', ''), prev=[dict(o=x.get('org', ''), oid=cid(x.get('orgId') or ''), r=x.get('role', ''), y=x.get('years', '')) for x in p.get('prev', [])],
                           tags=p.get('tags', []), unit=p.get('unit', ''))
flows = collections.defaultdict(list)
for cr in C['careers']:
    a_, b = cid(cr.get('from') or ''), cid(cr.get('to') or '')
    if not a_ or not b or a_ == b: continue
    flows[(a_, b)].append(dict(p=cr['p'], org=cr.get('org', ''), role=cr.get('role', ''), y=cr.get('years', '')))
talent = [dict(a=a_, b=b, n=len(v), ppl=v) for (a_, b), v in flows.items()]
units = [dict(id=u['id'], co=cid(u['co']), n=u['name'], kind=u['kind'], parent=u.get('parent', ''), head=u.get('head', '')) for u in C['units']]

# ---------------- deals (company deals with resolvable counterparties)
NAME2ID = {}
for c in cos.values():
    for nm in [c.get('n', ''), c.get('en', '')]:
        if nm: NAME2ID[nm.lower()] = c['id']
EXTRA_NAMES = {'jacobio': None, 'dizal': 'dizal', 'arbutus / genevant': 'arbutus', 'schrödinger': 'schrodinger', 'recordati': 'recordati', 'novartis': 'novartis',
               'merck': 'merck', 'bms': 'bms', 'bristol myers squibb': 'bms', 'pfizer': 'pfizer', 'lilly': 'lilly', 'roche': 'roche', 'astrazeneca': 'az', 'gsk': 'gsk',
               'sanofi': 'sanofi', 'takeda': 'takeda', 'amgen': 'amgen', 'abbvie': 'abbvie', 'novo nordisk': 'novo', 'vertex': 'vertex', 'moderna': 'moderna', 'biontech': 'biontech',
               'ionis': 'ionis', 'alnylam': 'alnylam', 'regeneron': None, 'summit': None, 'akeso': 'akeso', 'hengrui': 'hengrui', '恒瑞医药': 'hengrui', 'yuhan': 'yuhan', 'menarini': 'menarini',
               'jnj': 'jnj', 'johnson & johnson': 'jnj', 'boehringer ingelheim': 'bi', 'bayer': 'bayer', 'ono': 'ono', 'qilu': 'qilu', 'hutchmed': 'hutchmed', 'arrowhead': 'arrowhead',
               'ribo': 'ribo', '瑞博生物': 'ribo', 'insilico': 'insilico', 'wuxi biologics': 'wuxi_bio', 'samsung biologics': 'samsung_bio', 'lonza': 'lonza', 'thermo fisher': 'thermo'}
def resolve(name):
    if not name: return None
    s = name.lower().strip()
    if s in EXTRA_NAMES: return EXTRA_NAMES[s]
    if s in NAME2ID: return NAME2ID[s]
    for k2, v in EXTRA_NAMES.items():
        if v and k2 in s: return v
    return None
deals = []
for k, d in detail.items():
    for x in d.get('deals') or []:
        o = resolve(x.get('w'))
        deals.append(dict(a=k, b=o, w=x.get('w'), d=x.get('d'), t=x.get('t'), v=x.get('v'), usd=x.get('usd'), up=x.get('up'), k=x.get('k')))
# who pays whom, for deals between two companies in the space (read from each deal's own wording; '' = not stated)
PAY = {('az', 'dizal'): 'a', ('merck', 'hengrui'): 'a', ('lilly', 'schrodinger'): 'a', ('hengrui', 'gsk'): 'b', ('hengrui', 'novo'): 'b',
       ('madrigal', 'ribo'): 'a', ('madrigal', 'arrowhead'): 'a', ('alnylam', 'roche'): 'b', ('biogen', 'ionis'): 'a', ('ionis', 'ono'): 'b',
       ('ionis', 'recordati'): 'b', ('moderna', 'recordati'): '', ('moderna', 'arbutus'): 'a', ('thermo', 'sanofi'): 'a'}
for x in deals:
    x['pay'] = PAY.get((x['a'], x['b']), '') if x['b'] else ''

# ---------------- policy
reg_geo = {'FDA': (39.03, -76.98), 'CMS': (39.31, -76.75), 'HHS': (38.89, -77.01), 'WH': (38.9, -77.04), 'USDOC': (38.89, -77.03), 'USTR': (38.9, -77.04),
           'CONGRESS': (38.89, -77.01), 'HRSA': (39.08, -77.15), 'FTC': (38.89, -77.02), 'EPA': (38.89, -77.03), 'NMPA': (39.9, 116.4), 'NHSA': (39.9, 116.4),
           'NHC': (39.9, 116.4), 'MOFCOM': (39.9, 116.4), 'GACC': (39.9, 116.4), 'SAMR': (39.9, 116.4), 'MEE': (39.9, 116.4), 'CAC': (39.9, 116.4), 'STATE_COUNCIL': (39.9, 116.4),
           'EMA': (52.34, 4.87), 'EC': (50.85, 4.35), 'ECHA': (60.17, 24.94), 'HTA': (50.85, 4.35), 'MHRA': (51.5, -0.12), 'UK_DHSC': (51.5, -0.13), 'PMDA': (35.68, 139.76),
           'MHLW': (35.68, 139.75), 'MFDS': (36.64, 127.49), 'OTHER_HA': (46.95, 7.44), 'OTHER': (47.37, 8.54)}
regs = []
rg_cnt = collections.Counter()
for r in C['regs']:
    la, lo = reg_geo.get(r['id'], (None, None))
    if la is None: continue
    key = (round(la), round(lo)); rg_cnt[key] += 1; k = rg_cnt[key] - 1
    ang = k * 2.3; rr = 0 if k == 0 else 4.5 + 1.2 * k
    regs.append(dict(id=r['id'], n=r['name'], full=r.get('full', ''), en=r.get('en', ''), jur=r.get('jur'), region=r.get('region'), color=r.get('color'),
                     ha=r.get('ha'), mandate=r.get('mandate', ''), stance=r.get('stance', []), g=[round(gx(lo) + rr * math.cos(ang), 2), round(gz(la) + rr * math.sin(ang), 2)]))
policies = C['policies']

# ---------------- archive
art_meta = {a_['id']: a_ for a_ in ARTS}
def parse_cn_date(s):
    m = re.match(r'(\d{4})年(\d{1,2})月(\d{1,2})日', s or '')
    return '%s-%02d-%02d' % (m.group(1), int(m.group(2)), int(m.group(3))) if m else ''
articles = []
for aid, role in ART_ROLE.items():
    am = art_meta.get(aid)
    if not am: print('WARN missing article', aid); continue
    articles.append(dict(id=aid, title=am['title'], d=parse_cn_date(am['date']), dt=am['date'], url=am['url'], kind=am['type'], t=role['t'], trig=role.get('trig', ''),
                         cov=[x for x in role.get('cov', []) if x in MAT], fw=role.get('fw', [])))
articles.sort(key=lambda x: x['d'])
ent_ids = set(cos.keys()) | set(mat_ids)
rels = []
for r in RELS:
    a_, b = cid(r['a']), cid(r['b'])
    if a_ not in ent_ids: print('WARN rel a', r['a'])
    if b not in ent_ids: print('WARN rel b', r['b'])
    rels.append(dict(a=a_, b=b, k=r['k'], ev=r['ev'], t=r['t'], src=r['src'][2:] if r['src'].startswith('A:') else r['src']))
    if r['k'] == 'deal': rels[-1]['pay'] = '' if (a_, b) in {('anthropic', 'novo')} else 'b'  # archive deals: a = licensor, b = payer
art_ids = {x['id'] for x in articles}
for x in rels:
    if x['src'] not in art_ids: print('WARN rel src not in articles', x['src'])
frames = []
for f in FRAMES:
    segs = []
    for s in f['segs']:
        segs.append(dict(n=s['n'], one=s.get('one', ''), mat=[m for m in s.get('mat', []) if m in MAT], dm=[[cid(x[0]), x[1]] for x in s.get('dm', [])],
                         rk=s.get('rk'), v=s.get('v')))
    frames.append(dict(id=f['id'], n=f['n'], kind=f['kind'], q=f.get('q', ''), src=[x[2:] for x in f['src']], segs=segs, axes=f.get('axes'), dims=f.get('dims'), note=f.get('note', '')))
for w in WORKFLOW: w['src'] = [x[2:] for x in w['src']]
mention = collections.defaultdict(set)
for x in rels:
    mention[x['a']].add(x['src']); mention[x['b']].add(x['src'])
for m in MATS:
    for s in m.get('src', []):
        if s.startswith('A:'): mention[m['id']].add(s[2:])

# ---------------- materials output
mats_out = []
for m in MATS:
    o = {k: m[k] for k in ['id', 'n', 'lane', 'stg', 'cat', 'one', 'st', 'stt', 'kpi', 'sup', 'sig', 'tx', 'mods', 'src', 'p'] if k in m}
    o['dbtl'] = m.get('dbtl', ''); o['rub'] = m.get('rub', {}); o['series'] = m.get('series')
    o['arts'] = sorted(mention.get(m['id'], []))
    mats_out.append(o)
# monkey: add external corroborating points (澎湃新闻 2026-07-16)
for o in mats_out:
    if o['id'] == 'nhp':
        o['ext'] = dict(src='澎湃新闻 2026-07', url='https://m.thepaper.cn/newsDetail_forward_33576801',
                        pts=[['2025-12', 12.5, '2025 年 12 月约 12–13 万'], ['2026-03', 13.1, '中科院上海药物所 450 只中标'], ['2026-06', 17.8, '中检院 40 只中标'], ['2026-06', 19.0, '中检院新招标预算单价'], ['2026-07', 20.0, '多地猴场售罄，突破 20 万']])

# ---------------- dossiers output (validate links)
dos_out = {}
for d in DOSS:
    o = dict(d)
    o['mats'] = [m for m in d.get('mats', []) if m in MAT]
    o['drugs'] = [x for x in d.get('drugs', []) if x in DR]
    miss = set(d.get('drugs', [])) - set(o['drugs'])
    if miss: print('WARN dossier drugs missing', d['id'], miss)
    if d['id'] not in TID: print('WARN dossier id not a tech', d['id'])
    o['fr'] = [dict(d=f[0], t=f[1], s=(f[2][2:] if f[2].startswith('A:') else f[2]), u=f[3], a=f[2].startswith('A:')) for f in d.get('fr', [])]
    dos_out[d['id']] = o

# ---------------- news feed (recent, non-future company events)
TODAY = '2026-10-24'
feed = []
for k, d in detail.items():
    for e in d.get('ev') or []:
        if e.get('fut') or not e.get('d') or e['d'] > TODAY: continue
        if e['d'] < '2026-06-01': continue
        feed.append(dict(co=k, d=e['d'], p=e.get('p'), f=e.get('f'), k=e.get('k'), t=e.get('t'), tone=e.get('tone'), imp=e.get('imp', 1)))
feed.sort(key=lambda e: (e['d'], e['imp']), reverse=True)
upcoming = []
for k, d in detail.items():
    for e in d.get('ev') or []:
        if e.get('fut') and e.get('d') and e['d'] >= TODAY and e['d'] <= '2027-06-30':
            upcoming.append(dict(co=k, d=e['d'], p=e.get('p'), f=e.get('f'), k=e.get('k'), t=e.get('t'), imp=e.get('imp', 1), cert=e.get('cert')))
upcoming.sort(key=lambda e: e['d'])

# ---------------- output
cos_out = []
for c in cos.values():
    o = {k: c[k] for k in ['id', 'n', 'en', 'kind', 'r', 'grp', 'tier', 'ln', 'u', 'p', 's', 'mt', 'dr', 'tx'] if k in c}
    for k in ['g', 'mcap', 'parent', 'fam', 'city', 'one', 'listing', 'hq']:
        if c.get(k) is not None and c.get(k) != '': o[k] = c[k]
    o['arts'] = sorted(mention.get(c['id'], []))
    cos_out.append(o)
drugs_out = [dict(id=d['id'], n=d['n'], en=d.get('en', ''), mod=d['mod'], y=d.get('y'), ph=d.get('ph'), techs=[t for t in d['techs'] if t in TID],
                  cos=[cid(x[0]) for x in d['cos']], role=[x[1] for x in d['cos']], inds=d.get('inds', []), ind=d.get('ind', ''), tgt=d.get('tgt', '')) for d in drugs6]
out = dict(asOf=V6['asOf'], built=TODAY, lanes=lanes, bands=BANDS, stg={k: list(v) for k, v in STG.items()}, stageName=stage_name, tier=TIER, uRows=[U_BIO, U_PHARMA],
           techs=techs, dossiers=dos_out, mats=mats_out, cos=cos_out, detail=detail, drugs=drugs_out, fam=FAM,
           people=list(people.values()), talent=talent, units=units, deals=deals, regs=regs, policies=policies,
           articles=articles, rels=rels, frames=frames, workflow=WORKFLOW, caveats=CAVEATS,
           geo=dict(dots=GEO['dots'], coast=GEO['coast'], J=GEO['J']), feed=feed[:80], upcoming=upcoming[:60],
           mods=V6['mods'], phases=V6['phases'], areas=V6['areas'], subdirs={s['id']: s['name'] for s in P['techSubdirs']})
js = json.dumps(out, ensure_ascii=False, separators=(',', ':'))
open(os.path.join(H, 'data.json'), 'w', encoding='utf-8').write(js)
print('techs', len(techs), 'mats', len(mats_out), 'cos', len(cos_out), '(boxes', sum(1 for c in cos_out if c['kind'] == 'box'), ') drugs', len(drugs_out),
      'rels', len(rels), 'articles', len(articles), 'talent', len(talent), 'deals', len(deals), 'regs', len(regs), 'bytes', len(js.encode()))
sizes = {k: len(json.dumps(v, ensure_ascii=False).encode()) for k, v in out.items()}
print(sorted(sizes.items(), key=lambda x: -x[1])[:10])
