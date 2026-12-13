"""检索用的主数据适配层：把各模块里同一个药、公司、疾病、靶点、试验的所有叫法收成一张表。

保留旧链接与搜索变体。正式名称与跨模块匹配在 master/catalog.py 核验。
- 催化剂：catalyst/dist/site/catalysts.json（cat.py 生成）
- 疾病金字塔：disease_pyramid/data/*.json（只读）
- 财务看板：companies/registry.json、data/<公司>/segments.csv
- 待核叫法：agent/search/aliases_pending.json（还没附出处，只用于认名字，页面标“待核”）

key() 是检索层的核心规范化：前端 agent/search/web/*.js 用同一套规则，样例在 agent/search/cases.json，两边都按它核对。
只用标准库（Python 3.9）。
"""
import json
import os
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

GREEK = {"α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta", "ε": "epsilon", "κ": "kappa", "λ": "lambda", "μ": "mu", "ω": "omega"}
PUNCT = re.compile(r"[\s\-‐-―_.,·・/\\()（）\[\]【】'’‘\"“”:：;；+®™©*、，。]+")
CJK = re.compile(r"[㐀-鿿]")
TM_TAIL = re.compile(r"(?<=[a-z])tm$")


def key(s):
    """检索用的规范形：NFKC（全角转半角）、小写、希腊字母转拉丁、去掉空格连字符标点和商标符号。"""
    s = unicodedata.normalize("NFKC", str(s or "")).lower()
    for g, r in GREEK.items():
        s = s.replace(g, r)
    s = PUNCT.sub("", s)
    return TM_TAIL.sub("", s)


def is_cjk(s):
    return bool(CJK.search(s or ""))


# ---------------- 别名变体 ----------------
CN_DRUG_SUFFIX = re.compile(r"(注射液|注射用|片|胶囊|颗粒|口服溶液|缓释片|肠溶片|皮下注射|静脉注射)$")
CN_CO_SUFFIX = re.compile(r"(股份有限公司|有限公司|集团|股份|控股|医药|制药|药业|生物医药|生物科技|生物制品|生物|科技|医疗|国际)$")
EN_CO_SUFFIX = re.compile(r"[\s,]+(inc|incorporated|corp|corporation|co|company|plc|ag|sa|se|nv|ltd|limited|holdings?|group|and company|pharmaceuticals?|pharma|therapeutics|biosciences|biotherapeutics|biotech|biologics|medicines|medical|products|biological products|technologies)\.?$", re.I)
CODE_RE = re.compile(r"^[A-Za-z]{1,6}[-\s]?\d{2,7}[A-Za-z]?$")
JUNK_OTHER = re.compile(r"(\d\s*(mg|mcg|µg|ml|g)\b|once|daily|weekly|tablet|injection|dose|oral|subcutaneous|intravenous|combination|placebo|and |with |for |the )", re.I)


def drug_variants(text, typ):
    out = []
    t = text.strip()
    if is_cjk(t):
        u = CN_DRUG_SUFFIX.sub("", t)
        if u != t and len(u) >= 2:
            out.append((u, "short"))
        u2 = re.sub("单克隆抗体$", "单抗", t)
        if u2 != t:
            out.append((u2, "short"))
        if t.endswith("单抗") and len(t) >= 5:  # 依沃西单抗 → 依沃西
            out.append((t[:-2], "short"))
    else:
        u = re.sub(r"\s+(alfa|beta|pegol)$", "", t, flags=re.I)
        if u != t:
            out.append((u, "short"))
    return out


def company_variants(text):
    out = []
    t = text.strip()
    if is_cjk(t):
        u = t
        for _ in range(3):
            v = CN_CO_SUFFIX.sub("", u)
            if v == u or len(v) < 2:
                break
            u = v
            out.append((u, "short"))
    else:
        u = t
        for _ in range(3):
            v = EN_CO_SUFFIX.sub("", u).strip()
            if v == u or len(v) < 2:
                break
            u = v
            out.append((u, "short"))
    return out


def ticker_variants(exchange, code):
    code = str(code)
    out = [(code, "ticker")]
    ex = (exchange or "").upper()
    if ex == "HKEX":
        c = code.lstrip("0") or code
        out += [(c, "ticker"), (c + ".HK", "ticker"), (code + ".HK", "ticker")]
    elif ex == "SSE":
        out += [(code + ".SH", "ticker"), (code + ".SS", "ticker")]
    elif ex == "SZSE":
        out += [(code + ".SZ", "ticker")]
    elif ex in ("TSE", "TYO", "JPX"):
        out += [(code + ".T", "ticker")]
    return out


