"""全景页（/hub/）：把整个仓库里同一家公司、同一个药物、同一项技术、同一种疾病连到一起。

五个模块各有自己的数据：
- 财务看板（companies/registry.json + data/<公司>/，看板 id，例如 lly）；
- 疾病金字塔与临床竞争页（disease_pyramid/，通过 `pyr.py export-hub` 导出，不直接读它的 data/）；
- 药城统一空间 v7、空间盒子与技术树 v6（yaocheng/v7、v6 的 data.json）。
金字塔、统一空间、空间盒子共用一套 id（来自同一个数据包，例如 az、gefitinib、sbdd）；看板的公司 id 不同，
对照表只登记确认是同一家公司的：disease_pyramid/config/dashboard_links.json + yaocheng/config/dashboard_links.json。

全景页的键是“类型/id”：co/az、drug/gefitinib、tech/sbdd、dis/nsclc、mat/resin、tgt/egfr。共用 id 的实体直接用那个 id；
只在看板里的公司用看板 id（和共用 id 撞名时加前缀 d-）。

build_index() 生成两样东西：页面数据（每个实体的名字、各模块里的概况和跳转、相关实体）和给各模块的跳转表
（金字塔、统一空间、空间盒子据此显示“在整个项目里看”）。财务数字只从统一格式数据算出，不写死。
"""
import json
import os
import subprocess
import sys
import tempfile

PYRAMID_DIR = "disease_pyramid"
YAOCHENG_DIR = "yaocheng"
KINDS = ("co", "drug", "tech", "dis", "mat", "tgt")
MODULES = ("hub_m_dash", "hub_m_pyr", "hub_m_clin", "hub_m_space", "hub_m_box", "hub_m_tree")


# ---------------- 读各模块的数据 ----------------
def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def pyramid_feed(root):
    """运行金字塔自己的导出命令（子进程，标准库），返回 dict；出错返回 {"error": ...}。"""
    d = os.path.join(root, PYRAMID_DIR)
    if not os.path.exists(os.path.join(d, "pyr.py")):
        return {"error": "仓库里没有 %s/" % PYRAMID_DIR}
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "hub_feed.json")
        try:
            r = subprocess.run([sys.executable, os.path.join(d, "pyr.py"), "export-hub", "--out", out, "--quiet"],
                               cwd=d, capture_output=True, text=True, timeout=300)
        except (OSError, subprocess.SubprocessError) as e:
            return {"error": str(e)}
        if r.returncode != 0 or not os.path.exists(out):
            return {"error": (r.stderr or r.stdout or "").strip()[-400:] or "pyr.py export-hub 返回 %d" % r.returncode}
        return _load(out)


def yaocheng_data(root):
    """(v7, v6)；缺哪个就是 None。"""
    out = []
    for v in ("v7", "v6"):
        p = os.path.join(root, YAOCHENG_DIR, v, "data.json")
        out.append(_load(p) if os.path.exists(p) else None)
    return tuple(out)


def link_table(root):
    """共用公司 id → 看板公司 id（两张对照表合并）。返回 (表, 问题)。"""
    table, problems = {}, []
    for p in (os.path.join(root, PYRAMID_DIR, "config", "dashboard_links.json"),
              os.path.join(root, YAOCHENG_DIR, "config", "dashboard_links.json")):
        if not os.path.exists(p):
            continue
        for pid, rid in sorted(_load(p).get("companies", {}).items()):
            if table.get(pid, rid) != rid:
                problems.append("公司对照表冲突：%s 同时对应 %s 和 %s" % (pid, table[pid], rid))
                continue
            table[pid] = rid
    seen = {}
    for pid, rid in sorted(table.items()):
        if rid in seen:
            problems.append("公司对照表里 %s 和 %s 都对应看板的 %s；全景页只用 %s" % (seen[rid], pid, rid, seen[rid]))
        else:
            seen[rid] = pid
    return table, problems


def company_keys(root, reg, feed, v7, v6):
    """看板公司 id → 全景页键。公司页面生成前就要知道（公司页顶部有“在整个项目里看”）。"""
    table, _ = link_table(root)
    shared = set()
    if feed and not feed.get("error"):
        shared |= {c["id"] for c in feed.get("companies", [])}
    if v7:
        shared |= {c["id"] for c in v7["cos"]}
    if v6:
        shared |= set(v6["cos"])
    by_rid = {}
    for pid, rid in sorted(table.items()):
        if pid in shared:
            by_rid.setdefault(rid, pid)
    out = {}
    for co in reg["companies"]:
        if co.get("status") == "removed":
            continue
        rid = co["id"]
        pid = by_rid.get(rid)
        out[rid] = "co/" + (pid if pid else ("d-" + rid if rid in shared else rid))
    return out


