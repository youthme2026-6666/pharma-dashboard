<!-- 本文件由 python3 pyr.py docs 生成，不要手改；改 pyramid/schema.py 后重新生成 -->


# 数据模型

数据全部在 `data/*.json`，一类实体一个文件。字段顺序、缩进由 `pyr.py fmt` 统一，diff 里只会看到真实改动。类型写法：`enum:<名>` 取值见 `data/taxonomy.json`；`ref:` / `refs:` 是连线（见 LINK_RULES.md）。

## 疾病（深度建模） · `disease`

文件 `data/diseases.json` · 主键 `id` · 层 L0 · 现有 20 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ | 唯一 id，小写英文、数字、下划线 |
| `name` | str | ✓ | 中文名 |
| `en` | str |  | 英文名 |
| `area` | enum:areas | ✓ | 治疗领域，决定在顶层的列 |
| `gap` | enum:gaps | ✓ | 未满足需求的类型：reach / evidence / unknown / controlled |
| `gapStage` | enum:stages | ✓ | 缺口卡在 16 个阶段中的哪一段 |
| `status` | str | ✓ | 现在能做到什么 |
| `gapText` | str | ✓ | 缺口在哪里 |
| `src` | list |  | 缺口数字的出处（文字或链接） |
| `techs` | refs:node |  | 核心技术链（≥5 项才算完整） |
| `journeys` | refs:journey |  | 代表性研发路线 |
| `research` | obj |  | 疾病研发图谱：kind/summary/question/evidence/gap/feedback/studyIds/targets/nodeIds… |
| `cp` | obj |  | 语料提及：n 总数、n1 近一年、top 最新几条 |

## 疾病目录（轻量） · `catalog`

文件 `data/catalog.json` · 主键 `id` · 层 L0 · 现有 74 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ |  |
| `name` | str | ✓ |  |
| `area` | enum:areas | ✓ |  |
| `cp` | obj |  |  |

## 疾病组 · `group`

文件 `data/groups.json` · 主键 `id` · 层 不上金字塔（面板里出现） · 现有 19 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ |  |
| `name` | str | ✓ |  |
| `area` | enum:areas | ✓ |  |
| `members` | refs:disease|catalog | ✓ | 组内疾病 |

## 分型 · `subtype`

文件 `data/subtypes.json` · 主键 `key` · 层 L1 · 现有 35 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `key` | str | ✓ | 必须等于 "<疾病id>:<id>" |
| `dis` | ref:disease | ✓ | 所属疾病 |
| `id` | str | ✓ | 疾病内的短 id |
| `name` | str | ✓ |  |
| `target` | str |  | 分型的分子定义（文字） |
| `w` | any |  | 西方人群占比 %，未核实填 null |
| `a` | any |  | 东亚人群占比 %，未核实填 null |
| `note` | str |  |  |
| `targets` | refs:target |  | 对应靶点 |
| `techs` | refs:node |  | 这一分型用到的技术与证据节点 |

## 靶点 · `target`

文件 `data/targets.json` · 主键 `id` · 层 L2 · 现有 65 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ |  |
| `sym` | str | ✓ | 基因符号 |
| `name` | str | ✓ |  |
| `cls` | enum:tclasses | ✓ | 靶点类别 |
| `desc` | str |  |  |
| `year` | any |  |  |
| `cp` | obj |  |  |

## 药物 · `drug`

文件 `data/drugs.json` · 主键 `id` · 层 L3 · 现有 608 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ | 追踪资产用 a_<公司>_<资产>，人工整理用通用名 |
| `name` | str | ✓ |  |
| `en` | str |  |  |
| `mod` | enum:mods | ✓ | 药物形态 |
| `year` | any |  | 首次获批年（未上市可空） |
| `region` | str |  |  |
| `phase` | enum:phases | ✓ | 最高阶段 |
| `inds` | list |  | 适应证 [{dis, sub, year, region, text}]，dis 指向疾病或疾病目录 |
| `targets` | refs:target |  | 作用靶点 |
| `techs` | refs:node |  | 依赖的技术、方法与证据节点 |
| `cos` | list |  | 公司 [{c, role}] |
| `src` | str |  | curated / track / study-linked; … |
| `asset` | str |  | 空间盒子里的资产 id（a_ 前缀之后的部分） |
| `indText` | str |  |  |
| `target` | str |  | 靶点文字（未结构化时） |
| `note` | str |  |  |
| `ev` | obj |  | 证据报道 {date, source, title, url} |
| `label` | str |  |  |
| `research` | obj |  | 药物证据：kind/summary/studyIds/assetReview/journeyId… |