# ---------------- 名录 ----------------
class Lexicon:
    KINDS = ("drug", "co", "dis", "tgt", "trial", "asset")

    def __init__(self):
        self.ent = {}                       # eid -> {k, id, n, en, al: [[text, type, src]], ...}
        self.redirect = {}                  # 被并掉的 eid -> 保留的 eid

    def get(self, eid):
        while eid in self.redirect:
            eid = self.redirect[eid]
        return self.ent.get(eid)

    def add(self, k, id_, n=None, en=None, **meta):
        eid = k + ":" + id_
        e = self.get(eid)
        if e is None:
            e = self.ent[eid] = {"eid": eid, "k": k, "id": id_, "n": n or en or id_, "en": en or "", "al": [], "src": set(), "links": {}}
        else:
            if n and (not e["n"] or e["n"] == e["id"]):
                e["n"] = n
            if en and not e["en"]:
                e["en"] = en
        for mk, mv in meta.items():
            if mv not in (None, "", [], {}):
                e.setdefault(mk, mv)
        return e

    def alias(self, e, text, typ, src):
        if not text:
            return
        text = re.sub(r"\s+", " ", str(text)).strip()
        if not key(text) or len(key(text)) < 2 and not is_cjk(text):
            return
        for a in e["al"]:
            if key(a[0]) == key(text):
                if a[1] in ("alias", "other", "short") and typ not in ("alias", "other", "short"):
                    a[1] = typ
                if src not in a[2]:
                    a[2].append(src)
                return
        e["al"].append([text, typ, [src]])
        e["src"].add(src.split(":")[0])
        variants = []
        if e["k"] in ("drug", "asset"):
            variants = drug_variants(text, typ)
            if "+拆分" not in src and re.search(r"[/,;，；（(]", text):
                for part in re.split(r"\s*[/,;，；]\s*|\s*[（(]\s*|\s*[)）]\s*", text):
                    part = part.strip()
                    if len(part) >= 3 and part != text and not re.fullmatch(r"[\d.\s]+(mg|mcg|µg|ml)?", part, re.I):
                        self.alias(e, part, "name_zh" if is_cjk(part) else latin_type(part) if part.islower() or CODE_RE.match(part) else ("brand" if typ == "brand" else latin_type(part)), src + "+拆分")
        elif e["k"] == "co" and typ in ("name_zh", "name_en", "alias"):
            variants = company_variants(text)
        for v, vt in variants:
            if key(v) and not any(key(a[0]) == key(v) for a in e["al"]):
                e["al"].append([v, vt, [src + "+变体"]])

    def merge(self, keep, drop):
        a, b = self.get(keep), self.get(drop)
        if a is None or b is None or a is b:
            return
        for t, typ, srcs in b["al"]:
            for s in srcs:
                self.alias(a, t, typ, s)
        a["src"] |= b["src"]
        for mk, mv in b["links"].items():
            a["links"].setdefault(mk, mv)
        self.redirect[b["eid"]] = a["eid"]
        del self.ent[b["eid"]]

    # ---------- 冲突：同一个 key 指向多个实体 ----------
    def key_table(self):
        t = defaultdict(set)
        for e in self.ent.values():
            for a in e["al"]:
                t[key(a[0])].add(e["eid"])
        return t

    def collisions(self):
        out = []
        for k, ids in self.key_table().items():
            if len(ids) > 1:
                out.append((k, sorted(ids)))
        return sorted(out)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


INN_STEM = re.compile(r"(mab|tinib|tide|ciclib|parib|rafenib|lisib|sertib|siran|rsen|gene|cel|tug|tecan|vedotin|glipron|gliflozin|gliptin|stat|vir|prazole|lukast|setron|sartan|pril|olol|dipine|zumab|ximab|cept|ase|leucel|autoleucel|platin|taxel|rubicin|trigine|tamide|degron|nersen|plirsen|tirelvir|bart|kinra|mig)$", re.I)


def latin_type(s):
    s = (s or "").strip()
    if CODE_RE.match(s):
        return "code"
    words = s.split()
    if 1 <= len(words) <= 3 and re.fullmatch(r"[A-Za-z][A-Za-z \-]+", s) and INN_STEM.search(words[0] if len(words) > 1 else s):
        return "inn"
    if re.fullmatch(r"[a-z][a-z \-]+", s):
        return "inn"
    return "name_en"


