#!/usr/bin/env python3
"""疾病金字塔维护工具（只用 Python 标准库）。

    python3 pyr.py -h              看全部命令
    python3 pyr.py <命令> -h       看某个命令的用法

所有改数据的命令（add / set / link / unlink / rm / merge / rename）都会：
  1) 先校验，不合法就拒绝，不写文件；
  2) 写入后打印「连线变化」「位置变化」「这个实体还缺什么」；
  3) 加 --dry-run 只看结果、不写文件。
"""
import argparse, copy, json, os, sys, datetime, hashlib
from collections import Counter

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from pyramid.store import DB, parse_ref, valid_id, key_of, read_json, write_json  # noqa: E402
from pyramid.schema import KINDS, ORDER, LINKS, DERIVED, ADD_CHECKLIST  # noqa: E402
from pyramid.graph import Graph, delete_plan, apply_detach, rename_refs, walk  # noqa: E402
from pyramid import checks as C, layout as LY, edges as ED, release as RL, build as BD  # noqa: E402

LAYOUT_KINDS = ('disease', 'catalog', 'subtype', 'target', 'drug', 'node')
EDGE_NAME = {k: v[0] for k, v in DERIVED.items()}


# ====================================================================== 小工具
def die(msg, code=1):
    print(msg, file=sys.stderr)
    sys.exit(code)


def R(kind, key):
    return f'{kind}:{key}'


def trim(v, n=110):
    s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
    return s if len(s) <= n else s[:n - 1] + '…'


def need(db, ref):
    try:
        kind, key = parse_ref(ref)
    except ValueError as e:
        die(str(e), 2)
    rec = db.get(kind, key)
    if rec is None:
        alias = db.aliases.get('ids', {}).get(kind, {}).get(key)
        hint = f'（它已改名为 {alias}）' if alias else ''
        die(f'找不到 {ref}{hint}。可以用  python3 pyr.py ls {kind} --grep <关键词>  查一下。')
    return kind, key, rec


def parse_value(s):
    """值优先按 JSON 解析（数字、true/false/null、列表、对象），否则当字符串。"""
    try:
        return json.loads(s)
    except (ValueError, TypeError):
        return s


def get_path(obj, path):
    for seg in path.split('.'):
        if not isinstance(obj, dict):
            return None
        obj = obj.get(seg)
    return obj


def set_path(obj, path, value, unset=False):
    segs = path.split('.')
    for seg in segs[:-1]:
        if not isinstance(obj.get(seg), dict):
            obj[seg] = {}
        obj = obj[seg]
    if unset:
        obj.pop(segs[-1], None)
    else:
        obj[segs[-1]] = value


class Before:
    """记下改动前的连线与坐标，改动后对比。"""

    def __init__(self, db, with_layout=True):
        self.edges = {tuple(e[:5]) for e in ED.derive(db)}
        self.pos = LY.compute(db)['pos'] if with_layout else None
        self.issues = {(i.code, i.kind, i.key, i.msg) for i in C.run(db)[0]}

    def report(self, db, focus=(), quiet=False):
        after = {tuple(e[:5]) for e in ED.derive(db)}
        add, rem = sorted(after - self.edges), sorted(self.edges - after)
        print(f'\n连线变化：+{len(add)}  −{len(rem)}')
        for sign, arr in (('+', add), ('−', rem)):
            for e in arr[:25]:
                print(f'  {sign} {EDGE_NAME.get(e[0], e[0])}  {R(e[1], e[2])} → {R(e[3], e[4])}')
            if len(arr) > 25:
                print(f'  … 另有 {len(arr) - 25} 条')
        if self.pos is not None:
            res = LY.compute(db)
            moved, new = [], []
            for k in LAYOUT_KINDS:
                back = {v: o for o, v in db.aliases.get('ids', {}).get(k, {}).items()}  # 改名的点按旧 id 对比
                for key, p in res['pos'][k].items():
                    q = self.pos[k].get(key)
                    if q is None and back.get(key) in self.pos[k]:
                        q = self.pos[k][back[key]]
                    if q is None:
                        new.append((k, key, p))
                    else:
                        d = ((p[0] - q[0]) ** 2 + (p[2] - q[2]) ** 2) ** 0.5
                        if d > 0.5:
                            moved.append((d, k, key))
            for k, key, p in new:
                lay = layer_name(db, p[1])
                park = '（停在药物层后排“待补”带：还没有适应证）' if key in res['parked'] else ''
                print(f'\n新位置：{R(k, key)} 落在「{lay}」层  x={p[0]:.1f} z={p[2]:.1f}{park}')
            moved.sort(reverse=True)
            print(f'\n位置变化：{len(moved)} 个已有的点移动超过 0.5' + ('' if moved else '（布局是确定性的，其它点不受影响）'))
            for d, k, key in moved[:12]:
                print(f'  {R(k, key)}  移动 {d:.1f}')
        cur = C.run(db)[0]
        now = {(i.code, i.kind, i.key, i.msg) for i in cur}
        fixed, appeared = self.issues - now, now - self.issues
        print(f'\n问题变化：新增 {len(appeared)} · 消除 {len(fixed)}')
        for t in sorted(appeared)[:20]:
            print(f'  + [{C.CODES[t[0]][0]}] {t[0]} {R(t[1], t[2])} — {t[3]}')
        for t in sorted(fixed)[:20]:
            print(f'  − {t[0]} {R(t[1], t[2])} — {t[3]}')
        errs = [i for i in cur if i.level == 'error']
        if errs:
            print(f'\n⚠ 当前共有 {len(errs)} 个 error，构建会被拦下：python3 pyr.py check --level error')
        for kind, key in focus:
            if db.get(kind, key) is not None:
                todo(db, kind, key)


def layer_name(db, y):
    for l in db.layout_cfg['layers']:
        if abs(l['y'] - y) < 1e-6:
            return l['name']
    return f'y={y}'


# ====================================================================== 连线字段的统一入口（link / unlink 用）
def link_fields(kind):
    """kind 上可以 link 的字段：field -> dict(rules, sub=列表项里的键 或 None, many=是否列表)"""
    out = {}
    for L in LINKS:
        if L['kind'] != kind:
            continue
        p = L['path']
        if '[].' in p:  # 对象列表：inds[].dis / cos[].c / steps[].id
            field, sub = p.split('[].', 1)
            f = out.setdefault(field, dict(rules=[], sub=None, many=True, objs=True))
            f['rules'].append(L)
            if f['sub'] is None and sub in ('dis', 'c', 'id'):
                f['sub'] = sub
        elif p.endswith('[]'):
            out[p[:-2]] = dict(rules=[L], sub=None, many=True, objs=False)
        else:
            out[p] = dict(rules=[L], sub=None, many=False, objs=False)
    return out


def resolve_target(db, rule_to, value):
    for k in rule_to.split('|'):
        if value in db.idx[k]:
            return k
    return None


# ====================================================================== 「还缺什么」：新增或修改后，每个实体自动列出该补的连线
def todo(db, kind, key):
    g = Graph(db)
    rec = db.get(kind, key)
    lines = []
    # 1) 这个实体自己应当指出去的连线（schema 里 need=error/warn 的规则）
    for L in LINKS:
        if L['kind'] != kind or L['need'] not in ('error', 'warn') or L['min'] <= 0:
            continue
        n = g.count(kind, key, L['id'])
        if n < L['min']:
            lines.append(f'[{ {"error": "必需", "warn": "建议"}[L["need"]] }] {L["path"]} 现有 {n} 条，至少 {L["min"]}（{L["id"]}：{L["why"] or "见 docs/LINK_RULES.md"}）')
    # 2) 应当有别人指向它的连线
    inbound = g.inbound[(kind, key)]
    want_in = [L for L in LINKS if kind in L['to'].split('|') and L['kind'] not in ('synergy',)]
    if not inbound and kind in ('catalog', 'target', 'node', 'study', 'company', 'journey', 'subtype'):
        srcs = sorted({f'{L["kind"]}.{L["path"]}' for L in want_in})
        lines.append(f'[孤点] 还没有任何实体指向它。通常由这些字段指向：{", ".join(srcs)}')
    # 3) 按类型的具体建议（能自动找到候选的就给出命令）
    lines += suggest(db, g, kind, key, rec)
    # 4) 新增清单
    if lines:
        print(f'\n{R(kind, key)} 还需要处理：')
        for x in lines:
            print('  · ' + x)
    else:
        print(f'\n{R(kind, key)}：该有的连线都有了。')
    print('  （新增清单：' + '；'.join(ADD_CHECKLIST.get(kind, [])) + '）')


