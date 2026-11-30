"""金字塔布局：由数据算出每个点的位置。确定性（同样的数据永远得到同样的坐标），不需要也不允许手放坐标。

规则（与原页面一致，只修了“待补”药物堆在中心的问题）：
  L0 疾病   x = 治疗领域分列，同列内沿 z 均分
  L1 分型   围在所属疾病正下方一圈
  L2 靶点   放在它的分型、以及作用于它的药物的首个适应证疾病的平均位置下方
  L3 药物   放在它的靶点平均位置下方；没有靶点时放在首个适应证下方；两者都没有 → 后排“待补”带
  L4–L8 节点 x = 药物形态分区，z = 层内阶段分带，带内按年份由前往后
相邻点用局部推开（只在水平面内）避免重叠；抖动由 id 的哈希决定，新增一个点只会挤动它附近的点。
"""
import hashlib, math
from collections import defaultdict

TAU = math.pi * 2


def hrand(key, salt=''):
    h = hashlib.md5((salt + str(key)).encode('utf-8')).hexdigest()
    return int(h[:12], 16) / float(1 << 48)


def relax(items, half_w, iters, gap):
    """局部推开：只在 x/z 平面内，每轮用网格找邻居，推完再夹回层的边界。items: dict(x, z, s)。"""
    if len(items) < 2:
        for o in items:
            o['x'] = max(-half_w, min(half_w, o['x'])); o['z'] = max(-half_w, min(half_w, o['z']))
        return
    cell = max(o['s'] for o in items) * 2 + gap
    for _ in range(iters):
        grid = defaultdict(list)
        for i, o in enumerate(items):
            grid[(int(math.floor(o['x'] / cell)), int(math.floor(o['z'] / cell)))].append(i)
        moved = False
        for (cx, cz), idxs in grid.items():
            near = []
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    near.extend(grid.get((cx + dx, cz + dz), ()))
            for a in idxs:
                A = items[a]
                for b in near:
                    if b <= a:
                        continue
                    B = items[b]
                    dx, dz = B['x'] - A['x'], B['z'] - A['z']
                    d = math.hypot(dx, dz) or 0.01
                    mn = A['s'] + B['s'] + gap
                    if d < mn:
                        if d == 0.01:
                            ang = TAU * hrand(str(a) + ':' + str(b))
                            dx, dz = math.cos(ang) * 0.01, math.sin(ang) * 0.01
                        p = (mn - d) / d * 0.5
                        A['x'] -= dx * p; A['z'] -= dz * p
                        B['x'] += dx * p; B['z'] += dz * p
                        moved = True
        for o in items:
            o['x'] = max(-half_w, min(half_w, o['x']))
            o['z'] = max(-half_w, min(half_w, o['z']))
        if not moved:
            break


def year_frac(y, scale):
    if y is None:
        return 0.5
    if y <= scale[0][0]:
        return scale[0][1]
    for i in range(1, len(scale)):
        if y <= scale[i][0]:
            a, fa = scale[i - 1]; b, fb = scale[i]
            return fa + (fb - fa) * (y - a) / (b - a)
    return 1.0


