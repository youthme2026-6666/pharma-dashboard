"""Cullinan 10-Q：仅长期资产支出明确为零的季度补零，不拿投资小计倒推。"""
from decimal import Decimal

# 10-Q 按千美元披露。经营现金流为年初至报告期末，供核对入库的单季期间。
# 金额为 0 的行依据 Segment Information 的三个月长期资产支出说明。
REPORTS = {
    "2025Q1": ("0000950170-25-066384", -43155, 0),
    "2025Q2": ("0000950170-25-104551", -100764, None),
    "2025Q3": ("0001193125-25-268066", -137641, None),
    "2026Q1": ("0001193125-26-210304", -46045, 0),
    "2026Q2": ("0001193125-26-336717", -84264, 0),
    "2026Q3": ("0001193125-26-454417", -127346, 0),
}
LABEL = "；固定资产购置依据"


def complete(rows):
    for row in rows:
        year, fp = str(row["fiscal_year"]), row["fiscal_period"]
        key = year + fp
        if key not in REPORTS:
            continue
        accession, cumulative, paid = REPORTS[key]
        q = int(fp[1])
        start, end = (("01-01", "03-31"), ("04-01", "06-30"), ("07-01", "09-30"))[q - 1]
        original = row["source"].partition(LABEL)[0]
        previous = REPORTS.get(year + "Q" + str(q - 1))
        expected = "SEC 10-Q " + accession + (" − 10-Q " + previous[0] if previous else "")
        cfo = Decimal(cumulative - (previous[1] if previous else 0)) / 1000
        if (row["currency"] != "USD" or row["unit"] != "millions" or int(row["months"]) != 3
                or row["period_start"] != year + "-" + start or row["period_end"] != year + "-" + end
                or row["basis"] != ("reported" if q == 1 else "derived")
                or row.get("cfo") in ("", None) or Decimal(str(row["cfo"])) != cfo):
            raise ValueError("Cullinan %s 现金流期间、单位或金额与原表不符" % key)
        if original != expected:
            # 换用更新申报时不能沿用之前的无支出说明。
            row["source"] = original
            continue
        if paid is None:
            if row.get("capex") not in (None, ""):
                row["source"] = original
                continue
            if fp == "Q2":
                note = "半年报列出应付款中的非现金购置 38 千美元，未单列现金支出"
            else:
                note = "前九个月累计实付 38 千美元，半年报未单列实付数，不能确定单季金额"
        else:
            if ((row.get("capex") not in (None, "") and float(row["capex"]) != paid)
                    or (row.get("fcf") not in (None, "") and Decimal(str(row["fcf"])) != cfo)):
                raise ValueError("Cullinan %s 已有金额与分部附注不符" % key)
            row.update(capex=paid, fcf=float(cfo))
            note = "分部附注明确本季度无长期资产支出"
        url = "https://www.sec.gov/Archives/edgar/data/1789972/%s/cgem-%s.htm" % (
            accession.replace("-", ""), row["period_end"].replace("-", ""))
        row["source"] = original + LABEL + "（" + note + "） " + url
