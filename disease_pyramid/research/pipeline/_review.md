# 管线核对清单

共 39 份原始文件、488 个资产、840 条资产 × 适应证（在研 704、已上市 135、未再列出 0、已终止 1）。

待确认：疑似重复适应证 12；读取质量 6

回复方式：在这个 issue 下评论，一行一条，写编号加处理意见，例如“a1b2c3d4 合并”“e5f6a7b8 不是”“0c1d2e3f 终止”。“合并 / 是同一个”“不是 / 分开 / 保持”会自动转成裁定并重算；其他意见我看到后处理。

## 疑似重复适应证（12）

- [ ] `784185aa` **BREYANZI：“3L+ MCL”（已上市）和“treatment of both relapsed or refractory MCL and relapsed or refractory MZL”（已上市）可能是同一个适应证**
  - 2026-02-11 bms:10k：“BREYANZI --2L+ LBCL --3L+ CLL/SLL --3L+ FL --3L+ MCL --3L+ MZL” [原文](https://www.sec.gov/Archives/edgar/data/14272/000001427226000004/bmy-20251231.htm)
  - 2026-10-29 bms:10q：“Japan's Ministry of Health, Labour and Welfare approval of Breyanzi for the treatment of both relapsed or refractory MCL and relapsed or refractory MZL.” [原文](https://www.sec.gov/Archives/edgar/data/14272/000001427226000024/bmy-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `6966aeb6` **Sofetabart mipitecan：“Platinum-resistant ovarian cancer”（在研）和“platinum-sensitive ovarian cancer”（在研）可能是同一个适应证**
  - 2026-02-12 lilly:10k：“Sofetabart mipitecan (FRα ADC)(3) | | | Platinum-resistant ovarian cancer | | | Phase 3 | | | Phase 3 trial was initiated.” [原文](https://www.sec.gov/Archives/edgar/data/59478/000005947826000013/lly-20251231.htm)
  - 2026-10-29 lilly:10q：“Sofetabart mipitecan(1) | | | A Phase 3 trial was initiated for sofetabart mipitecan for platinum-sensitive ovarian cancer.” [原文](https://www.sec.gov/Archives/edgar/data/59478/000005947826000108/lly-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `3a07eee6` **Tirzepatide：“Cardiovascular outcomes in type 2 diabetes”（在研）和“reduce cardiovascular risk in type 2 diabetes”（已上市）可能是同一个适应证**
  - 2026-02-12 lilly:10k：“Cardiovascular outcomes in type 2 diabetes | | | Submitted | | | Submitted in the U.S.” [原文](https://www.sec.gov/Archives/edgar/data/59478/000005947826000013/lly-20251231.htm)
  - 2026-10-29 lilly:10q：“Tirzepatide (Mounjaro) | | | The FDA approved tirzepatide to reduce cardiovascular risk in type 2 diabetes.” [原文](https://www.sec.gov/Archives/edgar/data/59478/000005947826000108/lly-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `cbbdfa89` **enfortumab vedotin：“Cisplatin-eligible muscle-invasive bladder cancer”（在研）和“MIBC bladder sparing”（在研）可能是同一个适应证**
  - 2026-02-26 pfizer:10k：“Padcev (enfortumab vedotin-ejfv)(a) | | | Cisplatin-eligible muscle-invasive bladder cancer” [原文](https://www.sec.gov/Archives/edgar/data/78003/000007800326000026/pfe-20251231.htm)
  - 2026-11-03 pfizer:10q：“LATE-STAGE CLINICAL PROGRAMS FOR ADDITIONAL USES AND DOSAGE FORMS FOR IN-LINE AND IN-REGISTRATION PRODUCTS | | | Padcev (enfortumab vedotin)(a) | | | MIBC bladder sparing” [原文](https://www.sec.gov/Archives/edgar/data/78003/000007800326000127/pfe-20260927.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `d8241f88` **ritlecitinib：“Vitiligo”（在研）和“Treatment of nonsegmental vitiligo in adults”（在研）可能是同一个适应证**
  - 2026-02-26 pfizer:10k：“Litfulo (ritlecitinib) | | | Vitiligo” [原文](https://www.sec.gov/Archives/edgar/data/78003/000007800326000026/pfe-20251231.htm)
  - 2026-11-03 pfizer:10q：“Litfulo (ritlecitinib) | | | Treatment of nonsegmental vitiligo in adults | | | October 2026 (EU)” [原文](https://www.sec.gov/Archives/edgar/data/78003/000007800326000127/pfe-20260927.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `7d62229e` **Cemdisiran：“Myasthenia gravis”（在研）和“Generalized myasthenia gravis ("gMG")”（在研）可能是同一个适应证**
  - 2026-02-04 regeneron:10k：“Cemdisiran(l) siRNA therapeutic targeting C5 | | | | | | | | | | | | –Myasthenia gravis(c)” [原文](https://www.sec.gov/Archives/edgar/data/872589/000087258926000008/regn-20251231.htm)
  - 2026-10-30 regeneron:10q：“Cemdisiran(k) RNAi therapeutic targeting C5 | | | | | | | | | | | | –Generalized myasthenia gravis ("gMG")(c)” [原文](https://www.sec.gov/Archives/edgar/data/872589/000087258926000034/regn-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `97955add` **Cemdisiran：“Myasthenia gravis”（在研）和“gMG (U.S. and EU)”（在研）可能是同一个适应证**
  - 2026-02-04 regeneron:10k：“Cemdisiran(l) siRNA therapeutic targeting C5 | | | | | | | | | | | | –Myasthenia gravis(c)” [原文](https://www.sec.gov/Archives/edgar/data/872589/000087258926000008/regn-20251231.htm)
  - 2026-10-30 regeneron:10q：“–gMG (U.S. and EU)” [原文](https://www.sec.gov/Archives/edgar/data/872589/000087258926000034/regn-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `29b01197` **Garetosmab：“FOP (U.S. and EU)”（在研）和“FOP (EU)”（在研）可能是同一个适应证**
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
- [ ] `c9b3b721` **povetacicept：“IgAN”（在研）和“adults with IgAN”（在研）可能是同一个适应证**
  - 2026-02-13 vertex:10k：“We completed enrollment in RAINIER, the global Phase 3 pivotal trial of povetacicept versus placebo in people with IgAN.” [原文](https://www.sec.gov/Archives/edgar/data/875320/000087532026000056/vrtx-20251231.htm)
  - 2026-11-03 vertex:10q：“Povetacicept is under review for accelerated approval for adults with IgAN in Saudi Arabia, and the Saudi Food and Drug Authority has granted Breakthrough designation to povetacicept.” [原文](https://www.sec.gov/Archives/edgar/data/875320/000087532026000291/vrtx-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）
- [ ] `41f407ea` **suzetrigine：“a common form of peripheral neuropathic pain”（在研）和“a form of peripheral neuropathic pain”（在研）可能是同一个适应证**
  - 2026-02-13 vertex:10k：“We previously initiated the first Phase 3 clinical trial evaluating suzetrigine for the treatment of people with diabetic peripheral neuropathy (“DPN”), a common form of peripheral neuropathic pain, a” [原文](https://www.sec.gov/Archives/edgar/data/875320/000087532026000056/vrtx-20251231.htm)
  - 2026-11-03 vertex:10q：“We expect to complete enrollment in both Phase 3 clinical trials evaluating suzetrigine in diabetic peripheral neuropathy, a form of peripheral neuropathic pain, by the end of 2026 and expect to share” [原文](https://www.sec.gov/Archives/edgar/data/875320/000087532026000291/vrtx-20260930.htm)
  - 建议：是同一个就回复“合并”；治疗线、人群不同就回复“不是”（以后不再提示）

## 读取质量（6）

- [ ] `982df4ef` **abbvie:10k 2026-02-20：原文核对丢弃了 6 / 18 行**
  - [abbvie:10k 2026-02-20](https://www.sec.gov/Archives/edgar/data/1551152/000155115226000008/abbv-20251231.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `55732a03` **bms:10k 2026-02-11：原文核对丢弃了 64 / 164 行**
  - [bms:10k 2026-02-11](https://www.sec.gov/Archives/edgar/data/14272/000001427226000004/bmy-20251231.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `440a63f6` **gilead:10k 2026-02-24：原文核对丢弃了 10 / 31 行**
  - [gilead:10k 2026-02-24](https://www.sec.gov/Archives/edgar/data/882095/000088209526000006/gild-20251231.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `a8cba971` **pfizer:10k 2026-02-26：原文核对丢弃了 25 / 53 行**
  - [pfizer:10k 2026-02-26](https://www.sec.gov/Archives/edgar/data/78003/000007800326000026/pfe-20251231.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `1cb827a1` **regeneron:10q 2026-10-30：原文核对丢弃了 23 / 76 行**
  - [regeneron:10q 2026-10-30](https://www.sec.gov/Archives/edgar/data/872589/000087258926000034/regn-20260930.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）
- [ ] `96bd4e3d` **vertex:10k 2026-02-13：原文核对丢弃了 18 / 28 行**
  - [vertex:10k 2026-02-13](https://www.sec.gov/Archives/edgar/data/875320/000087532026000056/vrtx-20251231.htm)
  - 建议：检查这份文件的抽取（换了格式、表格没读全）

