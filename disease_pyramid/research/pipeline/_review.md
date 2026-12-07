# 管线核对清单

共 103 份原始文件、648 个资产、1206 条资产 × 适应证（在研 721、已上市 149、未再列出 335、已终止 1）。

待确认：别名冲突 2；疑似同一资产 194；疑似重复适应证 78；阶段倒退 9；未再列出 255；读取质量 7

回复方式：在这个 issue 下评论，一行一条，写编号加处理意见，例如“a1b2c3d4 合并”“e5f6a7b8 不是”“0c1d2e3f 终止”。“合并 / 是同一个”“不是 / 分开 / 保持”会自动转成裁定并重算；其他意见我看到后处理。

## 别名冲突（2）

- [ ] `25e205c7` **datopotamab deruxtecan 的名字被归成一个资产，但对到多个金字塔药物：a_daiichi_datopotamab_deruxtecan_ds_10、datopotamab_deruxtecan**
  - 2022-02-22 az:20f：“datopotamab deruxtecan TROPION-Lung01 | | TROP2 targeting antibody drug conjugate | | 2L+ NSCLC without actionable genomic mutations” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2023-02-21 az:20f：“datopotamab deruxtecan AVANZAR | | TROP2 ADC | | 1st-line NSCLC, squamous and non-squamous 1L NSCLC, TROP2 BM+ | | (PP) | | >2024” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 建议：如果其实是两个药，回复“不是”，我把它们分开
