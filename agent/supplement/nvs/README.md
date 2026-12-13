# 诺华单季产品净销售额

[诺华各期财务报告](https://www.novartis.com/investors/financial-data/quarterly-results)中按治疗领域和成熟品牌列示的单季净销售额，单位为百万美元。reports.csv 的 source 指向产品表，product_sales.csv 的 page 为 PDF 页码。region_source 指向当季前 20 品牌美国及其他市场表。revenue 为净销售额加其他收入，与公司利润表口径一致。

- 2023 年使用 2024 年同季报告的持续经营比较列，排除山德士分拆前的合并收入。原季报另行列出的品牌和呼吸产品分类在重述后已归入其他产品。标记 included_in_other=1 的行取原报告，构建时从同季 OtherProducts 剔除，剩余项标记为 derived。该列仅用于这些历史行。2023 年原季度报告见 region_source 对应文件。
- 2023 年合同生产收入单季加总 1,487，20-F 年报 1,490，差 3 在其他分类反向抵消，两个口径都保留。2023–2025 年净销售额各年合计均与年报一致。2022 年及以前未收齐连续、同口径的持续经营数据，保留原有年报。
- 仅前 20 品牌有美国与其他市场拆分。原表单边空白且另一边等于全球值时按表内精度记零。其他品牌不分摊。2026Q2 Entresto 的美国值为 −2，见[当季表及脚注 5](https://www.novartis.com/sites/novartis_com/files/q2-2026-interim-financial-report-en.pdf#page=38)。2025Q4 起 Zolgensma Group 沿用 20-F 的 Zolgensma 成员。
- 新增报告和明细后运行 `python3 -m unittest agent.tests.test_supplement_products`。逐季核对产品净销售额、前 20 品牌总数和两个区域合计，逐行核对区域和全球金额。
