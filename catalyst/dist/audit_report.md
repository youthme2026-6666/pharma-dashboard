# 催化剂 · 静态排查报告

读 `dist/catalysts.json`（数据截至 2026-12-14），每家公司、每个药、每个产品都过一遍；只报告，不改数据。

| 归类 | 检查项 | 条数 |
|---|---|---|
| 材料没找到 | 三期 / 已申报药没有接下来的揭晓（`no_event`） | 20 |
| 材料不全 | 财报产品对不上药（`prod_unlinked`） | 229 |
| 材料不全 | 药物库阶段落后（公司申报更靠后或已批准）（`phase_mismatch`） | 14 |
| 计算 / 渲染 | 治疗方案混进药物清单（`regimen`） | 0 |
| 计算 / 渲染 | 资产名残留商标符号或半个括号（`mark`） | 0 |
| 提示 | 已上市药一条揭晓都没有（`no_event_appr`） | 152 |
| 提示 | 研发代号标成已上市（`approved_code`） | 3 |

## 材料没找到 · 三期 / 已申报药没有接下来的揭晓（20）
- **AZN 阿斯利康**（3）：已申报药“anselamimab”（CAEL-101）没有接下来的读出、递交或审批 `#companies/c-azn/d-a_az_cael_101`；III 期药“cliramitug”（ALXN2220）没有接下来的读出、递交或审批 `#companies/c-azn/d-a_az_alxn2220`；III 期药“eneboparatide”（AZP-3601）没有接下来的读出、递交或审批 `#companies/c-azn/d-a_az_azp_3601`
- **IONS Ionis**（3）：III 期药“salanersen”（ION306 / BIIB115）没有接下来的读出、递交或审批 `#companies/c-ions/d-a_ionis_ion306_biib115`；III 期药“sefaxersen”（IONIS-FB-LRx）没有接下来的读出、递交或审批 `#companies/c-ions/d-a_ionis_ionis_fb_lrx`；III 期药“ulefnersen”（ION363）没有接下来的读出、递交或审批 `#companies/c-ions/d-a_ionis_ion363`
- **NVO 诺和诺德**（2）：III 期药“coramitug”（）没有接下来的读出、递交或审批 `#companies/c-nvo/d-a_novo_coramitug`；III 期药“efruxifermin”（）没有接下来的读出、递交或审批 `#companies/c-nvo/d-a_novo_efruxifermin`
- **NOVN 诺华**（2）：III 期药“del-brax”（DWH213）没有接下来的读出、递交或审批 `#companies/c-novn/d-a_novartis_dwh213`；III 期药“del-desiran”（EWF980）没有接下来的读出、递交或审批（最近一次已揭晓 2026-09-08） `#companies/c-novn/d-a_novartis_ewf980`
- **LLY 礼来**（1）：III 期药“ixoberogene soroparvovec”（LY5389922 / Ixo-Vec）没有接下来的读出、递交或审批 `#companies/c-lly/d-a_lilly_ly5389922_ixo_vec`
- **MRK 默沙东**（1）：III 期药“remigromig”（MK-3000）没有接下来的读出、递交或审批 `#companies/c-mrk/d-a_merck_mk_3000`
- **JNJ 强生**（1）：III 期药“erdafitinib intravesical delivery system”（erda-iDRS）没有接下来的读出、递交或审批 `#companies/c-jnj/d-a_jnj_erda_idrs`
- **VRTX 福泰制药**（1）：III 期药“atumelnant”（CRN04894）没有接下来的读出、递交或审批 `#companies/c-vrtx/d-a_vertex_crn04894`
- **ROG 罗氏**（1）：III 期药“vamikibart”（RG6179）没有接下来的读出、递交或审批 `#companies/c-rog/d-a_roche_rg6179`
- **TAK 武田**（1）：III 期药“arcotatug tavatecan”（TAK-921 / IBI343）没有接下来的读出、递交或审批 `#companies/c-tak/d-a_takeda_tak_921_ibi343`
- **BNTX BioNTech**（1）：III 期药“elfetabart drozuntecan”（BNT324 / DB-1311）没有接下来的读出、递交或审批 `#companies/c-bntx/d-a_biontech_bnt324_db_1311`
- **600276.SH 恒瑞医药**（1）：III 期药“口服瑞普泊肽”（oral ribupatide / HRS9531-T / KAI-9531-T）没有接下来的读出、递交或审批 `#companies/c-600276.sh/d-oral_ribupatide`
- **MRNA Moderna**（1）：已申报药“流感/新冠联合疫苗”（mRNA-1083）没有接下来的读出、递交或审批 `#companies/c-mrna/d-a_m1083`
- **3696.HK 英矽智能**（1）：III 期药“rentosertib”（ISM001-055）没有接下来的读出、递交或审批 `#companies/c-3696.hk/d-a_rentosertib`

