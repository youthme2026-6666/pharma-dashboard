"""临时诊断（不合并）：下载几份没通过的港股 / A 股报告，存下找报表的过程和相关页的文字。"""
import os, re, sys
sys.path.insert(0, ".")
from agent.adapters import cn_pdf as P

DOCS = [l.split() for l in """
kelunbio 2026-H1-rep https://www1.hkexnews.hk/listedco/listconews/sehk/2026/0917/2026091701713.pdf
kelunbio 2026-H1-ann https://www1.hkexnews.hk/listedco/listconews/sehk/2026/0817/2026081701363.pdf
""".strip().splitlines()]
KEY = re.compile(r"profit or loss|financial position|comprehensive income|balance sheet|利润表|资产负债表", re.I)
PAGES = {'2026-H1-rep': [83, 84, 85, 86, 87], '2026-H1-ann': [14, 15, 16, 17, 18]}
http = P.Http(os.path.join("agent", ".cache", "diag"), min_interval=1.0)
os.makedirs("tools/cn", exist_ok=True)
for cid, doc, url in DOCS:
    out = []
    try:
        pages = P.pdf_pages(http, url)
    except Exception as e:
        print(cid, doc, "error", e)
        continue
    cleaned = P.clean_pages(pages)
    out.append("# %s %s %s pages=%d" % (cid, doc, url, len(pages)))
    for kind, lines in P.find_blocks(cleaned):
        st = P.parse_block(lines)
        good = [r for r in st["lines"] if r["prior"] != ""]
        out.append("## block %s pages=%s lines=%d good=%d bad=%d" % (kind, sorted({p for p, _ in lines}), len(st["lines"]), len(good), len(st["bad"])))
        out += ["   " + l for _, l in lines[:4]]
    found = P.parse_document(pages)
    out.append("## parse_document: %s" % {k: v["pages"] for k, v in found.items()})
    INC = re.compile(r"(?i)^(revenue|turnover|营业(总)?收入)")
    INC2 = re.compile(r"(?i)cost of (sales|revenue)|gross profit|营业成本")
    BAL = re.compile(r"(?i)total current assets|net current assets|流动资产合计")
    picked = []
    for i, ls in enumerate(cleaned):
        txt = "\n".join(ls)
        if (any(INC.search(l) for l in ls) and INC2.search(txt)) or BAL.search(txt):
            if any(re.search(r"\d{1,3}(,\d{3})+", l) for l in ls):
                picked.append(i)
    out.append("## candidate pages: %s" % [i + 1 for i in picked])
    picked = sorted(set(PAGES.get(doc, picked)))
    for i in picked[:10]:
        out.append("\n======== page %d RAW first 14 lines ========" % (i + 1))
        out += [repr(l) for l in pages[i].splitlines()[:14]]
        out.append("======== page %d cleaned ========" % (i + 1))
        out += cleaned[i][:70]
    with open("tools/cn/%s_%s.txt" % (cid, doc), "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(cid, doc, len(pages), "pages", {k: v["pages"] for k, v in found.items()})
