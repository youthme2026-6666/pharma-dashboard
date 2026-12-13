# 公司页验收标准与覆盖

以礼来的交互路径为基准。清单按 2026 年 12 月 13 日构建时点记录。公司原表有的按业务或产品组合披露，不能把所有拆分行都视为单个药品。

- 关键事件需要有可查的记录、分类、日期、出处。可匹配产品的事件支持从详情进入、按药名过滤及跳转到对应期间。管线披露日期与获批日分开，融资申报与财报另列。记录数不代表独立事件数。
- 当季产品表按实际季度展示，主报表只有半年时独立选择产品季度。年度优先取年报。不以年度或半年金额平均填充单季，不把空白当零。源表和差额算法见 [季度数据目录](../../../agent/supplement)。
- 产品热力图按原始期间核对格数。切换频率、收入和同比后，选中格子必须同步更新版图与详情。方块应有可见名称和金额，按组筛选时保留该组完整明细行。小额、零值、负值均可点选。
- 非流动资产核对同一期末、币种及来源。明细和剩余差额需与合计相符。缺少分项时交代计算依据和可查期间。无拆分的公司只能转查已收录的业务、地区或财务数据。
- 执行 `python3 -m agent.core.run site` 后运行 `python3 -m master.check_site _site` 和 `BASE=http://127.0.0.1:8000/ node docs/finance-audit/2026-12-13/check-company-pages.cjs`。后者需要本地站点、Playwright 与 Chromium。省略 BASE 可验线上，SITE 指向同次发布的解包目录，LIVE_REV 指向发布版本。

## 财报趋势验收

- 每个已收录的利润表、资产负债表、现金流量表和收入拆分项目在原行内展示历史。柱高按行缩放，只用于比较该行的变化。点列联动选期、金额、同比和来源，点项目名可展开金额。逐期金额模式保留每行原始精度。
- 同一张流量表的年度、半年、单季分开展示。资产负债表按实际期末展示。同比匹配前一财年相同期间、同一个字段或拆分成员。前期缺数或非正时不显示增速。
- 现金流明细保留一份，和下方经营、开支及融资对比图双向选期。现金与资金按其自己的披露日期展示存量及跑道。没有同跨度原表的累计值只能在对比图查看，出处按组成期间查阅。
- 运行同目录的 `check-report-trends.cjs`，环境与上面的浏览器验收相同。逐家对照现金流 CSV 的全部经营现金流金额，逐频率复查双向选期、出处、悬停及逐期金额。加 `WIDTH=375` 复查手机布局。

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
