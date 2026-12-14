"""非流动资产明细，金额均为报表币种百万。构建站点只读，不联网。

优先取已通过核对的原报表整段（含期初或同期比较列）；其次取 SEC
companyfacts 同一申报、同一时点的标准标签。差额只进图表剩余面积，
不生成虚构的“其他资产”科目。python -m agent.core.asset_detail --refresh
更新变动公司的 SEC 缓存，不改动主表和取数规则。
"""
import argparse
import csv
import hashlib
import json
import math
import re
from pathlib import Path

from ..adapters.cn_pdf import parse_value
from ..pipeline.sec import SEC, SecError
from . import liability_detail as liabilities, report_liabilities

ROOT = Path(__file__).resolve().parents[2]
OTHER = "other_noncurrent_assets"
NAMES = {
    "equity_method_investments": ("权益法投资", "Equity method investments"),
    "restricted_cash_and_other_assets": ("受限现金及其他资产", "Restricted cash and other assets"),
    "right_of_use_and_other": ("使用权资产及其他非流动资产", "Right-of-use assets and other non-current assets"),
    "debt_securities": ("非流动可供出售债券", "Available-for-sale debt securities, noncurrent"),
    "ppe_and_finance_leases": ("固定资产及融资租赁使用权资产", "Property, plant, equipment and finance lease assets"),
    "equity_investees": ("股权投资", "Investment in equity investees"),
    "related_parties": ("应收关联方款", "Amounts due from related parties"),
    "investments": ("长期投资", "Long-term investments"),
    "marketable_securities": ("非流动有价证券", "Marketable securities"),
    "restricted_investments": ("受限投资", "Restricted investments"),
    "operating_lease_assets": ("经营租赁使用权资产", "Operating lease right-of-use assets"),
    "deposits": ("押金", "Deposits"),
    "associates": ("联营及合营投资", "Investments in associates and joint ventures"),
    "other_investments": ("其他投资", "Other investments"),
    "goodwill_intangibles": ("商誉及无形资产", "Goodwill and intangible assets"),
    "goodwill": ("商誉", "Goodwill"),
    "intangibles": ("无形资产", "Intangible assets"),
    "ppe": ("固定资产", "Property, plant and equipment"),
    "right_of_use": ("使用权资产", "Right-of-use assets"),
    "derivatives": ("衍生金融工具", "Derivative financial instruments"),
    "other_receivables": ("其他应收款", "Other receivables"),
    "ppe_prepayment": ("购置固定资产预付款", "Advance payments for property, plant and equipment"),
    "time_deposits": ("定期存款", "Time deposits"),
    "tax_assets": ("非流动所得税资产", "Non-current income tax assets"),
    "collaboration_lease": ("合作项目预付租赁款", "Collaboration prepaid leases"),
    "tax_receivable": ("应收所得税", "Income tax receivable"),
    "deferred_tax": ("递延所得税资产", "Deferred tax assets"),
    "financial_assets": ("金融资产", "Financial assets"),
    "other_nonfinancial_assets": ("其他非金融资产", "Other non-financial assets"),
    "other_financial_assets": ("其他金融资产", "Other financial assets"),
    "investment_property": ("投资性房地产", "Investment property"),
    OTHER: ("其他非流动资产", "Other non-current assets"),
}
REPORT_ZH = {
    "Investments in associates": "联营企业投资", "Interests in associates": "联营企业投资",
    "Investments in joint ventures": "合营企业投资", "Interests in joint ventures": "合营企业投资",
    "Equity investment designated at fair value through other comprehensive income": "指定以公允价值计量且变动计入其他综合收益的股权投资",
    "Equity investments designated at fair value through other comprehensive income": "指定以公允价值计量且变动计入其他综合收益的股权投资",
    "Long-term equity investment — Summit Therapeutics Inc.": "长期股权投资 · Summit Therapeutics",
    "Long-term equity investment": "长期股权投资",
    "Other receivables and prepayments": "其他应收款及预付款项",
    "Other non-financial assets": "其他非金融资产",
    "Bank deposits": "银行存款", "Bank deposit": "银行存款",
    "Prepayments, other receivables and other assets": "预付款项、其他应收款及其他资产",
    "Non-pledged time deposits": "未质押定期存款",
    "Deposits, prepayments and other receivables": "按金、预付款项及其他应收款",
    "Prepayments for purchase of property, plant and equipment": "购置固定资产预付款",
    "Prepayments for acquisition of long-term assets": "购置长期资产预付款",
    "Prepayments and other receivables": "预付款项及其他应收款",
    "Pledged deposits": "已质押存款",
    "Finance lease receivables": "应收融资租赁款",
    "Term deposits": "定期存款",
    "Other long-term deposits and prepayments": "其他长期按金及预付款项",
    "Contract assets": "合同资产", "Contract cost": "合同成本",
    "Prepayments and other assets": "预付款项及其他资产",
    "Prepayments and other asset": "预付款项及其他资产", "Prepayments": "预付款项",
    "Derivative instruments": "衍生工具", "Derivative financial assets": "衍生金融资产",
    "Other long-term prepayments and receivables": "其他长期预付及应收款",
    "Financial assets measured at fair value": "按公允价值计量的金融资产",
    "Other assets": "其他资产", "Term deposits and other deposits": "定期及其他存款",
    "Trade receivables": "应收账款",
}
GROUPS = {"investments": ("investments", "equity_investees", "associates", "other_investments",
                           "marketable_securities", "restricted_investments", "equity_method_investments", "debt_securities"),
          "goodwill_intangibles": ("goodwill_intangibles", "goodwill", "intangibles"),
          "ppe": ("ppe", "ppe_and_finance_leases")}
