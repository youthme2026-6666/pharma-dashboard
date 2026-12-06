# 疾病金字塔 · 独立维护包

从「药城·空间盒子 v5」里把**疾病金字塔**单独拆出来：一份数据、一套连线规则、一个命令行工具、一个三维页面。
疾病在顶，越往下越基础：疾病 → 分型 → 靶点 → 药物 → 发现 → 开发与临床 → 审评 → 制造与质量 → 流通、诊断与可及。

## 30 秒上手

```bash
# 只需要 Python 3.8+，不用装任何包
python3 pyr.py check            # 检查数据（0 error 才能构建）
python3 pyr.py build            # 生成页面 → dist/
open dist/disease_pyramid.html  # 双击也行，离线可用
```

## 最常用的 8 条命令

| 想做什么 | 命令 |
|---|---|
| 看一个点的全部信息、进出连线、还缺什么 | `python3 pyr.py show drug:osimertinib` |
| 加一个点（先拿模板） | `python3 pyr.py new drug` → 填好 → `python3 pyr.py add drug --file my_drug.json` |
| 改文字字段 | `python3 pyr.py set drug:osimertinib year=2015 note="…"` |
| 加 / 断一条线 | `python3 pyr.py link drug:osimertinib targets egfr` · `unlink …` |
| 删之前看影响 | `python3 pyr.py impact node:pcr` |
| 删除 / 改名 / 合并重复 | `rm` · `rename` · `merge`（都会自动处理连线和别名） |
| 看这次改了什么 | `python3 pyr.py diff` |
| 发布（先过门槛） | `python3 pyr.py release --target artifact --note "补了 12 个适应证"` |

每条改数据的命令都会打印三件事：**连线变化**、**位置变化**、**这个点还缺哪些线**（能自动找到候选的直接给出命令）。
加 `--dry-run` 只看结果不写文件。

## 目录

```
pyr.py                 命令行入口（python3 pyr.py -h）
data/                  全部内容，一类实体一个 JSON（只通过 pyr.py 改）
config/
  layout.json          金字塔几何：层高、层宽、点大小、形态分区（改了会移动所有点）
  gates.json           发布目标与门槛
  baseline.json        历史欠账基线（发布成功后自动收紧）
  contracts/           下游正在使用的 id（统一空间 v7、空间盒子 v5）
pyramid/               工具本体：schema（规则唯一来源）、检查、布局、连线、构建、发布
web/                   页面模板：engine.js（通用三维引擎）、app.js（交互）、style.css、body.html
vendor/                three.js r128（MIT，离线页面用）
dist/                  生成物，不要手改
releases/<版本>/        每次发布的快照、连线、门槛报告
docs/                  文档（见下）
tests/                 python3 -m unittest discover -s tests ；浏览器冒烟测试 tests/smoke.js（可选）
```

## 在财务看板网站里

这个包放在财务看板仓库里，网站生成时（`python -m agent.core.run site`，在仓库根目录）会在子进程里调用：

- `pyr.py build --variant site --out _site/pyramid --home ../ --links <文件>`：生成 `/pyramid/` 和 `/pyramid/clinical.html`（完整 HTML，三维库走 CDN）。
  `--links` 的 JSON 可以是旧格式 `{公司 id: 看板网址}`，也可以是 `{"c": {公司 id: 看板网址}, "hub": {"base": "../hub/", "d"/"x"/"g"/"r"/"t"/"c": {id: 全景页键}}}`；
  有 `hub` 时每个实体面板顶部多一个“在整个项目里看”，临床竞争页的试验卡片能跳到药物的全景。
- `pyr.py export-hub --out <文件>`：给仓库全景页（`/hub/`）的精简导出（名字、连线、战场归属、获批状态），全景页只读这份导出，不直接读 `data/`。

这两条都不改 `data/`，也不经过发布门槛；在线 artifact 版本照旧用 `release --target artifact` 发布。

## 文档

| 文件 | 内容 |
|---|---|
| [docs/MAINTENANCE.md](docs/MAINTENANCE.md) | **维护手册**：加点、改线、删点、改名、合并，以及加点之后哪些线要处理 |
| [docs/RELEASE.md](docs/RELEASE.md) | 发布：四个目标、各自的门槛、与统一空间 v7 / 空间盒子 v5 的对接、回滚 |
| [docs/LINK_RULES.md](docs/LINK_RULES.md) | 24 条连线规则、8 种页面连线、每类实体新增清单（自动生成） |
| [docs/DATA_MODEL.md](docs/DATA_MODEL.md) | 每类实体的字段（自动生成） |
| [docs/CHECKS.md](docs/CHECKS.md) | 检查编号与门槛表（自动生成） |
| [docs/EVALUATION.md](docs/EVALUATION.md) | 内容与布局评估、这次修了什么、还欠什么 |
| [AGENTS.md](AGENTS.md) | 给其它 AI 助手的硬规则（让别的 Agent 维护时先读这个） |
| [CHANGELOG.md](CHANGELOG.md) | 发布记录（release 自动写） |

## 页面怎么读

- 每一层横向：上半部（疾病、分型、靶点、药物）按**治疗领域**分列；下半部（技术各层）按**药物形态**分区。
- 技术各层纵深：按阶段分带，同一带里越靠前越新。
- 点任何一个点，金线一层层追到底；右侧面板给出现状、缺口、证据和研究。
- 底部时间轴回到任何一年；左侧按缺口类型找疾病，每个疾病后面的 6 格是完整度。
- 链接可以直接定位：`#d-nsclc`（疾病）、`#r-osimertinib`（药物）、`#t-pcr`（技术）、`#j-imatinib`（路线）；旧写法 `#v-pyramid--d-nsclc` 和改名前的旧 id 也能打开。