def suggest(db, g, kind, key, rec):
    out = []
    if kind == 'disease':
        chk = C.disease_checks(db, g, rec)
        miss = [C.DISEASE_CHECKS[i] for i, ok in enumerate(chk) if not ok]
        if miss:
            out.append(f'完整度 {6 - len(miss)}/6，缺：{"、".join(miss)}')
        if not any(s.get('dis') == key for s in db.recs['subtype']):
            out.append(f'没有分型 → python3 pyr.py add subtype --json \'{{"dis":"{key}","id":"<短id>","name":"<分型名>","targets":["<靶点id>"]}}\'')
        if not any(key in (x.get('members') or []) for x in db.recs['group']):
            out.append(f'不在任何疾病组 → python3 pyr.py link group:<组id> members {key}')
        cands = [r['id'] for r in db.recs['drug'] if not r.get('inds') and rec.get('name') and rec['name'] in (r.get('indText') or '')]
        if cands:
            out.append('这些药物的适应证文字提到它但没连上：' + '、'.join(cands[:8]) + f'  → python3 pyr.py link drug:<id> inds {key}')
    elif kind == 'catalog':
        if not any(key in (x.get('members') or []) for x in db.recs['group']):
            out.append(f'不在任何疾病组 → python3 pyr.py link group:<组id> members {key}')
    elif kind == 'subtype':
        dis = rec.get('dis')
        tg = set(rec.get('targets') or [])
        cands = [r['id'] for r in db.recs['drug'] if any(x.get('dis') == dis and not x.get('sub') for x in r.get('inds') or []) and tg & set(r.get('targets') or [])]
        if cands:
            out.append(f'这些药物适应证是 {dis}、靶点相同，但没细到这个分型：{"、".join(cands[:8])}  → python3 pyr.py link drug:<id> inds {dis} --sub {key}')
    elif kind == 'target':
        sym = (rec.get('sym') or '').lower()
        if sym:
            cands = [r['id'] for r in db.recs['drug'] if key not in (r.get('targets') or []) and sym and sym in (r.get('target') or '').lower()]
            if cands:
                out.append(f'这些药物的靶点文字写着 {rec.get("sym")} 但没连上：{"、".join(cands[:8])}  → python3 pyr.py link drug:<id> targets {key}')
    elif kind == 'drug':
        same = [r['id'] for r in db.recs['drug'] if r['id'] != key and r.get('name') == rec.get('name')]
        if same:
            out.append(f'同名药物：{"、".join(same)}。若是同一资产 → python3 pyr.py merge drug:{key} drug:{same[0]}（保留后者，旧 id 留别名）')
        txt = (rec.get('target') or '').lower()
        if txt and not rec.get('targets'):
            hits = [t['id'] for t in db.recs['target'] if t.get('sym') and t['sym'].lower() in txt]
            if hits:
                out.append(f'靶点文字“{rec.get("target")}”可对应：{"、".join(hits)}  → python3 pyr.py link drug:{key} targets {hits[0]}')
        if not rec.get('cos'):
            out.append(f'没写公司 → python3 pyr.py link drug:{key} cos <公司id> --role 原研')
        st = db.stage_index()
        layers = {db.layout_cfg['layers'][i]['name'] for i in range(4, len(db.layout_cfg['layers']))}
        have = set()
        for t in rec.get('techs') or []:
            n = db.get('node', t)
            if n:
                for l in db.layout_cfg['layers']:
                    if n['stage'] in (l.get('stages') or []):
                        have.add(l['name'])
        if rec.get('techs') and len(have) < 2:
            out.append(f'techs 只覆盖了 {"、".join(sorted(have)) or "0"} 层；选中药物时往下只能追到这里（可补：{"、".join(sorted(layers - have))}）')
    elif kind == 'node':
        ND = db.idx['node']
        st = {l: i for i, L in enumerate(db.layout_cfg['layers']) for l in (L.get('stages') or [])}
        for p in rec.get('pre') or []:
            q = ND.get(p)
            if q and q.get('year') and rec.get('year') and q['year'] > rec['year']:
                out.append(f'前置 {p} 的年份 {q["year"]} 晚于本节点 {rec["year"]}：改年份或去掉这条前置')
            if q and st.get(q['stage'], 0) > st.get(rec['stage'], 0):
                out.append(f'前置 {p} 在更下层，连线会向上画；确认是否真是前置（还是应当反过来）')
        succ = [n['id'] for n in db.recs['node'] if key in (n.get('pre') or [])]
        users = {r.src_kind for r in g.inbound[('node', key)]}
        if not rec.get('pillar'):
            out.append(f'没有 pillar：导出给药城统一空间（v7-feed）会被拦 → python3 pyr.py set node:{key} pillar=<赛道id>')
        if 'drug' not in users and not rec.get('research'):
            out.append(f'没有药物用到它；若有药物依赖 → python3 pyr.py link drug:<id> techs {key}')
        if not rec.get('pre') and not succ:
            out.append(f'没有前置也没有后续；可补 → python3 pyr.py link node:{key} pre <更早的节点id>')
    elif kind == 'journey':
        if not any(key in (d.get('journeys') or []) for d in db.recs['disease']):
            out.append(f'没有在任何疾病里登记 → python3 pyr.py link disease:<id> journeys {key}')
    elif kind == 'study':
        if not g.inbound[('study', key)]:
            out.append(f'不会在页面上出现，需要被引用 → python3 pyr.py link drug:<id> research.studyIds {key}')
    return out


# ====================================================================== 命令
def cmd_check(db, a):
    if a.target:
        ok, lines, issues, res, d = RL.gate(db, a.target, ack_removals=a.ack_removals)
        print('\n'.join(lines))
        print('\n结论：' + ('✓ 可以发布' if ok else '✗ 不能发布'))
        return 0 if ok else 1
    res = LY.compute(db)
    issues, g = C.run(db, res, RL.load_contracts(db))
    if a.level:
        issues = [i for i in issues if i.level == a.level]
    if a.code:
        issues = [i for i in issues if i.code in a.code]
    if a.kind:
        issues = [i for i in issues if i.kind == a.kind]
    if a.id:
        issues = [i for i in issues if i.key == a.id]
    if a.json:
        print(json.dumps([i.as_dict() for i in issues], ensure_ascii=False, indent=1))
        return 1 if any(i.level == 'error' for i in issues) else 0
    by, lv = C.summarize(issues)
    print(f'error {lv.get("error", 0)} · warn {lv.get("warn", 0)} · info {lv.get("info", 0)}')
    order = sorted(by, key=lambda c: ({'error': 0, 'warn': 1, 'info': 2}[C.CODES[c][0]], c))
    for c in order:
        arr = [i for i in issues if i.code == c]
        print(f'\n{c} [{C.CODES[c][0]}] {C.CODES[c][1]} · {len(arr)}')
        for i in arr[: (len(arr) if a.all else 6)]:
            print(f'   {R(i.kind, i.key)} — {i.msg}')
        if not a.all and len(arr) > 6:
            print(f'   … 另有 {len(arr) - 6} 个（加 --all 或 --code {c} --all 看全部）')
    return 1 if lv.get('error') else 0


def cmd_stats(db, a):
    print('实体数量：')
    for k in ORDER:
        print(f'  {KINDS[k]["label"]:<16} {len(db.recs[k])}')
    from collections import Counter
    E = ED.derive(db)
    ce = Counter(e[0] for e in E)
    print('\n页面连线：')
    for t, (name, rules, how) in DERIVED.items():
        print(f'  {t:<3} {name:<12} {ce.get(t, "—")}  （{how}）')
    res = LY.compute(db)
    issues, g = C.run(db, res)
    print(f'\n药物层“待补”带：{len(res["parked"])} 个药物（没有适应证）')
    print('\n深度疾病完整度（6 项）：')
    rows = []
    for d in db.recs['disease']:
        c = C.disease_checks(db, g, d)
        rows.append((sum(c), d['id'], d['name'], ''.join('■' if x else '□' for x in c)))
    for n, i, nm, m in sorted(rows, reverse=True):
        print(f'  {m} {n}/6  {nm}（{i}）')
    print('  （顺序：' + ' / '.join(C.DISEASE_CHECKS) + '）')
    by, lv = C.summarize(issues)
    print(f'\n问题：error {lv.get("error", 0)} · warn {lv.get("warn", 0)} · info {lv.get("info", 0)}')
    return 0


def cmd_ls(db, a):
    rows = db.recs[a.kind]
    if a.grep:
        q = a.grep.lower()
        rows = [r for r in rows if q in json.dumps(r, ensure_ascii=False).lower()]
    for cond in a.where or []:
        f, _, v = cond.partition('=')
        rows = [r for r in rows if str(get_path(r, f)) == v]
    for f in a.missing or []:
        rows = [r for r in rows if get_path(r, f) in (None, '', [], {})]
    for r in rows[: a.limit]:
        print(f'{key_of(a.kind, r)}\t{r.get("name") or r.get("label") or r.get("sym") or ""}')
    print(f'（{len(rows)} 条{"，只显示前 " + str(a.limit) if len(rows) > a.limit else ""}）', file=sys.stderr)
    return 0


def cmd_show(db, a):
    kind, key, rec = need(db, a.ref)
    g = Graph(db)
    print(f'{R(kind, key)} · {KINDS[kind]["label"]}')
    for f, v in rec.items():
        print(f'  {f}: {json.dumps(v, ensure_ascii=False) if a.full else trim(v)}')
    if kind in LAYOUT_KINDS:
        res = LY.compute(db)
        p = res['pos'][kind].get(key)
        if p:
            print(f'\n位置：「{layer_name(db, p[1])}」层 x={p[0]:.1f} z={p[2]:.1f}' + ('（待补带）' if key in res['parked'] else ''))
    print('\n指出去的连线：')
    outs = g.outbound[(kind, key)]
    for r in outs:
        ok = '✓' if r.tgt_kind else '✗ 不存在'
        print(f'  {r.link["id"]} {r.link["path"]:<22} → {R(r.tgt_kind or r.link["to"], r.value)} {ok}')
    if not outs:
        print('  （无）')
    print('\n指向它的连线：')
    ins = g.inbound[(kind, key)]
    for r in ins:
        print(f'  {r.link["id"]} {R(r.src_kind, r.src_key)} · {r.link["path"]}（删除时：{ {"block": "拦下", "detach": "自动断开", "cascade": "连带删除"}[r.link["on_del"]] }）')
    if not ins:
        print('  （无）')
    E = [e for e in ED.derive(db) if (e[1], e[2]) == (kind, key) or (e[3], e[4]) == (kind, key)]
    print(f'\n页面上画出的连线：{len(E)} 条')
    for e in E[:20]:
        print(f'  {EDGE_NAME[e[0]]}  {R(e[1], e[2])} → {R(e[3], e[4])}')
    used = [n for n, c in RL.load_contracts(db).items() if key in c['ids'].get(kind, [])]
    if used:
        print(f'\n下游契约：{", ".join(used)} 正在用这个 id（改名用 rename，删除用 merge，别直接 rm）')
    issues = [i for i in C.run(db)[0] if (i.kind, i.key) == (kind, key)]
    if issues:
        print('\n问题：')
        for i in issues:
            print(f'  {i}')
    todo(db, kind, key)
    return 0


