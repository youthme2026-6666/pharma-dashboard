# 给编程助手的说明（AGENTS.md）

这个仓库是医药行业财务看板（多公司）：`companies/` 是公司清单，`data/<公司>/` 是数据，`agent/core/` 是多公司框架，`agent/adapters/` 是各数据来源的适配器，`agent/pipeline/` 是礼来细数据流程，`page/` 是公司详情页（以礼来为标准，所有公司共用，其他公司的数据由 `agent/core/pagedata.py` 换算）。完整说明见 `agent/SPEC.md`（第 0 部分是框架），动手之前先读它。

网站上还有独立维护的 `disease_pyramid/`（疾病金字塔，规则见它自己的 `AGENTS.md`，数据只用它的 `pyr.py` 改）、`catalyst/`（临床催化剂，规则见它的 `README.md`，数据只用它的 `cat.py` 改；`cat.py build` 0 错误、单元测试和 `tests/walk_nav.py` 通过才提交 `catalyst/dist/site/`，网站在独立快照上补充最新财报和主数据对照后发布到 `/catalyst/`），以及把金字塔和看板连起来的全景页 `/hub/`（`agent/core/hub.py`，见 SPEC 0.6）、检索页 `/search/` 和每个页面右下角的检索入口（`agent/search/`，见 SPEC 0.7；待核叫法只用于认名字，不写进任何模块的数据）。统一对象表（主数据）的设计在 `master/SPEC.md`（实现进度与用法见 `master/README.md`）：改公司 / 药 / 疾病的编号、名字配对、跨模块对照之前先读，新逻辑照它做。临床证据页 `/evidence/` 在 `evidence/`（只用标准库；规则见它的 `README.md`：每个数字带来源，`python3 evidence/build.py check` 0 处问题才提交；非小细胞肺癌的试验只读金字塔的 `trials.json`，不另抄一份）。催化剂的时间线索在 `agent/timing/`（读 SEC 文件全文抄“预计何时”的原话，见 SPEC 0.8；`raw/`、`out/` 由 `timing.yml` 写，不要手改）。资金层在 `agent/funding/`（只用标准库；`out/` 和 `raw/` 由 `funding.yml` 写，不要手改）。临床竞争页、药城统一空间、空间盒子已下线，代码在分支 `archive/space-box-clinical`；没有用户要求不要加回来。

## 常用命令（在仓库根目录运行）

```bash
python -m unittest discover -s agent/tests -t .      # 全部测试，不访问网络
python -m agent.core.run check                        # 核对公司清单和每家公司的数据
python -m agent.core.run site                         # 生成网站 _site/
python -m agent.core.contract _site                   # 出图规格核对：每张图每张表该有的数在不在、必填的格子满不满；--company bmy 看一家的全部缺口，--shrink 划掉补上的
python -m master.page_audit _site                     # 逐页检查公司页（无界面 Chrome，约 2 分钟）；--companies lly,hengrui 只查几家，--dump 目录 存下取到的文字
python -m master.page_audit.shots _site --cards cashflow,funds --out 目录   # 把指定模块逐家截图拼成总览图（每张 4 家，--per 6、--companies 可改）；改公司页后交付前逐张看
python -m agent.core.run backtest --company lly       # 回测解析器（需要 SEC_USER_AGENT 和网络）
python -m agent.core.run selftest                     # 检查 SEC、港交所、巨潮能否访问（GPT 停用时 OpenAI 一项只报“已停用”）
python -m agent.pipelines.run --company lilly         # 公司管线：每段排队给 Claude（state/pipelines/<公司>/llm/），答完再跑一次写原始记录（需要 SEC_USER_AGENT）；然后 (cd disease_pyramid && python3 pyr.py pipeline-build)
python -m agent.core.run auto --company <id>          # 只更新一家公司
(cd disease_pyramid && python3 -m unittest discover -s tests)   # 疾病金字塔自测
python3 evidence/build.py check                                 # 临床证据页：核对数据（来源、HR 区间、方案名、格子）
python -m agent.core.llmq list                        # 排队给 Claude 的模型问题（GPT 已停用，所有模型的活都在这里）；show <公司> <key> 看材料，answer <公司> <key> <文件> 存答案（下次更新时照样核对）
python -m agent.core.revenue_items status            # 收入构成各项的类型（kind）和口径（scheme）：status 看没定的，ask 排队提问，apply 收答案并写进 segments.csv
python -m agent.core.coverage                         # 每家公司的覆盖情况和缺的原因
python -m agent.search.names 'K药' 'MK-3475'          # 检索名录把一个叫法认成什么
```

## 规则

