# 催化剂 · 静态排查报告

读 `dist/catalysts.json`（数据截至 2026-12-12），每家公司、每个药、每个产品都过一遍；只报告，不改数据。

| 归类 | 检查项 | 条数 |
|---|---|---|
| 材料没找到 | 三期 / 已申报药没有接下来的揭晓（`no_event`） | 35 |
| 材料不全 | 财报产品对不上药（`prod_unlinked`） | 276 |
| 材料不全 | 药物库阶段落后于公司申报（`phase_mismatch`） | 15 |
| 计算 / 渲染 | 治疗方案混进药物清单（`regimen`） | 0 |
| 计算 / 渲染 | 资产名残留商标符号或半个括号（`mark`） | 0 |
| 提示 | 已上市药一条揭晓都没有（`no_event_appr`） | 153 |
| 提示 | 研发代号标成已上市（`approved_code`） | 5 |

## 材料没找到 · 三期 / 已申报药没有接下来的揭晓（35）
- **JNJ 强生**（5）：JNJ-4804 `#companies/c-jnj/d-a_jnj_co_antibody_therapy`；bleximenib `#companies/c-jnj/d-a_jnj_jnj_75276617`；erdafitinib intravesical delivery system `#companies/c-jnj/d-a_jnj_erda_idrs`；ramantamig `#companies/c-jnj/d-a_jnj_jnj_79635322`；seltorexant `#companies/c-jnj/d-a_jnj_jnj_42847922`
- **AZN 阿斯利康**（3）：anselamimab `#companies/c-azn/d-a_az_cael_101`；cliramitug `#companies/c-azn/d-a_az_alxn2220`；eneboparatide `#companies/c-azn/d-a_az_azp_3601`
- **TAK 武田**（3）：rusfertide `#companies/c-tak/d-a_takeda_tak_121`；arcotatug tavatecan `#companies/c-tak/d-a_takeda_tak_921_ibi343`；fazirsiran `#companies/c-tak/d-a_arrowhead_aro_aat`
- **IONS Ionis**（3）：salanersen `#companies/c-ions/d-a_ionis_ion306_biib115`；sefaxersen `#companies/c-ions/d-a_ionis_ionis_fb_lrx`；ulefnersen `#companies/c-ions/d-a_ionis_ion363`
- **LLY 礼来**（2）：insulin efsitora alfa `#companies/c-lly/d-a_lilly_ly3209590`；ixoberogene soroparvovec `#companies/c-lly/d-a_lilly_ly5389922_ixo_vec`
- **MRK 默沙东**（2）：islatravir + lenacapavir `#companies/c-mrk/d-a_merck_mk_8591d`；remigromig `#companies/c-mrk/d-a_merck_mk_3000`
- **NVO 诺和诺德**（2）：coramitug `#companies/c-nvo/d-a_novo_coramitug`；efruxifermin `#companies/c-nvo/d-a_novo_efruxifermin`
- **NOVN 诺华**（2）：del-brax `#companies/c-novn/d-a_novartis_dwh213`；del-desiran `#companies/c-novn/d-a_novartis_ewf980`
- **BNTX BioNTech**（2）：elfetabart drozuntecan `#companies/c-bntx/d-a_biontech_bnt324_db_1311`；gotistobart `#companies/c-bntx/d-a_biontech_bnt316_onc_392`
- **ARWR Arrowhead**（2）：fazirsiran `#companies/c-arwr/d-a_arrowhead_aro_aat`；olpasiran `#companies/c-arwr/d-a_arrowhead_amg890`
- **AMGN 安进**（1）：olpasiran `#companies/c-amgn/d-a_arrowhead_amg890`
- **VRTX 福泰制药**（1）：atumelnant `#companies/c-vrtx/d-a_vertex_crn04894`
- **ROG 罗氏**（1）：vamikibart `#companies/c-rog/d-a_roche_rg6179`
- **4568.T 第一三共**（1）：patritumab deruxtecan `#companies/c-4568.t/d-a_daiichi_her3_dxd_u3_1402`
- **600276.SH 恒瑞医药**（1）：口服瑞普泊肽 `#companies/c-600276.sh/d-oral_ribupatide`
- **0013.HK 和黄医药**（1）：sovleplenib `#companies/c-0013.hk/d-a_hutchmed_hmpl_523`
- **300558.SZ 贝达药业**（1）：DURAVYU `#companies/c-300558.sz/d-a_betta_eyp_1901`
- **MRNA Moderna**（1）：流感/新冠联合疫苗 `#companies/c-mrna/d-a_m1083`
- **3696.HK 英矽智能**（1）：rentosertib `#companies/c-3696.hk/d-a_rentosertib`