def cmd_impact(db, a):
    kind, key, rec = need(db, a.ref)
    g = Graph(db)
    block, detach, cascade = delete_plan(db, g, kind, key)
    print(f'如果删除 {R(kind, key)}：')
    if block:
        print(f'\n  ✗ 会被拦下：{len(block)} 处引用必须先处理')
        for r in block:
            print(f'    {R(r.src_kind, r.src_key)} · {r.link["path"]}  → {fix_cmd(r, kind, key)}')
    if detach:
        print(f'\n  自动断开：{len(detach)} 处')
        for r in detach[:40]:
            print(f'    {R(r.src_kind, r.src_key)} · {r.link["path"]}')
    if cascade:
        print(f'\n  连带删除：{len(cascade)} 条记录')
        for r in cascade:
            print(f'    {R(r.src_kind, r.src_key)}')
    if not (block or detach or cascade):
        print('  没有任何实体引用它，可以直接删。')
    if kind == 'disease':
        subs = [s['key'] for s in db.recs['subtype'] if s.get('dis') == key]
        if subs:
            print(f'\n  它的分型（随疾病改名时会一起改 key）：{"、".join(subs)}')
    used = [n for n, c in RL.load_contracts(db).items() if key in c['ids'].get(kind, [])]
    if used:
        print(f'\n  ⚠ 下游契约 {", ".join(used)} 正在用这个 id：直接删会让发布报 C050。'
              f'\n    改名 → python3 pyr.py rename {R(kind, key)} <新id>（自动留别名）'
              f'\n    合并 → python3 pyr.py merge {R(kind, key)} {kind}:<保留的id>')
    E = [e for e in ED.derive(db) if (e[1], e[2]) == (kind, key) or (e[3], e[4]) == (kind, key)]
    print(f'\n  页面上会消失的连线：{len(E)} 条')
    if kind == 'drug' or kind == 'target' or kind == 'subtype':
        print('  （靶点、分型变化会让相关药物重新求平均位置；疾病列变化只影响同一领域列）')
    print(f'\n如果改名：{len(g.inbound[(kind, key)])} 处引用会自动改写，旧 id 记入 data/aliases.json')
    return 0


def fix_cmd(r, kind, key):
    p = r.link['path']
    if r.link['id'] == 'L01':
        return f'先删或改挂分型：python3 pyr.py rm subtype:{r.src_key}  或  set subtype:{r.src_key} dis=<其它疾病>（会改 key，建议 rename）'
    if r.link['id'] == 'L04':
        return f'python3 pyr.py unlink drug:{r.src_key} inds {key}'
    if r.link['id'] == 'L22':
        return f'python3 pyr.py unlink journey:{r.src_key} steps {key}（路线是叙事，先确认要不要换成别的节点）'
    if r.link['id'] in ('L09', 'L14', 'L18'):
        return f'python3 pyr.py unlink {r.src_kind}:{r.src_key} research.studyIds {key}'
    field = p.split('[].')[0] if '[].' in p else p.rstrip('[]').rstrip('[')
    return f'python3 pyr.py unlink {r.src_kind}:{r.src_key} {field} {key}'


def cmd_new(db, a):
    spec = KINDS[a.kind]['fields']
    tpl = {}
    for f, (typ, req, desc) in spec.items():
        if req:
            if typ.startswith('enum:'):
                vals = sorted(db.enum(typ.split(':')[1]))
                tpl[f] = f'<{"|".join(vals[:8])}{"|…" if len(vals) > 8 else ""}>'
            elif typ in ('list',) or typ.startswith('refs'):
                tpl[f] = []
            elif typ == 'int':
                tpl[f] = 0
            else:
                tpl[f] = f'<{desc or f}>'
    print(json.dumps(tpl, ensure_ascii=False, indent=1))
    print('\n可选字段：', file=sys.stderr)
    for f, (typ, req, desc) in spec.items():
        if not req:
            print(f'  {f:<12} {typ:<18} {desc}', file=sys.stderr)
    print('\n新增后要补的：\n  · ' + '\n  · '.join(ADD_CHECKLIST.get(a.kind, [])), file=sys.stderr)
    return 0


def load_payload(a):
    if a.json:
        return json.loads(a.json)
    if a.file:
        return read_json(a.file)
    die('用 --json \'{…}\' 或 --file 路径 给出内容', 2)


def cmd_add(db, a):
    recs = load_payload(a)
    recs = recs if isinstance(recs, list) else [recs]
    before = Before(db)
    added = []
    for rec in recs:
        if a.kind == 'subtype' and 'key' not in rec and rec.get('dis') and rec.get('id'):
            rec['key'] = f'{rec["dis"]}:{rec["id"]}'
        key = key_of(a.kind, rec)
        if a.kind != 'synergy' and not valid_id(key):
            die(f'id "{key}" 不合法：只能用字母、数字、下划线、点、冒号、连字符')
        if db.get(a.kind, key) is not None:
            die(f'{R(a.kind, key)} 已存在。改内容用 set，改 id 用 rename。')
        old = db.aliases.get('ids', {}).get(a.kind, {})
        if key in old:
            die(f'{key} 曾是旧 id（已改名为 {old[key]}），不能再用，免得老链接指错。')
        db.add(a.kind, rec)
        added.append((a.kind, key))
    # 只看与新增实体有关的 error
    issues = [i for i in C.run(db)[0] if (i.kind, i.key) in set(added) and i.level == 'error']
    if issues and not a.force:
        print('✗ 新增内容不合法，没有写入：')
        for i in issues:
            print('  ' + str(i))
        die('改好后再试（或 --force 先写入再慢慢补，不推荐）')
    if not a.dry_run:
        db.save([a.kind])
    print(('（试运行，没有写文件）' if a.dry_run else '已写入 ') + '、'.join(R(k, x) for k, x in added))
    before.report(db, focus=added)
    return 0


def cmd_set(db, a):
    kind, key, rec = need(db, a.ref)
    kf = KINDS[kind]['key']
    before = Before(db)
    old_name = rec.get('name')
    for kv in a.pairs:
        if '=' not in kv:
            die(f'写成 字段=值，例如 year=2015 或 research.summary="…"：{kv}', 2)
        f, v = kv.split('=', 1)
        if f == kf or (isinstance(kf, tuple) and f in kf):
            die(f'{f} 是 id 字段，请用 rename')
        if kind == 'subtype' and f in ('dis', 'id'):
            die('分型的 dis / id 决定 key，请用 rename subtype:<旧key> <新疾病id>:<新id>')
        set_path(rec, f, parse_value(v))
    for f in a.unset or []:
        spec = KINDS[kind]['fields'].get(f)
        if spec and spec[1]:
            die(f'{f} 是必填字段，不能删除')
        set_path(rec, f, None, unset=True)
    if rec.get('name') != old_name and old_name is not None:
        db.aliases.setdefault('nameHistory', []).append(dict(kind=kind, id=key, old=old_name, new=rec.get('name'), date=datetime.date.today().isoformat()))
    errs = [i for i in C.run(db)[0] if (i.kind, i.key) == (kind, key) and i.level == 'error']
    if errs and not a.force:
        for i in errs:
            print('  ' + str(i))
        die('✗ 改完会出 error，没有写入')
    if not a.dry_run:
        db.save([kind])
    print(('（试运行）' if a.dry_run else '已更新 ') + R(kind, key))
    before.report(db, focus=[(kind, key)])
    return 0


