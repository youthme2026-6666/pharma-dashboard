# 公司页产品与财报验收

[看板首页](https://youthme2026-6666.github.io/pharma-dashboard/) · [阿斯利康](https://youthme2026-6666.github.io/pharma-dashboard/c/azn/?v=f93d7e500e#view=products) · [礼来](https://youthme2026-6666.github.io/pharma-dashboard/c/lly/?v=f93d7e500e#view=products) · [发布版本](https://github.com/youthme2026-6666/pharma-dashboard/commit/f93d7e500e5b1092472ad24cfcada8b039945af3) · [发布记录](https://github.com/youthme2026-6666/pharma-dashboard/actions/runs/49051915267)

逐家打开 Pages 上的公司页并核对 19 个区块。数据存在时检查渲染和交互，数据缺失时检查具体说明。每个公司页上方的「全部模块」可跳到各张图表。

两轮线上测试均通过 84 家公司页。另检查 9 个直达具体报表和期间的链接，验证 5 家公司的 390 像素宽手机视图。已在 GitHub 发布产物内核对 90 个页面、770 处站内引用和 669 份统一格式下载文件，未发现断链或金额不一致。原始文件、页面与下载采用相同的币种和披露单位。

## 覆盖与限制

- 共 84 家。65 家有产品收入数据，热力图、产品版图、产品详情均可联动。19 家没有入库的产品收入。76 家可看收入构成。
- 现有 8,733 行产品收入，含非药物业务和合并项。699 个原始披露项目中 211 个核实到单一品牌。[收入对照表](https://youthme2026-6666.github.io/pharma-dashboard/master/sales.json)保留未归并原因。一个产品可能使用过多个原始成员编号。
- 热力图逐期检查原始披露行数，并操作收入、同比、期间、显示范围、悬停、点击与版图联动。财报页核对利润表、现金流、资产负债、产品、分部、地区的可用页签和来源。产品原始周期按单季、半年、全年分别标注，年度视图也可显示由分期累计的金额。
- 所有公司保留同一组入口。只有礼来收录了价格、销量、汇率对增长的贡献。其余公司未填入估算数。按财报来源列示，不代表逐条独立审计原始披露。

## 药名与跨年核对

[药名依据](../../../master/evidence/drugs.json)共 441 条，对应 336 个成分与 324 个产品。其中 218 条来源没有明确的发布日期，保留为空。已验证产品身份不等于已验证每个国家、剂型和适应证对应的批准文号。[待复核清单](../../../master/queue/issues.json)仍有组合申报、多个临床试验共用一行、名称冲突等记录。

- [代号检索 AZD-9291](https://youthme2026-6666.github.io/pharma-dashboard/search/?q=AZD-9291%20%E9%94%80%E5%94%AE) 与中文名可定位到同一成分。输入替尔泊肽时，Mounjaro、Zepbound 各自保留销售序列。只查中文商品名穆峰达时，公司页只选中 Mounjaro。
- 阿斯利康 2023 年申报成员 Orphatys 在[年报正文](https://www.sec.gov/Archives/edgar/data/901832/000110465924025553/azn-20211231x20f.htm)中为 Orpathys。诺和诺德申报成员 Awigli 在[2024 年](https://www.sec.gov/Archives/edgar/data/353278/000162828025003924/caq42024.htm)和[2025 年](https://www.sec.gov/Archives/edgar/data/353278/000035327826000006/caq42025.htm)全年业绩表中为 Awiqli。仅对已核对申报纠正显示名，保留原编号。
- CRL 和 GEHC 共 26 行按 SEC 收入标签修正为产品或服务，金额保留。产品表里还可能有治疗领域、授权与合作收入、器械、服务等，不应把所有行相加作为单药收入。

## 逐家公司

公司链接直达产品区。项目是各公司披露成员数。品牌是其中已核对的成员数。分部、地区两列为原始记录行数。表中“暂缺”表示本版未收录该类数据。

|公司|原始周期|项目|品牌|产品记录|分部|地区|浏览器验证|
|---|---|---:|---:|---:|---:|---:|---|
|[礼来](https://youthme2026-6666.github.io/pharma-dashboard/c/lly/?v=f93d7e500e#view=products)|季|40|33|725|—|115|图表联动 ✓|
|[强生](https://youthme2026-6666.github.io/pharma-dashboard/c/jnj/?v=f93d7e500e#view=products)|季、年|15|0|189|63|112|图表联动 ✓|
|[默沙东](https://youthme2026-6666.github.io/pharma-dashboard/c/mrk/?v=f93d7e500e#view=products)|季、年|42|19|728|81|196|图表联动 ✓|
|[艾伯维](https://youthme2026-6666.github.io/pharma-dashboard/c/abbv/?v=f93d7e500e#view=products)|季、年|30|14|659|—|60|图表联动 ✓|
|[辉瑞](https://youthme2026-6666.github.io/pharma-dashboard/c/pfe/?v=f93d7e500e#view=products)|季、年|15|0|131|36|94|图表联动 ✓|
|[百时美施贵宝](https://youthme2026-6666.github.io/pharma-dashboard/c/bmy/?v=f93d7e500e#view=products)|季、年|28|18|542|—|88|图表联动 ✓|
|[安进](https://youthme2026-6666.github.io/pharma-dashboard/c/amgn/?v=f93d7e500e#view=products)|季、年|20|10|419|—|10|图表联动 ✓|
|[吉利德](https://youthme2026-6666.github.io/pharma-dashboard/c/gild/?v=f93d7e500e#view=products)|季、年|33|13|576|—|84|图表联动 ✓|
|[再生元](https://youthme2026-6666.github.io/pharma-dashboard/c/regn/?v=f93d7e500e#view=products)|季、年|5|0|39|—|—|图表联动 ✓|
|[福泰制药](https://youthme2026-6666.github.io/pharma-dashboard/c/vrtx/?v=f93d7e500e#view=products)|季、年|12|4|144|—|79|图表联动 ✓|
|[诺和诺德](https://youthme2026-6666.github.io/pharma-dashboard/c/nvo/?v=f93d7e500e#view=products)|年|21|10|104|10|19|图表联动 ✓|
|[阿斯利康](https://youthme2026-6666.github.io/pharma-dashboard/c/azn/?v=f93d7e500e#view=products)|年|59|38|210|—|70|图表联动 ✓|
|[诺华](https://youthme2026-6666.github.io/pharma-dashboard/c/nvs/?v=f93d7e500e#view=products)|年|30|17|112|4|—|图表联动 ✓|
|[赛诺菲](https://youthme2026-6666.github.io/pharma-dashboard/c/sny/?v=f93d7e500e#view=products)|暂缺|—|—|—|19|20|缺项说明 ✓|
|[葛兰素史克](https://youthme2026-6666.github.io/pharma-dashboard/c/gsk/?v=f93d7e500e#view=products)|年|12|0|36|4|12|图表联动 ✓|
|[Moderna](https://youthme2026-6666.github.io/pharma-dashboard/c/mrna/?v=f93d7e500e#view=products)|季、年|11|0|128|—|15|图表联动 ✓|
|[Alnylam](https://youthme2026-6666.github.io/pharma-dashboard/c/alny/?v=f93d7e500e#view=products)|季、年|6|4|144|—|—|图表联动 ✓|
|[Ionis](https://youthme2026-6666.github.io/pharma-dashboard/c/ions/?v=f93d7e500e#view=products)|季、年|16|0|180|—|—|图表联动 ✓|
|[Arrowhead](https://youthme2026-6666.github.io/pharma-dashboard/c/arwr/?v=f93d7e500e#view=products)|年|2|0|6|—|—|图表联动 ✓|
|[BioNTech](https://youthme2026-6666.github.io/pharma-dashboard/c/bntx/?v=f93d7e500e#view=products)|年|5|0|13|—|19|图表联动 ✓|
|[CRISPR Therapeutics](https://youthme2026-6666.github.io/pharma-dashboard/c/crsp/?v=f93d7e500e#view=products)|季、年|2|0|56|—|—|图表联动 ✓|
|[传奇生物](https://youthme2026-6666.github.io/pharma-dashboard/c/legn/?v=f93d7e500e#view=products)|暂缺|—|—|—|—|33|缺项说明 ✓|
|[Sarepta](https://youthme2026-6666.github.io/pharma-dashboard/c/srpt/?v=f93d7e500e#view=products)|季、年|6|4|75|—|12|图表联动 ✓|
|[BioMarin](https://youthme2026-6666.github.io/pharma-dashboard/c/bmrn/?v=f93d7e500e#view=products)|季、年|12|9|223|—|12|图表联动 ✓|
|[Ultragenyx](https://youthme2026-6666.github.io/pharma-dashboard/c/rare/?v=f93d7e500e#view=products)|季、年|4|0|78|—|110|图表联动 ✓|
|[Intellia](https://youthme2026-6666.github.io/pharma-dashboard/c/ntla/?v=f93d7e500e#view=products)|暂缺|—|—|—|—|—|缺项说明 ✓|
|[Beam](https://youthme2026-6666.github.io/pharma-dashboard/c/beam/?v=f93d7e500e#view=products)|暂缺|—|—|—|—|—|缺项说明 ✓|
|[Krystal](https://youthme2026-6666.github.io/pharma-dashboard/c/krys/?v=f93d7e500e#view=products)|暂缺|—|—|—|—|18|缺项说明 ✓|
|[Insmed](https://youthme2026-6666.github.io/pharma-dashboard/c/insm/?v=f93d7e500e#view=products)|季、年|2|1|24|—|78|图表联动 ✓|
|[恒瑞医药](https://youthme2026-6666.github.io/pharma-dashboard/c/hengrui/?v=f93d7e500e#view=products)|年|10|0|19|—|9|图表联动 ✓|
|[百济神州](https://youthme2026-6666.github.io/pharma-dashboard/c/beone/?v=f93d7e500e#view=products)|季、年|21|10|228|—|102|图表联动 ✓|
|[信达生物](https://youthme2026-6666.github.io/pharma-dashboard/c/innovent/?v=f93d7e500e#view=products)|半年、年|3|0|21|—|27|图表联动 ✓|
|[康方生物](https://youthme2026-6666.github.io/pharma-dashboard/c/akeso/?v=f93d7e500e#view=products)|半年|3|0|4|—|18|图表联动 ✓|
|[翰森制药](https://youthme2026-6666.github.io/pharma-dashboard/c/hansoh/?v=f93d7e500e#view=products)|半年、年|6|0|14|—|—|图表联动 ✓|
|[石药集团](https://youthme2026-6666.github.io/pharma-dashboard/c/cspc/?v=f93d7e500e#view=products)|半年、年|3|0|10|4|45|图表联动，资产负债有缺期提示 ✓|
|[中国生物制药](https://youthme2026-6666.github.io/pharma-dashboard/c/sinobiopharm/?v=f93d7e500e#view=products)|半年、年|4|0|13|15|—|图表联动 ✓|
|[科伦博泰](https://youthme2026-6666.github.io/pharma-dashboard/c/kelunbio/?v=f93d7e500e#view=products)|半年、年|3|0|23|—|26|图表联动 ✓|
|[映恩生物](https://youthme2026-6666.github.io/pharma-dashboard/c/duality/?v=f93d7e500e#view=products)|暂缺|—|—|—|—|—|缺项说明 ✓|
|[再鼎医药](https://youthme2026-6666.github.io/pharma-dashboard/c/zlab/?v=f93d7e500e#view=products)|季、年|11|4|196|—|—|图表联动 ✓|
|[和黄医药](https://youthme2026-6666.github.io/pharma-dashboard/c/hutchmed/?v=f93d7e500e#view=products)|年|8|0|37|10|6|图表联动 ✓|
|[君实生物](https://youthme2026-6666.github.io/pharma-dashboard/c/junshi/?v=f93d7e500e#view=products)|半年|4|0|4|—|12|图表联动 ✓|
|[荣昌生物](https://youthme2026-6666.github.io/pharma-dashboard/c/remegen/?v=f93d7e500e#view=products)|半年、年|6|0|20|—|14|图表联动 ✓|
|[三生制药](https://youthme2026-6666.github.io/pharma-dashboard/c/3sbio/?v=f93d7e500e#view=products)|半年、年|3|0|20|—|16|图表联动 ✓|
|[复星医药](https://youthme2026-6666.github.io/pharma-dashboard/c/fosun/?v=f93d7e500e#view=products)|暂缺|—|—|—|32|20|缺项说明 ✓|
|[长春高新](https://youthme2026-6666.github.io/pharma-dashboard/c/changchun/?v=f93d7e500e#view=products)|半年、年|6|0|33|—|57|图表联动 ✓|
|[智飞生物](https://youthme2026-6666.github.io/pharma-dashboard/c/zhifei/?v=f93d7e500e#view=products)|半年、年|8|0|21|—|24|图表联动 ✓|
|[美敦力](https://youthme2026-6666.github.io/pharma-dashboard/c/mdt/?v=f93d7e500e#view=products)|季、年|17|0|289|127|96|图表联动 ✓|
|[直觉外科](https://youthme2026-6666.github.io/pharma-dashboard/c/isrg/?v=f93d7e500e#view=products)|季、年|3|0|60|—|56|图表联动 ✓|
|[波士顿科学](https://youthme2026-6666.github.io/pharma-dashboard/c/bsx/?v=f93d7e500e#view=products)|季、年|14|0|215|51|52|图表联动 ✓|
|[雅培](https://youthme2026-6666.github.io/pharma-dashboard/c/abt/?v=f93d7e500e#view=products)|季、年|19|0|430|138|76|图表联动 ✓|
|[史赛克](https://youthme2026-6666.github.io/pharma-dashboard/c/syk/?v=f93d7e500e#view=products)|季、年|16|0|292|57|56|图表联动 ✓|
|[爱德华生命科学](https://youthme2026-6666.github.io/pharma-dashboard/c/ew/?v=f93d7e500e#view=products)|季、年|5|0|99|68|64|图表联动 ✓|
|[碧迪](https://youthme2026-6666.github.io/pharma-dashboard/c/bdx/?v=f93d7e500e#view=products)|暂缺|—|—|—|83|56|缺项说明 ✓|
|[德康医疗](https://youthme2026-6666.github.io/pharma-dashboard/c/dxcm/?v=f93d7e500e#view=products)|暂缺|—|—|—|—|56|缺项说明 ✓|
|[GE 医疗](https://youthme2026-6666.github.io/pharma-dashboard/c/gehc/?v=f93d7e500e#view=products)|季、年|2|0|48|117|15|图表联动 ✓|
|[迈瑞医疗](https://youthme2026-6666.github.io/pharma-dashboard/c/mindray/?v=f93d7e500e#view=products)|半年、年|8|0|33|—|6|图表联动 ✓|
|[联影医疗](https://youthme2026-6666.github.io/pharma-dashboard/c/unitedimaging/?v=f93d7e500e#view=products)|年|4|0|12|—|6|图表联动 ✓|
|[微创医疗](https://youthme2026-6666.github.io/pharma-dashboard/c/microport/?v=f93d7e500e#view=products)|半年|3|0|3|71|6|图表联动 ✓|
|[赛默飞世尔](https://youthme2026-6666.github.io/pharma-dashboard/c/tmo/?v=f93d7e500e#view=products)|季、年|3|0|84|60|112|图表联动 ✓|
|[丹纳赫](https://youthme2026-6666.github.io/pharma-dashboard/c/dhr/?v=f93d7e500e#view=products)|季、年|8|0|178|79|112|图表联动 ✓|
|[IQVIA](https://youthme2026-6666.github.io/pharma-dashboard/c/iqv/?v=f93d7e500e#view=products)|暂缺|—|—|—|81|84|缺项说明 ✓|
|[查尔斯河实验室](https://youthme2026-6666.github.io/pharma-dashboard/c/crl/?v=f93d7e500e#view=products)|季、年|2|0|56|84|140|图表联动 ✓|
|[West 制药服务](https://youthme2026-6666.github.io/pharma-dashboard/c/wst/?v=f93d7e500e#view=products)|暂缺|—|—|—|44|30|缺项说明 ✓|
|[Illumina](https://youthme2026-6666.github.io/pharma-dashboard/c/ilmn/?v=f93d7e500e#view=products)|季、年|6|0|168|57|97|图表联动 ✓|
|[药明康德](https://youthme2026-6666.github.io/pharma-dashboard/c/wuxiapptec/?v=f93d7e500e#view=products)|暂缺|—|—|—|16|9|缺项说明 ✓|
|[药明生物](https://youthme2026-6666.github.io/pharma-dashboard/c/wuxibio/?v=f93d7e500e#view=products)|半年、年|9|0|22|16|32|图表联动 ✓|
|[康龙化成](https://youthme2026-6666.github.io/pharma-dashboard/c/pharmaron/?v=f93d7e500e#view=products)|半年、年|7|0|34|—|6|图表联动 ✓|
|[泰格医药](https://youthme2026-6666.github.io/pharma-dashboard/c/tigermed/?v=f93d7e500e#view=products)|半年、年|5|0|21|—|18|图表联动 ✓|
|[凯莱英](https://youthme2026-6666.github.io/pharma-dashboard/c/asymchem/?v=f93d7e500e#view=products)|半年、年|6|0|33|—|20|图表联动 ✓|
|[Veeva](https://youthme2026-6666.github.io/pharma-dashboard/c/veev/?v=f93d7e500e#view=products)|季、年|8|0|132|—|132|图表联动 ✓|
|[薛定谔](https://youthme2026-6666.github.io/pharma-dashboard/c/sdgr/?v=f93d7e500e#view=products)|季|6|0|76|56|112|图表联动 ✓|
|[Recursion](https://youthme2026-6666.github.io/pharma-dashboard/c/rxrx/?v=f93d7e500e#view=products)|季、年|2|0|56|—|19|图表联动 ✓|
|[Tempus AI](https://youthme2026-6666.github.io/pharma-dashboard/c/tem/?v=f93d7e500e#view=products)|季、年|3|0|36|—|—|图表联动 ✓|
|[Certara](https://youthme2026-6666.github.io/pharma-dashboard/c/cert/?v=f93d7e500e#view=products)|暂缺|—|—|—|—|81|缺项说明 ✓|
|[晶泰科技](https://youthme2026-6666.github.io/pharma-dashboard/c/xtalpi/?v=f93d7e500e#view=products)|半年、年|3|0|6|—|9|图表联动 ✓|
|[英矽智能](https://youthme2026-6666.github.io/pharma-dashboard/c/insilico/?v=f93d7e500e#view=products)|半年、年|5|0|7|—|27|图表联动 ✓|
|[Summit](https://youthme2026-6666.github.io/pharma-dashboard/c/smmt/?v=f93d7e500e#view=products)|暂缺|—|—|—|—|2|缺项说明，营收去向有缺期提示 ✓|
|[Viking](https://youthme2026-6666.github.io/pharma-dashboard/c/vktx/?v=f93d7e500e#view=products)|暂缺|—|—|—|—|—|缺项说明，营收去向有缺期提示 ✓|
|[Exelixis](https://youthme2026-6666.github.io/pharma-dashboard/c/exel/?v=f93d7e500e#view=products)|季、年|3|2|84|—|84|图表联动 ✓|
|[Praxis](https://youthme2026-6666.github.io/pharma-dashboard/c/prax/?v=f93d7e500e#view=products)|暂缺|—|—|—|—|—|缺项说明，营收去向有缺期提示 ✓|
|[Mineralys](https://youthme2026-6666.github.io/pharma-dashboard/c/mlys/?v=f93d7e500e#view=products)|暂缺|—|—|—|—|—|缺项说明，趋势、营收去向有缺期提示 ✓|
|[Cullinan](https://youthme2026-6666.github.io/pharma-dashboard/c/cgem/?v=f93d7e500e#view=products)|暂缺|—|—|—|—|—|缺项说明，营收去向有缺期提示 ✓|
|[Dyne](https://youthme2026-6666.github.io/pharma-dashboard/c/dyn/?v=f93d7e500e#view=products)|暂缺|—|—|—|—|—|缺项说明，趋势、营收去向有缺期提示 ✓|
|[BridgeBio](https://youthme2026-6666.github.io/pharma-dashboard/c/bbio/?v=f93d7e500e#view=products)|季、年|5|1|55|—|—|图表联动 ✓|

## 复验方法

[浏览器走查脚本](check-company-pages.cjs)为独立的可选测试，使用 Node.js、Playwright 和 Chromium。在对应发布版本的仓库根目录执行 `node docs/finance-audit/2026-12-12/check-company-pages.cjs`。默认检查线上网址，`BASE` 可指定测试站点，`LIVE_REV` 用于区分缓存，`CHROME` 可指定浏览器路径。
