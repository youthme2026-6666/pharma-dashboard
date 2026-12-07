"""检查与发布门槛。每个问题都有固定编号，方便在 config/baseline.json 里记“历史欠账”。

级别：error 必须修，任何发布都会被拦下；warn 提醒，按发布目标的门槛决定是否拦；info 只做统计。
"""
import re
from collections import Counter, defaultdict
from .schema import KINDS, LINKS, ORDER, ID_RE
from .store import key_of
from .graph import Graph

CODES = {
    'C001': ('error', '必填字段缺失或为空'),
    'C002': ('error', '字段类型不对'),
    'C003': ('error', '取值不在 taxonomy.json 的允许范围内'),
    'C004': ('error', 'id 格式不合法'),
    'C005': ('error', 'id 重复'),
    'C006': ('error', '分型的 key 不等于 "<疾病id>:<id>"'),
    'C007': ('error', '同一个 id 同时出现在疾病和疾病目录里（适应证会连错）'),
    'C010': ('error', '引用指向不存在的实体（悬空连线）'),
    'C011': ('error', '药物适应证的分型不属于同一条适应证里的疾病'),
    'C012': ('error', '必需连线不足（如分型没有疾病、路线没有步骤）'),
    'C020': ('error', '前置关系成环'),
    'C021': ('warn', '前置节点年份晚于后续节点'),
    'C022': ('warn', '前置节点在更下层，连线会向上画'),
    'C030': ('warn', '深度疾病未达到 6 项完整度检查'),
    'C031': ('warn', '药物没有适应证，接不到上层（停在“待补”带）'),
    'C032': ('info', '药物没有靶点，从分型/疾病兜底连线'),
    'C033': ('warn', '靶点没有被任何分型或药物引用（孤点）'),
    'C034': ('warn', '节点没有任何连线（孤点）'),
    'C035': ('warn', '同名药物出现在多个 id 上（可能重复）'),
    'C036': ('warn', '疾病目录没有任何药物（顶层孤点）'),
    'C037': ('warn', '研究没有被任何药物或节点引用'),
    'C038': ('warn', '推荐连线不足（见 LINK_RULES 的 need=warn 规则）'),
    'C040': ('warn', '布局后仍有明显重叠的点'),
    'C050': ('error', '下游正在使用的 id 不见了（契约）'),
    'C051': ('warn', '新增节点缺少 pillar，药城统一空间不知道放在哪条赛道'),
    'C052': ('warn', '节点的 subDir 不属于它的 pillar'),
    'C060': ('warn', '适应证还没同步到药物的 inds / phase（运行 python3 pyr.py sync）'),
    'C061': ('error', '适应证的分型不属于它的疾病'),
    'C062': ('error', '适应证的地区状态或日期写法不对'),
    'C063': ('warn', '适应证标为 A/B 却没有来源链接'),
    'C064': ('warn', '重复的适应证（药物、疾病、分型、治疗线、联用、人群都相同）'),
    'C065': ('warn', '适应证在美国和中国都没有状态'),
    'C066': ('info', '适应证未核实（conf=C）'),
    'C067': ('warn', '适应证标为 A（已核对官方来源），来源里却没有官方网站'),
    'C070': ('error', '权益交易的出让方与受让方是同一家公司'),
    'C071': ('error', '权益交易的地区或权益写法不对'),
    'C072': ('error', '试验终点的数值不合理（HR 不在 0–5 之间，或置信区间与 HR 不一致）'),
    'C073': ('warn', '交易或试验标为 A/B 却没有来源链接'),
    'C074': ('info', '试验还没有结构化结果（结果待补）'),
    'C075': ('error', '临床战场的写法不对（id、切分维度或分型）'),
    'C076': ('error', '试验的 cells / region / expect 写法不对，或写了 cells 却不在任何战场上'),
    'C077': ('warn', '战场上的试验还没标注覆盖格子或方案归类（cells / arm_rx / ctrl_rx）'),
    'C079': ('error', '治疗方案的类别（cls）不认识'),
    'C080': ('warn', '管线条目标为 A/B 却没有来源链接'),
    'C078': ('warn', '战场上进行中的试验既没有预计读出时间（expect），也没有说明（expect_note）'),
}

DISEASE_CHECKS = ['现状与缺口', '缺口数字有出处', '分型与靶点', '药物层', '技术链 ≥ 5 项', '药物路线']


class Issue:
    __slots__ = ('code', 'level', 'kind', 'key', 'msg')

    def __init__(self, code, kind, key, msg):
        self.code, self.kind, self.key, self.msg = code, kind, key, msg
        self.level = CODES[code][0]

    def __str__(self):
        return f"[{self.level}] {self.code} {self.kind}:{self.key} — {self.msg}"

    def as_dict(self):
        return dict(code=self.code, level=self.level, kind=self.kind, key=self.key, msg=self.msg)


