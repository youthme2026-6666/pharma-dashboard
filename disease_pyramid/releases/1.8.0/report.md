# 发布 1.8.0

- 日期：2026-12-03
- 目标：artifact
- 说明：数据清理：8 组重复药物合并（Eliquis、milvexian、olpasiran、呋喹替尼、pumitamig、povetacicept、ARO-MAPT、fazirsiran，公司角色写明原研 / 授权 / 合作）；10 个孤立技术节点接上前置；3 处前后年份颠倒的连线改正；5 条 A 级适应证补上 FDA 官方说明书或公告；法布雷病、苯丙酮尿症、疟疾各补一个已获批药物（Galafold、Palynziq、Coartem）；补 PROFILE 1014、ARCHER 1050 两项对照锚点试验（ALK、EGFR 战场的证据网络因此接上）；金字塔里“在临床竞争页看”直达生态位视图

## 门槛

    目标：发布为在线页面（dist/disease_pyramid_artifact.html → index.html，dist/clinical_artifact.html → clinical.html）
    问题：error 0 · warn 161 · info 638
    ✓ 欠账没有变多
    ✓ 新增实体达到新标准（相对 1.7.0）
    · 改名或合并（留了别名，旧链接与下游仍可用）：drug:a_amgen_amg_890→a_arrowhead_amg890、drug:a_arrowhead_aro_mapt→aro_mapt、drug:a_bms_bnt327_bms_986545→a_biontech_bnt327_bms986545、drug:a_jnj_jnj_70033093→a_bms_bms_986177、drug:a_ono_ono_8531→a_vertex_vx_006、drug:a_pfizer_apixaban→a_bms_apixaban、drug:a_takeda_fruquintinib→a_hutchmed_fruquintinib、drug:a_takeda_tak_999_aro_aat→a_arrowhead_aro_aat
    产物：dist/disease_pyramid_artifact.html  2.04 MB  sha256:8b5dabd6d7297511

## 问题统计

- C022 前置节点在更下层，连线会向上画：20
- C030 深度疾病未达到 6 项完整度检查：19
- C031 药物没有适应证，接不到上层（停在“待补”带）：122
- C032 药物没有靶点，从分型/疾病兜底连线：395
- C074 试验还没有结构化结果（结果待补）：243

## 与上一版的差异

- 药物：新增 3 · 删除 8 · 修改 9
    + artemether_lumefantrine
    + migalastat
    + pegvaliase
    − a_amgen_amg_890
    − a_arrowhead_aro_mapt
    − a_bms_bnt327_bms_986545
    − a_jnj_jnj_70033093
    − a_ono_ono_8531
    − a_pfizer_apixaban
    − a_takeda_fruquintinib
    − a_takeda_tak_999_aro_aat
    ~ a_arrowhead_amg890（cos）
    ~ a_arrowhead_aro_aat（cos）
    ~ a_biontech_bnt327_bms986545（cos, target, targets）
    ~ a_bms_apixaban（cos）
    ~ a_bms_bms_986177（cos）
    ~ a_hutchmed_fruquintinib（cos）
    ~ a_pfizer_pf_07817883（targets）
    ~ a_vertex_vx_006（cos, note, target）
    ~ aro_mapt（asset, indText, inds, note, techs）
- 适应证（药物 × 疾病 × 治疗线 × 地区）：新增 3 · 删除 0 · 修改 5
    + artemether_lumefantrine.malaria.l1
    + migalastat.fabry.any
    + pegvaliase.pku.any
    ~ pembrolizumab.nsclc-io.l1（checked, sources）
    ~ pembrolizumab.pan_tumor.l2.2（checked, sources, us）
    ~ trastuzumab_deruxtecan.breast-her2.adj（checked, sources）
    ~ trastuzumab_deruxtecan.breast-her2.neoadj（checked, sources）
    ~ trastuzumab_deruxtecan.pan_tumor.l2（checked, sources）
- 临床试验结果：新增 2 · 删除 0 · 修改 0
    + archer_1050
    + profile_1014
- 治疗方案（试验组 / 对照组归类）：新增 1 · 删除 0 · 修改 0
    + rx_dacomitinib
- 技术 · 方法 · 证据节点：新增 0 · 删除 0 · 修改 14
    ~ cro（pre）
    ~ dna_template（pre）
    ~ dtx（pre）
    ~ fmd（pre）
    ~ forecast（pre）
    ~ ich（pre）
    ~ n1_mfg（pre）
    ~ pbm（pre）
    ~ potency（pre）
    ~ pro（pre）
    ~ qbd（pre）
    ~ rad_kit（pre）
    ~ sns（pre）
    ~ stapled（pre）
- 公司（药物的属性）：新增 2 · 删除 0 · 修改 0
    + amicus
    + biomarin
