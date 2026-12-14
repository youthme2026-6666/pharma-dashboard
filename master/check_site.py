"""Release gate for all active company pages. Checks actual artifacts, not a fixed page count."""
import csv
from agent.core.product_sources import merge_segments
import sys
from collections import Counter
from pathlib import Path

from agent.core.company_modules import SECTIONS
from .catalog import read

# 没有数据时整块不生成的模块（agent/core/pagedata.py 的 card_subs、agent/core/funds.py 的 drops）；其余模块每家公司都必须有
OPTIONAL = {"trend", "mix", "growth", "heat", "tree", "product", "flow", "cashflow", "funds", "market"}


def check(repo, site):
    required = {c["id"] for c in read(repo / "companies/registry.json")["companies"] if c["status"] == "active"}
    companies = read(site / "master/companies.json")
    if required != {c["id"] for c in companies} or len(required) != len(companies):
        raise ValueError("网页和上线公司清单不一致")
    for name in ("search/bundle.json", "search/names.json", "master/sales.json", "catalyst/catalysts.json",
                 "index.html", "compare/index.html", "hub/index.html", "pyramid/index.html", "search/index.html"):
        if not (site / name).is_file():
            raise ValueError("缺少页面 " + name)
    for row in companies:
        cid = row["id"]
        doc = (site / "c" / cid / "index.html").read_text(encoding="utf8")
        missing = [k for k in SECTIONS if k not in OPTIONAL and 'id="' + k + '"' not in doc]
        if missing or "ly-module-nav" not in doc:
            raise ValueError(cid + " 模块不全：" + ("缺 " + "、".join(missing) if missing else "缺模块导航"))
        f = repo / "data" / cid / "segments.csv"
        axes = Counter()
        if f.is_file():
            with f.open(encoding="utf8", newline="") as fh:
                axes.update(r["axis"] for r in merge_segments(f.parent, csv.DictReader(fh)) if r["value"])
        if dict(axes) != row["rows"] or bool(axes["product"]) != ('data-draw="heat"' in doc):
            raise ValueError(cid + " 收入拆分与页面不符")
    print("发布检查通过，共 %s 家公司，%s 家有产品明细" % (len(companies), sum(bool(r["items"]) for r in companies)))


if __name__ == "__main__":
    check(Path(__file__).resolve().parents[1], Path(sys.argv[1]))
