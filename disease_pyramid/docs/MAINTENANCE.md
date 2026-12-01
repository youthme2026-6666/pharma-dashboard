# 维护手册

> 一句话：**连线 = 数据字段，位置 = 规则算出来的**。
> 所以维护只做一件事：用 `pyr.py` 改数据。不要手画线、不要手放坐标、不要往页面代码里写内容。

## 0. 三个概念

**实体**：11 类，见 `docs/DATA_MODEL.md`。上金字塔的有 6 类：

| 层 | 实体 | 文件 |
|---|---|---|
| L0 疾病 | 深度疾病 `disease`、疾病目录 `catalog` | diseases.json · catalog.json |
| L1 分型 | `subtype`（id 写成 `疾病id:短id`） | subtypes.json |
| L2 靶点 | `target` | targets.json |
| L3 药物 | `drug` | drugs.json |
| L4–L8 | 技术 · 方法 · 证据节点 `node`（按 `stage` 落到 5 层之一） | nodes.json |

不上金字塔、只在面板里出现的：疾病组 `group`、研发路线 `journey`、临床研究 `study`、公司 `company`、技术耦合 `synergy`。

**连线**：24 条规则（`docs/LINK_RULES.md`），每条就是一个引用字段，例如 `drug.targets[] → target`。
页面上的 8 种线（E1–E7、J）由这些字段**推出来**。改线就是改字段。

**位置**：由 `pyramid/layout.py` 按规则计算，确定、可复现，而且是**局部**的：加一个技术节点，其它点一个都不动；
加一个药物，只有挨得很近的几个点被轻轻推开。点的位置不对，改的是它的数据（适应证、靶点、阶段、形态），不是坐标。

## 1. 日常流程

```bash
python3 pyr.py show <类型:id>        # 1. 先看清楚它现在连着谁、缺什么
python3 pyr.py <add|set|link|…> …    # 2. 改（可先加 --dry-run）
#    → 自动打印：连线变化 / 位置变化 / 问题变化 / 还需要处理的线
python3 pyr.py check                 # 3. 全量检查，0 error
python3 pyr.py build                 # 4. 生成页面，打开 dist/disease_pyramid.html 看一眼
python3 pyr.py release --target …    # 5. 要发出去时再发布（见 RELEASE.md）
```

`--dry-run` 适用于所有改数据的命令；不确定时先跑一遍看输出。

## 2. 改内容（不涉及连线）

```bash
python3 pyr.py set disease:ad status="抗Aβ治疗与tau干预分别追踪……"
python3 pyr.py set node:pcr year=1983 imp=1
python3 pyr.py set drug:osimertinib research.summary="……"     # 点号写嵌套字段
python3 pyr.py set drug:x --unset note                          # 删除一个可选字段
python3 pyr.py set study:flaura results='[{"metric":"mPFS","value":"18.9 vs 10.2 mo","date":"2017-11"}]'
```

- 值按 JSON 解析（数字、true/false、列表、对象），解析不了就当文字。
- 改 `name` 会自动记入 `data/aliases.json → nameHistory`。
- 改了会影响位置的字段（疾病 `area`，节点 `stage / mod / year`，药物 `inds / targets`），输出里会列出移动的点。
- id 字段不能用 set 改，用 `rename`。

## 3. 加点

### 3.1 通用步骤

```bash
python3 pyr.py new drug > /tmp/d.json      # 模板：必填字段已列出，可选字段打印在下面
# 编辑 /tmp/d.json
python3 pyr.py add drug --file /tmp/d.json --dry-run
python3 pyr.py add drug --file /tmp/d.json
```

`add` 会先校验（id 格式、必填、取值范围、引用是否存在），不合法就**不写入**，并告诉你可选值。
写入后打印：它落在哪一层哪个位置、新出现了哪些线、还缺哪些线。批量导入：`--file` 里放一个 JSON 列表。

### 3.2 加点之后，哪些线要处理

这是最容易漏的部分。`add` 的输出会按下表自动检查并给出命令；表里“必需”缺了就是 error，“建议”缺了是 warn，
**新增的实体在线上发布时 warn 也不允许**（见 RELEASE.md 的“新标准”）。

