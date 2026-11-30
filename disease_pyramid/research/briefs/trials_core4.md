# 调研任务书：肺癌 · 乳腺癌 · 肥胖 · 2 型糖尿病 · 关键临床结果

> 生成于 2026-11-29，由 `python3 pyr.py brief-trials` 生成。结果用 `python3 pyr.py import-trials 结果.csv --by <调研者>` 导入。

## 要做什么
补齐下面每项试验的**主要终点与关键次要终点的结果**，并补充清单里没有、但对同类比较重要的 III 期试验（同疾病、同分型、同治疗线）。
页面会把同一“疾病 × 分型 × 治疗线 × 终点”的试验排在一起比较（风险比和中位数），所以终点名、单位要统一。

## 输出格式（CSV，一行一个终点；同一试验多行，试验信息每行重复）
| 列 | 写法 |
|---|---|
| name | 试验名，如 FLAURA |
| nct | NCT 号 |
| drug | 试验药 id（清单里有的用 id） |
| partners | 联合用药，分号隔开 |
| comparator | 对照组原文，如“吉非替尼或厄洛替尼” |
| disease / subtype / setting | 疾病 id / 分型 key / 治疗线（neoadj / periop / adj / consol / l1 / maint / l2 / l3 / any / tx / risk / prev） |
| phase | p3 / p2 / p2p3 |
| design / n | 设计、入组人数 |
| status | positive（达到主要终点）/ mixed / negative / ongoing / terminated |
| readout | 主要结果公布日期 |
| endpoint | PFS / OS / ORR / pCR / EFS / DFS / DoR / HbA1c / 体重 …（统一用这些写法） |
| primary | 是否主要终点：yes / no |
| arm / control / unit | 试验组、对照组数值和单位（mo 月、% 百分比、kg、pp 百分点） |
| hr / ci_lo / ci_hi / p | 风险比与 95% 置信区间、p 值 |
| ep_note | 这个终点的说明（剂量组、第几周、哪次分析） |
| note | 整个试验的说明 |
| sources | 来源：期刊论文、会议摘要、公司公告、ClinicalTrials.gov |

规则：数值只抄原文，不换算；中位数未达到写 note “未达到”并留空数值；同一终点有多次分析时写最新的正式分析并在 note 注明数据截止日期。

