"""给仓库全景页（财务看板网站的 /hub/）用的精简数据：每个实体的名字、连线和几项概况。

全景页把财务看板、疾病金字塔、临床竞争页、统一空间、空间盒子里的同一家公司、同一个药物、同一项技术连到一起。
它只读这份导出，不直接读 data/；战场归属、获批状态都按金字塔自己的规则算（arenas.arena_of 等），
两边说法不会不一致。这里只放和具体内容无关的规则。
"""
from . import arenas as AR


def _names(items):
    return {x['id']: x.get('name') for x in items}


def export(db):
    t = db.taxonomy
    aix = AR.index(db)
    dis_ids = {r['id'] for r in db.recs['disease']}
    cat_ids = {r['id'] for r in db.recs['catalog']}
    # 药物 → 适应证（疾病、治疗线、美国 / 中国状态）
    ind_by = {}
    for r in db.recs['indication']:
        ind_by.setdefault(r['drug'], []).append({
            'dis': r.get('dis'), 'setting': r.get('setting'),
            'us': (r.get('us') or {}).get('status'), 'cn': (r.get('cn') or {}).get('status')})
    drugs = []
    for r in db.recs['drug']:
        dis = []
        for x in (r.get('inds') or []) + ind_by.get(r['id'], []):
            if x.get('dis') and x['dis'] not in dis:
                dis.append(x['dis'])
        drugs.append({k: v for k, v in {
            'id': r['id'], 'name': r.get('name'), 'en': r.get('en'), 'mod': r.get('mod'), 'phase': r.get('phase'),
            'year': r.get('year'), 'targets': r.get('targets') or [], 'techs': r.get('techs') or [],
            'cos': [[c.get('c'), c.get('role') or ''] for c in r.get('cos') or [] if c.get('c')],
            'dis': dis, 'inds': ind_by.get(r['id'], []),
        }.items() if v not in (None, '', [])})
    trials = []
    for x in db.recs['trial']:
        a = AR.arena_of(db, x, aix)
        trials.append({k: v for k, v in {
            'id': x['id'], 'name': x.get('name'), 'drug': x.get('drug'), 'partners': x.get('partners') or [],
            'dis': x.get('dis'), 'setting': x.get('setting'), 'phase': x.get('phase'), 'status': x.get('status'),
            'readout': x.get('readout'), 'arena': a['id'] if a else None,
        }.items() if v not in (None, '', [])})
    diseases = [{k: v for k, v in {
        'id': r['id'], 'name': r.get('name'), 'en': r.get('en'), 'area': r.get('area'), 'deep': True,
        'gap': r.get('gap'), 'status': r.get('status'), 'gapText': r.get('gapText'), 'techs': r.get('techs') or [],
    }.items() if v not in (None, '', [])} for r in db.recs['disease']]
    diseases += [{k: v for k, v in {'id': r['id'], 'name': r.get('name'), 'en': r.get('en'), 'area': r.get('area')}.items()
                  if v not in (None, '')} for r in db.recs['catalog'] if r['id'] not in dis_ids]
    nodes = [{k: v for k, v in {
        'id': r['id'], 'name': r.get('name'), 'en': r.get('en'), 'year': r.get('year'), 'stage': r.get('stage'),
        'pillar': r.get('pillar'), 'desc': r.get('desc'), 'pre': r.get('pre') or [],
    }.items() if v not in (None, '', [])} for r in db.recs['node']]
    return {
        'version': db.meta.get('version') or db.meta.get('dataVersion'),
        'companies': [dict({k: r.get(k) for k in ('id', 'name', 'en', 'region', 'roleType') if r.get(k)}, **_pipe(db, r['id'])) for r in db.recs['company']],
        'drugs': drugs, 'diseases': diseases, 'nodes': nodes, 'trials': trials,
        'targets': [{k: r.get(k) for k in ('id', 'sym', 'name', 'cls') if r.get(k)} for r in db.recs['target']],
        'arenas': [{k: a.get(k) for k in ('id', 'name', 'en', 'dis', 'sub', 'setting') if a.get(k)} for a in db.recs.get('arena', [])],
        'catalog': sorted(cat_ids - dis_ids),
        'aliases': db.aliases.get('ids', {}),
        'names': {
            'phases': _names(t['phases']), 'mods': _names(t['mods']), 'areas': _names(t['areas']),
            'settings': _names(t['settings']), 'trialstatus': _names(t['trialstatus']), 'trialphase': _names(t['trialphase']),
            'regstatus': _names(t['regstatus']), 'stages': _names(t['stages']), 'pillars': _names(t.get('pillars', [])),
            'gaps': _names(t['gaps']), 'roletypes': _names(t['roletypes']), 'tclasses': _names(t['tclasses']),
        },
    }


def _pipe(db, co):
    """公司管线摘要（全景页“公司管线”一栏）：资产数、在研和已上市的条目数、III 期及以后、最近一次更新。"""
    its = [p for p in db.recs.get('pipe', []) if p['co'] == co]
    if not its:
        return {}
    live = [p for p in its if p.get('status') in ('active', 'approved')]
    late = sum(1 for p in live if p['phase'] in ('p3', 'filed', 'approved'))
    return {'pipe': {'a': len({p['aid'] for p in its}), 'i': len(live), 'late': late, 'last': max(p.get('last') or '' for p in its)}}