| 新增的是 | 它要指出去的线 | 要有别人指向它 | 不处理的后果 |
|---|---|---|---|
| **药物** | `inds`（适应证，建议 ≥1）· `targets`（建议 ≥1）· `techs`（建议 ≥1，最好覆盖发现到制造）· `cos` | — | 没适应证：停在药物层后排“待补”带（空心圆），接不到上层；没靶点：从分型/疾病直接兜底连线；没技术：选中时追不到下层 |
| **技术节点** | `pre`（前置，可选；不得成环、不晚于本节点、不在更下层） | 至少一个药物 `techs` / 疾病 `techs` / 分型 `techs` / 路线 / 其它节点的 `pre` | 孤点（C034）；没有 `pillar` 进不了统一空间 |
| **深度疾病** | `techs` ≥5 · `journeys` ≥1 · `src`（缺口数字出处） | 至少 1 个分型（`subtype.dis`）、药物 `inds` 指向它、加入一个疾病组 | 6 项完整度不足；新增的深度疾病至少 5/6 才能线上发布 |
| **疾病目录** | — | 药物 `inds`、疾病组 `members` | 顶层孤点（C036） |
| **分型** | `dis`（必需）· `targets`（建议 ≥1）· `techs`（可选） | 药物 `inds[].sub` 细到它 | 分型下面接不到药物 |
| **靶点** | — | 分型 `targets` 或药物 `targets` | 孤点（C033），落在层中央 |
| **研发路线** | `steps`（必需，按时间；k=t 指节点、k=g 指靶点） | 疾病 `journeys` | 页面左栏能播放，但疾病面板里看不到 |
| **临床研究** | `sources` 至少 1 条带日期 | 药物或节点 `research.studyIds` | 不会出现在任何面板 |
| **公司** | — | 药物 `cos` | 不会出现 |

完整版（含规则编号）见 `docs/LINK_RULES.md` 第三节。

### 3.3 例子：加一个药物并接好所有线

```bash
python3 pyr.py add drug --json '{"id":"a_bi_nerandomilast2","name":"示例药","mod":"sm","phase":"p3"}'
#  → 新位置：停在药物层后排“待补”带
#  → 还需要处理：inds、targets、techs、cos ……
python3 pyr.py link drug:a_bi_nerandomilast2 inds ipf --year 2025
python3 pyr.py link drug:a_bi_nerandomilast2 targets pde4b         # 靶点不存在就先 add target
python3 pyr.py link drug:a_bi_nerandomilast2 techs sbdd
python3 pyr.py link drug:a_bi_nerandomilast2 techs tablet
python3 pyr.py link drug:a_bi_nerandomilast2 cos bi --role 原研
python3 pyr.py show drug:a_bi_nerandomilast2                       # 最后确认：“该有的连线都有了”
```

### 3.4 例子：加一个技术节点

```bash
python3 pyr.py add node --json '{"id":"lung_organoid","name":"肺类器官药敏","stage":"pre","mod":"uni",
  "kind":"方法","year":2019,"imp":3,"desc":"患者来源肺类器官做体外药敏","dom":"method","sub":"mod","pillar":"pre_model"}'
python3 pyr.py link node:lung_organoid pre pcr                      # 前置：更早、同层或更上层的节点
python3 pyr.py link drug:a_bi_nintedanib techs lung_organoid       # 谁用到它
```

`stage` 决定落在哪一层哪一带，`mod` 决定横向扇区，`year` 决定带内前后和年代动画里何时出现。

### 3.5 把疾病目录升级为深度疾病

```bash
python3 pyr.py promote catalog:ipf --json '{"gap":"evidence","gapStage":"ec",
  "status":"两种抗纤维化药可延缓肺功能下降","gapText":"不能逆转纤维化"}'
```

id 不变，原来指向它的适应证和疾病组自动接到深度疾病上。之后按 3.2 的“深度疾病”一行补齐（分型、技术链、路线、出处）。

## 4. 改线

```bash
python3 pyr.py link   <类型:id> <字段> <目标id> [选项]
python3 pyr.py unlink <类型:id> <字段> <目标id>
```

