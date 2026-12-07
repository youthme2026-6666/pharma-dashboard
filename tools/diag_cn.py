"""临时诊断（不合并）：各公司管线披露页能不能从 GitHub 上取到、是什么格式、有哪些 PDF / Excel 链接。"""
import json, os, re, urllib.request, urllib.parse, html, gzip, ssl
CANDS = {
 "lilly": ["https://www.lilly.com/science/research-development/pipeline"],
 "novo": ["https://www.novonordisk.com/science-and-technology/r-d-pipeline.html"],
 "jnj": ["https://www.investor.jnj.com/pipeline/development-pipeline/default.aspx", "https://innovativemedicine.jnj.com/our-innovation/pipeline"],
 "merck": ["https://www.merck.com/research/product-pipeline/"],
 "abbvie": ["https://www.abbvie.com/science/pipeline.html"],
 "pfizer": ["https://www.pfizer.com/science/drug-product-pipeline"],
 "bms": ["https://www.bms.com/researchers-and-partners/in-the-pipeline.html"],
 "amgen": ["https://www.amgenpipeline.com/", "https://www.amgen.com/science/pipeline"],
 "gilead": ["https://www.gilead.com/science/pipeline"],
 "regeneron": ["https://www.regeneron.com/pipeline-medicines/investigational-pipeline"],
 "vertex": ["https://www.vrtx.com/our-science/pipeline/"],
 "az": ["https://www.astrazeneca.com/our-therapy-areas/pipeline.html", "https://www.astrazeneca.com/investor-relations/results-and-presentations.html"],
 "novartis": ["https://www.novartis.com/research-development/novartis-pipeline"],
 "sanofi": ["https://www.sanofi.com/en/our-science/our-pipeline"],
 "gsk": ["https://www.gsk.com/en-gb/innovation/pipeline/"],
 "hengrui": ["https://www.hengrui.com/RD/pipeline.html", "https://www.hengrui.com/"],
 "beone": ["https://www.beonemedicines.com/science/pipeline/"],
 "cspc": ["https://www.cspc.com.hk/en/rd/pipeline.php", "https://www.cspc.com.hk/"],
 "sinobiopharm": ["https://www.sinobiopharm.com/en/rd/pipeline", "https://www.sinobiopharm.com/"],
 "hansoh": ["https://www.hansoh.cn/en/rd/pipeline", "https://www.hansoh.cn/"],
}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
PHASE = re.compile(r"phase\s*(?:1|2|3|i{1,3})\b|registration|filed|submitted|[ⅠⅡⅢ]期|[一二三]期|临床", re.I)
os.makedirs("tools/pl", exist_ok=True)
out = {}
for cid, urls in CANDS.items():
    res = []
    for u in urls:
        r = {"url": u}
        try:
            req = urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*", "Accept-Language": "en-US,en;q=0.9,zh;q=0.8", "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=40) as f:
                raw = f.read()
                if f.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                r.update(status=f.status, final=f.geturl(), ctype=f.headers.get("Content-Type"), size=len(raw))
            txt = raw.decode("utf-8", "replace")
            vis = re.sub(r"<script.*?</script>|<style.*?</style>", " ", txt, flags=re.S | re.I)
            vis = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", vis)))
            r["phase_hits"] = len(PHASE.findall(vis))
            r["script_json"] = len(re.findall(r"__NEXT_DATA__|application/json|window\.__|drupal-settings-json|data-pipeline", txt))
            links = set()
            for m in re.finditer(r'href="([^"]+)"[^>]*>(.*?)</a>', txt, flags=re.S | re.I):
                href, label = m.group(1), re.sub(r"<[^>]+>|\s+", " ", m.group(2)).strip()
                if re.search(r"\.(pdf|xlsx?)(\?|$)", href, re.I) or re.search(r"pipeline|appendix|管线", href + label, re.I):
                    links.add((urllib.parse.urljoin(r.get("final", u), html.unescape(href)), label[:80]))
            r["links"] = sorted(links)[:40]
            with open("tools/pl/%s_%d.txt" % (cid, urls.index(u)), "w", encoding="utf-8") as fo:
                fo.write(vis[:20000])
        except Exception as e:
            r["error"] = "%s: %s" % (type(e).__name__, str(e)[:200])
        res.append(r)
        print(cid, r.get("status"), r.get("size"), r.get("phase_hits"), r.get("error", ""))
    out[cid] = res
json.dump(out, open("tools/pl/survey.json", "w"), ensure_ascii=False, indent=1)
