# 管线核对清单

共 132 份原始文件、786 个资产、1423 条资产 × 适应证（在研 991、已上市 198、未再列出 233、已终止 1）。

待确认：别名冲突 4；疑似同一资产 6；疑似重复适应证 44；阶段倒退 6；未再列出 44；来源说法不一 3；读取质量 17

回复方式：在这个 issue 下评论，一行一条，写编号加处理意见，例如“a1b2c3d4 合并”“e5f6a7b8 不是”“0c1d2e3f 终止”。“合并 / 是同一个”“不是 / 分开 / 保持”会自动转成裁定并重算；其他意见我看到后处理。

## 别名冲突（4）

- [ ] `28d2ff11` **Anbentiamab injection 的名字被归成一个资产，但出现了多个通用名：anbenitamab injection、anbentiamab injection**
  - 2026-04-28 cspc:hkex：“In February 2026, the first site was initiated in the phase III clinical trial conducted in China of anbentiamab injection in combination with docetaxel (albumin-bound) and chemotherapy for the neoadj” [原文](https://www1.hkexnews.hk/listedco/listconews/sehk/2026/0428/2026042803421.pdf)
  - 2026-04-28 cspc:hkex：“In April 2025, the last subject was enrolled in the phase III clinical trial conducted in China of anbentiamab injection in combination with docetaxel (albumin-bound) compared with trastuzumab and per” [原文](https://www1.hkexnews.hk/listedco/listconews/sehk/2026/0428/2026042803421.pdf)
  - 建议：如果其实是两个药，回复“不是”，我把它们分开
- [ ] `adbbc101` **lutetium vipivotide tetraxetan 的名字被归成一个资产，但出现了多个通用名：lutetium oxodotreotide、lutetium vipivotide tetraxetan**
  - 2022-02-02 novartis:20f：“177Lu- PSMA-617 | | lutetium Lu 177 vipivotide tetraxetan/ lutetium (177Lu) vipivotide tetraxetan | | Radioligand therapy targeting PSMA | | Metastatic castration-resistant prostate cancer, post-taxan” [原文](https://www.sec.gov/Archives/edgar/data/1114448/000137036822000010/nvs-20211231.htm)
  - 2022-02-02 novartis:20f：“177Lu- PSMA-617 | | lutetium Lu 177 vipivotide tetraxetan/ lutetium (177Lu) vipivotide tetraxetan | | Radioligand therapy targeting PSMA | | Metastatic castration-resistant prostate cancer, post-taxan” [原文](https://www.sec.gov/Archives/edgar/data/1114448/000137036822000010/nvs-20211231.htm)
  - 建议：如果其实是两个药，回复“不是”，我把它们分开
- [ ] `25e205c7` **datopotamab deruxtecan 的名字被归成一个资产，但对到多个金字塔药物：a_daiichi_datopotamab_deruxtecan_ds_10、datopotamab_deruxtecan**
  - 2022-02-22 az:20f：“datopotamab deruxtecan TROPION-Lung01 | | TROP2 targeting antibody drug conjugate | | 2L+ NSCLC without actionable genomic mutations” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2023-02-21 az:20f：“datopotamab deruxtecan AVANZAR | | TROP2 ADC | | 1st-line NSCLC, squamous and non-squamous 1L NSCLC, TROP2 BM+ | | (PP) | | >2024” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 建议：如果其实是两个药，回复“不是”，我把它们分开
- [ ] `6837a43e` **del-desiran 的名字被归成一个资产，但出现了多个通用名：del-desiran、delpacibart etedesiran**
  - 建议：如果其实是两个药，回复“不是”，我把它们分开

## 疑似同一资产（6）

- [ ] `194d0af4` **AZD0486（最后出现 2025-02-18）可能改名成了 surovatamig（首次出现 2026-02-24）：都有“r/r B-cell non-Hodgkin lymphoma”等 5 条适应证**
  - 2025-02-18 az:20f：“AZD0486 | | CD19-CD3 TCE | | | | r/r B-cell non-Hodgkin lymphoma |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 2026-02-24 az:20f：“surovatamig | | CD19/CD3 T-cell engager | | | | r/r B-cell non-Hodgkin lymphoma |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `ed8748a1` **AZD0780（最后出现 2025-02-18）可能改名成了 laroprovstat（首次出现 2026-02-24）：都有“dyslipidaemia”**
  - 2025-02-18 az:20f：“AZD0780 | | PCSK9 | | | | dyslipidaemia |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 2026-02-24 az:20f：“laroprovstat AZURE | | PCSK9 inhibitor | | | | dyslipidaemia | | 2027 |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `a4c833e9` **AZD2373（最后出现 2025-02-18）可能改名成了 opemalirsen（首次出现 2026-02-24）：都有“nephropathy”**
  - 2024-02-20 az:20f：“AZD2373 | | podocyte health | | | | nephropathy |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 2026-02-24 az:20f：“opemalirsen | | podocyte health | | | | nephropathy |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `ffa51759` **ALXN2050（最后出现 2024-02-20）可能改名成了 eculizumab（首次出现 2025-02-18）：都有“paroxysmal nocturnal haemoglobinuria”**
  - 2023-02-21 az:20f：“vemircopan | | oral factor D inhibitor | | | | paroxysmal nocturnal haemoglobinuria” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2025-02-18 az:20f：“Soliris (eculizumab) | | A C5 complement inhibitor for the treatment of paroxysmal nocturnal haemoglobinuria, atypical haemolytic uraemic syndrome, generalised myasthenia gravis and neuromyelitis opti” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `b9ff835f` **AZD4831（最后出现 2022-02-22）可能改名成了 mitiperstat（首次出现 2023-02-21）：都有“heart failure with a preserved ejection fraction/NASH”**
  - 2022-02-22 az:20f：“AZD4831 | | myeloperoxidase | | heart failure with a preserved ejection fraction” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2023-02-21 az:20f：“mitiperstat | | myeloperoxidase | | | | heart failure with preserved ejection fraction/NASH” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `5758a3c0` **MEDI5752（最后出现 2022-02-22）可能改名成了 volrustomig（首次出现 2023-02-21）：都有“advanced renal cell carcinoma”**
  - 2022-02-22 az:20f：“MEDI5752 + lenvatinib | | PD-1/CTLA-4 bispecific mAb + VEGF | | advanced renal cell carcinoma” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2023-02-21 az:20f：“volrustomig + lenvatinib | | PD-1/CTLA-4 bispecific mAb + VEGF | | | | advanced renal cell carcinoma” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”

## 疑似重复适应证（44，先列最近的 15 条）

- [ ] `a129d401` **Sonrotoclax：“TN CLL/SLL”（在研）和“301 TN CLL”（在研）可能是同一个适应证**
  - 2026-02-26 beone:10k：“Initial results from an ongoing Phase 1/1b study (NCT04277637) were presented at ASH 2025. Sonrotoclax plus obinutuzumab was generally well-tolerated in patients with TN CLL/SLL” [原文](https://www.sec.gov/Archives/edgar/data/1651308/000162828026011946/bgne-20251231.htm)
  - 2026-12-07 beone:pipeline-pdf：“Sonrotoclax BCL2i  301 TN CLL” [原文](https://beonemedicines.com/wp-content/uploads/2026/11/BeOne-pipeline-4Nov26-Final-.pdf)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `b247f4ea` **Xaluritamig：“Prostate cancer”（在研）和“20180146 mCRPC”（在研）可能是同一个适应证**
  - 2026-02-26 beone:10k：“Xaluritamig | | | Prostate cancer | | | Phase 1 | | | Mainland China” [原文](https://www.sec.gov/Archives/edgar/data/1651308/000162828026011946/bgne-20251231.htm)
  - 2026-12-07 beone:pipeline-pdf：“Xaluritamig2 STEAP1xCD3 BiTE®  20180146 mCRPC” [原文](https://beonemedicines.com/wp-content/uploads/2026/11/BeOne-pipeline-4Nov26-Final-.pdf)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `cbbdfa89` **enfortumab vedotin：“Cisplatin-eligible muscle-invasive bladder cancer”（在研）和“MIBC bladder sparing”（在研）可能是同一个适应证**
  - 2026-02-26 pfizer:10k：“Padcev (enfortumab vedotin-ejfv)(a) | | | Cisplatin-eligible muscle-invasive bladder cancer” [原文](https://www.sec.gov/Archives/edgar/data/78003/000007800326000026/pfe-20251231.htm)
  - 2026-11-03 pfizer:10q：“LATE-STAGE CLINICAL PROGRAMS FOR ADDITIONAL USES AND DOSAGE FORMS FOR IN-LINE AND IN-REGISTRATION PRODUCTS | | | Padcev (enfortumab vedotin)(a) | | | MIBC bladder sparing” [原文](https://www.sec.gov/Archives/edgar/data/78003/000007800326000127/pfe-20260927.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `d8241f88` **ritlecitinib：“Vitiligo”（在研）和“Treatment of nonsegmental vitiligo in adults”（在研）可能是同一个适应证**
  - 2026-02-26 pfizer:10k：“Litfulo (ritlecitinib) | | | Vitiligo” [原文](https://www.sec.gov/Archives/edgar/data/78003/000007800326000026/pfe-20251231.htm)
  - 2026-11-03 pfizer:10q：“Litfulo (ritlecitinib) | | | Treatment of nonsegmental vitiligo in adults | | | October 2026 (EU)” [原文](https://www.sec.gov/Archives/edgar/data/78003/000007800326000127/pfe-20260927.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `41f407ea` **suzetrigine：“a common form of peripheral neuropathic pain”（在研）和“a form of peripheral neuropathic pain”（在研）可能是同一个适应证**
  - 2026-02-13 vertex:10k：“We previously initiated the first Phase 3 clinical trial evaluating suzetrigine for the treatment of people with diabetic peripheral neuropathy (“DPN”), a common form of peripheral neuropathic pain, a” [原文](https://www.sec.gov/Archives/edgar/data/875320/000087532026000056/vrtx-20251231.htm)
  - 2026-11-03 vertex:10q：“We expect to complete enrollment in both Phase 3 clinical trials evaluating suzetrigine in diabetic peripheral neuropathy, a form of peripheral neuropathic pain, by the end of 2026 and expect to share” [原文](https://www.sec.gov/Archives/edgar/data/875320/000087532026000291/vrtx-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `7d62229e` **Cemdisiran：“Myasthenia gravis”（在研）和“Generalized myasthenia gravis ("gMG")”（在研）可能是同一个适应证**
  - 2026-02-04 regeneron:10k：“Cemdisiran(l) siRNA therapeutic targeting C5 | | | | | | | | | | | | –Myasthenia gravis(c)” [原文](https://www.sec.gov/Archives/edgar/data/872589/000087258926000008/regn-20251231.htm)
  - 2026-10-30 regeneron:10q：“Cemdisiran(k) RNAi therapeutic targeting C5 | | | | | | | | | | | | –Generalized myasthenia gravis ("gMG")(c)” [原文](https://www.sec.gov/Archives/edgar/data/872589/000087258926000034/regn-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `97955add` **Cemdisiran：“Myasthenia gravis”（在研）和“gMG (U.S. and EU)”（在研）可能是同一个适应证**
  - 2026-02-04 regeneron:10k：“Cemdisiran(l) siRNA therapeutic targeting C5 | | | | | | | | | | | | –Myasthenia gravis(c)” [原文](https://www.sec.gov/Archives/edgar/data/872589/000087258926000008/regn-20251231.htm)
  - 2026-10-30 regeneron:10q：“–gMG (U.S. and EU)” [原文](https://www.sec.gov/Archives/edgar/data/872589/000087258926000034/regn-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `29b01197` **Garetosmab：“FOP (U.S. and EU)”（在研）和“FOP (EU)”（已上市）可能是同一个适应证**
  - 2026-02-04 regeneron:10k：“Garetosmab(f) (REGN2477) Antibody to Activin A | | | | | | | | | | | | –Fibrodysplasia ossificans progressiva ("FOP")(c)(d)(e) | | | | | | –FOP (U.S. and EU)” [原文](https://www.sec.gov/Archives/edgar/data/872589/000087258926000008/regn-20251231.htm)
  - 2026-10-30 regeneron:10q：“Pasatru (garetosmab)(f) Antibody to Activin A | | | | | | | | | | | | | | | | | | –FOP (EU)” [原文](https://www.sec.gov/Archives/edgar/data/872589/000087258926000034/regn-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `a01e0bac` **Ubamatamab：“Ovarian cancer”（在研）和“High-grade serous ovarian cancer”（在研）可能是同一个适应证**
  - 2026-02-04 regeneron:10k：“Ubamatamab(f) (REGN4018) Bispecific antibody targeting MUC16 and CD3 | | | | | | –Ovarian cancer” [原文](https://www.sec.gov/Archives/edgar/data/872589/000087258926000008/regn-20251231.htm)
  - 2026-10-30 regeneron:10q：“Ubamatamab(f) (REGN4018) Bispecific antibody targeting MUC16 and CD3 | | | | | | –High-grade serous ovarian cancer” [原文](https://www.sec.gov/Archives/edgar/data/872589/000087258926000034/regn-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `a4422966` **Ubamatamab：“Ovarian cancer”（在研）和“Low-grade serous ovarian cancer (potentially pivotal study)”（在研）可能是同一个适应证**
  - 2026-02-04 regeneron:10k：“Ubamatamab(f) (REGN4018) Bispecific antibody targeting MUC16 and CD3 | | | | | | –Ovarian cancer” [原文](https://www.sec.gov/Archives/edgar/data/872589/000087258926000008/regn-20251231.htm)
  - 2026-10-30 regeneron:10q：“–Low-grade serous ovarian cancer (potentially pivotal study)” [原文](https://www.sec.gov/Archives/edgar/data/872589/000087258926000034/regn-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `784185aa` **BREYANZI：“3L+ MCL”（已上市）和“treatment of both relapsed or refractory MCL and relapsed or refractory MZL”（已上市）可能是同一个适应证**
  - 2026-02-11 bms:10k：“BREYANZI --2L+ LBCL --3L+ CLL/SLL --3L+ FL --3L+ MCL --3L+ MZL” [原文](https://www.sec.gov/Archives/edgar/data/14272/000001427226000004/bmy-20251231.htm)
  - 2026-10-29 bms:10q：“Japan's Ministry of Health, Labour and Welfare approval of Breyanzi for the treatment of both relapsed or refractory MCL and relapsed or refractory MZL.” [原文](https://www.sec.gov/Archives/edgar/data/14272/000001427226000024/bmy-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `e44565c3` **AJ1-11095：“oral, Type II JAK2 inhibitor for the treatment of myelofibrosis and polycythemia vera”（在研）和“treatment of myelofibrosis and polycythemia vera”（在研）可能是同一个适应证**
  - 2026-08-05 lilly:10q：“Ajax Therapeutics, Inc. (Ajax) | | | AJ1-11095, oral, Type II JAK2 inhibitor for the treatment of myelofibrosis and polycythemia vera | | | June 2026 | | | | | | Phase 1” [原文](https://www.sec.gov/Archives/edgar/data/59478/000005947826000081/lly-20260630.htm)
  - 2026-10-29 lilly:10q：“Ajax Therapeutics, Inc. (Ajax) | | | AJ1-11095, oral, Type II JAK2 inhibitor for the treatment of myelofibrosis and polycythemia vera | | | June 2026 | | | | | | Phase 1” [原文](https://www.sec.gov/Archives/edgar/data/59478/000005947826000108/lly-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `75b91e98` **ORN-252：“CD19 targeting in vivo CAR-T therapy designed to treat B cell-driven autoimmune diseases”（在研）和“B cell-driven autoimmune diseases”（在研）可能是同一个适应证**
  - 2026-08-05 lilly:10q：“Orna Therapeutics, Inc. (Orna) | | | ORN-252, CD19 targeting in vivo CAR-T therapy designed to treat B cell-driven autoimmune diseases | | | May 2026 | | | | | | Phase 1” [原文](https://www.sec.gov/Archives/edgar/data/59478/000005947826000081/lly-20260630.htm)
  - 2026-10-29 lilly:10q：“Orna Therapeutics, Inc. (Orna) | | | ORN-252, CD19 targeting in vivo CAR-T therapy designed to treat B cell-driven autoimmune diseases | | | May 2026 | | | | | | Phase 1” [原文](https://www.sec.gov/Archives/edgar/data/59478/000005947826000108/lly-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `3a07eee6` **Tirzepatide：“Cardiovascular outcomes in type 2 diabetes”（在研）和“reduce cardiovascular risk in type 2 diabetes”（已上市）可能是同一个适应证**
  - 2023-11-02 lilly:10q：“Cardiovascular outcomes in type 2 diabetes | | | Phase III | | | Phase III trial is ongoing.” [原文](https://www.sec.gov/Archives/edgar/data/59478/000005947823000284/lly-20230930.htm)
  - 2026-10-29 lilly:10q：“Tirzepatide (Mounjaro) | | | The FDA approved tirzepatide to reduce cardiovascular risk in type 2 diabetes.” [原文](https://www.sec.gov/Archives/edgar/data/59478/000005947826000108/lly-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `4c44d536` **Tirzepatide：“Type 2 diabetes”（已上市）和“reduce cardiovascular risk in type 2 diabetes”（已上市）可能是同一个适应证**
  - 2022-02-23 lilly:10k：“Tirzepatide | | | Type 2 diabetes | | | Submitted | | | Submitted in the U.S. using a priority review voucher and in Europe and Japan in 2021.” [原文](https://www.sec.gov/Archives/edgar/data/59478/000005947822000068/lly-20211231.htm)
  - 2026-10-29 lilly:10q：“Tirzepatide (Mounjaro) | | | The FDA approved tirzepatide to reduce cardiovascular risk in type 2 diabetes.” [原文](https://www.sec.gov/Archives/edgar/data/59478/000005947826000108/lly-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）

## 阶段倒退（6）

- [ ] `d2166b4d` **Tagrisso · 2L EGFRm osimertinib-resistant NSCLC：az:20f 的 2024-02-20 写 p3，2025-02-18 写 p2**
  - 2024-02-20 az:20f：“Tagrisso ORCHARD platform study | | EGFR inhibitor + multiple novel oncology therapies | | 2nd-line EGFRm osimertinib-resistant NSCLC | | (PP) Phase II LCM | | |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 2025-02-18 az:20f：“Tagrisso ORCHARD platform study | | EGFR inhibitor + multiple novel oncology therapies | | 2nd-line EGFRm osimertinib-resistant NSCLC | | (PP) Phase II LCM | | |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：多半是读错或换了适应证；看原文后决定是否忽略那一行（ignore-row 裁定）
- [ ] `4caacd12` **ravulizumab · proliferative lupus nephritis：az:20f 的 2024-02-20 写 p3，2025-02-18 写 p2**
  - 2024-02-20 az:20f：“Ultomiris | | anti-complement C5 mAb | | proliferative lupus nephritis or immunoglobulin A nephropathy | | Phase II LCM | | |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 2025-02-18 az:20f：“Ultomiris | | anti-complement C5 mAb | | proliferative lupus nephritis | | Phase II LCM | | |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：多半是读错或换了适应证；看原文后决定是否忽略那一行（ignore-row 裁定）
- [ ] `5f6b5733` **trastuzumab deruxtecan · HER2 mutant tumours：az:20f 的 2024-02-20 写 p3，2025-02-18 写 p2**
  - 2023-02-21 az:20f：“Enhertu DESTINY-PanTumour01 | | HER2 targeting ADC | | HER2 mutant tumours | | (PP) Phase II |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2024-02-20 az:20f：“Enhertu DESTINYPanTumour01 | | HER2 targeting ADC | | HER2 mutant tumours | | (PP) Phase II LCM | | |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 建议：多半是读错或换了适应证；看原文后决定是否忽略那一行（ignore-row 裁定）
- [ ] `f5c64e26` **capivasertib · 1st-line triplet in early relapse/ET resistant locally advanced (inoperable) or metastatic breast cancer：az:20f 的 2024-02-20 写 p3，2025-02-18 写 p1**
  - 2022-02-22 az:20f：“capivasertib + fulvestrant + palbociclib CAPItello-292 | | AKT inhibitor + fulvestrant + CDK4/6 inhibitor | | 1st-line triplet in early relapse/ET resistant locally advanced (inoperable) or metastatic” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2023-02-21 az:20f：“capivasertib + fulvestrant + palbociclib CAPItello-292 | | AKT inhibitor + fulvestrant + CDK4/6 inhibitor | | 1st-line triplet in early relapse/ET resistant locally advanced (inoperable) or metastatic” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 建议：多半是读错或换了适应证；看原文后决定是否忽略那一行（ignore-row 裁定）
- [ ] `932f772b` **capivasertib · prostate cancer：az:20f 的 2024-02-20 写 p3，2025-02-18 写 p2**
  - 2022-02-22 az:20f：“capivasertib | | AKT inhibitor (PP) | | prostate cancer” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2023-02-21 az:20f：“capivasertib | | AKT inhibitor | | | | prostate cancer” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 建议：多半是读错或换了适应证；看原文后决定是否忽略那一行（ignore-row 裁定）
- [ ] `a4ae454d` **tezepelumab · chronic obstructive pulmonary disease：az:20f 的 2024-02-20 写 p3，2025-02-18 写 p2**
  - 2022-02-22 az:20f：“Tezspire (tezepelumab) | | TSLP mAb | | chronic obstructive pulmonary disease | | Phase II (PP) | | | | | | | |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2023-02-21 az:20f：“Tezspire COURSE | | TSLP mAb | | COPD | | (PP) Phase II | |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 建议：多半是读错或换了适应证；看原文后决定是否忽略那一行（ignore-row 裁定）

## 未再列出（44，先列最近的 15 条）

- [ ] `00efa11e` **AZD0486 · follicular lymphoma（p3）在 2026-02-24 的清单里不见了，没看到终止的说法**
  - 2025-02-18 az:20f：“AZD0486 SOUNDTRACK-F1 | | CD19/CD3 next-generation bispecific T-cell engager | | follicular lymphoma | | | | >2026 |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：知道已终止就回复“终止”；换了名字或适应证写法请告诉我新的写法
- [ ] `44637df4` **Andexxa · acute major bleed（p3）在 2026-02-24 的清单里不见了，没看到终止的说法**
  - 2025-02-18 az:20f：“Andexxa | | anti-factor Xa reversal | | acute major bleed | | | | Launched |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：知道已终止就回复“终止”；换了名字或适应证写法请告诉我新的写法
- [ ] `f23f115d` **Fasenra · chronic obstructive pulmonary disease（p3）在 2026-02-24 的清单里不见了，没看到终止的说法**
  - 2025-02-18 az:20f：“Fasenra RESOLUTE | | IL-5R mAb | | chronic obstructive pulmonary disease | | (PP) | | H2 2025 |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：知道已终止就回复“终止”；换了名字或适应证写法请告诉我新的写法
- [ ] `23159ed2` **Imfinzi post-SBRT · Stage I/II NSCLC（p3）在 2026-02-24 的清单里不见了，没看到终止的说法**
  - 2025-02-18 az:20f：“Imfinzi post-SBRT PACIFIC-4 | | PD-L1 mAb post-SBRT | | Stage I/II NSCLC | | (PP) | | 2026 |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：知道已终止就回复“终止”；换了名字或适应证写法请告诉我新的写法
- [ ] `76d204dd` **Imfinzi · neoadjuvant/adjuvant gastric cancer（p3）在 2026-02-24 的清单里不见了，没看到终止的说法**
  - 2025-02-18 az:20f：“Imfinzi + FLOT MATTERHORN | | PD-L1 mAb + CTx | | neoadjuvant/adjuvant gastric cancer | | (PP) | | H2 2025 |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：知道已终止就回复“终止”；换了名字或适应证写法请告诉我新的写法
- [ ] `de1c28d7` **Saphnelo · CLE（p3）在 2026-02-24 的清单里不见了，没看到终止的说法**
  - 2025-02-18 az:20f：“Saphnelo LAVENDER | | type I IFN receptor mAb | | CLE | | (PP) | | >2026 |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：知道已终止就回复“终止”；换了名字或适应证写法请告诉我新的写法
- [ ] `e8ed73d9` **Voydeya · certain adults with PNH as add-on therapy to ravulizumab or eculizumab（p3）在 2026-02-24 的清单里不见了，没看到终止的说法**
  - 2025-02-18 az:20f：“Voydeya17 (danicopan) | | A first-in-class oral, Factor D complement inhibitor for certain adults with PNH as add-on therapy to ravulizumab or eculizumab.” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：知道已终止就回复“终止”；换了名字或适应证写法请告诉我新的写法
- [ ] `9c1363b2` **asfotase alfa · patients with hypophosphatasia（p3）在 2026-02-24 的清单里不见了，没看到终止的说法**
  - 2025-02-18 az:20f：“Strensiq (asfotase alfa) | | A targeted enzyme replacement therapy for patients with hypophosphatasia.” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：知道已终止就回复“终止”；换了名字或适应证写法请告诉我新的写法
- [ ] `2ff21e1f` **camizestrant · ER+/HER2- early breast cancer（p3）在 2026-02-24 的清单里不见了，没看到终止的说法**
  - 2025-02-18 az:20f：“camizestrant +/- abemaciclib CAMBRIA-2 | | selective estrogen receptor degrader + CDK4/6 inhibitor | | ER+/HER2- early breast cancer | | | | >2026 |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：知道已终止就回复“终止”；换了名字或适应证写法请告诉我新的写法
- [ ] `e98c258e` **camizestrant · HR+ HER2- extended adjuvant breast cancer（p3）在 2026-02-24 的清单里不见了，没看到终止的说法**
  - 2025-02-18 az:20f：“camizestrant CAMBRIA-1 | | selective estrogen receptor degrader | | HR+ HER2- extended adjuvant breast cancer | | | | >2026 |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：知道已终止就回复“终止”；换了名字或适应证写法请告诉我新的写法
- [ ] `75a9670d` **capivasertib · 2nd-line and beyond in AI resistant locally advanced (inoperable) or metastatic breast cancer（p3）在 2026-02-24 的清单里不见了，没看到终止的说法**
  - 2025-02-18 az:20f：“Truqap + Faslodex CAPItello-291 | | AKT inhibitor + fulvestrant | | 2nd-line and beyond in AI resistant locally advanced (inoperable) or metastatic breast cancer | | | | Launched |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：知道已终止就回复“终止”；换了名字或适应证写法请告诉我新的写法
- [ ] `3e8082bd` **capivasertib · mCRPC prostate cancer（p3）在 2026-02-24 的清单里不见了，没看到终止的说法**
  - 2025-02-18 az:20f：“Truqap + docetaxel CAPItello-280 | | AKT inhibitor + docetaxel | | mCRPC prostate cancer | | | | 2026 |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：知道已终止就回复“终止”；换了名字或适应证写法请告诉我新的写法
- [ ] `653d80f0` **ceralasertib · NSCLC（p3）在 2026-02-24 的清单里不见了，没看到终止的说法**
  - 2025-02-18 az:20f：“ceralasertib +Imfinzi LATIFY | | ATR inhibitor + PDL-1 mAb | | NSCLC | | | | H2 2025 |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：知道已终止就回复“终止”；换了名字或适应证写法请告诉我新的写法
- [ ] `d0d20dc3` **datopotamab deruxtecan · 2-3L HR+ HER2- breast cancer（p3）在 2026-02-24 的清单里不见了，没看到终止的说法**
  - 2025-02-18 az:20f：“Datroway (datopotamab deruxtecan) TROPION-Breast01 | | TROP2 ADC | | 2-3L HR+ HER2- breast cancer | | (PP) | | Launched |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：知道已终止就回复“终止”；换了名字或适应证写法请告诉我新的写法
- [ ] `6e4b322c` **datopotamab deruxtecan · L NSCLC PD-L1 <50% non-squamous（p3）在 2026-02-24 的清单里不见了，没看到终止的说法**
  - 2025-02-18 az:20f：“Datroway + pembrolizumab TROPION-Lung07 | | TROP2 ADC | | L NSCLC PD-L1 <50% non-squamous | | (PP) | | 2026 |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：知道已终止就回复“终止”；换了名字或适应证写法请告诉我新的写法

## 来源说法不一（3）

- [ ] `12e178ac` **Garetosmab · FOP (EU)：2026-10-30 几个来源说法不同（regeneron:10q filed；regeneron:8k approved）**
  - 2026-10-30 regeneron:10q：“Pasatru (garetosmab)(f) Antibody to Activin A | | | | | | | | | | | | | | | | | | –FOP (EU)” [原文](https://www.sec.gov/Archives/edgar/data/872589/000087258926000034/regn-20260930.htm)
  - 建议：以完整清单为准；需要的话忽略错的那一行
- [ ] `113b18a6` **remibrutinib · Chronic inducible urticaria：2026-02-04 几个来源说法不同（novartis:20f filed；novartis:6k approved）**
  - 2026-02-04 novartis:20f：“LOU064 | | remibrutinib | | BTK inhibitor | | Chronic inducible urticaria | | Immunology | | Oral | | 2023 | | Registration” [原文](https://www.sec.gov/Archives/edgar/data/1114448/000111444826000004/nvs-20251231.htm)
  - 建议：以完整清单为准；需要的话忽略错的那一行
- [ ] `d32a3dc6` **Breztri · asthma：2025-11-06 几个来源说法不同（az:6k approved；az:6k filed）**
  - 2023-02-21 az:20f：“Airsupra (PT010) | | ICS/SABA | | asthma | | (PP) | | Approved” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2024-02-20 az:20f：“Breztri/Trixeo (PT010) KALOS LOGOS | | LABA/LAMA/ICS | | asthma | | | | 2025 |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 建议：以完整清单为准；需要的话忽略错的那一行

## 读取质量（17，先列最近的 15 条）

- [ ] `92aba9a6` **beone:pipeline-pdf 2026-12-07：原文核对丢弃了 24 / 72 行**
  - [beone:pipeline-pdf 2026-12-07](https://beonemedicines.com/wp-content/uploads/2026/11/BeOne-pipeline-4Nov26-Final-.pdf)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `1cb827a1` **regeneron:10q 2026-10-30：原文核对丢弃了 23 / 76 行**
  - [regeneron:10q 2026-10-30](https://www.sec.gov/Archives/edgar/data/872589/000087258926000034/regn-20260930.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `ef18d517` **sinobiopharm:hkex 2026-04-29：原文核对丢弃了 12 / 23 行**
  - [sinobiopharm:hkex 2026-04-29](https://www1.hkexnews.hk/listedco/listconews/sehk/2026/0429/2026042901036.pdf)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `cfcd79cc` **beone:10k 2026-02-26：原文核对丢弃了 27 / 73 行**
  - [beone:10k 2026-02-26](https://www.sec.gov/Archives/edgar/data/1651308/000162828026011946/bgne-20251231.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `a8cba971` **pfizer:10k 2026-02-26：原文核对丢弃了 25 / 53 行**
  - [pfizer:10k 2026-02-26](https://www.sec.gov/Archives/edgar/data/78003/000007800326000026/pfe-20251231.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `440a63f6` **gilead:10k 2026-02-24：原文核对丢弃了 10 / 31 行**
  - [gilead:10k 2026-02-24](https://www.sec.gov/Archives/edgar/data/882095/000088209526000006/gild-20251231.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `982df4ef` **abbvie:10k 2026-02-20：原文核对丢弃了 6 / 18 行**
  - [abbvie:10k 2026-02-20](https://www.sec.gov/Archives/edgar/data/1551152/000155115226000008/abbv-20251231.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `96bd4e3d` **vertex:10k 2026-02-13：原文核对丢弃了 18 / 28 行**
  - [vertex:10k 2026-02-13](https://www.sec.gov/Archives/edgar/data/875320/000087532026000056/vrtx-20251231.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `55732a03` **bms:10k 2026-02-11：原文核对丢弃了 64 / 164 行**
  - [bms:10k 2026-02-11](https://www.sec.gov/Archives/edgar/data/14272/000001427226000004/bmy-20251231.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `956f9b71` **novartis:20f 2026-02-04：原文核对丢弃了 45 / 50 行**
  - [novartis:20f 2026-02-04](https://www.sec.gov/Archives/edgar/data/1114448/000111444826000004/nvs-20251231.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `956f9b71` **novartis:20f 2026-02-04：行数从上一份的 10 条降到 5 条**
  - [novartis:20f 2026-02-04](https://www.sec.gov/Archives/edgar/data/1114448/000111444826000004/nvs-20251231.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `e6c0d06a` **novartis:20f 2025-01-31：原文核对丢弃了 35 / 42 行**
  - [novartis:20f 2025-01-31](https://www.sec.gov/Archives/edgar/data/1114448/000137036825000004/nvs-20241231.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `6c4488f6` **novartis:20f 2024-01-31：原文核对丢弃了 60 / 62 行**
  - [novartis:20f 2024-01-31](https://www.sec.gov/Archives/edgar/data/1114448/000137036824000004/nvs-20231231.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `6c4488f6` **novartis:20f 2024-01-31：行数从上一份的 12 条降到 2 条，没有用它判断“未再列出”**
  - [novartis:20f 2024-01-31](https://www.sec.gov/Archives/edgar/data/1114448/000137036824000004/nvs-20231231.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `b782c163` **novartis:20f 2023-02-01：原文核对丢弃了 49 / 60 行**
  - [novartis:20f 2023-02-01](https://www.sec.gov/Archives/edgar/data/1114448/000137036823000006/nvs-20221231.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）

还有 60 条没列出，见仓库里的 disease_pyramid/research/pipeline/_review.json。
