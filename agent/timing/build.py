"""时间线索 → 每个药每一类事“最新、最准的说法”。不联网。

输入：raw/<公司>.json（SEC 文件里的原话）、raw/_official.json（EMA、FDA、专家会）、state/ 里的中国公司公告。
输出 out/timing.json：
  st   同一个药、同一类事、同一地区、同一试验归成一组：现在的说法（最新一批文件里最具体的那句）和以前说过的（看得出推迟了几次）
  cn   国内受理了还没批的：按真实先例推的时间窗
  ema  EMA 评审会给了正面意见、欧盟委员会还没决定的，和近几个月已经决定的
  fda  近几个月 openFDA 里新批准的、公开的完全回应函里提到我们药的
  adcom 专家会通知里提到我们药的
催化剂 `cat.py pull-timing` 读它，对到事件上：更准就收窄，改期就换新窗口、旧的进预告史，对不上的列进待核。
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from agent.timing import china, grammar as G, names as N   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FRESH = 60                 # “最新一批文件”：和这一组最新的说法相差不到多少天
EC_DAYS = 67               # CHMP 意见后欧盟委员会的法定期限（天）


def _load(p, default=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def width(win):
    a, b = G.bounds(win)
    return (b - a).days


FORM_RANK = {"8-K": 0, "6-K": 0, "10-Q": 1, "10-K": 1, "20-F": 1}


def groups(rows, today):
    """[(组键, 现在的说法, 以前的说法)]"""
    g = {}
    for r in rows:
        if r["kind"] == "outcome":
            continue
        g.setdefault((r["drug"], r["kind"], r.get("reg") or "", r.get("trial") or ""), []).append(r)
    out = []
    for k, rs in sorted(g.items()):
        rs.sort(key=lambda r: r["filed"], reverse=True)
        newest = dt.date.fromisoformat(rs[0]["filed"])
        fresh = [r for r in rs if (newest - dt.date.fromisoformat(r["filed"])).days <= FRESH and G.bounds(r["win"])[1] >= today]
        if not fresh:
            continue
        # 同一批里：写死的目标日 > 句子里自己写了药名的 > 不带“可能”的 > 窗口窄的 > 新的
        fresh.sort(key=lambda r: (not r.get("hard"), r["carry"] > 0, r.get("hedge", False), width(r["win"]), -dt.date.fromisoformat(r["filed"]).toordinal(), FORM_RANK.get(r["form"].replace("/A", ""), 2)))
        best = fresh[0]
        hist, seen = [], {best["win"]}
        for r in rs:
            if r["win"] not in seen and r["filed"] <= best["filed"]:
                seen.add(r["win"])
                hist.append({k2: r[k2] for k2 in ("win", "said", "filed", "form", "u")})
        out.append((k, best, hist[:6], len(rs)))
    return out


def pick(r, *ks):
    return {k: r[k] for k in ks if r.get(k) not in (None, "", False, 0)}


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--today")
    a = ap.parse_args(argv)
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    rows, ndoc, cos = [], 0, 0
    for f in sorted(glob.glob(os.path.join(HERE, "raw", "*.json"))):
        if os.path.basename(f).startswith("_"):
            continue
        d = _load(f, {})
        rows += d.get("rows") or []
        ndoc += len(d.get("docs") or [])
        cos += 1
    st = []
    for (drug, kind, reg, trial), b, hist, n in groups(rows, today):
        s, e = G.bounds(b["win"])
        st.append(dict(pick(b, "co", "drug", "name", "kind", "reg", "trial", "win", "said", "rel", "carry", "hard", "hedge", "filed", "form", "what", "u", "quote", "ctx"),
                       s=s.isoformat(), e=e.isoformat(), n=n, hist=hist))
    # 结果：公司自己的文件里写的批准 / 拒批 / 延期
    oc = [pick(r, "co", "drug", "name", "what", "filed", "form", "u", "quote") for r in rows if r["kind"] == "outcome" and (today - dt.date.fromisoformat(r["filed"])).days <= 120]
    drugs = N.drug_names()
    byname = {}
    for i, d in drugs.items():
        for n in d["names"]:
            if len(_norm(n)) >= 5:
                byname.setdefault(_norm(n), i)

    def hit(*texts):
        for t in texts:
            for p in re.split(r"[/;,+]| and ", t or ""):
                if _norm(p) in byname:
                    return byname[_norm(p)]
        return None

    off = _load(os.path.join(HERE, "raw", "_official.json"), {}) or {}
    ema = []
    for x in off.get("ema") or []:
        i = hit(x.get("n"), x.get("inn"))
        if not i:
            continue
        o = pick(x, "n", "inn", "st", "opst", "op", "ec", "ma", "h", "ind", "u")
        o["drug"] = i
        if x.get("op") and not (x.get("ec") and x["ec"] >= x["op"]) and "ositive" in (x.get("opst") or "ositive"):
            o["due"] = (dt.date.fromisoformat(x["op"]) + dt.timedelta(days=EC_DAYS)).isoformat()
        ema.append(o)
    fda = [dict(pick(x, "app", "co", "d", "type", "no", "cls"), names=x["names"][:3], drug=hit(*x["names"])) for x in off.get("approvals") or [] if hit(*x["names"])]
    rx, amap = G._alias_rx({i: d["names"] for i, d in drugs.items()})

    def find(text):
        got = []
        for m in rx.finditer(text or ""):
            i = G._lookup(amap, m.group(0))
            if i and i not in got:
                got.append(i)
        return got
    crl = [dict(pick(x, "d", "co", "app", "f"), drugs=find(x["x"])) for x in off.get("crl") or [] if find(x["x"])]
    adc = []
    for x in off.get("adcom") or []:
        ds = find((x.get("t") or "") + " " + (x.get("x") or ""))
        ws = [w for w in G.windows(x.get("dates") or "", today) if w[2][:4].isdigit()]
        if ds and ws and G.bounds(ws[0][2])[1] >= today:
            adc.append({"drugs": ds, "win": ws[0][2], "t": x["t"], "pub": x["pub"], "u": x["u"], "x": (x.get("x") or "")[:300]})
    # 国内：公告里的中文药名 → 药 id
    from agent.search import names as S
    L = S.build(ROOT, os.path.join(ROOT, "agent", "search", "aliases_pending.json"))
    ix = S.Index(L)
    tk = _load(os.path.join(ROOT, "catalyst", "data", "tickers.json"))["tickers"]
    mine = {t["dash"]: set(t.get("pyr") or []) for t in tk if t.get("dash")}
    memo = {}

    def zh(x):
        """公告里的药 → 药 id：先按中文名，再按标题括号里的代号；必须是这家公司有权益的药（别家的仿制药、生物类似药不算）。"""
        k = (x["co"], x["n"], x["t"])
        if k not in memo:
            memo[k] = None
            for n in [x["n"]] + re.findall(r"[A-Z]{1,5}-?\d{3,6}[A-Z]?", x["t"]):
                for h in ix.search(n, 5):
                    i = h["eid"][5:]
                    if h["eid"].startswith("drug:") and S.key(h["via"]) == S.key(n) and set((drugs.get(i) or {}).get("cos") or []) & mine.get(x["co"], set()):
                        memo[k] = memo[k] or i
        return memo[k]
    c = china.run(today)
    cn = [dict(x, drug=zh(x)) for x in c["pending"]]
    cna = [dict(pick(x, "co", "n", "d", "t", "u"), drug=zh(x)) for x in c["approved"] if zh(x)]
    out = {"asof": today.isoformat(), "stats": {"companies": cos, "docs": ndoc, "rows": len(rows), "groups": len(st), "cn_pairs": len(c["pairs"]), "ema": len(ema), "fda": len(fda), "crl": len(crl), "adcom": len(adc)},
           "err": off.get("err") or {}, "cn_model": c["model"], "st": st, "outcome": oc, "cn": cn, "cn_approved": cna, "ema": ema, "fda": fda, "crl": crl, "adcom": adc}
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    with open(os.path.join(HERE, "out", "timing.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("时间线索：%d 家公司、%d 份文件、%d 条说法 → %d 组；国内 %d 条待批（%d 条对上药）；EMA %d、FDA 批准 %d、拒批信 %d、专家会 %d" % (
        cos, ndoc, len(rows), len(st), len(cn), sum(1 for x in cn if x["drug"]), len(ema), len(fda), len(crl), len(adc)))
    return out


if __name__ == "__main__":
    main()