## 材料不全 · 财报产品对不上药（276）
- **AZN 阿斯利康**（34）：信必可都保 `#companies/c-azn/p-Symbicort`；Soliris `#companies/c-azn/p-Soliris`；Strensiq `#companies/c-azn/p-Strensiq`；可定（瑞舒伐他汀） `#companies/c-azn/p-Crestor`；诺雷德 `#companies/c-azn/p-Zoladex`；倍林达（替格瑞洛） `#companies/c-azn/p-Brilinta`；耐信 `#companies/c-azn/p-Nexium`；乐可同（环硅铝钠） `#companies/c-azn/p-Lokelma`；倍他乐克 `#companies/c-azn/p-Seloken`；普米克令舒 `#companies/c-azn/p-Pulmicort`；Imjudo `#companies/c-azn/p-Imjudo`；欣抗捷 `#companies/c-azn/p-Synagis`…
- **MRK 默沙东**（30）：可瑞达（Keytruda） `#companies/c-mrk/p-Keytruda`；家畜产品 `#companies/c-mrk/p-Livestock`；Keytruda Qlex `#companies/c-mrk/p-KeytrudaQlex`；ProQuad/M-M-R II/Varivax `#companies/c-mrk/p-ProQuadMMRIIVarivax`；伴侣动物产品 `#companies/c-mrk/p-CompanionAnimal`；Lynparza 联盟收入 `#companies/c-mrk/p-AlliancerevenueLynparza`；普来米（Prevymis） `#companies/c-mrk/p-Prevymis`；Welireg `#companies/c-mrk/p-Welireg`；Lenvima 联盟收入 `#companies/c-mrk/p-Lenvima`；罗塔威（RotaTeq） `#companies/c-mrk/p-Rotateq`；Vaxneuvance `#companies/c-mrk/p-Vaxneuvance`；捷诺达（Janumet） `#companies/c-mrk/p-Janumet`…
- **NVO 诺和诺德**（18）：欧唐静 `#companies/c-nvo/p-Ozempic`；Wegovy `#companies/c-nvo/p-Wegovy`；瑞倍适 `#companies/c-nvo/p-Rybelsus`；诺和锐等门冬胰岛素 `#companies/c-nvo/p-NovoRapidAndNovoLog`；德谷胰岛素 `#companies/c-nvo/p-Tresiba`；诺其 `#companies/c-nvo/p-NovoSeven`；罕见内分泌疾病产品 `#companies/c-nvo/p-RareEndocrineDisorders`；人胰岛素 `#companies/c-nvo/p-HumanInsulin`；锐迈 `#companies/c-nvo/p-Ryzodeg`；诺和灵30等预混胰岛素 `#companies/c-nvo/p-NovoMixAndNovoLogMix`；秀泰平 `#companies/c-nvo/p-Xultophy`；赛生达 `#companies/c-nvo/p-Saxenda`…
- **LLY 礼来**（17）：Trulicity `#companies/c-lly/p-Trulicity`；Taltz `#companies/c-lly/p-Taltz`；Humalog `#companies/c-lly/p-Humalog`；Cyramza `#companies/c-lly/p-Cyramza`；Erbitux `#companies/c-lly/p-Erbitux`；Emgality `#companies/c-lly/p-Emgality`；Humulin `#companies/c-lly/p-Humulin`；Basaglar `#companies/c-lly/p-Basaglar`；Tyvyt `#companies/c-lly/p-Tyvyt`；Cialis `#companies/c-lly/p-Cialis`；Forteo `#companies/c-lly/p-Forteo`；Trajenta `#companies/c-lly/p-Trajenta`…
- **NOVN 诺华**（16）：达拉非+美卡替尼 `#companies/c-novn/p-TafinlarMekinist`；捷恪卫 `#companies/c-novn/p-Jakavi`；伊拉利司 `#companies/c-novn/p-Ilaris`；左洛珠单抗 `#companies/c-novn/p-Xolair`；瑞复美/瑞弗兰 `#companies/c-novn/p-PromactaRevolade`；善得定系列 `#companies/c-novn/p-Sandostatin`；Leqvio `#companies/c-novn/p-Leqvio`；达希纳 `#companies/c-novn/p-Tasigna`；倍他乐克厄贝沙坦片组 `#companies/c-novn/p-ExforgeGroup`；卢塞尼斯 `#companies/c-novn/p-Lucentis`；代文系列 `#companies/c-novn/p-DiovanGroup`；佳维乐系列 `#companies/c-novn/p-GalvusGroup`…
- **ABT 雅培**（16）：糖尿病护理产品 `#companies/c-abt/p-DiabetesCare`；核心实验室诊断 `#companies/c-abt/p-CoreLaboratory`；成人营养制品 `#companies/c-abt/p-AdultNutritionals`；重点新兴市场 `#companies/c-abt/p-KeyEmergingMarkets`；儿童营养制品 `#companies/c-abt/p-PediatricNutritionals`；肿瘤诊断产品 `#companies/c-abt/p-CancerDiagnostics`；快速与分子诊断 `#companies/c-abt/p-RapidAndMolecular`；电生理产品 `#companies/c-abt/p-Electrophysiology`；血管介入产品 `#companies/c-abt/p-Vascular`；心律管理产品 `#companies/c-abt/p-RhythmManagement`；结构性心脏病产品 `#companies/c-abt/p-StructuralHeart`；心力衰竭产品 `#companies/c-abt/p-HeartFailure`…
- **SYK 史赛克**（13）：医用设备 `#companies/c-syk/p-Medical`；内窥镜产品 `#companies/c-syk/p-Endoscopy`；创伤与四肢产品 `#companies/c-syk/p-TraumaandExtremities`；骨科技术产品 `#companies/c-syk/p-OrthoTech`；颅脑神经外科器械 `#companies/c-syk/p-NeuroCranialInstruments`；膝关节植入物 `#companies/c-syk/p-Knees`；血管介入产品 `#companies/c-syk/p-Neurovascular`；骨科手术器械 `#companies/c-syk/p-OrthopaedicInstruments`；辅助手术技术 `#companies/c-syk/p-EnablingTechnologies`；脊柱植入物 `#companies/c-syk/p-SpinalImplants`；颅脑神经外科产品 `#companies/c-syk/p-NeuroCranial`；外科手术器械 `#companies/c-syk/p-Instruments`…
- **JNJ 强生**（11）：肿瘤学 `#companies/c-jnj/p-Oncology`；免疫学 `#companies/c-jnj/p-Immunology`；外科手术 `#companies/c-jnj/p-Surgery`；神经科学 `#companies/c-jnj/p-Neuroscience`；骨科 `#companies/c-jnj/p-Orthopaedics`；心脏电生理 `#companies/c-jnj/p-Electrophysiology`；眼科视力 `#companies/c-jnj/p-Vision`；肺动脉高压 `#companies/c-jnj/p-PulmonaryHypertension`；传染病 `#companies/c-jnj/p-InfectiousDiseases`；ABIOMED心脏支持设备 `#companies/c-jnj/p-Abiomed`；Shockwave介入设备 `#companies/c-jnj/p-Shockwave`
- **ABBV 艾伯维**（10）：保妥适美容 `#companies/c-abbv/p-BotoxCosmetic`；亿珂 `#companies/c-abbv/p-Imbruvica`；Ubrelvy `#companies/c-abbv/p-Ubrelvy`；林泽®（Linzess） `#companies/c-abbv/p-LinzessConstella`；美维乐（Mavyret） `#companies/c-abbv/p-MAVYRET`；乔雅登系列 `#companies/c-abbv/p-JuvedermCollection`；多巴乐 `#companies/c-abbv/p-Duodopa`；Alphagan/Combigan 眼科药物 `#companies/c-abbv/p-AlphaganCombigan`；Lumigan/Ganfort 眼科药物 `#companies/c-abbv/p-LumiganGanfort`；奥舒适（Ozurdex） `#companies/c-abbv/p-Ozurdex`
- **GSK GSK**（10）：HIV `#companies/c-gsk/p-HIV`；呼吸系统药物 `#companies/c-gsk/p-Respiratory`；呼吸免疫与炎症药物 `#companies/c-gsk/p-RespiratoryImmunologyAndInflammation`；带状疱疹疫苗 `#companies/c-gsk/p-Shingles`；成熟疫苗 `#companies/c-gsk/p-EstablishedVaccines`；肿瘤药物 `#companies/c-gsk/p-Oncology`；脑膜炎疫苗 `#companies/c-gsk/p-Meningitis`；流感疫苗 `#companies/c-gsk/p-Influenza`；大流行相关产品 `#companies/c-gsk/p-Pandemic`；大流行疫苗 `#companies/c-gsk/p-PandemicVaccines`
- **AMGN 安进**（8）：恩利 `#companies/c-amgn/p-Enbrel`；倍灵舒 `#companies/c-amgn/p-BLINCYTO`；KRYSTEXXA `#companies/c-amgn/p-KRYSTEXXA`；IMDELLTRA/IMDYLLTRA `#companies/c-amgn/p-IMDELLTRAIMDYLLTRA`；唯可比 `#companies/c-amgn/p-Vectibix`；凯珀瑞 `#companies/c-amgn/p-KYPROLIS`；阿瑞斯珀 `#companies/c-amgn/p-Aranesp`；喜治骨 `#companies/c-amgn/p-Xgeva`
- **BMRN BioMarin**（8）：维米津 `#companies/c-bmrn/p-VIMIZIM`；加拉福德 `#companies/c-bmrn/p-GALAFOLD`；纳加酶 `#companies/c-bmrn/p-NAGLAZYME`；安溶酶 `#companies/c-bmrn/p-ALDURAZYME`；布林尤拉 `#companies/c-bmrn/p-BRINEURA`；POMBILITI + OPFOLDA `#companies/c-bmrn/p-POMBILITIOPFOLDA`；可凡 `#companies/c-bmrn/p-KUVAN`；Roctavian基因疗法 `#companies/c-bmrn/p-ROCTAVIAN`
- **ZLAB 再鼎医药**（8）：泽布替尼 `#companies/c-zlab/p-Zejula`；卫铂 `#companies/c-zlab/p-VyvgartVyvgartHytrulo`；努泽拉 `#companies/c-zlab/p-Nuzyra`；其诺替尼 `#companies/c-zlab/p-Qinlock`；XACDURO `#companies/c-zlab/p-XACDURO`；Optune电场治疗系统 `#companies/c-zlab/p-Optune`；AUGTYRO `#companies/c-zlab/p-AUGTYRO`；KarXT `#companies/c-zlab/p-KarXT`
- **600276.SH 恒瑞医药**（7）：肿瘤 `#companies/c-600276.sh/p-Oncology`；神经科学 `#companies/c-600276.sh/p-Neuroscience`；造影剂 `#companies/c-600276.sh/p-ContrastAgents`；代谢和心血管 `#companies/c-600276.sh/p-MetabolismAndCardiovascular`；免疫和呼吸系统 `#companies/c-600276.sh/p-ImmunologyAndRespiratorySystem`；镇痛麻醉 `#companies/c-600276.sh/p-AnalgesiaAndAnesthesia`；抗肿瘤 `#companies/c-600276.sh/p-Antitumor`
- **PFE 辉瑞**（6）：基层医疗 `#companies/c-pfe/p-PrimaryCare`；肿瘤 `#companies/c-pfe/p-Oncology`；专科护理 `#companies/c-pfe/p-SpecialtyCare`；医院及生物仿制药 `#companies/c-pfe/p-HospitalAndBiosimilars`；Pfizer CentreOne `#companies/c-pfe/p-PfizerCentreOne`；Pfizer Ignite `#companies/c-pfe/p-PfizerIgnite`
- **GILD 吉利德**（5）：捷扶康 Genvoya `#companies/c-gild/p-HIVProductsGenvoya`；Odefsey `#companies/c-gild/p-HIVProductsOdefsey`；Livdelzi `#companies/c-gild/p-LiverDiseaseProductsLivdelzi`；注射用两性霉素B脂质体 `#companies/c-gild/p-OtherProductsAmBisome`；Tecartus `#companies/c-gild/p-CellTherapyProductsTecartus`
- **BSX 波士顿科学**（5）：介入心脏及血管治疗 `#companies/c-bsx/p-InterventionalCardiologyTherapies`；电生理产品 `#companies/c-bsx/p-ElectrophysiologyEP`；心律管理产品 `#companies/c-bsx/p-CardiacRhythmManagement`；WATCHMAN 左心耳封堵器 `#companies/c-bsx/p-Watchman`；介入肿瘤与栓塞治疗 `#companies/c-bsx/p-InterventionalOncologyAndEmbolization`
- **IONS Ionis**（4）：DAWNZERA 净销售额 `#companies/c-ions/p-DawnzeraSalesNet`；TRYNGOLZA 净销售额 `#companies/c-ions/p-TryngolzaSalesNet`；ZANVASTRO 净销售额 `#companies/c-ions/p-ZanvastroSalesNet`；DAWNZERA 净销售额 `#companies/c-ions/p-DAWNZERASales`
- **000661.SZ 长春高新**（4）：基因工程药品\生物类药品 `#companies/c-000661.sz/p-GeneticallyEngineeredBiologicalDrugs`；中成药 `#companies/c-000661.sz/p-TraditionalChinesePatentMedicines`；房地产 `#companies/c-000661.sz/p-RealEstate`；基因工程/生物类药品 `#companies/c-000661.sz/p-GeneticallyEngineeredBiologicalDrugs2`
- **300122.SZ 智飞生物**（4）：生物制品-代理产品 `#companies/c-300122.sz/p-DistributedBiologics`；生物制品-自主产品 `#companies/c-300122.sz/p-SelfDevelopedBiologics`；代理产品-生物制品 `#companies/c-300122.sz/p-DistributedBiologics2`；自主产品-生物制品 `#companies/c-300122.sz/p-SelfDevelopedBiologics2`
- **ILMN Illumina**（4）：测序耗材 `#companies/c-ilmn/p-Sequencing/Consumables`；测序仪器 `#companies/c-ilmn/p-Sequencing/Instruments`；芯片类耗材 `#companies/c-ilmn/p-Microarray/Consumables`；芯片类仪器 `#companies/c-ilmn/p-Microarray/Instruments`
- **6160.HK 百济神州**（3）：百悦泽 `#companies/c-6160.hk/p-BRUKINSA`；替维莫德 `#companies/c-6160.hk/p-TEVIMBRA`；BAITUOWEI `#companies/c-6160.hk/p-BAITUOWEI`
- **300760.SZ 迈瑞医疗**（3）：体外诊断类产品 `#companies/c-300760.sz/p-InVitroDiagnosticsProducts`；生命信息与支持类产品 `#companies/c-300760.sz/p-PatientMonitoringAndLifeSupportProducts`；医学影像类产品 `#companies/c-300760.sz/p-MedicalImagingProducts`
- **002821.SZ 凯莱英**（3）：小分子CDMO解决方案 `#companies/c-002821.sz/p-SmallMoleculeCDMOSolutions`；临床阶段CDMO解决方案 `#companies/c-002821.sz/p-ClinicalStageCDMOSolutions`；商业化阶段CDMO解决方案 `#companies/c-002821.sz/p-CommercialStageCDMOSolutions`
- **2228.HK 晶泰科技**（3）：药物发现解决方案 `#companies/c-2228.hk/p-DrugDiscoverySolutions`；AIforScience智能解决方案 `#companies/c-2228.hk/p-AIForScienceIntelligentSolutions`；智能自动化解决方案 `#companies/c-2228.hk/p-IntelligentRoboticsSolutions`
- **EXEL Exelixis**（2）：Cabometyx `#companies/c-exel/p-Cabometyx`；Cometriq `#companies/c-exel/p-Cometriq`
- **MRNA Moderna**（2）：新冠疫苗 `#companies/c-mrna/p-COVID19`；RSV疫苗 `#companies/c-mrna/p-RSV`
- **ISRG 直觉外科**（2）：器械及配件 `#companies/c-isrg/p-InstrumentsandAccessories`；手术系统 `#companies/c-isrg/p-Systems`
- **EW 爱德华生命科学**（2）：经导管主动脉瓣置换 `#companies/c-ew/p-TranscatheterAorticValveReplacement`；经导管二尖瓣与三尖瓣治疗 `#companies/c-ew/p-TranscatheterMitralAndTricuspidTherapies`
- **TMO 赛默飞世尔**（2）：耗材 `#companies/c-tmo/p-ProductConsumables`；仪器设备 `#companies/c-tmo/p-ProductInstruments`
- **SDGR 薛定谔**（2）：托管软件 `#companies/c-sdgr/p-HostedSoftware`；本地部署软件 `#companies/c-sdgr/p-OnPremiseSoftware`
- **3696.HK 英矽智能**（2）：药物发现与管线开发 `#companies/c-3696.hk/p-DrugDiscoveryAndPipelineDevelopment`；软件解决方案 `#companies/c-3696.hk/p-SoftwareSolution`
- **REGN 再生元**（1）：产品净销售额 `#companies/c-regn/p-Product`
- **SRPT Sarepta**（1）：PMO 产品 `#companies/c-srpt/p-PmoProducts`
- **9926.HK 康方生物**（1）：Commercial sales `#companies/c-9926.hk/p-CommercialSales`
- **1801.HK 信达生物**（1）：药品销售收入 `#companies/c-1801.hk/p-SalesOfPharmaceuticalProducts`
- **1530.HK 三生制药**（1）：生物制药销售 `#companies/c-1530.hk/p-SaleOfBiopharmaceuticals`
- **688180.SH 君实生物**（1）：药品销售 `#companies/c-688180.sh/p-DrugSales`
- **3692.HK 翰森制药**（1）：药品相关销售 `#companies/c-3692.hk/p-PharmaceuticalProductsRelatedSales`
- **9995.HK 荣昌生物**（1）：药品销售 `#companies/c-9995.hk/p-SaleOfMedicalProducts`
- **MDT 美敦力**（1）：结构性心脏与主动脉 `#companies/c-mdt/p-StructuralHeartAndAorticDivision`
- **GEHC GE 医疗**（1）：产品收入 `#companies/c-gehc/p-Product`
- **688271.SH 联影医疗**（1）：软件 `#companies/c-688271.sh/p-Software`
- **TEM Tempus AI**（1）：数据与应用 `#companies/c-tem/p-DataAndApplications`