## 适应证（药物 × 疾病 × 治疗线 × 地区） · `indication`

文件 `data/indications.json` · 主键 `id` · 层 不上金字塔（面板里出现） · 现有 367 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ | 由 import-ind 自动生成：<药物>.<疾病或分型>.<治疗线>[.<序号>] |
| `drug` | ref:drug | ✓ | 药物 |
| `dis` | ref:disease|catalog | ✓ | 疾病（深度疾病或疾病目录） |
| `sub` | ref:subtype |  | 细到分型 / 生物标志物；必须属于 dis |
| `setting` | enum:settings | ✓ | 治疗线或场景：新辅助 / 围手术期 / 辅助 / 巩固 / 一线 / 维持 / 二线 / 三线 / 治疗 / 风险降低 … |
| `population` | str |  | 人群限定，如 PD-L1 TPS≥50%、≥12 岁、伴肥胖 |
| `partners` | refs:drug |  | 联合用药（已有药物） |
| `partnersText` | str |  | 联合用药的文字部分，如“含铂化疗” |
| `us` | obj |  | 美国：{status, date, note}；status 取 regstatus，date 写 YYYY / YYYY-MM / YYYY-MM-DD |
| `cn` | obj |  | 中国：{status, date, note} |
| `trial` | ref:study |  | 关键试验（已有研究记录时） |
| `trialName` | str |  | 关键试验名称，如 FLAURA2 |
| `nct` | str |  | NCT 号 |
| `sources` | list |  | 来源 [{url, title, date}]；没有来源时 conf 只能是 C |
| `conf` | enum:conf | ✓ | A 已核对官方来源 / B 有来源未逐条核对 / C 未核实 |
| `by` | str |  | 谁调研的：claude-web / gpt-6.1-sol / 人名 |
| `checked` | str |  | 最近一次核对日期 |
| `note` | str |  |  |

## 权益交易（授权、合作、收购） · `deal`

文件 `data/deals.json` · 主键 `id` · 层 不上金字塔（面板里出现） · 现有 19 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ | 由 import-deals 自动生成 |
| `drug` | ref:drug | ✓ | 涉及的药物 |
| `licensor` | ref:company | ✓ | 权益出让方（通常是原研） |
| `licensee` | ref:company | ✓ | 权益受让方 / 合作方 |
| `type` | enum:dealtypes | ✓ | 授权许可 / 共同开发 / 共同商业化 / 收购 / 选择权 / 推广 / 特许权使用费交易 |
| `territory` | list | ✓ | 受让方拿到的地区：global / exCN / US / EU / JP / CN / mainland / KR / row |
| `rights` | list | ✓ | 受让方拿到的权益：dev 研发 / mfg 生产 / comm 商业化 |
| `date` | str |  | 签约日期 YYYY / YYYY-MM / YYYY-MM-DD |
| `status` | enum:dealstatus | ✓ | 有效 / 待完成 / 已终止 |
| `upfront` | num |  | 首付款（百万，币种见 currency） |
| `milestones` | num |  | 里程碑总额上限（百万） |
| `currency` | str |  | USD / CNY / EUR … |
| `royalty` | str |  | 销售分成，例如“两位数梯度”“净销售额 10%–15%” |
| `equity` | str |  | 股权投资 |
| `dis` | ref:disease|catalog |  | 只限某个疾病时填 |
| `sources` | list |  | 来源 [{url}] |
| `conf` | enum:conf | ✓ | A / B / C |
| `by` | str |  |  |
| `checked` | str |  |  |
| `note` | str |  |  |

