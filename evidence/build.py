"""临床证据页（/evidence/）：常见癌种、肥胖、2 型糖尿病、心衰、MASH 的临床结果，按“能不能比”组织。

数据在 evidence/data/<疾病>.json，一个疾病一个文件，两种看法：
- wall（证据墙）：按人群格子分；随机试验画 HR 森林图，选一个参照后自动找共同对照做锚定间接比较（Bucher 法），
  单臂线索只和水位比（二项分布漏斗）；用在肿瘤和心衰。
- board（同口径比较台）：同一个连续终点（体重、HbA1c、活检应答率），只在同一估计口径、同一读数方式下比；
  用在肥胖、2 型糖尿病、MASH。

非小细胞肺癌的试验不在这里另抄，从疾病金字塔（disease_pyramid/data/trials.json、regimens.json）读出，
只读不改；金字塔的数据只能用它自己的 pyr.py 改。

check() 做确定性核对：每个数都要有来源键、来源键都要存在、HR 区间要包住点估计、格子和方案要能对上……
不过就不生成页面（site.py 记进报告的“网页”部分，不影响别的模块）。只用标准库。
"""
import html
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ORDER = ("nsclc", "breast", "crc", "gastric", "hcc", "prostate", "pdac", "obesity", "t2d", "hf", "mash")
GROUPS = (("onc", "肿瘤", "Oncology"), ("met", "代谢", "Metabolic"), ("cv", "心血管与肝", "Cardio-hepatic"))
REGION = {"cn": "中国", "global": "全球"}


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ---------------- 从疾病金字塔读非小细胞肺癌 ----------------
def _pop_tags(t):
    c = t.get("cells") or {}
    out = []
    hist = c.get("hist") or []
    if hist == ["nsq"]:
        out.append("非鳞")
    elif hist == ["sq"]:
        out.append("鳞癌")
    pd = sorted(c.get("pdl1") or [])
    if pd == ["high"]:
        out.append("PD-L1 高表达")
    elif pd == ["high", "low"]:
        out.append("PD-L1 ≥1%")
    if (c.get("met") or []) == ["pos"]:
        out.append("MET 阳性")
    if (c.get("cns") or []) == ["yes"]:
        out.append("伴脑转移")
    elif (c.get("cns") or []) == ["no"]:
        out.append("排除脑转移")
    return out


def _host(url):
    m = re.match(r"https?://([^/]+)", url or "")
    return (m.group(1) if m else url).replace("www.", "")


def import_pyramid(root, disease):
    """按 disease["import"]["map"] 把金字塔里有终点数据的 III 期试验转成证据墙的 trials。"""
    spec = disease.get("import") or {}
    if spec.get("from") != "pyramid":
        return disease
    base = os.path.join(root, "disease_pyramid", "data")
    trials = _load(os.path.join(base, "trials.json"))
    regs = {r["id"]: r for r in _load(os.path.join(base, "regimens.json")) if isinstance(r, dict) and "id" in r}
    rx, out, src = dict(disease.get("rx") or {}), [], dict(disease.get("src") or {})
    for m in spec.get("map", []):
        for t in trials:
            if t.get("sub") != m["sub"] or t.get("setting") != m["setting"] or t.get("phase") != "p3":
                continue
            if not t.get("endpoints") or not t.get("arm_rx") or not t.get("ctrl_rx"):
                continue
            ep = {}
            for e in t["endpoints"]:
                k = {"OS": "os", "PFS": "pfs"}.get((e.get("name") or "").upper())
                if not k or k in ep:
                    continue
                d = {"v": e.get("arm"), "c": e.get("control"), "hr": e.get("hr"), "lo": e.get("ci_lo"), "hi": e.get("ci_hi")}
                if e.get("note"):
                    d["note"] = e["note"]
                ep[k] = {kk: vv for kk, vv in d.items() if vv is not None}
            if not ep:
                continue
            keys = []
            for i, s in enumerate(t.get("sources") or []):
                key = "py_%s_%d" % (t["id"], i)
                src[key] = ["%s · %s" % (t.get("name"), _host(s.get("url"))), s.get("url"), "A" if t.get("conf") == "A" else "B"]
                keys.append(key)
            for r in (t["arm_rx"], t["ctrl_rx"]):
                if r not in rx:
                    rx[r] = regs.get(r, {}).get("name") or r
            flags = []
            if t.get("status") == "negative":
                flags.append("主要终点未达到")
            if t.get("comparator"):
                flags.append("对照原文：%s" % t["comparator"])
            row = {"id": t["id"], "n": t.get("name") or t["id"], "cell": m["cell"], "a": t["arm_rx"], "c": t["ctrl_rx"],
                   "np": t.get("n"), "year": int(str(t["readout"])[:4]) if t.get("readout") else None,
                   "region": REGION.get(t.get("region"), t.get("region") or "未录"), "design": t.get("design") or "随机",
                   "ep": ep, "pop": _pop_tags(t) + (["中国"] if t.get("region") == "cn" else []),
                   "popnote": t.get("population"), "flags": flags, "src": keys, "from": "pyramid",
                   "checked": t.get("checked")}
            out.append({k: v for k, v in row.items() if v not in (None, [], "")})
    d = dict(disease)
    d["trials"] = list(disease.get("trials") or []) + out
    d["rx"], d["src"] = rx, src
    return d


