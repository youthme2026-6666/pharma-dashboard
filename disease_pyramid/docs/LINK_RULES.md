<!-- 本文件由 python3 pyr.py docs 生成，不要手改；改 pyramid/schema.py 后重新生成 -->


# 连线规则

金字塔上的每一条线都来自数据里的一个**引用字段**。要加线、删线、改线，就是改这个字段——用 `python3 pyr.py link / unlink`，不要手画、不要手放坐标、不要改 `web/` 里的代码。

- **必要性**：必需 = 缺了就是 error，任何发布都会被拦；建议 = warn，算历史欠账，新增实体必须补齐；可选 = 不检查。
- **被指向方删除时**：`rm` 命令按这一列自动处理；“拦下”的要先用 `unlink` 或改路线再删。
- **页面线**：这条引用在三维页面上画成哪种线（见下面第二张表）；空 = 只在右侧面板里出现。

## 一、引用字段

| 规则 | 从 | 字段 | 指向 | 必要性 | 至少 | 被指向方删除时 | 页面线 | 怎么加 | 说明 |
|---|---|---|---|---|---|---|---|---|---|
| L01 | 分型 | `dis` | disease | 必需 | 1 | 拦下（先处理引用再删） | E1 | `link subtype:<id> dis <diseaseid>` | 分型必须挂在一个疾病下；疾病被删前要先处理它的分型 |
| L02 | 分型 | `targets[]` | target | 建议 | 1 | 自动从这里移除 | E2 | `link subtype:<id> targets <targetid>` | 分型对应的靶点；缺了它，分型下面接不到药物 |
| L03 | 分型 | `techs[]` | node | 可选 |  | 自动从这里移除 |  | `link subtype:<id> techs <nodeid>` | 选中分型时向下接力的技术链 |
| L04 | 药物 | `inds[].dis` | disease|catalog | 建议 | 1 | 拦下（先处理引用再删） | E4 | `link drug:<id> inds <diseaseid> [--sub <疾病id>:<分型id>] [--year 2015]` | 药物接到顶层的唯一途径；没有适应证的药物会停在药物层后排的“待补”带 |
| L05 | 药物 | `inds[].sub` | subtype | 可选 |  | 自动从这里移除 | E4 | `link drug:<id> inds <疾病id> --sub <分型key>` | 适应证细到分型；必须属于同一条适应证的 dis |
| L06 | 药物 | `targets[]` | target | 建议 | 1 | 自动从这里移除 | E3 | `link drug:<id> targets <targetid>` | 靶点 → 药物；没有靶点时退而从分型/疾病直接连到药物 |
| L07 | 药物 | `techs[]` | node | 建议 | 1 | 自动从这里移除 | E5 | `link drug:<id> techs <nodeid>` | 药物依赖的技术；背景里只画按阶段最早的两条，选中时逐层画全 |
| L08 | 药物 | `cos[].c` | company | 可选 |  | 自动从这里移除 |  | `link drug:<id> cos <companyid> --role 原研` | 公司是药物的属性，只在面板里出现 |
| L09 | 药物 | `research.studyIds[]` | study | 可选 |  | 拦下（先处理引用再删） |  | `link drug:<id> research.studyIds <studyid>` | 药物证据引用的研究 |
| L10 | 药物 | `research.journeyId` | journey | 可选 |  | 自动从这里移除 |  | `link drug:<id> research.journeyId <journeyid>` |  |
| L11 | 药物 | `research.nodeIds[]` | node | 可选 |  | 自动从这里移除 |  | `link drug:<id> research.nodeIds <nodeid>` |  |
| L12 | 药物 | `research.targets[]` | target | 可选 |  | 自动从这里移除 |  | `link drug:<id> research.targets <targetid>` |  |
| L13 | 技术 · 方法 · 证据节点 | `pre[]` | node | 可选 |  | 自动从这里移除 | E6 | `link node:<id> pre <nodeid>` | 前置 → 后续；不得成环，前置年份不应晚于后续 |
| L14 | 技术 · 方法 · 证据节点 | `research.studyIds[]` | study | 可选 |  | 拦下（先处理引用再删） |  | `link node:<id> research.studyIds <studyid>` |  |
| L15 | 技术 · 方法 · 证据节点 | `research.targets[]` | target | 可选 |  | 自动从这里移除 |  | `link node:<id> research.targets <targetid>` |  |
| L16 | 疾病（深度建模） | `techs[]` | node | 建议 | 5 | 自动从这里移除 |  | `link disease:<id> techs <nodeid>` | 疾病核心技术链，选中疾病时逐层画出；≥5 项计为“技术链完整” |
| L17 | 疾病（深度建模） | `journeys[]` | journey | 建议 | 1 | 自动从这里移除 |  | `link disease:<id> journeys <journeyid>` |  |
| L18 | 疾病（深度建模） | `research.studyIds[]` | study | 可选 |  | 拦下（先处理引用再删） |  | `link disease:<id> research.studyIds <studyid>` |  |
| L19 | 疾病（深度建模） | `research.targets[]` | target | 可选 |  | 自动从这里移除 |  | `link disease:<id> research.targets <targetid>` |  |
| L20 | 疾病（深度建模） | `research.nodeIds[]` | node | 可选 |  | 自动从这里移除 |  | `link disease:<id> research.nodeIds <nodeid>` |  |
| L21 | 疾病组 | `members[]` | disease|catalog | 必需 | 1 | 自动从这里移除 |  | `link group:<id> members <diseaseid>` |  |
| L22 | 研发路线 | `steps[].id` | node|target | 必需 | 1 | 拦下（先处理引用再删） | J | `link journey:<id> steps <nodeid> --cap "这一步发生了什么" [--at 位置]` | k=t 指向节点，k=g 指向靶点；路线是人工整理的叙事，删除被引用的节点前要先改路线 |
| L25 | 适应证（药物 × 疾病 × 治疗线 × 地区） | `drug` | drug | 必需 | 1 | 连本条记录一起删 |  | `link indication:<id> drug <drugid>` | 适应证属于一个药物；药物删除时它的适应证一起删 |
| L26 | 适应证（药物 × 疾病 × 治疗线 × 地区） | `dis` | disease|catalog | 必需 | 1 | 拦下（先处理引用再删） |  | `link indication:<id> dis <diseaseid>` | 适应证指向的疾病；sync 后同步进药物的 inds，药物由此接到顶层 |
| L27 | 适应证（药物 × 疾病 × 治疗线 × 地区） | `sub` | subtype | 可选 |  | 自动从这里移除 |  | `link indication:<id> sub <subtypeid>` | 细到分型 / 生物标志物；必须属于 dis |
| L28 | 适应证（药物 × 疾病 × 治疗线 × 地区） | `partners[]` | drug | 可选 |  | 自动从这里移除 |  | `link indication:<id> partners <drugid>` | 联合用药；选中药物时面板里列出“和谁一起用” |
| L29 | 适应证（药物 × 疾病 × 治疗线 × 地区） | `trial` | study | 可选 |  | 自动从这里移除 |  | `link indication:<id> trial <studyid>` | 关键试验 |
| L30 | 权益交易（授权、合作、收购） | `drug` | drug | 必需 | 1 | 连本条记录一起删 |  | `link deal:<id> drug <drugid>` | 交易涉及的药物；药物删除时交易记录一起删 |
| L31 | 权益交易（授权、合作、收购） | `licensor` | company | 必需 | 1 | 拦下（先处理引用再删） |  | `link deal:<id> licensor <companyid>` | 权益出让方 |
| L32 | 权益交易（授权、合作、收购） | `licensee` | company | 必需 | 1 | 拦下（先处理引用再删） |  | `link deal:<id> licensee <companyid>` | 权益受让方 |
| L33 | 权益交易（授权、合作、收购） | `dis` | disease|catalog | 可选 |  | 自动从这里移除 |  | `link deal:<id> dis <diseaseid>` | 只限某个疾病的交易 |
| L34 | 临床试验结果 | `drug` | drug | 必需 | 1 | 连本条记录一起删 |  | `link trial:<id> drug <drugid>` | 试验药 |
| L35 | 临床试验结果 | `partners[]` | drug | 可选 |  | 自动从这里移除 |  | `link trial:<id> partners <drugid>` | 联合用药 |
| L36 | 临床试验结果 | `dis` | disease|catalog | 必需 | 1 | 拦下（先处理引用再删） |  | `link trial:<id> dis <diseaseid>` | 疾病 + 分型 + 治疗线决定试验站在哪块战场（arena）上 |
| L37 | 临床试验结果 | `sub` | subtype | 可选 |  | 自动从这里移除 |  | `link trial:<id> sub <subtypeid>` |  |
| L38 | 临床试验结果 | `study` | study | 可选 |  | 自动从这里移除 |  | `link trial:<id> study <studyid>` | 详细文字在研究记录里 |
| L39 | 临床战场（同一群病人） | `dis` | disease|catalog | 必需 | 1 | 拦下（先处理引用再删） |  | `link arena:<id> dis <diseaseid>` | 战场所在的疾病 |
| L40 | 临床战场（同一群病人） | `sub` | subtype | 可选 |  | 拦下（先处理引用再删） |  | `link arena:<id> sub <subtypeid>` | 战场所在的分型；必须属于 dis |
| L41 | 治疗方案（试验组 / 对照组归类） | `drugs[]` | drug | 可选 |  | 自动从这里移除 |  | `link regimen:<id> drugs <drugid>` | 方案里的药物 |
| L42 | 临床试验结果 | `arm_rx` | regimen | 可选 |  | 拦下（先处理引用再删） |  | `link trial:<id> arm_rx <regimenid>` | 试验组方案；证据网络里的一条边从这里出发 |
| L43 | 临床试验结果 | `ctrl_rx` | regimen | 可选 |  | 拦下（先处理引用再删） |  | `link trial:<id> ctrl_rx <regimenid>` | 对照组方案；同一对照的试验可以并排 |
| L44 | 公司管线条目（资产 × 适应证，带阶段时间线） | `co` | company | 必需 | 1 | 拦下（先处理引用再删） |  | `link pipe:<id> co <companyid>` | 管线属于公布它的公司；公司删除前先处理它的管线 |
| L45 | 公司管线条目（资产 × 适应证，带阶段时间线） | `drug` | drug | 可选 |  | 自动从这里移除 |  | `link pipe:<id> drug <drugid>` | 对到的金字塔药物：公司视图里由此接到靶点、疾病、技术 |
| L49 | 公司管线条目（资产 × 适应证，带阶段时间线） | `aid` | asset | 必需 | 1 | 拦下（先处理引用再删） |  | `link pipe:<id> aid <assetid>` | 条目属于一个资产（名录） |
| L50 | 管线资产（名录：一个药一个 id，带全部别名） | `co` | company | 必需 | 1 | 拦下（先处理引用再删） |  | `link asset:<id> co <companyid>` |  |
| L51 | 管线资产（名录：一个药一个 id，带全部别名） | `drug` | drug | 可选 |  | 自动从这里移除 |  | `link asset:<id> drug <drugid>` | 资产对到的金字塔药物 |
| L52 | 管线裁定（人工确认过的判断，优先于自动规则） | `co` | company | 必需 | 1 | 拦下（先处理引用再删） |  | `link ruling:<id> co <companyid>` |  |
| L53 | 管线变化（按文件日期） | `aid` | asset | 可选 |  | 自动从这里移除 |  | `link pipechange:<id> aid <assetid>` | 变化对应的资产 |
| L46 | 公司管线条目（资产 × 适应证，带阶段时间线） | `dis` | disease|catalog | 可选 |  | 自动从这里移除 |  | `link pipe:<id> dis <diseaseid>` | 对到的疾病 |
| L47 | 管线变化（按文件日期） | `co` | company | 必需 | 1 | 拦下（先处理引用再删） |  | `link pipechange:<id> co <companyid>` |  |
| L48 | 管线变化（按文件日期） | `pipe` | pipe | 可选 |  | 自动从这里移除 |  | `link pipechange:<id> pipe <pipeid>` | 变化对应的管线条目 |
| L23 | 技术耦合 | `a` | node | 必需 | 1 | 连本条记录一起删 | E7 | `add synergy` |  |
| L24 | 技术耦合 | `b` | node | 必需 | 1 | 连本条记录一起删 | E7 | `add synergy` |  |

