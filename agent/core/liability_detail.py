"""资产负债表负债分项。只在原申报和合计均可复核时拆分结构图的余额。"""
import math

from ..adapters.sec_facts import AUX_MAP
from ..adapters.sec_foreign import IFRS_MAPS

SHORT, LONG, PAY = "short_term_debt", "long_term_debt", "accounts_payable"
CURRENT = ("current_loans", "current_leases", "trade_other_payables", "current_derivatives",
           "current_provisions", "current_income_tax")
NONCURRENT = ("long_loans", "long_leases", "long_derivatives", "deferred_tax_liabilities",
              "retirement_obligations", "long_provisions", "long_income_tax", "long_payables")
TAGS = {tax: {key: dict(mapping)[key] for key in ("debt_current", "debt_noncurrent")}
        for tax, mapping in (("us-gaap", AUX_MAP), ("ifrs-full", IFRS_MAPS))}
TAGS["us-gaap"].update(current=["LiabilitiesCurrent"], payable=["AccountsPayableCurrent"],
                       parts=["LongTermDebtCurrent", "ShortTermBorrowings"])
TAGS["ifrs-full"].update(current=["CurrentLiabilities"], payable=["CurrentTradePayables"])


def signature(row):
    return [row.get(k) for k in ("currency", "unit", "source", "total_assets", "total_current_liabilities",
                                  "total_liabilities", "total_debt")]


def same(a, b, decimals=6):
    return (a not in (None, "") and b not in (None, "") and math.isfinite(float(a))
            and round(float(a), decimals) == round(float(b), decimals))


def sec_components(facts, row, acc):
    """仅取同申报时点事实。同一标签有多个值时放弃，不用比较期或长期合计倒推。"""
    for tax, mapping in TAGS.items():
        if tax not in facts:
            continue

        def amount(tags):
            for tag in tags:
                units = facts[tax].get(tag, {}).get("units", {})
                values = {float(f["val"]) / 1e6 for f in units.get(row["currency"], [])
                          if f.get("accn") == acc and not f.get("start")
                          and f.get("end") == row["period_end"] and f.get("val") is not None}
                if values:
                    return values.pop() if len(values) == 1 else None

        if not (same(amount(["Assets"]), row.get("total_assets"))
                and same(amount(mapping["current"]), row.get("total_current_liabilities"))):
            continue
        short = amount(mapping["debt_current"])
        if short is None:
            parts = [amount([tag]) for tag in mapping.get("parts", [])]
            known = [v for v in parts if v is not None]
            if known:
                short = sum(known)
        long = amount(mapping["debt_noncurrent"])
        fields = {SHORT: short, LONG: long, PAY: amount(mapping["payable"])}
        return checked(row, {k: v for k, v in fields.items() if v is not None})
    return {}


def checked(row, fields):
    """逐组核对原表。不强行把未披露的另一端借款写成零。"""
    if row.get("unit") != "millions" or row.get("total_current_liabilities") in (None, ""):
        return {}
    if not all(isinstance(v, (float, int)) and math.isfinite(v) and v >= 0 for v in fields.values()):
        return {}
    out = {k: round(fields[k], 6) for k in (SHORT, LONG, PAY) if k in fields}
    if not same(sum(out.get(k, 0) for k in (SHORT, LONG)), row.get("total_debt")):
        out.pop(SHORT, None)
        out.pop(LONG, None)
    cur = float(row["total_current_liabilities"])
    if round(out.get(SHORT, 0) + out.get(PAY, 0) - cur, 6) > 0:
        return {}
    if LONG in out:
        if row.get("total_liabilities") in (None, "") or round(out[LONG] + cur - float(row["total_liabilities"]), 6) > 0:
            return {PAY: out[PAY]} if PAY in out else {}
    return out


def azn(row, report):
    """AZN 总债务含两类租赁负债。应付款合并披露，展示时也使用合并名称。"""
    if (not report or not report["url"].startswith("https://www.sec.gov/Archives/edgar/data/901832/")
            or any(report[k] != row[k] for k in ("period_end", "currency", "unit"))):
        return {}, {}
    lines = {k: float(report[k]) for k in CURRENT + NONCURRENT if report[k]}
    cur, long = [sum(lines.get(k, 0) for k in keys) for keys in (CURRENT, NONCURRENT)]
    if (not same(cur, row.get("total_current_liabilities")) or not same(cur, report["total_current_liabilities"])
            or not same(long, report["noncurrent_liabilities"]) or not same(cur + long, row.get("total_liabilities"))
            or not all(math.isfinite(v) and v >= 0 for v in lines.values())):
        return {}, {}
    fields = checked(row, {SHORT: lines["current_loans"] + lines["current_leases"],
                           LONG: lines["long_loans"] + lines["long_leases"], PAY: lines["trade_other_payables"]})
    if len(fields) != 3:
        return {}, {}
    return fields, {"url": report["url"], "lines": lines}


def apply(chart, row, fields):
    """结构图金额按原有页面的百万单位保留三位小数，明细仍保留原值。"""
    if (not fields or not all(same(row.get(k), chart.get(k), 3)
                              for k in ("total_assets", "total_current_liabilities", "total_liabilities"))
            or any(chart.get(k) not in ("", None) for k in (SHORT, LONG, PAY, "sales_rebates"))):
        return
    cur = float(chart["total_current_liabilities"])
    long = float(chart["total_liabilities"]) - cur
    current_left = round(cur - fields.get(SHORT, 0) - fields.get(PAY, 0), 6)
    long_left = round(long - fields.get(LONG, 0), 6)
    if min(current_left, long_left) < 0:
        return
    chart.update(fields, other_current_liabilities=current_left, other_noncurrent_liabilities=long_left)
