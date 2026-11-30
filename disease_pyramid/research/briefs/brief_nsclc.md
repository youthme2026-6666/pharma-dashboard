# 调研任务书：非小细胞肺癌：一病多药

> 生成于 2026-11-02，由 `python3 pyr.py brief` 按当前数据生成。把这份文件整个交给调研者（人或模型）。

## 要做什么

查清下面这些疾病里，**每个药物在每个治疗场景下**在**美国（FDA）**和**中国（NMPA）**的真实状态，
收录范围：已批准（含加速 / 附条件）、已申报、III 期（进行中或已读出）、III 期失败、撤回。I/II 期不收。

一个药物用于多个疾病、或同一疾病的多个分型 / 治疗线 / 联合方案时，**每种组合单独一行**。联合方案只写一行，挂在主药名下，
其它药写进 partners。

## 本次重点

一病多药。按驱动基因分型 × 治疗场景（辅助、围手术期、放化疗后巩固、一线、二线及以后）列出所有药物在美国和中国的状态。中国本土药（EGFR、ALK、MET、KRAS G12C、RET、PD-1/PD-L1、双抗、ADC 等）尤其要补全。联合方案（如埃万妥单抗 + 拉泽替尼、奥希替尼 + 化疗、纳武利尤单抗 + 伊匹木单抗）挂在主药名下写一行，其它药写进 partners。清单里以 reg_ 开头的“方案型药物”（如 reg_flaura2）之后会并入主药，请不要把它们写进 drug 列。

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

- `nsclc` 非小细胞肺癌（Non-small cell lung cancer）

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
- `nsclc:egfr_ex20` EGFR ex20ins — EGFR exon20ins
- `nsclc:nrg1` NRG1 融合 — NRG1 融合
- `nsclc:met_oe` c-Met 蛋白高表达 — c-Met IHC 高表达（非鳞、EGFR 野生型）

## 已有药物（drug 列优先用这些 id）

