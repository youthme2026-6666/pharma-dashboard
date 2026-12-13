"""检索页的数据和页面（临时版，统一对象表建好后替换名录部分）。

python -m agent.search.build --out _site/search   生成 _site/search/：index.html（问一个问题）、widget.js（每个页面右下角的检索入口）、
                                                  names.json（入口用的轻量名录）、bundle.json（问题页用的全部数据）、health.json（名录体检）。

做四件事：
1. 名录（names.build）+ 待核叫法；
2. 去重：公司三套 id 按全名并；管线原文资产按通用名 / 品牌 / 代号连到药物库（组合药不连单个成分）；合作方同一个 INN 并成一个。
   这些合并只用于检索显示，不写回任何模块；页面上标“程序认成同一个（待确认）”；
3. 给每个药 / 资产挂上属性（靶点、机制类、形态、疾病、公司、阶段），供「一组对象」筛选；
4. 挂上各方面的数据：产品销售（看板 data/<公司>/segments.csv 的产品拆分，按报表产品名认药）、管线（金字塔 pipeline + indications）、
   催化剂事件、结果页、交易。
只用标准库（Python 3.9）。
"""
import csv
import glob
import json
import os
import re
import shutil
import sys
from collections import Counter, defaultdict

from . import names
from .names import key, is_cjk, CODE_RE
from ..core.segment_names import public_zh

HERE = os.path.dirname(os.path.abspath(__file__))
PENDING = os.path.join(HERE, "aliases_pending.json")


