"""临时诊断（不合并）：碧迪 2026 财年各期间在两套申报口径下的数。"""
import os, sys, json
sys.path.insert(0, ".")
from agent.pipeline.sec import SEC
from agent.adapters import sec_facts as F
sec = SEC(cache_dir=os.path.join("agent", ".cache", "diag"), min_interval=0.3, retries=4)
out = []
for cik in ("0000010795",):
    cf = sec.json("https://data.sec.gov/api/xbrl/companyfacts/CIK%s.json" % cik, ttl=0)
    facts = F.Facts(cf)
    b = F.build_statements(facts, 2021)
    out.append("warns: %s" % b.warns)
    m = F.Mapper(facts, None)
    cal = F.fiscal_calendar(facts, 2021)
    anchor = m.anchor_tags("income")
    for fy in cal:
        if str(fy[0]) not in ("2025", "2026"):
            continue
        per = F.year_periods(facts, anchor, fy)
        out.append("FY %s periods %s" % (fy[0], {k: v for k, v in per.items()}))
        for vint in ("latest", "original"):
            vals = F._year_values(m, per, vint)
            out.append("  %s problems=%s" % (vint, F._year_problems(vals, True)))
            for p, v in sorted(vals.items()):
                out.append("    %s accn=%s rev=%s ni=%s nip=%s" % (p, v.get("_accn"), getattr(v.get("revenue"), "v", None),
                                                          getattr(v.get("net_income"), "v", None), getattr(v.get("net_income_parent"), "v", None)))
os.makedirs("tools/cn", exist_ok=True)
open("tools/cn/bdx.txt", "w").write("\n".join(out))
print("\n".join(out))
