"""临时诊断（不合并）：披露易上微创医疗 2026 年的业绩相关文件。"""
import os, sys, json, html
sys.path.insert(0, ".")
from agent.adapters import cn_pdf as P, hkex as H
http = P.Http(os.path.join("agent", ".cache", "diag"), min_interval=1.0)
os.makedirs("tools/cn", exist_ok=True)
out = []
for kw in ({"title": "results"}, {"searchType": "1", "t1code": "40000"}, {"title": "interim"}, {}):
    for since in ("20230101", "20260601"):
        items = H.search(http, 52492, since, "20261208", **kw)
        out.append("## %s since=%s n=%d first=%s last=%s" % (kw, since, len(items), items[0].get("DATE_TIME") if items else None,
                                                              items[-1].get("DATE_TIME") if items else None))
        if since == "20260601":
            for it in items[:60]:
                out.append("  %s | %s | %s | %s" % (it.get("DATE_TIME"), html.unescape(it.get("LONG_TEXT") or "")[:60],
                                                   html.unescape(it.get("TITLE") or "")[:110], it.get("FILE_LINK")))
with open("tools/cn/microport_search.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(out))
print("\n".join(out[:8]))