def make_bundle(root, data_root=None):
    """返回 (bundle, report)。data_root 默认 <root>/data。读不到某个模块的数据时抛异常，由调用方记提醒。"""
    load = names.load
    P = lambda f: load(os.path.join(root, "disease_pyramid/data", f))

    L = names.build(root)
    cat = load(os.path.join(root, "catalyst/dist/site/catalysts.json"))
    report = {"merges": [], "dupes": [], "seed_missing": [], "sales_unmapped": [], "notes": []}

    # ---------- 补：金字塔 assets / pipeline 里有、催化剂 xa 里没有的资产 ----------
    pyr_co = {e["links"].get("pyr"): e["eid"] for e in L.ent.values() if e["k"] == "co" and e["links"].get("pyr")}
    for a in P("assets.json"):
        if a.get("drug") and L.get("drug:" + a["drug"]):
            continue
        e = L.get("asset:" + a["id"]) or L.add("asset", a["id"], a.get("name"), None, cos=[pyr_co.get(a.get("co"))], mod=a.get("mod"))
        for text, typ in a.get("names", []):
            if typ == "other":
                continue
            L.alias(e, text, typ, "金字塔:assets")
    for r in P("pipeline.json"):
        if r.get("drug") and L.get("drug:" + r["drug"]):
            continue
        if L.get("asset:" + r["aid"]) is None:
            e = L.add("asset", r["aid"], r.get("asset"), None, cos=[pyr_co.get(r.get("co"))], mod=r.get("mod"))
            if r.get("asset") and len(r["asset"]) <= 40:
                L.alias(e, r["asset"], names.latin_type(r["asset"]) if not is_cjk(r["asset"]) else "name_zh", "金字塔:pipeline")

    # ---------- 种子 ----------
    seed = load(PENDING)
    report["seed_missing"] = names.apply_seed(L, seed)

    # ---------- 去重 1：公司按全名并 ----------
    def pref(eid):
        i = eid.split(":", 1)[1]
        return 2 if i.startswith("p-") else 1 if i.startswith("t-") else 0
    cos = [e for e in L.ent.values() if e["k"] == "co"]
    full = defaultdict(set)
    for e in cos:
        for t, typ, srcs in e["al"]:
            if typ in ("name_zh", "name_en") and not any("变体" in s for s in srcs):
                full[key(t)].add(e["eid"])
    for k, ids in sorted(full.items()):
        ids = [i for i in ids if L.get(i)]
        ids = sorted({L.get(i)["eid"] for i in ids}, key=lambda i: (pref(i), i))
        if len(ids) > 1 and sum(pref(i) == 0 for i in ids) <= 1:
            for d in ids[1:]:
                report["merges"].append(["公司全名一致", ids[0], d, k])
                L.merge(ids[0], d)

    # ---------- 去重 2：资产 → 药物库；同 INN 资产合并 ----------
    def strong_keys(e, types=("inn", "brand", "code", "name_en")):
        out = set()
        for t, typ, srcs in e["al"]:
            k = key(t)
            if typ in types and len(k) >= 5 and not any("变体" in s for s in srcs):
                out.add((k, typ))
        return out
    def is_combo(e):
        inns = set()
        for t, typ, srcs in e["al"]:
            if re.search(r"[+＋]| and |、", t) and typ not in ("abbr", "nick"):
                return True
            if typ == "inn" and not any("变体" in x for x in srcs):
                inns.add(key(t))
        inns = {a for a in inns if not any(a != b and a in b for b in inns)}
        return len(inns) >= 2
    COMBO = {e["eid"] for e in L.ent.values() if e["k"] == "drug" and is_combo(e)}
    report["notes"].append("组合药 %d 个：单个成分的资产不并进去" % len(COMBO))
    drug_by_key = defaultdict(set)
    for e in L.ent.values():
        if e["k"] == "drug" and not e["id"].startswith("reg_") and e["eid"] not in COMBO:
            for k, typ in strong_keys(e, ("inn", "brand", "code", "name_en", "symbol")):
                drug_by_key[k].add(e["eid"])
    for e in [x for x in L.ent.values() if x["k"] == "asset"]:
        if L.get(e["eid"]) is not e:
            continue
        cands = Counter()
        for k, typ in strong_keys(e):
            for d in drug_by_key.get(k, ()):
                cands[d] += 2 if typ in ("inn", "code") else 1
        if len(cands) == 1:
            d = next(iter(cands))
            report["merges"].append(["资产连到药物库", d, e["eid"], e["n"]])
            dcos = L.get(d).setdefault("cos", [])
            for c in e.get("cos") or []:
                if c and c not in dcos:
                    dcos.append(c)
            L.merge(d, e["eid"])
        elif len(cands) > 1:
            report["dupes"].append(["资产对上多个药", e["eid"], sorted(cands)])
    inn_assets = defaultdict(list)
    for e in L.ent.values():
        if e["k"] == "asset":
            for k, typ in strong_keys(e, ("inn",)):
                inn_assets[k].append(e["eid"])
    for k, ids in inn_assets.items():
        ids = sorted({L.get(i)["eid"] for i in ids if L.get(i)})
        if len(ids) > 1:
            keep = ids[0]
            for d in ids[1:]:
                kc = L.get(keep).setdefault("cos", [])
                for c in L.get(d).get("cos") or []:
                    if c and c not in kc:
                        kc.append(c)
                report["merges"].append(["合作方同一个 INN", keep, d, k])
                L.merge(keep, d)
    # 药物库内部同名（只报告，不自动并：可能是不同剂型 / 方案）
    dk = defaultdict(set)
    for e in L.ent.values():
        if e["k"] == "drug" and not e["id"].startswith("reg_") and e["eid"] not in COMBO:
            for k, typ in strong_keys(e, ("inn", "code")):
                dk[k].add(e["eid"])
    for k, ids in sorted(dk.items()):
        if len(ids) > 1:
            report["dupes"].append(["药物库里同一个名字有几条", k, sorted(ids)])

    # ---------- 属性 ----------
    cdrug = cat["drugs"]
    pdrug = {d["id"]: d for d in P("drugs.json")}
    tick2co = {}
    for e in L.ent.values():
        if e["k"] == "co" and e["links"].get("cat"):
            tick2co[e["links"]["cat"]] = e["eid"]
    def co_of_ticker(t):
        e = L.get(tick2co.get(t, "")) if t in tick2co else None
        return e["eid"] if e else None
    for e in L.ent.values():
        if e["k"] != "drug":
            continue
        c, p = cdrug.get(e["id"], {}), pdrug.get(e["id"], {})
        e["tg"] = sorted(set(c.get("tg") or []) | set(p.get("targets") or []))
        e["cls"] = c.get("m") or ""
        e["mod"] = p.get("mod") or e.get("mod") or ""
        e["oral"] = "tablet" in (p.get("techs") or [])
        e["dis"] = sorted({i[0] for i in c.get("i", [])} | {i["dis"] for i in p.get("inds", [])})
        e["subs"] = sorted({i[1] for i in c.get("i", []) if i[1]} | {i.get("sub") for i in p.get("inds", []) if i.get("sub")})
        cs = [co_of_ticker(t) for t in c.get("t", [])] + [L.get(x)["eid"] if L.get(x) else None for x in (e.get("cos") or [])]
        e["cos"] = sorted({x for x in cs if x})

    # 管线描述里的靶点 → 资产也能进「一组」
    tgt_keys = {}
    for e in L.ent.values():
        if e["k"] == "tgt":
            for t, typ, _ in e["al"]:
                if typ in ("symbol", "abbr") and len(key(t)) >= 3:
                    tgt_keys[t] = e["eid"]
    tgt_re = [(re.compile(r"(?<![A-Za-z0-9])" + re.escape(t) + r"(?![A-Za-z0-9])", re.I), eid) for t, eid in tgt_keys.items()]
    MOD_TEXT = [("adc", re.compile(r"antibody[- ]drug conjugate|\bADC\b", re.I)), ("sirna", re.compile(r"siRNA|RNAi", re.I)), ("cell", re.compile(r"CAR[- ]?T|cell therapy", re.I)), ("gene", re.compile(r"gene therapy|gene editing", re.I))]

    # ---------- 管线行 ----------
    pipe = []
    asset_tg = defaultdict(set)
    for r in P("pipeline.json"):
        e = L.get("drug:" + r["drug"]) if r.get("drug") else None
        e = e or L.get("asset:" + r["aid"])
        if e is None:
            continue
        txt = " ".join(filter(None, [r.get("mech"), r.get("ind")]))
        for rx, tid in tgt_re:
            if r.get("mech") and rx.search(r["mech"]):
                asset_tg[e["eid"]].add(tid)
        pipe.append([e["eid"], pyr_co.get(r["co"]) and L.get(pyr_co.get(r["co"]))["eid"], r.get("ind", "")[:140], r.get("dis") or "", r["phase"], r.get("status", ""),
                     ",".join(r.get("regions") or []), r.get("first", ""), r.get("last", ""), [[h[0], h[1]] for h in r.get("hist", [])][-6:], (r.get("src") or {}).get("url", "")])
    for eid, tg in asset_tg.items():
        e = L.get(eid)
        if e["k"] == "asset":
            e["tg"] = sorted(set(e.get("tg") or []) | {t.split(":", 1)[1] for t in tg})
            e["tg_from"] = "管线描述"
    for e in L.ent.values():
        if e["k"] == "asset":
            e["cos"] = sorted({L.get(c)["eid"] for c in (e.get("cos") or []) if c and L.get(c)})

    inds = []
    for i in P("indications.json"):
        e = L.get("drug:" + i["drug"])
        if not e:
            continue
        inds.append([e["eid"], i.get("dis", ""), i.get("setting", ""), (i.get("population") or "")[:80],
                     (i.get("us") or {}).get("status", ""), (i.get("us") or {}).get("date", ""), (i.get("cn") or {}).get("status", ""), (i.get("cn") or {}).get("date", "")])

    # ---------- 销售：看板 data/<公司>/segments.csv 的产品拆分，按报表里的产品名认药 ----------

    IX = names.Index(L)
    def resolve_item(texts, co):
        cand = []
        for txt in texts:
            if not txt:
                continue
            for i in IX.by_key.get(key(txt), []):
                eid = IX.rows[i][1]
                if L.ent[eid]["k"] in ("drug", "asset") and eid not in cand:
                    cand.append(eid)
        if len(cand) > 1 and co:
            own = [c for c in cand if co in (L.ent[c].get("cos") or [])]
            cand = own or cand
        return cand
    sales = []
    report["translation"] = []
    for f in sorted(glob.glob(os.path.join(data_root or os.path.join(root, "data"), "*", "segments.csv"))):
        dash = os.path.basename(os.path.dirname(f))
        co = L.get("co:" + dash)
        co = co["eid"] if co else None
        series = defaultdict(lambda: defaultdict(dict))   # member -> per -> {label: value}
        meta = {}
        with open(f, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["axis"] != "product" or not r["value"]:
                    continue
                fp = r["fiscal_period"]
                per = "Q" if fp.startswith("Q") else "H" if fp.startswith("H") else "Y" if fp == "FY" else None
                if not per or (per == "Q" and r.get("months") not in ("3", "")):
                    continue
                label = r["fiscal_year"] + (fp if per != "Y" else "")
                try:
                    series[r["member"]][per][label] = float(r["value"])
                except ValueError:
                    continue
                meta[r["member"]] = (r["name_en"], public_zh(r), r["group"], r["currency"])
        for m, byper in series.items():
            per = "Q" if len(byper.get("Q", {})) >= 4 else "H" if len(byper.get("H", {})) >= 2 else "Y" if byper.get("Y") else next(iter(byper))
            pts = byper[per]
            labels = sorted(pts)[-12:]
            en, zh, grp, ccy = meta[m]
            cand = resolve_item([m, en], co)
            cz = resolve_item([zh], co) if zh else []
            if cand and cz and set(cz) != set(cand) and not (set(cz) & set(cand)):
                report["translation"].append([dash, en, zh, cand, cz])
            if not cand and cz:
                cand = cz
            v = [pts[x] for x in labels]
            row = {"co": co, "t": dash, "item": en or m, "zh": zh, "g": grp, "ccy": ccy, "per": per, "p": labels, "v": v,
                   "e": cand[0] if len(cand) == 1 else None, "amb": cand if len(cand) > 1 else None}
            sales.append(row)
            if not row["e"]:
                last = sum(v[-4:]) if per == "Q" else sum(v[-2:]) if per == "H" else v[-1]
                report["sales_unmapped"].append([dash, (en or m) + (" / " + zh if zh and zh != en else ""), round(last, 1), ccy, cand])

    # ---------- 催化剂事件 / 结果 / 交易 ----------
    ev = []
    for x in cat["events"]:
        if not x.get("s"):
            continue
        d = x.get("drug")
        eid = L.get("drug:" + d)["eid"] if d and L.get("drug:" + d) else None
        own = [co_of_ticker(z["t"]) for z in (x.get("ex") or []) if z.get("k") in ("own", "partner")]
        ev.append([x["id"], x.get("title", ""), x["s"], x.get("e") or x["s"], x.get("p", ""), x.get("cat", ""), x.get("kind", ""), eid, x.get("dis") or "",
                   sorted({o for o in own if o}), 1 if x.get("past") else 0, x.get("res") or "", (x.get("rt") or "")[:160], x.get("grade", ""), x.get("rk") or "", x.get("q") or ""])
    res = {}
    for k, r in cat["results"].items():
        res[k] = {"tn": r.get("tn"), "dis": r.get("dis"), "v": (r.get("verdict") or {}).get("t") if isinstance(r.get("verdict"), dict) else r.get("verdict"),
                  "pr": [[p.get("ep"), p.get("arm"), p.get("ctrl"), p.get("unit"), p.get("hr"), p.get("lo"), p.get("hi"), p.get("met")] for p in r.get("primary") or []]}
    deals = []
    for dl in P("deals.json"):
        e = L.get("drug:" + dl["drug"]) if dl.get("drug") else None
        deals.append({"e": e["eid"] if e else None, "type": dl.get("type"), "licensor": dl.get("licensor"), "licensee": dl.get("licensee"), "date": dl.get("date"),
                      "terr": dl.get("territory"), "src": ((dl.get("sources") or [{}])[0]).get("url"), "up": dl.get("upfront"), "total": dl.get("total"), "ccy": dl.get("currency")})

    # ---------- 机制类 / 形态 / 方面词 ----------
    mech = load(os.path.join(root, "catalyst/data/mech.json"))
    for c in mech["classes"]:
        if c["id"] == "other":
            continue
        e = L.add("cls", c["id"], c["name"], c.get("short"))
        L.alias(e, c["name"], "name_zh", "催化剂:mech")
        L.alias(e, c.get("short"), "abbr", "催化剂:mech")
    MODS = {"adc": ("ADC（抗体偶联药物）", ["ADC", "抗体偶联", "抗体偶联药物", "antibody-drug conjugate"]), "sm": ("小分子", ["小分子", "small molecule"]),
            "ab": ("抗体", ["单抗", "抗体", "双抗", "antibody"]), "na": ("小核酸（siRNA / ASO）", ["siRNA", "小核酸", "ASO", "RNAi"]),
            "mrna": ("mRNA", ["mRNA"]), "cell": ("细胞疗法", ["细胞疗法", "CAR-T", "cell therapy"]), "gene": ("基因疗法", ["基因疗法", "基因编辑", "gene therapy"]),
            "pep": ("多肽", ["多肽", "peptide"]), "oral": ("口服", ["口服", "oral", "片剂"])}
    for mid, (n, al) in MODS.items():
        e = L.add("mod", mid, n)
        for a in al:
            L.alias(e, a, "abbr", "形态词表")

    ents = []
    for e in L.ent.values():
        def ty(typ, srcs):
            if all("+拆分" in x for x in srcs) and typ not in ("inn", "code"):
                return "part"
            return typ
        o = {"i": e["eid"], "n": e["n"], "en": e["en"], "a": [[t, ty(typ, srcs)] + ([1] if all(x.startswith("待核:") for x in srcs) else []) for t, typ, srcs in e["al"]], "s": sorted(e["src"])}
        if e["eid"] in COMBO:
            e["combo"] = 1
        for f in ("ph", "tg", "cls", "mod", "oral", "dis", "subs", "cos", "parent", "area", "nct", "drug", "tg_from", "combo"):
            if e.get(f) not in (None, "", [], False):
                o[f] = e[f]
        if e["links"]:
            o["L"] = e["links"]
        ents.append(o)
    um_sorted = sorted(report["sales_unmapped"], key=lambda x: -(x[2] or 0))
    health = {"merges": report["merges"], "dupes": report["dupes"], "coll": [[k, ids] for k, ids in L.collisions()][:200],
              "sales_um": um_sorted[:80], "translation": report["translation"], "n_sales": len(sales), "n_sales_ok": sum(1 for x in sales if x["e"]), "notes": report["notes"]}
    bundle = {"health": health, "asof": cat["meta"]["asof"], "ents": ents, "redirect": L.redirect, "pipe": pipe, "inds": inds, "sales": sales, "ev": ev, "res": res, "deals": deals,
              "dashpage": {e["eid"]: cat["fin"][t].get("page") for t, e in ((t, L.get(tick2co.get(t, ""))) for t in cat["fin"]) if e and cat["fin"][t].get("page")}}

    report["counts"] = dict(Counter(e["k"] for e in L.ent.values()))
    report["aliases"] = sum(len(e["al"]) for e in L.ent.values())
    report["collisions"] = [[k, ids] for k, ids in L.collisions()]
    report["sales_items"] = {"mapped": sum(1 for x in sales if x["e"]), "all": len(sales)}
    return bundle, report


def light_names(bundle):
    """入口用的轻量名录：只要对象、叫法和最少的属性。"""
    keep = ("ph", "cos", "parent", "L")
    return {"asof": bundle["asof"], "redirect": bundle["redirect"],
            "ents": [dict({"i": e["i"], "n": e["n"], "en": e["en"], "a": e["a"]}, **{k: e[k] for k in keep if k in e}) for e in bundle["ents"]]}


def build(root, out_dir, data_root=None):
    """生成 out_dir（通常是 _site/search）。返回 {"pages": [...], "counts": {...}, "bytes": n} 或 {"error": ...}。"""
    try:
        bundle, report = make_bundle(root, data_root)
    except Exception as ex:  # 一个模块的数据读不到不能拖垮整个网站
        return {"error": "检索数据没生成：%s: %s" % (type(ex).__name__, ex)}
    os.makedirs(out_dir, exist_ok=True)
    for name, obj in (("bundle.json", bundle), ("names.json", light_names(bundle))):
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(out_dir, "health.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1, default=list)
    shutil.copyfile(os.path.join(HERE, "web", "widget.js"), os.path.join(out_dir, "widget.js"))
    with open(os.path.join(HERE, "web", "index.html"), encoding="utf-8") as f:
        page = f.read()
    theme = os.path.join(root, "agent", "web", "theme.css")
    if os.path.exists(theme):
        with open(theme, encoding="utf-8") as f:
            page = page.replace("/*THEME*/", f.read())
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    size = sum(os.path.getsize(os.path.join(out_dir, n)) for n in os.listdir(out_dir))
    return {"pages": ["search/index.html"], "bytes": size, "counts": report["counts"], "aliases": report["aliases"],
            "sales": report["sales_items"], "merges": len(report["merges"]), "dupes": len(report["dupes"])}


def inject_widget(out_dir, site_root):
    """给 site_root 下每个 .html 页面加上检索入口（右下角按钮，Ctrl/⌘+K 打开）。已经有的不重复加。返回加了几个。"""
    n = 0
    tag = '<script src="%swidget.js" defer data-yc-search></script>'
    skip = os.path.abspath(out_dir)
    for dirpath, _dirs, files in os.walk(site_root):
        if os.path.abspath(dirpath).startswith(skip):
            continue                                   # 检索页自己有输入框
        for fn in files:
            if not fn.endswith(".html"):
                continue
            p = os.path.join(dirpath, fn)
            with open(p, encoding="utf-8") as f:
                s = f.read()
            if "data-yc-search" in s or "</body>" not in s:
                continue
            rel = os.path.relpath(out_dir, dirpath).replace(os.sep, "/") + "/"
            i = s.rfind("</body>")
            s = s[:i] + (tag % rel) + "\n" + s[i:]
            with open(p, "w", encoding="utf-8") as f:
                f.write(s)
            n += 1
    return n


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="生成检索页")
    ap.add_argument("--root", default=".")
    ap.add_argument("--out", default="_site/search")
    a = ap.parse_args(argv)
    info = build(a.root, a.out)
    print(json.dumps(info, ensure_ascii=False))
    return 1 if info.get("error") else 0


if __name__ == "__main__":
    sys.exit(main())
