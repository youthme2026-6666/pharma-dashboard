<!-- 本文件由 python3 pyr.py docs 生成，不要手改；改 pyramid/schema.py 后重新生成 -->


# 检查编号与发布门槛

`python3 pyr.py check` 列出全部；`--code C031 --all` 看某一类；`--target artifact` 按发布门槛判断。

| 编号 | 级别 | 含义 |
|---|---|---|
| C001 | error | 必填字段缺失或为空 |
| C002 | error | 字段类型不对 |
| C003 | error | 取值不在 taxonomy.json 的允许范围内 |
| C004 | error | id 格式不合法 |
| C005 | error | id 重复 |
| C006 | error | 分型的 key 不等于 "<疾病id>:<id>" |
| C007 | error | 同一个 id 同时出现在疾病和疾病目录里（适应证会连错） |
| C010 | error | 引用指向不存在的实体（悬空连线） |
| C011 | error | 药物适应证的分型不属于同一条适应证里的疾病 |
| C012 | error | 必需连线不足（如分型没有疾病、路线没有步骤） |
| C020 | error | 前置关系成环 |
| C021 | warn | 前置节点年份晚于后续节点 |
| C022 | warn | 前置节点在更下层，连线会向上画 |
| C030 | warn | 深度疾病未达到 6 项完整度检查 |
| C031 | warn | 药物没有适应证，接不到上层（停在“待补”带） |
| C032 | info | 药物没有靶点，从分型/疾病兜底连线 |
| C033 | warn | 靶点没有被任何分型或药物引用（孤点） |
| C034 | warn | 节点没有任何连线（孤点） |
| C035 | warn | 同名药物出现在多个 id 上（可能重复） |
| C036 | warn | 疾病目录没有任何药物（顶层孤点） |
| C037 | warn | 研究没有被任何药物或节点引用 |
| C038 | warn | 推荐连线不足（见 LINK_RULES 的 need=warn 规则） |
| C040 | warn | 布局后仍有明显重叠的点 |
| C050 | error | 下游正在使用的 id 不见了（契约） |
| C051 | warn | 新增节点缺少 pillar，药城统一空间不知道放在哪条赛道 |
| C052 | warn | 节点的 subDir 不属于它的 pillar |
| C060 | warn | 适应证还没同步到药物的 inds / phase（运行 python3 pyr.py sync） |
| C061 | error | 适应证的分型不属于它的疾病 |
| C062 | error | 适应证的地区状态或日期写法不对 |
| C063 | warn | 适应证标为 A/B 却没有来源链接 |
| C064 | warn | 重复的适应证（药物、疾病、分型、治疗线、联用、人群都相同） |
| C065 | warn | 适应证在美国和中国都没有状态 |
| C066 | info | 适应证未核实（conf=C） |
| C067 | warn | 适应证标为 A（已核对官方来源），来源里却没有官方网站 |
| C070 | error | 权益交易的出让方与受让方是同一家公司 |
| C071 | error | 权益交易的地区或权益写法不对 |
| C072 | error | 试验终点的数值不合理（HR 不在 0–5 之间，或置信区间与 HR 不一致） |
| C073 | warn | 交易或试验标为 A/B 却没有来源链接 |
| C074 | info | 试验还没有结构化结果（结果待补） |
| C075 | error | 临床战场的写法不对（id、切分维度或分型） |
| C076 | error | 试验的 cells / region / expect 写法不对，或写了 cells 却不在任何战场上 |
| C077 | warn | 战场上的试验还没标注覆盖格子或方案归类（cells / arm_rx / ctrl_rx） |
| C079 | error | 治疗方案的类别（cls）不认识 |
| C078 | warn | 战场上进行中的试验既没有预计读出时间（expect），也没有说明（expect_note） |

深度疾病的 6 项完整度（C030）：现状与缺口 / 缺口数字有出处 / 分型与靶点 / 药物层 / 技术链 ≥ 5 项 / 药物路线。

## 发布目标

| 目标 | 产物 | 拦下级别 | 欠账不许变多 | 新增按新标准 | 下游契约 | 删除需确认 | 其它 |
|---|---|---|---|---|---|---|---|
| `local` | 本地离线页面（dist/disease_pyramid.html，双击即开） | error |  |  | — |  |  |
| `artifact` | 发布为在线页面（dist/disease_pyramid_artifact.html → index.html，dist/clinical_artifact.html → clinical.html） | error | ✓ | ✓ | v5_space_box, v7_unified_space | ✓ | ≤15 MB |
| `v7-feed` | 导出给药城统一空间（dist/pharma_feed.json） | error | ✓ | ✓ | v7_unified_space | ✓ | 新节点必须有 pillar |
| `v5-embed` | 嵌回药城·空间盒子 v5（替换内嵌金字塔） | error | ✓ | ✓ | v5_space_box | ✓ |  |

**欠账（棘轮）**计入的编号：C021, C022, C030, C031, C033, C034, C035, C036, C037, C038, C040, C060, C063, C064, C065。基线在 `config/baseline.json`，每次发布成功后自动收紧到当前数量。

**新增实体的新标准**：不许出现 C031, C033, C034, C036, C038, C035, C060, C063, C064, C065；新增的深度疾病至少 5/6。
