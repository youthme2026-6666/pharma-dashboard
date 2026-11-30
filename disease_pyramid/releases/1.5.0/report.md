# 发布 1.5.0

- 日期：2026-11-30
- 目标：artifact
- 说明：临床竞争页：按同一群病人重做临床结果——战场（疾病×分型×治疗线，按入组条件切格子）、三维地形（格子×时间，今天平面，在研试验按预计读出窗口）、证据网络与按对照分组的结果（头对头 / 同一对照 / 经中间方案相连，不换算不排名）；新增 arena、regimen 实体与 tag-trials 命令；新增 20 项试验（14 项进行中），三块战场共 18 项进行中的试验；26 项试验补上结构化结果

## 门槛

    目标：发布为在线页面（dist/disease_pyramid_artifact.html → index.html，dist/clinical_artifact.html → clinical.html）
    问题：error 0 · warn 193 · info 645
    ✓ 欠账没有变多
    ✓ 新增实体达到新标准（相对 1.4.1）
    产物：dist/disease_pyramid_artifact.html  2.04 MB  sha256:a77bfa9a192a408b

## 问题统计

- C021 前置节点年份晚于后续节点：3
- C022 前置节点在更下层，连线会向上画：20
- C030 深度疾病未达到 6 项完整度检查：19
- C031 药物没有适应证，接不到上层（停在“待补”带）：124
- C032 药物没有靶点，从分型/疾病兜底连线：401
- C033 靶点没有被任何分型或药物引用（孤点）：1
- C034 节点没有任何连线（孤点）：10
- C035 同名药物出现在多个 id 上（可能重复）：8
- C036 疾病目录没有任何药物（顶层孤点）：3
- C067 适应证标为 A（已核对官方来源），来源里却没有官方网站：5
- C074 试验还没有结构化结果（结果待补）：244

## 与上一版的差异

- 临床试验结果：新增 20 · 删除 0 · 修改 42
    + alkazar
    + artemide_lung02
    + artemide_lung03
    + artemide_lung04
    + ask120067_vs_gefitinib
    + avanzar
    + be6a_lung_02
    + bpi_d0316_vs_icotinib
    + harmoni_3_nsq
    + harmoni_3_sq
    + harmoni_7
    + inspire
    + optitrop_lung05
    + rezor
    + rosetta_lung_202
    + sanovo
    + trofuse_007
    + tropion_lung07
    + tropion_lung08
    + tropion_lung14
    ~ aeneas（arm_rx, cells, ctrl_rx, region）
    ~ aeneas2（arm_rx, by, cells, checked, comparator, conf, ctrl_rx, endpoints, n, population, readout, region, sources）
    ~ ak105_302（arm_rx, by, cells, checked, comparator, conf, ctrl_rx, endpoints, n, nct, population, readout, region, sources）
    ~ alex（arm_rx, cells, ctrl_rx, region）
    ~ alta_1l（arm_rx, cells, ctrl_rx, region）
    ~ ascend_4（arm_rx, by, cells, checked, comparator, conf, ctrl_rx, endpoints, extra, n, nct, population, readout, region, sources）
    ~ astrum_002（arm_rx, by, cells, checked, comparator, conf, ctrl_rx, note, population, sources）
    ~ astrum_004（arm_rx, by, cells, checked, comparator, conf, ctrl_rx, endpoints, n, population, readout, region, sources）
    ~ camel（arm_rx, cells, ctrl_rx, region）
    ~ camel_sq（arm_rx, by, cells, checked, comparator, conf, ctrl_rx, endpoints, n, nct, population, readout, region, sources）
    ~ checkmate_227（arm_rx, by, cells, checked, comparator, conf, ctrl_rx, endpoints, n, nct, population, readout, region, sources）
    ~ checkmate_9la（arm_rx, by, cells, checked, comparator, conf, ctrl_rx, endpoints, n, nct, population, readout, region, sources）
    ~ choice_01（arm_rx, cells, ctrl_rx, region）
    ~ crown（arm_rx, cells, ctrl_rx, region）
    ~ empower_lung_1（arm_rx, by, cells, checked, comparator, conf, ctrl_rx, endpoints, n, nct, population, readout, region, sources）
    ~ empower_lung_3（arm_rx, by, cells, checked, comparator, conf, ctrl_rx, endpoints, n, nct, population, readout, region, sources）
    ~ esaona（arm_rx, by, cells, checked, comparator, conf, ctrl_rx, endpoints, nct, note, phase, population, readout, region, sources）
    ~ exalt3（arm_rx, cells, ctrl_rx, region）
    ~ flaura（arm_rx, cells, ctrl_rx, region）
    ~ flaura2（arm_rx, cells, ctrl_rx, region）
    ~ furlong（arm_rx, cells, ctrl_rx, region）
    ~ gemstone_302（arm_rx, cells, ctrl_rx, region）
    ~ harmoni_2（arm_rx, cells, ctrl_rx, region）
    ~ harmoni_6（arm_rx, by, cells, checked, comparator, conf, ctrl_rx, endpoints, n, nct, population, readout, region, sources）
    ~ impower110（arm_rx, by, cells, checked, comparator, conf, ctrl_rx, endpoints, extra, nct, population, readout, region, sources）
    ~ impower130（arm_rx, by, cells, checked, comparator, conf, ctrl_rx, endpoints, n, nct, population, readout, region, sources）
    ~ impower150（arm_rx, by, cells, checked, comparator, conf, ctrl_rx, endpoints, nct, population, readout, region, sources）
    ~ keynote_024（arm_rx, by, cells, checked, comparator, conf, ctrl_rx, endpoints, n, nct, population, readout, region, sources）
    ~ keynote_042（arm_rx, by, cells, checked, comparator, conf, ctrl_rx, endpoints, n, population, readout, region, sources）
    ~ keynote_189（arm_rx, cells, ctrl_rx, region）
- 临床战场（同一群病人）：新增 3 · 删除 0 · 修改 0
    + nsclc_alk_l1
    + nsclc_egfr_l1
    + nsclc_io_l1
- 治疗方案（试验组 / 对照组归类）：新增 55 · 删除 0 · 修改 0
    + rx_alectinib
    + rx_ami_laz
    + rx_asandeutertinib
    + rx_atezo_bev_chemo
    + rx_atezo_chemo
    + rx_atezolizumab
    + rx_aumo_chemo
    + rx_aumolertinib
    + rx_befotinib
    + rx_bev_pt_chemo
    + rx_brigatinib
    + rx_camre_chemo
    + rx_cemi_chemo
    + rx_cemiplimab
    + rx_ceritinib
    + rx_crizotinib
    + rx_dato_durva_carbo
    + rx_dato_pembro
    + rx_dato_pembro_chemo
    + rx_dato_rilve
    + rx_durva_treme_chemo
    + rx_egfr_g1
    + rx_ensartinib
    + rx_furmonertinib
    + rx_iruplinalkib
    + rx_ivo_chemo
    + rx_ivonescimab
    + rx_limertinib
    + rx_lorlatinib
    + rx_neladalkib
