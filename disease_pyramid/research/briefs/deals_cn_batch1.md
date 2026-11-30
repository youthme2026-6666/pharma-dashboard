# 调研任务书：中国创新药企（第一批） · 药物权益

> 生成于 2026-11-29，由 `python3 pyr.py brief-deals` 生成。交给调研者（人或模型），结果用 `python3 pyr.py import-deals 结果.csv --by <调研者>` 导入。

## 要做什么
列出下面这些公司的药物上**所有对外或引进的权益交易**：授权许可（含对外授权、引进）、共同开发、共同商业化、收购、选择权、推广经销、特许权使用费交易。
重点是两类权益：**研发权益**（谁负责、谁拥有哪些地区的开发权）与**商业化权益**（哪些地区由谁卖、怎么分成）。终止的交易也要写（状态写 terminated）。

## 输出格式（CSV，第一行表头）
| 列 | 写法 |
|---|---|
| drug | 下方清单里的药物 id（没有的写通用名，并在 drug_name 写中文名） |
| licensor | 权益出让方（通常是原研），写下方公司 id 或公司英文名 |
| licensee | 权益受让方 / 合作方 |
| type | license（授权许可） / codev（共同开发） / cocomm（共同商业化） / acquire（收购） / option（选择权） / promote（推广 / 经销） / royalty（特许权使用费交易） |
| territory | 受让方拿到的地区，多个用分号：global（全球）; exCN（中国以外）; CA（加拿大）; exKR（全球（韩国除外））; exJP（全球（日本除外））; US（美国）; EU（欧洲）; JP（日本）; CN（中国（含港澳台））; mainland（中国大陆）; KR（韩国）; row（其他地区） |
| rights | 受让方拿到的权益，多个用分号：dev（研发）; mfg（生产）; comm（商业化） |
| date | 签约日期 YYYY-MM-DD |
| status | active / pending / terminated |
| upfront / milestones / currency | 首付款、里程碑总额（单位：百万），币种 USD / CNY / EUR |
| royalty | 销售分成的原文描述，如“两位数梯度分成” |
| disease | 只限某疾病时填疾病 id |
| sources | 来源链接（公司公告、交易所披露、SEC 8-K、新闻稿），多个用 ` | ` 隔开 |
| note | 不确定之处 |

规则：每行必须有来源；金额以公告为准，不要估算；同一药物在不同地区分别授权给不同公司时分成多行。

## 公司
- `hengrui` 恒瑞医药（Hengrui）
- `hutchmed` 和黄医药（HUTCHMED）
- `akeso` 康方生物（Akeso）
- `innovent` 信达生物（Innovent）
- `henlius` 复宏汉霖（Henlius）
- `cstone` 基石药业（CStone）
- `junshi` 君实生物（Junshi Biosciences）
- `zai` 再鼎医药（Zai Lab）

