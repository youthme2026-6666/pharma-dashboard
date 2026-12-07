# 给 AI 助手的规则（维护这个包之前必读）

这个包之前难维护，原因是内容散落在补丁脚本和页面代码里、连线没有规则、位置靠手调。现在全部收进了
「数据 + 规则 + 命令」。请按下面的规则工作，不要绕开工具。

## 硬规则

1. **只用 `python3 pyr.py` 改 `data/`。** 不要手写或用脚本直接改 `data/*.json`。确实需要批量改时，生成 JSON 后用
   `add --file`，或循环调用 `set / link`；改完必须 `python3 pyr.py check` 为 0 error。
2. **连线就是字段。** 加线用 `link`，断线用 `unlink`。不要在 `web/` 里画线、不要在 `pyramid/edges.py` 里为某个具体实体加特例。
3. **不要手放坐标。** 数据里没有坐标字段，也不要加。位置不对，按 `docs/MAINTENANCE.md` 第 7 节改它的数据。
4. **不要把内容写进代码。** `web/app.js`、`web/engine.js` 里不能出现具体疾病、药物、节点、试验的名字、id 或专门逻辑；
   不要恢复 `patch_*.js` 这类运行时补丁。需要新信息 → 先在 `pyramid/schema.py` 加字段 → 面板里通用地显示。
5. **不要改 `dist/`。** 它由 `build` / `release` 生成，下次构建会被覆盖。
6. **改 id 用 `rename`，去重用 `merge`。** 不要“删掉再加一个新 id”——下游（统一空间 v7、空间盒子 v5）和旧链接依赖别名表。
7. **删之前先 `impact`。** `rm` 被拦下时，按它给出的命令逐条处理，不要用 `--force` 绕过 block。
8. **规则只在 `pyramid/schema.py` 改。** 改完 `python3 pyr.py docs` 重新生成文档，跑 `python3 -m unittest discover -s tests`。
9. **不要手改 `config/baseline.json`。** 放宽欠账只能用 `release --reset-baseline "理由"`，理由会进报告。
10. **发布只用 `release`。** 不要手工复制 `dist/` 里的文件去替换线上页面或下游数据而跳过门槛。
    在线页面固定发布到 https://claude.ai/artifact/Stt3nfQBcDRHgb5Qkkg8dQ （更新同一个链接，不要新建）。

## 遇到什么 → 用什么

| 任务 | 命令 |
|---|---|
| 了解一个实体 | `show <类型:id>` |
| 找实体 | `ls <类型> --grep 关键词` · `ls drug --missing inds` · `ls node --where stage=pre` |
| 新增 | `new <类型>` 拿模板 → `add <类型> --file x.json` |
| 改文字 / 数值 | `set <类型:id> 字段=值` |
| 加 / 断连线 | `link / unlink <类型:id> <字段> <目标id>` |
| 疾病目录升级为深度疾病 | `promote catalog:<id> --json '{…}'` |
| 删除 | `impact` → `rm` |
| 改 id | `rename` |
| 重复实体 | `merge A B --fill` |
| 位置为什么在这 | `layout --explain <类型:id>` |
| 全量检查 | `check`（`--code C031 --all`、`--json`） |
| 进度 | `stats` |
| 这次改了什么 | `diff` |
| 发布 | `release --target local / artifact / v7-feed / v5-embed --note "…"` |
| 回滚 | `restore <版本> --yes` |
| 权益交易（授权、合作、收购） | `brief-deals <公司…> --out x.md` 出任务书 → `import-deals 结果.csv --by <调研者>` |
| 临床试验结果 | `brief-trials <疾病…> --out x.md` 出任务书 → `import-trials 结果.csv --by <调研者>`（一行一个终点） |
| 从适应证重新生成试验条目 | `seed-trials --reset`（只清掉 by=seed 的条目） |
| 临床战场（同一群病人）与方案归类 | `new arena` / `new regimen` → `add arena|regimen --file` |
| 给已有试验标覆盖格子、方案、地区、预计读出 | `tag-trials 标注.csv --by <调研者>`（一行一项试验；空格不改，写 - 清空） |
| 公司管线（资产 × 适应证 × 阶段） | 大药企由仓库根目录的 `python -m agent.pipelines.run` 自动采集（每周，见 `agent/pipelines/`）；对话里告知的小公司管线：整理成表 → `import-pipeline 管线.csv --by <调研者> --as-of <日期>`（一份完整清单加 `--snapshot --scope <公司>:manual`；零星更新不加）；看一家公司：`pipeline <公司>` |
| 研发事件（获批、递交、读出、终止） | 同一张表加 `event` 列（approval / filing / readout+ / readout- / start / stop / other）→ `import-pipeline`；只记进变化，不改条目 |

## 每次改完要汇报的

- 改了哪些实体（命令输出里的“已写入 / 已更新 / 已连上”）；
- 连线变化（+/−）与位置变化；
- `check` 的 error / warn 数量相对改动前的变化；
- 若要发布：`check --target <目标>` 的结论。

## 判断规则

- 命令输出里 “还需要处理” 的条目，就是这个实体还欠的连线。新增实体发布到线上前必须清零（“建议”级也要）。
- 来源不确定的内容（例如研究僧档案里的说法），写进字段时注明“据研究僧（未外核）”，不要当成已核实事实。
- 数字（人群占比、缺口数字）没有出处就留 `null` 或不填，不要编。
- 交易金额、试验数值只抄公告和论文原文，不换算、不估算；没有来源链接的记录只能是 C 级。
- 管线条目：有公司官方来源的（A 级）不会被没有来源的消息覆盖（要覆盖得加 `--force` 并说明理由）；阶段写原文（“Phase 2/3”取低阶段并在备注保留原文）。
- 整期导入（`--snapshot`）只用于完整清单；季报、新闻这类“本期更新”只合并，不能整期导入，否则会把没提到的条目都当成移出。
- 跨试验比较只并排展示，页面不给排名；对照组不同时页面会自动提示。
- 试验覆盖哪些格子（cells）按入组条件标，不按亚组分析标；拿不准的（例如是否允许既往化疗）只标确定的部分，在 note 里写明“未核”。