| 字段 | 用在 | 选项 |
|---|---|---|
| `targets` `techs` | 药物、分型 | `--at N` 插到第 N 位 |
| `inds` | 药物 | `--sub 疾病id:分型id`（必须属于同一疾病）`--year` `--region` `--text` |
| `cos` | 药物 | `--role 原研 / 合作 / 授权` |
| `pre` | 技术节点 | — |
| `techs` `journeys` | 深度疾病 | — |
| `members` | 疾病组 | — |
| `steps` | 研发路线 | `--cap "这一步发生了什么"` `--at N`；目标是节点还是靶点自动判断 |
| `research.studyIds` `research.nodeIds` `research.targets` | 药物、节点、疾病 | — |

注意：

- 药物的 `techs` 在背景里只画**按阶段最早的 2 条**（`config/layout.json → bridge.drugToNodes`），避免跨层蛛网；
  选中药物时会逐层画全。所以加一条 tech，背景线可能是“+1 −1”的替换，这是正常的。
- 药物有靶点时画“靶点 → 药物”；没有靶点才从分型/疾病兜底连线。给药物补靶点会让兜底线消失、药物移到靶点附近。
- 前置 `pre` 指向更下层会画成向上的线（C022），年份晚于本节点会报 C021。
- 必需的单值连线（如分型的 `dis`）不能 unlink，只能换：`rename subtype:nsclc:egfr sclc:egfr` 把分型挂到别的疾病；
  有药物适应证细到这个分型时会被拦下，确认后加 `--move-inds` 让这些适应证一起换过去。

## 5. 删点

```bash
python3 pyr.py impact node:xxx      # 先看
python3 pyr.py rm node:xxx          # 再删
```

每条连线规则规定了“被指向方删除时”怎么办（`docs/LINK_RULES.md` 的 on_del 列）：

| 规则 | 含义 | 例子 |
|---|---|---|
| **block** | 拒绝删除，先处理引用 | 疾病还有分型或药物适应证；节点还在某条路线里；研究还被引用 |
| **detach** | 自动从引用方移除 | 删节点 → 所有药物的 `techs`、其它节点的 `pre` 里去掉它 |
| **cascade** | 连带删除 | 删节点 → 涉及它的技术耦合一起删 |

被 block 时，`rm` 会逐条给出处理命令。另外，下游（统一空间 v7、空间盒子 v5）正在用的 id 默认不让删——
要么 `merge` 到另一个实体（旧 id 留作别名，下游和旧链接继续可用），要么 `--force` 删并在发布时 `--ack-removals` 确认。

## 6. 改名与合并

```bash
python3 pyr.py rename node:lung_organoid organoid_dst
python3 pyr.py rename disease:sclc sclc2          # 分型 key 一起改：sclc:dll3 → sclc2:dll3，药物适应证跟着改
python3 pyr.py rename subtype:nsclc:egfr egfr_common
python3 pyr.py merge drug:aro_mapt drug:a_arrowhead_aro_mapt --fill
```

- `rename` 改写所有引用，并在 `data/aliases.json → ids` 记下“旧 id → 新 id”。页面上旧链接 `#t-lung_organoid` 自动跳到新 id；
  导出给统一空间的数据也带着别名表；发布时不算删除。
- `merge` 把 A 的所有引用改指 B，删掉 A，A 记为 B 的别名。`--fill`：B 为空的字段直接搬，列表字段（靶点、技术、适应证、公司）取并集。
  不加 `--fill` 时只列出 A 独有的内容，由你决定。
- 被并掉 / 改掉的旧 id 不能再被新实体使用（防止旧链接指错）。

## 7. 位置不对怎么办

```bash
python3 pyr.py layout --explain drug:a_stemline2     # 说明它为什么在那里
python3 pyr.py layout                                 # 各层点数、待补带、重叠
```

