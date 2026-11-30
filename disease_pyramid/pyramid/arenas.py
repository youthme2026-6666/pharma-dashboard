"""临床战场（arena）：同一群病人上的竞争。

一块战场 = 疾病 + 分型 + 治疗线，再按入组条件切成 1–2 个维度的格子（例如组织学 × PD-L1）。
试验用 cells 写明覆盖哪些格子；两项试验覆盖的格子有重叠，就是将来会在同一群病人身上碰面的对手。
试验组 / 对照组方案（arm_rx / ctrl_rx）把试验连成证据网络：同一对照可以并排，经过中间方案相连的只能看连接路径。

这里只放和具体内容无关的规则；战场、方案、标注全部在 data/ 里。
"""
import itertools
import re

from .schema import TRIAL_REGIONS

AXIS_ID = re.compile(r'^[a-z0-9]+$')
ARENA_ID = re.compile(r'^[a-z0-9_]+$')
EXPECT = re.compile(r'^>?\d{4}(-(0[1-9]|1[0-2]|Q[1-4]|H[12]))?$')


def arena_key(rec):
    return (rec.get('dis'), rec.get('sub') or None, rec.get('setting'))


def index(db):
    """(疾病, 分型, 治疗线) → 战场。分型为空的战场接住该疾病、该治疗线下所有分型的试验（除非有更具体的战场）。"""
    exact, loose = {}, {}
    for a in db.recs.get('arena', []):
        k = arena_key(a)
        if k[1]:
            exact[k] = a
        else:
            loose[(k[0], k[2])] = a
    return exact, loose


def arena_of(db, t, ix=None):
    exact, loose = ix or index(db)
    return exact.get(arena_key(t)) or loose.get((t.get('dis'), t.get('setting')))


def axes_problems(a):
    """战场的切分维度写法：1–2 个维度，id 合法且不重复，每个维度至少 2 个值。"""
    out = []
    if not ARENA_ID.match(str(a.get('id') or '')):
        out.append('id 只能用小写字母、数字、下划线（它会出现在页面地址里）')
    axes = a.get('axes')
    if not isinstance(axes, list) or not 1 <= len(axes) <= 2:
        return out + ['axes 要有 1–2 个维度']
    seen = set()
    for ax in axes:
        if not isinstance(ax, dict) or not AXIS_ID.match(str(ax.get('id') or '')) or not ax.get('name'):
            out.append(f'维度 {ax!r} 要有 id（小写字母和数字）和 name')
            continue
        if ax['id'] in seen:
            out.append(f'维度 {ax["id"]} 重复')
        seen.add(ax['id'])
        vals = ax.get('values') or []
        vids = [v.get('id') for v in vals if isinstance(v, dict)]
        if len(vals) < 2 or len(vids) != len(vals) or not all(AXIS_ID.match(str(v or '')) for v in vids) or not all(v.get('name') for v in vals):
            out.append(f'维度 {ax["id"]} 的 values 至少 2 个，每个都要有 id（小写字母和数字）和 name')
        elif len(set(vids)) != len(vids):
            out.append(f'维度 {ax["id"]} 的值重复')
    return out


def cells_problems(a, cells):
    """试验的 cells 是否对得上它所在战场的维度。"""
    if cells is None:
        return []
    if not isinstance(cells, dict):
        return ['cells 应写成 {轴id: [值id…]}']
    axes = {ax['id']: {v['id'] for v in ax.get('values') or []} for ax in a.get('axes') or [] if isinstance(ax, dict) and ax.get('id')}
    out = []
    for k, vs in cells.items():
        if k not in axes:
            out.append(f'轴 {k} 不在战场 {a["id"]} 里（可选：{", ".join(axes)}）')
        elif not isinstance(vs, list) or not vs:
            out.append(f'{k} 应写成非空列表')
        else:
            bad = [v for v in vs if v not in axes[k]]
            if bad:
                out.append(f'{k} 的值 {", ".join(map(str, bad))} 不认识（可选：{", ".join(sorted(axes[k]))}）')
    return out


def covered(a, cells):
    """试验覆盖的全部格子，每个格子是各维度值 id 组成的元组（按 axes 顺序）。"""
    lists = []
    for ax in a.get('axes') or []:
        allv = [v['id'] for v in ax.get('values') or []]
        pick = (cells or {}).get(ax['id'])
        lists.append([v for v in allv if v in pick] if pick else allv)
    return [tuple(c) for c in itertools.product(*lists)]