def build(root, seed_path=None, catalog=None):
    L = Lexicon()
    cat = load(os.path.join(root, "catalyst/dist/site/catalysts.json"))
    pyr = lambda f: load(os.path.join(root, "disease_pyramid/data", f))
    reg = load(os.path.join(root, "companies/registry.json"))
    # 旧配置仅用于识别曾经发过的检索编号，不能覆盖主数据的合并或拆分决定。
    old_links = load(os.path.join(root, "disease_pyramid/config/dashboard_links.json"))["companies"]
    if catalog is None:
        # 独立命令也必须走相同的主数据规则；registry 本身复用本文件的 key()。
        from master.registry import collect
        objects, maps, _ = collect(Path(root))
    else:
        objects, maps = catalog.objects, catalog.maps

    def company(module, old, legacy, zh, en, had_legacy=True, **meta):
        mid = maps[module].get(old)
        # 旧公司组（如 Illumina / MGI）仍有独立检索入口，不沿用指向单家看板的导航链接。
        cid = mid[3:] if mid else legacy
        entry = L.add("co", cid, zh, en, mid=mid, **meta)
        if had_legacy and mid and cid != legacy:
            L.redirect["co:" + legacy] = entry["eid"]
        return entry

    # ---- 公司：先按主数据对照，再挂每个模块本来的链接 ----
    tick2co = {}
    for c in reg["companies"]:
        e = company("dashboard", c["id"], c["id"], c.get("name_zh"), c.get("name_en"), region=c.get("region"))
        L.alias(e, c.get("name_zh"), "name_zh", "看板:registry")
        L.alias(e, c.get("name_en"), "name_en", "看板:registry")
        for li in c.get("listings", []):
            for v, vt in ticker_variants(li.get("exchange"), li.get("code")):
                L.alias(e, v, vt, "看板:registry")
        e["links"]["dash"] = c["id"]
    for t in cat["tickers"]:
        e = company("catalyst_companies", t["id"], "t-" + t["id"].lower(), t.get("name"), t.get("en"),
                    had_legacy=not t.get("dash"))
        L.alias(e, t.get("name"), "name_zh" if is_cjk(t.get("name")) else "name_en", "催化剂:tickers")
        L.alias(e, t.get("en"), "name_en", "催化剂:tickers")
        L.alias(e, t["id"], "ticker", "催化剂:tickers")
        # “AZN（纳斯达克 · 伦敦）”里的交易所或城市名不属于股票代码。
        codes = re.sub(r"[（(][^()（）]*[）)]", "", t.get("codes") or "")
        for code in re.split(r"[,/·\s]+", codes):
            if code:
                L.alias(e, code, "ticker", "催化剂:tickers")
        e["links"]["cat"] = t["id"]
        tick2co[t["id"]] = e["eid"]
    pyr_co = {}
    for c in pyr("companies.json"):
        e = company("pyramid_companies", c["id"], "p-" + c["id"], c.get("name"), c.get("en"),
                    had_legacy=c["id"] not in old_links)
        L.alias(e, c.get("name"), "name_zh" if is_cjk(c.get("name")) else "name_en", "金字塔:companies")
        L.alias(e, c.get("en"), "name_en", "金字塔:companies")
        e["links"]["pyr"] = c["id"]
        pyr_co[c["id"]] = e["eid"]

    for e in L.ent.values():
        if not e.get("mid"):
            continue
        for name in objects[e["mid"]]["names"]:
            # 候选叫法只供搜索。Merck / 默克等歧义词同时列出两个对象，不能首选其一。
            if name["source"] == "agent/search/aliases_pending.json":
                continue  # apply_seed 根据 seed_path 单独处理
            src = "主数据:" if name["status"] == "verified" else "待核:"
            L.alias(e, name["text"], name["type"], src + name["source"])

    # ---- 疾病 ----
    for d in pyr("diseases.json") + pyr("catalog.json"):
        e = L.add("dis", d["id"], d.get("name"), d.get("en"), area=d.get("area"))
        L.alias(e, d.get("name"), "name_zh", "金字塔:diseases")
        L.alias(e, d.get("en"), "name_en", "金字塔:diseases")
        e["links"]["pyr"] = d["id"]
    for did, n in (cat.get("dis") or {}).items():
        e = L.add("dis", did, n)
        L.alias(e, n, "name_zh" if is_cjk(n) else "name_en", "催化剂:dis")
        e["links"]["cat"] = did
    for s in pyr("subtypes.json"):
        e = L.add("dis", s["key"], s.get("name"), None, parent=s["dis"])
        L.alias(e, s.get("name"), "name_zh", "金字塔:subtypes")
        if s.get("target") and len(s["target"]) < 40:
            L.alias(e, s["target"], "alias", "金字塔:subtypes")
        e["links"]["pyr"] = s["key"]

    # ---- 靶点 ----
    for t in pyr("targets.json"):
        e = L.add("tgt", t["id"], t.get("name"), t.get("sym"))
        L.alias(e, t.get("sym"), "symbol", "金字塔:targets")
        L.alias(e, t.get("name"), "name_zh", "金字塔:targets")
        e["links"]["pyr"] = t["id"]

    # ---- 药 ----
    for d in pyr("drugs.json"):
        e = L.add("drug", d["id"], d.get("name"), d.get("en"), ph=d.get("phase"), mod=d.get("mod"),
                  cos=[pyr_co.get(c["c"], "p-" + c["c"]) for c in d.get("cos", [])], dis=[i["dis"] for i in d.get("inds", [])])
        nm, en = d.get("name") or "", d.get("en") or ""
        L.alias(e, nm, "name_zh" if is_cjk(nm) else latin_type(nm) if nm.islower() or CODE_RE.match(nm) else "brand", "金字塔:drugs")
        L.alias(e, en, latin_type(en), "金字塔:drugs")
        e["links"]["pyr"] = d["id"]
        e["links"]["hub"] = "drug/" + d["id"]
    for did, d in cat["drugs"].items():
        e = L.add("drug", did, d.get("n"), d.get("en"), ph=d.get("ph"), dis=[i[0] for i in d.get("i", [])])
        L.alias(e, d.get("n"), "name_zh" if is_cjk(d.get("n")) else "brand", "催化剂:drugs")
        L.alias(e, d.get("en"), latin_type(d.get("en") or ""), "催化剂:drugs")
        e["links"]["cat"] = did
    n_other = 0
    for a in pyr("assets.json"):
        if not a.get("drug"):
            continue
        e = L.get("drug:" + a["drug"])
        if e is None:
            continue
        for text, typ in a.get("names", []):
            if typ == "other":
                if JUNK_OTHER.search(text) or len(text) > 40:
                    n_other += 1
                    continue
                typ = "alias"
            L.alias(e, text, typ, "金字塔:assets")
    for p in pyr("pipeline.json"):
        e = p.get("drug") and L.get("drug:" + p["drug"])
        if e and p.get("asset") and len(p["asset"]) <= 40:
            L.alias(e, p["asset"], "brand" if not CODE_RE.match(p["asset"]) else "code", "金字塔:pipeline")

    # ---- 管线里还没归并到药物库的资产（申报原文） ----
    for t in cat["tickers"]:
        for a in t.get("xa") or []:
            if a.get("drug") and L.get("drug:" + a["drug"]):
                e = L.get("drug:" + a["drug"])
            else:
                e = L.add("asset", a["id"], a.get("n"), a.get("g"), ph=a.get("ph"), cos=[tick2co.get(t["id"])])
                e["links"]["cat"] = t["id"] + "#" + a["id"]
            for text in [a.get("n"), a.get("g")] + list(a.get("al") or []):
                if text and len(text) <= 40:
                    L.alias(e, text, "code" if CODE_RE.match(text) else ("name_zh" if is_cjk(text) else latin_type(text)), "催化剂:管线原文")

    # ---- 试验 ----
    for t in cat["trials"]:
        e = L.add("trial", t["id"], t.get("n"), None, nct=t.get("nct"), drug=t.get("d"), dis=t.get("dis"))
        for part in re.split(r"\s*/\s*", t.get("n") or ""):
            L.alias(e, part, "name_en", "催化剂:trials")
        L.alias(e, t.get("nct"), "nct", "催化剂:trials")
        e["links"]["cat"] = t["id"]
    for s in pyr("studies.json"):
        hit = [x for x in L.ent.values() if x["k"] == "trial" and s.get("nct") and x.get("nct") == s.get("nct")]
        e = hit[0] if hit else L.add("trial", "s-" + s["id"], s.get("name"), None, nct=s.get("nct"))
        L.alias(e, s.get("name"), "name_en", "金字塔:studies")
        L.alias(e, s.get("nct"), "nct", "金字塔:studies")
        e["links"]["pyr"] = s["id"]

    if seed_path and os.path.exists(seed_path):
        apply_seed(L, load(seed_path))
    return L


