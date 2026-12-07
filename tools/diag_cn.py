"""临时诊断（不合并）：礼来、安进最近的 8-K：items 和附件文件名、大小。"""
import gzip, json, os, time, urllib.request
UA = os.environ.get("SEC_USER_AGENT")
def get(u):
    time.sleep(0.2)
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept-Encoding": "gzip"}), timeout=60)
    b = r.read()
    return gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b
out = {}
for co, cik in {"lilly": 59478, "amgen": 318154}.items():
    r = json.loads(get("https://data.sec.gov/submissions/CIK%010d.json" % cik))["filings"]["recent"]
    rows = [dict(zip(r.keys(), v)) for v in zip(*r.values())]
    out[co] = []
    for x in rows[:60]:
        if x["form"] != "8-K" or x["filingDate"] < "2026-07-01":
            continue
        f = "https://www.sec.gov/Archives/edgar/data/%d/%s/" % (cik, x["accessionNumber"].replace("-", ""))
        items = json.loads(get(f + "index.json"))["directory"]["item"]
        out[co].append({"date": x["filingDate"], "items": x["items"], "desc": x.get("primaryDocDescription"),
                        "files": [(i["name"], i.get("size")) for i in items]})
os.makedirs("tools/pl/sec", exist_ok=True)
json.dump(out, open("tools/pl/sec/8k.json", "w"), indent=1)
print(json.dumps(out)[:3000])
