"""临时诊断（不合并）：
1. 下载各公司公开发布的管线 PDF / Excel，看能不能读出文字；
2. 直接拒绝自动访问（403）的网站不绕开，改看它们的投资者关系页上有没有管线文件链接；
3. 取得到（200）但要脚本渲染才显示内容的页面，用普通浏览器打开，记下页面加载的数据接口。"""
import gzip
import io
import json
import os
import re
import urllib.request
import zipfile

from pypdf import PdfReader

os.makedirs("tools/pl", exist_ok=True)
UA = "pharma-dashboard research bot (+https://github.com/youthme2026-6666/pharma-dashboard)"
summary = {}


def get(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=timeout) as f:
        raw = f.read()
        if f.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        return f.status, f.geturl(), raw


DOCS = {
    "jnj": "https://s203.q4cdn.com/636242992/files/doc_financials/2026/q3/New/JNJ-Pipeline-3Q26.pdf",
    "merck": "https://www.merck.com/wp-content/uploads/sites/124/2026/11/Public-Pipeline-4Q2026-Merck.pdf",
    "amgen": "https://www.amgenpipeline.com/-/media/Themes/Amgen/amgenpipeline-com/amgenpipeline-com/PDF/amgen-pipeline-chart.pdf",
    "sanofi": "https://www.sanofi.com/assets/dotcom/content-app/events/quaterly-results/2026/2026-q3-2026-results/2026_10_30_Sanofi_Q3_2026_Results.pdf",
    "beone": "https://beonemedicines.com/wp-content/uploads/2026/11/BeOne-pipeline-4Nov26-Final-.pdf",
    "gsk": "https://www.gsk.com/media/ayohyyl4/3q2026-pipeline-list.xlsx",
    "novartis": "https://www.novartis.com/sites/novartis_com/files/novartis-pipeline-2025-annual-report.pdf",
}
for cid, u in DOCS.items():
    try:
        status, final, raw = get(u)
        if u.endswith(".xlsx"):
            z = zipfile.ZipFile(io.BytesIO(raw))
            ss = []
            if "xl/sharedStrings.xml" in z.namelist():
                for si in re.findall(r"<si>(.*?)</si>", z.read("xl/sharedStrings.xml").decode("utf-8"), re.S):
                    ss.append("".join(re.findall(r"<t[^>]*>(.*?)</t>", si, re.S)))
            sheets = sorted(n for n in z.namelist() if n.startswith("xl/worksheets/sheet"))
            rows = []
            for sh in sheets[:3]:
                rows.append("##### " + sh)
                x = z.read(sh).decode("utf-8")
                for row in re.findall(r"<row[^>]*>(.*?)</row>", x, re.S)[:500]:
                    cells = []
                    for attrs, body in re.findall(r"<c ([^>]*)>(.*?)</c>", row, re.S):
                        v = re.search(r"<v>(.*?)</v>", body)
                        v = v.group(1) if v else ""
                        if 't="s"' in attrs and v.isdigit():
                            v = ss[int(v)]
                        cells.append(re.sub(r"<[^>]+>", "", v))
                    rows.append(" | ".join(cells))
            open("tools/pl/doc_%s.txt" % cid, "w", encoding="utf-8").write("\n".join(rows))
            summary[cid] = {"bytes": len(raw), "sheets": sheets, "rows": len(rows)}
        else:
            rd = PdfReader(io.BytesIO(raw))
            pages = [(p.extract_text() or "") for p in rd.pages]
            pick = range(len(pages)) if cid != "sanofi" else range(30, min(len(pages), 50))
            open("tools/pl/doc_%s.txt" % cid, "w", encoding="utf-8").write(
                "\n".join("=== page %d\n%s" % (i + 1, pages[i]) for i in pick))
            summary[cid] = {"bytes": len(raw), "pages": len(pages), "chars": sum(len(p) for p in pages),
                            "phase_hits": sum(len(re.findall(r"Phase\s*(?:1|2|3|I{1,3})", p, re.I)) for p in pages)}
    except Exception as e:
        summary[cid] = {"error": "%s %s" % (type(e).__name__, str(e)[:200])}
    print("doc", cid, summary[cid])

IR = {
    "lilly": "https://investor.lilly.com/",
    "abbvie": "https://investors.abbvie.com/",
    "pfizer": "https://investors.pfizer.com/",
    "regeneron": "https://investor.regeneron.com/",
    "vertex": "https://investors.vrtx.com/",
    "az": "https://www.astrazeneca.com/investor-relations.html",
}
for cid, u in IR.items():
    info = {"url": u}
    try:
        status, final, raw = get(u, 40)
        txt = raw.decode("utf-8", "replace")
        info["status"], info["final"] = status, final
        info["links"] = sorted({m.group(1) for m in re.finditer(r'href="([^"]+)"', txt)
                                if re.search(r"pipeline|\.pdf", m.group(1), re.I)})[:40]
    except Exception as e:
        info["error"] = "%s %s" % (type(e).__name__, str(e)[:160])
    summary["ir_" + cid] = info
    print("ir", cid, info.get("status"), info.get("error", ""), len(info.get("links", [])))

PAGES = {
    "gilead": "https://www.gilead.com/science/pipeline",
    "novo": "https://www.novonordisk.com/science-and-technology/r-d-pipeline.html",
    "sinobiopharm": "https://www.sbpgroup.com/rd-innovation/",
    "cspc": "https://www.cspc.com.hk/",
    "hansoh": "https://www.hansoh.cn/",
}
from playwright.sync_api import sync_playwright  # noqa: E402

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(locale="en-US", viewport={"width": 1400, "height": 1000})
    for cid, u in PAGES.items():
        pg = ctx.new_page()
        xhr = []
        pg.on("response", lambda r, xhr=xhr: xhr.append((r.status, r.request.resource_type, r.url[:200], (r.headers.get("content-type") or "")[:40]))
              if r.request.resource_type in ("xhr", "fetch") else None)
        info = {"url": u}
        try:
            resp = pg.goto(u, wait_until="domcontentloaded", timeout=60000)
            info["status"] = resp.status if resp else None
            pg.wait_for_timeout(8000)
            txt = pg.inner_text("body")
            info["chars"] = len(txt)
            info["phase_hits"] = len(re.findall(r"Phase\s*(?:1|2|3|I{1,3})\b|[ⅠⅡⅢ]期|临床", txt, re.I))
            links = pg.eval_on_selector_all("a", "els => els.map(e => [e.href, (e.innerText||'').trim().slice(0,60)])")
            info["links"] = [l for l in links if re.search(r"pipeline|管线|研发|\.pdf|\.xlsx", l[0] + l[1], re.I)][:30]
            open("tools/pl/pw_%s.txt" % cid, "w", encoding="utf-8").write(txt[:30000])
        except Exception as e:
            info["error"] = "%s %s" % (type(e).__name__, str(e)[:200])
        info["xhr"] = xhr[:40]
        summary["pw_" + cid] = info
        print("pw", cid, info.get("status"), info.get("chars"), info.get("phase_hits"), info.get("error", ""))
        pg.close()
    b.close()
json.dump(summary, open("tools/pl/survey2.json", "w"), ensure_ascii=False, indent=1)
