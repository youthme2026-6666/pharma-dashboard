"""临时诊断（不合并）：从 SEC 取各大药企最近一季的业绩公告（8-K 附件 99 / 6-K）和最近一份年报（10-K / 20-F），
转成带表格分隔的文字，看管线那一节能读出多少。只走 SEC 官方接口，按 SEC 要求带联系信息、限速。"""
import gzip
import html
import json
import os
import re
import time
import urllib.request
from html.parser import HTMLParser

os.makedirs("tools/pl/sec", exist_ok=True)
UA = os.environ.get("SEC_USER_AGENT") or "pharma-dashboard research bot (+https://github.com/youthme2026-6666/pharma-dashboard)"
_last = [0.0]


def get(url, timeout=90):
    wait = 0.15 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=timeout) as f:
        raw = f.read()
        if f.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        return raw


class Text(HTMLParser):
    """HTML -> 文字：表格一行一行，单元格用 | 隔开；块元素换行。"""
    BLOCK = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "section"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.cell, self.row, self.in_cell, self.skip = [], [], None, False, 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        elif tag == "tr":
            self.row = []
        elif tag in ("td", "th"):
            self.in_cell, self.cell = True, []
        elif tag in self.BLOCK and not self.in_cell:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip -= 1
        elif tag in ("td", "th"):
            t = re.sub(r"\s+", " ", "".join(self.cell)).strip()
            if self.row is not None and t:
                self.row.append(t)
            self.in_cell = False
        elif tag == "tr":
            if self.row:
                self.out.append("\n" + " | ".join(self.row) + "\n")
            self.row = None
        elif tag in self.BLOCK and not self.in_cell:
            self.out.append("\n")

    def handle_data(self, d):
        if self.skip:
            return
        (self.cell if self.in_cell else self.out).append(d)


def to_text(raw):
    p = Text()
    p.feed(raw.decode("utf-8", "replace"))
    t = "".join(p.out)
    t = re.sub(r"[ \t\xa0]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t).strip()


def docs(cik, accn):
    folder = "https://www.sec.gov/Archives/edgar/data/%d/%s/" % (int(cik), accn.replace("-", ""))
    items = json.loads(get(folder + "index.json"))["directory"]["item"]
    out = []
    for it in items:
        n = it.get("name", "")
        if n.lower().endswith((".htm", ".html")) and "index" not in n.lower():
            out.append((folder + n, int(it.get("size") or 0)))
    return out


US = {"lilly": 59478, "abbvie": 1551152, "regeneron": 872589, "vertex": 875320, "pfizer": 78003, "jnj": 200406,
      "merck": 310158, "bms": 14272, "amgen": 318154, "gilead": 882095}
FOREIGN = {"az": 901832, "novo": 353278, "novartis": 1114448, "sanofi": 1121404, "gsk": 1131399}
PIPE = re.compile(r"pipeline|phase\s*(?:1|2|3|i{1,3})\b|regulatory|submission|approv", re.I)
summary = {}

for co, cik in {**US, **FOREIGN}.items():
    rec = summary.setdefault(co, {})
    try:
        subs = json.loads(get("https://data.sec.gov/submissions/CIK%s.json" % str(cik).zfill(10)))
        r = subs["filings"]["recent"]
        rows = [dict(zip(r.keys(), vals)) for vals in zip(*r.values())]
        # 最近一季的业绩公告
        if co in US:
            cand = [x for x in rows if x["form"] == "8-K" and "2.02" in (x.get("items") or "")][:1]
        else:
            cand = [x for x in rows if x["form"] == "6-K" and x["filingDate"] >= "2026-10-01"]
        best = None
        for f in cand:
            for url, size in docs(cik, f["accessionNumber"]):
                if size < 60000 or url == f.get("primaryDocument"):
                    continue
                if co in US and not re.search(r"ex-?99|ex99|exhibit99|ex_99|991", url.rsplit("/", 1)[-1], re.I):
                    continue
                txt = to_text(get(url))
                score = (len(PIPE.findall(txt)) if re.search(r"revenue", txt, re.I) else 0, len(txt))
                if best is None or score > best[0]:
                    best = (score, url, f["filingDate"], f.get("primaryDocDescription") or "", txt)
        if best:
            (hits, n), url, date, desc, txt = best
            with open("tools/pl/sec/rel_%s.txt" % co, "w", encoding="utf-8") as fh:
                fh.write(txt)
            rec["release"] = {"url": url, "filed": date, "desc": desc, "chars": n, "pipeline_hits": hits}
        # 最近一份年报
        form = "10-K" if co in US else "20-F"
        ann = [x for x in rows if x["form"] == form][:1]
        if ann:
            f = ann[0]
            folder = "https://www.sec.gov/Archives/edgar/data/%d/%s/" % (cik, f["accessionNumber"].replace("-", ""))
            url = folder + f["primaryDocument"]
            txt = to_text(get(url))
            with gzip.open("tools/pl/sec/ann_%s.txt.gz" % co, "wt", encoding="utf-8") as fh:
                fh.write(txt)
            rec["annual"] = {"url": url, "filed": f["filingDate"], "chars": len(txt),
                             "pipeline_hits": len(PIPE.findall(txt))}
    except Exception as e:  # noqa: BLE001 —— 诊断：记下来继续
        rec["error"] = "%s: %s" % (type(e).__name__, e)
    print(co, json.dumps(rec, ensure_ascii=False)[:300], flush=True)

with open("tools/pl/sec/survey.json", "w", encoding="utf-8") as fh:
    json.dump(summary, fh, ensure_ascii=False, indent=1)