# ---------------- 拼实体 ----------------
class Index:
    def __init__(self):
        self.ent = {}
        self.trials = {}

    def get(self, kind, id_, name=None, en=None):
        key = "%s/%s" % (kind, id_)
        e = self.ent.get(key)
        if e is None:
            e = self.ent[key] = {"k": kind, "id": id_, "n": name or id_, "mods": [], "rel": {}}
        if name and e["n"] == id_:
            e["n"] = name
        if en and not e.get("en") and en != e["n"]:
            e["en"] = en
        return e

    def has(self, kind, id_):
        return ("%s/%s" % (kind, id_)) in self.ent

    def alias(self, e, name):
        if name and name != e["n"] and name != e.get("en") and name not in e.setdefault("al", []):
            e["al"].append(name)

    def rel(self, e, kind, id_):
        if not id_:
            return
        key = "%s/%s" % (kind, id_)
        if key == "%s/%s" % (e["k"], e["id"]):
            return
        lst = e["rel"].setdefault(kind, [])
        if key not in lst:
            lst.append(key)

    def mod(self, e, m, href=None, rows=None, links=None, note=None):
        """一个模块里的概况：m 是模块（hub_m_*），rows = [[标签键, 值, 类型(text/int/money/pct), 币种]]，links = [[标签键, 网址]]。"""
        x = {"m": m}
        if href:
            x["href"] = href
        rows = [r for r in (rows or []) if r[1] not in (None, "", [], 0) or (len(r) > 2 and r[2] == "pct" and r[1] is not None)]
        if rows:
            x["rows"] = rows
        if links:
            x["links"] = links
        if note:
            x["note"] = note
        e["mods"].append(x)


def _phase_rank(feed):
    order = list((feed.get("names") or {}).get("phases", {}))
    return {p: i for i, p in enumerate(order)}


