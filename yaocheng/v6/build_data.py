#!/usr/bin/env python3
"""Build compact data for the v6 prototype (space box + tech tree).
Reads scratchpad/data/{CITY,SPACE,V5,PHARMA}.json (extracted from the user's package) and writes v6/data.json.
Run with python3 -I.
"""
import json, re, sys, collections, os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(BASE, 'data')
S = json.load(open(os.path.join(D, 'SPACE.json')))
V = json.load(open(os.path.join(D, 'V5.json')))
C = json.load(open(os.path.join(D, 'CITY.json')))
P = json.load(open(os.path.join(D, 'PHARMA.json')))

ASOF = V['asOf']  # 2026-10-16
K = V['K']

# ---------- helpers ----------
def r1(x, n=1):
    if x is None:
        return None
    return round(x, n)

FX = {'USD': 1.0, 'EUR': 1.10, 'CHF': 1.15, 'JPY': 0.0068, 'CNY': 0.14, 'RMB': 0.14, 'HKD': 0.128, 'DKK': 0.15}
NUM = re.compile(r'(USD|EUR|CHF|JPY|CNY|RMB|HKD|DKK)?\s*([0-9]+(?:\.[0-9]+)?)(?:\s*[–-]\s*([0-9]+(?:\.[0-9]+)?))?\s*(bn|m)(?![a-z])', re.I)

def parse_value(v):
    """Return (usd_bn or None, approx_flag, upfront_usd_bn or None). Per-share figures are ignored."""
    if not v:
        return None, False, None
    if '每股' in v or '/股' in v:
        return None, False, None
    cur = None
    toks = []
    last = 0
    for m in NUM.finditer(v):
        c = (m.group(1) or '').upper() or cur or 'USD'
        cur = c
        a = float(m.group(3) or m.group(2))
        unit = m.group(4).lower()
        bn = a / 1000.0 if unit == 'm' else a
        seg = v[last:m.start()]
        post = v[m.end():m.end() + 3]
        last = m.end()
        if post.startswith('首付'):
            lab = 'up'
        elif '里程碑' in seg or '上限' in seg:
            lab = 'ms'
        elif '首付' in seg or '近期付款' in seg:
            lab = 'up'
        elif any(k in seg for k in ('总额', '潜在', '累计', '最高')):
            lab = 'tot'
        else:
            lab = ''
        toks.append({'usd': bn * FX.get(c, 1.0), 'cur': c, 'pre': lab})
    if not toks:
        return None, False, None
    approx = any(t['cur'] != 'USD' for t in toks)
    up = [t for t in toks if t['pre'] == 'up']
    ms = [t for t in toks if t['pre'] == 'ms']
    tot = [t for t in toks if t['pre'] == 'tot']
    upfront = up[0]['usd'] if up else None
    if tot:
        val = max(t['usd'] for t in tot)
        if upfront and upfront > val:
            val = upfront
    elif up and ms:
        val = up[0]['usd'] + max(t['usd'] for t in ms)
    else:
        val = max(t['usd'] for t in toks)
    return round(val, 3), approx, (round(upfront, 3) if upfront else None)

def deal_kind(d):
    s = d['t'] + ' ' + d['v'] + ' ' + d['w']
    if re.search(r'回购|分红|股息', s) or d['w'] in ('股东', 'Shareholders'):
        return 'return'
    if re.search(r'债券|融资|募资|配售|上市|可转债|转换', s):
        return 'finance'
    if re.search(r'出售|剥离|转让', s):
        return 'divest'
    if re.search(r'收购|股权价值|企业价值|交割现金|取得Dundalk|取得SmartDose', s):
        return 'ma'
    return 'license'

FACE_OF = {}
FIN_K = {'earnings', 'guidance', 'dividend', 'buyback', 'debt', 'convertible', 'placement', 'rating', 'restatement', 'stock_move', 'expense', 'investor_day', 'insider_buy'}

def ev_face(e):
    f, k = e['f'], e['k']
    if f == 'capital':
        return 'fin' if k in FIN_K else 'deal'
    if f == 'supply':
        return 'deal'
    return {'market': 'mkt', 'tech': 'pipe', 'org': 'org', 'policy': 'pol'}[f]

CO_CITY = {c['id']: c for c in C['companies']}
PEOPLE = {p['id']: p for p in C['people']}

# chain column & region row
def col_of(co):
    g = V['scope'][co]['grp']
    if g == 'cxo':
        return 'cxo'
    if g == 'biotech' or co == 'akeso':
        return 'bio'
    return 'pharma'

def row_of(co):
    r = CO_CITY[co]['region']
    return {'us': 'us', 'eu': 'eu'}.get(r, 'asia')