ACC = re.compile(r"^SEC [^ ]+ (\d{10}-\d{2}-\d{6})")
# 只取合并、净额、非流动口径。不把寿命有限的无形资产当成所有无形资产，
# 不将递延税项、使用权资产等与可能包含它们的 OtherAssetsNoncurrent 相加。
TAGS = {
    "us-gaap": {
        "ppe": "PropertyPlantAndEquipmentNet", "goodwill": "Goodwill",
        "intangibles": "IntangibleAssetsNetExcludingGoodwill",
        "goodwill_intangibles": "IntangibleAssetsNetIncludingGoodwill",
        "investments": "LongTermInvestments",
        "marketable_securities": "MarketableSecuritiesNoncurrent",
        "debt_securities": "AvailableForSaleSecuritiesDebtSecuritiesNoncurrent",
        "ppe_and_finance_leases": "PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization",
        "deferred_tax": "DeferredIncomeTaxAssetsNetNoncurrent",
        "right_of_use": "OperatingLeaseRightOfUseAsset",
    },
    "ifrs-full": {
        "ppe": "PropertyPlantAndEquipment", "goodwill": "Goodwill",
        "intangibles": "IntangibleAssetsOtherThanGoodwill",
        "goodwill_intangibles": "IntangibleAssetsAndGoodwill",
        "associates": "InvestmentsAccountedForUsingEquityMethod",
        "investment_property": "InvestmentProperty", "deferred_tax": "DeferredTaxAssets",
    },
}


def _json(path):
    return json.loads(path.read_text(encoding="utf8")) if path.is_file() else {}


def _csv(path):
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _item(key, value, tag=None, label=None):
    zh, en = NAMES.get(key, (REPORT_ZH.get(label, label), ""))
    # 同一大类下的联营、合营或单列股权投资必须保留各自名称和历史。
    zh = REPORT_ZH.get(label, zh)
    if label and label.startswith("Financial assets"):
        if "profit or loss" in label or "FVTPL" in label:
            zh = "以公允价值计量且变动计入当期损益的金融资产"
        elif "comprehensive income" in label:
            zh = "以公允价值计量且变动计入其他综合收益的金融资产"
    if label and re.search("[一-鿿]", label[0]):
        zh = label
    elif label and zh != label:
        en = re.split(r"\s+[一-鿿]", label, maxsplit=1)[0]
    group = next((k for k, members in GROUPS.items() if key in members), OTHER)
    return dict(key=key, zh=zh, en=en, value=round(value, 6), tag=tag or en or zh, group=group)


def _matches(row, controls):
    return all(controls.get(k) not in (None, "") and row.get(k) not in (None, "")
               and round(float(row[k]), 6) == round(float(controls[k]), 6)
               for k in ("total_assets", "total_current_assets"))


def _sum_ok(items, total):
    return bool(items) and all(math.isfinite(i["value"]) and i["value"] >= 0 for i in items) and (
        abs(sum(i["value"] for i in items) - total) <= (len(items) + 2) * 0.00000051)


