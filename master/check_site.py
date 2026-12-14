"""Release gate for all active company pages. Checks actual artifacts, not a fixed page count."""
import csv
import re
import sys
from collections import Counter
from pathlib import Path

from agent.core import page_contents
from agent.core.product_sources import merge_segments
from .catalog import read


def module_problems(doc):
    """公司页的块和内容清单（page/contents.json）对得上：写“总有”的块必须在；有条件的块没有数据时不生成，可以没有；
    不在清单里的模块不许出现。返回问题列表，空表示通过。"""
    cards = page_contents.load()["cards"]
    out = ["缺 " + c["id"] for c in cards if c.get("when", "总有") == "总有" and 'id="%s"' % c["id"] not in doc]
    known = {c["id"] for c in cards}
    out += ["清单里没有的模块 " + a for a in re.findall(r'<article class="ly-card[^"]*"\s+id="([^"]+)"', doc) if a not in known]
    if "ly-module-nav" not in doc:
        out.append("缺模块导航")
    return out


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
        bad = module_problems(doc)
        if bad:
            raise ValueError(cid + " 模块不全：" + "；".join(bad))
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