def build_index(root, reg, built, feed, v7, v6, fin, problems):
    """返回 {"entities": {键: 实体}, "maps": 给各模块的跳转表, "meta": {...}}。

    built：已生成页面的看板公司 id；fin(公司) → 首页卡片同样的最新一期数字（site.summary）；problems 收集提醒。"""
    ix = Index()
    table, pr = link_table(root)
    problems.extend(pr)
    ok_feed = bool(feed) and not feed.get("error")
    if feed and feed.get("error"):
        problems.append("全景页没有金字塔数据：%s" % feed["error"])
    F = feed if ok_feed else {}
    names = F.get("names", {})
    nm = lambda group, k: (names.get(group) or {}).get(k) or k  # noqa: E731
    maps = {"pyramid": {k: {} for k in ("c", "r", "d", "x", "t", "g")},
            "space": {k: {} for k in ("co", "drug", "tech", "mat")},
            "box": {k: {} for k in ("co", "tech")}, "dash": {}}
    al = F.get("aliases") or {}
    canon = {"drug": al.get("drug", {}), "node": al.get("node", {}), "disease": al.get("disease", {}), "company": al.get("company", {})}
    cid = lambda kind, i: canon[kind].get(i, i)  # noqa: E731

    # ---- 金字塔：公司、药物、疾病、靶点、技术、试验 ----
    deep = {d["id"] for d in F.get("diseases", []) if d.get("deep")}
    dis_href = lambda i: "../pyramid/#%s-%s" % ("d" if i in deep else "x", i)  # noqa: E731
    for d in F.get("diseases", []):
        e = ix.get("dis", d["id"], d.get("name"), d.get("en"))
        maps["pyramid"]["d" if d["id"] in deep else "x"][d["id"]] = "dis/" + d["id"]
        ix.mod(e, "hub_m_pyr", dis_href(d["id"]), [["hub_area", nm("areas", d.get("area")), "text"],
                                                   ["hub_gap", nm("gaps", d.get("gap")) if d.get("gap") else None, "text"],
                                                   ["hub_now", d.get("status"), "text"]])
        for t in d.get("techs", []):
            ix.rel(e, "tech", t)
    for g in F.get("targets", []):
        e = ix.get("tgt", g["id"], g.get("sym") or g.get("name"))
        ix.alias(e, g.get("name"))
        maps["pyramid"]["g"][g["id"]] = "tgt/" + g["id"]
        ix.mod(e, "hub_m_pyr", "../pyramid/#g-%s" % g["id"], [["hub_desc", g.get("name"), "text"], ["hub_class", nm("tclasses", g.get("cls")), "text"]])
    for n in F.get("nodes", []):
        e = ix.get("tech", n["id"], n.get("name"), n.get("en"))
        maps["pyramid"]["t"][n["id"]] = "tech/" + n["id"]
        ix.mod(e, "hub_m_pyr", "../pyramid/#t-%s" % n["id"],
               [["hub_pillar", nm("pillars", n.get("pillar")), "text"], ["hub_stage", nm("stages", n.get("stage")), "text"],
                ["hub_year", n.get("year"), "text"], ["hub_desc", n.get("desc"), "text"]])
        for p in n.get("pre", []):
            ix.rel(e, "tech", p)
    pyr_cos = {}
    for c in F.get("companies", []):
        e = ix.get("co", c["id"], c.get("name"), c.get("en"))
        maps["pyramid"]["c"][c["id"]] = "co/" + c["id"]
        pyr_cos[c["id"]] = {"e": e, "c": c, "drugs": [], "dis": set()}
    prank = _phase_rank(F)
    approved_like = {"approved", "accel"}
    drug_trials = {}
    for t in F.get("trials", []):
        for dr in [t.get("drug")] + t.get("partners", []):
            if dr:
                drug_trials.setdefault(dr, []).append(t)
    arena = {a["id"]: a for a in F.get("arenas", [])}

    def trial_row(t):
        a = t.get("arena")
        return {"n": t.get("name"), "drug": "drug/" + t["drug"] if t.get("drug") else None, "dis": "dis/" + t["dis"] if t.get("dis") else None,
                "ph": nm("trialphase", t.get("phase")), "st": t.get("status"), "stn": nm("trialstatus", t.get("status")),
                "set": nm("settings", t.get("setting")), "d": t.get("readout"),
                "a": ("../pyramid/clinical.html#niche-%s" % a) if a else None}

    for d in F.get("drugs", []):
        e = ix.get("drug", d["id"], d.get("name"), d.get("en"))
        maps["pyramid"]["r"][d["id"]] = "drug/" + d["id"]
        inds = d.get("inds", [])
        us = sum(1 for x in inds if x.get("us") in approved_like)
        cn = sum(1 for x in inds if x.get("cn") in approved_like)
        ix.mod(e, "hub_m_pyr", "../pyramid/#r-%s" % d["id"],
               [["hub_mod", nm("mods", d.get("mod")), "text"], ["hub_phase", nm("phases", d.get("phase")), "text"],
                ["hub_year", d.get("year"), "text"], ["hub_n_inds", len(inds), "int"], ["hub_us_appr", us, "int"], ["hub_cn_appr", cn, "int"]])
        for c, role in d.get("cos", []):
            ix.rel(e, "co", c)
            if c in pyr_cos:
                pyr_cos[c]["drugs"].append(d)
                pyr_cos[c]["dis"] |= set(d.get("dis", []))
        for t in d.get("techs", []):
            ix.rel(e, "tech", t)
        for g in d.get("targets", []):
            ix.rel(e, "tgt", g)
        for x in d.get("dis", []):
            ix.rel(e, "dis", x)
        ts = drug_trials.get(d["id"], [])
        if ts:
            _clinical(ix, e, ts, arena, trial_row)
    # 反向连线：疾病 ← 药物、靶点 ← 药物、技术 ← 药物 / 疾病
    for d in F.get("drugs", []):
        for x in d.get("dis", []):
            if ix.has("dis", x):
                ix.rel(ix.get("dis", x), "drug", d["id"])
        for g in d.get("targets", []):
            if ix.has("tgt", g):
                ix.rel(ix.get("tgt", g), "drug", d["id"])
        for t in d.get("techs", []):
            if ix.has("tech", t):
                ix.rel(ix.get("tech", t), "drug", d["id"])
    for dd in F.get("diseases", []):
        for t in dd.get("techs", []):
            if ix.has("tech", t):
                ix.rel(ix.get("tech", t), "dis", dd["id"])
        ts = [t for t in F.get("trials", []) if t.get("dis") == dd["id"]]
        if ts:
            _clinical(ix, ix.get("dis", dd["id"]), ts, arena, trial_row)
    for pid, x in pyr_cos.items():
        e, c, drugs = x["e"], x["c"], x["drugs"]
        appr = sum(1 for d in drugs if d.get("phase") == "approved")
        clin = sum(1 for d in drugs if d.get("phase") in ("p1", "p2", "p3", "filed"))
        ix.mod(e, "hub_m_pyr", "../pyramid/#c-%s" % pid,
               [["hub_role", nm("roletypes", c.get("roleType")), "text"], ["hub_n_drugs", len(drugs), "int"],
                ["hub_approved", appr, "int"], ["hub_clinical", clin, "int"], ["hub_n_dis", len(x["dis"]), "int"]])
        for d in sorted(drugs, key=lambda d: -prank.get(d.get("phase"), -1)):
            ix.rel(e, "drug", d["id"])
        for dd in sorted(x["dis"]):
            ix.rel(e, "dis", dd)
        ts = [t for d in drugs for t in drug_trials.get(d["id"], [])]
        if ts:
            _clinical(ix, e, list({t["id"]: t for t in ts}.values()), arena, trial_row)

    # ---- 统一空间 v7 ----
    if v7:
        lanes = {l["id"]: l["n"] for l in v7["lanes"]}
        bands = v7["bands"]
        band_of = lambda u: next((b["n"] for b in bands if b["u0"] <= u < b["u1"]), None)  # noqa: E731
        stage = v7.get("stageName", {})
        deals = {}
        for x in v7.get("deals", []):
            for k in ("a", "b"):
                if x.get(k):
                    deals.setdefault(x[k], []).append(x)
        people = {}
        for p in v7.get("people", []):
            people[p["co"]] = people.get(p["co"], 0) + 1
        rels = {}
        for r in v7.get("rels", []):
            for k in ("a", "b"):
                rels.setdefault(r[k], []).append(r)
        fam = {f["id"]: f for f in v7.get("fam", [])}
        mat_ids = {m["id"] for m in v7["mats"]}
        for c in v7["cos"]:
            e = ix.get("co", c["id"], c["n"], c.get("en"))
            maps["space"]["co"][c["id"]] = "co/" + c["id"]
            det = v7["detail"].get(c["id"]) or {}
            where = (lanes.get(c["ln"], "") + " · 产品方") if c["u"] > 1 else band_of(c["u"])
            ix.mod(e, "hub_m_space", "../space/#co.%s" % c["id"],
                   [["hub_one", det.get("one") or c.get("one"), "text"], ["hub_lane", lanes.get(c["ln"]), "text"], ["hub_band", where, "text"],
                    ["hub_city", c.get("city") or c.get("hq"), "text"], ["hub_listing", c.get("listing") or det.get("listing"), "text"],
                    ["hub_n_drugs", len(c.get("dr", [])), "int"], ["hub_n_mats", len(c.get("mt", [])), "int"],
                    ["hub_n_deals", len(deals.get(c["id"], [])), "int"], ["hub_n_people", people.get(c["id"], 0), "int"],
                    ["hub_n_rels", len(rels.get(c["id"], [])), "int"]],
                   note="公开映射据研究僧（未外核）" if rels.get(c["id"]) else None)
            for d in c.get("dr", []):
                ix.rel(e, "drug", cid("drug", d))
            for t in c.get("tx", []):
                ix.rel(e, "tech", cid("node", t))
            for m in c.get("mt", []):
                ix.rel(e, "mat", m)
            f = fam.get(c.get("fam"))
            for o in (f or {}).get("m", []):
                ix.rel(e, "co", o)
            for o in (det.get("comp") or [])[:8]:
                ix.rel(e, "co", o.get("id") if isinstance(o, dict) else o)
            for r in rels.get(c["id"], []):
                o = r["b"] if r["a"] == c["id"] else r["a"]
                ix.rel(e, "mat" if o in mat_ids else "co", o)
            for x in deals.get(c["id"], []):
                o = x["b"] if x["a"] == c["id"] else x["a"]
                if o:
                    ix.rel(e, "co", o)
        for t in v7["techs"]:
            tid = cid("node", t["id"])
            e = ix.get("tech", tid, t["n"], t.get("en"))
            maps["space"]["tech"][t["id"]] = "tech/" + tid
            dos = (v7.get("dossiers") or {}).get(t.get("dos")) if t.get("dos") else None
            ix.mod(e, "hub_m_space", "../space/#tech.%s" % t["id"],
                   [["hub_lane", lanes.get(t["ln"]), "text"], ["hub_stage", stage.get(t.get("st")), "text"],
                    ["hub_dossier", (dos or {}).get("one"), "text"], ["hub_n_mats", len(t.get("mt", [])), "int"]])
            for m in t.get("mt", []):
                ix.rel(e, "mat", m)
            for d in t.get("dr", []):
                ix.rel(e, "drug", cid("drug", d))
            for p in t.get("pre", []):
                ix.rel(e, "tech", cid("node", p))
            for p in t.get("nx", []):
                ix.rel(e, "tech", cid("node", p))
        for m in v7["mats"]:
            e = ix.get("mat", m["id"], m["n"])
            maps["space"]["mat"][m["id"]] = "mat/" + m["id"]
            ov = [s[0] for s in m.get("sup", []) if s[1] == "ov"]
            cn = [s[0] for s in m.get("sup", []) if s[1] == "cn"]
            ix.mod(e, "hub_m_space", "../space/#mat.%s" % m["id"],
                   [["hub_one", m.get("one"), "text"], ["hub_cat", m.get("cat"), "text"], ["hub_supply", m.get("stt"), "text"],
                    ["hub_lane", lanes.get(m.get("lane")), "text"], ["hub_stage", stage.get(m.get("stg")), "text"],
                    ["hub_sup_ov", len(ov), "int"], ["hub_sup_cn", len(cn), "int"]],
                   note="物料状态与供应关系主要据研究僧（未外核）与药物金字塔数据包")
            for s in ov + cn:
                ix.rel(e, "co", s)
                if ix.has("co", s):
                    ix.rel(ix.get("co", s), "mat", m["id"])
            for t in m.get("tx", []):
                ix.rel(e, "tech", cid("node", t))
        for d in v7["drugs"]:
            did = cid("drug", d["id"])
            e = ix.get("drug", did, d["n"], d.get("en"))
            maps["space"]["drug"][d["id"]] = "drug/" + did
            ix.mod(e, "hub_m_space", "../space/#drug.%s" % d["id"], [["hub_n_techs", len(d.get("techs", [])), "int"]])
            for t in d.get("techs", []):
                ix.rel(e, "tech", cid("node", t))
            for c in d.get("cos", []):
                ix.rel(e, "co", c)

    # ---- 空间盒子与技术树 v6 ----
    if v6:
        pillars = {p["id"]: p["n"] for p in v6["tree"]["pillars"]}
        for co, c in v6["cos"].items():
            e = ix.get("co", co, c.get("zh"), c.get("en"))
            maps["box"]["co"][co] = "co/" + co
            ix.mod(e, "hub_m_box", "../box/#box.%s" % co,
                   [["hub_city", c.get("hq") or c.get("city"), "text"], ["hub_listing", c.get("listing"), "text"],
                    ["hub_structure", c.get("structure"), "text"]],
                   links=[["hub_m_tree", "../box/#tree.co.%s" % co]])
        for n in v6["tree"]["nodes"]:
            tid = cid("node", n["id"])
            e = ix.get("tech", tid, n["n"], n.get("en"))
            maps["box"]["tech"][n["id"]] = "tech/" + tid
            ix.mod(e, "hub_m_tree", "../box/#tree.%s" % n["id"],
                   [["hub_pillar", pillars.get(n.get("pl")), "text"], ["hub_solved", n.get("solved"), "text"]])

    # ---- 财务看板 ----
    keys = company_keys(root, reg, feed if ok_feed else None, v7, v6)
    for co in reg["companies"]:
        if co.get("status") == "removed":
            continue
        rid = co["id"]
        kind, id_ = keys[rid].split("/", 1)
        e = ix.get(kind, id_, co["name_zh"], co["name_en"])
        ix.alias(e, co["name_zh"])
        ix.alias(e, co["name_en"])
        maps["dash"][rid] = keys[rid]
        s = fin(co) if co.get("status") in ("active", "onboarding") else None
        rows = [["hub_status", co.get("status"), "status"],
                ["hub_listing", " · ".join("%s: %s" % (l["exchange"], l["code"]) for l in co.get("listings", [])), "text"]]
        if s:
            rows += [["fiscal_period", s["period"], "text"], ["revenue", s["revenue"], "money", s["currency"]],
                     ["yoy", s["yoy"], "pct"], ["gross_margin_pct", s["gross_margin"], "pct"], ["op_margin", s["op_margin"], "pct"]]
        href = "../c/%s/" % rid if rid in built else "../#co-%s" % rid
        ix.mod(e, "hub_m_dash", href, rows, links=[["hub_m_compare", "../compare/"]] if rid in built else None)
        e["dash"] = rid

    # ---- 收尾：模块按固定顺序；相关实体只留存在的 ----
    order = {m: i for i, m in enumerate(MODULES)}
    for e in ix.ent.values():
        e["mods"].sort(key=lambda x: order.get(x["m"], 99))
        for k in list(e["rel"]):
            e["rel"][k] = [x for x in e["rel"][k] if x in ix.ent]
            if not e["rel"][k]:
                del e["rel"][k]
        if not e["rel"]:
            del e["rel"]
        if not e.get("al"):
            e.pop("al", None)
    meta = {"pyramid": F.get("version"), "space_asof": (v7 or {}).get("asOf"), "box_asof": (v6 or {}).get("asOf"),
            "counts": {k: sum(1 for e in ix.ent.values() if e["k"] == k) for k in KINDS}}
    return {"entities": ix.ent, "trials": ix.trials, "maps": maps, "meta": meta}