AREA = {a['id']: a['name'] for a in P['areas']}
MODN = C['mods']
PHN = C['phases']

PH_DRUG = {d['id']: d for d in P['drugs']}

companies = {}
for co in K:
    b = S['boards'][co]
    cc = CO_CITY[co]
    sc = V['scope'][co]
    cap = V['cap'][co]
    m = cap['m']
    fin = b['fin']

    def per(x):
        return {
            'p': x['p'], 's': x['s'], 'e': x['e'], 'rev': r1(x['rev']), 'ni': r1(x['ni']), 'rd': r1(x['rd']), 'op': r1(x['op']),
            'prod': [[n, r1(v)] for n, v in (x.get('prod') or []) if v is not None],
            'reg': [[n, r1(v)] for n, v in (x.get('reg') or []) if v is not None],
            'seg': [[n, r1(v)] for n, v in (x.get('seg') or []) if v is not None],
        }

    # events
    evs = []
    for e in S['comp'][co]['ev']:
        fut = bool(e['fut']) or e['d'] > ASOF
        evs.append({'d': e['d'], 'p': e['p'], 'f': ev_face(e), 'k': e['k'], 't': e['t'], 'tone': e['tone'], 'imp': e['imp'],
                    'cert': e['cert'], 'fut': fut, 'prods': e['prods'][:4]})
    evs.sort(key=lambda e: e['d'])

    # people & talent
    ppl = [p for p in C['people'] if p['co'] == co]
    people = [{'n': p['name'], 't': p['title'], 'r': p['role'], 'tier': p['tier'], 'since': p['since'],
               'prev': [x['org'] for x in p.get('prev', [])][:3]} for p in ppl]
    t_in, t_out = [], []
    for c in C['careers']:
        if c['kind'] != 'co':
            continue
        pp = PEOPLE.get(c['p'], {})
        if c['to'] == co and c['from'] != co:
            t_in.append({'co': c['from'], 'org': c['org'], 'role': c['role'], 'who': pp.get('name', ''), 'now': pp.get('title', '')})
        if c['from'] == co and c['to'] != co:
            t_out.append({'co': c['to'], 'org': c['org'], 'role': c['role'], 'who': pp.get('name', ''), 'now': pp.get('title', '')})

    rel = V['rel'][co]
    deals = []
    for d in rel['deals']:
        usd, approx, up = parse_value(d['v'])
        deals.append({'d': d['d'], 'w': d['w'], 't': d['t'], 'v': d['v'], 'usd': usd, 'approx': approx, 'up': up, 'k': deal_kind(d)})
    deals.sort(key=lambda x: x['d'])

    assets = []
    for a in b['pipe']['assets']:
        assets.append({'n': a['n'], 'c': a['c'], 'mod': a['mod'], 'tgt': a['tgt'], 'area': a['area'], 'ind': a['ind'], 'ph': a['ph'],
                       'partner': a['partner'], 'nx': a['nx'], 'note': a['note'], 'pyr': a['pyr'] if a.get('pyr') in PH_DRUG else None})

    fin_gaps = [g for g in b.get('gaps', []) if g.startswith('fin')]
    pipe_gaps = [g for g in b.get('gaps', []) if g.startswith('pipeline')]

    companies[co] = {
        'id': co, 'zh': sc['zh'], 'en': cc['en'], 'grp': sc['grp'], 'col': col_of(co), 'row': row_of(co), 'city': sc['city'],
        'hq': cc['hq'], 'listing': cc['listing'], 'one': cc['one'], 'structure': cc.get('structure', ''),
        'segments': [[s['name'], s.get('share')] for s in cc.get('segments', [])],
        'cap': {'sym': cap['sym'], 'px': m.get('px'), 'cur': m.get('cur'), 'mcap': m.get('mcapUSD'), 'ev': m.get('evUSD'), 'pe': r1(m.get('pe')),
                'fpe': r1(m.get('fpe')), 'rev': m.get('revUSD'), 'fcf': m.get('fcfUSD'), 'cash': m.get('cashUSD'), 'debt': m.get('debtUSD'),
                'emp': m.get('emp'), 'gm': r1(m.get('grossM'), 3), 'om': r1(m.get('opM'), 3), 'nm': r1(m.get('netM'), 3), 'dy': r1(m.get('divY'), 4),
                'hi': m.get('hi52'), 'lo': m.get('lo52'), 'series': [r1(x) for x in cap['px']]},
        'fin': {'cur': fin['cur'], 'unit': fin['unit'], 'fyEnd': fin['fyEnd'], 'note': fin['note'],
                'annual': [per(x) for x in fin['annual']], 'q': [per(x) for x in fin['quarters']], 'gaps': fin_gaps},
        'mkt': [{'n': x['n'], 'v': r1(x['v']), 'pv': r1(x['pv']), 'g': r1(x['g'], 3)} for x in b['mkt']], 'mktPeriod': b.get('mktPeriod'),
        'loe': [{'p': x['p'], 'us': x['us'], 'eu': x['eu']} for x in V['loe'].get(co, [])],
        'pipe': {'assets': assets, 'note': b['pipe'].get('note', ''), 'asOf': b['pipe'].get('asOf'), 'gaps': pipe_gaps},
        'ai': [{'n': x['n'], 'kind': x['kind'], 'scope': x['scope'], 'since': x['since'], 'value': x.get('value')} for x in b.get('ai', [])],
        'pol': [{'n': x['n'], 'reg': x['reg'], 'lv': x['lv'], 'imp': x['imp'], 'prods': x['prods'], 'since': x['since'], 'st': x['st'], 't': x['t']} for x in b['pol']['exp']],
        'people': people, 'tin': t_in, 'tout': t_out,
        'deals': deals,
        'part': [{'id': p['id'], 'n': p['n'], 'k': p['k'], 't': p['t'], 'd': p['d'], 'in': bool(p.get('inScope'))} for p in rel['part']],
        'hist': [{'y': h['y'], 't': h['t']} for h in rel['hist']],
        'comp': [{'id': x['id'], 'n': x['n'], 'w': x['w'], 'why': x['why'], 'dn': x['dn'], 'hows': x.get('hows', []), 'in': bool(x.get('inScope'))} for x in rel['comp']],
        'talent': rel['talent'],
        'serv': V['serv'].get(co),
        'prodSummary': b['prodn'].get('summary', ''),
        'ev': evs,
    }