## 临床试验结果 · `trial`

文件 `data/trials.json` · 主键 `id` · 层 不上金字塔（面板里出现） · 现有 301 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ | 由 import-trials 自动生成 |
| `name` | str | ✓ | 试验名，如 FLAURA |
| `nct` | str |  | NCT 号 |
| `drug` | ref:drug | ✓ | 试验药 |
| `partners` | refs:drug |  | 联合用药（已有药物） |
| `comparator` | str |  | 对照组，如“吉非替尼或厄洛替尼” |
| `dis` | ref:disease|catalog | ✓ | 疾病 |
| `sub` | ref:subtype |  | 分型 |
| `setting` | enum:settings | ✓ | 治疗线 |
| `phase` | enum:trialphase | ✓ | III 期 / II 期 … |
| `population` | str |  | 人群，如“非鳞 NSCLC，PD-L1 不限” |
| `design` | str |  | 设计，如“随机双盲” |
| `n` | int |  | 入组人数 |
| `status` | enum:trialstatus | ✓ | 达到 / 部分达到 / 未达到主要终点 / 进行中 / 提前终止 |
| `readout` | str |  | 主要结果公布日期 |
| `endpoints` | list |  | [{name, primary, arm, arm_nr, control, diff, unit, date, hr, ci_lo, ci_hi, p, note}]（arm_nr = 试验组中位未达到；diff = 只公布了中位数之差时填差值；date = 这个终点的公布日期，晚于首次读出时填）；name 用 PFS / OS / ORR / pCR / EFS / DFS / DoR / HbA1c / 体重 … |
| `study` | ref:study |  | 对应的研究记录（有详细文字时） |
| `arm_rx` | ref:regimen |  | 试验组方案（归类）；临床竞争页用它画证据网络 |
| `ctrl_rx` | ref:regimen |  | 对照组方案（归类）；两项试验的 ctrl_rx 相同 = 同一对照，可以并排看 |
| `cells` | obj |  | 覆盖的病人格子 {轴id: [值id…]}，轴和值见所在战场（arena）；某轴不写 = 该轴全部覆盖。按入组条件填，不按亚组分析填 |
| `extra` | str |  | 格子之外的额外入组限定，如“MET 过表达”“仅中国患者”以外的特殊条件；页面上提示“另有限定” |
| `region` | str |  | 入组地区：global（全球多中心） / cn（中国） / asia（亚洲） / us（美国） / eu（欧洲） / jp（日本） |
| `expect` | str |  | 进行中试验的预计读出：YYYY-MM / YYYY-Q1…Q4 / YYYY-H1、H2 / YYYY，“>YYYY”表示该年之后；是估计，来源写进 sources |
| `expect_note` | str |  | 预计读出的口径，如“ClinicalTrials.gov 预计主要完成日期”“申办方指引：H1 2027”；没有公布时写明“未公布” |
| `sources` | list |  |  |
| `conf` | enum:conf | ✓ | A / B / C |
| `by` | str |  |  |
| `checked` | str |  |  |
| `note` | str |  |  |

## 临床战场（同一群病人） · `arena`

文件 `data/arenas.json` · 主键 `id` · 层 不上金字塔（面板里出现） · 现有 3 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ | 只用小写字母、数字、下划线，如 nsclc_io_l1；也是临床竞争页地址里的名字 |
| `name` | str | ✓ | 如“无驱动基因 NSCLC · 一线” |
| `en` | str |  |  |
| `dis` | ref:disease|catalog | ✓ | 疾病 |
| `sub` | ref:subtype |  | 分型；不填 = 不分分型 |
| `setting` | enum:settings | ✓ | 治疗线；疾病 + 分型 + 治疗线相同的试验都站在这块战场上 |
| `axes` | list | ✓ | 1–2 个切分维度 [{id, name, values:[{id, name}]}]，按入组条件切（如组织学 × PD-L1）；id 只用小写字母和数字 |
| `note` | str |  | 口径说明，页面上显示 |
| `order` | int |  | 列表顺序 |

