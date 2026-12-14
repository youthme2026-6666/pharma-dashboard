"""离线核查解包的 Pages 站点。仓库根目录执行，默认检查 _site。"""
import csv
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def inline(html, key):
    return json.JSONDecoder().raw_decode(html.split("window.__%s__ = " % key, 1)[1])[0]


def verify(site):
    changed = read(HERE/"statement-changes.csv")
    cache = {}
    for row in changed:
        cid, filename = row["公司代码"], row["报表"] + ".csv"
        for folder in (site/"data"/cid, site/"c"/cid/"data"):
            path = folder/filename
            if not path.exists() and cid == "lly" and folder.parent.name == "lly":
                continue
            if path not in cache:
                raw = read(path)
                cache[path] = {r["fiscal_year"] + r["fiscal_period"]: r for r in raw}
                assert len(cache[path]) == len(raw), path
            period, field = row["报告期"], row["字段"]
            actual = cache[path][period]
            assert actual["currency"] == row["币种"] and actual["source"] == row["来源"], (cid, period)
            assert Decimal(actual[field]) == Decimal(row["复核后"]), (cid, period, field)
    totals = Counter()
    for company in json.loads((site/"master/companies.json").read_text(encoding="utf8")):
        cid = company["id"]
        html = (site/"c"/cid/"index.html").read_text(encoding="utf8")
        profile = inline(html, "COMPANY")
        data = inline(html, "DASH_DATA")
        totals["公司"] += 1
        split = 0
        for date, record in profile.get("asset_detail", {}).items():
            keys = [(i["zh"], i["key"] if not i["key"].startswith("line_") else "line") for i in record["items"]]
            assert len(keys) == len(set(keys)), (cid, date, "重名")
            if record.get("liabilities"):
                lines = record["liabilities"]["lines"]
                source = next(r for r in profile["filings"]["balance"] if r["pe"] == date)
                assert sum(lines.values()) == source["total_liabilities"], (cid, date, "附注")
                totals["整段负债明细"] += 1
        for row in data["balance_sheet"]:
            if all(row.get(k) in (None, "") for k in ("short_term_debt", "long_term_debt", "accounts_payable")):
                continue

            def value(k):
                return Decimal(str(row.get(k) or 0))

            date = row["period_end"]
            current = sum(value(k) for k in ("short_term_debt", "accounts_payable", "sales_rebates", "other_current_liabilities"))
            long = value("long_term_debt") + value("other_noncurrent_liabilities")
            # 结构图保留百万单位三位小数。两端合计各取整半个末位。
            assert abs(current - value("total_current_liabilities")) <= Decimal(".001"), (cid, date, "流动")
            assert abs(current + long - value("total_liabilities")) <= Decimal(".001"), (cid, date, "负债")
            if row.get("total_debt") not in (None, "") and any(row.get(k) is not None for k in ("short_term_debt", "long_term_debt")):
                assert abs(value("short_term_debt") + value("long_term_debt") - value("total_debt")) <= Decimal(".001"), (cid, date, "债务")
            split += 1
        totals["含负债子项公司"] += bool(split)
        totals["含负债子项期末"] += split
    print(dict(totals), dict(Counter(r["操作"] for r in changed)))


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("_site"))
