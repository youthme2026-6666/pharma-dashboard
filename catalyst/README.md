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
python3 cat.py pull-pyramid clinical.html index.html
python3 cat.py pull-dashboard ../pharma-dashboard
python3 cat.py pull-funding ../agent/funding/out/funding.json   # 资金层：现金跑道、融资、市值（“公司”页）
python3 cat.py judge-brief / import-precedents out.json --by Claude    # 先例
python3 cat.py digest-brief / import-digest out.json --by Claude      # 读法
python3 cat.py results-brief -n 5 / import-results new.json           # 结果页
python3 cat.py ics                           # 日历订阅文件
python3 -m unittest discover -s tests -t .   # 单元测试
python3 tests/walk_nav.py                    # 导航走查：每个页面、面板、结果页都能回去
```

## 规则
1. 人工事件必须有来源；依据是公司 / 官方 / 法定的，必须有原文链接。第三方说法只能 C 级。
2. 改时间窗用 `set-window`，旧窗口留在预告史里；揭晓用 `happen`。
3. 模型写的内容（读法、先例、结果页）必须过核对：数字能在原文里找到；主要终点没达到，结果页最前面必须有“要紧”提示。
4. `build` 0 错误、单元测试和导航走查都通过，才发布 `dist/site/` 的两个文件。
5. 加新页面前先想清楚放在哪个顶栏页面下；任何浮层都要有 ×、能 Esc、能浏览器后退。