# ---------- tech tree ----------
NODES = {n['id']: n for n in P['nodes']}
used = {t for d in P['drugs'] for t in d['techs']}
inc = [n for n in P['nodes'] if n['dom'] in ('tech', 'science', 'method') or n['id'] in used or n.get('isFuture')]
incset = {n['id'] for n in inc}
tnodes = []
for n in inc:
    evo = n.get('evo') or {}
    tnodes.append({'id': n['id'], 'n': n['name'], 'en': n['en'], 'y': n['year'], 'ax': bool(n['approx']), 'st': n['stage'], 'mod': n['mod'],
                   'kind': n['kind'], 'imp': n['imp'], 'pre': [p for p in n['pre'] if p in incset], 'desc': n['desc'],
                   'era': evo.get('era', ''), 'solved': evo.get('solved', ''), 'limit': evo.get('limit', ''),
                   'pl': n['pillar'], 'sd': n['subDir'], 'fut': bool(n.get('isFuture')), 'dom': n['dom']})

drugs = []
for d in P['drugs']:
    drugs.append({'id': d['id'], 'n': d['name'], 'en': d['en'], 'mod': d['mod'], 'y': d.get('year'), 'ph': d['phase'],
                  'techs': [t for t in d['techs'] if t in incset], 'cos': [[c['c'], c['role']] for c in d['cos']],
                  'inds': [i.get('dis') for i in d.get('inds', [])][:4], 'ind': d.get('indText', ''), 'tgt': d.get('target', ''),
                  'evd': (d.get('ev') or {}).get('date', '') if not d.get('year') else '', 'note': d.get('note', '')})

PH_CO = {c['id']: c['name'] for c in P['companies']}

tree = {
    'pillars': [{'id': p['id'], 'n': p['name'], 'en': p['en'], 'c': p['color'], 'desc': p.get('desc', '')} for p in P['techPillars']],
    'subdirs': [{'id': s['id'], 'pl': s['pillar'], 'n': s['name'], 'focus': s.get('focus', '')} for s in P['techSubdirs']],
    'stages': [{'id': s['id'], 'n': s['name']} for s in P['stages']],
    'mods': {m['id']: m['name'] for m in P['mods']},
    'nodes': tnodes, 'drugs': drugs, 'coNames': PH_CO,
}

out = {'asOf': ASOF, 'cos': companies, 'order': K, 'bench': {'n': V['bench']['XLV']['n'], 'series': [r1(x) for x in V['bench']['XLV']['px']]},
       't0': V['cap']['az']['t0'], 't1': V['cap']['az']['t1'], 'areas': AREA, 'mods': MODN, 'phases': PHN, 'tree': tree}

dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data.json')
with open(dst, 'w') as f:
    json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
print('wrote', dst, os.path.getsize(dst), 'bytes; nodes', len(tnodes), 'drugs', len(drugs))
# report deals parse
for co in K:
    for d in companies[co]['deals']:
        print(f"{co:12s} {d['d']:10s} {d['k']:8s} {str(d['usd']):8s} up={d['up']} {'~' if d['approx'] else ' '} | {d['v']}")