## 治疗方案（试验组 / 对照组归类） · `regimen`

文件 `data/regimens.json` · 主键 `id` · 层 不上金字塔（面板里出现） · 现有 56 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ | 如 rx_pembro_chemo |
| `name` | str | ✓ | 如“帕博利珠单抗 + 含铂化疗” |
| `drugs` | refs:drug |  | 方案里的已有药物 |
| `backbone` | str |  | 不是药物实体的部分，如“含铂化疗” |
| `cls` | str |  | 方案类别（决定颜色）：tki（小分子靶向） / mab（单抗） / bsab（双抗） / adc（含 ADC） / chemo（化疗）；按方案里最新的那类药归 |
| `note` | str |  | 归类口径，如“吉非替尼或厄洛替尼都归入一代 EGFR TKI” |

## 管线资产（名录：一个药一个 id，带全部别名） · `asset`

文件 `data/assets.json` · 主键 `id` · 层 不上金字塔（面板里出现） · 现有 618 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ | 由 pipeline-build 生成：<公司>.<金字塔药物 id 或规范名> |
| `co` | ref:company | ✓ | 公布这个资产管线的公司 |
| `name` | str | ✓ | 显示名：优先通用名，其次商品名、代码 |
| `names` | any |  | 全部别名 [[名字, 类型]]；类型 inn 通用名 / code 代码 / brand 商品名 / other |
| `drug` | ref:drug |  | 对到的金字塔药物 |
| `mech` | str |  | 作用机制（原文） |
| `mod` | enum:mods |  | 药物形态 |
| `areaId` | enum:areas |  | 主要治疗领域 |
| `partner` | str |  | 合作方 / 授权来源（原文） |
| `first` | str |  | 首次出现的文件日期 |
| `last` | str |  | 最近一次出现的文件日期 |
| `n` | any |  | 条目数（资产 × 适应证） |

## 管线裁定（人工确认过的判断，优先于自动规则） · `ruling`

文件 `data/rulings.json` · 主键 `id` · 层 不上金字塔（面板里出现） · 现有 0 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ | <公司>.<序号> |
| `co` | ref:company | ✓ |  |
| `type` | str | ✓ | same-asset 是同一个资产 / different-asset 不是同一个 / same-indication 是同一个适应证 / different-indication 不是同一个 / ignore-row 忽略含这段原文的行 |
| `a` | str | ✓ | 名字、适应证原文或原文片段 |
| `b` | str |  | 另一个名字或适应证；same-indication 时可写 资产名|适应证 |
| `asset` | str |  | same-indication / different-indication 时：在哪个资产下 |
| `by` | str |  | 谁确认的 |
| `date` | str |  |  |
| `note` | str |  | 依据 |

## 公司管线条目（资产 × 适应证，带阶段时间线） · `pipe`

文件 `data/pipeline.json` · 主键 `id` · 层 不上金字塔（面板里出现） · 现有 1106 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ | 由 pipeline-build 生成：<资产 id>.<适应证规范键> |
| `co` | ref:company | ✓ | 公布这条管线的公司 |
| `aid` | ref:asset | ✓ | 资产 |
| `asset` | str | ✓ | 资产显示名 |
| `drug` | ref:drug |  | 对到的金字塔药物（同资产） |
| `ind` | str | ✓ | 适应证（最近一次的原文写法） |
| `ikey` | str |  | 适应证规范键：疾病 + 治疗线 / 场景 / 标志物 / 人群 |
| `dis` | ref:disease|catalog |  | 对到的疾病 |
| `phase` | enum:phases | ✓ | 当前阶段（最近一次出现时的阶段；原文“2/3 期”取较低的） |
| `status` | str |  | active 在研 / approved 已上市 / unlisted 未再列出（覆盖它的后续清单里没有了，但没说终止） / stopped 已终止 |
| `first` | str |  | 首次出现的文件日期 |
| `last` | str |  | 最近一次出现的文件日期 |
| `since` | str |  | 进入当前阶段（或状态）的日期 |
| `hist` | any |  | 阶段时间线 [[日期, 阶段, 来源系列]] |
| `regions` | any |  | 出现过的地区 |
| `combos` | any |  | 组合用药（原文） |
| `trials` | any |  | 试验名 |
| `mech` | str |  |  |
| `mod` | enum:mods |  |  |
| `areaId` | enum:areas |  | 归到金字塔的治疗领域 |
| `partner` | str |  |  |
| `src` | obj |  | 最近一次出现的来源 {url, title, date, kind} |
| `conf` | enum:conf | ✓ | A 公司官方披露 / B 其他有来源 / C 未核实 |
| `series` | str |  | 最近一次出现的来源系列 |
| `note` | str |  |  |