def _clinical(ix, e, trials, arena, trial_row):
    """临床竞争：试验计数、所在战场、试验清单（按读出日期倒序）。"""
    pos = sum(1 for t in trials if t.get("status") == "positive")
    ongo = sum(1 for t in trials if t.get("status") == "ongoing")
    links = []
    for a in sorted({t["arena"] for t in trials if t.get("arena")}):
        if a in arena:
            links.append([arena[a].get("name") or a, "../pyramid/clinical.html#niche-%s" % a])
    rows = [["hub_n_trials", len(trials), "int"], ["hub_n_positive", pos, "int"], ["hub_n_ongoing", ongo, "int"]]
    x = {"m": "hub_m_clin", "rows": [r for r in rows if r[1]], "arenas": links,
         "trials": []}
    for t in sorted(trials, key=lambda t: (t.get("readout") or "", t["id"]), reverse=True):
        if t["id"] not in ix.trials:
            ix.trials[t["id"]] = trial_row(t)
        x["trials"].append(t["id"])
    if links:
        x["href"] = links[0][1]
    e["mods"].append(x)


# ---------------- 页面 ----------------
def module_maps_for_pyramid(maps, hub_base="../hub/"):
    m = {k: v for k, v in maps["pyramid"].items() if v}
    m["base"] = hub_base
    return m


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


