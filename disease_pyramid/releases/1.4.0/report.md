# 发布 1.4.0

- 日期：2026-11-30
- 目标：artifact
- 说明：临床结果对比页：幻灯片（对比、标杆线、散点、卡片）、三维临床世界、总表；补 11 项肺癌免疫一线与 ALK 一线试验结果；试验加人群字段与“中位未达到”

## 门槛

    目标：发布为在线页面（dist/disease_pyramid_artifact.html → index.html，dist/clinical_artifact.html → clinical.html）
    问题：error 0 · warn 193 · info 651
    ✓ 欠账没有变多
    ✓ 新增实体达到新标准（相对 1.3.0）
    产物：dist/disease_pyramid_artifact.html  2.00 MB  sha256:456858f7e9ce7d7f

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
- C074 试验还没有结构化结果（结果待补）：250

## 与上一版的差异

- 临床试验结果：新增 0 · 删除 0 · 修改 22
    ~ aeneas（checked, population）
    ~ alex（by, checked, comparator, conf, design, endpoints, n, nct, population, readout, sources）
    ~ alta_1l（by, checked, comparator, conf, design, endpoints, n, nct, population, readout, sources）
    ~ attain_1（checked, population）
    ~ camel（by, checked, comparator, conf, design, endpoints, n, nct, population, readout, sources）
    ~ choice_01（by, checked, comparator, conf, design, endpoints, n, nct, population, readout, sources）
    ~ crown（by, checked, comparator, design, endpoints, n, nct, population, readout, sources）
    ~ exalt3（by, checked, comparator, conf, design, endpoints, n, population, readout, sources）
    ~ flaura（by, checked, note, population, readout）
    ~ flaura2（checked, population）
    ~ furlong（checked, population）
    ~ gemstone_302（by, checked, comparator, conf, design, endpoints, n, population, readout, sources）
    ~ glory_1（checked, population）
    ~ harmoni_2（by, checked, comparator, conf, design, endpoints, n, nct, note, population, readout, sources）
    ~ keynote_189（by, checked, comparator, design, endpoints, n, nct, population, readout, sources）
    ~ keynote_407（readout）
    ~ mariposa（checked, population）
    ~ orient_11（by, checked, comparator, conf, design, endpoints, n, population, readout, sources）
    ~ rationale_304（by, checked, comparator, conf, design, endpoints, n, nct, population, readout, sources）
    ~ redefine_1（checked, population）
    ~ step（checked, population）
    ~ surmount（checked, population）