# ---------------- 确定性核对 ----------------
def check(d):
    """返回问题列表；空表示通过。"""
    errs = []
    did = d.get("id", "?")
    src = d.get("src") or {}

    def need_src(where, keys):
        if not keys:
            errs.append("%s：没有来源" % where)
        for k in keys or []:
            if k not in src:
                errs.append("%s：来源键 %s 不存在" % (where, k))
    for k, s in src.items():
        if not (isinstance(s, list) and len(s) == 3 and str(s[1]).startswith("http") and s[2] in ("A", "B")):
            errs.append("%s：来源 %s 格式不对（[标题, 网址, A/B]）" % (did, k))
    if d.get("view") == "wall":
        cells = {c["k"] for c in d.get("cells", [])}
        for c in d.get("cells", []):
            w = c.get("water")
            if w:
                need_src("%s 格子 %s 的水位" % (did, c["k"]), w.get("src"))
        for t in d.get("trials", []):
            where = "%s/%s" % (did, t.get("id"))
            tc = t.get("cells") or ([t["cell"]] if t.get("cell") else [])
            if not tc or any(x not in cells for x in tc):
                errs.append("%s：格子 %s 对不上" % (where, tc))
            for r in (t.get("a"), t.get("c")):
                if r not in (d.get("rx") or {}):
                    errs.append("%s：方案 %s 没有名字" % (where, r))
            need_src(where, t.get("src"))
            for ek, e in (t.get("ep") or {}).items():
                if ek not in (d.get("eps") or {}) and ek != "orr":
                    errs.append("%s：终点 %s 没有登记" % (where, ek))
                hr, lo, hi = e.get("hr"), e.get("lo"), e.get("hi")
                if hr is not None and not (0 < hr < 10):
                    errs.append("%s：%s 的 HR %s 不合理" % (where, ek, hr))
                if lo is not None and hi is not None and hr is not None and not (lo <= hr <= hi):
                    errs.append("%s：%s 的区间 %s–%s 没有包住 HR %s" % (where, ek, lo, hi, hr))
        for p in d.get("pend", []):
            need_src("%s/%s" % (did, p.get("id")), p.get("src"))
        for c in d.get("clues", []):
            need_src("%s/%s" % (did, c.get("id")), c.get("src"))
            for r in c.get("reads", []):
                need_src("%s/%s 的读出" % (did, c.get("id")), r.get("src"))
                o = (r.get("ep") or {}).get("orr")
                if o and not (0 <= o["v"] <= 100):
                    errs.append("%s/%s：缓解率 %s 超出 0–100" % (did, c.get("id"), o["v"]))
        ids = {x["id"] for x in d.get("trials", []) + d.get("pend", []) + d.get("clues", [])}
        for k, v in (d.get("feeds") or {}).items():
            if k not in ids or v[0] not in ids:
                errs.append("%s：线索对应 %s → %s 有一端不存在" % (did, k, v[0]))
    elif d.get("view") == "board":
        eps, ests, pops = d.get("eps") or {}, d.get("ests") or {}, d.get("pops") or {}
        rows = {r["id"]: r for r in d.get("rows", [])}
        for p, rid in (d.get("ref") or {}).items():
            if rid not in rows or p not in pops:
                errs.append("%s：默认参照 %s/%s 不存在" % (did, p, rid))
        for r in d.get("rows", []):
            where = "%s/%s" % (did, r["id"])
            need_src(where, r.get("src"))
            if r.get("pop") not in pops:
                errs.append("%s：人群 %s 没有登记" % (where, r.get("pop")))
            for ek, byest in (r.get("v") or {}).items():
                if ek not in eps:
                    errs.append("%s：终点 %s 没有登记" % (where, ek))
                for est, pair in byest.items():
                    if est not in ests:
                        errs.append("%s：估计口径 %s 没有登记" % (where, est))
                    if not (isinstance(pair, list) and len(pair) == 2):
                        errs.append("%s：%s/%s 要写成 [药物组, 安慰剂]" % (where, ek, est))
            for ek, byest in (r.get("adj") or {}).items():
                for est in byest:
                    if est not in ests:
                        errs.append("%s：扣安慰剂值的口径 %s 没有登记" % (where, est))
        for h in d.get("h2h", []):
            need_src("%s/%s" % (did, h["id"]), h.get("src"))
        for a, b in d.get("links", []):
            if a not in rows or b not in rows:
                errs.append("%s：II→III 连线 %s→%s 有一端不存在" % (did, a, b))
    else:
        errs.append("%s：view 只能是 wall 或 board" % did)
    return errs