HUB_CSS = """
.hb-wrap { max-width: 84rem; margin: 0 auto; }
.hb-en { color: var(--color-fg-muted); font-weight: 400; margin-left: 0.35em; font-size: 0.92em; }
.hb-nav { display: flex; flex-wrap: wrap; gap: var(--cds-gap-sm) var(--cds-gap-lg); font-size: var(--cds-font-size-caption); margin-bottom: var(--cds-gap-md); }
.hb-nav a { color: var(--cds-text-secondary); text-decoration: none; }
.hb-nav a:hover { color: var(--color-fg); }
.hb-nav .hb-sep { flex: 1 1 auto; }
.hb-head h1 { font-size: var(--cds-font-size-title); font-weight: var(--cds-font-weight-medium); margin: 0 0 4px; }
.hb-head p { margin: 0 0 4px; color: var(--cds-text-secondary); max-width: 60rem; }
.hb-search { display: flex; flex-wrap: wrap; gap: var(--cds-gap-sm) var(--cds-gap-md); align-items: center; margin: var(--cds-gap-lg) 0 var(--cds-gap-md); }
.hb-search input { flex: 1 1 20rem; min-width: 0; font: inherit; padding: var(--cds-pad-md) var(--cds-pad-lg); border: 1px solid var(--color-border-line); border-radius: var(--cds-radius); background: var(--color-panel); color: var(--color-fg); }
.hb-search input:focus { outline: 2px solid var(--cds-chart-categorical-1); outline-offset: 1px; }
.hb-kinds { display: flex; flex-wrap: wrap; gap: var(--cds-gap-xs); }
.hb-kinds button { font: inherit; font-size: var(--cds-font-size-caption); padding: 2px 10px; border-radius: 999px; border: 1px solid var(--color-border-line); background: transparent; color: var(--cds-text-secondary); cursor: pointer; }
.hb-kinds button.on { background: var(--color-fg); color: var(--color-bg); border-color: var(--color-fg); }
.hb-kinds button.on .hb-en { color: inherit; opacity: 0.75; }
.hb-grid { display: grid; grid-template-columns: minmax(16rem, 22rem) minmax(0, 1fr); gap: var(--cds-gap-lg); align-items: start; }
@media (max-width: 760px) { .hb-grid { grid-template-columns: 1fr; } .hb-list { max-height: 40vh; } }
.hb-list { background: var(--color-panel); border: 1px solid var(--color-border-line); border-radius: var(--cds-radius); max-height: calc(100vh - 7rem); overflow: auto; position: sticky; top: 1rem; }
.hb-list a { display: grid; grid-template-columns: 1fr auto; gap: 2px var(--cds-gap-sm); padding: var(--cds-pad-md) var(--cds-pad-lg); color: inherit; text-decoration: none; border-bottom: 1px solid var(--color-border-line); }
.hb-list a:hover, .hb-list a.on { background: color-mix(in srgb, var(--color-fg) 5%, transparent); }
.hb-list a.on { box-shadow: inset 3px 0 0 var(--cds-chart-categorical-1); }
.hb-list .hb-k { color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); grid-column: 1; }
.hb-list .hb-nm { overflow-wrap: anywhere; }
.hb-list .hb-more { padding: var(--cds-pad-md) var(--cds-pad-lg); color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); }
.hb-dots { grid-column: 2; grid-row: 1 / span 2; display: flex; gap: 3px; align-items: center; }
.hb-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--c); display: inline-block; }
.hb-ent { min-width: 0; }
.hb-ent h2 { font-size: var(--cds-font-size-title); font-weight: var(--cds-font-weight-medium); margin: 2px 0 2px; overflow-wrap: anywhere; }
.hb-tag { display: inline-flex; align-items: center; gap: 5px; font-size: var(--cds-font-size-caption); color: var(--cds-text-secondary); }
.hb-al { color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); margin: 0 0 var(--cds-gap-sm); }
.hb-go { display: flex; flex-wrap: wrap; gap: var(--cds-gap-sm); margin: var(--cds-gap-md) 0 var(--cds-gap-lg); }
.hb-go a { display: inline-flex; align-items: center; gap: 6px; padding: 4px 12px; border-radius: 999px; border: 1px solid var(--color-border-line); color: var(--color-fg); text-decoration: none; font-size: var(--cds-font-size-body); background: var(--color-panel); }
.hb-go a:hover { border-color: var(--c); }
.hb-cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(19rem, 1fr)); gap: var(--cds-gap-md); }
.hb-card { background: var(--color-panel); border: 1px solid var(--color-border-line); border-top: 3px solid var(--c); border-radius: var(--cds-radius); padding: var(--cds-pad-lg); min-width: 0; }
.hb-card h3 { margin: 0 0 var(--cds-gap-sm); font-size: var(--cds-font-size-heading); font-weight: var(--cds-font-weight-medium); display: flex; align-items: baseline; gap: var(--cds-gap-sm); }
.hb-card h3 a { color: inherit; text-decoration: none; }
.hb-card h3 a:hover { text-decoration: underline; }
.hb-card h3 .hb-open { margin-left: auto; font-size: var(--cds-font-size-caption); color: var(--color-fg-muted); font-weight: 400; white-space: nowrap; }
.hb-card dl { display: grid; grid-template-columns: minmax(6rem, max-content) 1fr; gap: 4px var(--cds-gap-md); margin: 0; }
.hb-card dt { color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); padding-top: 2px; }
.hb-card dt .hb-en { display: block; margin-left: 0; }
.hb-card dd { margin: 0; overflow-wrap: anywhere; }
.hb-card dd.hb-num { font-variant-numeric: tabular-nums; }
.hb-up { color: var(--color-ok); }
.hb-down { color: var(--color-bad); }
.hb-cnote { margin: var(--cds-gap-sm) 0 0; color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); }
.hb-clinks { display: flex; flex-wrap: wrap; gap: var(--cds-gap-xs) var(--cds-gap-md); margin-top: var(--cds-gap-sm); font-size: var(--cds-font-size-caption); }
.hb-clinks a { color: var(--cds-text-secondary); }
.hb-sec { margin-top: var(--cds-gap-xl); }
.hb-sec h3 { font-size: var(--cds-font-size-heading); font-weight: var(--cds-font-weight-medium); margin: 0 0 var(--cds-gap-sm); }
.hb-tbl { width: 100%; border-collapse: collapse; font-size: var(--cds-font-size-body); }
.hb-tbl th { text-align: left; font-weight: 400; color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); border-bottom: 1px solid var(--color-border-line); padding: 4px 8px 4px 0; }
.hb-tbl th .hb-en { display: block; margin-left: 0; }
.hb-tbl td { border-bottom: 1px solid var(--color-border-line); padding: 5px 8px 5px 0; vertical-align: top; }
.hb-tbl a { color: inherit; }
.hb-scroll { overflow-x: auto; }
.hb-st { display: inline-flex; align-items: center; gap: 5px; white-space: nowrap; }
.hb-st i { width: 8px; height: 8px; border-radius: 50%; background: var(--c); display: inline-block; }
.hb-chips { display: flex; flex-wrap: wrap; gap: var(--cds-gap-xs); }
.hb-chips a, .hb-chips button { font: inherit; font-size: var(--cds-font-size-body); padding: 2px 10px; border-radius: 999px; border: 1px solid var(--color-border-line); color: var(--color-fg); background: var(--color-panel); text-decoration: none; cursor: pointer; }
.hb-chips a:hover { border-color: var(--color-fg-muted); }
.hb-chips button { color: var(--color-fg-muted); }
.hb-rel h4 { margin: var(--cds-gap-md) 0 var(--cds-gap-xs); font-size: var(--cds-font-size-caption); font-weight: 400; color: var(--color-fg-muted); }
.hb-empty { color: var(--cds-text-secondary); }
.hb-stats { display: grid; grid-template-columns: repeat(auto-fill, minmax(8rem, 1fr)); gap: var(--cds-gap-md); margin: var(--cds-gap-md) 0 var(--cds-gap-lg); }
.hb-stats div { background: var(--color-panel); border: 1px solid var(--color-border-line); border-radius: var(--cds-radius); padding: var(--cds-pad-lg); }
.hb-stats b { display: block; font-size: var(--cds-font-size-title); font-weight: var(--cds-font-weight-medium); font-variant-numeric: tabular-nums; }
.hb-stats span { color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); }
.hb-note { color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); margin-top: var(--cds-gap-xl); max-width: 60rem; }
"""