def trial_problems(t):
    out = []
    if t.get('region') and t['region'] not in TRIAL_REGIONS:
        out.append(f'region="{t["region"]}" 不认识（可选：{", ".join(TRIAL_REGIONS)}）')
    if t.get('expect') and not EXPECT.match(t['expect']):
        out.append(f'expect="{t["expect"]}" 应写 YYYY-MM、YYYY-Q1…Q4、YYYY-H1/H2、YYYY 或 >YYYY')
    return out


# ---------------------------------------------------------------- 导入标注（tag-trials）
TAG_COLS = ['trial', 'cells', 'arm_rx', 'ctrl_rx', 'region', 'extra', 'expect', 'expect_note', 'sources', 'note']


def parse_cells(s):
    """“hist=nsq; pdl1=low,high” → {'hist': ['nsq'], 'pdl1': ['low', 'high']}；“all” 或 “全部” → {}（全部格子）。"""
    s = (s or '').strip()
    if not s:
        return None, None
    if s.lower() in ('all', '*') or s in ('全部', '不限'):
        return {}, None
    out = {}
    for part in re.split(r'[;；]', s):
        part = part.strip()
        if not part:
            continue
        if '=' not in part:
            return None, f'cells 的“{part}”应写成 轴=值,值'
        k, v = part.split('=', 1)
        vals = [x.strip() for x in re.split(r'[,，、/]', v) if x.strip()]
        out[k.strip()] = vals
    return out, None


def find_regimen(db, s):
    s = (s or '').strip()
    if not s:
        return None, None
    if s in db.idx['regimen']:
        return s, None
    hit = [r['id'] for r in db.recs['regimen'] if (r.get('name') or '').strip() == s]
    return (hit[0], None) if len(hit) == 1 else (None, f'找不到方案“{s}”（先用 add regimen 新增）')


def find_trial(db, s):
    s = (s or '').strip()
    if s in db.idx['trial']:
        return db.idx['trial'][s], None
    hit = [t for t in db.recs['trial'] if (t.get('name') or '').strip().lower() == s.lower()]
    if len(hit) == 1:
        return hit[0], None
    return None, (f'试验名“{s}”对应多项（{", ".join(t["id"] for t in hit)}），请写 id' if hit else f'找不到试验“{s}”')


def tag_trials(db, rows, by=''):
    """一行一项试验：给已有试验标上战场需要的字段。空格子不改原值；写 - 表示清空。"""
    from .indications import norm
    from .deals_trials import sources_of
    rep, upd, rejected = [], [], 0
    aix = index(db)
    for n, row in enumerate(rows, start=2):
        row = {k: norm(v) for k, v in row.items()}
        t, e = find_trial(db, row.get('trial'))
        errs = [e] if e else []
        ch = {}
        if t:
            a = arena_of(db, t, aix)
            if row.get('cells'):
                if row['cells'] == '-':
                    ch['cells'] = None
                else:
                    c, e = parse_cells(row['cells'])
                    if e:
                        errs.append(e)
                    elif not a:
                        errs.append('这项试验不在任何战场上（疾病 + 分型 + 治疗线没有对应的 arena）')
                    else:
                        errs += cells_problems(a, c)
                        ch['cells'] = c
            for f in ('arm_rx', 'ctrl_rx'):
                if row.get(f) == '-':
                    ch[f] = None
                elif row.get(f):
                    r, e = find_regimen(db, row[f])
                    errs += [e] if e else []
                    ch[f] = r
            for f in ('region', 'extra', 'expect', 'expect_note', 'note'):
                if row.get(f) == '-':
                    ch[f] = None
                elif row.get(f):
                    ch[f] = row[f]
            errs += trial_problems({'region': ch.get('region'), 'expect': ch.get('expect')})
        if errs:
            rejected += 1
            rep.append(f'✗ 第 {n} 行 {row.get("trial")}：' + '；'.join(errs))
            continue
        for k, v in ch.items():
            if v is None:
                t.pop(k, None)
            else:
                t[k] = v
        srcs = sources_of(row)
        if srcs:
            seen = {s_['url'] for s_ in t.get('sources') or []}
            t['sources'] = (t.get('sources') or []) + [{'url': u} for u in srcs if u not in seen]
        upd.append(t['id'])
        rep.append(f'~ 第 {n} 行 {t["id"]}：' + '、'.join(sorted(ch)) + (f'（+{len(srcs)} 个来源）' if srcs else ''))
    return rep, [], upd, rejected