def cmd_link(db, a, remove=False):
    kind, key, rec = need(db, a.ref)
    F = link_fields(kind)
    if a.field not in F:
        die(f'{kind} 上没有连线字段 {a.field}。可用：{", ".join(F) or "（无）"}\n规则见 docs/LINK_RULES.md', 2)
    f = F[a.field]
    rule = f['rules'][0] if not f['objs'] else next(L for L in f['rules'] if L['path'].endswith('.' + f['sub']))
    before = Before(db)
    val = a.value
    if not remove:
        if kind == 'journey' and a.field == 'steps':
            tk = 'target' if val in db.idx['target'] and val not in db.idx['node'] else ('node' if val in db.idx['node'] else None)
        else:
            tk = resolve_target(db, rule['to'], val)
        if tk is None:
            die(f'{val} 不是已有的 {rule["to"]}。先 add，或用 ls 查正确 id。')
        if kind == 'node' and a.field == 'pre' and val == key:
            die('不能把自己设为前置')
        if f['objs']:
            item = {f['sub']: val}
            if a.field == 'inds':
                if a.sub:
                    s = db.get('subtype', a.sub)
                    if not s:
                        die(f'分型 {a.sub} 不存在')
                    if s['dis'] != val:
                        die(f'分型 {a.sub} 属于 {s["dis"]}，不属于 {val}（规则 C011）')
                    item['sub'] = a.sub
                for k2 in ('year', 'region', 'text'):
                    v2 = getattr(a, k2, None)
                    if v2 is not None:
                        item[k2] = parse_value(v2) if k2 == 'year' else v2
                lst = rec.setdefault('inds', [])
                dup = [x for x in lst if x.get('dis') == val and x.get('sub') == item.get('sub')]
                if dup:
                    die('这条适应证已经存在')
            elif a.field == 'cos':
                item['role'] = a.role or ''
                lst = rec.setdefault('cos', [])
                if any(x.get('c') == val for x in lst):
                    die('这家公司已经在列表里')
            elif a.field == 'steps':
                item = {'k': 'g' if tk == 'target' else 't', 'id': val, 'cap': a.cap or ''}
                lst = rec.setdefault('steps', [])
            else:
                lst = rec.setdefault(a.field, [])
            if a.at is not None:
                lst.insert(a.at, item)
            else:
                lst.append(item)
        elif f['many']:
            cur = get_path(rec, a.field)
            if cur is None:
                set_path(rec, a.field, [])
                cur = get_path(rec, a.field)
            if val in cur:
                die(f'{val} 已经在 {a.field} 里')
            cur.insert(a.at, val) if a.at is not None else cur.append(val)
        else:
            set_path(rec, a.field, val)
    else:
        if f['objs']:
            lst = rec.get(a.field) or []
            keep = []
            n = 0
            for x in lst:
                hit = x.get(f['sub']) == val and (not getattr(a, 'sub', None) or x.get('sub') == a.sub)
                if hit:
                    n += 1
                else:
                    keep.append(x)
            if not n:
                die(f'{a.field} 里没有 {val}')
            if a.field == 'steps' and not keep:
                die('路线至少要留一步（规则 L22）')
            rec[a.field] = keep
        elif f['many']:
            cur = get_path(rec, a.field) or []
            if val not in cur:
                die(f'{a.field} 里没有 {val}')
            cur.remove(val)
        else:
            if rule['need'] == 'error':
                die(f'{a.field} 是必需连线（{rule["id"]}），不能断开；要换就用 link 直接改成别的')
            if get_path(rec, a.field) != val:
                die(f'{a.field} 当前不是 {val}')
            set_path(rec, a.field, None, unset=True)
    errs = [i for i in C.run(db)[0] if (i.kind, i.key) == (kind, key) and i.level == 'error']
    if errs and not a.force:
        for i in errs:
            print('  ' + str(i))
        die('✗ 改完会出 error，没有写入')
    if not a.dry_run:
        db.save([kind])
    print(('（试运行）' if a.dry_run else ('已断开 ' if remove else '已连上 ')) + f'{R(kind, key)} · {a.field} · {val}')
    before.report(db, focus=[(kind, key)])
    return 0


def contracts_using(db, kind, key):
    return [n for n, c in RL.load_contracts(db).items() if key in c['ids'].get(kind, [])]


def cmd_rm(db, a):
    kind, key, rec = need(db, a.ref)
    g = Graph(db)
    block, detach, cascade = delete_plan(db, g, kind, key)
    if block:
        print(f'✗ 不能删除 {R(kind, key)}：还有 {len(block)} 处引用规定“先处理再删”（on_del=block）')
        for r in block:
            print(f'   {R(r.src_kind, r.src_key)} · {r.link["path"]}  → {fix_cmd(r, kind, key)}')
        return 1
    used = contracts_using(db, kind, key)
    if used and not a.force:
        print(f'✗ 下游 {", ".join(used)} 正在用 {key}。删除会让发布报 C050（链接打不开）。')
        print(f'   要合并到另一个实体：python3 pyr.py merge {R(kind, key)} {kind}:<保留的id>')
        print('   确实要删：加 --force，发布时再加 --ack-removals 确认')
        return 1
    before = Before(db)
    apply_detach(detach)
    for r in cascade:
        if db.get(r.src_kind, r.src_key) is not None:
            db.remove(r.src_kind, r.src_key)
    db.remove(kind, key)
    if not a.dry_run:
        db.save()
    print(('（试运行）' if a.dry_run else '已删除 ') + R(kind, key) + f'；自动断开 {len(detach)} 处，连带删除 {len(cascade)} 条')
    for r in detach[:30]:
        print(f'   断开 {R(r.src_kind, r.src_key)} · {r.link["path"]}')
    before.report(db, focus=sorted({(r.src_kind, r.src_key) for r in detach})[:5])
    return 0


def dedupe_lists(db):
    """改名或合并后，同一列表里可能出现两个相同 id；去掉重复。"""
    for L in LINKS:
        if not L['path'].endswith('[]') or '[].' in L['path']:
            continue
        for rec in db.recs[L['kind']]:
            parent = get_path(rec, L['path'][:-2])
            if isinstance(parent, list):
                seen, out = set(), []
                for x in parent:
                    if x not in seen:
                        seen.add(x); out.append(x)
                parent[:] = out


def do_rename(db, kind, old, new):
    g = Graph(db)
    rec = db.get(kind, old)
    n = rename_refs(g, kind, old, new)
    kf = KINDS[kind]['key']
    rec[kf] = new
    if kind == 'subtype':
        rec['dis'], rec['id'] = new.split(':', 1)
    al = db.aliases.setdefault('ids', {}).setdefault(kind, {})
    for k2, v2 in list(al.items()):
        if v2 == old:
            al[k2] = new
    al[old] = new
    db.reindex()
    extra = 0
    if kind == 'disease':  # 分型的 key = 疾病id:短id，要一起改
        for s in [s for s in db.recs['subtype'] if s.get('dis') == new or s['key'].startswith(old + ':')]:
            if s['key'].startswith(old + ':'):
                extra += do_rename(db, 'subtype', s['key'], f'{new}:{s["id"]}')
    return n + extra


def cmd_rename(db, a):
    kind, old, rec = need(db, a.ref)
    if kind == 'synergy':
        die('技术耦合没有 id；改 a/b 请删掉重加')
    new = a.new
    if kind == 'subtype' and ':' not in new:
        new = f'{rec["dis"]}:{new}'
    if not valid_id(new):
        die(f'新 id "{new}" 不合法')
    if db.get(kind, new) is not None:
        die(f'{R(kind, new)} 已存在；如果两个是同一个东西，用 merge')
    if kind == 'subtype' and new.split(':', 1)[0] not in db.idx['disease']:
        die(f'疾病 {new.split(":", 1)[0]} 不存在')
    if kind == 'subtype' and new.split(':', 1)[0] != rec['dis']:
        nd = new.split(':', 1)[0]
        users = [(r, x) for r in db.recs['drug'] for x in r.get('inds') or [] if x.get('sub') == old] + \
                [(ix, ix) for ix in db.recs['indication'] if ix.get('sub') == old] + \
                [(t, t) for k in ('trial', 'arena') for t in db.recs.get(k, []) if t.get('sub') == old]   # 试验、临床战场跟着分型走
        if users and not a.move_inds:
            print(f'✗ 把分型从 {rec["dis"]} 挂到 {nd}，会让 {len(users)} 条适应证 / 试验 / 临床战场前后不一致（dis={rec["dis"]}，sub 却属于 {nd}）：')
            print('   ' + '、'.join(r['id'] for r, _ in users[:20]))
            print(f'   确认它们也该改成 {nd}：加 --move-inds；否则先 unlink drug:<id> inds {rec["dis"]} --sub {old}')
            return 1
        for r, x in users:
            x['dis'] = nd
    before = Before(db)
    n = do_rename(db, kind, old, new)
    dedupe_lists(db)
    if not a.dry_run:
        db.save()
    print(('（试运行）' if a.dry_run else '已改名 ') + f'{R(kind, old)} → {R(kind, new)}；改写了 {n} 处引用；旧 id 记入 data/aliases.json（旧链接仍能打开）')
    before.report(db, focus=[(kind, new)])
    return 0


def cmd_merge(db, a):
    kind, old, rec = need(db, a.ref)
    kind2, keep, rec2 = need(db, a.into)
    if kind != kind2:
        die('只能合并同一类实体')
    if old == keep:
        die('两个 id 相同')
    before = Before(db)
    g = Graph(db)
    n = rename_refs(g, kind, old, keep)
    kf = KINDS[kind]['key'] if isinstance(KINDS[kind]['key'], str) else None
    lost = {}
    for f, v in rec.items():
        if f == kf or v in (None, '', [], {}):
            continue
        cur = rec2.get(f)
        if cur in (None, '', [], {}):
            lost[f] = v
        elif isinstance(cur, list) and isinstance(v, list):
            ik = lambda x: (x.get('dis'), x.get('sub')) if isinstance(x, dict) and 'dis' in x else (x.get('c') if isinstance(x, dict) and 'c' in x else json.dumps(x, sort_keys=True, ensure_ascii=False))
            have = {ik(x) for x in cur}
            extra = [x for x in v if ik(x) not in have]
            if extra:
                lost[f] = extra
    if a.fill:
        moved = []
        for f, v in lost.items():
            if isinstance(rec2.get(f), list) and rec2.get(f):
                rec2[f].extend(v); moved.append(f'{f}（并入 {len(v)} 项）')
            else:
                rec2[f] = v; moved.append(f)
        print(f'已把被合并方独有的内容搬到 {R(kind, keep)}：{"、".join(moved) or "（无）"}')
        lost = {}
    db.remove(kind, old)
    al = db.aliases.setdefault('ids', {}).setdefault(kind, {})
    for k2, v2 in list(al.items()):
        if v2 == old:
            al[k2] = keep
    al[old] = keep
    dedupe_lists(db)
    if not a.dry_run:
        db.save()
    print(('（试运行）' if a.dry_run else '已合并 ') + f'{R(kind, old)} → {R(kind, keep)}；改写 {n} 处引用；旧 id 记为别名')
    if lost:
        print('被合并方有、保留方没有的内容（没有自动搬；要搬就加 --fill 重做，或逐个 set / link）：')
        for f, v in lost.items():
            print(f'   {f}: {trim(v)}')
            print(f'      → python3 pyr.py set {R(kind, keep)} {f}=\'{json.dumps(v, ensure_ascii=False)[:80]}\'')
    before.report(db, focus=[(kind, keep)])
    return 0