## 二、页面上画出的线（由上表推出）

| 线 | 名称 | 来自规则 | 画法 |
|---|---|---|---|
| E1 | 疾病 → 分型 | L01 | 始终画；颜色 = 疾病的缺口类型 |
| E2 | 分型 → 靶点 | L02 | 始终画 |
| E3 | 靶点 → 药物 | L06 | 始终画；颜色 = 药物形态；靶点上的药物越多，单条越淡 |
| E4 | 分型/疾病 → 药物 | L04 L05 | 只有药物没有靶点时才画（兜底）：优先分型，其次疾病，再次疾病目录 |
| E5 | 药物 → 技术 | L07 | 背景只画按阶段最早的 2 条（config/layout.json: bridge.drugToNodes），避免跨层蛛网 |
| E6 | 技术 → 技术 | L13 | 前置 → 后续；年份晚于当前年代滑块时隐藏 |
| E7 | 技术耦合 | L23 L24 | 只在选中技术时画 |
| J | 研发路线 | L22 | 只在播放路线时画 |

## 三、新增一个点之后，哪些线要处理

`python3 pyr.py add …` 写入后会自动打印下面这些项里还没做到的部分，并尽量给出可以直接执行的命令。

### 疾病（深度建模）（`disease`）

它要指出去的线：L16 `techs[]`→node（建议，≥5）；L17 `journeys[]`→journey（建议，≥1）；L18 `research.studyIds[]`→study（可选）；L19 `research.targets[]`→target（可选）；L20 `research.nodeIds[]`→node（可选）

