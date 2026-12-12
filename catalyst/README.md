# 催化剂 · 维护包 v12.0.0

一个看临床催化剂的小产品：接下来会揭晓什么（时间带）、按月怎么排（日历）、已经揭晓的成没成（结果）。数据由模型按规则维护，代码核对后才上页面。

在线页面：https://youthme2026-6666.github.io/pharma-dashboard/catalyst/（GitHub 网站，每天自动更新）；
Claude 里的版本 https://claude.ai/artifact/Rcdu6XUmiZDE2Y8HWEKkdU 能接 Google 日历（“我的日程”），由维护会话发布同一份 `dist/site/`。
代码位置：本仓库的 `catalyst/` 目录（和财务看板共用仓库，`pull-dashboard ..` 直接读 `companies/registry.json`）。
产品结构和导航规则见 `docs/PRODUCT.md`；各部分设计见 `docs/TIMELINE.md`、`docs/CALENDAR.md`、`docs/RESULTS.md`；版本记录见 `docs/DESIGN.md`。

## 四个页面
| 页面 | 地址 | 看什么 |
|---|---|---|
| 时间带 | `#`（默认） | 接下来 3 / 6 / 12 个月的揭晓，一行一个药，可按领域 / 疾病 / 公司 / 机制分组；选中后右侧详情，下方成绩对比与获批 / 排队 |
| 日历 | `#calendar` | 月格子：临床读出、审批与政策、行业会议、公司事件、我的日程 |
| 结果 | `#results` | 所有已揭晓的试验，点开是结果页（`#r-试验id`） |
| 说明 | `#about` | 四个页面、数据状态、维护方式、口径、核对清单 |

## 目录
| 路径 | 内容 |
|---|---|
| `cat.py` | 维护工具（只用 Python 标准库，3.9+） |
| `config/rules.json` | 时间写法、精度、依据、推算时滞、逾期口径、读法与先例的限制 |
| `config/*_prompt.md` | 给维护模型的写法：读法（digest）、先例（judge）、结果页（results）、每日维护（maintain） |
| `data/curated.json` | 人工核对的事件（每条带来源） |
| `data/results.json` | 结果页（模型写、代码核对） |
| `data/digest.json`、`data/precedents.json` | 读法、先例（模型写、代码核对） |
| `data/calendar.json` | 行业会议（带来源）、CHMP 会期、疾病 ↔ 会议对应 |
| `data/tickers.json`、`data/mech.json`、`data/sources.json` | 公司、机制、数据源登记 |
| `data/_pyramid_*.json`、`data/_dashboard_*.json`、`data/_ctgov_snapshot.json` | 外部快照（用 pull / sync 命令刷新，不要手改） |
| `web/template.html` | 页面（不写任何具体内容，全部来自数据） |
| `tests/` | 单元测试、导航走查（`walk_nav.py`）、时间带压力测试（`stress_timeline.py`） |
| `../.github/workflows/catalyst-daily.yml` | 每日同步（仓库根目录，每天 22:17 UTC）：登记号、公司清单、资金层快照 → build、测试、走查通过才提交 → 触发网站重新生成 |

## 常用命令
```bash
python3 cat.py build                         # 合并 → 推算 → 核对 → 生成 dist/（有错误时返回 1）
python3 cat.py check                         # 只核对
python3 cat.py ls --days 90                  # 未来 90 天
python3 cat.py show <事件 id>                # 一条事件：预告史、股票、来源
python3 cat.py brief                         # 待核清单（逾期、临近末端、未公布、C 级）
python3 cat.py set-window <id> --win 2027-Q1 --by "出处" --src https://...
python3 cat.py happen <id> --date 2027-01-15 --res pos --text "原文" --src https://... --move "AZN:+3.1%:2027-01-15"
python3 cat.py sync ctgov                    # 需联网：登记主要完成日 → 没有公司指引的读出窗口
python3 cat.py pull-pyramid ../disease_pyramid/dist/disease_pyramid.html   # 只刷新药物、公司、管线资产（每日工作流先 pyr.py build）
python3 cat.py sync-registry ..                  # 看板公司清单并入股票清单；没对上金字塔的公司按名字补对照
python3 cat.py pull-dashboard ..                 # 看板公司清单、财报摘要、产品拆分，金字塔管线记录
python3 robot/patrol.py                          # 内容巡检机器人（需要 playwright + chromium）
python3 robot/audit.py                           # 静态排查（不开浏览器，build 之后跑）
python3 cat.py discover ctgov                    # 需联网：三期 / 已申报却没有揭晓的药，按药名找 III 期试验（登记推算，C 级）
python3 cat.py pull-funding ../agent/funding/out/funding.json   # 资金层：现金跑道、融资、市值（“公司”页）
python3 cat.py judge-brief / import-precedents out.json --by Claude    # 先例
python3 cat.py digest-brief / import-digest out.json --by Claude      # 读法
python3 cat.py results-brief -n 5 / import-results new.json           # 结果页
python3 cat.py ics                           # 日历订阅文件
python3 -m unittest discover -s tests -t .   # 单元测试
python3 tests/walk_nav.py                    # 导航走查：每个页面、面板、结果页都能回去
```

