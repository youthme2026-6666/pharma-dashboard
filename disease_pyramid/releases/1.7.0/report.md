# 发布 1.7.0

- 日期：2026-11-30
- 目标：artifact
- 说明：临床竞争页新增“生态位”视图（默认打开）：横轴 = 结果公布时间，纵轴可选两组中位数 / 多出几个月 / HR，终点可切 PFS、OS；关注一个药，看它打的是谁、对手怎么站上来的、谁在打同一个对手、还有哪些在研。数据：HARMONi-3 鳞癌队列 2026-11-30 读出（PFS HR 0.70，中位数多出 4.0 个月，两组中位数未公布）；补 HARMONi-2 OS（HR 0.73）、HARMONi-6 OS HR 0.66、KEYNOTE-407 / 189 五年更新、ORIENT-12、AK105-302 的中位数；终点新增 diff（只公布差值）与 date（后来公布的日期）；修正导入时空着的“主要终点”列会把已有标记冲掉

## 门槛

    目标：发布为在线页面（dist/disease_pyramid_artifact.html → index.html，dist/clinical_artifact.html → clinical.html）
    问题：error 0 · warn 193 · info 644
    ✓ 欠账没有变多
    ✓ 新增实体达到新标准（相对 1.6.0）
    产物：dist/disease_pyramid_artifact.html  2.04 MB  sha256:96c31bb0984631e5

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
- C074 试验还没有结构化结果（结果待补）：243

## 与上一版的差异

- 临床试验结果：新增 0 · 删除 0 · 修改 7
    ~ ak105_302（endpoints, sources）
    ~ harmoni_2（endpoints, sources）
    ~ harmoni_3_sq（endpoints, expect, expect_note, n, note, readout, sources, status）
    ~ harmoni_6（endpoints, sources）
    ~ keynote_189（endpoints, sources）
    ~ keynote_407（endpoints, n, sources）
    ~ orient_12（endpoints, sources）