def cmd_promote(db, a):
    kind, key, rec = need(db, a.ref)
    if kind != 'catalog':
        die('只有 catalog:<id> 可以升级')
    extra = json.loads(a.json) if a.json else (read_json(a.file) if a.file else {})
    d = {'id': key, 'name': rec['name'], 'area': rec['area']}
    if rec.get('cp'):
        d['cp'] = rec['cp']
    d.update(extra)
    before = Before(db)
    db.remove('catalog', key)
    db.add('disease', d)
    errs = [i for i in C.run(db)[0] if (i.kind, i.key) == ('disease', key) and i.level == 'error']
    if errs:
        for i in errs:
            print('  ' + str(i))
        die('✗ 深度疾病的必填字段不全，没有写入。至少给 gap / gapStage / status / gapText，例如：\n'
            f'  python3 pyr.py promote {a.ref} --json \'{{"gap":"evidence","gapStage":"ec","status":"现在能做到…","gapText":"缺口在…"}}\'')
    if not a.dry_run:
        db.save(['catalog', 'disease'])
    print(('（试运行）' if a.dry_run else '已升级 ') + f'catalog:{key} → disease:{key}；原来指向它的适应证、疾病组成员关系保持不变')
    before.report(db, focus=[('disease', key)])
    return 0


def cmd_fmt(db, a):
    import glob
    paths = sorted(glob.glob(os.path.join(db.data_dir, '*.json')))
    old = {p: open(p, encoding='utf-8').read() for p in paths}
    db.save()
    changed = [os.path.basename(p) for p in paths if open(p, encoding='utf-8').read() != old[p]]
    print('格式化完成；' + (f'改动了 {", ".join(changed)}' if changed else '没有文件需要改'))
    return 0


def cmd_layout(db, a):
    res = LY.compute(db)
    if a.explain:
        kind, key, rec = need(db, a.explain)
        p = res['pos'].get(kind, {}).get(key)
        print(f'{R(kind, key)}：「{layer_name(db, p[1])}」层  x={p[0]:.1f} z={p[2]:.1f}' if p else f'{R(kind, key)} 不在金字塔上（{KINDS[kind]["label"]} 只在面板里出现）')
        why = {
            'disease': f'x = 治疗领域「{rec.get("area")}」所在的列；z 由 id 的哈希决定（深度疾病在后半）。增删别的疾病不会让它移动，除非挨得太近被推开。',
            'catalog': f'x = 领域「{rec.get("area")}」的列；z 由 id 的哈希决定（目录在前半）。',
            'subtype': f'围绕所属疾病 {rec.get("dis")} 排一圈。',
            'target': '取引用它的分型、以及用它的药物的首个适应证位置的平均；没人引用就落在层中央（孤点，C033）。',
            'drug': None,
            'node': f'x = 模态「{rec.get("mod")}」的扇区；z = 阶段「{rec.get("stage")}」的带，带内按年份 {rec.get("year")} 从后往前。',
        }.get(kind)
        if kind == 'drug':
            tg = [t for t in rec.get('targets') or [] if t in db.idx['target']]
            ind = [x.get('dis') for x in rec.get('inds') or []]
            if tg:
                why = f'取靶点 {", ".join(tg)} 位置的平均。'
            elif ind:
                why = f'没有靶点，取首个适应证 {ind[0]} 的位置。'
            else:
                why = '既没有靶点也没有适应证 → 停在药物层后排的“待补”带（空心圆）。补 inds 后会自动回到正确位置。'
        print('规则：' + (why or ''))
        print('之后经过同层碰撞松弛（只推开挨得太近的点）；抖动来自 id 的哈希，所以每次构建结果都一样。参数在 config/layout.json。')
        return 0
    live = LY.sectors(db, frozen=False)
    fz = db.layout_cfg.get('sectors')
    if a.freeze_sectors:
        cfgp = os.path.join(db.cfg_dir, 'layout.json')
        cfg = read_json(cfgp)
        cfg['sectors'] = {m: [round(v[0], 4), round(v[1], 4)] for m, v in live.items()}
        write_json(cfgp, cfg)
        print('已把当前的形态分区写入 config/layout.json → sectors。所有技术节点的横向位置会按新分区整体移动一次。')
        return 0
    if fz:
        drift = max(abs(live[m][0] - fz.get(m, [0, 0])[0]) + abs(live[m][1] - fz.get(m, [0, 0])[1]) for m in live)
        print(f'形态分区：已冻结（与按当前数量计算的差 {drift:.3f}{"，偏差较大，可在下次发布时 layout --freeze-sectors" if drift > 0.06 else ""}）')
    else:
        print('形态分区：未冻结（每次按节点数量计算；新增节点会让所有节点微移）。冻结：layout --freeze-sectors')
    ov = LY.overlaps(db, res)
    print('各层点数：')
    for l in db.layout_cfg['layers']:
        n = sum(1 for k in LAYOUT_KINDS for p in res['pos'][k].values() if abs(p[1] - l['y']) < 1e-6)
        print(f'  {l["id"]} {l["name"]:<10} {n}')
    print(f'\n药物层“待补”带：{len(res["parked"])}；明显重叠的点对：{len(ov)}（阈值 config/layout.json overlap.warnRatio）')
    for x in ov[:10]:
        print(f'  {x[0]} ↔ {x[1]}  距离 {x[2]}')
    return 0


def cmd_build(db, a):
    links = read_json(a.links) if a.links else None
    BD.build(db, force=a.force, out_dir=a.out, variant=a.variant, home=a.home, links=links)
    return 0


def cmd_diff(db, a):
    if a.against:
        sp = RL.snap_path(os.path.join(RL.releases_dir(db), a.against))
        ver = a.against
    else:
        ver, sp = RL.latest_release(db)
    if not sp or not os.path.exists(sp):
        die('找不到发布记录（releases/ 为空或版本号不对）。先 python3 pyr.py release --target local')
    d = RL.diff(db, RL.read_snap(sp))
    print(f'与 {ver} 相比：')
    if not d:
        print('  数据没有变化')
    for k, v in d.items():
        print(f'\n{KINDS[k]["label"]}：+{len(v["added"])} −{len(v["removed"])} ~{len(v["changed"])}')
        for x in v['added'][:30]:
            print(f'  + {x}')
        for x in v['removed'][:30]:
            print(f'  − {x}')
        for x, fs in v['changed'][:30]:
            print(f'  ~ {x}（{", ".join(fs)}）')
    ep = os.path.join(os.path.dirname(sp), 'edges.json')
    if os.path.exists(ep):
        add, rem = RL.edge_diff(read_json(ep), ED.derive(db))
        print(f'\n页面连线：+{len(add)} −{len(rem)}')
        for e in add[:20]:
            print(f'  + {EDGE_NAME[e[0]]} {R(e[1], e[2])} → {R(e[3], e[4])}')
        for e in rem[:20]:
            print(f'  − {EDGE_NAME[e[0]]} {R(e[1], e[2])} → {R(e[3], e[4])}')
    return 0


def bump(ver):
    if not ver:
        return '1.0.0'
    a, b, c = (int(x) for x in ver.split('.'))
    return f'{a}.{b}.{c + 1}'


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()[:16]


def cmd_release(db, a):
    G = read_json(os.path.join(db.cfg_dir, 'gates.json'))
    if a.target not in G['targets']:
        die(f'未知目标 {a.target}；可选：{", ".join(G["targets"])}', 2)
    T = G['targets'][a.target]
    ok, lines, issues, res, d = RL.gate(db, a.target, ack_removals=a.ack_removals, reset_baseline=bool(a.reset_baseline))
    print('\n'.join(lines))
    if not ok:
        print('\n✗ 没过门槛，未发布。按上面的提示修好后重跑。')
        return 1
    latest, _ = RL.latest_release(db)
    ver = a.version or bump(latest)
    if a.dry_run:
        print(f'\n✓ 门槛全部通过（试运行，没有构建、没有记录版本；正式发布会是 {ver}）')
        return 0
    db.meta['dataVersion'] = ver
    write_json(os.path.join(db.data_dir, 'meta.json'), db.meta)
    outs = []
    if a.target in ('local', 'artifact', 'v5-embed'):
        BD.build(db, quiet=True)
        name = 'disease_pyramid_artifact.html' if a.target == 'artifact' else 'disease_pyramid.html'
        p = os.path.join(db.root, 'dist', name)
        mb = os.path.getsize(p) / 1e6
        if T.get('sizeLimitMB') and mb > T['sizeLimitMB']:
            die(f'✗ {name} 有 {mb:.1f} MB，超过 {T["sizeLimitMB"]} MB 上限')
        outs.append((p, mb))
    if a.target == 'v7-feed':
        p = RL.export_feed(db, os.path.join(db.root, 'dist', 'pharma_feed.json'))
        outs.append((p, os.path.getsize(p) / 1e6))
    lines += [f'产物：{os.path.relpath(p, db.root)}  {mb:.2f} MB  sha256:{sha(p)}' for p, mb in outs]
    rd = RL.write_release(db, ver, a.target, lines, issues, res, d, note=a.note or '')
    # 棘轮：发布成功后，基线自动收紧到当前数量（只降不升）
    bp = os.path.join(db.cfg_dir, 'baseline.json')
    by, _ = C.summarize(issues)
    base = read_json(bp) if os.path.exists(bp) else {}
    if a.reset_baseline or not base:
        newb = {c: by.get(c, 0) for c in G['ratchetCodes']}
        why = '首次建立' if not base else f'手动重置：{a.reset_baseline}'
    else:
        newb = {c: min(by.get(c, 0), base.get(c, 0)) for c in G['ratchetCodes']}
        why = '自动收紧'
    write_json(bp, newb)
    print(f'\n✓ 已发布 {ver} → {os.path.relpath(rd, db.root)}/（snapshot.json.gz · edges.json · report.md），CHANGELOG.md 已更新')
    for p, mb in outs:
        print(f'  产物：{os.path.relpath(p, db.root)}  {mb:.2f} MB')
    print(f'  基线 config/baseline.json：{why}')
    if a.target == 'artifact':
        print('  下一步：把 dist/disease_pyramid_artifact.html（作为 index.html）发布到在线链接（见 docs/RELEASE.md）')
    if a.target == 'v7-feed':
        print('  下一步：把 dist/pharma_feed.json 交给药城统一空间的 build_data.py（见 docs/RELEASE.md）')
    if a.target == 'v5-embed':
        print('  下一步：用 dist/disease_pyramid.html 替换空间盒子 v5 里内嵌的金字塔（见 docs/RELEASE.md）')
    return 0


