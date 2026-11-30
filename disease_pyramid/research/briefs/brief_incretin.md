# 调研任务书：GLP-1 / 肠促胰素类：一药多病

> 生成于 2026-11-02，由 `python3 pyr.py brief` 按当前数据生成。把这份文件整个交给调研者（人或模型）。

## 要做什么

查清下面这些疾病里，**每个药物在每个治疗场景下**在**美国（FDA）**和**中国（NMPA）**的真实状态，
收录范围：已批准（含加速 / 附条件）、已申报、III 期（进行中或已读出）、III 期失败、撤回。I/II 期不收。

一个药物用于多个疾病、或同一疾病的多个分型 / 治疗线 / 联合方案时，**每种组合单独一行**。联合方案只写一行，挂在主药名下，
其它药写进 partners。

## 本次重点

一药多病。逐个药物列出它在 2 型糖尿病、肥胖（含青少年）、心血管事件风险降低、慢性肾病、MASH、阻塞性睡眠呼吸暂停、射血分数保留的心衰、膝骨关节炎、外周动脉病、阿尔茨海默病等疾病上的状态。失败或撤回的（例如阿尔茨海默病）也要写。同一药物不同品牌（如 Ozempic 与 Wegovy、Mounjaro 与 Zepbound）写进 population 注明品牌。中国本土药（玛仕度肽、贝那鲁肽、埃诺格鲁肽、博凡格鲁肽等）要补全。清单里没有的疾病（如外周动脉病、膝骨关节炎）用 disease_name + disease_area 新建。

## 输出格式（严格遵守，否则无法导入）

输出一个 CSV（第一行是表头，逗号分隔，含逗号的字段用英文双引号包起来），列如下：

| 列 | 必填 | 写法 |
|---|---|---|
| drug | ✓ | 下方“已有药物”里的 id；新药物写英文通用名小写下划线（如 zipalertinib） |
| drug_name | 新药物必填 | 中文名或商品名 |
| drug_en | | 英文通用名 |
| drug_mod | 新药物必填 | 药物形态：uni（通用平台） / sm（小分子） / pep（多肽） / ab（抗体与蛋白） / adc（ADC 偶联药） / na（寡核苷酸） / mrna（mRNA） / gene（基因治疗） / cell（细胞治疗） / rad（放射性药物） |
| disease | ✓ | 下方“疾病”里的 id；新疾病写英文小写下划线 |
| disease_name | 新疾病必填 | 中文名 |
| disease_area | 新疾病必填 | 领域：onc（肿瘤） / meta（代谢） / cv（心血管） / neuro（神经） / rare（罕见病与血液） / inf（感染） / imm（免疫与呼吸） / other（眼、肾与其他） |
| subtype | | 下方“分型”里的 key（如 nsclc:egfr）；没有合适的留空并在 note 说明 |
| setting | ✓ | neoadj（新辅助） / periop（围手术期） / adj（辅助） / consol（放化疗后巩固） / l1（一线） / maint（维持） / l2（二线 / 经治） / l3（三线及以后） / any（未限定线数） / tx（治疗） / risk（事件风险降低） / prev（预防） |
| population | | 人群限定，如 “PD-L1 TPS≥50%”“≥12 岁”“伴肥胖” |
| partners | | 联合用药，多个用分号隔开；尽量用已有药物 id |
| partners_text | | 化疗等不需要单独建药物的部分，如 “含铂化疗” |
| us_status / cn_status | 至少一个 | approved（已批准） / accel（加速 / 附条件批准） / filed（已申报） / p3（III 期） / crl（未获批（CRL / 不批准）） / failed（III 期失败） / withdrawn（已撤回） / none（未开展） |
| us_date / cn_date | 已批准时必填 | YYYY-MM-DD（查不到日写 YYYY-MM） |
| trial | | 关键试验名，如 FLAURA2 |
| nct | | NCT 号 |
| sources | ✓ | 来源链接，多个用 ` | ` 隔开。优先：FDA 批准公告 / 说明书、NMPA 或 CDE 公告、公司新闻稿、ClinicalTrials.gov、正式论文 |
| conf | | 留空即可（导入时自动判定） |
| note | | 任何不确定之处：例如“中国日期只查到月份”“该试验已读出阳性但未申报” |

## 规则

