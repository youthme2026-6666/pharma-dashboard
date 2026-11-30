# 发布

> 发布 = 过门槛 → 生成产物 → 记一个版本。门槛按“发到哪里”不同而不同。

```bash
python3 pyr.py diff                                          # 这次改了什么（与上一个发布版本比）
python3 pyr.py check --target artifact                       # 只判断，不发布
python3 pyr.py release --target artifact --dry-run           # 走一遍，不写任何东西
python3 pyr.py release --target artifact --note "补了 12 个药物的适应证"
```

成功后：

- 产物写到 `dist/`；
- `releases/<版本>/` 留下 `snapshot.json.gz`（数据快照）、`edges.json`（页面连线）、`report.md`（门槛结果、问题统计、与上一版差异、产物 sha256）；
- `CHANGELOG.md` 顶部加一条；`data/meta.json → dataVersion` 改成新版本；
- `config/baseline.json`（历史欠账）自动收紧到当前数量。

版本号默认在上一版基础上 +0.0.1；改了规则或字段（schema）时手动进位：`--version 1.4.0`。

## 一、四个发布目标

| 目标 | 产物 | 用在哪里 | 拦下的条件 |
|---|---|---|---|
| `local` | `dist/disease_pyramid.html`（离线，three.js 内置，约 2 MB） | 自己看、发给别人双击打开 | 有 error |
| `artifact` | `dist/disease_pyramid_artifact.html` → 发布名 `index.html`；`dist/clinical_artifact.html` → 发布名 `clinical.html`（金字塔的 three.js 走 CDN；临床竞争页是 SVG，不用三维库；约 2.0 + 0.3 MB） | 两个文件一起发布到同一个在线链接 | error；欠账变多；新增实体不达新标准；下游 id 丢失；未确认的删除；超过 15 MB |
| `v7-feed` | `dist/pharma_feed.json`（原 `window.PHARMA` 的形状 + 别名表 + 版本号） | 药城统一空间 v7 的技术层与药物页 | 同上（只查 v7 用到的 id）；新节点没有 `pillar` |
| `v5-embed` | `dist/disease_pyramid.html` | 替换空间盒子 v5 里内嵌的旧金字塔 | 同 artifact（只查 v5 用到的 id） |

门槛定义在 `config/gates.json`，`docs/CHECKS.md` 有完整表格。

## 二、门槛逐条说明

**1. error 一律拦下。** 必填缺失、取值不合法、悬空引用、前置成环、分型与适应证不一致……任何目标都不能带 error 发布。
`python3 pyr.py check --level error` 查看。

**2. 欠账不许变多（棘轮）。** 现有数据里有不少 warn（例如 124 个药物没有适应证）。这些是历史欠账，允许保留，
但每个编号的数量不能超过 `config/baseline.json`。每次发布成功后，基线自动降到当前数量——修掉的欠账不会再回来。
确实需要放宽时（例如一次性导入一批追踪资产，暂时没有适应证）：

```bash
python3 pyr.py release --target artifact --reset-baseline "导入 Q4 追踪资产 40 个，适应证下周补"
```

理由会写进这次的 report.md。

**3. 新增的实体按新标准。** 与上一个发布版本相比新出现的实体，不能带这些问题：
C031（药物没有适应证）、C033（孤立靶点）、C034（孤立节点）、C035（同名药物）、C036（没有药物的疾病目录）、C038（建议连线不足）；
新增的深度疾病至少 5/6。也就是说：**旧账可以慢慢还，新账不许欠。**
改名得到的新 id 不算新增（内容是原来的）。

**4. 下游契约。** `config/contracts/` 记录了下游正在使用的 id：

| 契约 | 下游 | 记录的 id | 为什么 |
|---|---|---|---|
| `v7_unified_space` | 药城统一空间 v7 | 197 个节点、119 个药物 | 统一空间的技术层与药物页直接用这些 id |
| `v5_space_box` | 药城·空间盒子 v5 | 77 个药物、3 个疾病 | 空间盒子与疾病未来通过 `#r-<药物id>` 打开金字塔 |

这些 id 不见了（又没有别名）就报 C050（error）。改名用 `rename`、合并用 `merge`，都会留别名，契约照样满足。
下游开始或停止使用某些 id 时，直接编辑对应的 JSON（这是配置，不是内容）。

**5. 删除要确认。** 与上一版相比真正消失的实体（不含改名、合并、升级为深度疾病），需要加 `--ack-removals` 才能发布。
报告里会列出是哪些。

**6. 体积。** 在线页面上限 15 MB（现在约 1.5 MB）。

**7. 统一空间要有赛道。** 导出给 v7 时，新节点必须有 `pillar`（8 条赛道之一），否则统一空间不知道把它放在哪里。

## 三、与现有系统对接

### 在线页面（artifact）

`dist/disease_pyramid_artifact.html` 是按在线页面规范生成的单文件（没有 `<html>/<body>` 外壳、单一深色主题、
three.js r128 走 cdnjs / jsdelivr）。发布与更新：

1. `python3 pyr.py release --target artifact --note "…"`
2. 让 Claude 用 Artifact 把这个文件发布成在线页面；**更新时发布到同一个链接**，不要新建，否则别人手里的旧链接会停在旧版。
   当前链接（1.0.0 起）：https://claude.ai/artifact/Stt3nfQBcDRHgb5Qkkg8dQ
3. 打开页面抽查：总览、点一个疾病、点一个药物、播放一条路线。

### 药城统一空间 v7

v7 的构建脚本读的是原金字塔的 `PHARMA` 数据。`dist/pharma_feed.json` 保持同样的形状（stages、mods、diseases、drugs、nodes、
journeys、studies、techPillars、techSubdirs、synergyLinks……），另外多两个字段：

- `aliases`：改名 / 合并留下的“旧 id → 新 id”，v7 遇到找不到的 id 先查这张表；
- `feedVersion`：数据版本号，v7 可以在页面角落显示，方便核对两边是否同步。

交付：`python3 pyr.py release --target v7-feed --note "…"`，把 `dist/pharma_feed.json` 交给 v7 的数据构建步骤，替换原来的 PHARMA 来源。

### 空间盒子 v5

v5 里的金字塔是旧版 `pyramid4.html`（含两个运行时补丁）。替换为 `dist/disease_pyramid.html`：

- 链接兼容：v5 用 `#r-<药物id>` 打开金字塔，新页面支持；旧写法 `#v-pyramid--d-nsclc` 也支持；改过名的 id 按别名跳转。
- 交付：`python3 pyr.py release --target v5-embed`，再把 v5 中内嵌金字塔的那一段换成这个文件（或改成 iframe 指向它）。
- 这一步要改 v5 的文件，本包没有替你执行；替换前先在 v5 里点几个 `#r-` 链接确认能打开。

## 四、回滚

```bash
python3 pyr.py restore 1.0.3            # 先看会撤销什么
python3 pyr.py restore 1.0.3 --yes      # 执行：data/ 回到 1.0.3 发布时的样子
python3 pyr.py release --target artifact --note "回滚到 1.0.3"
```

别名表不回退（已经发出去的旧链接继续有效）。

## 五、发布前自查清单

- [ ] `python3 pyr.py check` 0 error
- [ ] `python3 pyr.py diff` 看过，改动都是有意的
- [ ] `python3 -m unittest discover -s tests` 通过（改过 pyramid/ 或 web/ 时必须）
- [ ] 打开 `dist/disease_pyramid.html` 抽查（改过 web/ 时可加跑 `node tests/smoke.js` 截图）
- [ ] `--note` 写清楚这次做了什么