def cmd_export(db, a):
    p = RL.export_feed(db, a.out or os.path.join(db.root, 'dist', 'pharma_feed.json'))
    print(f'已导出 {p}（{os.path.getsize(p) / 1e6:.2f} MB）。正式交付请用 release --target v7-feed，会先过门槛。')
    return 0


def cmd_export_hub(db, a):
    from pyramid import hubfeed
    out = a.out or os.path.join(db.root, 'dist', 'hub_feed.json')
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    write_json(out, hubfeed.export(db))
    if not a.quiet:
        print(f'已导出 {out}（{os.path.getsize(out) / 1e6:.2f} MB）')
    return 0


def cmd_import_ind(db, a):
    from pyramid import indications as IX
    rows = IX.read_rows(a.file)
    before = Before(db)
    rep, new, upd, rej, conf = IX.import_rows(db, rows, by=a.by or '', default_conf=a.conf or '', create_drugs=a.create_drugs,
                                              create_diseases=a.create_diseases, force=a.force)
    plan = IX.plan_sync(db)
    IX.apply_sync(db, plan)
    head = f'读入 {len(rows)} 行：新增 {len(new)} · 更新 {len(upd)} · 拒绝 {rej} · 与已核对记录冲突 {conf}；同步 {len(plan)} 个药物的 inds / phase'
    print(head)
    for x in rep:
        print('  ' + x)
    errs = [i for i in C.run(db)[0] if i.level == 'error']
    if errs:
        for i in errs[:20]:
            print('  ' + str(i))
        die('✗ 导入后会出 error，没有写入')
    os.makedirs(os.path.join(db.root, 'research', 'reports'), exist_ok=True)
    rp = os.path.join(db.root, 'research', 'reports', datetime.datetime.now().strftime('%Y%m%d_%H%M%S') + '_' + os.path.basename(a.file) + '.md')
    with open(rp, 'w', encoding='utf-8') as f:
        f.write(f'# 导入报告：{os.path.basename(a.file)}\n\n- 时间：{datetime.datetime.now().isoformat(timespec="seconds")}\n- 来源：{a.by or "未注明"}\n'
                f'- {head}\n- {"试运行，未写入" if a.dry_run else "已写入"}\n\n## 逐行\n\n' + '\n'.join('- ' + x for x in rep)
                + '\n\n## 同步到药物\n\n' + '\n'.join(f'- drug:{d} {n}' for d, _, _, n in plan) + '\n')
    if not a.dry_run:
        db.save()
    print(('（试运行，没有写文件）' if a.dry_run else '已写入。') + f'报告：{os.path.relpath(rp, db.root)}')
    before.report(db)
    return 1 if rej and a.strict else 0


def cmd_sync(db, a):
    from pyramid import indications as IX
    plan = IX.plan_sync(db)
    if not plan:
        print('药物的 inds / phase 已经与适应证一致')
        return 0
    before = Before(db)
    IX.apply_sync(db, plan)
    for d, _, _, n in plan[:60]:
        print(f'  drug:{d}  {n}')
    if not a.dry_run:
        db.save(['drug'])
    print(('（试运行）' if a.dry_run else '已同步 ') + f'{len(plan)} 个药物')
    before.report(db)
    return 0


def cmd_brief(db, a):
    from pyramid import indications as IX
    dis = []
    for d in a.diseases:
        if d.startswith('drug:'):  # 以药物为中心：它涉及的全部疾病
            r = db.get('drug', d[5:])
            if not r:
                die(f'找不到 {d}')
            dis += [x['dis'] for x in r.get('inds') or []] + [ix['dis'] for ix in db.recs['indication'] if ix['drug'] == r['id']]
        else:
            if not (db.get('disease', d) or db.get('catalog', d)):
                die(f'找不到疾病 {d}（ls disease / ls catalog）')
            dis.append(d)
    dis = list(dict.fromkeys(dis))
    focus = open(a.focus_file, encoding='utf-8').read() if a.focus_file else (a.focus or '')
    if a.drugs:
        miss = [d for d in a.drugs if not db.get('drug', d)]
        if miss:
            die('找不到药物：' + '、'.join(miss))
    txt = IX.brief(db, dis, title=a.title or '', focus=focus, drug_ids=a.drugs)
    if a.out:
        with open(a.out, 'w', encoding='utf-8') as f:
            f.write(txt)
        print(f'已写出 {a.out}（{len(txt)} 字）')
    else:
        print(txt)
    return 0


def _import_generic(db, a, fn, label, **kw):
    from pyramid import indications as IX
    rows = IX.read_rows(a.file)
    before = Before(db, with_layout=False)
    rep, new, upd, rej = fn(db, rows, by=a.by or '', **kw)
    print(f'读入 {len(rows)} 行：新增 {len(new)} · 更新 {len(upd)} · 拒绝 {rej}（{label}）')
    for x in rep:
        print('  ' + x)
    errs = [i for i in C.run(db)[0] if i.level == 'error']
    if errs:
        for i in errs[:20]:
            print('  ' + str(i))
        die('✗ 导入后会出 error，没有写入')
    if not a.dry_run:
        db.save()
    print('（试运行，没有写文件）' if a.dry_run else '已写入')
    return 1 if rej and a.strict else 0


def cmd_import_deals(db, a):
    from pyramid import deals_trials as DT
    return _import_generic(db, a, DT.import_deals, '权益交易', create_companies=a.create_companies, force=a.force)


def cmd_import_trials(db, a):
    from pyramid import deals_trials as DT
    return _import_generic(db, a, DT.import_trials, '临床试验', force=a.force)


def _pipeline_rebuild(db, a, quiet=False):
    """按原始记录、规则、裁定整体重算资产、管线条目、变化，并写出核对清单。"""
    from pyramid import pipebuild as PB
    rules = PB.load_rules(db.root)
    res = PB.build(db, db.root, rules)
    issues = PB.review(res, rules)
    before = {k: len(db.recs.get(k, [])) for k in ('asset', 'pipe', 'pipechange')}
    for k in ('asset', 'pipe', 'pipechange'):
        db.recs[k] = res[k]
    db.reindex()
    errs = [i for i in C.run(db)[0] if i.level == 'error']
    if errs:
        for i in errs[:20]:
            print('  ' + str(i))
        die('✗ 重算后会出 error，没有写入')
    st = Counter(p.get('status') for p in res['pipe'])
    ch = Counter(c['kind'] for c in res['pipechange'])
    ty = Counter(i['type'] for i in issues)
    if not quiet:
        print(f'原始记录 {len(res["meta"]["docs"])} 份 → 资产 {len(res["asset"])}（原 {before["asset"]}）· 条目 {len(res["pipe"])}（原 {before["pipe"]}）· 变化 {len(res["pipechange"])}（原 {before["pipechange"]}）')
        print('  条目状态：' + ' · '.join(f'{PB.STATUS_ZH.get(k, k)} {v}' for k, v in st.most_common()))
        print('  变化：' + (' · '.join(f'{k} {v}' for k, v in ch.most_common()) or '无'))
        print('  待确认：' + (' · '.join(f'{PB.TYPE_ZH[k]} {v}' for k, v in ty.items()) or '无'))
    if not a.dry_run:
        db.save(['asset', 'pipe', 'pipechange'])
        out = os.path.join(db.root, PB.RESEARCH)
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, '_review.json'), 'w', encoding='utf-8') as f:
            json.dump(issues, f, ensure_ascii=False, indent=1)
            f.write('\n')
        with open(os.path.join(out, '_review.md'), 'w', encoding='utf-8') as f:
            f.write(PB.review_md(issues, res))
    print('（试运行，没有写文件）' if a.dry_run else '已写入（核对清单：research/pipeline/_review.md）')
    return 0


def cmd_pipeline_build(db, a):
    return _pipeline_rebuild(db, a)