| 现象 | 原因 | 改什么 |
|---|---|---|
| 药物在药物层后排一条带里、空心圆 | 没有适应证 | `link drug:x inds <疾病>` |
| 药物离它的疾病很远 | 它的靶点被别的疾病的药物共用，位置取的是靶点平均 | 正常；或检查 `targets` 是否填错 |
| 靶点在层中央、孤零零 | 没有分型或药物引用（C033） | `link subtype:… targets` 或 `link drug:… targets` |
| 技术节点在错的层 | `stage` 填错 | `set node:x stage=…` |
| 有一条线往上走 | 前置在更下层（C022） | 确认前后关系；必要时 `unlink node:x pre y` |
| 想整体调层高、层宽、点大小 | 几何参数 | `config/layout.json`（会移动所有点，建议在发布节点做） |
| 某种形态的节点变多了，扇区太挤 | 形态分区是冻结的 | `python3 pyr.py layout --freeze-sectors`（所有技术节点整体移动一次） |

## 8. 改页面（样式、交互）

- `web/engine.js`：通用三维引擎（点、线、标签避让、拾取、镜头），与内容无关。
- `web/app.js`：交互与面板。**只读数据，不写内容**：不要在这里写某个疾病、某个药物的专门逻辑或文字。
  需要展示新的信息，先在 schema 里给实体加字段（见第 9 节），再在面板函数里通用地显示它。
- `web/style.css`、`web/body.html`：样式与骨架。
- 改完 `python3 pyr.py build`，可选跑 `node tests/smoke.js`（需要 playwright）截图检查。

原版维护困难的根源之一，就是内容被写在补丁脚本和页面代码里（patch_evidence.js、patch_aro.js、app.js 里的专门面板）。
这些都已经搬进数据（例如 ARO-MAPT 的技术角色在 `drugs.json → aro_mapt.research.assetReview.techRoles`），请不要再加回去。

## 9. 改规则（加字段、加连线类型）

规则只有一个来源：`pyramid/schema.py`。

1. 在 `KINDS[...]['fields']` 加字段；若是连线，在 `LINKS` 加一条规则（路径、指向、必要性、删除行为、页面线）。
2. 需要新的页面连线类型时，在 `DERIVED` 登记并在 `pyramid/edges.py` 推导、`web/app.js` 绘制。
3. `python3 pyr.py docs` 重新生成三份参考文档。
4. `python3 -m unittest discover -s tests` 通过。
5. 发布时版本号进位次版本（例如 1.3.x → 1.4.0）：`release --version 1.4.0`。

## 10. 出问题时

| 提示 | 处理 |
|---|---|
| `C010 引用指向不存在的实体` | 有人手改了 JSON。`show` 出问题的实体，`unlink` 掉或 `add` 缺的目标 |
| `C011 适应证的分型不属于同一疾病` | `unlink drug:x inds <疾病>` 后重新 `link … --sub` |
| `C050 下游正在使用的 id 不见了` | 用 `rename` / `merge` 留别名；或确认下游已不用，更新 `config/contracts/*.json` |
| `build` 拒绝 | 有 error：`python3 pyr.py check --level error` |
| 改坏了想回退 | `python3 pyr.py restore <版本> --yes`（回到某次发布时的数据） |
| JSON 被手改得格式乱了 | `python3 pyr.py fmt` |

## 11. 公司、权益交易与临床结果

页面上点任何一家公司（左栏“公司”页、搜索、或药物面板里的公司按钮），三维里会亮出它的全部药物，并一路追到靶点、疾病和技术；右侧分四页：

| 页 | 内容 | 数据来自 |
|---|---|---|
| 概览 | 研发阶段条、治疗领域分布、涉及最多的疾病、药物角色 | 药物的 `cos`、`phase`、`inds` |
| 管线 | 领域 × 阶段的格子，点格子看药物 | 同上 |
| 权益 | 每笔授权 / 合作 / 收购：地区、受让方拿到的研发 / 生产 / 商业化权益、首付款、里程碑、分成、状态、来源；还没有明细的合作关系单独列出 | `data/deals.json` |
| 临床 | 同类比较（同一疾病、分型、治疗线、终点的试验并排：风险比森林图 + 中位数条形），以及每项试验的结果卡 | `data/trials.json` |

药物面板多了“权益”“临床”两页，疾病、分型面板多了“临床”一页，用的是同一份数据。

**补数据的流程（和适应证一样）：**