## 材料不全 · 药物库阶段落后于公司申报（15）
- **IONS Ionis**（3）：bepirovirsen `#companies/c-ions/d-a_bepirovirsen`；sefaxersen `#companies/c-ions/d-a_ionis_ionis_fb_lrx`；ulefnersen `#companies/c-ions/d-a_ionis_ion363`
- **BMY 百时美施贵宝**（2）：admilparant `#companies/c-bmy/d-a_bms_bms_986278`；milvexian `#companies/c-bmy/d-a_bms_bms_986177`
- **ABBV 艾伯维**（2）：trenibotulinumtoxinE `#companies/c-abbv/d-a_abbvie_trenibote_boey`；RC148 `#companies/c-abbv/d-a_abbvie_abbv_1480`
- **AZN 阿斯利康**（2）：anselamimab `#companies/c-azn/d-a_az_cael_101`；gefurulimab `#companies/c-azn/d-a_az_alxn1720`
- **PFE 辉瑞**（1）：PF-07307405 `#companies/c-pfe/d-a_pfizer_vla15`
- **VRTX 福泰制药**（1）：povetacicept `#companies/c-vrtx/d-a_vertex_vx_006`
- **GSK GSK**（1）：bepirovirsen `#companies/c-gsk/d-a_bepirovirsen`
- **NOVN 诺华**（1）：pelabresib `#companies/c-novn/d-a_novartis_dak539`
- **MRNA Moderna**（1）：mRNA-3705 `#companies/c-mrna/d-a_moderna_mrna_3705`
- **ALNY Alnylam**（1）：zilebesiran `#companies/c-alny/d-a_zilebesiran`