- [ ] `1a493be9` **Tirzepatide 的名字被归成一个资产，但出现了多个通用名：ixekizumab、tirzepatide**
  - 2022-02-23 lilly:10k：“•Tirzepatide has been submitted for regulatory review in the U.S., in Japan, and in certain major European countries as an adjunct to diet and exercise to improve glycemic control in adults with type ” [原文](https://www.sec.gov/Archives/edgar/data/59478/000005947822000068/lly-20211231.htm)
  - 2022-02-23 lilly:10k：“Tirzepatide | | | Type 2 diabetes | | | Submitted | | | Submitted in the U.S. using a priority review voucher and in Europe and Japan in 2021.” [原文](https://www.sec.gov/Archives/edgar/data/59478/000005947822000068/lly-20211231.htm)
  - 建议：如果其实是两个药，回复“不是”，我把它们分开

## 疑似同一资产（194）

- [ ] `3558626d` **ALXN1820（最后出现 2023-02-21）可能改名成了 AZD5492（首次出现 2025-02-18）：都有“haematology”**
  - 2023-02-21 az:20f：“ALXN1820 | | anti-properdin bi-specific | | | | haematology” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2025-02-18 az:20f：“AZD5492 | | CD20 TITAN T cell engager | | | | haematology |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `ffa51759` **ALXN2050（最后出现 2024-02-20）可能改名成了 eculizumab（首次出现 2025-02-18）：都有“paroxysmal nocturnal haemoglobinuria”**
  - 2023-02-21 az:20f：“vemircopan | | oral factor D inhibitor | | | | paroxysmal nocturnal haemoglobinuria” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2025-02-18 az:20f：“Soliris (eculizumab) | | A C5 complement inhibitor for the treatment of paroxysmal nocturnal haemoglobinuria, atypical haemolytic uraemic syndrome, generalised myasthenia gravis and neuromyelitis opti” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `3774c650` **AZD0022（最后出现 2025-02-18）可能改名成了 AZD0240（首次出现 2026-02-24）：都有“solid tumours”**
  - 2025-02-18 az:20f：“AZD0022 | | KRas G12D inhibitor | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 2026-02-24 az:20f：“AZD0240 | | KRAS G12D armoured TCR-T | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `de58471c` **AZD0022（最后出现 2025-02-18）可能改名成了 AZD4360（首次出现 2026-02-24）：都有“solid tumours”**
  - 2025-02-18 az:20f：“AZD0022 | | KRas G12D inhibitor | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 2026-02-24 az:20f：“AZD4360 | | CLDN18.2 TOP1i ADC | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `850abc68` **AZD0022（最后出现 2025-02-18）可能改名成了 AZD6750（首次出现 2026-02-24）：都有“solid tumours”**
  - 2025-02-18 az:20f：“AZD0022 | | KRas G12D inhibitor | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 2026-02-24 az:20f：“AZD6750 | | CD8-guided IL2 | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `7e4563d5` **AZD0022（最后出现 2025-02-18）可能改名成了 AZD9793（首次出现 2026-02-24）：都有“solid tumours”**
  - 2025-02-18 az:20f：“AZD0022 | | KRas G12D inhibitor | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 2026-02-24 az:20f：“AZD9793 | | GPC3 T-cell engager | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `27209c41` **AZD0022（最后出现 2025-02-18）可能改名成了 tilatamig samrotecan（首次出现 2026-02-24）：都有“solid tumours”**
  - 2025-02-18 az:20f：“AZD0022 | | KRas G12D inhibitor | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 2026-02-24 az:20f：“tilatamig samrotecan | | EGFR/cMET TOP1i ADC | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `34069180` **AZD0233（最后出现 2025-02-18）可能改名成了 AZD4063（首次出现 2026-02-24）：都有“R14del dilated cardiomyopathy”**
  - 2025-02-18 az:20f：“AZD0233 | | CX3CR1 | | | | dilated cardiomyopathy |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 2026-02-24 az:20f：“AZD4063 | | PLN | | | | R14del dilated cardiomyopathy |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `74f86d6f` **AZD0466（最后出现 2023-02-21）可能改名成了 AZD2962（首次出现 2026-02-24）：都有“haematological malignancies”**
  - 2023-02-21 az:20f：“AZD0466 | | BCL2/xL | | (PP) | | haematological malignancies” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2026-02-24 az:20f：“AZD2962 | | IRAK4 inhibitor | | | | haematological malignancies |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `e0e73d87` **AZD0466（最后出现 2023-02-21）可能改名成了 AZD3632（首次出现 2026-02-24）：都有“haematological malignancies”**
  - 2023-02-21 az:20f：“AZD0466 | | BCL2/xL | | (PP) | | haematological malignancies” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2026-02-24 az:20f：“AZD3632 | | MENIN inhibitor | | | | haematological malignancies |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `a4ebd2e7` **AZD0466（最后出现 2023-02-21）可能改名成了 sabestomig（首次出现 2024-02-20）：都有“haematological malignancies”**
  - 2023-02-21 az:20f：“AZD0466 | | BCL2/xL | | (PP) | | haematological malignancies” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2024-02-20 az:20f：“sabestomig | | PD-1/TIM3 bispecific mAb | | solid tumours (Phase II), haematological malignancies (Phase I) | | solid tumours, haematological malignancies |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `380c6715` **AZD0486（最后出现 2025-02-18）可能改名成了 AZD4512（首次出现 2026-02-24）：都有“relapsed/refractory B-cell non-Hodgkin lymphoma”**
  - 2025-02-18 az:20f：“AZD0486 | | CD19-CD3 TCE | | | | r/r B-cell non-Hodgkin lymphoma |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 2026-02-24 az:20f：“AZD4512 | | CD22 TOP1i ADC | | Modular Ph I/II open-label multi-center study | | relapsed/refractory B-cell non-Hodgkin lymphoma |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `194d0af4` **AZD0486（最后出现 2025-02-18）可能改名成了 surovatamig（首次出现 2026-02-24）：都有“r/r B-cell non-Hodgkin lymphoma”**
  - 2025-02-18 az:20f：“AZD0486 | | CD19-CD3 TCE | | | | r/r B-cell non-Hodgkin lymphoma |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 2026-02-24 az:20f：“surovatamig | | CD19/CD3 T-cell engager | | | | r/r B-cell non-Hodgkin lymphoma |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `753d1feb` **AZD0780（最后出现 2025-02-18）可能改名成了 AZD4954（首次出现 2026-02-24）：都有“dyslipidaemia”**
  - 2025-02-18 az:20f：“AZD0780 | | PCSK9 | | | | dyslipidaemia |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 2026-02-24 az:20f：“AZD4954 | | Lp(a) inhibitor | | | | dyslipidaemia |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `ed8748a1` **AZD0780（最后出现 2025-02-18）可能改名成了 laroprovstat（首次出现 2026-02-24）：都有“dyslipidaemia”**
  - 2025-02-18 az:20f：“AZD0780 | | PCSK9 | | | | dyslipidaemia |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 2026-02-24 az:20f：“laroprovstat AZURE | | PCSK9 inhibitor | | | | dyslipidaemia | | 2027 |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `203f0937` **AZD1402（最后出现 2023-02-21）可能改名成了 tozorakimab FRONTIER 3（首次出现 2024-02-20）：都有“asthma”**
  - 2023-02-21 az:20f：“elarekibep (AZD1402) | | inhaled IL-4Ra | | (PP) | | asthma” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2024-02-20 az:20f：“tozorakimab FRONTIER 3 | | IL-33 mAb | | | | asthma |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `a4c833e9` **AZD2373（最后出现 2025-02-18）可能改名成了 opemalirsen（首次出现 2026-02-24）：都有“nephropathy”**
  - 2024-02-20 az:20f：“AZD2373 | | podocyte health | | | | nephropathy |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 2026-02-24 az:20f：“opemalirsen | | podocyte health | | | | nephropathy |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `f5e52b3d` **AZD3366（最后出现 2023-02-21）可能改名成了 AZD1705（首次出现 2025-02-18）：都有“cardiovascular disease”**
  - 2023-02-21 az:20f：“AZD3366 | | CD39L3 | | | | cardiovascular disease” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2025-02-18 az:20f：“AZD1705 | | lipid lowering | | | | cardiovascular disease |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `2887f3d6` **AZD4573（最后出现 2023-02-21）可能改名成了 AZD2962（首次出现 2026-02-24）：都有“haematological malignancies”**
  - 2023-02-21 az:20f：“AZD4573 | | CDK9 inhibitor | | | | haematological malignancies” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2026-02-24 az:20f：“AZD2962 | | IRAK4 inhibitor | | | | haematological malignancies |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `a07c6d5e` **AZD4573（最后出现 2023-02-21）可能改名成了 AZD3632（首次出现 2026-02-24）：都有“haematological malignancies”**
  - 2023-02-21 az:20f：“AZD4573 | | CDK9 inhibitor | | | | haematological malignancies” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2026-02-24 az:20f：“AZD3632 | | MENIN inhibitor | | | | haematological malignancies |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `ddb74e0d` **AZD4573（最后出现 2023-02-21）可能改名成了 sabestomig（首次出现 2024-02-20）：都有“haematological malignancies”**
  - 2023-02-21 az:20f：“AZD4573 | | CDK9 inhibitor | | | | haematological malignancies” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2024-02-20 az:20f：“sabestomig | | PD-1/TIM3 bispecific mAb | | solid tumours (Phase II), haematological malignancies (Phase I) | | solid tumours, haematological malignancies |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `2625804d` **AZD5055（最后出现 2024-02-20）可能改名成了 AZD8965（首次出现 2025-02-18）：都有“idiopathic pulmonary fibrosis”**
  - 2024-02-20 az:20f：“AZD5055 | | porcupine inhibitor | | | | idiopathic pulmonary fibrosis |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 2025-02-18 az:20f：“AZD8965 | | inhibition of arginase enzyme | | | | idiopathic pulmonary fibrosis |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `2ef97f1c` **AZD6422（最后出现 2025-02-18）可能改名成了 AZD0240（首次出现 2026-02-24）：都有“solid tumours”**
  - 2025-02-18 az:20f：“AZD6422 | | CLDN18.2 CAR-T | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 2026-02-24 az:20f：“AZD0240 | | KRAS G12D armoured TCR-T | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `a71d4b6c` **AZD6422（最后出现 2025-02-18）可能改名成了 AZD4360（首次出现 2026-02-24）：都有“solid tumours”**
  - 2025-02-18 az:20f：“AZD6422 | | CLDN18.2 CAR-T | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 2026-02-24 az:20f：“AZD4360 | | CLDN18.2 TOP1i ADC | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `8cba36fe` **AZD6422（最后出现 2025-02-18）可能改名成了 AZD6750（首次出现 2026-02-24）：都有“solid tumours”**
  - 2025-02-18 az:20f：“AZD6422 | | CLDN18.2 CAR-T | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 2026-02-24 az:20f：“AZD6750 | | CD8-guided IL2 | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `46757322` **AZD6422（最后出现 2025-02-18）可能改名成了 AZD9793（首次出现 2026-02-24）：都有“solid tumours”**
  - 2025-02-18 az:20f：“AZD6422 | | CLDN18.2 CAR-T | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 2026-02-24 az:20f：“AZD9793 | | GPC3 T-cell engager | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `3331abb0` **AZD6422（最后出现 2025-02-18）可能改名成了 tilatamig samrotecan（首次出现 2026-02-24）：都有“solid tumours”**
  - 2025-02-18 az:20f：“AZD6422 | | CLDN18.2 CAR-T | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 2026-02-24 az:20f：“tilatamig samrotecan | | EGFR/cMET TOP1i ADC | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `c88a3ec5` **AZD7648（最后出现 2022-02-22）可能改名成了 AZD0022（首次出现 2025-02-18）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2025-02-18 az:20f：“AZD0022 | | KRas G12D inhibitor | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `281dc220` **AZD7648（最后出现 2022-02-22）可能改名成了 AZD0240（首次出现 2026-02-24）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2026-02-24 az:20f：“AZD0240 | | KRAS G12D armoured TCR-T | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `0fa31e0c` **AZD7648（最后出现 2022-02-22）可能改名成了 AZD2068（首次出现 2025-02-18）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2025-02-18 az:20f：“AZD2068 | | EGFR cMET radioconjugate | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `092eab11` **AZD7648（最后出现 2022-02-22）可能改名成了 AZD3470（首次出现 2024-02-20）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2024-02-20 az:20f：“AZD3470 | | PRMT5 inhibitor | | | | classic Hodgkin lymphoma, solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `9d4e4dcc` **AZD7648（最后出现 2022-02-22）可能改名成了 AZD4360（首次出现 2026-02-24）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2026-02-24 az:20f：“AZD4360 | | CLDN18.2 TOP1i ADC | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `671a3a27` **AZD7648（最后出现 2022-02-22）可能改名成了 AZD5863（首次出现 2024-02-20）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2024-02-20 az:20f：“AZD5863 | | CLDN18.2 x CD3 bi-specific antibody (HBM7022) | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `56a16689` **AZD7648（最后出现 2022-02-22）可能改名成了 AZD6422（首次出现 2024-02-20）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2024-02-20 az:20f：“AZD6422 | | CLDN18.2 CAR-T | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `d589aaa4` **AZD7648（最后出现 2022-02-22）可能改名成了 AZD6750（首次出现 2026-02-24）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2026-02-24 az:20f：“AZD6750 | | CD8-guided IL2 | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `3503ff5b` **AZD7648（最后出现 2022-02-22）可能改名成了 AZD8421（首次出现 2024-02-20）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2024-02-20 az:20f：“AZD8421 | | CDK2 inhibitor | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `54c72652` **AZD7648（最后出现 2022-02-22）可能改名成了 AZD8853（首次出现 2023-02-21）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2023-02-21 az:20f：“AZD8853 | | GDF-15 | | | | solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `261c1475` **AZD7648（最后出现 2022-02-22）可能改名成了 AZD9592（首次出现 2023-02-21）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2023-02-21 az:20f：“AZD9592 | | EGFR/cMET | | | | solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `8d50452a` **AZD7648（最后出现 2022-02-22）可能改名成了 AZD9793（首次出现 2026-02-24）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2026-02-24 az:20f：“AZD9793 | | GPC3 T-cell engager | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `7349a76e` **AZD7648（最后出现 2022-02-22）可能改名成了 NT-112（首次出现 2025-02-18）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2026-02-24 az:20f：“NT-112 | | KRAS G12D armoured TCR-T | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `8bec4a0a` **AZD7648（最后出现 2022-02-22）可能改名成了 NT-125（首次出现 2024-02-20）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2024-02-20 az:20f：“NT-125 | | autologous, fully-individualised, multi-specific TCR-T targeting neoantigens | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `262e41a8` **AZD7648（最后出现 2022-02-22）可能改名成了 NT-175（首次出现 2024-02-20）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2024-02-20 az:20f：“NT-175 | | TGFBR2 KO armoured TCR-T targeting TP53 R175H/HLA-A*02:01 | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `f644cd19` **AZD7648（最后出现 2022-02-22）可能改名成了 puxitatug samrotecan（首次出现 2023-02-21）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2023-02-21 az:20f：“AZD8205 | | B7-H4 targeting ADC | | | | solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `3e388b9a` **AZD7648（最后出现 2022-02-22）可能改名成了 sabestomig（首次出现 2024-02-20）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2024-02-20 az:20f：“sabestomig | | PD-1/TIM3 bispecific mAb | | solid tumours (Phase II), haematological malignancies (Phase I) | | solid tumours, haematological malignancies |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `d9a1c878` **AZD7648（最后出现 2022-02-22）可能改名成了 sonesitatug vedotin（首次出现 2024-02-20）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2024-02-20 az:20f：“AZD0901 | | CLDN18.2 MMAE ADC | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `39ddf2ed` **AZD7648（最后出现 2022-02-22）可能改名成了 tilatamig samrotecan（首次出现 2026-02-24）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2026-02-24 az:20f：“tilatamig samrotecan | | EGFR/cMET TOP1i ADC | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `3febeaba` **AZD7648（最后出现 2022-02-22）可能改名成了 torvutatug samrotecan（首次出现 2024-02-20）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2026-02-24 az:20f：“torvutatug samrotecan (AZD5335) | | anti-FRα TOP1i ADC | | | | ovarian cancer, solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `16529243` **AZD7648（最后出现 2022-02-22）可能改名成了 volrustomig（首次出现 2023-02-21）：都有“solid tumours”**
  - 2022-02-22 az:20f：“AZD7648 | | DNAPK (PP) | | haematological and solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465922025720/azn-20211231x20f.htm)
  - 2023-02-21 az:20f：“volrustomig | | PD-1/CTLA-4 bispecific mAb | | | | solid tumours” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `d5deae06` **AZD7789（最后出现 2023-02-21）可能改名成了 AZD0022（首次出现 2025-02-18）：都有“solid tumours”**
  - 2023-02-21 az:20f：“AZD7789 | | PD1/TIM3 bispecific mAb | | | | solid tumours, haematological malignancies” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2025-02-18 az:20f：“AZD0022 | | KRas G12D inhibitor | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `c31071f7` **AZD7789（最后出现 2023-02-21）可能改名成了 AZD0240（首次出现 2026-02-24）：都有“solid tumours”**
  - 2023-02-21 az:20f：“AZD7789 | | PD1/TIM3 bispecific mAb | | | | solid tumours, haematological malignancies” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2026-02-24 az:20f：“AZD0240 | | KRAS G12D armoured TCR-T | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `d2c9e1a8` **AZD7789（最后出现 2023-02-21）可能改名成了 AZD2068（首次出现 2025-02-18）：都有“solid tumours”**
  - 2023-02-21 az:20f：“AZD7789 | | PD1/TIM3 bispecific mAb | | | | solid tumours, haematological malignancies” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2025-02-18 az:20f：“AZD2068 | | EGFR cMET radioconjugate | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465925014750/azn-20241231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `b13f994c` **AZD7789（最后出现 2023-02-21）可能改名成了 AZD2962（首次出现 2026-02-24）：都有“haematological malignancies”**
  - 2023-02-21 az:20f：“AZD7789 | | PD1/TIM3 bispecific mAb | | | | solid tumours, haematological malignancies” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2026-02-24 az:20f：“AZD2962 | | IRAK4 inhibitor | | | | haematological malignancies |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `7cc0ea2f` **AZD7789（最后出现 2023-02-21）可能改名成了 AZD3470（首次出现 2024-02-20）：都有“solid tumours”**
  - 2023-02-21 az:20f：“AZD7789 | | PD1/TIM3 bispecific mAb | | | | solid tumours, haematological malignancies” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2024-02-20 az:20f：“AZD3470 | | PRMT5 inhibitor | | | | classic Hodgkin lymphoma, solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `389de65f` **AZD7789（最后出现 2023-02-21）可能改名成了 AZD3632（首次出现 2026-02-24）：都有“haematological malignancies”**
  - 2023-02-21 az:20f：“AZD7789 | | PD1/TIM3 bispecific mAb | | | | solid tumours, haematological malignancies” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2026-02-24 az:20f：“AZD3632 | | MENIN inhibitor | | | | haematological malignancies |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `6a43a135` **AZD7789（最后出现 2023-02-21）可能改名成了 AZD4360（首次出现 2026-02-24）：都有“solid tumours”**
  - 2023-02-21 az:20f：“AZD7789 | | PD1/TIM3 bispecific mAb | | | | solid tumours, haematological malignancies” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2026-02-24 az:20f：“AZD4360 | | CLDN18.2 TOP1i ADC | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `1bd4a388` **AZD7789（最后出现 2023-02-21）可能改名成了 AZD5863（首次出现 2024-02-20）：都有“solid tumours”**
  - 2023-02-21 az:20f：“AZD7789 | | PD1/TIM3 bispecific mAb | | | | solid tumours, haematological malignancies” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2024-02-20 az:20f：“AZD5863 | | CLDN18.2 x CD3 bi-specific antibody (HBM7022) | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `333a2608` **AZD7789（最后出现 2023-02-21）可能改名成了 AZD6422（首次出现 2024-02-20）：都有“solid tumours”**
  - 2023-02-21 az:20f：“AZD7789 | | PD1/TIM3 bispecific mAb | | | | solid tumours, haematological malignancies” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2024-02-20 az:20f：“AZD6422 | | CLDN18.2 CAR-T | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”
- [ ] `29526d33` **AZD7789（最后出现 2023-02-21）可能改名成了 AZD6750（首次出现 2026-02-24）：都有“solid tumours”**
  - 2023-02-21 az:20f：“AZD7789 | | PD1/TIM3 bispecific mAb | | | | solid tumours, haematological malignancies” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465923023818/azn-20221231x20f.htm)
  - 2026-02-24 az:20f：“AZD6750 | | CD8-guided IL2 | | | | solid tumours |” [原文](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/azn-20251231x20f.htm)
  - 建议：是同一个就回复“合并”，不是就回复“不是”

## 疑似重复适应证（78）


## 阶段倒退（9）


## 未再列出（255）


## 读取质量（7）


还有 485 条没列出，见仓库里的 disease_pyramid/research/pipeline/_review.json。