def apply_seed(L, seed):
    """待核叫法：{"aliases": [{"eid", "text", "type", "hint", "status", "source", "quote"}, ...]}。
    status 为 verified 且有 source 的记成“人工”，其余记成“待核”。返回找不到对象的 eid。"""
    for keep, drop, _why in seed.get("merge", []):
        L.merge(keep, drop)
    miss = []
    for a in seed.get("aliases", []):
        if isinstance(a, list):
            a = {"eid": a[0], "text": a[1], "type": a[2], "hint": a[3], "status": "pending"}
        e = L.get(a["eid"])
        if e is None:
            miss.append(a["eid"])
            continue
        ok = a.get("status") == "verified" and a.get("source")
        L.alias(e, a["text"], a["type"], ("人工:" if ok else "待核:") + (a.get("source") or a.get("hint") or ""))
    return miss


# ---------------- 检索 ----------------
TYPE_RANK = {"name_zh": 0, "name_en": 0, "inn": 0, "symbol": 0, "brand": 1, "code": 1, "ticker": 1, "nct": 1, "abbr": 2, "short": 2, "legacy": 3, "alias": 3}
KIND_RANK = {"drug": 0, "co": 1, "dis": 2, "tgt": 3, "trial": 4, "asset": 5}


def edit1(a, b, lim):
    """有限编辑距离（Damerau，换位算 1），超过 lim 返回 lim+1。"""
    if abs(len(a) - len(b)) > lim:
        return lim + 1
    prev2, prev = None, list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        best = cur[0]
        for j in range(1, len(b) + 1):
            c = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + c)
            if prev2 is not None and i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                cur[j] = min(cur[j], prev2[j - 2] + 1)
            best = min(best, cur[j])
        if best > lim:
            return lim + 1
        prev2, prev = prev, cur
    return prev[-1]