## 管线变化（按文件日期） · `pipechange`

文件 `data/pipechanges.json` · 主键 `id` · 层 不上金字塔（面板里出现） · 现有 1582 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ | 由 pipeline-build 生成：<公司>.<日期>.<序号> |
| `co` | ref:company | ✓ |  |
| `as_of` | str | ✓ | 文件日期 |
| `pipe` | ref:pipe |  | 对应的管线条目 |
| `aid` | ref:asset |  | 对应的资产 |
| `asset` | str |  |  |
| `ind` | str |  |  |
| `kind` | str | ✓ | new 新进入 / up 阶段推进 / down 阶段退回 / unlisted 未再列出 / stopped 终止 / back 重新出现 / event 研发事件 |
| `from` | str |  | 原阶段 |
| `to` | str |  | 新阶段 |
| `event` | str |  | kind=event 时：approval 获批 / filing 递交上市申请 / readout+ 读出达标 / readout- 读出未达标 / start 启动试验 / stop 终止 / other |
| `region` | str |  | 地区 |
| `series` | str |  | 来源系列 |
| `src` | str |  | 来源链接 |
| `note` | str |  |  |
| `quote` | str |  | 原文引用 |

## 技术 · 方法 · 证据节点 · `node`

文件 `data/nodes.json` · 主键 `id` · 层 L4–L8 · 现有 323 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ |  |
| `name` | str | ✓ |  |
| `en` | str |  |  |
| `stage` | enum:stages | ✓ | 所在阶段，决定落在哪一层、哪一带 |
| `mod` | enum:mods | ✓ | 模态，决定横向位置 |
| `kind` | str | ✓ | 方法 / 平台 / 法规 / 临床研究 … |
| `year` | int | ✓ | 出现年份，控制年代动画 |
| `approx` | bool |  | 年份是否为约数 |
| `imp` | int | ✓ | 重要度 1（最高）–4 |
| `pre` | refs:node |  | 前置节点（不得成环） |
| `desc` | str | ✓ | 一句话说明 |
| `dom` | enum:domains | ✓ | 领域 |
| `sub` | enum:subs | ✓ | 子领域 |
| `pillar` | enum:pillars |  | 技术方向（药城统一空间的赛道）；导出 v7-feed 时必填 |
| `subDir` | enum:subdirs |  | 赛道下的子方向，必须属于所填的 pillar |
| `dims` | any |  | 五维能力画像 [0–100]×5 |
| `evo` | obj |  | {era, solved, limit} |
| `sc` | any |  | 供应链归属（闭环视图用） |
| `micro` | any |  | 微观组件 |
| `research` | obj |  | 证据节点：kind/summary/question/evidence/gap/studyIds/targets… |
| `isFuture` | bool |  | 未来趋势 |
| `oldName` | str |  |  |
| `cp` | obj |  |  |

## 研发路线 · `journey`

文件 `data/journeys.json` · 主键 `id` · 层 不上金字塔（面板里出现） · 现有 11 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ |  |
| `name` | str | ✓ |  |
| `en` | str |  |  |
| `mod` | enum:mods | ✓ |  |
| `year` | any |  |  |
| `tagline` | str |  |  |
| `theme` | bool |  | 主题路线 |
| `steps` | list | ✓ | [{k: t（节点）| g（靶点）, id, cap}]，按时间顺序 |