def disease_checks(db, g, d):
    sid = d['id']
    subs = [s for s in db.recs['subtype'] if s.get('dis') == sid]
    drugs = [r for r in db.recs['drug'] if any(x.get('dis') == sid for x in r.get('inds') or [])]
    techs = [t for t in d.get('techs') or [] if t in db.idx['node']]
    return [bool(d.get('status') and d.get('gapText')), bool(d.get('src')), bool(subs), bool(drugs), len(techs) >= 5, bool(d.get('journeys'))]


def run(db, layout_res=None, contracts=None):
    issues = []
    add = lambda code, kind, key, msg: issues.append(Issue(code, kind, key, msg))
    # ---------- schema
    for kind in ORDER:
        spec = KINDS[kind]
        keys = Counter()
        for rec in db.recs[kind]:
            key = key_of(kind, rec)
            keys[key] += 1
            for f, (typ, req, _) in spec['fields'].items():
                v = rec.get(f)
                if req and (v is None or v == '' or v == []):
                    add('C001', kind, key, f'缺少 {f}')
                    continue
                if v is None:
                    continue
                base = typ.split(':')[0]
                ok = {'str': isinstance(v, str), 'int': isinstance(v, int) and not isinstance(v, bool),
                      'num': isinstance(v, (int, float)) and not isinstance(v, bool), 'bool': isinstance(v, bool),
                      'list': isinstance(v, list), 'obj': isinstance(v, dict), 'any': True,
                      'enum': isinstance(v, str), 'ref': isinstance(v, str), 'refs': isinstance(v, list)}[base]
                if not ok:
                    add('C002', kind, key, f'{f} 应为 {typ}，实际是 {type(v).__name__}')
                    continue
                if base == 'enum' and v not in db.enum(typ.split(':')[1]):
                    vals = sorted(db.enum(typ.split(':')[1]))
                    add('C003', kind, key, f'{f}="{v}" 不在 {typ.split(":")[1]} 里（可选：{", ".join(vals[:24])}{" …" if len(vals) > 24 else ""}）')
            if kind not in ('synergy',) and not re.match(ID_RE, str(key)):
                add('C004', kind, key, 'id 只能用字母、数字、下划线、点、冒号、连字符')
            if kind == 'subtype' and rec.get('key') != f"{rec.get('dis')}:{rec.get('id')}":
                add('C006', kind, key, f"应为 {rec.get('dis')}:{rec.get('id')}")
        for k, c in keys.items():
            if c > 1:
                add('C005', kind, k, f'出现 {c} 次')
    for k in set(db.idx['disease']) & set(db.idx['catalog']):
        add('C007', 'catalog', k, '升级为深度疾病请用 promote 命令，它会同时删掉目录里的这一条')
    # ---------- references
    g = Graph(db)
    for r in g.dangling():
        add('C010', r.src_kind, r.src_key, f'{r.link["path"]} → "{r.value}" 不存在（规则 {r.link["id"]}，应指向 {r.link["to"]}）')
    for r in db.recs['drug']:
        for x in r.get('inds') or []:
            sub = x.get('sub')
            if sub and sub in db.idx['subtype'] and db.idx['subtype'][sub]['dis'] != x.get('dis'):
                add('C011', 'drug', r['id'], f'适应证 dis={x.get("dis")} 但 sub={sub} 属于 {db.idx["subtype"][sub]["dis"]}')
    for link in LINKS:
        if link['need'] not in ('error', 'warn') or link['min'] <= 0 or link['id'] in ('L16', 'L17'):  # 这两条计入疾病 6 项检查
            continue
        for rec in db.recs[link['kind']]:
            key = key_of(link['kind'], rec)
            n = g.count(link['kind'], key, link['id'])
            if n < link['min']:
                if link['id'] == 'L04':
                    add('C031', 'drug', key, '没有适应证')
                elif link['id'] == 'L06':
                    add('C032', 'drug', key, '没有靶点')
                elif link['need'] == 'error':
                    add('C012', link['kind'], key, f'{link["path"]} 至少 {link["min"]} 条（规则 {link["id"]}）')
                else:
                    add('C038', link['kind'], key, f'{link["path"]} 建议至少 {link["min"]} 条（规则 {link["id"]}）')
    # ---------- graph rules
    ND = db.idx['node']
    color = {}
    def dfs(u, stack):
        color[u] = 1; stack.append(u)
        for p in ND[u].get('pre') or []:
            if p not in ND:
                continue
            if color.get(p) == 1:
                cyc = stack[stack.index(p):] + [p]
                add('C020', 'node', u, ' → '.join(cyc))
            elif not color.get(p):
                dfs(p, stack)
        stack.pop(); color[u] = 2
    import sys
    sys.setrecursionlimit(10000)
    for u in ND:
        if not color.get(u):
            dfs(u, [])
    layer_of = {}
    for li, l in enumerate(db.layout_cfg['layers']):
        for s in l.get('stages') or []:
            layer_of[s] = li
    for n in db.recs['node']:
        for p in n.get('pre') or []:
            q = ND.get(p)
            if not q:
                continue
            if q.get('year') and n.get('year') and q['year'] > n['year']:
                add('C021', 'node', n['id'], f'前置 {p}（{q["year"]}）晚于本节点（{n["year"]}）')
            if layer_of.get(q.get('stage'), 0) > layer_of.get(n.get('stage'), 0):
                add('C022', 'node', n['id'], f'前置 {p} 在 {db.layout_cfg["layers"][layer_of[q["stage"]]]["name"]} 层，本节点在 {db.layout_cfg["layers"][layer_of[n["stage"]]]["name"]} 层')
    # ---------- completeness
    for d in db.recs['disease']:
        c = disease_checks(db, g, d)
        miss = [DISEASE_CHECKS[i] for i, ok in enumerate(c) if not ok]
        if miss:
            add('C030', 'disease', d['id'], f'{6 - len(miss)}/6，缺：{"、".join(miss)}')
    for t in db.recs['target']:
        if not g.inbound[('target', t['id'])]:
            add('C033', 'target', t['id'], '没有分型或药物引用它')
    for n in db.recs['node']:
        if not n.get('pre') and not g.inbound[('node', n['id'])]:
            add('C034', 'node', n['id'], '没有前置、没有后续，也没有药物/疾病/分型引用')
    names = defaultdict(list)
    for r in db.recs['drug']:
        names[r['name']].append(r['id'])
    for nm, ids in names.items():
        if len(ids) > 1:
            add('C035', 'drug', ids[0], f'“{nm}” 同时出现在 {", ".join(ids)}')
    for c in db.recs['catalog']:
        if not g.inbound[('catalog', c['id'])] or all(r.src_kind == 'group' for r in g.inbound[('catalog', c['id'])]):
            add('C036', 'catalog', c['id'], '没有药物把它当作适应证')
    for s in db.recs['study']:
        if not g.inbound[('study', s['id'])]:
            add('C037', 'study', s['id'], '不会在页面上出现')
    # ---------- 适应证层
    from .indications import parse_date, plan_sync, ident, official
    regs = {x['id'] for x in db.taxonomy.get('regstatus') or []}
    seen_ix = {}
    for ix in db.recs.get('indication', []):
        k = ix.get('id')
        sb = db.idx['subtype'].get(ix.get('sub'))
        if sb and sb['dis'] != ix.get('dis'):
            add('C061', 'indication', k, f'分型 {ix["sub"]} 属于 {sb["dis"]}，适应证写的是 {ix.get("dis")}')
        has = False
        for rg in ('us', 'cn'):
            v = ix.get(rg)
            if v is None:
                continue
            if not isinstance(v, dict) or v.get('status') not in regs:
                add('C062', 'indication', k, f'{rg}.status 应为 {"/".join(sorted(regs))}')
                continue
            has = has or v['status'] != 'none'
            if v.get('date') and (parse_date(v['date'])[0] != v['date']):
                add('C062', 'indication', k, f'{rg}.date="{v["date"]}" 应写 YYYY / YYYY-MM / YYYY-MM-DD')
        if not has:
            add('C065', 'indication', k, 'us / cn 都没有状态')
        if ix.get('conf') in ('A', 'B') and not ix.get('sources'):
            add('C063', 'indication', k, f'conf={ix.get("conf")} 但没有来源')
        if ix.get('conf') == 'C':
            add('C066', 'indication', k, '未核实')
        if ix.get('conf') == 'A' and ix.get('sources') and not any(official(s_.get('url', '')) for s_ in ix['sources']):
            add('C067', 'indication', k, '来源：' + '、'.join(s_.get('url', '')[:60] for s_ in ix['sources'][:2]))
        try:
            idt = ident(ix)
        except KeyError:
            continue
        if idt in seen_ix:
            add('C064', 'indication', k, f'与 {seen_ix[idt]} 重复')
        else:
            seen_ix[idt] = k
    for did, inds, phase, note in plan_sync(db):
        add('C060', 'drug', did, note or 'inds 与适应证不一致')
    terrs = {x['id'] for x in db.taxonomy.get('territories') or []}
    rights = {x['id'] for x in db.taxonomy.get('rightkinds') or []}
    for d in db.recs.get('deal', []):
        if d.get('licensor') and d.get('licensor') == d.get('licensee'):
            add('C070', 'deal', d['id'], d['licensor'])
        if not d.get('territory') or set(d['territory']) - terrs or not d.get('rights') or set(d['rights']) - rights:
            add('C071', 'deal', d['id'], f'territory={d.get("territory")} rights={d.get("rights")}')
        if d.get('conf') in ('A', 'B') and not d.get('sources'):
            add('C073', 'deal', d['id'], f'conf={d.get("conf")}')
    for t in db.recs.get('trial', []):
        for e in t.get('endpoints') or []:
            hr, lo, hi = e.get('hr'), e.get('ci_lo'), e.get('ci_hi')
            if (hr is not None and not 0 < hr < 5) or (None not in (lo, hi) and not lo <= (hr if hr is not None else lo) <= hi):
                add('C072', 'trial', t['id'], f'{e.get("name")} HR={hr} CI={lo}–{hi}')
        if t.get('conf') in ('A', 'B') and not t.get('sources'):
            add('C073', 'trial', t['id'], f'conf={t.get("conf")}')
        if not t.get('endpoints'):
            add('C074', 'trial', t['id'], '结果待补')
    for p in db.recs.get('pipe', []):
        if p.get('conf') in ('A', 'B') and not (p.get('src') or {}).get('url'):
            add('C080', 'pipe', p['id'], f'conf={p.get("conf")}')
    # ---------- 临床战场
    from . import arenas as AR
    ax_ok = set()
    for a in db.recs.get('arena', []):
        bad = AR.axes_problems(a)
        sb = db.idx['subtype'].get(a.get('sub'))
        if sb and sb.get('dis') != a.get('dis'):
            bad.append(f'分型 {a["sub"]} 属于 {sb["dis"]}，战场写的是 {a.get("dis")}')
        for b in bad:
            add('C075', 'arena', a.get('id'), b)
        if not bad:
            ax_ok.add(a['id'])
    from .schema import RX_CLASSES
    for r in db.recs.get('regimen', []):
        if r.get('cls') and r['cls'] not in RX_CLASSES:
            add('C079', 'regimen', r.get('id'), f'cls="{r["cls"]}"（可选：{", ".join(RX_CLASSES)}）')
    aix = AR.index(db)
    for t in db.recs.get('trial', []):
        a = AR.arena_of(db, t, aix)
        bad = AR.trial_problems(t)
        if t.get('cells') is not None and not a:
            bad.append('写了 cells，但没有战场对应它的疾病 + 分型 + 治疗线')
        elif a and a['id'] in ax_ok:
            bad += AR.cells_problems(a, t.get('cells'))
        for b in bad:
            add('C076', 'trial', t['id'], b)
        if a:
            miss = [f for f in ('cells', 'arm_rx', 'ctrl_rx') if t.get(f) is None]   # cells={} = 全部格子
            if miss:
                add('C077', 'trial', t['id'], f'战场 {a["id"]}：缺 {" / ".join(miss)}')
            if t.get('status') == 'ongoing' and not t.get('expect') and not t.get('expect_note'):
                add('C078', 'trial', t['id'], f'战场 {a["id"]}：缺 expect')
    sd = {x['id']: x.get('pillar') for x in db.taxonomy.get('subdirs') or []}
    for n in db.recs['node']:
        if n.get('subDir') in sd and n.get('pillar') and sd[n['subDir']] != n['pillar']:
            add('C052', 'node', n['id'], f'subDir {n["subDir"]} 属于 {sd[n["subDir"]]}，不属于 {n["pillar"]}')
    # ---------- layout
    if layout_res is not None:
        from .layout import overlaps
        for a, b, d in overlaps(db, layout_res)[:200]:
            add('C040', a.split(':')[0], a.split(':', 1)[1], f'与 {b} 距离 {d}')
    # ---------- contracts (downstream ids)
    for name, c in (contracts or {}).items():
        for kind, keys in c.get('ids', {}).items():
            for key in keys:
                if key not in db.idx[kind] and key not in db.aliases.get('ids', {}).get(kind, {}):
                    add('C050', kind, key, f'{name} 正在使用这个 id（{c.get("why", "")}）；改名请用 rename 命令留下别名')
    if contracts and 'v7_unified_space' in contracts:
        used = set(contracts['v7_unified_space']['ids'].get('node', []))
        for n in db.recs['node']:
            if n['id'] not in used and not n.get('pillar') and not n.get('research'):
                add('C051', 'node', n['id'], '没有 pillar')
    return issues, g


def summarize(issues):
    by = Counter(i.code for i in issues)
    lv = Counter(i.level for i in issues)
    return by, lv