别人指向它的线：L01 subtype.`dis`；L04 drug.`inds[].dis`；L21 group.`members[]`；L26 indication.`dis`；L33 deal.`dis`；L36 trial.`dis`；L39 arena.`dis`；L46 pipe.`dis`

清单：
- [ ] area / gap / gapStage / status / gapText 必填
- [ ] 至少 1 个分型（subtypes.json，dis 指向它）
- [ ] 药物的 inds 里加上它
- [ ] techs ≥ 5 项
- [ ] journeys ≥ 1 条
- [ ] src 写明缺口数字的出处
- [ ] 加入某个疾病组（groups.json members）

### 疾病目录（轻量）（`catalog`）

别人指向它的线：L04 drug.`inds[].dis`；L21 group.`members[]`；L26 indication.`dis`；L33 deal.`dis`；L36 trial.`dis`；L39 arena.`dis`；L46 pipe.`dis`

清单：
- [ ] 药物的 inds 里加上它，否则它在顶层是孤点
- [ ] 加入某个疾病组

### 疾病组（`group`）

它要指出去的线：L21 `members[]`→disease|catalog（必需，≥1）

清单：
- [ ] members 指向已有疾病或疾病目录

### 分型（`subtype`）

它要指出去的线：L01 `dis`→disease（必需，≥1）；L02 `targets[]`→target（建议，≥1）；L03 `techs[]`→node（可选）

