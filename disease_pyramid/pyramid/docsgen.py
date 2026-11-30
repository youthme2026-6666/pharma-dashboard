"""从 schema.py / checks.py / config 生成参考文档。文档与代码永远一致：改了规则就跑  python3 pyr.py docs。"""
import os
from .schema import KINDS, ORDER, LINKS, DERIVED, ADD_CHECKLIST
from .checks import CODES, DISEASE_CHECKS
from .store import read_json

ON_DEL = {'block': '拦下（先处理引用再删）', 'detach': '自动从这里移除', 'cascade': '连本条记录一起删'}
NEED = {'error': '必需', 'warn': '建议', '': '可选'}
HEAD = '<!-- 本文件由 python3 pyr.py docs 生成，不要手改；改 pyramid/schema.py 后重新生成 -->\n\n'


def field_of(L):
    p = L['path']
    return p.split('[].')[0] if '[].' in p else (p[:-2] if p.endswith('[]') else p)


def link_cmd(L):
    f = field_of(L)
    tgt = L['to'].split('|')[0]
    extra = {'L04': ' [--sub <疾病id>:<分型id>] [--year 2015]', 'L05': '（用 L04 的 inds 加 --sub）', 'L08': ' --role 原研',
             'L22': ' --cap "这一步发生了什么" [--at 位置]'}.get(L['id'], '')
    if L['id'] in ('L23', 'L24'):
        return '`add synergy`'
    if L['id'] == 'L05':
        return '`link drug:<id> inds <疾病id> --sub <分型key>`'
    return f'`link {L["kind"]}:<id> {f} <{tgt}id>{extra}`'


def link_rules(db):
    o = [HEAD, '# 连线规则\n',
         '金字塔上的每一条线都来自数据里的一个**引用字段**。要加线、删线、改线，就是改这个字段——'
         '用 `python3 pyr.py link / unlink`，不要手画、不要手放坐标、不要改 `web/` 里的代码。\n',
         '- **必要性**：必需 = 缺了就是 error，任何发布都会被拦；建议 = warn，算历史欠账，新增实体必须补齐；可选 = 不检查。',
         '- **被指向方删除时**：`rm` 命令按这一列自动处理；“拦下”的要先用 `unlink` 或改路线再删。',
         '- **页面线**：这条引用在三维页面上画成哪种线（见下面第二张表）；空 = 只在右侧面板里出现。\n',
         '## 一、引用字段\n',
         '| 规则 | 从 | 字段 | 指向 | 必要性 | 至少 | 被指向方删除时 | 页面线 | 怎么加 | 说明 |',
         '|---|---|---|---|---|---|---|---|---|---|']
    for L in LINKS:
        o.append(f'| {L["id"]} | {KINDS[L["kind"]]["label"]} | `{L["path"]}` | {L["to"]} | {NEED[L["need"]]} | {L["min"] or ""} | '
                 f'{ON_DEL[L["on_del"]]} | {L["draw"]} | {link_cmd(L)} | {L["why"]} |')
    o += ['', '## 二、页面上画出的线（由上表推出）\n', '| 线 | 名称 | 来自规则 | 画法 |', '|---|---|---|---|']
    for k, (name, rules, how) in DERIVED.items():
        o.append(f'| {k} | {name} | {rules} | {how} |')
    o += ['', '## 三、新增一个点之后，哪些线要处理\n',
          '`python3 pyr.py add …` 写入后会自动打印下面这些项里还没做到的部分，并尽量给出可以直接执行的命令。\n']
    for kind in ORDER:
        outs = [L for L in LINKS if L['kind'] == kind]
        ins = [L for L in LINKS if kind in L['to'].split('|')]
        o.append(f'### {KINDS[kind]["label"]}（`{kind}`）\n')
        if outs:
            o.append('它要指出去的线：' + '；'.join(f'{L["id"]} `{L["path"]}`→{L["to"]}（{NEED[L["need"]]}{"，≥" + str(L["min"]) if L["need"] and L["min"] else ""}）' for L in outs) + '\n')
        if ins:
            o.append('别人指向它的线：' + '；'.join(f'{L["id"]} {L["kind"]}.`{L["path"]}`' for L in ins) + '\n')
        o.append('清单：\n' + '\n'.join(f'- [ ] {x}' for x in ADD_CHECKLIST.get(kind, [])) + '\n')
    o += ['## 四、位置是怎么来的（为什么不能手放坐标）\n',
          '| 层 | 放什么 | 横向 x | 纵深 z |', '|---|---|---|---|',
          '| L0 疾病 | 深度疾病 + 疾病目录 | 治疗领域的列 | 同一列里均分 |',
          '| L1 分型 | 分型 | 围绕所属疾病一圈 | 同左 |',
          '| L2 靶点 | 靶点 | 引用它的分型 + 用它的药物的首个适应证，取平均 | 同左 |',
          '| L3 药物 | 药物 | 靶点的平均；没有靶点取首个适应证；都没有 → 后排“待补”带 | 同左 |',
          '| L4–L8 | 技术 · 方法 · 证据节点 | 模态扇区（按节点数分配宽度） | 阶段分带，带内按年份 |',
          '', '之后只做同层碰撞松弛；抖动来自 id 的哈希。所以：**加一个点只会挤动它附近的点**，其余位置每次构建完全一样。'
          '参数在 `config/layout.json`；`python3 pyr.py layout --explain <类型:id>` 说明某个点为什么在那里。\n']
    return '\n'.join(o)