HUB_BODY = """<main class="site-main"><div class="hb-wrap">
<nav class="hb-nav"><a href="../">← 医药行业财务看板 <span class="hb-en">Pharma Financial Dashboard</span></a><span class="hb-sep"></span>{modlinks}</nav>
<header class="hb-head">
<h1>全景 <span class="hb-en">Project hub</span></h1>
<p>同一家公司、同一个药物、同一项技术、同一种疾病，在整个项目里的样子：财务看板的最新数字、疾病金字塔里的管线与获批、临床竞争页里的试验和战场、统一空间里的技术方向与供应关系、空间盒子里的公司六面。搜索或点名字，再从这里跳到任何一个模块。</p>
</header>
<section class="hb-search" aria-label="搜索">
<input type="search" data-hb="q" placeholder="搜索公司、药物、技术、疾病、物料、靶点（中文或英文）" autocomplete="off" aria-label="搜索">
<div class="hb-kinds" role="group" aria-label="类型">{kinds}</div>
</section>
<div class="hb-grid">
<nav class="hb-list" data-draw="hb-list" aria-label="结果"></nav>
<article class="hb-ent" data-draw="hb-ent" aria-live="polite"></article>
</div>
<p class="hb-note">同一个实体在不同模块里的 id 通过对照表连起来，只登记确认是同一家公司、同一个药物的。财务数字来自统一格式数据（各公司向 SEC、港交所、上交所 / 深交所提交的文件），与首页卡片同一口径；疾病金字塔 {pyr} 版；统一空间、空间盒子的数据截至 {asof}，其中物料状态、供应关系和公开映射主要据研究僧（未外核）。临床试验只并排列出，不做排名。</p>
</div></main>
<footer class="site-foot">
<p>非官方看板，仅供参考，不构成投资建议。最近更新 {updated}。</p>
</footer>"""