别人指向它的线：L05 drug.`inds[].sub`；L27 indication.`sub`；L37 trial.`sub`；L40 arena.`sub`

清单：
- [ ] key 写成 "<疾病id>:<id>"
- [ ] targets 至少 1 个
- [ ] 相关药物的 inds[].sub 指向它（同时 dis 要一致）
- [ ] techs 可选，选中分型时向下接力

### 靶点（`target`）

别人指向它的线：L02 subtype.`targets[]`；L06 drug.`targets[]`；L12 drug.`research.targets[]`；L15 node.`research.targets[]`；L19 disease.`research.targets[]`；L22 journey.`steps[].id`

清单：
- [ ] 至少被一个分型或药物引用，否则是孤点
- [ ] cls 选一个靶点类别

### 药物（`drug`）

它要指出去的线：L04 `inds[].dis`→disease|catalog（建议，≥1）；L05 `inds[].sub`→subtype（可选）；L06 `targets[]`→target（建议，≥1）；L07 `techs[]`→node（建议，≥1）；L08 `cos[].c`→company（可选）；L09 `research.studyIds[]`→study（可选）；L10 `research.journeyId`→journey（可选）；L11 `research.nodeIds[]`→node（可选）；L12 `research.targets[]`→target（可选）

别人指向它的线：L25 indication.`drug`；L28 indication.`partners[]`；L30 deal.`drug`；L34 trial.`drug`；L35 trial.`partners[]`；L41 regimen.`drugs[]`；L45 pipe.`drug`；L51 asset.`drug`

