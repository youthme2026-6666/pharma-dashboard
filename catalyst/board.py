#!/usr/bin/env python3
"""催化剂线索台的底稿：一行一条管线（药 × 适应症），给 web/board.html 用。只用标准库，不联网，不改任何数据。

    python3 catalyst/board.py --site _site --out 目录          # 先 python3 -m agent.core.run site 生成 _site

输入：catalyst/dist/catalysts.json（事件、时间依据、预告史）、_site/search/names.json 和 _site/master/crosswalk.json（统一名录）、
config/board.json（归类表：靶点短名、适应症短名、领域）。
输出：目录/base.json 和 目录/index.html。没归上类的管线会打印出来，补进 config/board.json 再跑一次。
"""
import argparse
import datetime as dt
import json
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
KD = {"readout": "read", "interim": "read", "decision": "dec", "adcom": "adc", "filing": "fil", "present": "talk", "update": "read", "deal": "deal"}
REG = {"us": "FDA", "eu": "欧盟", "cn": "中国", "jp": "日本"}
# 时间依据的强弱：越靠前越硬
BASIS = {"statutory": "法定日", "official": "监管机构给的日期", "company": "公司自己说的", "registry": "登记的完成日推算", "rule": "按先例推算", "history": "按历史推算", "third": "第三方日历"}


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def row_id(rid, drug, ind):
    """行编号：药 + 适应症短名的指纹。收藏、笔记都挂在它上面，适应症短名一改编号就变，别随手改。"""
    return "%s-%s" % (rid.get(drug) or slug(drug), format(int.from_bytes(ind.encode("utf-8"), "big") % 46656, "x"))