## 提示 · 已上市药一条揭晓都没有（153）
- **NOVN 诺华**（16）：Coartem `#companies/c-novn/d-artemether_lumefantrine`；Cosentyx `#companies/c-novn/d-a_novartis_secukinumab`；Entresto `#companies/c-novn/d-a_novartis_sacubitril_valsartan`；Kesimpta `#companies/c-novn/d-a_novartis_ofatumumab`；Pluvicto `#companies/c-novn/d-a_novartis_lutetium_lu177_vipivotide_te`；Zolgensma `#companies/c-novn/d-onasemnogene_abeparvovec`；伊马替尼 `#companies/c-novn/d-imatinib`；卡马替尼 `#companies/c-novn/d-capmatinib`；尼洛替尼 `#companies/c-novn/d-nilotinib`；替沙仑赛 `#companies/c-novn/d-tisagenlecleucel`；来曲唑 `#companies/c-novn/d-letrozole`；瑞波西利 `#companies/c-novn/d-ribociclib`…
- **PFE 辉瑞**（13）：Eliquis `#companies/c-pfe/d-a_bms_apixaban`；Padcev `#companies/c-pfe/d-a_pfizer_enfortumab_vedotin`；Prevnar family `#companies/c-pfe/d-a_pfizer_prevnar_family`；Vyndaqel family `#companies/c-pfe/d-a_pfizer_tafamidis`；他拉唑帕利 `#companies/c-pfe/d-talazoparib`；克唑替尼 `#companies/c-pfe/d-crizotinib`；博舒替尼 `#companies/c-pfe/d-bosutinib`；哌柏西利 `#companies/c-pfe/d-palbociclib`；图卡替尼 `#companies/c-pfe/d-tucatinib`；埃诺格鲁肽 `#companies/c-pfe/d-ecnoglutide`；康奈非尼 + 比美替尼 `#companies/c-pfe/d-encorafenib_binimetinib`；新冠 mRNA 疫苗 BNT162b2 `#companies/c-pfe/d-bnt162b2`…
- **ROG 罗氏**（10）：Hemlibra `#companies/c-rog/d-a_roche_emicizumab`；Ocrevus `#companies/c-rog/d-a_roche_ocrelizumab`；Vabysmo `#companies/c-rog/d-a_roche_faricimab`；伊那利塞 `#companies/c-rog/d-inavolisib`；利司扑兰 `#companies/c-rog/d-risdiplam`；厄洛替尼 `#companies/c-rog/d-erlotinib`；帕妥珠单抗 `#companies/c-rog/d-pertuzumab`；恩曲替尼 `#companies/c-rog/d-entrectinib`；恩美曲妥珠单抗 `#companies/c-rog/d-trastuzumab_emtansine`；曲妥珠单抗 `#companies/c-rog/d-trastuzumab`
- **BMY 百时美施贵宝**（9）：Breyanzi `#companies/c-bmy/d-a_bms_lisocabtagene_maraleucel`；Cobenfy `#companies/c-bmy/d-a_bms_xanomeline_trospium`；Eliquis `#companies/c-bmy/d-a_bms_apixaban`；Reblozyl `#companies/c-bmy/d-a_bms_luspatercept`；iberdomide `#companies/c-bmy/d-a_bms_cc_220`；二甲双胍 `#companies/c-bmy/d-metformin`；瑞普替尼 `#companies/c-bmy/d-repotrectinib`；达沙替尼 `#companies/c-bmy/d-dasatinib`；阿达格拉西布 `#companies/c-bmy/d-adagrasib`
- **ABBV 艾伯维**（8）：Botox Therapeutic `#companies/c-abbv/d-a_abbvie_onabotulinumtoxina`；Emrelis（telisotuzumab vedotin） `#companies/c-abbv/d-telisotuzumab_vedotin`；Humira `#companies/c-abbv/d-a_abbvie_adalimumab`；Rinvoq `#companies/c-abbv/d-a_abbvie_upadacitinib`；Skyrizi `#companies/c-abbv/d-a_abbvie_risankizumab`；Vraylar `#companies/c-abbv/d-a_abbvie_cariprazine`；tavapadon / Juvmo `#companies/c-abbv/d-a_abbvie_tavapadon_juvmo`；格卡瑞韦/哌仑他韦 `#companies/c-abbv/d-glecaprevir_pibrentasvir`
- **AMGN 安进**（7）：Evenity `#companies/c-amgn/d-a_amgen_romosozumab`；Otezla `#companies/c-amgn/d-a_amgen_apremilast`；Prolia `#companies/c-amgn/d-a_amgen_denosumab`；Repatha `#companies/c-amgn/d-a_amgen_evolocumab`；Tepezza `#companies/c-amgn/d-a_amgen_teprotumumab`；塔拉妥单抗 `#companies/c-amgn/d-tarlatamab`；索托拉西布 `#companies/c-amgn/d-sotorasib`
- **JNJ 强生**（7）：Carvykti `#companies/c-jnj/d-a_jnj_ciltacabtagene_autoleucel`；Darzalex `#companies/c-jnj/d-a_jnj_daratumumab`；Stelara `#companies/c-jnj/d-a_jnj_ustekinumab`；esketamine `#companies/c-jnj/d-a_jnj_spravato`；guselkumab `#companies/c-jnj/d-a_jnj_tremfya`；icotrokinra `#companies/c-jnj/d-a_jnj_icotyde_jnj_2113`；拉泽替尼 `#companies/c-jnj/d-lazertinib`
- **AZN 阿斯利康**（7）：Ultomiris `#companies/c-azn/d-a_az_ravulizumab`；Wainua `#companies/c-azn/d-a_wainua`；他莫昔芬 `#companies/c-azn/d-tamoxifen`；卡匹色替 `#companies/c-azn/d-capivasertib`；吉非替尼 `#companies/c-azn/d-gefitinib`；奥拉帕利 `#companies/c-azn/d-olaparib`；达格列净 `#companies/c-azn/d-dapagliflozin`
- **LLY 礼来**（6）：塞普替尼 `#companies/c-lly/d-selpercatinib`；度拉糖肽 `#companies/c-lly/d-dulaglutide`；恩格列净 `#companies/c-lly/d-empagliflozin`；艾塞那肽 `#companies/c-lly/d-exenatide`；重组人胰岛素 `#companies/c-lly/d-recombinant_human_insulin`；阿贝西利 `#companies/c-lly/d-abemaciclib`
- **MRK 默沙东**（6）：Capvaxive `#companies/c-mrk/d-a_merck_v116`；Gardasil / Gardasil 9 `#companies/c-mrk/d-a_merck_gardasil_gardasil_9`；Winrevair `#companies/c-mrk/d-a_merck_sotatercept`；奥拉帕利 `#companies/c-mrk/d-olaparib`；洛伐他汀 `#companies/c-mrk/d-lovastatin`；西格列汀 `#companies/c-mrk/d-sitagliptin`
- **GILD 吉利德**（6）：Biktarvy `#companies/c-gild/d-a_gilead_bictegravir_ftc_taf`；Descovy `#companies/c-gild/d-a_gilead_ftc_taf`；Yescarta `#companies/c-gild/d-a_gilead_axicabtagene_ciloleucel`；来迪派韦/索磷布韦 `#companies/c-gild/d-ledipasvir_sofosbuvir`；索磷布韦 `#companies/c-gild/d-sofosbuvir`；索磷布韦/维帕他韦 `#companies/c-gild/d-sofosbuvir_velpatasvir`
- **TAK 武田**（6）：ENTYVIO `#companies/c-tak/d-a_takeda_vedolizumab`；FRUZAQLA `#companies/c-tak/d-a_hutchmed_fruquintinib`；ORZEYFUL `#companies/c-tak/d-a_takeda_tak_861_oveporexton`；TAKHZYRO `#companies/c-tak/d-a_takeda_lanadelumab`；免疫球蛋白组合 `#companies/c-tak/d-a_takeda_gammagard`；普纳替尼 `#companies/c-tak/d-ponatinib`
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

## 提示 · 研发代号标成已上市（5）
- **MRK 默沙东**（3）：MK-3475 `#companies/c-mrk/x-merck.mk_3475`；MK-3475A `#companies/c-mrk/x-merck.mk_3475a`；MK-6482 `#companies/c-mrk/x-merck.mk_6482`
- **BMY 百时美施贵宝**（1）：IMA401 `#companies/c-bmy/x-bms.ima401`
- **NVO 诺和诺德**（1）：NN9924 `#companies/c-nvo/x-novo.nn9924`