def bigrams(s):
    return {s[i:i + 2] for i in range(len(s) - 1)} if len(s) > 1 else {s}


class Index:
    def __init__(self, L):
        self.L = L
        self.rows = []                      # (key, eid, text, type)
        self.by_key = defaultdict(list)
        for e in L.ent.values():
            for text, typ, _ in e["al"]:
                k = key(text)
                if not k:
                    continue
                self.rows.append((k, e["eid"], text, typ))
                self.by_key[k].append(len(self.rows) - 1)

    def search(self, q, limit=10):
        qk = key(q)
        if not qk:
            return []
        best = {}

        def put(i, tier, how):
            k, eid, text, typ = self.rows[i]
            s = (tier, TYPE_RANK.get(typ, 3), len(k))
            if eid not in best or s < best[eid][0]:
                best[eid] = (s, text, typ, how)
        for i in self.by_key.get(qk, []):
            put(i, 0, "完全一致")
        short = len(qk) < (2 if is_cjk(q) else 3)
        if not short:
            for i, (k, eid, text, typ) in enumerate(self.rows):
                if k.startswith(qk) and k != qk:
                    put(i, 1, "开头一致")
                elif qk in k:
                    put(i, 2, "包含")
            if not best:
                if is_cjk(q):
                    qb = bigrams(qk)
                    for i, (k, eid, text, typ) in enumerate(self.rows):
                        if is_cjk(text):
                            kb = bigrams(k)
                            j = len(qb & kb) / len(qb | kb)
                            if j >= 0.5:
                                put(i, 3, "字面相近")
                elif len(qk) >= 5:
                    lim = 1 if len(qk) < 9 else 2
                    for i, (k, eid, text, typ) in enumerate(self.rows):
                        if abs(len(k) - len(qk)) <= lim and edit1(qk, k, lim) <= lim:
                            put(i, 3, "拼写相近")
        out = []
        for eid, (s, text, typ, how) in best.items():
            e = self.L.ent[eid]
            out.append({"eid": eid, "k": e["k"], "n": e["n"], "en": e["en"], "via": text, "type": typ, "how": how, "s": s})
        out.sort(key=lambda r: (r["s"][0], KIND_RANK[r["k"]], r["s"][1], r["s"][2]))
        return out[:limit]


def main(argv=None):
    """命令行：python -m agent.search.names 'K药' 'MK-3475' —— 看名录把一个叫法认成什么。"""
    import argparse
    ap = argparse.ArgumentParser(description="名录查名字")
    ap.add_argument("q", nargs="+")
    ap.add_argument("--root", default=".")
    a = ap.parse_args(argv)
    L = build(a.root, os.path.join(os.path.dirname(os.path.abspath(__file__)), "aliases_pending.json"))
    ix = Index(L)
    for q in a.q:
        hits = ix.search(q, 5)
        print(q, "→", "；".join("%s %s（%s，%s“%s”）" % (h["k"], h["n"], h["eid"], h["how"], h["via"]) for h in hits) or "没认出")


if __name__ == "__main__":
    main()
