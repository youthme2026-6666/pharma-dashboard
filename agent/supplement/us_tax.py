"""Tempus 2023 年分季税项、权益法损益与 Praxis 2024 年所得税。原始值为千美元。"""
from decimal import Decimal


# 每列依次是税前利润、所得税费用、权益法投资损益、净利润。费用取正、损益保留原符号。
# Tempus 为 Consolidated Statements of Operations 同期比较列。
# Praxis 的净亏损取自利润表，税前利润和当期州税来自附注 13 Income Taxes。
_SEC = "https://www.sec.gov/Archives/edgar/data/"
_T2 = _SEC + "1717115/000119312524194869/d700319d10q.htm"
_T3 = _SEC + "1717115/000095017024120677/tem-20240930.htm"
_TY = _SEC + "1717115/000095017025025603/tem-20241231.htm"
_PY = _SEC + "1689548/000168954826000029/prax-20251231.htm"
_Q2 = (-55659, 3, -170, -55832)
_H1 = (-109899, 9, -301, -110209)
_Q3 = (-53361, 65, 0, -53426)
_NINE = (-163260, 74, -301, -163635)
_YEAR = (-213529, 288, -301, -214118)
_PRAX = (-182743, 76, None, -182819)
_LABEL = "；所得税核对依据"


def _periods(cid):
    if cid == "prax":
        return {"2024FY": ("01-01", "12-31", 12, _PRAX, "年报附注 13 的州所得税 " + _PY)}
    if cid != "tem":
        return {}
    if tuple(a + b for a, b in zip(_H1, _Q3)) != _NINE:
        raise ValueError("Tempus 2023 年半年及第三季度金额与九个月累计不符")
    q4 = tuple(a - b for a, b in zip(_YEAR, _NINE))
    return {
        "2023Q2": ("04-01", "06-30", 3, _Q2, "第二季度及权益法投资损益 " + _T2),
        "2023Q3": ("07-01", "09-30", 3, _Q3, "第三季度及权益法投资损益 " + _T3),
        "2023Q4": ("10-01", "12-31", 3, q4, "所得税及权益法投资损益按全年减前九个月 " + _TY + " − " + _T3),
    }


def complete(rows, cid):
    """按公司、期间和原币种匹配。不得由税前、税后利润之差倒推税额。"""
    periods = _periods(cid)
    for row in rows:
        y = str(row["fiscal_year"])
        key = y + row["fiscal_period"]
        if key not in periods:
            continue
        start, end, months, amounts, reference = periods[key]
        before, tax, equity, net = amounts
        original = row["source"].partition(_LABEL)[0]
        if (row["currency"] != "USD" or row["unit"] != "millions" or not original.startswith("SEC ")
                or row["period_start"] != y + "-" + start or row["period_end"] != y + "-" + end
                or int(row["months"]) != months or row["basis"] != ("derived" if key == "2023Q4" else "reported")
                or before - tax + (equity or 0) != net):
            raise ValueError("%s %s 期间、金额单位或原表损益勾稽不符" % (cid, key))
        for field, value in (("pretax_income", before), ("net_income", net),
                             ("income_tax", tax), ("after_tax_items", equity or 0)):
            current = row.get(field)
            if current in (None, "") and field in ("income_tax", "after_tax_items"):
                continue
            if current in (None, "") or Decimal(str(current)) * 1000 != value:
                raise ValueError("%s %s %s 与 SEC 原表不符" % (cid, key, field))
        row["income_tax"] = tax / 1000
        if equity is not None:
            row["after_tax_items"] = equity / 1000
        row["source"] = original + _LABEL + "（千美元）" + reference