def cmd_pipeline_record(db, a):
    """对话里告知的管线（小公司）：整理成表 → 写成一份原始记录 → 重算。"""
    from pyramid import indications as IX
    from pyramid import pipebuild as PB
    from pyramid.pipeline import phase_of, EVENTS
    rows = IX.read_rows(a.file)
    co = a.co
    if not db.get('company', co):
        die(f'找不到公司 {co}（先 add company）')
    kind = a.kind
    bad, out = [], []
    for n, r in enumerate(rows, start=1):
        r = {k: (v or '').strip() if isinstance(v, str) else v for k, v in r.items()}
        if r.get('company') and r['company'] != co:
            bad.append(f'第 {n} 行 公司是 {r["company"]}，不是 {co}')
            continue
        if not (r.get('asset') or r.get('inn') or r.get('code')):
            bad.append(f'第 {n} 行 没有药名')
            continue
        if kind == 'events':
            if (r.get('event') or '').lower() not in EVENTS:
                bad.append(f'第 {n} 行 event 不认识：{r.get("event")}')
                continue
        else:
            if not r.get('indication'):
                bad.append(f'第 {n} 行 没有适应证')
                continue
            if not phase_of(r.get('phase')) and (r.get('status') or '').lower() not in ('removed', 'discontinued', 'stopped', 'terminated'):
                bad.append(f'第 {n} 行 阶段不认识：{r.get("phase")}')
                continue
        r.setdefault('quote', r.get('note') or '')
        out.append({k: v for k, v in r.items() if k != 'company' and v not in (None, '')})
    for x in bad:
        print('  拒绝：' + x)
    if not out:
        die('没有可写入的行')
    series = a.series or f'{co}:manual'
    src = {'url': a.source or '', 'title': a.title or '对话告知', 'date': a.date, 'kind': 'manual' if not a.source else 'company'}
    path = os.path.join(db.root, PB.RESEARCH, co, '%s_%s.json' % (series.split(':', 1)[1], a.date))
    rec = {'v': 2, 'series': series, 'kind': kind, 'source': src, 'by': a.by or '', 'rows': out}
    print(f'原始记录：{len(out)} 行（拒绝 {len(bad)}）→ {os.path.relpath(path, db.root)}')
    if a.dry_run:
        print('（试运行，没有写文件）')
        return 0
    if os.path.exists(path) and not a.replace:
        die('这份原始记录已存在（同一系列同一天）；确实要替换加 --replace')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
        f.write('\n')
    return _pipeline_rebuild(db, a)


def cmd_pipeline(db, a):
    from pyramid import pipebuild as PB
    pn = {x['id']: x['name'] for x in db.taxonomy['phases']}
    cos = a.companies or sorted({p['co'] for p in db.recs['pipe']})
    for co in cos:
        c = db.get('company', co)
        if not c:
            die(f'找不到公司 {co}（ls company --grep …）')
        its = [p for p in db.recs['pipe'] if p['co'] == co]
        live = [p for p in its if p.get('status') in ('active', 'approved')]
        ph = ' · '.join(f'{pn.get(k, k)} {v}' for k, v in Counter(p['phase'] for p in live).items())
        st = ' · '.join(f'{PB.STATUS_ZH.get(k, k)} {v}' for k, v in Counter(p.get('status') for p in its).most_common())
        last = max((p.get('last') or '' for p in its), default='')
        print(f'{c["name"]}（{co}）：资产 {len({p["aid"] for p in its})} · 条目 {len(its)}（{st}），最近 {last or "—"}　{ph}')
        chs = sorted((x for x in db.recs['pipechange'] if x['co'] == co), key=lambda x: x['as_of'], reverse=True)
        for d in sorted({x['as_of'] for x in chs}, reverse=True)[:2]:
            day = [x for x in chs if x['as_of'] == d]
            print(f'  {d}（{len(day)} 条变化）')
            for x in day[:25]:
                mv = f'（{pn.get(x.get("from"), x.get("from") or "—")} → {pn.get(x.get("to"), x.get("to") or "—")}）' if x['kind'] in ('up', 'down') else ''
                print(f'    {x["kind"]}{"·" + x["event"] if x.get("event") else ""}：{x.get("asset")} · {x.get("ind") or ""}{mv}')
    return 0


def cmd_tag_trials(db, a):
    from pyramid import arenas as AR
    return _import_generic(db, a, AR.tag_trials, '战场标注')


def cmd_seed_trials(db, a):
    from pyramid import deals_trials as DT
    if a.reset:
        drop = [t['id'] for t in db.recs['trial'] if t.get('by') == 'seed']
        for i in drop:
            db.remove('trial', i)
        print(f'已清掉 {len(drop)} 项种子试验（其他来源的不动）')
    n, note = DT.seed_trials(db)
    if not a.dry_run:
        db.save(['trial'])
    print(('（试运行）' if a.dry_run else '') + f'新增 {n} 项试验条目；{note}')
    return 0


def cmd_brief_deals(db, a):
    from pyramid import deals_trials as DT
    ids = [c for c in a.companies if c in db.idx['company']]
    miss = sorted(set(a.companies) - set(ids))
    if miss:
        die('找不到公司：' + '、'.join(miss))
    txt = DT.brief_deals(db, ids, a.title or '')
    _write_or_print(txt, a.out)
    return 0


def cmd_brief_trials(db, a):
    from pyramid import deals_trials as DT
    miss = [d for d in a.diseases if not (db.get('disease', d) or db.get('catalog', d))]
    if miss:
        die('找不到疾病：' + '、'.join(miss))
    _write_or_print(DT.brief_trials(db, a.diseases, a.title or ''), a.out)
    return 0


def _write_or_print(txt, out):
    if out:
        with open(out, 'w', encoding='utf-8') as f:
            f.write(txt)
        print(f'已写出 {out}（{len(txt)} 字）')
    else:
        print(txt)


def cmd_restore(db, a):
    sp = RL.snap_path(os.path.join(RL.releases_dir(db), a.version))
    if not sp:
        die(f'没有版本 {a.version}；现有：{", ".join(sorted(os.listdir(RL.releases_dir(db)))) if os.path.isdir(RL.releases_dir(db)) else "（无）"}')
    snap = RL.read_snap(sp)
    d = RL.diff(db, snap)
    n = sum(len(v['added']) + len(v['removed']) + len(v['changed']) for v in d.values())
    print(f'回到 {a.version} 会撤销 {n} 处改动：' + '；'.join(f'{KINDS[k]["label"]} +{len(v["added"])} −{len(v["removed"])} ~{len(v["changed"])}' for k, v in d.items()))
    if not a.yes:
        print('确认无误后加 --yes 执行（data/aliases.json 不回退，改名留下的别名继续有效）')
        return 0
    for k in ORDER:
        db.recs[k] = snap.get(k, [])
    db.save()
    print(f'已把 data/ 恢复到 {a.version}')
    return 0


def cmd_docs(db, a):
    from pyramid import docsgen
    for p in docsgen.write_all(db):
        print('已生成', os.path.relpath(p, db.root))
    return 0