def compute(db):
    cfg = db.layout_cfg
    L = cfg['layers']; Y = [l['y'] for l in L]; W = [l['halfWidth'] for l in L]
    SZ = cfg['sizes']; RG = cfg['relax']['gap']; RI = cfg['relax']['iters']; JT = cfg['jitter']
    areas = [a['id'] for a in db.taxonomy['areas']]; ai = {a: i for i, a in enumerate(areas)}
    mods = [m['id'] for m in db.taxonomy['mods']]
    col = lambda i: -W[0] + 2 * W[0] * (i + 0.5) / len(areas)
    P = {k: {} for k in ('disease', 'catalog', 'subtype', 'target', 'drug', 'node')}
    parked = []

    # ---- L0 疾病 + 疾病目录
    top = [dict(k='disease', id=d['id'], area=d['area'], s=SZ['disease']) for d in db.recs['disease']] + \
          [dict(k='catalog', id=c['id'], area=c['area'], s=SZ['catalog']) for c in db.recs['catalog']]
    by_area = defaultdict(list)
    for o in top:
        by_area[o['area']].append(o)
    # z 只由自己的 id 决定（深度疾病在后半、疾病目录在前半），所以增删一个疾病不会让同列其它疾病重新排队
    for a, grp in by_area.items():
        for o in grp:
            o['x'] = col(ai.get(a, 0)) + (hrand(o['id'], 'x0') - 0.5) * JT['L0']
            f = 0.06 + 0.88 * hrand(o['id'], 'z0')
            o['z'] = -W[0] * f if o['k'] == 'disease' else W[0] * f
    relax(top, W[0], RI['L0'], RG['L0'])
    for o in top:
        P[o['k']][o['id']] = [o['x'], Y[0], o['z']]
    sc = lambda l: W[l] / W[0]

    # ---- L1 分型
    subs_of = defaultdict(list)
    for s in db.recs['subtype']:
        subs_of[s['dis']].append(s)
    items = []
    for dis, ss in subs_of.items():
        d = P['disease'].get(dis)
        if not d:
            continue
        n = len(ss)
        for j, s in enumerate(ss):
            a = j / n * TAU
            items.append(dict(id=s['key'], s=SZ['subtype'], x=d[0] * sc(1) + math.cos(a) * (4 + n), z=d[2] * sc(1) + math.sin(a) * (4 + n)))
    relax(items, W[1], RI['L1'], RG['L1'])
    for o in items:
        P['subtype'][o['id']] = [o['x'], Y[1], o['z']]

    # ---- 首个适应证（药物、靶点的锚）
    def primary(r):
        for x in r.get('inds') or []:
            if x.get('dis') in P['disease']:
                return ('disease', x['dis'])
            if x.get('dis') in P['catalog']:
                return ('catalog', x['dis'])
        return None

    def area_of_ind(x):
        d = db.get('disease', x.get('dis')) or db.get('catalog', x.get('dis'))
        return d['area'] if d else None

    # ---- L2 靶点
    t_subs = defaultdict(list); t_drugs = defaultdict(list)
    for s in db.recs['subtype']:
        for t in s.get('targets') or []:
            t_subs[t].append(s['key'])
    for r in db.recs['drug']:
        for t in r.get('targets') or []:
            t_drugs[t].append(r)
    items = []
    for t in db.recs['target']:
        pts = [[P['subtype'][k][0] * W[2] / W[1], P['subtype'][k][2] * W[2] / W[1]] for k in t_subs[t['id']] if k in P['subtype']]
        for r in t_drugs[t['id']]:
            pk = primary(r)
            if pk:
                p = P[pk[0]][pk[1]]; pts.append([p[0] * sc(2), p[2] * sc(2)])
        if pts:
            x = sum(p[0] for p in pts) / len(pts); z = sum(p[1] for p in pts) / len(pts)
        else:
            cnt = defaultdict(int)
            for k in t_subs[t['id']]:
                cnt[db.get('disease', db.get('subtype', k)['dis'])['area']] += 1
            for r in t_drugs[t['id']]:
                for a in {area_of_ind(x) for x in r.get('inds') or []}:
                    if a: cnt[a] += 1
            best = max(cnt, key=cnt.get) if cnt else areas[0]
            x, z = col(ai.get(best, 0)) * sc(2), 0.0
        items.append(dict(id=t['id'], s=SZ['target'], x=x, z=z))
    relax(items, W[2], RI['L2'], RG['L2'])
    for o in items:
        P['target'][o['id']] = [o['x'], Y[2], o['z']]

    # ---- L3 药物
    sec = sectors(db)
    items = []; park = []
    pk_cfg = cfg['parking']
    for r in db.recs['drug']:
        tg = [P['target'][t] for t in (r.get('targets') or []) if t in P['target']]
        if tg:
            x = sum(p[0] for p in tg) / len(tg) * W[3] / W[2]; z = sum(p[2] for p in tg) / len(tg) * W[3] / W[2]
        else:
            pk = primary(r)
            if pk:
                p = P[pk[0]][pk[1]]; x, z = p[0] * sc(3), p[2] * sc(3)
            else:
                f0, f1 = sec.get(r.get('mod'), (0, 1))
                x = -W[3] + 2 * W[3] * (f0 + (f1 - f0) * (0.1 + 0.8 * hrand(r['id'], 'px')))
                z = -W[3] * (pk_cfg['zFrac'] - pk_cfg['depth'] * hrand(r['id'], 'pz'))
                park.append(dict(id=r['id'], s=SZ['drug'], x=x, z=z)); parked.append(r['id'])
                continue
        items.append(dict(id=r['id'], s=SZ['drug'], x=x + (hrand(r['id'], 'x3') - 0.5) * JT['L3'], z=z + (hrand(r['id'], 'z3') - 0.5) * JT['L3']))
    relax(items + park, W[3], RI['L3'], RG['L3'])
    for o in items + park:
        P['drug'][o['id']] = [o['x'], Y[3], o['z']]

    # ---- L4–L8 技术 · 方法 · 证据节点
    st_layer = {}
    for li, l in enumerate(L):
        for k, s in enumerate(l.get('stages') or []):
            st_layer[s] = (li, k, len(l['stages']))
    by_layer = defaultdict(list)
    ys = cfg['yearScale']
    for n in db.recs['node']:
        if n.get('stage') not in st_layer:
            continue
        li, k, ns = st_layer[n['stage']]
        w = W[li]
        f0, f1 = sec.get(n.get('mod'), (0, 1))
        x = -w + 2 * w * (f0 + (f1 - f0) * (0.15 + 0.7 * hrand(n['id'], 'nx')))
        z = -w + 2 * w * (k + 0.12 + 0.76 * year_frac(n.get('year'), ys)) / ns
        by_layer[li].append(dict(id=n['id'], s=SZ['node_by_imp'][min(4, max(1, n.get('imp') or 3))], x=x, z=z))
    for li, its in by_layer.items():
        relax(its, W[li], RI['nodes'], RG['nodes'])
        for o in its:
            P['node'][o['id']] = [o['x'], Y[li], o['z']]

    for k in P:
        for key, p in P[k].items():
            P[k][key] = [round(v, 2) for v in p]
    return dict(pos=P, parked=parked, sectors=sec, layers=L)


