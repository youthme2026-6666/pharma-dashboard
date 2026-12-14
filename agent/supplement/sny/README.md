# 赛诺菲季度表

[赛诺菲投资者关系](https://www.sanofi.com/en/investors/financial-results-and-events/financial-results) 的季度销售表及合并利润表地址分别见 reports.csv 的 source、income。sales.csv 的行号指向销售工作簿 Feuil1 单季度区块，C 为全球、G 为美国。以原币单位列示的数除以一百万，展示单位为百万欧元。

剔除累计区、Company 或 Biopharma 总计和重复的上市新品小计。保留财报合并列出的疫苗组合。国际为全球减美国。单项四舍五入合计与官方总计的差异最大为 2 百万欧元，不分配给品牌。分母为合并利润表当季净销售额加其他收入，2025 年四季相加与年报总收入一致。下载新季度工作簿后应再次核验日期、计量单位、组合范围及原表行号。

## 现金流中的固定资产支出

`capex.csv` 每行对应 SEC 原表某一套全年或上半年披露，单位为百万欧元。原文地址和附注号见末两列。合并现金流量表购置款 `combined` 包含固定资产和无形资产。附注 Other segment information 按实付金额列示这两项。只取 `ppe`，同时核对 `ppe + intangibles = combined`。排除无形资产（含软件），不使用新闻稿中的调整后自由现金流。合并经营现金流 `cfo` 须与已入库同期数一致，全年减上半年得到下半年，统一口径自由现金流为经营现金流减实付固定资产购置款。

2024 和 2025 年，合并经营现金流包含已列为终止经营的 Opella，分部附注单列的固定资产购置款仅覆盖持续经营。详见 [2025 年报](https://www.sec.gov/Archives/edgar/data/1121404/000162828026008403/sny-20251231.htm) 和 [2025 半年报](https://www.sec.gov/Archives/edgar/data/1121404/000112140425000022/sny-20250630_d2.htm) 的现金流量表及分部信息。核对 `continuing_cfo + opella_cfo = cfo` 后，持续经营支出仅作来源旁注。禁止将终止经营的净投资现金流视为固定资产购置款。2021–23 年使用重分类前含消费保健业务的合并现金流和购置款。2026 年上半年经营现金流不再含 Opella，合并与持续经营范围一致。

后续新增资料须核对实际支付金额、合并范围和半年累计期间。执行统一入库时自动校验。离线测试命令为 `python3 -m unittest agent.tests.test_sanofi_cash`。