1. 代码兼容 Python 3.9，只用标准库；唯一例外是港股、A 股适配器和公司管线采集（`agent/pipelines/`，读公司管线 PDF）可以用 `pypdf` 读 PDF 文字（工作流里安装，导入放在函数里，别的模块不依赖它）。
2. 不要手工修改 `data/` 里已核对的数据（礼来 2026Q3 及以前是回测的标准答案）。新数据只能由流程写入。
3. 适配器遵守 `agent/adapters/base.py` 的接口和 `agent/core/schema.py` 的统一格式：只返回行和核对结果，不直接写统一格式文件；金额单位百万、注明币种和出处、推算的数标 `derived`；没披露的留空。
4. 解析规则改动后，测试和回测都必须通过。不要为了让核对通过而放宽容差；核对不过说明数据或规则有问题。容差只能按可解释的原因设定（例如按参与计算的四舍五入项数），并写明理由。
5. 模型的输出必须经过确定性核对（`agent/pipeline/verify.py`、`tasks.py` 和各适配器的核对）才能写入；不要删掉这些核对。2026-12 起 GPT 默认停用（`agent/config.json` 的 `gpt.enabled`、环境变量 `USE_GPT`），所有模型的活由 Claude 会话回答排队的问题（`agent/core/llmq.py`），答案同样只是提议、同样要过这些核对；回答时只抄材料里有的，不补、不猜。新加要模型判断的地方也走 `ctx.llm()` / `llmq.Responder` 排队，不要直接调 OpenAI（只有 `agent/pipeline/gpt.py` 能连 OpenAI）。
6. 公司清单 `companies/registry.json` 的格式规则在 `agent/core/registry.py`；代码、代码号、orgId 要能在官方清单（SEC、港交所、巨潮）里查到。
7. 页面：样式只用设计变量；公司页面（礼来为标准）的 CSS 类以 `ly-` 开头，首页以 `hm-` 开头，全景页以 `hb-` 开头；改公司页面后所有公司（包括礼来）都不能报错；礼来和其他公司一样按内容清单改，不要求保持原样；带 `data-co` 的元素都登记在内容清单里，增删时同步改清单（见 SPEC 0.5）；静态文字写在 HTML 里，脚本只在 `data-draw` 元素里写内容；不写死任何财务数字。所有指标、报表行、图例都要中英对照，英文取自 `agent/glossary.json`（新术语先加进术语表）。
8. 一家公司出问题不能影响其他公司：适配器里的网络、GPT 偶发失败只记提醒；可能写错数据时才算“必过”项失败。
9. 不要把任何密钥写进代码或提交记录；它们放在 GitHub Secrets。提交作者用 GitHub 的匿名邮箱。
10. 跨模块的公司对照（`disease_pyramid/config/dashboard_links.json`）只登记确认是同一家公司的；不确定就不写。
11. 处理 `dashboard-bot` issue 时：先看报告里“需要处理的问题”和是哪家公司，对照 SPEC 第 10 节；修好后在 issue 里说明原因和改动，并附上测试和回测结果。
12. 公司页的内容清单在 `page/contents.json`（人看的版本 `docs/page-contents.md`），页面按板块排：页头、核心指标，然后公司营收、利润、资产负债与现金、股价与估值、产品、关键事件。往公司页加内容或模块之前先查清单：已经有同一字段，或者已经有能看出同一趋势的内容（核心指标卡的小折线也算），就不再往前台加，只写“见「模块名」”或做链接；按产品拆的只放在「产品」板块，公司营收板块只按公司自己的口径拆（分部、业务线或治疗领域、地区、收入类型）。新内容先在清单登记（板块、量、粒度、展现形式、单位、数据字段、出现条件）；只对部分公司成立的内容（外购在研、季度、美股季报、药名等）写出现条件并在代码里实现，没有数据时整块不生成。清单的 debts 是现有页面还欠的，只能减少。改完运行 `python3 -m agent.core.page_contents`，`agent/tests/test_page_contents.py` 必须通过；发布前 `master/check_site.py` 按每页 `<meta name="ly-conditions">` 逐家核对出现条件，`python -m master.page_audit _site` 再用无界面 Chrome 逐页按看得见的文字检查（规则在 `master/page_audit/checks.py`），阻断项不过就不部署；改公司页后本地先跑这两道。
13. 每张图、每张表的出图规格在 `page/contract.json`：哪些数据必须输出、哪些格子必须填满、哪些可以空。加新模块先写规格；改规则不能为了让核对通过，放宽要写明是哪类公司、为什么。公司确实没披露的写进 `reasons`，要有原文出处和核对日期；没查过的不要写“没披露”。欠账单 `page/contract_debts.json` 只能减少（`--shrink`），不能手加。发布前 `python -m agent.core.contract _site` 不过就不部署。