1. **每一行都要有来源链接。** 查不到来源的宁可不写，或在 note 写“未找到来源”。不要凭记忆补日期。
2. 美国用 FDA 的批准日期；加速批准写 accel，转为常规批准后写 approved 并在 note 注明两个日期。
3. 中国用 NMPA 批准日期；附条件批准写 accel。
4. 撤回、失败、未获批也要写（这是竞争格局的一部分）。
5. 同一个药在同一场景下、只是人群限定不同（如 PD-L1≥50% 单药 vs ≥1% 单药），分成两行。
6. 不要改动下面清单里的 id 拼写。

## 疾病

- `t2d` 2 型糖尿病（Type 2 diabetes）
- `obesity` 肥胖症
- `osa` 阻塞性睡眠呼吸暂停
- `ascvd` 动脉粥样硬化性心血管病
- `ckd` 慢性肾病
- `mash` 代谢相关脂肪性肝炎（MASH）
- `hf` 心力衰竭
- `ad` 阿尔茨海默病（Alzheimer's disease）
- `cad` 冠心病

## 分型（subtype 列只能填这些 key）

- `t2d:glp1r` GLP-1 受体 — GLP-1R
- `t2d:dual` GIP / GLP-1 双受体 — GIPR · GLP-1R
- `t2d:sglt2` SGLT2 — SGLT2
- `t2d:dpp4` DPP-4 — DPP-4
- `t2d:basic` 基础用药 — 多靶点 · 胰岛素受体
- `ad:early` 早期AD研究人群 — MCI due to AD / mild AD dementia

## 已有药物（drug 列优先用这些 id）

| id | 名称 | 英文 | 形态 | 当前阶段 |
|---|---|---|---|---|
| `a_amgen_maridebart_cafraglutide_amg_` | MariTide | maridebart cafraglutide / AMG 133 | pep | p3 |
| `a_bi_bi_3034701` | GLP-1/GIP/NPY2 receptor agonist | BI 3034701 | pep | p2 |
| `a_bi_bi_456906` | survodutide | BI 456906 | pep | p3 |
| `a_lilly_foundayo_orforglipron` | Foundayo (orforglipron) |  | uni | approved |
| `a_lilly_ly3437943` | retatrutide | LY3437943 | pep | p3 |
| `a_merck_mk_6024` | efinopegdutide | MK-6024 | pep | p2 |
| `a_novo_amycretin` | zenagamtide | amycretin | pep | p3 |
| `a_pfizer_pf_08653944` | berobenatide | PF-08653944 | pep | p3 |
| `cagrisema` | CagriSema | cagrilintide/semaglutide | pep | filed |
| `exenatide` | 艾塞那肽 | exenatide | pep | approved |
| `liraglutide` | 利拉鲁肽 | liraglutide | pep | approved |
| `mazdutide` | 玛仕度肽 | mazdutide | pep | approved |
| `oral_semaglutide` | 口服司美格鲁肽 | oral semaglutide | pep | approved |
| `semaglutide` | 司美格鲁肽 | semaglutide | pep | approved |
| `tirzepatide` | 替尔泊肽 | tirzepatide | pep | approved |

## 已有的适应证（16 条；请核对并补充，结果里重复出现没关系，导入时自动合并）

- `semaglutide` · obesity · tx · US approved 2021-06-04
- `semaglutide` · obesity · tx · US approved 2022-12-23
- `semaglutide` · ascvd · risk · US approved 2024-03-08
- `semaglutide` · mash · tx · US accel 2025-08-15
- `oral_semaglutide` · obesity · tx · US approved 2025-12-22
- `tirzepatide` · t2d · tx · US approved 2022-05-13
- `tirzepatide` · obesity · tx · US approved 2023-11-08
- `tirzepatide` · osa · tx · US approved 2024-12-20
- `a_lilly_foundayo_orforglipron` · obesity · tx · US approved 2026-04-01
- `cagrisema` · obesity · tx · US filed 2025-12
- `a_lilly_ly3437943` · obesity · tx · US p3 
- `a_amgen_maridebart_cafraglutide_amg_` · obesity · tx · US p3 
- `a_bi_bi_456906` · obesity · tx · US p3 
- `a_novo_amycretin` · obesity · tx · US p3 
- `mazdutide` · obesity · tx · CN approved 2025
- `mazdutide` · t2d · tx · CN approved 2025
