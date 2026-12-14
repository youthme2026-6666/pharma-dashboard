# 公司页验收标准与覆盖

以礼来的交互路径为基准。清单按 2026 年 12 月 13 日构建时点记录。公司原表有的按业务或产品组合披露，不能把所有拆分行都视为单个药品。

- 关键事件需要有可查的记录、分类、日期、出处。可匹配产品的事件支持从详情进入、按药名过滤及跳转到对应期间。管线披露日期与获批日分开，融资申报与财报另列。记录数不代表独立事件数。
- 当季产品表按实际季度展示，主报表只有半年时独立选择产品季度。年度优先取年报。不以年度或半年金额平均填充单季，不把空白当零。源表和差额算法见 [季度数据目录](../../../agent/supplement)。
- 产品热力图按原始期间核对格数。切换频率、收入和同比后，选中格子必须同步更新版图与详情。方块应有可见名称和金额，按组筛选时保留该组完整明细行。小额、零值、负值均可点选。
- 非流动资产核对同一期末、币种及来源。明细和剩余差额需与合计相符。缺少分项时交代计算依据和可查期间。无拆分的公司只能转查已收录的业务、地区或财务数据。
- 执行 `python3 -m agent.core.run site` 后运行 `python3 -m master.check_site _site` 和 `BASE=http://127.0.0.1:8000/ node docs/finance-audit/2026-12-13/check-company-pages.cjs`。后者需要本地站点、Playwright 与 Chromium。省略 BASE 可验线上，SITE 指向同次发布的解包目录，LIVE_REV 指向发布版本。

## 财报趋势验收

- 从财报导航进入利润表、资产负债表或现金流量模块。三张报表各保留一处趋势图。收入拆分默认收起，有对应披露时可展开产品、业务分部或地区趋势。
- 在利润表和资产负债表的同一张图上，用常用指标按钮或科目下拉菜单切换数据。悬停查看金额，点柱子选期，核对同比或环比。现金流量图与本栏的期间选择器双向联动。各模块可单独展开所选期的出处并下载对应数据。
- 单季、半年、累计和年度分开比较。资产负债表按实际期末显示。现金与资金沿用其披露日期，独立展示可用资金和现金跑道。
- `check-company-pages.cjs` 逐家点击首条非流动资产明细，核对跳转后图中的科目、期末日期、柱子金额和从百万换算到亿的显示值。默认期末没有明细时，按页面提示切到最近可查的期末。同一分类下有多条明细时，逐条确认各自的趋势和金额。
- 阿斯利康另查资产负债表中的贸易及其他应付款、含租赁的流动债务和长期债务，以及现金流量模块中的员工福利信托购股标签。
- 运行同目录的 `check-report-trends.cjs`，环境与上面的浏览器验收相同。按原始 CSV 逐点核对净利润、总资产和经营现金流，单独核对由完整季度合计的累计净利润。复查旧链接、切换期间、出处和现金流图表联动。加 `WIDTH=375` 复查手机布局。

## 灰色栏目与财报复核

