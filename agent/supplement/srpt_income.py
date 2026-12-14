"""Sarepta 2024 年按 2025 年 10-Q 的上年同期单季栏补录，原表为千美元、千股。"""
import csv
from pathlib import Path


QUARTERS = Path(__file__).with_name("srpt") / "quarterly.csv"
ANNUAL = "SEC 10-K 0001193125-26-084144"
LABEL = "；2025 年 10-Q 上年同期单季栏，销售成本按原表列示，统一毛利按含合作收入的总营收减销售成本 "
DATES = {"Q1": ("01-01", "03-31", "000095017025064412"),
         "Q2": ("04-01", "06-30", "000095017025103971"),
         "Q3": ("07-01", "09-30", "000119312525269436")}
FIELDS = ("rnd", "sga", "operating_income", "pretax_income", "income_tax", "shares_diluted")


def _read(path):
    records = {}
    with path.open(encoding="utf-8", newline="") as f:
        for item in csv.DictReader(f):
            fp = item["period"]
            if fp in records or fp not in DATES:
                raise ValueError("Sarepta 2024 期间重复或无效 " + fp)
            _, end, accession = DATES[fp]
            url = "https://www.sec.gov/Archives/edgar/data/873303/%s/srpt-2025%s.htm" % (accession, end.replace("-", ""))
            v = {k: int(x) for k, x in item.items() if k not in ("period", "source", "eps_diluted")}
            # 10-K 季度摘要的毛利与产品净收入减销售成本相等。年度成本未扣减合作收入。
            if (item["source"] != url or v["product"] + v["collaboration"] != v["revenue"]
                    or v["product"] - v["cost_of_sales"] != v["product_gross"]
                    or v["revenue"] - sum(v[k] for k in ("cost_of_sales", "rnd", "sga", "amortization")) != v["operating_income"]
                    or v["operating_income"] + v["other_net"] != v["pretax_income"]
                    or v["pretax_income"] - v["income_tax"] != v["net_income"] or v["shares_diluted"] <= 0):
                raise ValueError("Sarepta 2024%s 季报或毛利口径不符" % fp)
            v["gross_profit"] = v["revenue"] - v["cost_of_sales"]
            v["old_cost"] = v["revenue"] - v["product_gross"]
            records[fp] = {k: n / 1000 for k, n in v.items()}, float(item["eps_diluted"]), url
    if records.keys() != DATES.keys():
        raise ValueError("Sarepta 2024 缺失单季")
    return records


def complete(rows, path=QUARTERS):
    """仅更正已核对的三组旧毛利及成本。已有值与单季原表冲突时整批停止。"""
    reports = _read(path)
    updates = []
    for row in rows:
        fp = row["fiscal_period"]
        if str(row["fiscal_year"]) != "2024" or fp not in reports:
            continue
        v, eps, url = reports[fp]
        start, end, _ = DATES[fp]
        source = ANNUAL + LABEL + url
        missing = [k for k in FIELDS if row.get(k) in (None, "")]
        if not missing and not row["source"].startswith(ANNUAL) and LABEL not in row["source"]:
            continue
        if (row["source"] not in (ANNUAL, source) or row["currency"] != "USD" or row["unit"] != "millions"
                or str(row["months"]) != "3" or row["basis"] != "reported"
                or row["period_start"] != "2024-" + start or row["period_end"] != "2024-" + end):
            raise ValueError("Sarepta 2024%s 来源、期间或单位不符" % fp)
        v["eps_diluted"] = eps
        for k in ("revenue", "net_income", "eps_diluted") + FIELDS:
            if k not in missing and (row.get(k) in (None, "") or float(row[k]) != v[k]):
                raise ValueError("Sarepta 2024%s %s 与原表不符" % (fp, k))
        pair = tuple(float(row[k]) for k in ("cost_of_sales", "gross_profit") if row.get(k) not in ("", None))
        old, new = (v["old_cost"], v["product_gross"]), (v["cost_of_sales"], v["gross_profit"])
        if pair not in (old, new) or (pair == old and row["source"] != ANNUAL):
            raise ValueError("Sarepta 2024%s 成本与毛利不能核对" % fp)
        changes = {k: v[k] for k in missing}
        if pair == old:
            changes.update(cost_of_sales=new[0], gross_profit=new[1])
        if changes:
            changes["source"] = source
            updates.append((row, changes))
    for row, changes in updates:
        row.update(changes)
