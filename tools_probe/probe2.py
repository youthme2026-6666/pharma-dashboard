"""临时探针 2：用分支上的拆法拆几家 20-F 公司最近两份 20-F，打印结果。只打印。"""
import os, sys
sys.path.insert(0, os.getcwd())
from agent.adapters import sec as A
class Ctx: pass
ctx = Ctx(); ctx.cfg = {}; ctx.root = os.getcwd()
sec = A.make_client(ctx)
CIKS = {"nvs": 1114448, "sny": 1121404, "azn": 901832, "gsk": 1131399}
for co, cik in CIKS.items():
    subs = sec.json("https://data.sec.gov/submissions/CIK%010d.json" % cik)
    r = subs["filings"]["recent"]
    f20 = sorted((r["filingDate"][i], r["accessionNumber"][i]) for i, f in enumerate(r["form"]) if f == "20-F")
    for filed, accn in f20[-4:]:
        ext, _ = A.extract_filing(sec, cik, {"accn": accn, "form": "20-F", "filed": filed, "report_date": filed}, {}, {})
        print("=====", co, accn, filed, "warns:", ext["warns"][:6])
        for per, fams in sorted(ext["periods"].items()):
            for fam, (method, concept, total, members) in fams.items():
                s = sum(m[4] for m in members)
                print("  %s %-9s %-40s total=%.0f sum=%.0f n=%d | %s" % (per, fam, concept, total, s, len(members), method))
                if per.endswith(filed[:4] - 1 if False else "") and fam == "product":
                    pass
            if per == sorted(ext["periods"])[-1]:
                for fam, (method, concept, total, members) in fams.items():
                    print("     ", fam, "; ".join("%s[%s]=%.0f" % (m[2], m[3], m[4]) for m in members)[:1500])
        for p in ext["pending"][:2]:
            print("  PENDING", p["period"], p["family"], p["total"], [(m[1], m[2]) for m in p["members"]][:30])