def sectors(db, frozen=True):
    """药物形态在横向上的分区：节点越多分得越宽（60%），每个形态保底 40%/形态数。

    config/layout.json 里有 sectors 时直接用（“冻结”），这样新增一个节点不会让所有节点的横向位置一起微移。
    要按最新数量重新分区：python3 pyr.py layout --freeze-sectors（所有技术节点会整体移动，建议在发布节点做）。
    """
    mods = [m['id'] for m in db.taxonomy['mods']]
    fz = db.layout_cfg.get('sectors')
    if frozen and isinstance(fz, dict) and set(mods) <= set(fz):
        return {m: tuple(fz[m]) for m in mods}
    cnt = defaultdict(int)
    for n in db.recs['node']:
        cnt[n.get('mod')] += 1
    N = max(1, len(db.recs['node']))
    w = [0.6 * cnt[m] / N + 0.4 / len(mods) for m in mods]
    s = sum(w); acc = 0.0; out = {}
    for m, x in zip(mods, w):
        out[m] = (acc / s, (acc + x) / s); acc += x
    return out


def overlaps(db, res, ratio=None):
    """布局后仍明显重叠的点对（同一层内，距离 < (半径和) × ratio）。"""
    ratio = ratio or db.layout_cfg['overlap']['warnRatio']
    SZ = db.layout_cfg['sizes']
    size = {'disease': lambda r: SZ['disease'], 'catalog': lambda r: SZ['catalog'], 'subtype': lambda r: SZ['subtype'],
            'target': lambda r: SZ['target'], 'drug': lambda r: SZ['drug'],
            'node': lambda r: SZ['node_by_imp'][min(4, max(1, r.get('imp') or 3))]}
    pts = []
    for k, m in res['pos'].items():
        for key, p in m.items():
            rec = db.get(k, key)
            pts.append((k, key, p, size[k](rec)))
    by_y = defaultdict(list)
    for t in pts:
        by_y[t[2][1]].append(t)
    out = []
    for y, arr in by_y.items():
        cell = 8.0; grid = defaultdict(list)
        for i, t in enumerate(arr):
            grid[(int(t[2][0] // cell), int(t[2][2] // cell))].append(i)
        for (cx, cz), idxs in grid.items():
            near = [j for dx in (-1, 0, 1) for dz in (-1, 0, 1) for j in grid.get((cx + dx, cz + dz), ())]
            for a in idxs:
                for b in near:
                    if b <= a:
                        continue
                    A, B = arr[a], arr[b]
                    d = math.hypot(A[2][0] - B[2][0], A[2][2] - B[2][2])
                    if d < (A[3] + B[3]) * ratio:
                        out.append((A[0] + ':' + A[1], B[0] + ':' + B[1], round(d, 2)))
    return out