清单：
- [ ] inds ≥ 1（否则停在药物层后排“待补”带）
- [ ] targets ≥ 1（否则从分型/疾病兜底连线）
- [ ] techs ≥ 1，最好覆盖发现到制造各层
- [ ] cos 写明公司与角色
- [ ] 同名药物先查重（可能是另一家公司追踪的同一资产）

### 适应证（药物 × 疾病 × 治疗线 × 地区）（`indication`）

它要指出去的线：L25 `drug`→drug（必需，≥1）；L26 `dis`→disease|catalog（必需，≥1）；L27 `sub`→subtype（可选）；L28 `partners[]`→drug（可选）；L29 `trial`→study（可选）

清单：
- [ ] 用 import-ind 导入，不要手写
- [ ] drug / dis / setting 必填；sub 必须属于 dis
- [ ] us / cn 至少一个有 status
- [ ] 每条至少一个来源链接（否则 conf=C）
- [ ] 导入后自动 sync：药物的 inds 与 phase 跟着更新

### 权益交易（授权、合作、收购）（`deal`）

它要指出去的线：L30 `drug`→drug（必需，≥1）；L31 `licensor`→company（必需，≥1）；L32 `licensee`→company（必需，≥1）；L33 `dis`→disease|catalog（可选）

清单：
- [ ] 用 import-deals 导入
- [ ] 出让方、受让方都要是已有公司（没有就 --create-companies）
- [ ] 地区、权益至少各一项
- [ ] 每条至少一个来源链接

### 临床试验结果（`trial`）

它要指出去的线：L34 `drug`→drug（必需，≥1）；L35 `partners[]`→drug（可选）；L36 `dis`→disease|catalog（必需，≥1）；L37 `sub`→subtype（可选）；L38 `study`→study（可选）；L42 `arm_rx`→regimen（可选）；L43 `ctrl_rx`→regimen（可选）

清单：
- [ ] 用 import-trials 导入（一行一个终点）
- [ ] 疾病、治疗线必填，才能做同类比较
- [ ] 主要终点标 primary=yes；HR 写风险比，arm/control 写两组数值和单位
- [ ] 每条至少一个来源链接

### 临床战场（同一群病人）（`arena`）

它要指出去的线：L39 `dis`→disease|catalog（必需，≥1）；L40 `sub`→subtype（可选）

清单：
- [ ] id 只用小写字母、数字、下划线
- [ ] axes 1–2 个维度，值按显示顺序
- [ ] 这块战场上的试验用 tag-trials 标上 cells / arm_rx / ctrl_rx

### 治疗方案（试验组 / 对照组归类）（`regimen`）

它要指出去的线：L41 `drugs[]`→drug（可选）

别人指向它的线：L42 trial.`arm_rx`；L43 trial.`ctrl_rx`

清单：
- [ ] drugs 指向已有药物；化疗等非药物部分写在 backbone
- [ ] 被试验的 arm_rx 或 ctrl_rx 引用

### 管线资产（名录：一个药一个 id，带全部别名）（`asset`）

它要指出去的线：L50 `co`→company（必需，≥1）；L51 `drug`→drug（可选）

别人指向它的线：L49 pipe.`aid`；L53 pipechange.`aid`

清单：
- [ ] 由 pipeline-build 自动生成，不要手写；别名判断不对就加 ruling

### 管线裁定（人工确认过的判断，优先于自动规则）（`ruling`）

它要指出去的线：L52 `co`→company（必需，≥1）

