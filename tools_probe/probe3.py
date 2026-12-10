"""临时探针 3：下载几份中国公司年报 / 中报，找收入构成所在的页，打印页面文字（截断）。只打印。"""
import json, os, re, sys
sys.path.insert(0, os.getcwd())
from agent.adapters import cn_pdf as P
KEYS = re.compile(r"营业收入构成|分产品|主营业务分行业|disaggregation of revenue|revenue by (?:product|type)|segment information|"
                  r"types of goods|major products|revenue from contracts with customers|sales of (?:pharmaceutical|products)", re.I)
TARGETS = ["hengrui:2025-FY", "mindray:2025-H1", "innovent:2025-FY-ann", "cspc:2025-FY-rep", "hansoh:2025-H1-rep", "akeso:2025-FY-ann"]
for t in TARGETS:
    cid, doc = t.split(":")
    rec = json.load(open("state/%s/reports/%s.json" % (cid, doc)))
    http = P.Http(os.path.join("agent", ".cache", "probe"), min_interval=1.0)
    try:
        pages = P.pdf_pages(http, rec["url"])
    except Exception as e:
        print("=====", t, "ERR", e); continue
    rev = rec["values"]["income"]["cur"].get("revenue")
    print("=====", t, rec["title"], "pages", len(pages), "revenue(m)", rev, "unit", rec.get("unit"))
    hits = []
    for i, pg in enumerate(pages):
        txt = "\n".join(pg) if isinstance(pg, list) else pg
        n = len(KEYS.findall(txt))
        if n:
            hits.append((n, i))
    hits.sort(reverse=True)
    print("hit pages:", [(i + 1, n) for n, i in hits[:12]])
    for n, i in sorted(hits[:4], key=lambda x: x[1]):
        pg = pages[i]
        txt = "\n".join(pg) if isinstance(pg, list) else pg
        print("----- page", i + 1)
        print(txt[:3500])
