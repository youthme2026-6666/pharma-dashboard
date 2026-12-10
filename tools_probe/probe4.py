"""临时探针 4：诺和诺德、赛诺菲最近一份 20-F 里收入科目 × 轴的全部成员（2025 年）。只打印。"""
import collections, os, sys
sys.path.insert(0, os.getcwd())
from agent.adapters import sec as A
from agent.adapters import sec_xbrl as X
class Ctx: pass
ctx = Ctx(); ctx.cfg = {}; ctx.root = os.getcwd()
sec = A.make_client(ctx)
for co, cik in {"nvo": 353278, "sny": 1121404}.items():
    subs = sec.json("https://data.sec.gov/submissions/CIK%010d.json" % cik)
    r = subs["filings"]["recent"]
    filed, accn = sorted((r["filingDate"][i], r["accessionNumber"][i]) for i, f in enumerate(r["form"]) if f == "20-F")[-1]
    folder, inst_name, lab_name, def_name, cal_name = A.filing_files(sec, cik, accn)
    inst = X.Instance(sec.get(folder + inst_name))
    labels = X.parse_labels(sec.get(folder + lab_name)) if lab_name else {}
    children = X.parse_definitions(sec.get(folder + def_name)) if def_name else {}
    print("=====", co, accn)
    seen = collections.defaultdict(list)
    for row in inst.fact_rows():
        c = row["concept"]
        if not row["start"] or not row["end"].startswith("2025") or row["start"][:4] != "2025":
            continue
        if not any(w in c for w in ("Revenue", "Sales")) or "Percent" in c or "Change" in c:
            continue
        seen[(c, tuple(sorted(row["dims"])))].append(({a.split(":")[-1]: X.best_label(labels, m) for a, m in row["dims"].items()}, row["value"] / 1e6))
    for (c, axes), xs in sorted(seen.items(), key=lambda x: -len(x[1]))[:14]:
        print(" ", len(xs), c, [a.split(":")[-1] for a in axes])
        for d, v in xs[:60]:
            print("      ", d, v)
    # 定义链接库里产品轴的层级
    for k, v in list(children.items())[:0]:
        pass