## 材料不全 · 财报产品对不上药（229）
- **SNY 赛诺菲**（35）：Influenza, COVID-19 `#companies/c-sny/p-InfluenzaCOVID19`；Polio/pertussis/hib primary and boosters, incl. Heplisav-B `#companies/c-sny/p-PoliopertussishibprimaryandboostersinclHeplisavB`；Beyfortus `#companies/c-sny/p-Beyfortus`；Lantus `#companies/c-sny/p-Lantus`；Meningitis, travel and endemic `#companies/c-sny/p-Meningitistravelandendemic`；Toujeo `#companies/c-sny/p-Toujeo`；ALTUVIIIO `#companies/c-sny/p-ALTUVIIIO`；Fabrazyme `#companies/c-sny/p-Fabrazyme`；Plavix `#companies/c-sny/p-Plavix`；Lovenox `#companies/c-sny/p-Lovenox`；Cerezyme `#companies/c-sny/p-Cerezyme`；Alprolix `#companies/c-sny/p-Alprolix`…
- **MRK 默沙东**（28）：Livestock `#companies/c-mrk/p-Livestock`；Keytruda Qlex `#companies/c-mrk/p-KeytrudaQlex`；ProQuad/M-M-R II/Varivax `#companies/c-mrk/p-ProQuadMMRIIVarivax`；Companion Animal `#companies/c-mrk/p-CompanionAnimal`；Alliance revenue - Lynparza `#companies/c-mrk/p-AlliancerevenueLynparza`；Prevymis `#companies/c-mrk/p-Prevymis`；Welireg `#companies/c-mrk/p-Welireg`；Alliance revenue - Lenvima `#companies/c-mrk/p-Lenvima`；RotaTeq `#companies/c-mrk/p-Rotateq`；Vaxneuvance `#companies/c-mrk/p-Vaxneuvance`；Janumet `#companies/c-mrk/p-Janumet`；Enflonsia `#companies/c-mrk/p-Enflonsia`…
- **GSK GSK**（25）：Trelegy Ellipta `#companies/c-gsk/p-TrelegyEllipta`；Tivicay `#companies/c-gsk/p-Tivicay`；Relvar/Breo Ellipta `#companies/c-gsk/p-RelvarBreoEllipta`；Boostrix `#companies/c-gsk/p-Boostrix`；Triumeq `#companies/c-gsk/p-Triumeq`；Seretide/Advair `#companies/c-gsk/p-SeretideAdvair`；Menveo `#companies/c-gsk/p-Menveo`；Hepatitis `#companies/c-gsk/p-Hepatitis`；Fluarix, FluLaval `#companies/c-gsk/p-FluarixFluLaval`；Juluca `#companies/c-gsk/p-Juluca`；Infanrix, Pediarix `#companies/c-gsk/p-InfanrixPediarix`；Rotarix `#companies/c-gsk/p-Rotarix`…
- **AZN 阿斯利康**（19）：Symbicort `#companies/c-azn/p-Symbicort`；Strensiq `#companies/c-azn/p-Strensiq`；Crestor `#companies/c-azn/p-Crestor`；Zoladex `#companies/c-azn/p-Zoladex`；舒立瑞 `#companies/c-azn/p-Soliris`；Lokelma `#companies/c-azn/p-Lokelma`；Seloken `#companies/c-azn/p-Seloken`；FluMist `#companies/c-azn/p-Flumist`；Pulmicort `#companies/c-azn/p-Pulmicort`；英卓凡 `#companies/c-azn/p-Imjudo`；Brilinta `#companies/c-azn/p-Brilinta`；Roxadustat `#companies/c-azn/p-Roxadustat`…
- **NVO 诺和诺德**（17）：Wegovy pill `#companies/c-nvo/p-Wegovypill`；Long-acting insulin `#companies/c-nvo/p-Longactinginsulin`；Fast-acting insulin `#companies/c-nvo/p-Fastactinginsulin`；Rare blood disorders `#companies/c-nvo/p-Rareblooddisorders`；Premix insulin `#companies/c-nvo/p-Premixinsulin`；Rare endocrine disorders `#companies/c-nvo/p-RareEndocrineDisorders`；Human insulin `#companies/c-nvo/p-HumanInsulin`；Tresiba `#companies/c-nvo/p-Tresiba`；Xultophy `#companies/c-nvo/p-Xultophy`；Levemir `#companies/c-nvo/p-Levemir`；Ryzodeg `#companies/c-nvo/p-Ryzodeg`；NovoMix And NovoLog Mix `#companies/c-nvo/p-NovoMixAndNovoLogMix`…
- **LLY 礼来**（15）：拓咨 `#companies/c-lly/p-Taltz`；优泌乐 `#companies/c-lly/p-Humalog`；Cyramza `#companies/c-lly/p-Cyramza`；Erbitux `#companies/c-lly/p-Erbitux`；Emgality `#companies/c-lly/p-Emgality`；Humulin `#companies/c-lly/p-Humulin`；Basaglar `#companies/c-lly/p-Basaglar`；Cialis `#companies/c-lly/p-Cialis`；Forteo `#companies/c-lly/p-Forteo`；Trajenta `#companies/c-lly/p-Trajenta`；爱优特 `#companies/c-lly/p-Elunate`；Alimta `#companies/c-lly/p-Alimta`…
- **NOVN 诺华**（14）：Ilaris `#companies/c-novn/p-Ilaris`；Tafinlar + Mekinist `#companies/c-novn/p-TafinlarMekinist`；Jakavi `#companies/c-novn/p-Jakavi`；Leqvio `#companies/c-novn/p-Leqvio`；Xolair `#companies/c-novn/p-Xolair`；Sandostatin Group `#companies/c-novn/p-Sandostatin`；Exforge Group `#companies/c-novn/p-ExforgeGroup`；Promacta/Revolade `#companies/c-novn/p-PromactaRevolade`；Diovan Group `#companies/c-novn/p-DiovanGroup`；Myfortic `#companies/c-novn/p-Myfortic`；Lucentis `#companies/c-novn/p-Lucentis`；Vanrafia `#companies/c-novn/p-Vanrafia`…
- **JNJ 强生**（11）：Oncology `#companies/c-jnj/p-Oncology`；Immunology `#companies/c-jnj/p-Immunology`；Surgery `#companies/c-jnj/p-Surgery`；Neuroscience `#companies/c-jnj/p-Neuroscience`；Orthopaedics `#companies/c-jnj/p-Orthopaedics`；ELECTROPHYSIOLOGY `#companies/c-jnj/p-Electrophysiology`；Vision `#companies/c-jnj/p-Vision`；Pulmonary Hypertension `#companies/c-jnj/p-PulmonaryHypertension`；Infectious Diseases `#companies/c-jnj/p-InfectiousDiseases`；ABIOMED `#companies/c-jnj/p-Abiomed`；Shockwave `#companies/c-jnj/p-Shockwave`
- **ABBV 艾伯维**（9）：Imbruvica `#companies/c-abbv/p-Imbruvica`；Ubrelvy `#companies/c-abbv/p-Ubrelvy`；Linzess/Constella `#companies/c-abbv/p-LinzessConstella`；Mavyret `#companies/c-abbv/p-MAVYRET`；Juvederm Collection `#companies/c-abbv/p-JuvedermCollection`；Duodopa `#companies/c-abbv/p-Duodopa`；Alphagan/Combigan `#companies/c-abbv/p-AlphaganCombigan`；Lumigan/Ganfort `#companies/c-abbv/p-LumiganGanfort`；Ozurdex `#companies/c-abbv/p-Ozurdex`
- **BMRN BioMarin**（8）：VIMIZIM `#companies/c-bmrn/p-VIMIZIM`；GALAFOLD `#companies/c-bmrn/p-GALAFOLD`；NAGLAZYME `#companies/c-bmrn/p-NAGLAZYME`；ALDURAZYME `#companies/c-bmrn/p-ALDURAZYME`；BRINEURA `#companies/c-bmrn/p-BRINEURA`；POMBILITI + OPFOLDA `#companies/c-bmrn/p-POMBILITIOPFOLDA`；KUVAN `#companies/c-bmrn/p-KUVAN`；ROCTAVIAN `#companies/c-bmrn/p-ROCTAVIAN`
- **ZLAB 再鼎医药**（8）：则乐 `#companies/c-zlab/p-Zejula`；VYVGART / VYVGART Hytrulo `#companies/c-zlab/p-VyvgartVyvgartHytrulo`；NUZYRA `#companies/c-zlab/p-Nuzyra`；QINLOCK `#companies/c-zlab/p-Qinlock`；XACDURO `#companies/c-zlab/p-XACDURO`；OPTUNE `#companies/c-zlab/p-Optune`；AUGTYRO `#companies/c-zlab/p-AUGTYRO`；KarXT `#companies/c-zlab/p-KarXT`
- **PFE 辉瑞**（6）：Primary Care `#companies/c-pfe/p-PrimaryCare`；Oncology `#companies/c-pfe/p-Oncology`；Specialty Care `#companies/c-pfe/p-SpecialtyCare`；Hospital and Biosimilars `#companies/c-pfe/p-HospitalAndBiosimilars`；Pfizer CentreOne `#companies/c-pfe/p-PfizerCentreOne`；Pfizer Ignite `#companies/c-pfe/p-PfizerIgnite`
- **AMGN 安进**（6）：ENBREL `#companies/c-amgn/p-Enbrel`；BLINCYTO `#companies/c-amgn/p-BLINCYTO`；KRYSTEXXA `#companies/c-amgn/p-KRYSTEXXA`；Vectibix `#companies/c-amgn/p-Vectibix`；KYPROLIS `#companies/c-amgn/p-KYPROLIS`；Aranesp `#companies/c-amgn/p-Aranesp`
- **GILD 吉利德**（5）：Genvoya `#companies/c-gild/p-HIVProductsGenvoya`；Odefsey `#companies/c-gild/p-HIVProductsOdefsey`；Livdelzi `#companies/c-gild/p-LiverDiseaseProductsLivdelzi`；AmBisome `#companies/c-gild/p-OtherProductsAmBisome`；Tecartus `#companies/c-gild/p-CellTherapyProductsTecartus`
- **IONS Ionis**（4）：DAWNZERA Sales, Net `#companies/c-ions/p-DawnzeraSalesNet`；TRYNGOLZA Sales, Net `#companies/c-ions/p-TryngolzaSalesNet`；ZANVASTRO Sales, Net `#companies/c-ions/p-ZanvastroSalesNet`；DAWNZERA Sales `#companies/c-ions/p-DAWNZERASales`
- **000661.SZ 长春高新**（4）：基因工程药品\生物类药品 `#companies/c-000661.sz/p-GeneticallyEngineeredBiologicalDrugs`；中成药 `#companies/c-000661.sz/p-TraditionalChinesePatentMedicines`；房地产 `#companies/c-000661.sz/p-RealEstate`；基因工程/生物类药品 `#companies/c-000661.sz/p-GeneticallyEngineeredBiologicalDrugs2`
- **EXEL Exelixis**（2）：CABOMETYX `#companies/c-exel/p-Cabometyx`；COMETRIQ `#companies/c-exel/p-Cometriq`
- **6160.HK 百济神州**（2）：百悦泽 `#companies/c-6160.hk/p-BRUKINSA`；BAITUOWEI `#companies/c-6160.hk/p-BAITUOWEI`
- **MRNA Moderna**（2）：COVID(1) `#companies/c-mrna/p-COVID19`；RSV `#companies/c-mrna/p-RSV`
- **REGN 再生元**（1）：Net product sales `#companies/c-regn/p-Product`
- **SRPT Sarepta**（1）：PMO Products `#companies/c-srpt/p-PmoProducts`
- **9926.HK 康方生物**（1）：Commercial sales `#companies/c-9926.hk/p-CommercialSales`
- **1801.HK 信达生物**（1）：药品销售收入 `#companies/c-1801.hk/p-SalesOfPharmaceuticalProducts`
- **600276.SH 恒瑞医药**（1）：抗肿瘤创新药 `#companies/c-600276.sh/p-InnovativeOncology`
- **1530.HK 三生制药**（1）：生物制药销售 `#companies/c-1530.hk/p-SaleOfBiopharmaceuticals`
- **688180.SH 君实生物**（1）：药品销售 `#companies/c-688180.sh/p-DrugSales`
- **3692.HK 翰森制药**（1）：药品相关销售 `#companies/c-3692.hk/p-PharmaceuticalProductsRelatedSales`
- **9995.HK 荣昌生物**（1）：药品销售 `#companies/c-9995.hk/p-SaleOfMedicalProducts`

