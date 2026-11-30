"""页面背景连线：全部由数据字段按 schema.DERIVED 的规则推出。改连线 = 改数据字段，不改这里。"""


def derive(db):
    st = db.stage_index()
    ND = db.idx['node']
    bridge = db.layout_cfg['bridge']['drugToNodes']
    E = []  # (type, aKind, aKey, bKind, bKey, year)
    for s in db.recs['subtype']:
        if s.get('dis') in db.idx['disease']:
            E.append(('E1', 'disease', s['dis'], 'subtype', s['key'], 0))
        for t in s.get('targets') or []:
            if t in db.idx['target']:
                E.append(('E2', 'subtype', s['key'], 'target', t, 0))
    for r in db.recs['drug']:
        tg = [t for t in r.get('targets') or [] if t in db.idx['target']]
        for t in tg:
            E.append(('E3', 'target', t, 'drug', r['id'], 0))
        if not tg:
            for x in r.get('inds') or []:
                if x.get('sub') in db.idx['subtype']:
                    E.append(('E4', 'subtype', x['sub'], 'drug', r['id'], 0))
                elif x.get('dis') in db.idx['disease']:
                    E.append(('E4', 'disease', x['dis'], 'drug', r['id'], 0))
                elif x.get('dis') in db.idx['catalog']:
                    E.append(('E4', 'catalog', x['dis'], 'drug', r['id'], 0))
        ts = sorted([t for t in r.get('techs') or [] if t in ND], key=lambda t: (st.get(ND[t]['stage'], 99), ND[t].get('year') or 0))
        for t in ts[:bridge]:
            E.append(('E5', 'drug', r['id'], 'node', t, ND[t].get('year') or 0))
    for n in db.recs['node']:
        for p in n.get('pre') or []:
            if p in ND:
                E.append(('E6', 'node', p, 'node', n['id'], max(ND[p].get('year') or 0, n.get('year') or 0)))
    seen = set(); out = []
    for e in E:
        k = (e[0], e[1], e[2], e[3], e[4])
        if k not in seen:
            seen.add(k); out.append(e)
    return out