```bash
python3 pyr.py brief-deals hengrui innovent --out research/briefs/deals.md     # 交给调研者
python3 pyr.py import-deals 结果.csv --by 调研者 --dry-run                     # 先看会拒绝哪些行
python3 pyr.py import-deals 结果.csv --by 调研者 [--create-companies]
python3 pyr.py brief-trials nsclc obesity --out research/briefs/trials.md
python3 pyr.py import-trials 结果.csv --by 调研者                              # 一行一个终点
```

导入时逐行核对：药物、公司、疾病必须对得上已有 id；地区只能用 global / exJP / exKR / exCN / US / CA / EU / JP / CN / mainland / KR / row；
权益只能是 dev / mfg / comm；HR 必须在 0–5 之间且落在置信区间里。没有来源链接的记录只能是 C 级；
已核对（A）的记录遇到不一致的新数据不会被覆盖，核对后加 `--force`。

`seed-trials` 会把适应证里写过的关键试验名整理成“结果待补”的试验条目（研究记录里能读出的 HR、中位数会直接填上）。
`seed-trials --reset` 只清掉 `by=seed` 的条目，人工或调研导入的不动。

当前收录：19 笔交易（以中国创新药企和中美授权为主）、299 项试验，其中 55 项有结构化结果
（肺癌 EGFR / ALK / 免疫一线、肥胖等）。原始检索结果存在 `research/claude_web_2026-11-*_*.csv`。

## 12. 临床竞争页（clinical.html）

按“同一群病人”组织临床试验：两项试验覆盖的病人有重叠，将来就会在这群人身上碰面。

**数据：**

| 实体 / 字段 | 作用 |
|---|---|
| `arena`（data/arenas.json） | 一块战场 = 疾病 + 分型 + 治疗线，再按入组条件切 1–2 个维度（如“PD-L1 × 组织学”“基线脑转移 × MET 状态”）。id 只用小写字母、数字、下划线，也是页面地址 `clinical.html#<id>` |
| `regimen`（data/regimens.json） | 试验组 / 对照组方案的归类，`cls` 决定颜色（tki 小分子靶向 / mab 单抗 / bsab 双抗 / adc 含 ADC / chemo 化疗）。对照“近似相同”的（如吉非替尼、厄洛替尼、埃克替尼都算一代 EGFR TKI）归到同一个方案，`note` 写明口径 |
| trial.`cells` | 覆盖哪些格子，`{轴: [值…]}`，某轴不写 = 全部；`{}` = 全部格子 |
| trial.`arm_rx` / `ctrl_rx` | 方案归类；两项试验 `ctrl_rx` 相同 = 同一对照 |
| trial.`region` / `extra` | 入组地区；格子之外的额外限定（如 SP142 口径的 PD-L1） |
| 终点的 `diff` / `date` | `diff`：公司只公布“中位数延长 X 个月”、没公布两组各自中位数时填 X（两组都有时留空，导入会核对一致）；`date`：这个终点的结果哪天公布，晚于首次读出时填（如后来的 OS 期中、5 年更新），页面据此标“新”。导入列名 `diff`、`ep_date`；补日期的行 `primary` 留空 = 不改 |
| trial.`expect` / `expect_note` | 进行中试验的预计读出（窗口写法 YYYY-H1、YYYY-Q4、>YYYY 都可以）与口径；没公布就只写 expect_note |

**检查：** C075 战场写法、C076 cells / region / expect 写法（error）；C077 战场上的试验缺 cells / arm_rx / ctrl_rx、C078 进行中试验既没 expect 也没 expect_note（warn）；C079 方案类别不认识（error）。

**页面：**

