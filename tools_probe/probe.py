"""临时探针：看几家 20-F 公司 XBRL 里收入相关事实用了哪些科目和轴。只打印，不写任何数据。"""
import collections, json, os, sys
sys.path.insert(0, os.getcwd())
from agent.adapters import sec as A
from agent.adapters import sec_xbrl as X

class Ctx: pass
ctx = Ctx(); ctx.cfg = {}; ctx.root = os.getcwd()
sec = A.make_client(ctx)
CIKS = {"nvs": 1114448, "sny": 1121404, "azn": 901832, "gsk": 1131399}
for co, cik in CIKS.items():
    subs = sec.json("https://data.sec.gov/submissions/CIK%010d.json" % cik)
    r = subs["filings"]["recent"]
    f20 = [(r["filingDate"][i], r["accessionNumber"][i]) for i, f in enumerate(r["form"]) if f == "20-F"]
    f20.sort()
    print("=====", co, "20-F filings:", f20[-5:])
    if not f20:
        continue
    filed, accn = f20[-1]
    folder, inst_name, lab_name, def_name, cal_name = A.filing_files(sec, cik, accn)
    print("files:", inst_name, lab_name, def_name)
    if not inst_name:
        continue
    inst = X.Instance(sec.get(folder + inst_name))
    labels = X.parse_labels(sec.get(folder + lab_name)) if lab_name else {}
    cnt = collections.Counter(); ex = {}
    for row in inst.fact_rows():
        c = row["concept"]
        if not row["start"] or not any(w in c for w in ("Revenue", "Sales", "Turnover")):
            continue
        axes = tuple(sorted(row["dims"]))
        cnt[(c, axes)] += 1
        ex.setdefault((c, axes), []).append((row["end"], {a: m for a, m in row["dims"].items()}, row["value"]))
    for (c, axes), n in cnt.most_common(40):
        e = ex[(c, axes)][:3]
        print("  %4d %s %s" % (n, c, axes))
        for end, d, v in e:
            print("        ", end, {a.split(':')[-1]: m for a, m in d.items()}, v, "|", X.best_label(labels, list(d.values())[0]) if d else "")