## 临床研究 · `study`

文件 `data/studies.json` · 主键 `id` · 层 不上金字塔（面板里出现） · 现有 17 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ |  |
| `name` | str | ✓ |  |
| `nct` | str |  |  |
| `registry` | str |  |  |
| `population` | str |  |  |
| `design` | str |  |  |
| `arms` | str |  |  |
| `endpoint` | str |  |  |
| `results` | list |  | [{metric, value, date}] |
| `sources` | list | ✓ | [{label, url, date}]，至少一条 |
| `date` | str |  |  |
| `tables` | list |  | 展示用表格 [{title, columns:[{key,label}], rows, note}] |

## 公司（药物的属性） · `company`

文件 `data/companies.json` · 主键 `id` · 层 不上金字塔（面板里出现） · 现有 95 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | str | ✓ |  |
| `name` | str | ✓ |  |
| `en` | str |  |  |
| `region` | str |  |  |
| `roleType` | str |  |  |
| `tracked` | any |  |  |

## 技术耦合 · `synergy`

文件 `data/synergy.json` · 主键 `a + b` · 层 不上金字塔（面板里出现） · 现有 27 条

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `a` | ref:node | ✓ |  |
| `b` | ref:node | ✓ |  |
| `label` | str | ✓ |  |

## 取值表（data/taxonomy.json）

- **areas**：`onc` 肿瘤、`meta` 代谢、`cv` 心血管、`neuro` 神经、`rare` 罕见病与血液、`inf` 感染、`imm` 免疫与呼吸、`other` 眼、肾与其他
- **gaps**：`reach` 有好疗法，没到患者、`evidence` 疗法可以覆盖更多人、`unknown` 机制或靶点不足、`controlled` 已基本可控
- **stages**：`dis` 疾病、`tgt` 靶点发现、`hit` 苗头发现、`lead` 先导优化、`pre` 临床前、`ec` 早期临床、`piv` 关键临床、`reg` 注册审评、`cmc` 工艺开发、`ds` 原料药/原液、`dp` 制剂灌装、`qa` 质量放行、`dist` 流通冷链、`dx` 诊断筛查、`acc` 支付可及、`pt` 患者与上市后
- **mods**：`uni` 通用平台、`sm` 小分子、`pep` 多肽、`ab` 抗体与蛋白、`adc` ADC 偶联药、`na` 寡核苷酸、`mrna` mRNA、`gene` 基因治疗、`cell` 细胞治疗、`rad` 放射性药物
- **phases**：`preclin` 临床前、`p1` I 期、`p2` II 期、`p3` III 期、`filed` 申报中、`approved` 已上市、`out` 已授出、`stopped` 已终止
- **domains**：`tech` 技术、`method` 临床开发方法、`policy` 法规与政策、`industry` 产业与供应链、`science` 科学基础
- **tclasses**：`kinase` 激酶、`gtpase` 信号蛋白、`checkpoint` 免疫检查点、`gpcr` GPCR、`nr` 核受体、`receptor` 其他受体、`enzyme` 酶、`transport` 转运体与离子通道、`surface` 细胞表面抗原、`secreted` 分泌蛋白与脂蛋白、`coag` 凝血因子、`struct` 结构与聚集蛋白、`rna` 基因与 RNA、`viral` 病毒蛋白与疫苗抗原、`inflam` 炎症信号、`dna` 核酸、`neo` 个体化新抗原
- **subs**：`tool`、`struct`、`disc`、`mod`、`pre`、`bio`、`chem`、`form`、`qc`、`dx`、`data`、`design`、`evid`、`clin`、`law`、`review`、`std`、`pay`、`safety`、`org`、`supply`、`logi`、`care`、`found`

## 其它文件

- `data/meta.json`：标题、语料信息、数据版本（release 时写入）。
- `data/aliases.json`：`ids` 改名/合并后的旧 id → 新 id（页面的旧链接和下游都靠它）；`nameHistory` 改名记录。