def _report_key(label, idx):
    text = re.sub(r"\s+", "", label.lower())
    for key, (zh, en) in NAMES.items():
        if text == zh or text == en.replace(" ", "").lower():
            return key
    if re.match(r"propertyandequipment|property,plantandequipment", text):
        return "ppe"
    if re.match(r"(other)?intangibleassets", text):
        return "intangibles"
    if text.startswith("goodwill"):
        return "goodwill"
    if text.startswith(("rightofuseassets", "right-of-useassets")):
        return "right_of_use"
    if text.startswith("otherfinancialassets"):
        return "other_financial_assets"
    if text.startswith(("investmentpropert", "投资性房地产")):
        return "investment_property"
    if text.startswith(("investmentin", "investmentsin", "interestsin", "investmentofanassociate")):
        return "associates"
    if text.startswith(("长期股权投资", "其他非流动金融资产", "其他权益工具投资", "债权投资", "其他债权投资",
                        "long-termequityinvestment", "long-terminvestment", "equityinvest", "equityinstrument",
                        "investmentsaccounted", "equity-accounted")):
        return "investments"
    if text.startswith(("deferredtaxassets", "deferredincometaxassets")):
        return "deferred_tax"
    return "line_%d" % idx


def _report_items(rec, row, total):
    """从报表小计锁定行区间，禁止跨到流动资产里的同名金融资产。"""
    unit = rec.get("unit") or {}
    prior = row["source"].endswith("（上年末比较数）")
    values = (rec.get("values", {}).get("balance") or {}).get("prior" if prior else "cur") or {}
    date = "%s-12-31" % (rec["fiscal_year"] - 1) if prior else rec["period_end"]
    if values.get("total_current_assets") is None:
        # 个别报表只识别到总资产和非流动小计。下面仍需核对小计与主表差额完全相等。
        values = dict(values, total_current_assets=row["total_current_assets"])
    if (date != row["period_end"] or unit.get("currency") != row["currency"]
            or not _matches(row, values)):
        return []
    lines = rec["statements"]["balance"]["lines"]
    start = 0
    if rec["style"] == "cas":
        start = next((idx + 1 for idx, line in enumerate(lines) if line[0] == "流动资产合计"), None)
        if start is None:
            return []
    items = []
    col = 3 if prior else 2
    for idx, line in enumerate(lines[start:], start):
        label = line[0].strip()
        if label.startswith("其中"):
            continue
        amount = parse_value(line[col])
        if amount is None or not label:
            return []
        amount *= unit["scale"]
        if re.match(r"^(?:非流动资产合计|(?:\[小计.*?\]\s*|total\s+)?non[- ]current assets?\b)", label, re.I):
            if abs(amount - total) < 0.000002:
                # 某些中报抽取漏行，仍可展示同一区间内核实的行，未覆盖金额单列差额。
                if all(i["value"] >= 0 for i in items) and sum(i["value"] for i in items) <= total + 0.00001:
                    return items
                return []
            if label.startswith("[小计") and amount < total and _sum_ok(items, amount):
                continue  # 中间小计，不重复计入明细（如微创医疗）
            return []
        if amount:
            items.append(_item(_report_key(label, idx), amount, label, label))
    return []


def _sec_items(facts, row, taxonomy):
    """只认同一次申报，含比较期的其他申报即使金额更近也不混用。"""
    match = ACC.match(row["source"])
    if not match or taxonomy not in TAGS:
        return []
    tags = facts.get(taxonomy, {})

    def amount(tag):
        amounts = {float(f["val"]) / 1e6 for f in tags.get(tag, {}).get("units", {}).get(row["currency"], [])
                   if f.get("accn") == match.group(1) and not f.get("start")
                   and f.get("end") == row["period_end"] and f.get("val") is not None}
        return amounts.pop() if len(amounts) == 1 else None

    current = "AssetsCurrent" if taxonomy == "us-gaap" else "CurrentAssets"
    controls = {"total_assets": amount("Assets"), "total_current_assets": amount(current)}
    if not _matches(row, controls):
        return []
    amounts = {key: amount(tag) for key, tag in TAGS[taxonomy].items()}
    if taxonomy == "us-gaap":
        # 只有上层合计缺失时才使用替代标签，避免投资或租赁重复计入。
        for choices in (("investments", "marketable_securities", "debt_securities"), ("ppe", "ppe_and_finance_leases")):
            used = False
            for k in choices:
                if used:
                    amounts.pop(k, None)
                elif (amounts.get(k) or 0) > 0:
                    used = True
    combined = amounts.pop("goodwill_intangibles")
    if combined is not None and (None in (amounts["goodwill"], amounts["intangibles"])
                                 or abs(amounts["goodwill"] + amounts["intangibles"] - combined) > 1e-6):
        del amounts["goodwill"], amounts["intangibles"]
        amounts["goodwill_intangibles"] = combined
    items = [_item(k, v, taxonomy + ":" + TAGS[taxonomy][k]) for k, v in amounts.items()
             if v is not None and math.isfinite(v) and v > 0]
    total = controls["total_assets"] - controls["total_current_assets"]
    return items if sum(i["value"] for i in items) <= total + 1e-6 else []