| id | 名称 | 英文 | 形态 | 当前阶段 |
|---|---|---|---|---|
| `a_abbvie_abbv_400_temab_a` | telisotuzumab adizutecan | ABBV-400 / Temab-A | adc | p3 |
| `a_allist_glecirasib` | 戈来雷塞 | Glecirasib | sm | approved |
| `a_az_azd2936` | rilvegostomig | AZD2936 | ab | p3 |
| `a_bayer_sevabertinib_bay_2927088` | Hyrnuo | sevabertinib / BAY 2927088 | sm | approved |
| `a_betta_bpi_520105` | BPI-520105 |  | sm | p1 |
| `a_biontech_bnt327_bms986545` | pumitamig | BNT327 / BMS986545 | ab | p3 |
| `a_bms_bl_b01d1` | izalontamab brengitecan | BL-B01D1 | adc | p3 |
| `a_daiichi_datopotamab_deruxtecan_ds_10` | Datroway | datopotamab deruxtecan / DS-1062 | adc | approved |
| `a_daiichi_her3_dxd_u3_1402` | patritumab deruxtecan | HER3-DXd / U3-1402 | adc | p3 |
| `a_dizal_dzd6008` | DZD6008 |  | sm | p2 |
| `a_hengrui_shr_a1811` | 瑞康曲妥珠单抗 | SHR-A1811 | adc | approved |
| `a_hutchmed_pi3k_pikk_egfr_attc` | HMPL-A580 | PI3K/PIKK-EGFR ATTC | adc | p1 |
| `a_insilico_ism6331` | ISM6331 | ISM6331 | sm | p1 |
| `a_merck_mk_1084` | calderasib | MK-1084 | sm | p3 |
| `a_merck_mk_2870` | sacituzumab tirumotecan | MK-2870 | adc | approved |
| `a_ono_ono_4578` | ONO-4578 | ONO-4578 | sm | p2 |
| `a_pfizer_sgn_b6a` | sigvotatug vedotin | SGN-B6A | adc | p3 |
| `a_pfizer_ssgj_707` | PF-08634404 | SSGJ-707 | ab | p3 |
| `a_qilu_66e5fe47` | 伊鲁阿克（启欣可） |  | sm | approved |
| `adagrasib` | 阿达格拉西布 | adagrasib | sm | approved |
| `adebrelimab` | 阿得贝利单抗 | adebrelimab | ab | approved |
| `afatinib` | 阿法替尼 | afatinib | sm | approved |
| `alectinib` | 阿来替尼 | alectinib | sm | approved |
| `amivantamab` | 埃万妥单抗 | amivantamab | ab | approved |
| `atezolizumab` | 阿替利珠单抗 | atezolizumab | ab | approved |
| `brigatinib` | 布格替尼 | brigatinib | sm | approved |
| `capmatinib` | 卡马替尼 | capmatinib | sm | approved |
| `ceritinib` | 色瑞替尼 | ceritinib | sm | approved |
| `crizotinib` | 克唑替尼 | crizotinib | sm | approved |
| `dabrafenib_trametinib` | 达拉非尼 + 曲美替尼 | dabrafenib + trametinib | sm | approved |
| `datopotamab_deruxtecan` | 达托泊单抗 | datopotamab deruxtecan | adc | approved |
| `durvalumab` | 度伐利尤单抗 | durvalumab | ab | approved |
| `encorafenib_binimetinib` | 康奈非尼 + 比美替尼 | encorafenib + binimetinib | sm | approved |
| `ensartinib` | 恩沙替尼 | ensartinib | sm | approved |
| `entrectinib` | 恩曲替尼 | entrectinib | sm | approved |
| `erlotinib` | 厄洛替尼 | erlotinib | sm | approved |
| `fulzerasib` | 氟泽雷塞 | fulzerasib | sm | approved |
| `furmonertinib` | 伏美替尼 | furmonertinib | sm | approved |
| `garsorasib` | 格索雷塞 | garsorasib | sm | approved |
| `gefitinib` | 吉非替尼 | gefitinib | sm | approved |
| `icotinib` | 埃克替尼 | icotinib | sm | approved |
| `ivonescimab` | 依沃西单抗 | ivonescimab | ab | approved |
| `larotrectinib` | 拉罗替尼 | larotrectinib | sm | approved |
| `lazertinib` | 拉泽替尼 | lazertinib | sm | approved |
| `lorlatinib` | 劳拉替尼 | lorlatinib | sm | approved |
| `nivolumab` | 纳武利尤单抗 | nivolumab | ab | approved |
| `osimertinib` | 奥希替尼 | osimertinib | sm | approved |
| `pembrolizumab` | 帕博利珠单抗 | pembrolizumab | ab | approved |
| `pralsetinib` | 普拉替尼 | pralsetinib | sm | approved |
| `reg_adaura` | 术后：奥希替尼 | Adjuvant osimertinib | sm | approved |
| `reg_checkmate816` | 术前：纳武利尤＋化疗 | Nivolumab 360 mg IV Q3W＋含铂双药化疗 3 周期 (n=179) | ab | approved |
| `reg_flaura2` | 奥希替尼＋化疗 | Osimertinib + platinum/pemetrexed | sm | approved |
| `reg_keynote189` | 非鳞：帕博利珠＋化疗 | Pembrolizumab 200 mg Q3W＋pemetrexed＋carboplatin/cisplatin (n=410) | ab | approved |
| `reg_keynote407` | 鳞癌：帕博利珠＋化疗 | Pembrolizumab 200 mg Q3W＋carboplatin＋paclitaxel/nab-paclitaxel (n=278) | ab | approved |
| `reg_keynote671` | 围术期：帕博利珠方案 | 术前 pembrolizumab＋含铂化疗 Q3W×4，术后 pembrolizumab Q3W 最多 13 周期 | ab | approved |
| `reg_laura` | 局晚：奥希替尼 | Post-CRT osimertinib | sm | approved |
| `reg_mariposa` | 埃万妥＋拉泽替尼 | Amivantamab + lazertinib | ab | approved |
| `reg_mariposa2` | 进展后：双抗＋化疗 | Amivantamab + carboplatin/pemetrexed | ab | approved |
| `reg_pacific` | 放化疗后：度伐利尤 | Durvalumab 10 mg/kg IV Q2W，最多 12 个月 (n=476) | ab | approved |
| `reg_paloma3` | 皮下双抗＋拉泽替尼 | SC amivantamab/hyaluronidase + lazertinib | ab | p3 |
| `reg_papillon` | ex20：双抗＋化疗 | Amivantamab + carboplatin/pemetrexed | ab | approved |
| `repotrectinib` | 瑞普替尼 | repotrectinib | sm | approved |
| `savolitinib` | 赛沃替尼 | savolitinib | sm | approved |
| `selpercatinib` | 塞普替尼 | selpercatinib | sm | approved |
| `serplulimab` | 斯鲁利单抗 | serplulimab | ab | approved |
| `sotorasib` | 索托拉西布 | sotorasib | sm | approved |
| `sunvozertinib` | 舒沃替尼 | sunvozertinib | sm | approved |
| `taletrectinib` | 他雷替尼 | taletrectinib | sm | approved |
| `telisotuzumab_vedotin` | Emrelis（telisotuzumab vedotin） | telisotuzumab vedotin | adc | approved |
| `tepotinib` | 特泊替尼 | tepotinib | sm | approved |
| `trastuzumab_deruxtecan` | 德曲妥珠单抗 | trastuzumab deruxtecan | adc | approved |
| `zidesamtinib` | Jideytro（zidesamtinib） | zidesamtinib | sm | approved |
| `zongertinib` | 宗格替尼 | zongertinib | sm | approved |

