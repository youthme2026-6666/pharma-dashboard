"""临时探针 5：恒瑞、药明康德中报为什么找不到收入拆分页。只打印。"""
import json, os, re, sys, unicodedata
sys.path.insert(0, os.getcwd())
from agent.adapters import cn_pdf as P
from agent.adapters import cn_segments as SG
for cid, doc in (("hengrui", "2025-H1"), ("wuxiapptec", "2025-H1"), ("hengrui", "2025-FY")):
    rec = json.load(open("state/%s/reports/%s.json" % (cid, doc)))
    http = P.Http(os.path.join("agent", ".cache", "probe"), min_interval=1.0)
    pages = P.pdf_pages(http, rec["url"])
    lens = [len(p or "") for p in pages]
    print("=====", cid, doc, rec["url"], "pages", len(pages), "chars", sum(lens), "empty", sum(1 for x in lens if x < 50))
    for i, t in enumerate(pages):
        t2 = SG.norm_text(t)
        flat = re.sub(r"\s+", "", t2)
        hit = [k for k in ("营业收入构成", "分产品", "分行业", "分地区", "主营业务", "营业收入") if k in flat]
        if hit and ("分产品" in flat or "分行业" in flat or "营业收入构成" in flat):
            print(" page", i + 1, hit, "nums", len(SG._NUM.findall(t2)))
            print("   ", flat[:300])
    c = SG.candidate_pages([SG.norm_text(p) for p in pages])
    print(" candidates", [p for p, _ in c])