def data_model(db):
    o = [HEAD, '# 数据模型\n', '数据全部在 `data/*.json`，一类实体一个文件。字段顺序、缩进由 `pyr.py fmt` 统一，'
         'diff 里只会看到真实改动。类型写法：`enum:<名>` 取值见 `data/taxonomy.json`；`ref:` / `refs:` 是连线（见 LINK_RULES.md）。\n']
    for kind in ORDER:
        K = KINDS[kind]
        key = K['key'] if isinstance(K['key'], str) else ' + '.join(K['key'])
        o += [f'## {K["label"]} · `{kind}`\n', f'文件 `data/{K["file"]}` · 主键 `{key}` · 层 {K["layer"] or "不上金字塔（面板里出现）"} · 现有 {len(db.recs[kind])} 条\n',
              '| 字段 | 类型 | 必填 | 说明 |', '|---|---|---|---|']
        for f, (typ, req, desc) in K['fields'].items():
            o.append(f'| `{f}` | {typ} | {"✓" if req else ""} | {desc} |')
        o.append('')
    t = db.taxonomy
    o += ['## 取值表（data/taxonomy.json）\n']
    for name in ('areas', 'gaps', 'stages', 'mods', 'phases', 'domains', 'tclasses'):
        vals = t.get(name) or []
        o.append(f'- **{name}**：' + '、'.join(f'`{v["id"]}` {v.get("name", "")}' for v in vals))
    o.append(f'- **subs**：' + '、'.join(f'`{k}`' for k in (t.get('subs') or {})))
    o += ['', '## 其它文件\n', '- `data/meta.json`：标题、语料信息、数据版本（release 时写入）。',
          '- `data/aliases.json`：`ids` 改名/合并后的旧 id → 新 id（页面的旧链接和下游都靠它）；`nameHistory` 改名记录。', '']
    return '\n'.join(o)


def checks_doc(db):
    G = read_json(os.path.join(db.cfg_dir, 'gates.json'))
    o = [HEAD, '# 检查编号与发布门槛\n', '`python3 pyr.py check` 列出全部；`--code C031 --all` 看某一类；`--target artifact` 按发布门槛判断。\n',
         '| 编号 | 级别 | 含义 |', '|---|---|---|']
    for c, (lv, txt) in CODES.items():
        o.append(f'| {c} | {lv} | {txt} |')
    o += ['', f'深度疾病的 6 项完整度（C030）：{" / ".join(DISEASE_CHECKS)}。\n', '## 发布目标\n',
          '| 目标 | 产物 | 拦下级别 | 欠账不许变多 | 新增按新标准 | 下游契约 | 删除需确认 | 其它 |', '|---|---|---|---|---|---|---|---|']
    for k, T in G['targets'].items():
        other = []
        if T.get('sizeLimitMB'):
            other.append(f'≤{T["sizeLimitMB"]} MB')
        if T.get('requirePillar'):
            other.append('新节点必须有 pillar')
        o.append(f'| `{k}` | {T["title"]} | {"/".join(T["block"])} | {"✓" if T.get("ratchet") else ""} | {"✓" if T.get("newStrict") else ""} | '
                 f'{", ".join(T.get("contracts") or []) or "—"} | {"✓" if T.get("ackRemovals") else ""} | {"；".join(other)} |')
    NS = G['newStrict']
    o += ['', f'**欠账（棘轮）**计入的编号：{", ".join(G["ratchetCodes"])}。基线在 `config/baseline.json`，每次发布成功后自动收紧到当前数量。\n',
          f'**新增实体的新标准**：不许出现 {", ".join(NS["forbid"])}；新增的深度疾病至少 {NS["diseaseMinChecks"]}/6。\n']
    return '\n'.join(o)


def write_all(db):
    d = os.path.join(db.root, 'docs')
    os.makedirs(d, exist_ok=True)
    out = []
    for name, fn in (('LINK_RULES.md', link_rules), ('DATA_MODEL.md', data_model), ('CHECKS.md', checks_doc)):
        p = os.path.join(d, name)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(fn(db))
        out.append(p)
    return out