# ====================================================================== 入口
def main(argv=None):
    ap = argparse.ArgumentParser(prog='pyr.py', description='疾病金字塔维护工具。改数据 → 看连线变化 → check → build → release。',
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog='常用：\n  python3 pyr.py check\n  python3 pyr.py show drug:osimertinib\n'
                                        '  python3 pyr.py link drug:osimertinib targets egfr\n  python3 pyr.py impact node:pcr\n'
                                        '  python3 pyr.py build\n  python3 pyr.py release --target artifact')
    ap.add_argument('--root', help='数据包目录（默认是本文件所在目录；测试时指向一份副本）')
    sp = ap.add_subparsers(dest='cmd', required=True, metavar='命令')

    def sub(name, help_, fn):
        p = sp.add_parser(name, help=help_, description=help_)
        p.set_defaults(fn=fn)
        return p

    p = sub('check', '检查全部数据；--target 时按某个发布目标的门槛判断', cmd_check)
    p.add_argument('--target', help='local / artifact / v7-feed / v5-embed')
    p.add_argument('--ack-removals', action='store_true')
    p.add_argument('--level', choices=['error', 'warn', 'info'])
    p.add_argument('--code', nargs='*')
    p.add_argument('--kind', choices=ORDER)
    p.add_argument('--id')
    p.add_argument('--all', action='store_true', help='列出全部，不截断')
    p.add_argument('--json', action='store_true')

    sub('stats', '数量、连线、疾病完整度一览', cmd_stats)

    p = sub('ls', '列出某类实体（可过滤）', cmd_ls)
    p.add_argument('kind', choices=ORDER)
    p.add_argument('--grep')
    p.add_argument('--where', nargs='*', help='字段=值，例如 phase=approved 或 area=onc')
    p.add_argument('--missing', nargs='*', help='缺这些字段的，例如 --missing inds targets')
    p.add_argument('--limit', type=int, default=200)

    p = sub('show', '看一个实体：字段、位置、进出连线、问题、还缺什么', cmd_show)
    p.add_argument('ref', help='<类型>:<id>，例如 drug:osimertinib、subtype:nsclc:egfr')
    p.add_argument('--full', action='store_true')

    p = sub('impact', '删除或改名前看影响：哪些连线会被拦、自动断开、连带删除', cmd_impact)
    p.add_argument('ref')

    p = sub('new', '打印某类实体的 JSON 模板（填好后用 add）', cmd_new)
    p.add_argument('kind', choices=ORDER)

    for name, fn, h in (('add', cmd_add, '新增实体（一条或一个列表）'),):
        p = sub(name, h, fn)
        p.add_argument('kind', choices=ORDER)
        p.add_argument('--json')
        p.add_argument('--file')
        p.add_argument('--dry-run', action='store_true')
        p.add_argument('--force', action='store_true')

    p = sub('set', '改字段：set drug:x year=2015 research.summary="…"（值按 JSON 解析，否则当文字）', cmd_set)
    p.add_argument('ref')
    p.add_argument('pairs', nargs='*')
    p.add_argument('--unset', nargs='*')
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--force', action='store_true')

    for name, rm_ in (('link', False), ('unlink', True)):
        p = sub(name, ('断开' if rm_ else '加') + '一条连线：' + name + ' <类型:id> <字段> <目标id>。字段见 docs/LINK_RULES.md',
                (lambda r: (lambda db, a: cmd_link(db, a, remove=r)))(rm_))
        p.add_argument('ref')
        p.add_argument('field', help='targets / techs / inds / cos / pre / journeys / members / steps / research.studyIds …')
        p.add_argument('value')
        p.add_argument('--sub', help='inds 专用：细到分型，例如 nsclc:egfr')
        if not rm_:
            p.add_argument('--year', help='inds 专用')
            p.add_argument('--region', help='inds 专用')
            p.add_argument('--text', help='inds 专用')
            p.add_argument('--role', help='cos 专用：原研 / 合作 / 授权 …')
            p.add_argument('--cap', help='steps 专用：这一步的说明')
            p.add_argument('--at', type=int, help='插到列表第几位（默认追加到末尾）')
        p.add_argument('--dry-run', action='store_true')
        p.add_argument('--force', action='store_true')

    p = sub('rm', '删除实体：按规则自动断开/连带删除；有 block 引用或下游在用就拒绝', cmd_rm)
    p.add_argument('ref')
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--force', action='store_true', help='下游契约在用也删（发布时还需 --ack-removals）')

    p = sub('rename', '改 id：自动改写所有引用并留别名；疾病改名会连带改分型 key', cmd_rename)
    p.add_argument('ref')
    p.add_argument('new', help='新 id；分型可写短 id（同一疾病下改名）或 新疾病id:短id（挂到别的疾病）')
    p.add_argument('--move-inds', action='store_true', help='分型换疾病时，把细到它的药物适应证也一起换过去')
    p.add_argument('--dry-run', action='store_true')

    p = sub('merge', '合并重复：把 A 的引用全部改指 B，删除 A，A 记为 B 的别名', cmd_merge)
    p.add_argument('ref', help='要并掉的，例如 drug:a_xxx_dup')
    p.add_argument('into', help='保留的，例如 drug:a_xxx')
    p.add_argument('--fill', action='store_true', help='把被合并方独有的内容搬过去：保留方为空的字段直接搬，列表字段（靶点、技术、适应证…）取并集')
    p.add_argument('--dry-run', action='store_true')

    p = sub('promote', '把疾病目录（轻量）升级为深度疾病：id 不变，所有适应证自动接到新疾病上', cmd_promote)
    p.add_argument('ref', help='catalog:<id>')
    p.add_argument('--json', help='补充的深度字段：gap / gapStage / status / gapText / src / en …')
    p.add_argument('--file')
    p.add_argument('--dry-run', action='store_true')

    sub('fmt', '把 data/*.json 统一成标准格式（字段顺序、缩进）', cmd_fmt)

    p = sub('layout', '布局概况；--explain <类型:id> 说明某个点为什么在那里', cmd_layout)
    p.add_argument('--explain')
    p.add_argument('--freeze-sectors', action='store_true', help='把形态分区按当前数量重算并写入 config/layout.json')

    p = sub('build', '生成 dist/ 下的两个页面（有 error 时拒绝，--force 只做预览）', cmd_build)
    p.add_argument('--force', action='store_true')
    p.add_argument('--out')
    p.add_argument('--variant', choices=['all', 'site'], default='all', help='site：给财务看板网站用的一个 index.html')
    p.add_argument('--home', help='site 版“返回看板”的链接，例如 ../')
    p.add_argument('--links', help='site 版链接：JSON 文件 {金字塔公司 id: 看板网址}，或 {"c": {公司 id: 看板网址}, "hub": {"base": 全景页网址, 类型字母: {id: 全景页键}}}')

    p = sub('diff', '与上一个发布版本（或 --against 指定版本）比较数据和连线', cmd_diff)
    p.add_argument('--against')

    p = sub('release', '按目标过门槛 → 构建/导出 → 记录版本 → 收紧基线', cmd_release)
    p.add_argument('--target', required=True, help='local / artifact / v7-feed / v5-embed')
    p.add_argument('--version', help='默认在上一版基础上 +0.0.1')
    p.add_argument('--note', help='这次改了什么（写进 CHANGELOG）')
    p.add_argument('--ack-removals', action='store_true', help='确认本次删除的实体')
    p.add_argument('--reset-baseline', metavar='理由', help='把欠账基线重置为当前数量（会写进报告）')
    p.add_argument('--dry-run', action='store_true')

    p = sub('export', '导出给药城统一空间的数据（不过门槛；正式请用 release --target v7-feed）', cmd_export)
    p.add_argument('--out')

    p = sub('export-hub', '导出给仓库全景页（财务看板网站 /hub/）的精简数据：名字、连线、概况', cmd_export_hub)
    p.add_argument('--out')
    p.add_argument('--quiet', action='store_true')

    p = sub('import-ind', '导入适应证调研结果（CSV / TSV / JSON）：逐行校验、合并、同步到药物，写导入报告', cmd_import_ind)
    p.add_argument('file')
    p.add_argument('--by', help='谁调研的，例如 gpt-6.1-sol、claude-web、张三')
    p.add_argument('--conf', choices=['B', 'C'], help='默认按有无来源自动判定')
    p.add_argument('--create-drugs', action='store_true', help='药物不存在时按 drug_name / drug_mod 新建')
    p.add_argument('--create-diseases', action='store_true', help='疾病不存在时按 disease_name / disease_area 新建为疾病目录')
    p.add_argument('--force', action='store_true', help='覆盖已核对（A）的记录')
    p.add_argument('--strict', action='store_true', help='有被拒绝的行就返回非 0')
    p.add_argument('--dry-run', action='store_true')

    p = sub('sync', '把适应证同步到药物的 inds（接上层）与 phase', cmd_sync)
    p.add_argument('--dry-run', action='store_true')

    p = sub('brief', '生成调研任务书：brief nsclc  或  brief drug:semaglutide（交给 ChatGPT 等调研者）', cmd_brief)
    p.add_argument('diseases', nargs='+', help='疾病 id，或 drug:<id>（以药物为中心）')
    p.add_argument('--drugs', nargs='*', help='只列这些药物（以药物为中心的调研）')
    p.add_argument('--focus', help='写进“本次重点”的说明')
    p.add_argument('--focus-file')
    p.add_argument('--title')
    p.add_argument('--out')

    for name, fn, h in (('import-deals', cmd_import_deals, '导入权益交易（CSV / JSON）：逐行校验后合并'), ('import-trials', cmd_import_trials, '导入临床试验结果（一行一个终点）')):
        p = sub(name, h, fn)
        p.add_argument('file')
        p.add_argument('--by')
        if name == 'import-deals':
            p.add_argument('--create-companies', action='store_true', help='公司不存在时新建')
        p.add_argument('--force', action='store_true', help='覆盖已核对（A）的记录；来源已核对时允许记为 A')
        p.add_argument('--strict', action='store_true')
        p.add_argument('--dry-run', action='store_true')

    p = sub('pipeline-build', '按 research/pipeline 的原始记录、规则（config/pipeline_rules.json）和裁定（ruling）整体重算资产、管线条目、变化，并写出核对清单', cmd_pipeline_build)
    p.add_argument('--dry-run', action='store_true')

    p = sub('pipeline-record', '把对话里告知的管线（CSV / JSON：asset, indication, phase, region, mechanism, partner, trial, status, event, note, quote）写成一份原始记录，然后重算', cmd_pipeline_record)
    p.add_argument('file')
    p.add_argument('--co', required=True, help='公司 id')
    p.add_argument('--date', required=True, help='信息的日期（公司公布的日期），YYYY-MM-DD')
    p.add_argument('--kind', choices=['snapshot', 'update', 'events'], default='update', help='snapshot 完整清单 / update 零星更新（默认）/ events 研发事件')
    p.add_argument('--series', help='来源系列（默认 <公司>:manual）')
    p.add_argument('--source', help='来源链接（有链接的记 B，没有的记 C）')
    p.add_argument('--title')
    p.add_argument('--by')
    p.add_argument('--replace', action='store_true')
    p.add_argument('--dry-run', action='store_true')

    p = sub('pipeline', '公司管线概况和最近两期的变化：pipeline lilly merck', cmd_pipeline)
    p.add_argument('companies', nargs='*')

    p = sub('tag-trials', '给已有试验标上战场字段（一行一项：trial, cells, arm_rx, ctrl_rx, region, extra, expect, sources）', cmd_tag_trials)
    p.add_argument('file')
    p.add_argument('--by')
    p.add_argument('--strict', action='store_true')
    p.add_argument('--dry-run', action='store_true')

    p = sub('seed-trials', '把适应证里的关键试验名、研究记录里的结果整理成试验条目', cmd_seed_trials)
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--reset', action='store_true', help='先清掉 by=seed 的试验再重新生成')

    p = sub('brief-deals', '生成权益交易的调研任务书：brief-deals hengrui innovent', cmd_brief_deals)
    p.add_argument('companies', nargs='+')
    p.add_argument('--title')
    p.add_argument('--out')

    p = sub('brief-trials', '生成临床结果的调研任务书：brief-trials nsclc breast', cmd_brief_trials)
    p.add_argument('diseases', nargs='+')
    p.add_argument('--title')
    p.add_argument('--out')

    p = sub('restore', '把 data/ 恢复到某个发布版本（回滚）', cmd_restore)
    p.add_argument('version')
    p.add_argument('--yes', action='store_true')

    sub('docs', '从 schema 重新生成 docs/LINK_RULES.md、DATA_MODEL.md、CHECKS.md', cmd_docs)

    a = ap.parse_args(argv)
    db = DB(os.path.abspath(a.root) if a.root else None)
    return a.fn(db, a) or 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except BrokenPipeError:
        pass
