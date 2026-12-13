"""GSK 单季度销售表，单位百万英镑。原表列依次为全球、美国、欧洲、国际。

只录入 three months ended 表内分项，包括有明确数字的 Other、零和
负销售调整，不重复录入小计。欧洲与国际两列共同组成看板的非美国销售。
2022 年前两期的主表和产品表口径见 gsk/README.md。
"""
import re
from collections import Counter, defaultdict
from pathlib import Path

from .products import _ENDS, _index, _read

_FOLDER = Path(__file__).with_name("gsk")
_COLUMNS = ("world", "us", "europe", "international")


def load():
    reports = _index(_FOLDER, "reports.csv", "period")
    members = _index(_FOLDER, "members.csv", "member")
    totals = {p: int(r["revenue"]) for p, r in reports.items()}
    rows, regions = [], {}
    sums = defaultdict(Counter)
    for item in _read(_FOLDER, "product_sales.csv"):
        p, key = item["period"], item["member"]
        if not re.fullmatch(r"\d{4}Q[1-4]", p) or (p, key) in regions:
            raise ValueError(f"GSK {p} {key} 期间无效或重复")
        amounts = {k: int(item[k]) for k in _COLUMNS}
        international = amounts["europe"] + amounts["international"]
        if amounts["world"] != amounts["us"] + international:
            raise ValueError(f"GSK {p} {key} 各地区合计与全球销售不符")
        regions[p, key] = (amounts["us"], international)
        sums[p].update(amounts)
        source, page = reports[p]["source"], int(item["page"])
        if page < 1 or not source.startswith("https://www.gsk.com/media/") or not source.endswith(".pdf"):
            raise ValueError(f"GSK {p} 需指定正式业绩公告及页号")
        rows.append(dict(fiscal_year=p[:4], fiscal_period=p[4:], months="3", axis="product",
                         period_end=f"{p[:4]}-{_ENDS[int(p[-1]) - 1]}", **members[key],
                         value=str(amounts["world"]), currency="GBP", unit="millions",
                         basis="reported", source=f"{source}#page={page}"))
    for p, report in reports.items():
        for k in _COLUMNS:
            gap = int(report[f"gap_{k}"])
            if (gap and p not in {"2022Q1", "2022Q2"}) or sums[p][k] + gap != int(report[k]):
                raise ValueError(f"GSK {p} {k} 产品分项与单季销售总额不符")
        if totals[p] - int(report["world"]) != (43 if p == "2022Q1" else 0):
            raise ValueError(f"GSK {p} 季度收入与商业运营销售不符")
    return rows, totals, regions