## 已有的适应证（24 条；请核对并补充，结果里重复出现没关系，导入时自动合并）

- `pembrolizumab` · nsclc:io · l1 · US approved 
- `pembrolizumab` · nsclc:io · l1 · US approved 
- `pembrolizumab` · nsclc:io · l1 · US approved 
- `pembrolizumab` · nsclc:io · l2 · US approved 
- `pembrolizumab` · nsclc:io · periop · US approved 
- `pembrolizumab` · nsclc:io · adj · US approved 
- `trastuzumab_deruxtecan` · nsclc:her2 · l2 · US accel 2022-08
- `telisotuzumab_vedotin` · nsclc:met_oe · l2 · US accel 2025-05
- `datopotamab_deruxtecan` · nsclc:egfr · l2 · US accel 2025
- `sunvozertinib` · nsclc:egfr_ex20 · l2 · US approved 2026-10-23
- `taletrectinib` · nsclc:ros1 · any · US approved 2025
- `zongertinib` · nsclc:her2 · l2 · US accel 2025
- `zongertinib` · nsclc:her2 · l1 · US accel 2026
- `a_bayer_sevabertinib_bay_2927088` · nsclc:her2 · l2 · US accel 2025
- `a_bayer_sevabertinib_bay_2927088` · nsclc:her2 · l1 · US accel 2026-09
- `zidesamtinib` · nsclc:ros1 · l2 · US approved 2026-07-22
- `adebrelimab` · nsclc:io · periop · CN approved 2026-06
- `a_merck_mk_2870` · nsclc:egfr · l2 · CN approved 
- `amivantamab` · nsclc:egfr_ex20 · l1 · CN approved 
- `amivantamab` · nsclc:egfr · l2 · CN approved 
- `serplulimab` · nsclc:io · l1 · CN approved 
- `fulzerasib` · nsclc:kras · l2 · CN approved 
- `garsorasib` · nsclc:kras · l2 · CN approved 
- `a_allist_glecirasib` · nsclc:kras · l2 · CN approved 
