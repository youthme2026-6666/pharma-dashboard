# 调研任务书：PD-1 与 ADC：一药多病（泛瘤种）

> 生成于 2026-11-02，由 `python3 pyr.py brief` 按当前数据生成。把这份文件整个交给调研者（人或模型）。

## 要做什么

查清下面这些疾病里，**每个药物在每个治疗场景下**在**美国（FDA）**和**中国（NMPA）**的真实状态，
收录范围：已批准（含加速 / 附条件）、已申报、III 期（进行中或已读出）、III 期失败、撤回。I/II 期不收。

一个药物用于多个疾病、或同一疾病的多个分型 / 治疗线 / 联合方案时，**每种组合单独一行**。联合方案只写一行，挂在主药名下，
其它药写进 partners。

## 本次重点

一药多病（泛瘤种）。四个药物在所有瘤种的全部适应证。帕博利珠单抗的美国适应证已按 2026-07 版说明书录入，但缺日期：请补每一条的 FDA 首次批准日期（加速批准后转常规的写两个日期），并补齐中国的约 20 项适应证。德曲妥珠单抗在中国共 10 项适应证，请补齐日期。戈沙妥珠单抗、达托泊单抗在乳腺癌、肺癌、尿路上皮癌等的状态（含撤回的适应证）。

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

- `cml` 慢性髓系白血病（Chronic myeloid leukemia）
- `nsclc` 非小细胞肺癌（Non-small cell lung cancer）
- `breast` 乳腺癌（Breast cancer）
- `pdac` 胰腺癌（Pancreatic cancer）
- `mcrpc` 转移性前列腺癌（Metastatic castration-resistant prostate cancer）
- `bcell` B 细胞血液肿瘤（Relapsed B-cell malignancies）
- `sclc` 小细胞肺癌（Small cell lung cancer）
- `crc` 结直肠癌
- `hcc` 肝细胞癌
- `gastric` 胃癌
- `ovarian` 卵巢癌
- `melanoma` 黑色素瘤
- `mm` 多发性骨髓瘤
- `aml` 急性髓系白血病
- `gbm` 胶质母细胞瘤
- `bladder` 膀胱与尿路上皮癌
- `hnscc` 头颈部鳞癌
- `rcc` 肾细胞癌
- `pv_dis` 真性红细胞增多症
- `mesothelioma` 恶性胸膜间皮瘤
- `esophageal` 食管癌
- `cervical` 宫颈癌
- `endometrial` 子宫内膜癌
- `btc` 胆道癌
- `merkel` 默克尔细胞癌
- `cscc` 皮肤鳞状细胞癌
- `chl` 经典型霍奇金淋巴瘤
- `pan_tumor` 泛瘤种（按生物标志物）

## 分型（subtype 列只能填这些 key）

- `nsclc:egfr` EGFR经典敏感突变 — EGFR ex19del / L858R
- `nsclc:kras` KRAS G12C — KRAS G12C
- `nsclc:alk` ALK 融合 — ALK
- `nsclc:met` MET 14 外显子跳跃 — MET
- `nsclc:her2` HER2 突变 — HER2
- `nsclc:braf` BRAF V600E — BRAF
- `nsclc:ros1` ROS1 融合 — ROS1
- `nsclc:ret` RET 融合 — RET
- `nsclc:ntrk` NTRK 融合 — NTRK
- `nsclc:io` 驱动未明确／免疫路径 — PD-1 / PD-L1
- `sclc:dll3` DLL3 表达 — DLL3
- `sclc:io` 广泛期一线 — PD-L1
- `sclc:chemo` 二线化疗 — 转录（DNA 小沟）
- `breast:hr` HR+ / HER2− — ER · CDK4/6
- `breast:pik3ca` PIK3CA / AKT 通路突变 — PI3K · AKT
- `breast:her2` HER2 阳性 — HER2
- `breast:her2low` HER2 低表达 — HER2
- `breast:tnbc` 三阴性 — TROP2 · PD-1
- `breast:brca` 胚系 BRCA 突变 — PARP
- `cml:bcrabl` BCR-ABL（费城染色体） — BCR-ABL
- `cml:t315i` T315I 耐药突变 — BCR-ABL T315I
- `nsclc:egfr_ex20` EGFR ex20ins — EGFR exon20ins
- `nsclc:nrg1` NRG1 融合 — NRG1 融合
- `nsclc:met_oe` c-Met 蛋白高表达 — c-Met IHC 高表达（非鳞、EGFR 野生型）

## 已有药物（drug 列优先用这些 id）