## 这些公司的药物
| id | 名称 | 英文 | 阶段 | 公司角色 |
|---|---|---|---|---|
| `savolitinib` | 赛沃替尼 | savolitinib | approved | hutchmed:原研、az:合作 |
| `ivonescimab` | 依沃西单抗 | ivonescimab | approved | akeso:原研 |
| `pyrotinib` | 吡咯替尼 | pyrotinib | approved | hengrui:原研 |
| `a_hengrui_shr_a1811` | 瑞康曲妥珠单抗 | SHR-A1811 | approved | hengrui:原研 |
| `a_hengrui_99ea3425` | 达尔西利 |  | approved | hengrui:原研 |
| `a_hengrui_f472b827` | 泽美妥司他 |  | approved | hengrui:原研 |
| `a_hengrui_hrs9531_kai_9531` | Ribupatide | HRS9531 / KAI-9531 | filed | hengrui:原研 |
| `a_hengrui_kai_7535` | HRS-7535 | KAI-7535 | filed | hengrui:原研 |
| `a_hutchmed_fruquintinib` | FRUZAQLA | fruquintinib | approved | hutchmed:原研 |
| `a_hutchmed_fruquintinib_2` | ELUNATE / 爱优特 | fruquintinib | approved | hutchmed:原研 |
| `a_hutchmed_surufatinib` | SULANDA / 苏泰达 | surufatinib | approved | hutchmed:原研 |
| `a_hutchmed_hmpl_523` | sovleplenib | HMPL-523 | filed | hutchmed:原研 |
| `a_hutchmed_hmpl_453` | fanregratinib | HMPL-453 | filed | hutchmed:原研 |
| `a_hutchmed_pi3k_pikk_her2_attc` | HMPL-A251 | PI3K/PIKK-HER2 ATTC | p1 | hutchmed:原研 |
| `a_hutchmed_pi3k_pikk_egfr_attc` | HMPL-A580 | PI3K/PIKK-EGFR ATTC | p1 | hutchmed:原研 |
| `a_akeso_cadonilimab_ak104` | 开坦尼 | cadonilimab / AK104 | approved | akeso:原研 |
| `a_akeso_penpulimab_ak105` | 安尼可 | penpulimab / AK105 | approved | akeso:原研 |
| `a_akeso_ebronucimab_ak102` | 伊喜宁 | ebronucimab / AK102 | approved | akeso:原研 |
| `a_akeso_ebdarokimab_ak101` | 爱达罗 | ebdarokimab / AK101 | approved | akeso:原研 |
| `a_akeso_trop2_nectin_4_bispecific_ad` | AK146D1 | TROP2/Nectin-4 bispecific ADC | p2 | akeso:原研 |
| `a_akeso_her3_adc` | AK138D1 | HER3 ADC | p2 | akeso:原研 |
| `a_akeso_il_4r_st2_bispecific_antibod` | AK139 | IL-4Rα/ST2 bispecific antibody | p2 | akeso:原研 |
| `a_akeso_ak111` | 古莫奇单抗 | AK111 | approved | akeso:原研 |
| `a_akeso_ak120` | 曼多奇单抗 | AK120 | filed | akeso:原研 |
| `a_akeso_ak117` | 莱法利单抗 | AK117 | p3 | akeso:原研 |
| `a_akeso_ak150` | AK150 | AK150 | p1 | akeso:原研 |
| `a_akeso_ak154` | AK154 | AK154 | p1 | akeso:原研 |
| `a_akeso_ak157d1` | AK157D1 | AK157D1 | p1 | akeso:原研 |
| `a_akeso_ak158d1` | AK158D1 | AK158D1 | p1 | akeso:原研 |
| `a_hutchmed_hmpl_306` | ranosidenib | HMPL-306 | p3 | hutchmed:原研 |
| `a_hutchmed_hmpl_760` | HMPL-760 | HMPL-760 | p3 | hutchmed:原研 |
| `a_hutchmed_hmpl_295` | HMPL-295 | HMPL-295 | p1 | hutchmed:原研 |
| `a_hutchmed_hmpl_653` | HMPL-653 | HMPL-653 | p1 | hutchmed:原研 |
| `a_hutchmed_hmpl_a83` | HMPL-A83 | HMPL-A83 | p1 | hutchmed:原研 |
| `a_hutchmed_hmpl_415` | HMPL-415 | HMPL-415 | p1 | hutchmed:原研 |
| `a_hutchmed_hmpl_506` | HMPL-506 | HMPL-506 | p1 | hutchmed:原研 |
| `a_hutchmed_hmpl_a830` | HMPL-A830 | HMPL-A830 | p1 | hutchmed:原研 |
| `mazdutide` | 玛仕度肽 | mazdutide | approved | lilly:原研、innovent:受让方 |
| `adebrelimab` | 阿得贝利单抗 | adebrelimab | approved | hengrui:原研 |
| `serplulimab` | 斯鲁利单抗 | serplulimab | approved | henlius:原研、fosun:受让方 |
| `fulzerasib` | 氟泽雷塞 | fulzerasib | approved | genfleet:原研、innovent:受让方 |
| `sugemalimab` | 舒格利单抗 | sugemalimab | approved | cstone:原研、pfizer:受让方 |
| `camrelizumab` | 卡瑞利珠单抗 | camrelizumab | approved | hengrui:原研 |
| `sintilimab` | 信迪利单抗 | sintilimab | approved | innovent:原研、lilly:合作 |
| `toripalimab` | 特瑞普利单抗 | toripalimab | approved | junshi:原研、coherus:受让方 |
| `limertinib` | 利厄替尼（奥壹新） | limertinib | approved | osaikang:原研、innovent:受让方 |
| `zipalertinib` | 齐帕勒替尼（CLN-081/TAS6417） | zipalertinib | filed | taiho:原研、cullinan:合作、zai:受让方 |
| `oral_ribupatide` | 口服瑞普泊肽 | oral ribupatide / HRS9531-T / KAI-9531-T | p3 | hengrui:原研 |

## 已有的交易（9 笔；请核对并补充）
- `mazdutide` lilly → innovent · license · CN · 2019-08
- `toripalimab` junshi → coherus · license · CA/US · 2021-02-01
- `sugemalimab` cstone → pfizer · license · mainland · 2020-09-30
- `fulzerasib` genfleet → innovent · license · CN · 2021-09-01
- `savolitinib` hutchmed → az · license · global · 2011-12
- `limertinib` osaikang → innovent · license · mainland · 2024-10-08
- `zipalertinib` cullinan → zai · license · CN · 2020-12-28
- `sintilimab` innovent → lilly · license · exCN · 2020-08-18
- `sintilimab` innovent → lilly · cocomm · mainland · 2015
