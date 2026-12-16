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


def page_conditions(doc):
    """页面 <head> 里写的这家公司满足的出现条件；没有这个标签返回 None（旧页面）。"""
    m = re.search(r'<meta name="ly-conditions" content="([^"]*)">', doc)
    return set(m.group(1).split()) if m else None


def condition_problems(reg, pages):
    """逐家核对出现条件：不满足条件的模块和项不能出现在页面上。pages：{公司: 页面 HTML}。
    登记在 debts（条件未实现）里的先放过，但要真的还有公司违反；一家都没有了，说明已经实现，要从 debts 删掉。"""
    out, hit = [], set()
    for cid, doc in sorted(pages.items()):
        conds = page_conditions(doc)
        if conds is None:
            out.append(cid + " 页面没有写出现条件（<meta name=\"ly-conditions\">）")
            continue
        bad, owed = page_contents.page_condition_problems(reg, doc, conds)
        hit |= owed
        out += ["%s：%s" % (cid, b) for b in bad]
    for d in reg.get("debts", []):
        key = page_contents.debt_key(d["rule"], d["items"], d["on"])
        if d["rule"] == page_contents.CONDITION_DEBT and key not in hit:
            out.append("debts 里的“%s：%s（%s）”已经没有公司违反，从清单里删掉这条" % (d["rule"], "、".join(d["items"]), d["on"]))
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
    docs = {}
    for row in companies:
        cid = row["id"]
        doc = docs[cid] = (site / "c" / cid / "index.html").read_text(encoding="utf8")
        bad = module_problems(doc)
        if bad:
            raise ValueError(cid + " 模块不全：" + "；".join(bad))
        f = repo / "data" / cid / "segments.csv"
        axes, real = Counter(), 0
        if f.is_file():
            with f.open(encoding="utf8", newline="") as fh:
                for r in merge_segments(f.parent, csv.DictReader(fh)):
                    if r["value"]:
                        axes[r["axis"]] += 1
                        # 产品板块只放真产品：产品轴上全是业务线、收入类型的公司没有产品板块（docs/page-design.md F）
                        real += r["axis"] == "product" and (r.get("kind") or "") in ("product", "")
        if dict(axes) != row["rows"] or bool(real) != ('data-draw="heat"' in doc):
            raise ValueError(cid + " 收入拆分与页面不符")
    bad = condition_problems(page_contents.load(), docs)
    if bad:
        raise ValueError("出现条件不符：" + "；".join(bad[:20]) + ("；等 %d 处" % len(bad) if len(bad) > 20 else ""))
    print("发布检查通过，共 %s 家公司，%s 家有产品明细" % (len(companies), sum(bool(r["items"]) for r in companies)))


if __name__ == "__main__":
    check(Path(__file__).resolve().parents[1], Path(sys.argv[1]))
