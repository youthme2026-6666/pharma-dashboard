# 药名、公司与跨模块对照

公司页的产品热力图上方可查找中文名、商品名、通用名或研发代号。查到多个产品时，先选品牌，再看该产品的收入与期间。产品详情里的别名可以打开原始出处。主界面的「检索」可查多个模块，问题页的「名字」列出已核对来源。

## 收录流程

1. [原文证据](evidence/drugs.json)保存品牌、成分、原文、网址、已知的原始日期和研发代码。没有明确发布日期时保留空日期。监管或公司来源对照不代表核验了每个剂型的批准文号。
2. [对照程序](catalog.py)按公司、成分、品牌、研发项目、方案、疾病、靶点和试验分配编号。复用各模块原编号，保留旧链接。跨语言名称必须有原文链条，新增证据须与已知名称同现并通过全词校验。含斜线的研发别名必须每一部分都独立指向同一成分。组合疗法和多品牌合计不拆分。
3. 财务更新在保存前按公司和原始成员编号核对历史归属。旧编号变到其他品牌或出现中英文冲突时拦截该次写入。新披露项可以保留原名、数据和出处，在未核实前不归属任何品牌。推导出的短名、模糊搜索和[待核俗称](../agent/search/aliases_pending.json)只能用于找候选。唯一的例外是收入表里“品牌名 + Sales / Revenue（, Net）”这种写法（Ionis “TRYNGOLZA Sales, Net”）：剩下的是一个全大写的品牌词时按品牌名认（`catalog.sales_brand`），多品牌合计和收入类型不认。财报只写“产品净收入”、公司原文逐期写明全部来自一个品牌的（BridgeBio 的 Attruby），在 `agent/supplement/brand_lines.json` 逐期登记原文和金额，读出时归到品牌。
4. 收入按报告主体和披露口径保留。跨年成员名变化只有在公司、品牌、币种、单位、分组一致且期间无重叠时才能接续。通用名可查到同一成分下多个品牌。不同品牌和合作方的金额分别列示。未披露的季度保持空缺，有年报时不重复叠加各季度。
5. 疾病金字塔通过 [LegacyDrugs](bridge.py) 读取对照，只有唯一的既存药物编号才可自动返回。催化剂关联药物、试验和财报品牌。检索与全景页保留原网址并补充统一编号。每次网站构建会重新核对数据。自动维护同步 [对照表](data/crosswalk)、[导出](dist)及[待复核清单](queue/issues.json)。

## 核对与维护

从仓库根目录执行下列命令。只有维护命令会更新主数据文件。

```sh
python3 master/m.py resolve 'AZD-9291'
python3 master/m.py resolve '穆峰达' --kind prd
python3 master/m.py resolve 'Merck' --kind co
python3 master/m.py check
python3 master/m.py coverage
python3 master/m.py eval
python3 -m unittest discover -s master/tests -t .
python3 master/m.py sync
python3 -m agent.core.run site
python3 -m master.check_site _site
python3 -m master.page_audit _site
```

新叫法提案可用 `python3 master/m.py propose 文件.json`。文件是一个与证据库格式一致的对象。用 `python3 master/m.py review` 查看序号。复核人须核对完整原文、出处、区域、剂型和授权主体后，使用 `python3 master/m.py apply 序号 --reviewer 复核人` 登记。该操作只用于给已有成分补证。再运行核对、同步与网站测试。身份冲突、合并、拆分和更改锚点须另行审查，不通过昵称或相似度自动放行。

## 阅读覆盖结果

- [覆盖统计](dist/coverage.json)中 mapped 代表已有编号对照，verified 代表该层有核验依据。管线表中的项目可以有申办方和历史编号而没有可验证的成分名。
- [收入逐项对照](dist/sales.json)以公司和披露成员为键。verified 为单一品牌，ingredient_only 仅识别到成分，conflict 包含多品牌或其他需保留原始范围的行，unmatched 为其余未归并项。业务线、器械、授权、服务和治疗领域合计也可能在财报产品表，不应视为药物数量。
- [未归并编号](dist/unmatched.json)与[复核清单](queue/issues.json)保留公司组、多个试验登记号、重名及其他冲突。MONDO、UNII 等外部锚点未完成覆盖。不会把候选身份计为已核验。
- 线上[各公司模块状态](https://youthme2026-6666.github.io/pharma-dashboard/master/companies.json)列出来源行数、可用报告周期与缺失原因。月份 3、6、12 分别为单季、半年、全年。