| 区块 | 内容 |
|---|---|
| 生态位（默认打开，`clinical.html#niche-<战场>`；不带地址时打开最近有新结果的战场） | 横轴 = 试验首次公布主要结果的时间；纵轴三选一：两组中位数（月）/ 试验组比对照组多出的月数 / HR（对数刻度）；终点可切 PFS、OS 等。每项试验一根竖线（空心 = 对照组，实心 = 试验组）。“关注”选一个药：它的试验全部点亮、金圈是正在看的那项；和它对同一个对照的试验次之；把这个对照扶上位的试验画成参考线（只是参照，不是关注试验的对照组数值）。上方按格子筛病人群（默认跟着关注的试验）。图下两条带：这个口径没有数据的、进行中的（按预计读出对齐，时间未公布的顺排一行）。右侧卡片：打的是谁、对手怎么站上来的、同一个对手的其他挑战者、同一个药的其他试验、对照同类的试验、来源。默认口径 = 关注试验有数据的第一个口径（例如只公布差值的试验默认看“多出几个月”） |
| 地形（三维，SVG 绘制） | 地面是病人格子，一格一座塔；向上是时间（结果公布 / 预计读出），金色虚线平面是今天；实心板 = 已读出，虚线板 = 进行中（高度 = 预计读出窗口），红框 = 未达到主要终点。颜色 = 方案类别；地面越亮 = 已读出的试验越多。拖动旋转，点格子只看那群病人（其他塔变暗、这座塔逐项标注），点板看试验（金色虚线连到同一格里它挑战的那项试验） |
| 这一格 | 在位：已获批方案（美 / 中，来自适应证，按试验名或“同一战场同一个药只有一项试验”对上）；即将碰面：进行中的试验按预计读出排序；没站住：未达到主要终点；选中试验的详情与来源 |
| 证据网络 | 方块 = 方案，线 = 一项试验（对照 → 试验组），从左到右是一代代挑战者；线上数字是所选终点的 HR。点方块列出它和其他方案的关系：直接比过 / 经过一个中间方案 / 两个以上 / 只有在研试验相连 / 接不上 |
| 按对照分组 | 同一对照的试验放一组，标出“头对头”（对照就是这里已站住的方案）、“同一对照，可以并排”、“只有一项”；每行 HR 森林图与中位数，没录这个终点的折成一行 |
| 粒子流（`clinical.html#flow-<战场>`） | 同一块战场的另一种看法。每一行是一群病人（一个格子），横轴是时间；每项试验是一股粒子，从对照方案流向试验组方案，试验组落在它第一次读出的位置，越往上越是后来的挑战者。流速只编码这项试验自己的 HR（所选终点；没有就用主要终点；都没有则灰色匀速），粒子密度随入组人数的平方根变化；进行中的试验粒子在预计读出处（金色虚线）打转等结果，未达到主要终点的流在后半段变红散开。点一股流：它在所有覆盖的病人群里同时亮起，卡片列出这些病人群；点左侧病人群：这一行展开并逐个标注方案 |
| 总表 | 全部有结构化结果的终点，可排序，带来源；战场列可跳回战场 |

数字都是各试验全人群的结果，不是所选格子的亚组；间接相连只画路径，不换算 HR、不排名。
粒子流里的粒子不代表病人数量或市场份额，流速快慢也不能跨对照排名——页面底部的说明必须保留（测试会查）。
页面代码 `web/clinical/`（body.html、style.css、app.js）不写任何具体内容。

**补一块新战场：**

```bash
python3 pyr.py new arena                                  # 拿模板，填 axes
python3 pyr.py add arena --file x.json
python3 pyr.py add regimen --file regimens.json           # 缺的方案归类
python3 pyr.py tag-trials 标注.csv --by 调研者 --dry-run  # 一行一项试验：trial, cells, arm_rx, ctrl_rx, region, extra, expect, expect_note, sources
python3 pyr.py check --code C077 C078 --all               # 清零
```

新试验直接用 `import-trials`，表里加 cells / arm_rx / ctrl_rx / region / expect / expect_note 列即可。
本轮的检索结果在 `research/claude_web_2026-11-30_arena_trials.csv`，战场与方案定义在 `research/arena/`。

输出：`dist/clinical.html`（离线，和 `disease_pyramid.html` 放在同一个文件夹）、`dist/clinical_artifact.html`（在线页面，发布时作为 `clinical.html` 与 `index.html` 一起上传）；看板网站在 `/pyramid/clinical.html`。
金字塔顶部“临床竞争”入口；各面板“临床”页的同类比较旁有“在临床竞争页看这块战场 ↗”。