class Board:
    def __init__(self, site):
        self.D = load(os.path.join(HERE, "dist", "catalysts.json"))
        self.C = load(os.path.join(HERE, "config", "board.json"))
        self.N = load(os.path.join(site, "search", "names.json"))
        self.X = load(os.path.join(site, "master", "crosswalk.json"))
        self.site = site
        self.ent = {e["i"]: e for e in self.N["ents"]}
        self.by = {e["id"]: e for e in self.D["events"]}
        self.tk = {t["id"]: t["name"] for t in self.D["tickers"]}
        self.sign = {k: v["sign"] for k, v in self.D["roles"].items()}
        m = load(os.path.join(HERE, "data", "mech.json"))
        self.named, self.coname, self.extra = m["named"], m["companies_extra"], {}
        self.miss, self.rows, self.cut = [], {}, {"undated": 0, "far": 0}

    def rd(self, i):
        n = 0
        while i in self.N["redirect"] and n < 20:
            i, n = self.N["redirect"][i], n + 1
        return i

    def co(self, t):
        return self.rd(self.X["catalyst_companies"].get(t) or "co:t-" + t.lower())

    def objs(self, e):
        ex, o = e.get("ex") or [], []
        if e.get("drug"):
            o.append(self.rd("drug:" + e["drug"]))
        o += [self.co(x["t"]) for x in ex if x["k"] in ("own", "partner")]
        d = self.ent.get(o[0]) if o and o[0].startswith("drug:") else None
        o += [self.rd(c) for c in (d or {}).get("cos") or []]
        for c in (self.named.get(e.get("drug") or "") or {}).get("cos") or []:            # 名录里没有的小公司：自己登记一个
            i = next((x for x in (self.X["pyramid_companies"].get(c), "co:" + c, "co:n-" + c) if x in self.ent), None)
            if not i and c in self.coname and not any(x.startswith("co:") for x in o):
                i = "co:n-" + c
                self.ent[i] = self.extra[i] = {"i": i, "n": self.coname[c], "a": [], "cos": []}
            if i:
                o.append(self.rd(i))
        if e.get("dis"):
            o.append(self.rd("dis:" + e["dis"]))
        if e.get("mech") and e["mech"] != "other":
            o.append("cls:" + e["mech"])
        o += [self.rd("tgt:" + t) for t in e.get("tg") or []]
        if e.get("trial"):
            o.append(self.rd("trial:" + e["trial"]))
        return [i for i in dict.fromkeys(o) if i in self.ent]

    def title(self, e):
        dg, name = e.get("dg") or {}, re.sub(r"（[^）]*）|\([^)]*\)", "", e.get("dn") or "").strip()
        if e["kind"] == "decision" and not e.get("past"):
            reg = REG.get(e.get("region") or "", "监管")
            return ("%s %s%s决定" % (name or e.get("tn") or "", reg, " " if reg == "FDA" else "")).strip()
        if dg.get("h"):
            return dg["h"]
        return re.sub(r"（登记推算）|（[^）]{18,}）|（）", "", e.get("title") or e.get("tn") or name or "").strip()

    def where(self, e):
        """事件 → (适应症短名, 领域)。"""
        C, t = self.C, (e.get("title") or "")
        hit = None
        if e.get("from") == "registry":
            hit = C["nct"].get((e.get("nct") or "")[3:])
        hit = hit or next((x[1:] for x in C["ind"] if x[0] in t), None)
        ind = e.get("ind") if e.get("ind") and re.search(r"[一-龥A-Z]", e["ind"]) and len(e["ind"]) <= 30 else None
        if ind and (not hit or e.get("from") == "curated" and e.get("ty")):
            ar = (C["ids"].get(e.get("cid") or e["id"]) or {}).get("ar") or next((a for w, a in C["ar"] if re.search(w, ind)), None)
            return [ind, ar or (hit or [None, "其他"])[1]]
        return hit

    def basis(self, e):
        """时间依据：[怎么来的, 原话, 出处, 网址, 说明]。"""
        t, src = e.get("tm") or {}, e.get("src") or []
        q = next((x for x in src if x.get("q")), {})
        if e.get("basis") in ("rule", "registry", "history"):                      # 推算的：写怎么推的，不拿对不上的原话充数
            q = {}
        elif t.get("act") in ("set", "narrow", "move", "new", "confirm"):          # 程序从公司文件里抄出的原话，和现在的时间窗对得上的优先
            same = t.get("win") in (e.get("s"), "%s~%s" % (e.get("s"), e.get("e"))) or t["act"] != "confirm"
            if same or not q:
                q = {"q": t.get("q"), "n": "%s（%s）" % (t.get("form") or "公司文件", t.get("filed")), "u": t.get("u")}
        if not q and src:
            q = {"n": src[0].get("n"), "u": src[0].get("u")}
        note = e.get("note") if e.get("basis") in ("rule", "registry", "history") else None
        if e.get("from") == "registry" and e.get("pcd"):
            note = "ClinicalTrials.gov 登记的主要完成日是 %s，按常规间隔加 1–4 个月" % e["pcd"]
        return [x[:420] if isinstance(x, str) else None for x in (BASIS.get(e.get("basis")) or "公司自己说的", q.get("q"), q.get("n"), q.get("u"), note)]

    def event(self, e):
        ex, dg = e.get("ex") or [], e.get("dg") or {}
        role = {x["t"]: x["k"] for x in ex}
        tk = dg.get("tk") or [x["t"] for x in ex if x["k"] in ("own", "partner", "control")][:3]
        r = {"i": slug(e.get("cid") or e["id"]), "k": KD[e["kind"]], "t": self.title(e), "s": e.get("s"), "e": e.get("e") or e.get("s"), "g": e.get("grade"), "w": e.get("w", 1), "o": self.objs(e),
             "say": dg.get("say") or (e.get("note") if e.get("from") != "timing" and not e.get("acc") else None), "bar": dg.get("bar"), "od": dg.get("odds"),
             "fx": [[self.co(t), self.tk.get(t, t), self.sign.get(role.get(t), "±")] for t in tk],
             "pre": [[slug((self.by.get(x["p"]) or {}).get("cid") or x["p"]), x["why"]] for x in (e.get("pre") or {}).get("links", [])],
             "src": [[s.get("n") or "", s["u"]] for s in (e.get("src") or [])[:3] if (s.get("u") or "").startswith("http")],
             "rx": slug(e["trial"]) if e.get("trial") in self.D["results"] else None}
        if e.get("up"):
            r["up"] = slug((self.by.get(e["up"]) or {}).get("cid") or e["up"])
        if e.get("past"):
            r.update(past=1, res=e.get("res") or "info", date=e.get("date") or e["s"], rt=(dg.get("num") or e.get("rt") or "")[:140])
            r["say"] = dg.get("say")
        else:
            h = [[x["a"], x["s"], x["e"], x.get("by") or "", x.get("src") or "", 1 if x.get("b") == "third" else 0] for x in e.get("hist") or [] if x.get("s")]
            r["h"] = [x for k, x in enumerate(h) if k == 0 or x[1:3] != h[k - 1][1:3]] if len({(x[1], x[2]) for x in h}) > 1 else None
            r["bs"] = self.basis(e) if e.get("s") and not e.get("up") else None
            r["bk"] = e.get("basis")
            if re.search(r"预计(?:会)?延期", e.get("note") or ""):
                r["fl"] = "预计延期"
        if e["kind"] in ("decision", "adcom"):
            r["reg"] = self.C["reg"].get(e["id"]) or REG.get(e.get("region") or "", "监管")
        if e.get("s") and not e.get("e") and not e.get("past"):
            r["op"], r["e"] = 1, "2031-12-31"
        if e.get("basis") in ("rule", "registry", "history", "third") or e.get("up"):
            r["est"] = 1
        return {k: v for k, v in r.items() if v not in (None, "", [], {})}

    def row(self, e, r):
        """把事件挂到行上。"""
        C, d = self.C, e.get("drug")
        up = self.by.get(e.get("up") or "")
        w = self.where(e) or (self.where(up) if up else None)
        if not d or not w:
            return None
        ind, ar = w[0], w[1]
        i = row_id(C["rid"], d, ind)
        name = C["nm"].get(d) or re.sub(r"（[^）]*[A-Za-z][^）]*）$", "", (self.ent.get(self.rd("drug:" + d)) or {}).get("n") or e.get("dn") or d)
        x = self.rows.setdefault(i, {"i": i, "n": name, "ind": ind, "ar": ar or "其他", "tg": C["tg"].get(d) or "其他", "co": [], "o": [self.rd("drug:" + d)]})
        x["co"] += [c for c in r["o"] if c.startswith("co:") and c not in x["co"]]
        if e.get("ty") and not e.get("past"):
            x["ty"] = e["ty"]
        return i

    def build(self):
        T, evs = self.D["meta"]["asof"], []
        far = "%d-12-31" % (int(T[:4]) + 2)
        old = (dt.date.fromisoformat(T) - dt.timedelta(days=200)).isoformat()
        for e in self.D["events"]:
            if e["kind"] not in KD or e["id"] in self.C["drop"]:
                continue
            if e.get("past") and (e["kind"] not in ("readout", "interim", "decision", "update", "deal", "adcom") or not e.get("s") or e["s"] < old):
                continue
            r = self.event(e)
            if e["kind"] in ("present", "deal"):
                evs.append(r)
                continue
            if not e.get("past"):
                if not e.get("s") and e["kind"] != "decision":
                    self.cut["undated"] += 1
                    continue
                if (e.get("s") or "") > far:
                    self.cut["far"] += 1
                    continue
            i = self.row(e, r)
            if i:
                r["row"] = i
            elif not e.get("past") and not e.get("up"):
                self.miss.append("%s｜%s｜%s" % (e["id"], e.get("title"), e.get("s")))
            evs.append(r)
        ids = {r["i"] for r in evs}
        if len(ids) != len(evs):
            raise SystemExit("事件编号重复")
        used = {o for r in evs for o in r["o"]}
        for r in evs:
            if "pre" in r:
                r["pre"] = [p for p in r["pre"] if p[0] in ids]
        # 只有已发生事件、又没有接下来的事件的行：只留最近 90 天有结果的
        live = {r["row"] for r in evs if r.get("row") and (not r.get("past") or (dt.date.fromisoformat(T) - dt.date.fromisoformat(r["date"][:10] if len(r["date"]) == 10 else r["date"][:7] + "-01")).days <= 90)}
        rows = [x for x in self.rows.values() if x["i"] in live]
        for r in evs:
            if r.get("row") and r["row"] not in live:
                r.pop("row")
        links = load(os.path.join(HERE, "..", "evidence", "links.json"))["dis"] if os.path.exists(os.path.join(HERE, "..", "evidence", "links.json")) else {}
        return {"asof": T, "built": self.D["meta"]["built"], "site": "https://youthme2026-6666.github.io/pharma-dashboard/", "ents": self.ents(used), "ev": evs, "rows": rows,
                "evd": {"dis:" + v: "evidence/#d=" + k for k, v in links.items()}, "cut": self.cut, "tgs": sorted({x["tg"] for x in rows})}

    def ents(self, used):
        out = []
        for e in self.N["ents"] + list(self.extra.values()):
            k = e["i"].split(":")[0]
            if e["i"] in self.N["redirect"] or k == "mod" or (k == "asset" and e["i"] not in used and e.get("ph") not in ("p3", "filed", "p2")):
                continue
            L, link = e.get("L") or {}, {}
            if L.get("dash"):
                link["c"] = "c/%s/" % L["dash"]
            if L.get("hub"):
                link["h"] = "hub/#" + L["hub"]
            if L.get("pyr") and k in ("dis", "tgt", "drug", "co"):
                link["p"] = "pyramid/#%s-%s" % ({"dis": "d", "tgt": "g", "drug": "x", "co": "c"}[k], L["pyr"])
            name = re.sub(r"（[^）]*）?$", "", e["n"]).strip() if k in ("cls", "drug") and "（" in e["n"] else (e["en"] if k == "tgt" and e.get("en") else e["n"])
            al = [a[0] for a in e["a"] if a[0] != e["n"] and a[1] != "part"][:9] + ([e["n"]] if name != e["n"] else [])
            if k == "drug" and "（" in e["n"]:
                al += [a[0] for a in e["a"] if a[1] == "part" and a[0] not in al and a[0] != name]
            out.append([e["i"], name, al, e.get("ph") or "", [self.rd(c) for c in (e.get("cos") or [])[:2]], link])
        return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default=os.path.join(HERE, "..", "_site"))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    b = Board(a.site)
    d = b.build()
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "base.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    shutil.copy(os.path.join(HERE, "web", "board.html"), os.path.join(a.out, "index.html"))
    print("管线 %d 条，事件 %d 条；没日期的读出 %d、太远的 %d" % (len(d["rows"]), len(d["ev"]), b.cut["undated"], b.cut["far"]))
    other = sorted({r["n"] + "｜" + r["ind"] for r in d["rows"] if r["tg"] == "其他" or r["ar"] == "其他"})
    if b.miss:
        print("没归上类（补 config/board.json）：\n  " + "\n  ".join(b.miss))
    if other:
        print("靶点或领域写着“其他”：" + "；".join(other))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