## 公司页和内容巡检机器人
- “公司”页（`#companies`）：点一家公司，右侧第一层是摘要（营收、研发、资金、下一次揭晓），下面分标签：概览、产品、经营、资金、管线、揭晓；
  点产品或药进第三层详情（`#companies/c-代码/p-产品` / `d-药` / `x-管线资产`），“← 公司名”、Esc、浏览器后退一层层退回。
  数据：财报摘要和产品拆分来自同仓库的财务看板（`data/_dashboard_fin.json`），管线来自疾病金字塔（`data/_pyramid_pipeline.json`），
  都由 `cat.py pull-dashboard ..` 生成；资金来自资金层快照。空的栏目写明缺什么、为什么（`data-empty`）。
  “管线”列全：除了药物库里的药，公司管线采集里这家公司还在申报里的全部资产（`data/_pyramid_coassets.json`，`pyramid_coassets()`）
  也按阶段列出，标“申报原文”（还没归并到药物库；和清单里的药同名的不重复列），点开看公司写的适应证、阶段和出处；每个阶段先列几个，其余点“再列”。
- 巡检机器人 `robot/patrol.py`：用浏览器点遍每家公司、每个标签、每个产品、每个药（“申报原文”资产每家抽 3 个），再点几条揭晓，按 `config/inspect_rules.json`
  （按公司类型规定该有哪些栏目；三期和已申报的药要有接下来的揭晓；药要有适应证等）找出错误、缺失、过期。
  近四季营收折合不到 5000 万美元（`prod_min_revenue_musd`，还没有产品上市）的公司，没有产品拆分只记“信息”，不算缺失。只报告不改数据：
  `dist/inspect_report.md`（完整）和 GitHub 上带 `content-check` 标签的“内容巡检”issue（每天覆盖成最新一份）。补数据时以它为清单。
- 静态排查 `robot/audit.py`：不开浏览器，直接读 `dist/catalysts.json`，每家公司、每个药、每个产品都过一遍（巡检机器人每家只抽几个），
  按“计算 / 渲染”“材料没找到”“材料不全”“提示”归类计数：三期 / 已申报药没有接下来的揭晓、财报产品对不上药（缺商品名 ↔ 通用名）、
  治疗方案混进药物清单、资产名残留商标符号或半个括号、药物库阶段落后于公司申报、研发代号标成已上市等。
  写 `dist/audit_report.md`（分类计数表放进“内容巡检”issue）和 `dist/audit_report.json`。“计算 / 渲染”类应为 0，出现就是代码回归。

## 自动补的两类揭晓
- 公司指引（`from: guidance`，B 级）：公司自己说“预计何时出数据 / 递交 / 审批”。两处来源：业绩公告里的里程碑
  （`disease_pyramid/research/milestones/`，GPT 摘录种类和时间说法，核对过原话在文件里、时间说法在原话里），
  和管线原始记录原话里顺带写的时间（`guide_events()` 固定规则认，只认将来时）。只看最近 200 天，同一个药已经有同类、时间窗重叠的揭晓就不加。
- 登记推算（`from: registry`，C 级）：三期 / 已申报却没有任何接下来揭晓的药，按药名在 ClinicalTrials.gov 找 III 期试验，
  核对干预措施里有这个药名（整词）、申办方是这家公司，按主要完成日 + 1~4 个月推读出窗口。公司给出时间后用 set-window 替换。

## 规则
1. 人工事件必须有来源；依据是公司 / 官方 / 法定的，必须有原文链接。第三方说法只能 C 级。
2. 改时间窗用 `set-window`，旧窗口留在预告史里；揭晓用 `happen`。
3. 模型写的内容（读法、先例、结果页）必须过核对：数字能在原文里找到；主要终点没达到，结果页最前面必须有“要紧”提示。
4. `build` 0 错误、单元测试和导航走查都通过，才发布 `dist/site/` 的两个文件。
5. 加新页面前先想清楚放在哪个顶栏页面下；任何浮层都要有 ×、能 Esc、能浏览器后退。
