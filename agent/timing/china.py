"""中国审批的时间：国家药监局不公布目标日，但上市公司会公告“受理”和“批准”。

1. 从看板已有的公告（state/<公司>/announcements.json，巨潮和披露易）里认出：哪个药、哪天受理、是不是优先审评、哪天批准。
2. 用同一家公司同一个药“受理 → 批准”的真实天数算出分布（中位数、第 20 和第 80 百分位），新药首次申请、增加适应症、优先审评分开算。
3. 还没批的，用受理日加上这个分布，给一个时间窗。样本和天数一起写出来，永远标“推算”。
不联网。"""
import datetime as dt
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from agent.core import cn_announcements as C   # noqa: E402

SKIP_CO = {"microport", "mindray", "unitedimaging", "wuxiapptec", "wuxibio", "pharmaron", "asymchem", "tigermed", "xtalpi"}
ACC = re.compile(r"受理")
NDA = re.compile(r"上市|注册申请|生产注册|NDA|BLA")
FOREIGN = re.compile(r"EMA|欧洲|欧盟|FDA|美国|日本|PMDA|香港|印尼|英国|巴西")
APR = re.compile(r"批准|获批|注册证书")
CLIN = re.compile(r"临床试验|临床研究|一致性|受理|突破性|孤儿药")
IND_NEW = re.compile(r"新增适应症|新适应症|适应症(?:的)?(?:上市|申请|获)|第[二三四五六七八九十]项")
MODEL_SKIP = {"fosun", "zhifei"}          # 仿制药、疫苗为主，审评节奏和创新药不同，不进分布
Z = 3                                     # 分布至少要这么多对才用


def norm(n):
    n = re.sub(r"（.*?）|\(.*?\)|「.*?」", "", n or "")
    n = re.sub(r"^(?:注射用|关于|用于)|(?:皮下)?注射液$|(?:薄膜衣)?片$|胶囊$|注射剂$|溶液$", "", n.strip())
    return re.sub(r"[\s·®™]", "", n)


def rows(state=None):
    """公告 → [{co, n, d, k(受理/批准), pri, ind, t, u}]。"""
    out = []
    for f in sorted(glob.glob(os.path.join(state or os.path.join(ROOT, "state"), "*", "announcements.json"))):
        co = f.split(os.sep)[-2]
        if co in SKIP_CO:
            continue
        with open(f, encoding="utf-8") as fh:
            items = json.load(fh).get("items") or []
        for x in items:
            t = x["title"]
            if FOREIGN.search(t) and not re.search(r"国家药品?监", t):
                continue
            k = "acc" if ACC.search(t) and NDA.search(t) and not re.search("临床试验", t) else "apr" if APR.search(t) and re.search("上市|适应症|注册|证书", t) and not CLIN.search(t) else None
            if not k:
                continue
            nm = x.get("drug") or C.drug_of(C.subject(t)) or ""
            for n in re.split(r"[、,，]", nm):
                n = norm(n)
                if len(n) >= 2:
                    out.append({"co": co, "n": n, "d": x["date"], "k": k, "pri": "优先审评" in t, "ind": bool(IND_NEW.search(re.sub(r"上市许可申请|药品上市", "", t))), "t": t, "u": x["url"]})
    return sorted(out, key=lambda r: (r["d"], r["co"], r["n"]))


def _d(s):
    return dt.date.fromisoformat(s)


def pairs(rs):
    """同公司同药：每次批准配上它之前最近的、还没配过的受理（120 天到 900 天之间）。"""
    used, out, first = set(), [], {}
    for r in rs:
        first.setdefault((r["co"], r["n"]), r["d"])
    for p in (r for r in rs if r["k"] == "apr"):
        c = [a for a in rs if a["k"] == "acc" and a["co"] == p["co"] and a["n"] == p["n"] and id(a) not in used and 120 < (_d(p["d"]) - _d(a["d"])).days < 900]
        if not c:
            continue
        a = c[0]                          # 先受理的先批
        used.add(id(a))
        prev = [q for q in rs if q["co"] == p["co"] and q["n"] == p["n"] and q["k"] == "apr" and q["d"] < a["d"]]
        kind = "pri" if a["pri"] or p["pri"] else "ext" if prev or a["ind"] and p["ind"] else "new"
        out.append({"co": p["co"], "n": p["n"], "acc": a["d"], "apr": p["d"], "days": (_d(p["d"]) - _d(a["d"])).days, "kind": kind})
    return out, used


def _q(xs, a):
    xs = sorted(xs)
    i = a * (len(xs) - 1)
    lo = int(i)
    return round(xs[lo] + (xs[min(lo + 1, len(xs) - 1)] - xs[lo]) * (i - lo))


def model(ps):
    """各类的天数分布。样本不够的类用全体。"""
    m = {}
    ps = [p for p in ps if p["co"] not in MODEL_SKIP]
    by = {k: [p["days"] for p in ps if p["kind"] == k] for k in ("new", "ext", "pri")}
    for k in ("new", "ext", "pri"):
        xs = by[k] if len(by[k]) >= Z else by["ext"] if k == "pri" else [p["days"] for p in ps]      # 优先审评的样本不够时按增加适应症算
        m[k] = {"n": len(xs), "p20": _q(xs, .2), "p50": _q(xs, .5), "p80": _q(xs, .8)} if xs else None
        if m[k] and len(by[k]) < Z:
            m[k]["as"] = "ext" if k == "pri" else "all"                # 自己的先例不够，借用了哪一类
    return m


def pending(rs, used, m, today):
    """受理了还没批的 → 时间窗。同一个药后来又批准过、但配不上的不算。"""
    out = []
    for a in rs:
        if a["k"] != "acc" or id(a) in used or (today - _d(a["d"])).days > 900:
            continue
        prev = any(q["co"] == a["co"] and q["n"] == a["n"] and q["k"] == "apr" and q["d"] < a["d"] for q in rs)
        kind = "pri" if a["pri"] else "ext" if prev or a["ind"] else "new"
        s = m.get(kind)
        if not s:
            continue
        lo, mid, hi = (_d(a["d"]) + dt.timedelta(days=s[k]) for k in ("p20", "p50", "p80"))
        late = hi < today                                           # 比八成的先例都久：可能已经批了没对上、在补资料，或撤回了，不给时间窗，只提醒去查
        out.append({"co": a["co"], "n": a["n"], "acc": a["d"], "kind": kind, "s": max(lo, today).isoformat(), "m": max(mid, today).isoformat(), "e": hi.isoformat(), "late": late, "t": a["t"], "u": a["u"]})
    return out


def run(today):
    rs = rows()
    ps, used = pairs(rs)
    m = model(ps)
    return {"model": m, "pairs": ps, "pending": pending(rs, used, m, today), "approved": [r for r in rs if r["k"] == "apr" and (today - _d(r["d"])).days <= 120]}


if __name__ == "__main__":
    r = run(dt.date.today())
    print(json.dumps(r["model"], ensure_ascii=False), len(r["pairs"]))
    for p in r["pairs"]:
        print(p["kind"], p["days"], p["co"], p["n"], p["acc"], p["apr"])
    for p in r["pending"]:
        print(p["kind"], p["acc"], p["s"], p["e"], p["co"], p["n"], p["t"][:50])
