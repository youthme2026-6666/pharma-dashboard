"""Common navigation and disclosure coverage for every company, including Lilly."""
import csv
from .product_sources import merge_segments
import json
from collections import Counter
from pathlib import Path

from agent.search.names import key

# 模块导航的名字（导航按页面上的先后排，只列实际生成的模块）
SECTIONS = {
    "trend": "收入趋势", "mix": "收入构成", "growth": "增长从哪里来",
    "heat": "产品热力图", "tree": "产品版图", "product": "产品详情",
    "flow": "营收去向", "statement": "利润表趋势", "balance": "资产负债表", "balance-trend": "资产负债结构趋势",
    "balance-statement": "资产负债科目趋势", "cashflow": "现金流量", "funds": "现金与资金",
    "market": "股价与估值", "events": "关键事件"
}


def details(catalog, cid):
    items = {}
    for ident, r in catalog.sales.items():
        company, member = ident.split("/", 1)
        if company != cid:
            continue
        item = {"names": sorted({n for pair in r["labels"] for n in pair if n})}
        if r["product"]:
            als = list(catalog.names_for(r["sub"], r["product"]))
            item.update(sub=r["sub"], product=r["product"],
                        aliases=[[a["text"], a["type"], a["source"]] for a in als])
            used = {key(a["text"]) for a in als}
            item["pending"] = [a["text"] for a in catalog.objects[r["sub"]]["names"]
                               if a["source"] == "agent/search/aliases_pending.json"
                               and a["type"] in ("code", "nick", "name_zh", "inn")
                               and key(a["text"]) not in used]
        items[member] = item
    return items


def prepare(root, page_dir, src, co, catalog):
    """Inject only this company's dictionary. No extra HTTP requests or client joins."""
    path = Path(page_dir) / "index.html"
    web = Path(root) / "agent/web"
    doc = path.read_text(encoding="utf8")
    cid = co["id"]
    items = details(catalog, cid)
    counts = Counter()
    seg = Path(src) / "segments.csv"
    modes = set()
    if seg.exists():
        with seg.open(encoding="utf8", newline="") as f:
            for r in merge_segments(src, csv.DictReader(f)):
                if not r["value"]:
                    continue
                counts[r["axis"]] += 1
                if r["axis"] == "product":
                    modes.add(r.get("months") or {"Q": "3", "H": "6", "F": "12"}[r["fiscal_period"][0]])
    # 没有数据的模块在生成页面时已整块删掉，这里只记下来（写进 master/companies.json），不再补空卡片
    inactive = {sec: "这家公司没有这一块的数据，页面上不生成" for sec in SECTIONS if 'id="' + sec + '"' not in doc}
    payload = dict(items=items, sections=SECTIONS, inactive=inactive, cid=cid)
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    widget = (web / "company.js").read_text(encoding="utf8")
    normalizer = (
        web.parent / "search/web/widget.js").read_text(encoding="utf8").split("/* key-start */")[1].split("/* key-end */")[0]
    js = widget.replace("/*NORMALIZE*/", normalizer).replace("/*COMPANY_DATA*/null", data)
    doc = doc.replace("</style>", "\n" + (web / "company.css").read_text(encoding="utf8") + "\n</style>", 1)
    doc = doc.replace("</body>", "<script>\n" + js + "\n</script></body>")
    path.write_text(doc, encoding="utf8")
    return dict(id=cid, name=co["name_zh"], rows=dict(counts), items=len(items),
                verified=sum("product" in x for x in items.values()),
                cadence=sorted(modes, key=int), inactive=inactive,
                moduleCount=len(SECTIONS), mid=catalog.maps["dashboard"].get(cid))