def _signature(row):
    return [row[k] for k in ("currency", "unit", "source", "total_assets", "total_current_assets")]


def _collect(data_dir, rows):
    state = data_dir.parent.parent / "state" / data_dir.name
    cik = _json(state / "state.json").get("cik")
    if not cik:
        return
    eligible = [r for r in rows if r["unit"] == "millions" and ACC.match(r["source"])]
    if not eligible:
        return
    cache = state / "asset_detail.json"
    key = hashlib.sha256(json.dumps([cik, TAGS, liabilities.TAGS, eligible], sort_keys=True).encode()).hexdigest()
    if _json(cache).get("signature") == key:
        return
    return cik, eligible, cache, key


def refresh(root=ROOT):
    sec = SEC()
    for path in sorted((root / "data").glob("*/balance.csv")):
        job = _collect(path.parent, _csv(path))
        if not job:
            continue
        cik, rows, cache, key = job
        try:
            data = sec.json("https://data.sec.gov/api/xbrl/companyfacts/CIK%s.json" % SEC.cik10(cik), ttl=0)
            if SEC.cik10(data["cik"]) != SEC.cik10(cik):
                raise ValueError("CIK 不匹配")
            prior = _json(cache)
            by_date, claims = {}, {}
            for row in rows:
                end = row["period_end"]
                identity = liabilities.signature(row)
                saved = prior.get("liabilities", {}).get(end)
                if saved and prior.get("cik") == cik and saved.get("identity") == identity:
                    claims[end] = saved
                fields = liabilities.sec_components(data["facts"], row, ACC.match(row["source"]).group(1))
                if fields:
                    claims[end] = dict(identity=identity, fields=fields)
                # 接口偶尔漏掉旧申报。沿用完全同一报表及控制数下的上次明细。
                saved = prior.get("periods", {}).get(row["period_end"])
                if saved and prior.get("cik") == cik and saved.get("identity") == _signature(row):
                    by_date[row["period_end"]] = saved
                for taxonomy in TAGS:
                    items = _sec_items(data["facts"], row, taxonomy)
                    if items:
                        by_date[row["period_end"]] = {"identity": _signature(row), "items": items}
                        break
            print("%s：SEC 非流动资产分项 %d/%d 期" % (path.parent.name, len(by_date), len(rows)))
            print("%s：SEC 负债分项 %d/%d 期" % (path.parent.name, len(claims), len(rows)))
            if by_date or claims:
                # 新申报可能晚于主表进入 companyfacts。缺少最新一期时下次再次核查。
                latest = max(r["period_end"] for r in rows)
                primary = _csv(Path(__file__).with_name("asset_sources") / (path.parent.name + ".csv"))
                ready = latest in by_date or any(r["period_end"] == latest for r in primary)
                result = dict(cik=cik, signature=key if ready else None, periods=by_date, liabilities=claims)
                cache.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf8")
        except (SecError, KeyError, TypeError, ValueError, OSError) as exc:
            print("::warning::%s 非流动资产明细未更新，保留已核对的历史数据（%s）" % (path.parent.name, exc))