## 材料不全 · 药物库阶段落后（公司申报更靠后或已批准）（14）
- **IONS Ionis**（3）：“bepirovirsen”药物库写p3，公司申报最新写approved `#companies/c-ions/d-a_bepirovirsen`；“sefaxersen”药物库写p3，公司申报最新写filed `#companies/c-ions/d-a_ionis_ionis_fb_lrx`；“ulefnersen”药物库写p3，公司申报最新写filed `#companies/c-ions/d-a_ionis_ion363`
- **BMY 百时美施贵宝**（2）：“admilparant”药物库写p3，公司申报最新写filed `#companies/c-bmy/d-a_bms_bms_986278`；“milvexian”药物库写p3，公司申报最新写filed `#companies/c-bmy/d-a_bms_bms_986177`
- **ABBV 艾伯维**（2）：“trenibotulinumtoxinE”药物库写filed，公司申报最新写approved `#companies/c-abbv/d-a_abbvie_trenibote_boey`；“RC148”药物库写p1，公司申报最新写p3 `#companies/c-abbv/d-a_abbvie_abbv_1480`
- **PFE 辉瑞**（1）：“PF-07307405”药物库写p3，公司申报最新写filed `#companies/c-pfe/d-a_pfizer_vla15`
- **VRTX 福泰制药**（1）：“povetacicept”药物库写filed，公司申报最新写approved `#companies/c-vrtx/d-a_vertex_vx_006`
- **AZN 阿斯利康**（1）：“anselamimab”药物库写filed，公司申报最新写approved `#companies/c-azn/d-a_az_cael_101`
- **GSK GSK**（1）：“bepirovirsen”药物库写p3，公司申报最新写filed `#companies/c-gsk/d-a_bepirovirsen`
- **NOVN 诺华**（1）：“pelabresib”药物库写p3，公司申报最新写filed `#companies/c-novn/d-a_novartis_dak539`
- **MRNA Moderna**（1）：“mRNA-3705”药物库写p2，公司申报最新写filed `#companies/c-mrna/d-a_moderna_mrna_3705`
- **ALNY Alnylam**（1）：“zilebesiran”药物库写p2，公司申报最新写p3 `#companies/c-alny/d-a_zilebesiran`