[逐字段修订与出处](statement-changes.csv) 以 [5f9ed5653f](https://github.com/youthme2026-6666/pharma-dashboard/commit/5f9ed5653fffda0a86c281f8803b3fcc9e052ff8) 为比较版本。共 9 家公司补入 110 个空值，更正 13 个已有值。资产和负债附注用于结构图与科目趋势，另行核对，未计入此次主表数字。

- 利润表补录 82 项。葛兰素史克把终止经营损益与所得税分开，Tempus 单列权益法投资损益，Praxis 核对州税。史赛克按次年 10-Q 单季比较列补齐 6 期，2024 年的减值未重复计入销管费用。
- 中国生物制药 2022 年两个半年沿用原合并口径。下半年用[原年报](https://www1.hkexnews.hk/listedco/listconews/sehk/2023/0428/2023042803397.pdf)减上半年。年度趋势保留[次年重列](https://www1.hkexnews.hk/listedco/listconews/sehk/2024/0429/2024042901184.pdf)后的全年值。两半年收入不可加总后与重列全年比，跨口径仅比较合并净利润、归母净利润。
- Sarepta 2024 年前三季按原表销售成本更正总毛利，分开处理产品和合作收入。Dyne 2024 年第三季度营业亏损取[首次申报](https://www.sec.gov/Archives/edgar/data/1818794/000095017024124572/dyn-20240930.htm)，与费用合计和净亏损核对。研发和管理费用的分季合计与全年各相差正负 1 千美元，沿用各期披露。
- 现金流量表补回 28 项。赛诺菲 2024–2025 年持续经营购置额与含 Opella 的经营现金流不可混算。Cullinan 2025 年第二、三季度无法从九个月累计支出确定单季金额。上述期间保留出处及说明。阿斯利康现金流下载列 buybacks 对应[员工福利信托购股](https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/R37.htm)。
- [阿斯利康 11 期负债原表](../../../agent/core/asset_sources/azn_liabilities.csv)区分流动、非流动和租赁负债，核对两组小计、总负债及含租赁债务。其他公司仅在同一申报、币种和时点匹配时拆出可验证的借款及应付款。原申报合并列示的科目不强拆。联营、合营和单列股权投资分别追踪。
- 收入构成有 76 家可查，其中 66 家有产品、65 家有地区、28 家有分部，口径可能重合。80 家可看营收同比变化，礼来保留量价汇拆分。仅有合并营收时不推断具体产品贡献。

[待核清单](review-queue.csv) 是本次修订后的快照。表内核对线索已从 18 项降到 0 项，仍有 11 家公司的 64 项上年同期有值而本期为空，须保留未披露、列报变动和提取遗漏等可能性。最新期中，[Mineralys](https://www.sec.gov/Archives/edgar/data/1933414/000193341426000144/mlys-20260930.htm) 未单列设备购置款，[Praxis](https://www.sec.gov/Archives/edgar/data/1689548/000168954826000089/prax-20260930.htm) 和 [Summit](https://www.sec.gov/Archives/edgar/data/1599298/000159929826000015/smmt-20251231.htm) 未单列合并营收。均未按零写入。

在仓库根目录执行 `python3 docs/finance-audit/2026-12-13/check-statement-data.py _site`，核对两处 CSV 下载、结构图负债合计及非流动资产同名科目。参数也可指向此版 Pages 解包目录。使用 `python3 -m agent.core.coverage --gaps-csv gaps.csv` 可生成当前待核清单。

## 覆盖范围

84 家中，45 家有季度拆分，21 家最细到半年，18 家暂未收录可用的产品拆分。季度或半年仅表示至少有该频率的一期可查。按相同口径用累计值相减所得的单季和用全年减上半年所得的下半年均标作推算，未按月数均摊。恒瑞 2026 年一至三季度按创新药分类及营收差额列示，不能与半年或年度的商品分类逐行对比。和黄医药、联影医疗的半年数据按收入附注分类。

非流动资产覆盖 1,555 个期末。验收分别检查有无可追溯分项、分项合计与总额的差额。存在差额时保留余额并展示已知科目，不把余额当成已披露的其他资产。标明了出处的季度业绩表和中报附注以本次归档为准，未来报告发布后需补录并再次核验。

## 逐家公司

下表按产品或业务收入拆分的最细可查频率统计，期数不含其他频率及前端合计。链接直达产品区。事件列包括单列的财报披露。

| 公司 | 最细频率或替代查询 | 分期数 | 首期至末期 | 事件记录 |
|---|---|---:|---|---:|
| [礼来](https://youthme2026-6666.github.io/pharma-dashboard/c/lly/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 32 |
| [强生](https://youthme2026-6666.github.io/pharma-dashboard/c/jnj/#view=products) | 季度 | 13 | 2023Q1 至 2026Q3 | 80 |
| [默沙东](https://youthme2026-6666.github.io/pharma-dashboard/c/mrk/#view=products) | 季度 | 19 | 2021Q3 至 2026Q3 | 256 |
| [艾伯维](https://youthme2026-6666.github.io/pharma-dashboard/c/abbv/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 162 |
| [辉瑞](https://youthme2026-6666.github.io/pharma-dashboard/c/pfe/#view=products) | 季度 | 22 | 2021Q1 至 2026Q3 | 206 |
| [百时美施贵宝](https://youthme2026-6666.github.io/pharma-dashboard/c/bmy/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 361 |
| [安进](https://youthme2026-6666.github.io/pharma-dashboard/c/amgn/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 620 |
| [吉利德](https://youthme2026-6666.github.io/pharma-dashboard/c/gild/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 171 |
| [再生元](https://youthme2026-6666.github.io/pharma-dashboard/c/regn/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 339 |
| [福泰制药](https://youthme2026-6666.github.io/pharma-dashboard/c/vrtx/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 242 |
| [诺和诺德](https://youthme2026-6666.github.io/pharma-dashboard/c/nvo/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 301 |
| [阿斯利康](https://youthme2026-6666.github.io/pharma-dashboard/c/azn/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 684 |
| [诺华](https://youthme2026-6666.github.io/pharma-dashboard/c/nvs/#view=products) | 季度 | 15 | 2023Q1 至 2026Q3 | 183 |
| [赛诺菲](https://youthme2026-6666.github.io/pharma-dashboard/c/sny/#view=products) | 季度 | 7 | 2025Q1 至 2026Q3 | 459 |
| [葛兰素史克](https://youthme2026-6666.github.io/pharma-dashboard/c/gsk/#view=products) | 季度 | 19 | 2022Q1 至 2026Q3 | 443 |
| [Moderna](https://youthme2026-6666.github.io/pharma-dashboard/c/mrna/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 38 |
| [Alnylam](https://youthme2026-6666.github.io/pharma-dashboard/c/alny/#view=products) | 季度 | 19 | 2022Q1 至 2026Q3 | 33 |
| [Ionis](https://youthme2026-6666.github.io/pharma-dashboard/c/ions/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 69 |
| [Arrowhead](https://youthme2026-6666.github.io/pharma-dashboard/c/arwr/#view=products) | 季度 | 12 | 2024Q1 至 2026Q4 | 43 |
| [BioNTech](https://youthme2026-6666.github.io/pharma-dashboard/c/bntx/#view=products) | 季度 | 19 | 2022Q1 至 2026Q3 | 43 |
| [CRISPR Therapeutics](https://youthme2026-6666.github.io/pharma-dashboard/c/crsp/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 42 |
| [传奇生物](https://youthme2026-6666.github.io/pharma-dashboard/c/legn/#view=products) | 地区 | 0 | — | 10 |
| [Sarepta](https://youthme2026-6666.github.io/pharma-dashboard/c/srpt/#view=products) | 季度 | 20 | 2021Q1 至 2026Q3 | 33 |
| [BioMarin](https://youthme2026-6666.github.io/pharma-dashboard/c/bmrn/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 44 |
| [Ultragenyx](https://youthme2026-6666.github.io/pharma-dashboard/c/rare/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 37 |
| [Intellia](https://youthme2026-6666.github.io/pharma-dashboard/c/ntla/#view=products) | 利润表 | 0 | — | 36 |
| [Beam](https://youthme2026-6666.github.io/pharma-dashboard/c/beam/#view=products) | 利润表 | 0 | — | 30 |
| [Krystal](https://youthme2026-6666.github.io/pharma-dashboard/c/krys/#view=products) | 地区 | 0 | — | 26 |
| [Insmed](https://youthme2026-6666.github.io/pharma-dashboard/c/insm/#view=products) | 季度 | 9 | 2024Q3 至 2026Q3 | 50 |
| [恒瑞医药](https://youthme2026-6666.github.io/pharma-dashboard/c/hengrui/#view=products) | 季度（创新药及营收差额） | 3 | 2026Q1 至 2026Q3 | 16 |
| [百济神州](https://youthme2026-6666.github.io/pharma-dashboard/c/beone/#view=products) | 季度 | 20 | 2021Q1 至 2026Q3 | 301 |
| [信达生物](https://youthme2026-6666.github.io/pharma-dashboard/c/innovent/#view=products) | 半年 | 5 | 2023H1 至 2025H2 | 8 |
| [康方生物](https://youthme2026-6666.github.io/pharma-dashboard/c/akeso/#view=products) | 半年 | 2 | 2024H1 至 2025H1 | 8 |
| [翰森制药](https://youthme2026-6666.github.io/pharma-dashboard/c/hansoh/#view=products) | 半年 | 4 | 2023H1 至 2026H1 | 18 |
| [石药集团](https://youthme2026-6666.github.io/pharma-dashboard/c/cspc/#view=products) | 半年 | 4 | 2023H1 至 2026H1 | 69 |
| [中国生物制药](https://youthme2026-6666.github.io/pharma-dashboard/c/sinobiopharm/#view=products) | 半年 | 3 | 2024H1 至 2026H1 | 18 |
| [科伦博泰](https://youthme2026-6666.github.io/pharma-dashboard/c/kelunbio/#view=products) | 半年 | 6 | 2023H1 至 2026H1 | 10 |
| [映恩生物](https://youthme2026-6666.github.io/pharma-dashboard/c/duality/#view=products) | 利润表 | 0 | — | 5 |
| [再鼎医药](https://youthme2026-6666.github.io/pharma-dashboard/c/zlab/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 33 |
| [和黄医药](https://youthme2026-6666.github.io/pharma-dashboard/c/hutchmed/#view=products) | 半年 | 11 | 2021H1 至 2026H1 | 8 |
| [君实生物](https://youthme2026-6666.github.io/pharma-dashboard/c/junshi/#view=products) | 半年 | 1 | 2026H1 至 2026H1 | 16 |
| [荣昌生物](https://youthme2026-6666.github.io/pharma-dashboard/c/remegen/#view=products) | 半年 | 6 | 2023H1 至 2026H1 | 8 |
| [三生制药](https://youthme2026-6666.github.io/pharma-dashboard/c/3sbio/#view=products) | 半年 | 6 | 2023H1 至 2026H1 | 8 |
| [复星医药](https://youthme2026-6666.github.io/pharma-dashboard/c/fosun/#view=products) | 业务分部 | 0 | — | 16 |
| [长春高新](https://youthme2026-6666.github.io/pharma-dashboard/c/changchun/#view=products) | 半年 | 5 | 2023H1 至 2026H1 | 16 |
| [智飞生物](https://youthme2026-6666.github.io/pharma-dashboard/c/zhifei/#view=products) | 半年 | 4 | 2023H1 至 2026H1 | 16 |
| [美敦力](https://youthme2026-6666.github.io/pharma-dashboard/c/mdt/#view=products) | 季度 | 26 | 2021Q1 至 2027Q2 | 31 |
| [直觉外科](https://youthme2026-6666.github.io/pharma-dashboard/c/isrg/#view=products) | 季度 | 19 | 2021Q1 至 2026Q3 | 24 |
| [波士顿科学](https://youthme2026-6666.github.io/pharma-dashboard/c/bsx/#view=products) | 季度 | 21 | 2021Q1 至 2026Q3 | 39 |
| [雅培](https://youthme2026-6666.github.io/pharma-dashboard/c/abt/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 29 |
| [史赛克](https://youthme2026-6666.github.io/pharma-dashboard/c/syk/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 36 |
| [爱德华生命科学](https://youthme2026-6666.github.io/pharma-dashboard/c/ew/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 26 |
| [碧迪](https://youthme2026-6666.github.io/pharma-dashboard/c/bdx/#view=products) | 业务分部 | 0 | — | 48 |
| [德康医疗](https://youthme2026-6666.github.io/pharma-dashboard/c/dxcm/#view=products) | 地区 | 0 | — | 27 |
| [GE 医疗](https://youthme2026-6666.github.io/pharma-dashboard/c/gehc/#view=products) | 季度 | 19 | 2022Q1 至 2026Q3 | 31 |
| [迈瑞医疗](https://youthme2026-6666.github.io/pharma-dashboard/c/mindray/#view=products) | 半年 | 4 | 2023H1 至 2026H1 | 16 |
| [联影医疗](https://youthme2026-6666.github.io/pharma-dashboard/c/unitedimaging/#view=products) | 半年 | 7 | 2023H1 至 2026H1 | 16 |
| [微创医疗](https://youthme2026-6666.github.io/pharma-dashboard/c/microport/#view=products) | 半年 | 1 | 2023H1 至 2023H1 | 7 |
| [赛默飞世尔](https://youthme2026-6666.github.io/pharma-dashboard/c/tmo/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 33 |
| [丹纳赫](https://youthme2026-6666.github.io/pharma-dashboard/c/dhr/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 29 |
| [IQVIA](https://youthme2026-6666.github.io/pharma-dashboard/c/iqv/#view=products) | 业务分部 | 0 | — | 28 |
| [查尔斯河实验室](https://youthme2026-6666.github.io/pharma-dashboard/c/crl/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 28 |
| [West 制药服务](https://youthme2026-6666.github.io/pharma-dashboard/c/wst/#view=products) | 业务分部 | 0 | — | 27 |
| [Illumina](https://youthme2026-6666.github.io/pharma-dashboard/c/ilmn/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 36 |
| [药明康德](https://youthme2026-6666.github.io/pharma-dashboard/c/wuxiapptec/#view=products) | 业务分部 | 0 | — | 16 |
| [药明生物](https://youthme2026-6666.github.io/pharma-dashboard/c/wuxibio/#view=products) | 半年 | 4 | 2023H1 至 2026H1 | 8 |
| [康龙化成](https://youthme2026-6666.github.io/pharma-dashboard/c/pharmaron/#view=products) | 半年 | 4 | 2023H1 至 2026H1 | 16 |
| [泰格医药](https://youthme2026-6666.github.io/pharma-dashboard/c/tigermed/#view=products) | 半年 | 4 | 2023H1 至 2026H1 | 16 |
| [凯莱英](https://youthme2026-6666.github.io/pharma-dashboard/c/asymchem/#view=products) | 半年 | 6 | 2023H1 至 2026H1 | 16 |
| [Veeva](https://youthme2026-6666.github.io/pharma-dashboard/c/veev/#view=products) | 季度 | 27 | 2021Q1 至 2027Q3 | 28 |
| [薛定谔](https://youthme2026-6666.github.io/pharma-dashboard/c/sdgr/#view=products) | 季度 | 14 | 2021Q1 至 2026Q3 | 27 |
| [Recursion](https://youthme2026-6666.github.io/pharma-dashboard/c/rxrx/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 43 |
| [Tempus AI](https://youthme2026-6666.github.io/pharma-dashboard/c/tem/#view=products) | 季度 | 14 | 2023Q2 至 2026Q3 | 23 |
| [Certara](https://youthme2026-6666.github.io/pharma-dashboard/c/cert/#view=products) | 地区 | 0 | — | 27 |
| [晶泰科技](https://youthme2026-6666.github.io/pharma-dashboard/c/xtalpi/#view=products) | 半年 | 2 | 2025H1 至 2026H1 | 5 |
| [英矽智能](https://youthme2026-6666.github.io/pharma-dashboard/c/insilico/#view=products) | 半年 | 1 | 2026H1 至 2026H1 | 3 |
| [Summit](https://youthme2026-6666.github.io/pharma-dashboard/c/smmt/#view=products) | 地区 | 0 | — | 57 |
| [Viking](https://youthme2026-6666.github.io/pharma-dashboard/c/vktx/#view=products) | 利润表 | 0 | — | 39 |
| [Exelixis](https://youthme2026-6666.github.io/pharma-dashboard/c/exel/#view=products) | 季度 | 23 | 2021Q1 至 2026Q3 | 32 |
| [Praxis](https://youthme2026-6666.github.io/pharma-dashboard/c/prax/#view=products) | 利润表 | 0 | — | 37 |
| [Mineralys](https://youthme2026-6666.github.io/pharma-dashboard/c/mlys/#view=products) | 利润表 | 0 | — | 28 |
| [Cullinan](https://youthme2026-6666.github.io/pharma-dashboard/c/cgem/#view=products) | 利润表 | 0 | — | 27 |
| [Dyne](https://youthme2026-6666.github.io/pharma-dashboard/c/dyn/#view=products) | 利润表 | 0 | — | 43 |
| [BridgeBio](https://youthme2026-6666.github.io/pharma-dashboard/c/bbio/#view=products) | 季度 | 16 | 2021Q2 至 2026Q3 | 55 |
