"""GSK 2023 年四份 6-K 的 Income statements，取 2022 年重述比较列，百万英镑。

Taxation 按费用为正记录，终止经营税后损益按原符号，含分拆重估。
Q1 至 Q4、H1、9M、FY 都有独立列。H2 由全年减上半年得到。
"""
import csv
from pathlib import Path


SPLITS = Path(__file__).with_name("gsk") / "tax_2022.csv"
LABEL = "；GSK 6-K 所得税与终止经营"
_FIELDS = ("revenue", "pretax_income", "income_tax", "continuing", "discontinued_and_demerger",
           "remeasurement", "after_tax_items", "net_income")
_WINDOWS = {"Q1": (1, 3), "Q2": (4, 6), "H1": (1, 6), "Q3": (7, 9),
            "Q4": (10, 12), "H2": (7, 12), "FY": (1, 12)}
_BASES = {"Q2": ("H1", "Q1"), "Q3": ("9M", "H1"), "Q4": ("FY", "9M"), "H2": ("FY", "H1")}


def _columns(path):
    data, sources = {}, {}
    with path.open(encoding="utf8", newline="") as f:
        for line in csv.DictReader(f):
            fp, url = line["period"], line["source"]
            if fp in data or not url.startswith("https://www.sec.gov/Archives/edgar/data/1131399/"):
                raise ValueError("GSK 2022 %s 比较列重复或缺少 SEC 出处" % fp)
            r = {k: int(line[k]) for k in _FIELDS}
            if (r["pretax_income"] - r["income_tax"] != r["continuing"]
                    or r["discontinued_and_demerger"] + r["remeasurement"] != r["after_tax_items"]
                    or r["continuing"] + r["after_tax_items"] != r["net_income"]):
                raise ValueError("GSK 2022 %s 持续经营与终止经营损益无法核对" % fp)
            data[fp] = r
            sources[fp] = url + "（上年同期比较数）"
    if set(data) != (set(_WINDOWS) - {"H2"}) | {"9M"}:
        raise ValueError("GSK 2022 比较列期间不完整")
    for fp, (end, start) in _BASES.items():
        diff = {k: data[end][k] - data[start][k] for k in _FIELDS}
        if fp == "H2":
            data[fp] = diff
        elif diff != data[fp] or sources[fp] != sources[end]:
            raise ValueError("GSK 2022 %s 单季与累计比较列不一致" % fp)
        sources[fp] = sources[end] + " − " + sources[start]
    return data, sources


def complete(rows, path=SPLITS):
    """整批校验完成才补空，沿用主表各期披露及累计相减的出处。"""
    data, sources = _columns(path)
    changes = []
    for row in rows:
        fp = row.get("fiscal_period")
        if str(row.get("fiscal_year")) != "2022" or fp not in _WINDOWS:
            continue
        first, last = _WINDOWS[fp]
        original = row["source"].partition(LABEL)[0]
        expected = data[fp]
        if (row["currency"] != "GBP" or row["unit"] != "millions" or original != sources[fp]
                or row["period_start"] != "2022-%02d-01" % first
                or row["period_end"] != "2022-%02d-%02d" % (last, 30 if last in (6, 9) else 31)
                or int(row["months"]) != last - first + 1
                or row["basis"] != ("derived" if fp in _BASES else "reported")
                or any(row.get(k) in (None, "") or float(row[k]) != expected[k]
                       for k in ("revenue", "pretax_income", "net_income"))):
            raise ValueError("GSK 2022 %s 期间、币种、来源或利润表与原文不一致" % fp)
        updates = {}
        for k in ("income_tax", "after_tax_items"):
            if row.get(k) in ("", None):
                updates[k] = expected[k]
            elif float(row[k]) != expected[k]:
                raise ValueError("GSK 2022 %s 已有 %s 与原文不一致" % (fp, k))
        period = "FY − H1，已核对 Q3 + Q4" if fp == "H2" else fp
        note = "（Income statements，2022 年 %s 比较列，百万英镑）" % period
        note += "持续经营所得税 %d，终止经营税后损益 %d" % (expected["income_tax"], expected["after_tax_items"])
        if expected["remeasurement"]:
            note += "（含分拆重估 %d）" % expected["remeasurement"]
        changes.append((row, updates, original + LABEL + note))
    for row, updates, source in changes:
        row.update(updates, source=source)
