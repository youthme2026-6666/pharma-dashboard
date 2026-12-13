"""经对账的公司季报产品销售额，补充只有年度产品轴的公开层。

金额为百万本币。优先使用三个月列，只在同一口径下用全年减九个月。
保留有符号的净销售调整和表内的零，不为未列出的产品补零。
"""
import csv
import re
from collections import Counter, defaultdict
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

_ROOT = Path(__file__).parent
_ENDS = ("03-31", "06-30", "09-30", "12-31")
_AZN_REGIONS = ("us", "emerging_markets", "europe", "established_row")


def _read(folder, name):
    with (folder / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _index(folder, name, key):
    rows = _read(folder, name)
    index = {r[key]: r for r in rows}
    if not index or len(index) != len(rows):
        raise ValueError(f"{folder.name}/{name} 缺失或重复 {key}")
    return index


def _unpack_nvs(items, reports):
    """2023 年持续经营重述表合并了一些原季报单列的品牌。只扣减同一季度的其他产品项。"""
    included = Counter()
    for item in items:
        if item["included_in_other"] == "1":
            p = item["period"]
            included[p] += int(item["world"])
            item["original_source"] = reports[p]["region_source"].split("#")[0]
    for item in items:
        p = item["period"]
        if item["member"] == "OtherProducts" and p in included:
            remainder = int(item["world"]) - included.pop(p)
            if remainder < 0:
                raise ValueError(f"nvs {p} 明细超过重述表其他产品合计")
            item.update(world=str(remainder), basis="derived")
    if included:
        raise ValueError("nvs 重述表缺少其他产品合计")


def _components(cid):
    """BioNTech 和 Arrowhead 申报的业务收入分类。缺少分类时不补齐整季。"""
    folder = _ROOT / cid
    members = _index(folder, "members.csv", "member")
    reports = _index(folder, "reports.csv", "period")
    rows, totals, figures = [], {}, {}
    for p, report in reports.items():
        if not re.fullmatch(r"\d{4}(Q[1-3]|9M|FY)", p):
            raise ValueError(f"{cid} {p} 未知报告期")
        values = {k: Decimal(report[k]) for k in (*members, "revenue") if report[k]}
        if cid == "bntx" and report["other_sales_legacy"]:
            # 2022 年比较列的其他销售与合作研发收入，对应年报的其他收入。
            values["OtherSales"] = Decimal(report["other_sales_legacy"]) + Decimal(report["research_collaborations"])
        # Arrowhead 的 10-Q 列总收入及合作/许可收入，10-K 确认另一类为产品净收入。
        if cid == "arwr" and not p.endswith("FY") and "Product" not in values:
            values["Product"] = values["revenue"] - values["CollaborationAndLicenseAgreements"]
        if sum(values.get(k, 0) for k in members) != values["revenue"]:
            raise ValueError(f"{cid} {p} 业务分类与总收入不符")
        figures[p] = values
    for p, values in figures.items():
        year, quarter = p[:4], p[4:]
        if quarter == "9M":
            continue
        source = reports[p]["source"]
        if quarter == "FY":
            prior = figures[year + "9M"]
            if prior.keys() != values.keys():
                raise ValueError(f"{cid} {p} 全年与前三季度分类不同")
            # 三个单季与九个月列各有半个最小单位的舍入误差。
            tolerance = Decimal("0.2" if cid == "bntx" else "0.002")
            for k, value in prior.items():
                total = sum(figures[year + q].get(k, 0) for q in ("Q1", "Q2", "Q3"))
                if abs(total - value) > tolerance:
                    raise ValueError(f"{cid} {p} {k} 与九个月列不符")
            values = {k: v - prior[k] for k, v in values.items()}
            source += " − " + reports[year + "9M"]["source"]
            quarter = "Q4"
        totals[year + quarter] = float(values["revenue"])
        idx = int(quarter[-1]) - 1
        # ARWR 财年 9 月结束，第一季度在上一自然年的 12 月结束。
        if cid == "arwr":
            idx -= 1
        end = f"{int(year) - (idx < 0)}-{_ENDS[idx]}"
        for key, member in members.items():
            if key not in values:
                continue
            derived = quarter == "Q4" or not reports[p][key]
            rows.append(dict(
                fiscal_year=year, fiscal_period=quarter, period_end=end, months="3",
                axis="product", **member, value=str(values[key]),
                currency="EUR" if cid == "bntx" else "USD", unit="millions",
                basis="derived" if derived else "reported", source=source,
            ))
    return rows, totals, {}


@lru_cache(maxsize=None)
def _load(cid):
    if cid in ("bntx", "arwr"):
        return _components(cid)
    if cid not in ("azn", "nvs"):
        return [], {}, {}
    folder = _ROOT / cid
    reports = _index(folder, "reports.csv", "period")
    members = _index(folder, "members.csv", "member")
    totals = {p: int(r["revenue"]) for p, r in reports.items()}
    rows, regions = [], {}
    seen = set()
    sums = defaultdict(Counter)
    items = _read(folder, "product_sales.csv")
    if cid == "nvs":
        _unpack_nvs(items, reports)
    for item in items:
        p, key = item["period"], item["member"]
        if (p, key) in seen or not re.fullmatch(r"\d{4}Q[1-4]", p):
            raise ValueError(f"{cid} {p} {key} 产品重复或期次不合法")
        seen.add((p, key))
        member = members[key]
        report = reports[p]
        amount = int(item["world"])
        if cid == "azn":
            areas = {k: int(item[k]) for k in _AZN_REGIONS}
            sums[p].update(areas)
        elif item["us"] or item["international"]:
            areas = {k: int(item[k]) for k in ("us", "international")}
            sums[p].update({f"top20_{k}": v for k, v in areas.items()})
            sums[p]["region_count"] += 1
        else:
            areas = {}
        if areas:
            if amount != sum(areas.values()):
                raise ValueError(f"{cid} {p} {key} 地区与全球销售不符")
            regions[p, key] = (areas["us"], amount - areas["us"])
        sums[p]["world"] += amount
        url = item.get("original_source", report["source"])
        rows.append(dict(
            fiscal_year=p[:4], fiscal_period=p[4:],
            period_end=p[:4] + "-" + _ENDS[int(p[-1]) - 1], months="3",
            axis="product", **member, value=str(amount), currency="USD",
            unit="millions", basis=item.get("basis", "reported"),
            source=f"{url}#page={int(item['page'])}",
        ))
    columns = _AZN_REGIONS if cid == "azn" else ("top20_us", "top20_international")
    for p, report in reports.items():
        if any(sums[p][k] != int(report[k]) for k in ("world", *columns)):
            raise ValueError(f"{cid} {p} 产品之和与季报销售总计不符")
        if cid == "nvs" and (sums[p]["region_count"] != 20
                             or sums[p]["world"] + int(report["other_revenue"]) != totals[p]):
            raise ValueError(f"nvs {p} 前 20 品牌数量或总营收不符")
    return rows, totals, regions


def quarterly_products(cid):
    """与 segments.csv 同字段的产品行。"""
    return [r.copy() for r in _load(cid)[0]]


def quarterly_totals(cid):
    """季度总收入（含非产品销售收入），用于计算占比。"""
    return _load(cid)[1].copy()


def quarterly_regions(cid):
    """(季度, 产品 member) → (美国, 国际)，无拆分时不提供键。"""
    return _load(cid)[2].copy()