def load_all(root, data_dir=None):
    """读全部疾病（金字塔导入后）；返回 (按 ORDER 排好的疾病列表, 问题列表)。"""
    data_dir = data_dir or os.path.join(HERE, "data")
    ds, errs = [], []
    names = [f[:-5] for f in os.listdir(data_dir) if f.endswith(".json")]
    for n in sorted(names, key=lambda x: (ORDER.index(x) if x in ORDER else 99, x)):
        d = _load(os.path.join(data_dir, n + ".json"))
        if d.get("id") != n:
            errs.append("%s.json：id 应为 %s" % (n, n))
        try:
            d = import_pyramid(root, d)
        except (OSError, ValueError, KeyError) as e:
            errs.append("%s：从金字塔读试验失败 %s" % (n, e))
            continue
        errs += check(d)
        ds.append(d)
    return ds, errs


def render(root, diseases, updated=""):
    web = os.path.join(HERE, "web")
    with open(os.path.join(root, "agent", "web", "theme.css"), encoding="utf-8") as f:
        theme = f.read()
    with open(os.path.join(web, "evidence.css"), encoding="utf-8") as f:
        css = f.read()
    with open(os.path.join(web, "app.js"), encoding="utf-8") as f:
        js = f.read()
    with open(os.path.join(web, "index.html"), encoding="utf-8") as f:
        page = f.read()
    data = {"d": diseases, "groups": [list(g) for g in GROUPS], "updated": updated}
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    n_trials = sum(len(d.get("trials", [])) + len(d.get("rows", [])) + len(d.get("clues", [])) + len(d.get("h2h", [])) for d in diseases)
    return (page.replace("{{css}}", theme + css).replace("{{js}}", js).replace("{{data}}", blob)
            .replace("{{n_dis}}", str(len(diseases))).replace("{{n_trials}}", str(n_trials))
            .replace("{{updated}}", html.escape(updated or "")))


def build(root, out_dir, updated=""):
    """生成 out_dir/index.html。返回 {"bytes": n} 或 {"error": 文字}。"""
    if not updated:
        import datetime
        updated = datetime.date.today().isoformat()
    try:
        ds, errs = load_all(root)
    except (OSError, ValueError) as e:
        return {"error": str(e)}
    if errs:
        return {"error": "；".join(errs[:6]) + ("（共 %d 处）" % len(errs) if len(errs) > 6 else "")}
    doc = render(root, ds, updated)
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "index.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc)
    return {"bytes": len(doc.encode("utf-8")), "diseases": len(ds)}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="生成临床证据页 / 核对数据")
    ap.add_argument("cmd", choices=("check", "build"))
    ap.add_argument("--out", default=os.path.join("_site", "evidence"))
    a = ap.parse_args()
    ROOT = os.path.dirname(HERE)
    if a.cmd == "check":
        ds, errs = load_all(ROOT)
        for e in errs:
            print("✗", e)
        print("%d 个疾病，%d 处问题" % (len(ds), len(errs)))
        raise SystemExit(1 if errs else 0)
    r = build(ROOT, a.out)
    print(r)
    raise SystemExit(1 if r.get("error") else 0)