def enrich(data_dir, rows):
    """原地填充 balance_sheet 的四个图表字段，返回按 period_end 索引的原报表明细。"""
    data_dir = Path(data_dir)
    state = data_dir.parent.parent / "state" / data_dir.name
    cik = _json(state / "state.json").get("cik")
    cache = _json(state / "asset_detail.json")
    reports = {}
    for path in sorted((state / "reports").glob("*.json")):
        rec = _json(path)
        if rec.get("status") == "ok" and rec.get("statements", {}).get("balance"):
            reports[rec["url"]] = rec
    manual = {r["period_end"]: r for r in _csv(Path(__file__).with_name("asset_sources") / (data_dir.name + ".csv"))}
    claim_reports = {r["period_end"]: r for r in _csv(Path(__file__).with_name("asset_sources") / "azn_liabilities.csv")
                     if data_dir.name == "azn" and str(cik).lstrip("0") == "901832"}
    balances = {r["period_end"]: r for r in _csv(data_dir / "balance.csv")}
    result = {}
    for chart in rows:
        date = chart.get("period_end")
        row = balances.get(date)
        verified = manual.get(date)
        if not row or row["unit"] != "millions":
            continue
        if (not verified or verified["unit"] != row["unit"] or verified["currency"] != row["currency"]
                or not cik or not verified["url"].startswith("https://www.sec.gov/Archives/edgar/data/%d/" % int(cik))):
            verified = None
        # 负债不依赖流动资产或非流动资产有没有分项。复用同一次下载和申报身份。
        extra = {}
        if data_dir.name != "lly":
            original = reports.get(row["source"].split("（")[0])
            entry = cache.get("liabilities", {}).get(date, {})
            fields = {}
            if original:
                fields = liabilities.checked(row, report_liabilities.components(original, row))
            elif date in claim_reports:
                fields, extra = liabilities.azn(row, claim_reports[date])
            elif cache.get("cik") == cik and entry.get("identity") == liabilities.signature(row):
                fields = liabilities.checked(row, entry.get("fields", {}))
                if data_dir.name == "azn":
                    # 不与已核对的含租赁、含其他应付款的合并口径混用。
                    fields = {}
            liabilities.apply(chart, row, fields)
        # 赛诺菲早期将持有待售资产单列于流动资产之后。与次年比较列口径一致，
        # 合并这两行；只有原文分项之和、总资产均可交叉复核时才补主表空值。
        if (verified and not row["total_current_assets"] and verified.get("held_for_sale")
                and chart.get("total_current_assets") in (None, "") and chart.get("total_assets") not in (None, "")
                and float(row["total_assets"]) == float(chart["total_assets"]) == float(verified["total_assets"])):
            current = float(verified["current_before_held_for_sale"]) + float(verified["held_for_sale"])
            reported = [_item(k, float(v)) for k, v in verified.items() if k in NAMES and v]
            if current == float(verified["total_current_assets"]) and _sum_ok(reported, float(row["total_assets"]) - current):
                row = dict(row, total_current_assets=verified["total_current_assets"])
                chart["total_current_assets"] = current
                chart["other_current_assets"] = current - sum(float(chart.get(k) or 0)
                    for k in ("cash_and_sti", "accounts_receivable", "inventories"))
        if (not row["total_current_assets"]
                or any(chart.get(k) is None or round(float(row[k]), 3) != round(float(chart[k]), 3)
                       for k in ("total_assets", "total_current_assets"))):
            continue
        total = round(float(row["total_assets"]) - float(row["total_current_assets"]), 6)
        if total < 0:
            continue
        source, url, items = row["source"], "", []
        match = ACC.match(source)
        if match and cik:
            acc = match.group(1)
            url = "https://www.sec.gov/Archives/edgar/data/%d/%s/%s-index.htm" % (int(cik), acc.replace("-", ""), acc)
            entry = cache.get("periods", {}).get(date, {})
            if cache.get("cik") == cik and entry.get("identity") == _signature(row):
                items = entry["items"]
        elif source.startswith(("http://", "https://")):
            url = source.split("（")[0]
            if url in reports:
                rec = reports[url]
                items = _report_items(rec, row, total)
                source = rec.get("title") or url
                if date != rec["period_end"]:
                    source += "（上年末比较数）"
        # 指向实际使用的比较列原文，不冒充当年年报里的数据。
        url = url.replace("http://static.cninfo.com.cn/", "https://static.cninfo.com.cn/")
        if verified and _matches(row, verified):
            direct = [_item(k, float(v)) for k, v in verified.items() if k in NAMES and v]
            if _sum_ok(direct, total):
                items, source, url = direct, "SEC · 合并财务状况表（含比较列）", verified["url"]
                if verified.get("held_for_sale"):
                    source += "，流动资产含持有待售资产 %s 百万" % verified["held_for_sale"]
        if not items and data_dir.name == "lly":
            direct = [_item(k, float(chart[k])) for k in (*GROUPS, OTHER) if chart.get(k) not in (None, "")]
            if abs(sum(i["value"] for i in direct) - total) <= 0.25:
                items = direct
        remainder = None
        if items:
            remainder = max(0, round(total - sum(i["value"] for i in items), 5))
            if data_dir.name != "lly":
                for group in GROUPS:
                    members = [i["value"] for i in items if i["group"] == group]
                    chart[group] = round(sum(members), 6) if members else None
                chart[OTHER] = max(0, round(total - sum(chart[k] or 0 for k in GROUPS), 6))
        result[date] = dict(items=items, total=total, remainder=remainder, source=source, url=url,
                            currency=row["currency"])
        if extra:
            result[date]["liabilities"] = extra
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", required=True)
    parser.parse_args()
    try:
        refresh()
    except SecError as exc:
        print("::warning::未刷新 SEC 资产明细（%s）" % exc)
