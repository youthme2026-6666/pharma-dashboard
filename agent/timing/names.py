"""时间线索用的名录：每家公司的 CIK、它的药（药 id → 所有叫法）、已知试验名。叫法全部取自仓库已有的清单，不另抄一份。

药 id 和催化剂用的一样：疾病金字塔的药 id，或 catalyst/data/mech.json named 里登记的 x_ 开头的 id。
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _load(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return json.load(f)


# 太普通、会在财报里到处撞上的叫法
STOP = {"insulin", "aspirin", "vaccine", "estradiol", "placebo", "chemotherapy", "docetaxel", "carboplatin", "cisplatin", "paclitaxel", "pemetrexed", "gemcitabine", "bortezomib", "lenalidomide",
        "dexamethasone", "prednisone", "influenza vaccine", "covid-19 vaccine", "rsv vaccine", "botulinum toxin", "immunoglobulin", "albumin", "glucose", "sodium"}


def drug_names():
    """药 id → {names: [叫法], cos: [公司 id]}。"""
    out = {}

    def add(i, names, cos):
        r = out.setdefault(i, {"names": [], "cos": [], "combo": False})
        for n in names:
            r["combo"] = r["combo"] or bool(re.search(r"[A-Za-z]{4}\s?[+/]\s?[A-Za-z]{4}| and ", n or ""))
            for part in split_name(n):
                if part.lower() not in STOP and part not in r["names"]:
                    r["names"].append(part)
        for c in cos:
            if c and c not in r["cos"]:
                r["cos"].append(c)

    for d in _load("disease_pyramid/data/drugs.json"):
        add(d["id"], [d.get("en"), d.get("name")], [c["c"] for c in d.get("cos") or []])
    for i, v in _load("catalyst/data/mech.json")["named"].items():
        if not i.startswith("_"):
            add(i, [v["name"]] + list(v.get("al") or []), v["cos"])
    for i, al in _load("agent/timing/universe.json").get("aliases", {}).items():
        add(i, al, [])
    for i, xs in _load("catalyst/data/mech.json")["links"].items():          # 金字塔缺的公司关系
        if i in out and isinstance(xs, list):
            add(i, [], [x["c"] for x in xs if x.get("kind") in ("own", "partner")])
    key = lambda n: re.sub(r"^(?:oral|subcutaneous|sc|iv)(?=[a-z])", "", re.sub(r"[^a-z0-9]", "", n.lower()))
    known = {}
    for i, r in out.items():
        for n in r["names"]:
            for c in r["cos"]:
                known.setdefault((c, key(n)), i)
    for a in _load("disease_pyramid/data/assets.json"):
        nm = [n for n, k in a.get("names") or [] if k in ("inn", "code", "brand")]
        i = a.get("drug") or next((known[(a.get("co"), key(p))] for n in nm for p in split_name(n) if (a.get("co"), key(p)) in known), None)
        if i:
            add(i, nm, [a.get("co")])
        elif nm:                                   # 还没归并到药物库的公司资产：也抄，编号写成 asset:…，催化剂那边列进“有时间、没药”的清单
            add("asset:" + a["id"], [n for n in nm if len(n) >= 5], [a.get("co")])
    # 复方拆出来的单个成分，如果本身是另一个药的名字，就不算复方的叫法（Yeztugo 的来那帕韦 ≠ 比克替拉韦 / 来那帕韦复方）
    whole = {}
    for i, r in out.items():
        if len(r["names"]) and not r["combo"]:
            for n in r["names"]:
                whole.setdefault(n.lower(), i)
    for i, r in out.items():
        if r.pop("combo"):
            r["names"] = [n for n in r["names"] if whole.get(n.lower(), i) == i]
    return out


def split_name(n):
    """“zasocitinib（TAK-279）”“A + B” → 拆成各个英文叫法。中文留给公告用。"""
    n = re.sub(r"[®™©]", "", n or "")
    out = []
    for p in re.split(r"[（）()、/]| \+ |，|[一-龥]+", n):
        p = p.strip(" -;:")
        if len(p) >= 4 and re.search(r"[A-Za-z]{2}", p):
            out.append(p)
    return out


def trial_names():
    out = set()
    for t in _load("disease_pyramid/data/trials.json"):
        for p in re.split(r"\s*/\s*", t.get("name") or ""):
            out.add(re.sub(r"\s*(?:SQ|NSQ)$", "", re.sub(r"（.*?）", "", p).strip()))
    disc = os.path.join(ROOT, "catalyst/data/_ctgov_discover.json")
    if os.path.exists(disc):
        for rs in (_load("catalyst/data/_ctgov_discover.json").get("drugs") or {}).values():
            for r in rs:
                if r.get("acronym"):
                    out.add(r["acronym"].strip())
    for c in _load("catalyst/data/curated.json")["events"]:
        if c.get("trial_name"):
            out.add(re.sub(r"\s*(?:SQ|NSQ)$", "", c["trial_name"]))
    return sorted(t for t in out if len(t) >= 5 and re.search(r"[A-Z0-9]", t) and re.search(r"[A-Za-z]", t) and not re.search(r"[一-龥]", t))


def companies(sec=None):
    """要读 SEC 文件的公司：[{id, cik, aliases, trials, fye}]，以及代码清单里查不到的。sec=None 时不查 CIK（测试用）。"""
    tk, mech, uni = _load("catalyst/data/tickers.json"), _load("catalyst/data/mech.json"), _load("agent/timing/universe.json")
    reg = _load("companies/registry.json")
    reg = {r["id"]: r for r in (reg if isinstance(reg, list) else reg["companies"])}
    want = {}
    for t in tk["tickers"]:
        ids = list(t.get("pyr") or []) + [k for k, v in mech["company_ticker"].items() if v == t["id"]]
        r = reg.get(t.get("dash") or "") or {}
        us = next((x["code"] for x in r.get("listings") or [] if x.get("exchange") in ("NYSE", "NASDAQ", "Nasdaq", "NYSE American")), None)
        # 没在看板里的外国公司，股票代码可能撞上别的美股（罗氏 ROG ≠ Rogers），不拿来查
        code = us or (t["id"] if t.get("dash") and re.fullmatch(r"[A-Z]{1,5}", t["id"]) and t["group"] in ("us_pharma", "us_bio", "eu_jp") else None)
        if ids and (code or r.get("sec_cik")):
            want[ids[0]] = {"id": ids[0], "ids": sorted(set(ids)), "ticker": code, "cik": int(r["sec_cik"]) if r.get("sec_cik") else None}
    for x in uni["extra"]:
        want[x["id"]] = dict({"ids": [x["id"]], "cik": None}, **x)
    drugs, trials = drug_names(), trial_names()
    ciks = {}
    if sec is not None:
        data = sec.json("https://www.sec.gov/files/company_tickers.json", ttl=86400)
        ciks = {str(v["ticker"]).upper(): int(v["cik_str"]) for v in data.values()}
    out, miss = [], []
    for c in want.values():
        c["aliases"] = {i: d["names"] for i, d in drugs.items() if d["names"] and set(d["cos"]) & set(c["ids"])}
        c["fye"] = c.get("fye") or uni["fye"].get(c["id"], 12)
        c["trials"] = trials
        if not c["cik"]:
            c["cik"] = ciks.get((c.get("ticker") or "").upper())
        if not c["aliases"]:
            continue
        if not c["cik"] and sec is not None:
            miss.append(c["id"])
            continue
        out.append(c)
    return out, miss