| id | 名称 | 英文 | 形态 | 当前阶段 |
|---|---|---|---|---|
| `datopotamab_deruxtecan` | 达托泊单抗 | datopotamab deruxtecan | adc | approved |
| `pembrolizumab` | 帕博利珠单抗 | pembrolizumab | ab | approved |
| `sacituzumab_govitecan` | 戈沙妥珠单抗 | sacituzumab govitecan | adc | approved |
| `trastuzumab_deruxtecan` | 德曲妥珠单抗 | trastuzumab deruxtecan | adc | approved |

## 已有的适应证（56 条；请核对并补充，结果里重复出现没关系，导入时自动合并）

- `pembrolizumab` · melanoma · any · US approved 
- `pembrolizumab` · melanoma · adj · US approved 
- `pembrolizumab` · nsclc:io · l1 · US approved 
- `pembrolizumab` · nsclc:io · l1 · US approved 
- `pembrolizumab` · nsclc:io · l1 · US approved 
- `pembrolizumab` · nsclc:io · l2 · US approved 
- `pembrolizumab` · nsclc:io · periop · US approved 
- `pembrolizumab` · nsclc:io · adj · US approved 
- `pembrolizumab` · mesothelioma · l1 · US approved 
- `pembrolizumab` · hnscc · periop · US approved 
- `pembrolizumab` · hnscc · l1 · US approved 
- `pembrolizumab` · hnscc · l1 · US approved 
- `pembrolizumab` · hnscc · l2 · US approved 
- `pembrolizumab` · chl · l2 · US approved 
- `pembrolizumab` · chl · l3 · US approved 
- `pembrolizumab` · bcell · l3 · US approved 
- `pembrolizumab` · bladder · l1 · US approved 
- `pembrolizumab` · bladder · any · US approved 
- `pembrolizumab` · bladder · periop · US approved 
- `pembrolizumab` · bladder · any · US approved 
- `pembrolizumab` · pan_tumor · l2 · US approved 
- `pembrolizumab` · crc · l1 · US approved 
- `pembrolizumab` · gastric · l1 · US approved 
- `pembrolizumab` · gastric · l1 · US approved 
- `pembrolizumab` · esophageal · l1 · US approved 
- `pembrolizumab` · esophageal · l2 · US approved 
- `pembrolizumab` · cervical · l1 · US approved 
- `pembrolizumab` · cervical · l1 · US approved 
- `pembrolizumab` · cervical · l2 · US approved 
- `pembrolizumab` · hcc · l2 · US approved 
- `pembrolizumab` · btc · l1 · US approved 
- `pembrolizumab` · merkel · any · US approved 
- `pembrolizumab` · rcc · l1 · US approved 
- `pembrolizumab` · rcc · l1 · US approved 
- `pembrolizumab` · rcc · adj · US approved 
- `pembrolizumab` · rcc · adj · US approved 
- `pembrolizumab` · endometrial · l1 · US approved 
- `pembrolizumab` · endometrial · l2 · US approved 
- `pembrolizumab` · endometrial · l2 · US approved 
- `pembrolizumab` · pan_tumor · l2 · US accel 
- `pembrolizumab` · cscc · any · US approved 
- `pembrolizumab` · breast:tnbc · periop · US approved 
- `pembrolizumab` · breast:tnbc · l1 · US approved 
- `pembrolizumab` · breast:tnbc · l1 · US approved 
- `pembrolizumab` · ovarian · l2 · US approved 
- `pembrolizumab` · endometrial · l1 · CN approved 2026-02
- `trastuzumab_deruxtecan` · breast:her2 · l2 · US approved 2022-05
- `trastuzumab_deruxtecan` · gastric · l2 · US approved 2021-01-15
- `trastuzumab_deruxtecan` · breast:her2low · l2 · US approved 2022-08
- `trastuzumab_deruxtecan` · nsclc:her2 · l2 · US accel 2022-08
- `trastuzumab_deruxtecan` · pan_tumor · l2 · US accel 2024-04 · CN approved 2026-10-20
- `trastuzumab_deruxtecan` · breast:her2low · l2 · US approved 2025-01
- `trastuzumab_deruxtecan` · breast:her2 · l1 · +pertuzumab · US approved 2025-12
- `trastuzumab_deruxtecan` · breast:her2 · neoadj · US approved 2026-05 · CN approved 2026
- `trastuzumab_deruxtecan` · breast:her2 · adj · US approved 2026-05 · CN approved 2026-10
- `datopotamab_deruxtecan` · nsclc:egfr · l2 · US accel 2025