## 提示 · 已上市药一条揭晓都没有（152）
- **NOVN 诺华**（16）：Coartem `#companies/c-novn/d-artemether_lumefantrine`；Cosentyx `#companies/c-novn/d-a_novartis_secukinumab`；Entresto `#companies/c-novn/d-a_novartis_sacubitril_valsartan`；Kesimpta `#companies/c-novn/d-a_novartis_ofatumumab`；Pluvicto `#companies/c-novn/d-a_novartis_lutetium_lu177_vipivotide_te`；Zolgensma `#companies/c-novn/d-onasemnogene_abeparvovec`；伊马替尼 `#companies/c-novn/d-imatinib`；卡马替尼 `#companies/c-novn/d-capmatinib`；尼洛替尼 `#companies/c-novn/d-nilotinib`；替沙仑赛 `#companies/c-novn/d-tisagenlecleucel`；来曲唑 `#companies/c-novn/d-letrozole`；瑞波西利 `#companies/c-novn/d-ribociclib`…
- **PFE 辉瑞**（13）：Eliquis `#companies/c-pfe/d-a_bms_apixaban`；Padcev `#companies/c-pfe/d-a_pfizer_enfortumab_vedotin`；Prevnar family `#companies/c-pfe/d-a_pfizer_prevnar_family`；Vyndaqel family `#companies/c-pfe/d-a_pfizer_tafamidis`；他拉唑帕利 `#companies/c-pfe/d-talazoparib`；克唑替尼 `#companies/c-pfe/d-crizotinib`；博舒替尼 `#companies/c-pfe/d-bosutinib`；哌柏西利 `#companies/c-pfe/d-palbociclib`；图卡替尼 `#companies/c-pfe/d-tucatinib`；埃诺格鲁肽 `#companies/c-pfe/d-ecnoglutide`；康奈非尼 + 比美替尼 `#companies/c-pfe/d-encorafenib_binimetinib`；新冠 mRNA 疫苗 BNT162b2 `#companies/c-pfe/d-bnt162b2`…
- **ROG 罗氏**（10）：Hemlibra `#companies/c-rog/d-a_roche_emicizumab`；Ocrevus `#companies/c-rog/d-a_roche_ocrelizumab`；Vabysmo `#companies/c-rog/d-a_roche_faricimab`；伊那利塞 `#companies/c-rog/d-inavolisib`；利司扑兰 `#companies/c-rog/d-risdiplam`；厄洛替尼 `#companies/c-rog/d-erlotinib`；帕妥珠单抗 `#companies/c-rog/d-pertuzumab`；恩曲替尼 `#companies/c-rog/d-entrectinib`；恩美曲妥珠单抗 `#companies/c-rog/d-trastuzumab_emtansine`；曲妥珠单抗 `#companies/c-rog/d-trastuzumab`
- **BMY 百时美施贵宝**（9）：Breyanzi `#companies/c-bmy/d-a_bms_lisocabtagene_maraleucel`；Cobenfy `#companies/c-bmy/d-a_bms_xanomeline_trospium`；Eliquis `#companies/c-bmy/d-a_bms_apixaban`；Reblozyl `#companies/c-bmy/d-a_bms_luspatercept`；iberdomide `#companies/c-bmy/d-a_bms_cc_220`；二甲双胍 `#companies/c-bmy/d-metformin`；瑞普替尼 `#companies/c-bmy/d-repotrectinib`；达沙替尼 `#companies/c-bmy/d-dasatinib`；阿达格拉西布 `#companies/c-bmy/d-adagrasib`
- **ABBV 艾伯维**（8）：Botox Therapeutic `#companies/c-abbv/d-a_abbvie_onabotulinumtoxina`；Emrelis（telisotuzumab vedotin） `#companies/c-abbv/d-telisotuzumab_vedotin`；Humira `#companies/c-abbv/d-a_abbvie_adalimumab`；Rinvoq `#companies/c-abbv/d-a_abbvie_upadacitinib`；Skyrizi `#companies/c-abbv/d-a_abbvie_risankizumab`；Vraylar `#companies/c-abbv/d-a_abbvie_cariprazine`；tavapadon / Juvmo `#companies/c-abbv/d-a_abbvie_tavapadon_juvmo`；格卡瑞韦/哌仑他韦 `#companies/c-abbv/d-glecaprevir_pibrentasvir`
- **AMGN 安进**（7）：Evenity `#companies/c-amgn/d-a_amgen_romosozumab`；Otezla `#companies/c-amgn/d-a_amgen_apremilast`；Prolia `#companies/c-amgn/d-a_amgen_denosumab`；Repatha `#companies/c-amgn/d-a_amgen_evolocumab`；Tepezza `#companies/c-amgn/d-a_amgen_teprotumumab`；塔拉妥单抗 `#companies/c-amgn/d-tarlatamab`；索托拉西布 `#companies/c-amgn/d-sotorasib`
- **JNJ 强生**（7）：Carvykti `#companies/c-jnj/d-a_jnj_ciltacabtagene_autoleucel`；Darzalex `#companies/c-jnj/d-a_jnj_daratumumab`；Stelara `#companies/c-jnj/d-a_jnj_ustekinumab`；esketamine `#companies/c-jnj/d-a_jnj_spravato`；guselkumab `#companies/c-jnj/d-a_jnj_tremfya`；icotrokinra `#companies/c-jnj/d-a_jnj_icotyde_jnj_2113`；拉泽替尼 `#companies/c-jnj/d-lazertinib`
- **AZN 阿斯利康**（7）：Ultomiris `#companies/c-azn/d-a_az_ravulizumab`；Wainua `#companies/c-azn/d-a_wainua`；他莫昔芬 `#companies/c-azn/d-tamoxifen`；卡匹色替 `#companies/c-azn/d-capivasertib`；吉非替尼 `#companies/c-azn/d-gefitinib`；奥拉帕利 `#companies/c-azn/d-olaparib`；达格列净 `#companies/c-azn/d-dapagliflozin`
- **MRK 默沙东**（6）：Capvaxive `#companies/c-mrk/d-a_merck_v116`；Gardasil / Gardasil 9 `#companies/c-mrk/d-a_merck_gardasil_gardasil_9`；Winrevair `#companies/c-mrk/d-a_merck_sotatercept`；奥拉帕利 `#companies/c-mrk/d-olaparib`；洛伐他汀 `#companies/c-mrk/d-lovastatin`；西格列汀 `#companies/c-mrk/d-sitagliptin`
- **GILD 吉利德**（6）：Biktarvy `#companies/c-gild/d-a_gilead_bictegravir_ftc_taf`；Descovy `#companies/c-gild/d-a_gilead_ftc_taf`；Yescarta `#companies/c-gild/d-a_gilead_axicabtagene_ciloleucel`；来迪派韦/索磷布韦 `#companies/c-gild/d-ledipasvir_sofosbuvir`；索磷布韦 `#companies/c-gild/d-sofosbuvir`；索磷布韦/维帕他韦 `#companies/c-gild/d-sofosbuvir_velpatasvir`
- **TAK 武田**（6）：ENTYVIO `#companies/c-tak/d-a_takeda_vedolizumab`；FRUZAQLA `#companies/c-tak/d-a_hutchmed_fruquintinib`；ORZEYFUL `#companies/c-tak/d-a_takeda_tak_861_oveporexton`；TAKHZYRO `#companies/c-tak/d-a_takeda_lanadelumab`；免疫球蛋白组合 `#companies/c-tak/d-a_takeda_gammagard`；普纳替尼 `#companies/c-tak/d-ponatinib`
- **LLY 礼来**（5）：塞普替尼 `#companies/c-lly/d-selpercatinib`；度拉糖肽 `#companies/c-lly/d-dulaglutide`；艾塞那肽 `#companies/c-lly/d-exenatide`；重组人胰岛素 `#companies/c-lly/d-recombinant_human_insulin`；阿贝西利 `#companies/c-lly/d-abemaciclib`
- **600276.SH 恒瑞医药**（5）：吡咯替尼 `#companies/c-600276.sh/d-pyrotinib`；泽美妥司他 `#companies/c-600276.sh/d-a_hengrui_f472b827`；瑞康曲妥珠单抗 `#companies/c-600276.sh/d-a_hengrui_shr_a1811`；达尔西利 `#companies/c-600276.sh/d-a_hengrui_99ea3425`；阿得贝利单抗 `#companies/c-600276.sh/d-adebrelimab`
- **IONS Ionis**（5）：Dawnzera `#companies/c-ions/d-a_dawnzera`；QALSODY `#companies/c-ions/d-a_ionis_tofersen`；Wainua `#companies/c-ions/d-a_wainua`；Zanvastro `#companies/c-ions/d-a_zanvastro`；诺西那生钠 `#companies/c-ions/d-nusinersen`
- **VRTX 福泰制药**（4）：ALYFTREK `#companies/c-vrtx/d-a_vertex_vanzacaftor_tezacaftor_deuti`；CASGEVY `#companies/c-vrtx/d-a_vertex_exagamglogene_autotemcel`；PALSONIFY `#companies/c-vrtx/d-a_vertex_paltusotine`；TRIKAFTA/KAFTRIO `#companies/c-vrtx/d-a_vertex_elexacaftor_tezacaftor_ivaca`
- **GSK GSK**（4）：Cabenuva `#companies/c-gsk/d-a_gsk_cabotegravir_rilpivirine`；Dovato `#companies/c-gsk/d-a_gsk_dolutegravir_lamivudine`；Nucala `#companies/c-gsk/d-a_gsk_mepolizumab`；Shingrix `#companies/c-gsk/d-a_gsk_recombinant_zoster_vaccine`
- **9926.HK 康方生物**（4）：伊喜宁 `#companies/c-9926.hk/d-a_akeso_ebronucimab_ak102`；古莫奇单抗 `#companies/c-9926.hk/d-a_akeso_ak111`；开坦尼 `#companies/c-9926.hk/d-a_akeso_cadonilimab_ak104`；爱达罗 `#companies/c-9926.hk/d-a_akeso_ebdarokimab_ak101`
- **300558.SZ 贝达药业**（4）：伏罗尼布 `#companies/c-300558.sz/d-a_betta_cm082`；埃克替尼 `#companies/c-300558.sz/d-icotinib`；泰瑞西利（康美纳） `#companies/c-300558.sz/d-a_betta_bpi_16350`；贝伐珠单抗（贝安汀） `#companies/c-300558.sz/d-a_betta_mil60`
- **MRNA Moderna**（4）：Spikevax `#companies/c-mrna/d-a_spikevax`；mFlusiva `#companies/c-mrna/d-a_mflusiva`；mNEXSPIKE `#companies/c-mrna/d-a_mnexspike`；mRESVIA `#companies/c-mrna/d-a_mresvia`
- **ALNY Alnylam**（4）：Amvuttra `#companies/c-alny/d-a_amvuttra`；GIVLAARI `#companies/c-alny/d-a_alnylam_givosiran`；OXLUMO `#companies/c-alny/d-a_alnylam_lumasiran`；Onpattro `#companies/c-alny/d-a_onpattro`
- **4568.T 第一三共**（3）：Datroway `#companies/c-4568.t/d-a_daiichi_datopotamab_deruxtecan_ds_10`；Lixiana / Savaysa `#companies/c-4568.t/d-a_daiichi_edoxaban`；Tarlige `#companies/c-4568.t/d-a_daiichi_mirogabalin`
- **0013.HK 和黄医药**（3）：ELUNATE / 爱优特 `#companies/c-0013.hk/d-a_hutchmed_fruquintinib_2`；FRUZAQLA `#companies/c-0013.hk/d-a_hutchmed_fruquintinib`；SULANDA / 苏泰达 `#companies/c-0013.hk/d-a_hutchmed_surufatinib`
- **688192.SH 迪哲医药**（3）：golidocitinib / 戈利昔替尼 `#companies/c-688192.sh/d-a_dizal_dzd4205`；戈利昔替尼（高瑞哲） `#companies/c-688192.sh/d-a_dizal_dzd4205_golidocitinib`；舒沃替尼 `#companies/c-688192.sh/d-sunvozertinib`
- **NVO 诺和诺德**（2）：利拉鲁肽 `#companies/c-nvo/d-liraglutide`；口服司美格鲁肽 `#companies/c-nvo/d-oral_semaglutide`
- **SNY 赛诺菲**（1）：利司那肽 `#companies/c-sny/d-lixisenatide`
- **BNTX BioNTech**（1）：新冠 mRNA 疫苗 BNT162b2 `#companies/c-bntx/d-bnt162b2`
- **BMRN BioMarin**（1）：Palynziq `#companies/c-bmrn/d-pegvaliase`
- **1801.HK 信达生物**（1）：氟泽雷塞 `#companies/c-1801.hk/d-fulzerasib`
- **688578.SH 艾力斯**（1）：戈来雷塞 `#companies/c-688578.sh/d-a_allist_glecirasib`
- **3692.HK 翰森制药**（1）：聚乙二醇洛塞那肽 `#companies/c-3692.hk/d-polyethylene_glycol_loxenatide`
- **1093.HK 石药集团**（1）：谷美替尼 `#companies/c-1093.hk/d-glumetinib`

## 提示 · 研发代号标成已上市（3）
- **MRK 默沙东**（2）：MK-3475A `#companies/c-mrk/x-merck.mk_3475a`；MK-6482 `#companies/c-mrk/x-merck.mk_6482`
- **BMY 百时美施贵宝**（1）：IMA401 `#companies/c-bmy/x-bms.ima401`
