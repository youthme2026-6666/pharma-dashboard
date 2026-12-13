# 阿斯利康单季产品销售额

取自[阿斯利康历季业绩公告](https://www.astrazeneca.com/investor-relations/results-and-presentations.html)中的单季 Product Sales year-on-year analysis。每期的原文地址、表号、全球合计与四个大区合计见 reports.csv。product_sales.csv 的 page 是 PDF 文件页码。2021 年三、四季度跨页，逐行定位。

- 单位为百万美元。取 World 和地区的金额列，忽略增速列。2021–2022 年先列新兴市场，再列美国，2023 年起两列次序相反。国际销售额等于新兴市场、欧洲、其他成熟市场之和。保留表内的负数，横线按报表精度记零。未出现的产品不补零。
- 单季只取产品销售额，不并入 Alliance Revenue 和 Collaboration Revenue。2025Q4 的 Enhertu 取[表 29](https://www.astrazeneca.com/content/dam/az/PDF/2025/Q4-FY/Full-year-Q4-2025-results-announcement.pdf#page=35)的 292。占总营收的分母取当期公告首页单季 Total Revenue。
- 保留每个治疗领域的其他产品明细，排除领域小计。2026 年起 Other Medicines 整组披露，不能按先前年份的比例拆分 Nexium。Seloken/Toprol-XL 与 Seloken 仍分别记录。2023 年 20-F 中的 Orphatys 拼写在公开层对齐到季报 Orpathys。
- 每行全球值必须等于四地区合计，每季全球与四地区分别与原表合计核对。2021–2025 各年产品合计与年报完全一致。公司报表按百万美元取整，单品逐季加总可能与年报相差 1 至 2。2022 年四季总营收分母合计比全年少 1。

更新时从下一季原表增加报告和明细，新产品须明确成员编号及分组。运行 `python3 -m unittest agent.tests.test_supplement_products`，核对新季的表号、页码、区域列顺序及原表合计。业务表与年报分别保留，网站构建时读取。