清单：
- [ ] 用 add ruling 写；type 见字段说明；写明依据（note）和确认人（by）
- [ ] 加完跑 pipeline-build 生效

### 公司管线条目（资产 × 适应证，带阶段时间线）（`pipe`）

它要指出去的线：L44 `co`→company（必需，≥1）；L45 `drug`→drug（可选）；L49 `aid`→asset（必需，≥1）；L46 `dis`→disease|catalog（可选）

别人指向它的线：L48 pipechange.`pipe`

清单：
- [ ] 由 pipeline-build 从 research/pipeline 的原始记录整体重算，不要手写
- [ ] 新的原始记录：采集程序自动写，或对话里告知的用 pipeline-record 写

### 管线变化（按文件日期）（`pipechange`）

它要指出去的线：L53 `aid`→asset（可选）；L47 `co`→company（必需，≥1）；L48 `pipe`→pipe（可选）

清单：
- [ ] 由 pipeline-build 自动生成，不要手写

### 技术 · 方法 · 证据节点（`node`）

它要指出去的线：L13 `pre[]`→node（可选）；L14 `research.studyIds[]`→study（可选）；L15 `research.targets[]`→target（可选）

别人指向它的线：L03 subtype.`techs[]`；L07 drug.`techs[]`；L11 drug.`research.nodeIds[]`；L13 node.`pre[]`；L16 disease.`techs[]`；L20 disease.`research.nodeIds[]`；L22 journey.`steps[].id`；L23 synergy.`a`；L24 synergy.`b`

清单：
- [ ] stage + mod 决定位置
- [ ] pre 指向更早的节点，年份不晚于本节点，不要指向更下层（会画成向上的线）
- [ ] 至少被一个药物 / 疾病 / 分型引用，或有前置/后续，否则是孤点
- [ ] dom / sub / imp / year / desc 必填
- [ ] pillar（+ subDir）：要进药城统一空间就必须填

### 研发路线（`journey`）

它要指出去的线：L22 `steps[].id`→node|target（必需，≥1）

别人指向它的线：L10 drug.`research.journeyId`；L17 disease.`journeys[]`

清单：
- [ ] steps 按时间排；k=t 的 id 必须是节点，k=g 必须是靶点
- [ ] 在相关疾病的 journeys 里登记

### 临床研究（`study`）

别人指向它的线：L09 drug.`research.studyIds[]`；L14 node.`research.studyIds[]`；L18 disease.`research.studyIds[]`；L29 indication.`trial`；L38 trial.`study`

清单：
- [ ] sources 至少一条带日期的原始来源
- [ ] 被某个药物或节点的 research.studyIds 引用，否则不会出现

### 公司（药物的属性）（`company`）

别人指向它的线：L08 drug.`cos[].c`；L31 deal.`licensor`；L32 deal.`licensee`；L44 pipe.`co`；L50 asset.`co`；L52 ruling.`co`；L47 pipechange.`co`

清单：
- [ ] 被某个药物的 cos 引用

### 技术耦合（`synergy`）

它要指出去的线：L23 `a`→node（必需，≥1）；L24 `b`→node（必需，≥1）

清单：
- [ ] a、b 都是已有节点

## 四、位置是怎么来的（为什么不能手放坐标）

| 层 | 放什么 | 横向 x | 纵深 z |
|---|---|---|---|
| L0 疾病 | 深度疾病 + 疾病目录 | 治疗领域的列 | 同一列里均分 |
| L1 分型 | 分型 | 围绕所属疾病一圈 | 同左 |
| L2 靶点 | 靶点 | 引用它的分型 + 用它的药物的首个适应证，取平均 | 同左 |
| L3 药物 | 药物 | 靶点的平均；没有靶点取首个适应证；都没有 → 后排“待补”带 | 同左 |
| L4–L8 | 技术 · 方法 · 证据节点 | 模态扇区（按节点数分配宽度） | 阶段分带，带内按年份 |

之后只做同层碰撞松弛；抖动来自 id 的哈希。所以：**加一个点只会挤动它附近的点**，其余位置每次构建完全一样。参数在 `config/layout.json`；`python3 pyr.py layout --explain <类型:id>` 说明某个点为什么在那里。