MOD_HREF = (("hub_m_dash", "../"), ("hub_m_compare", "../compare/"), ("hub_m_pyr", "../pyramid/"), ("hub_m_clin", "../pyramid/clinical.html"),
            ("hub_m_space", "../space/"), ("hub_m_box", "../box/"))


def _only_built(idx, have):
    """没生成的模块（例如金字塔这次构建失败）不放跳转链接，概况照常显示。"""
    ents = {}
    for k, e in idx["entities"].items():
        mods = []
        for x in e["mods"]:
            if x["m"] not in have:
                x = {a: b for a, b in x.items() if a not in ("href", "links", "arenas")}
            elif x.get("links"):
                x = dict(x, links=[l for l in x["links"] if l[0] in have])
            mods.append(x)
        ents[k] = dict(e, mods=mods)
    trials = idx["trials"] if "hub_m_clin" in have else {k: dict(t, a=None) for k, t in idx["trials"].items()}
    return ents, trials


def render_hub(root, idx, glossary, updated, currency_yi, status, have):
    """全景页 HTML。have：网站里实际生成了的模块（hub_m_*），没生成的不放链接。"""
    import html as H
    from .pages import PAGE, _json_script, _read

    def T(k):
        t = glossary["terms"].get(k, {"zh": k, "en": ""})
        return '%s<span class="hb-en">%s</span>' % (H.escape(t["zh"]), H.escape(t["en"]))
    modlinks = "".join('<a href="%s">%s</a>' % (href, T(m)) for m, href in MOD_HREF if m in have or m == "hub_m_dash")
    kinds = '<button type="button" data-kind="" class="on">全部<span class="hb-en">All</span></button>' + "".join(
        '<button type="button" data-kind="%s">%s</button>' % (k, T("hub_" + k)) for k in KINDS if idx["meta"]["counts"].get(k))
    meta = idx["meta"]
    body = HUB_BODY.format(modlinks=modlinks, kinds=kinds, pyr=H.escape(str(meta.get("pyramid") or "—")),
                           asof=H.escape(str(meta.get("space_asof") or "—")), updated=H.escape(updated))
    terms = {k: v for k, v in glossary["terms"].items() if k.startswith("hub") or k in ("revenue", "yoy", "gross_margin_pct", "op_margin", "fiscal_period")}
    ents, trials = _only_built(idx, have)
    data = {"e": ents, "t": trials, "meta": meta, "terms": terms,
            "status": {k: {"zh": v[0], "en": v[1]} for k, v in status.items()}, "cur": currency_yi}
    css = _read(root, "agent/web/theme.css") + HUB_CSS
    return PAGE.format(title="全景 · 医药行业财务看板", css=css, body=body, data=_json_script("hb-data", data), js=_read(root, "agent/web/hub.js"))