## 已有的试验（173 项）
- DESTINY-Breast05 · `trastuzumab_deruxtecan` · breast:her2 · adj · positive · 结果待补
- DESTINY-Breast09 · `trastuzumab_deruxtecan` · breast:her2 · l1 · positive · 结果待补
- DESTINY-Breast03 · `trastuzumab_deruxtecan` · breast:her2 · l2 · positive · 结果待补
- DESTINY-Breast01 / DESTINY-Breast03 · `trastuzumab_deruxtecan` · breast:her2 · l3 · positive · 结果待补
- DESTINY-Breast11 · `trastuzumab_deruxtecan` · breast:her2 · neoadj · positive · 结果待补
- DESTINY-Breast04 · `trastuzumab_deruxtecan` · breast:her2low · l2 · positive · 结果待补
- DESTINY-Breast06 · `trastuzumab_deruxtecan` · breast:her2low · l2 · positive · 结果待补
- ASCENT-07 · `sacituzumab_govitecan` · breast:hr · l2 · negative · 结果待补
- TROPION-Breast01 · `datopotamab_deruxtecan` · breast:hr · l2 · positive · 结果待补
- TROPION-Breast06 · `datopotamab_deruxtecan` · breast:hr · l2 · ongoing · 结果待补
- TROPiCS-02 / EVER-132-002 · `sacituzumab_govitecan` · breast:hr · l3 · positive · 结果待补
- KEYNOTE-756 · `pembrolizumab` · breast:hr · periop · ongoing · 结果待补
- ASCENT-05 / OptimICE-RD / AFT-65 · `sacituzumab_govitecan` · breast:tnbc · adj · ongoing · 结果待补
- TROPION-Breast03 · `datopotamab_deruxtecan` · breast:tnbc · adj · ongoing · 结果待补
- ASCENT-03 · `sacituzumab_govitecan` · breast:tnbc · l1 · positive · 结果待补
- ASCENT-04 / KEYNOTE-D19 · `pembrolizumab` · breast:tnbc · l1 · positive · 结果待补
- KEYNOTE-355 · `pembrolizumab` · breast:tnbc · l1 · positive · 结果待补
- TROPION-Breast02 · `datopotamab_deruxtecan` · breast:tnbc · l1 · positive · 结果待补
- TROPION-Breast05 · `datopotamab_deruxtecan` · breast:tnbc · l1 · ongoing · 结果待补
- IMMU-132-01 / ASCENT / EVER-132-001 · `sacituzumab_govitecan` · breast:tnbc · l2 · positive · 结果待补
- KEYNOTE-522 · `pembrolizumab` · breast:tnbc · periop · positive · 结果待补
- TROPION-Breast04 · `datopotamab_deruxtecan` · breast:tnbc · periop · ongoing · 结果待补
- TROPION-Lung01 · `datopotamab_deruxtecan` · nsclc · l2 · negative · 结果待补
- ALINA · `alectinib` · nsclc:alk · adj · positive · 结果待补
- ALEX · `alectinib` · nsclc:alk · l1 · positive · 结果待补
- ALTA-1L · `brigatinib` · nsclc:alk · l1 · positive · 结果待补
- ASCEND-4 · `ceritinib` · nsclc:alk · l1 · positive · 结果待补
- CROWN · `lorlatinib` · nsclc:alk · l1 · positive · PFS 0.19
- eXALT3 · `ensartinib` · nsclc:alk · l1 · positive · 结果待补
- ADAURA · `osimertinib` · nsclc:egfr · adj · positive · DFS 0.17；OS 0.49
- LAURA · `osimertinib` · nsclc:egfr · consol · positive · PFS 0.16；OS 0.67
- POLESTAR / HS-10296-304 · `aumolertinib` · nsclc:egfr · consol · positive · 结果待补
- AENEAS · `aumolertinib` · nsclc:egfr · l1 · positive · PFS 0.46；ORR
- AENEAS2 · `aumolertinib` · nsclc:egfr · l1 · positive · 结果待补
- ESAONA · `asandeutertinib` · nsclc:egfr · l1 · positive · 结果待补
- FLAURA · `osimertinib` · nsclc:egfr · l1 · positive · PFS 0.46；OS 0.8
- FLAURA2 · `osimertinib` · nsclc:egfr · l1 · positive · PFS 0.62；OS 0.77
- FURLONG · `furmonertinib` · nsclc:egfr · l1 · positive · PFS 0.44
- MARIPOSA · `amivantamab` · nsclc:egfr · l1 · positive · PFS 0.7；OS 0.75
- AURA / AURA3 · `osimertinib` · nsclc:egfr · l2 · positive · 结果待补
- HARMONi-A / HARMONi · `ivonescimab` · nsclc:egfr · l2 · positive · 结果待补
- HERTHENA-Lung01 / HERTHENA-Lung02 · `a_daiichi_her3_dxd_u3_1402` · nsclc:egfr · l2 · negative · 结果待补
- MARIPOSA-2 · `amivantamab` · nsclc:egfr · l2 · positive · PFS 0.48
- ORIENT-31 · `sintilimab` · nsclc:egfr · l2 · positive · 结果待补
- OptiTROP-Lung03 · `a_merck_mk_2870` · nsclc:egfr · l2 · positive · 结果待补
- PANKU-Lung01 · `a_bms_bl_b01d1` · nsclc:egfr · l2 · ongoing · 结果待补
- SACHI · `savolitinib` · nsclc:egfr · l2 · positive · 结果待补
- TROPION-Lung05 · `datopotamab_deruxtecan` · nsclc:egfr · l2 · positive · 结果待补
- FURVENT · `furmonertinib` · nsclc:egfr_ex20 · l1 · negative · 结果待补
- PAPILLON · `amivantamab` · nsclc:egfr_ex20 · l1 · positive · PFS 0.4
- REZILIENT3 · `zipalertinib` · nsclc:egfr_ex20 · l1 · positive · 结果待补
- CHRYSALIS / PAPILLON · `amivantamab` · nsclc:egfr_ex20 · l2 · positive · 结果待补
- REZILIENT1 · `zipalertinib` · nsclc:egfr_ex20 · l2 · positive · 结果待补
- WU-KONG1B · `sunvozertinib` · nsclc:egfr_ex20 · l2 · positive · 结果待补
- Beamion LUNG-1 · `zongertinib` · nsclc:her2 · l2 · positive · 结果待补
- DESTINY-Lung02 · `trastuzumab_deruxtecan` · nsclc:her2 · l2 · positive · 结果待补
- SOHO-01 · `a_bayer_sevabertinib_bay_2927088` · nsclc:her2 · l2 · positive · 结果待补
- IMpower010 · `atezolizumab` · nsclc:io · adj · positive · 结果待补
- KEYNOTE-091 · `pembrolizumab` · nsclc:io · adj · positive · 结果待补
- GEMSTONE-301 · `sugemalimab` · nsclc:io · consol · positive · 结果待补
- PACIFIC · `durvalumab` · nsclc:io · consol · positive · OS 0.72
- ROSETTA Lung-201 · `a_biontech_bnt327_bms986545` · nsclc:io · consol · ongoing · 结果待补
- AK105-302 · `a_akeso_penpulimab_ak105` · nsclc:io · l1 · positive · 结果待补
- ASTRUM-002 · `serplulimab` · nsclc:io · l1 · positive · 结果待补
- ASTRUM-004 · `serplulimab` · nsclc:io · l1 · positive · 结果待补
- CHOICE-01 · `toripalimab` · nsclc:io · l1 · positive · 结果待补
- CameL · `camrelizumab` · nsclc:io · l1 · positive · 结果待补
- CameL-sq · `camrelizumab` · nsclc:io · l1 · positive · 结果待补
- CheckMate 227 · `nivolumab` · nsclc:io · l1 · positive · 结果待补
- CheckMate 9LA · `nivolumab` · nsclc:io · l1 · positive · 结果待补
- EMPOWER-Lung 1 · `cemiplimab` · nsclc:io · l1 · positive · 结果待补
- EMPOWER-Lung 3 · `cemiplimab` · nsclc:io · l1 · positive · 结果待补
- GEMSTONE-302 · `sugemalimab` · nsclc:io · l1 · positive · 结果待补
- HARMONi-2 · `ivonescimab` · nsclc:io · l1 · positive · 结果待补
- HARMONi-6 · `ivonescimab` · nsclc:io · l1 · positive · 结果待补
- IMpower110 · `atezolizumab` · nsclc:io · l1 · positive · 结果待补
- IMpower130 · `atezolizumab` · nsclc:io · l1 · positive · 结果待补
- IMpower150 · `atezolizumab` · nsclc:io · l1 · positive · 结果待补
- KEYNOTE-024 · `pembrolizumab` · nsclc:io · l1 · positive · 结果待补
- KEYNOTE-042 · `pembrolizumab` · nsclc:io · l1 · positive · 结果待补
- KEYNOTE-189 · `pembrolizumab` · nsclc:io · l1 · positive · OS 0.6
- KEYNOTE-407 · `pembrolizumab` · nsclc:io · l1 · positive · OS 0.71
- KEYNOTE-D46 / EVOKE-03 · `sacituzumab_govitecan` · nsclc:io · l1 · negative · 结果待补
- ORIENT-11 · `sintilimab` · nsclc:io · l1 · positive · 结果待补
- ORIENT-12 · `sintilimab` · nsclc:io · l1 · positive · 结果待补
- POSEIDON · `durvalumab` · nsclc:io · l1 · positive · 结果待补
- RATIONALE 304 · `tislelizumab` · nsclc:io · l1 · positive · 结果待补
- RATIONALE 307 · `tislelizumab` · nsclc:io · l1 · positive · 结果待补
- ROSETTA Lung-02 · `a_biontech_bnt327_bms986545` · nsclc:io · l1 · ongoing · 结果待补
- Symbiotic-Lung-01 · `a_pfizer_ssgj_707` · nsclc:io · l1 · ongoing · 结果待补
- TROPION-Lung10 · `a_az_azd2936` · nsclc:io · l1 · ongoing · 结果待补
- TROPION-Lung10 · `datopotamab_deruxtecan` · nsclc:io · l1 · ongoing · 结果待补
- CheckMate 017 · `nivolumab` · nsclc:io · l2 · positive · 结果待补
- CheckMate 057 · `nivolumab` · nsclc:io · l2 · positive · 结果待补
- EVOKE-01 · `sacituzumab_govitecan` · nsclc:io · l2 · negative · 结果待补
- KEYNOTE-001 · `pembrolizumab` · nsclc:io · l2 · positive · 结果待补
- KEYNOTE-010 · `pembrolizumab` · nsclc:io · l2 · positive · 结果待补
- OAK / POPLAR · `atezolizumab` · nsclc:io · l2 · positive · 结果待补
- RATIONALE 303 · `tislelizumab` · nsclc:io · l2 · positive · 结果待补
- SigVie-002 / Be6A Lung-01 · `a_pfizer_sgn_b6a` · nsclc:io · l2 · negative · 结果待补
- CheckMate 816 · `nivolumab` · nsclc:io · neoadj · positive · OS 0.72
- AEGEAN · `durvalumab` · nsclc:io · periop · positive · 结果待补
- CheckMate 77T · `nivolumab` · nsclc:io · periop · positive · 结果待补
- KEYNOTE-671 · `pembrolizumab` · nsclc:io · periop · positive · OS 0.72
- NEOTORCH · `toripalimab` · nsclc:io · periop · positive · 结果待补
- RATIONALE 315 · `tislelizumab` · nsclc:io · periop · positive · 结果待补
- SHR-1316-III-303 · `adebrelimab` · nsclc:io · periop · positive · 结果待补
- KANDLELIT-004 · `a_merck_mk_1084` · nsclc:kras · l1 · ongoing · 结果待补
- CodeBreaK 100 · `sotorasib` · nsclc:kras · l2 · positive · 结果待补
- KRYSTAL-1 · `adagrasib` · nsclc:kras · l2 · positive · 结果待补
- GLORY · `glumetinib` · nsclc:met · any · positive · 结果待补
- KUNPENG · `vebreltinib` · nsclc:met · any · positive · 结果待补
- VISION · `tepotinib` · nsclc:met · any · positive · 结果待补
- GEOMETRY mono-1 · `capmatinib` · nsclc:met · l1 · positive · 结果待补
- LUMINOSITY · `telisotuzumab_vedotin` · nsclc:met_oe · l2 · positive · 结果待补
- eNRGy · `zenocutuzumab` · nsclc:nrg1 · l2 · positive · 结果待补
- ARROW · `pralsetinib` · nsclc:ret · any · positive · 结果待补
- LIBRETTO-001 · `selpercatinib` · nsclc:ret · any · positive · 结果待补
- PROFILE 1001 · `crizotinib` · nsclc:ros1 · any · positive · 结果待补
- TRIDENT-1 · `repotrectinib` · nsclc:ros1 · any · positive · 结果待补
- TRUST-I / TRUST-II · `taletrectinib` · nsclc:ros1 · any · positive · 结果待补
- ARROS-1 · `zidesamtinib` · nsclc:ros1 · l2 · positive · 结果待补
- AMAZE · `a_novo_amycretin` · obesity · tx · ongoing · 结果待补
- ATTAIN-1 · `a_lilly_foundayo_orforglipron` · obesity · tx · positive · 体重
- GEMINI-1（HRS9531-301） · `a_hengrui_hrs9531_kai_9531` · obesity · tx · positive · 结果待补
- GLORY-1 · `mazdutide` · obesity · tx · positive · 体重
- GLORY-YOUNG · `mazdutide` · obesity · tx · ongoing · 结果待补
- GRADUAL-1 · `a_menarini_gzr18` · obesity · tx · positive · 结果待补
- HARBOR-1 · `a_hengrui_kai_7535` · obesity · tx · positive · 结果待补
- KaiNETIC · `a_hengrui_hrs9531_kai_9531` · obesity · tx · positive · 结果待补
- MARITIME · `a_amgen_maridebart_cafraglutide_amg_` · obesity · tx · ongoing · 结果待补
- OASIS 4 · `oral_semaglutide` · obesity · tx · positive · 结果待补
- REDEFINE 1 · `cagrisema` · obesity · tx · positive · 体重
- SCALE · `liraglutide` · obesity · tx · positive · 结果待补
- SCALE Teens · `liraglutide` · obesity · tx · positive · 结果待补
- SLIMMER · `ecnoglutide` · obesity · tx · positive · 结果待补
- STEP 1 · `semaglutide` · obesity · tx · positive · 体重
- STEP TEENS · `semaglutide` · obesity · tx · positive · 结果待补
- SURMOUNT-1 · `tirzepatide` · obesity · tx · positive · 体重
- SURMOUNT-ADOLESCENTS · `tirzepatide` · obesity · tx · ongoing · 结果待补
- SURMOUNT-ADOLESCENTS-2 · `tirzepatide` · obesity · tx · ongoing · 结果待补
- SYNCHRONIZE-1 · `a_bi_bi_456906` · obesity · tx · ongoing · 结果待补
- TRIUMPH-1 · `a_lilly_ly3437943` · obesity · tx · ongoing · 结果待补
- VESPER-4 · `a_pfizer_pf_08653944` · obesity · tx · ongoing · 结果待补
- VESPER-5 · `a_pfizer_pf_08653944` · obesity · tx · ongoing · 结果待补
- DREAMS-1 · `mazdutide` · t2d · tx · positive · 结果待补
- DREAMS-2 · `mazdutide` · t2d · tx · positive · 结果待补
- REIMAGINE 1 · `cagrisema` · t2d · tx · ongoing · 结果待补
- REIMAGINE 2 · `cagrisema` · t2d · tx · ongoing · 结果待补
- REIMAGINE 3 · `cagrisema` · t2d · tx · ongoing · 结果待补
- TRANSCEND-T2D-1 · `a_lilly_ly3437943` · t2d · tx · ongoing · 结果待补
- TRANSCEND-T2D-2 · `a_lilly_ly3437943` · t2d · tx · ongoing · 结果待补
- PRIME-1（HRS9531-302） · `a_hengrui_hrs9531_kai_9531` · t2d:dual · tx · positive · 结果待补
- PRIME-2（HRS9531-303） · `a_hengrui_hrs9531_kai_9531` · t2d:dual · tx · positive · 结果待补
- SURPASS · `tirzepatide` · t2d:dual · tx · positive · 结果待补
- SURPASS-PEDS · `tirzepatide` · t2d:dual · tx · positive · 结果待补
- ACHIEVE · `a_lilly_foundayo_orforglipron` · t2d:glp1r · tx · positive · 结果待补
- AWARD · `dulaglutide` · t2d:glp1r · tx · positive · 结果待补
- AWARD-PEDS · `dulaglutide` · t2d:glp1r · tx · positive · 结果待补
- BCB114 · `exenatide` · t2d:glp1r · tx · negative · 结果待补
- DUAL · `liraglutide` · t2d:glp1r · tx · positive · 结果待补
- EECOH-1 · `ecnoglutide` · t2d:glp1r · tx · positive · 结果待补
- EECOH-2 · `ecnoglutide` · t2d:glp1r · tx · positive · 结果待补
- ELLIPSE · `liraglutide` · t2d:glp1r · tx · positive · 结果待补
- HARMONY · `albiglutide` · t2d:glp1r · tx · negative · 结果待补
- LEAD · `liraglutide` · t2d:glp1r · tx · positive · 结果待补
- LixiLan · `lixisenatide` · t2d:glp1r · tx · positive · 结果待补
- OPTIMUM-1 · `a_menarini_gzr18` · t2d:glp1r · tx · ongoing · 结果待补
- OPTIMUM-2 · `a_menarini_gzr18` · t2d:glp1r · tx · ongoing · 结果待补
- OUTSTAND-1 · `a_hengrui_kai_7535` · t2d:glp1r · tx · positive · 结果待补
- OUTSTAND-2 · `a_hengrui_kai_7535` · t2d:glp1r · tx · positive · 结果待补
- PIONEER · `oral_semaglutide` · t2d:glp1r · tx · positive · 结果待补
- SUSTAIN · `semaglutide` · t2d:glp1r · tx · positive · 结果待补
