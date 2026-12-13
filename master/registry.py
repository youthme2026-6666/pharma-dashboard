"""只读各模块已登记的身份和本地核验凭据。待核名称不用于合并对象。"""
import json
import re
from collections import defaultdict

from agent.search.names import company_variants, is_cjk, key, ticker_variants


REGISTRY = "companies/registry.json"
TICKERS = "catalyst/data/tickers.json"  # dist 省掉了 pyr 和非上市公司
CAT = "catalyst/dist/site/catalysts.json"
PYR = "disease_pyramid/data/"
LINKS = "disease_pyramid/config/dashboard_links.json"
SEEDS = "agent/search/aliases_pending.json"
SNAPSHOT = "catalyst/data/_ctgov_snapshot.json"

# 2026-12-12 读取巨潮官方股票清单 stockList（6271 条），按 code 唯一命中。
# 保留原记录各字段，便于离线复核。新公司或代码、简称、orgId 变化时不得沿用本次证明。
CNINFO_URL = "https://www.cninfo.com.cn/new/data/szse_stock.json"
CNINFO_DATE = "2026-12-12"
CNINFO = {r["code"]: r for r in (
    {"code":"000661","pinyin":"ccgx","category":"A股","orgId":"gssz0000661","zwjc":"长春高新"},
    {"code":"002821","pinyin":"kly","category":"A股","orgId":"9900026806","zwjc":"凯莱英"},
    {"code":"300122","pinyin":"zfsw","category":"A股","orgId":"9900014108","zwjc":"智飞生物"},
    {"code":"300347","pinyin":"tgyy","category":"A股","orgId":"9900022262","zwjc":"泰格医药"},
    {"code":"300759","pinyin":"klhc","category":"A股","orgId":"9900035581","zwjc":"康龙化成"},
    {"code":"300760","pinyin":"mryl","category":"A股","orgId":"9900035304","zwjc":"迈瑞医疗"},
    {"code":"600196","pinyin":"fxyy","category":"A股","orgId":"gssh0600196","zwjc":"复星医药"},
    {"code":"600276","pinyin":"hryy","category":"A股","orgId":"gssh0600276","zwjc":"恒瑞医药"},
    {"code":"603259","pinyin":"ymkd","category":"A股","orgId":"9900035584","zwjc":"药明康德"},
    {"code":"688180","pinyin":"jssw","category":"A股","orgId":"gfbj0833330","zwjc":"君实生物"},
    {"code":"688271","pinyin":"lyyl","category":"A股","orgId":"9900048090","zwjc":"联影医疗"},
)}


def _read(root, path):
    return json.loads((root / path).read_text(encoding="utf-8"))


def _slug(s):
    return re.sub("[^a-z0-9_.]+", "_", s.lower()).strip("_")


def _new(objects, kind, slug):
    mid = kind + ":" + _slug(slug)
    if not _slug(slug) or mid in objects:
        raise ValueError("主数据编号为空或重复 " + mid)
    obj = {"id": mid, "type": kind, "status": "pending", "names": [], "stmts": []}
    objects[mid] = obj
    return obj


def _name(obj, text, path, typ=None, checked=None, derived_from=None):
    if not text or not key(text):
        return
    typ = typ or ("name_zh" if is_cjk(text) else "name_en")
    row = {"text": text, "type": typ, "source": path, "quote": derived_from or text,
           "status": "verified" if checked else "pending"}
    if checked:
        row.update(date=checked, method="official_api")
    if derived_from:
        row["method"] = "derived"
    if row not in obj["names"]:
        obj["names"].append(row)


def _statement(obj, p, v, path, quote, checked=None, url=None):
    src = {"path": path, "quote": quote}
    if url:
        src["url"] = url
    if checked:
        src["date"] = checked
    stmt = {"p": p, "v": v, "src": src,
            "method": "official_api" if checked else "curated",
            "status": "verified" if checked else "pending"}
    if stmt not in obj["stmts"]:
        obj["stmts"].append(stmt)


def _anchor(obj, kind, value, path, quote=None, checked=None, url=None):
    _statement(obj, "anchor", {"kind": kind, "value": value}, path, quote or value, checked, url)


def _dashboard(root, company, obj, issues):
    """SEC 代码清单只核 ticker/CIK，不把未核的其他市场、公司译名一同升级。"""
    cid = company["id"]
    path = "state/" + cid + "/state.json"
    state = _read(root, path) if (root / path).exists() else {}
    checked = state.get("identity_checked") if company.get("status") != "removed" else None
    _name(obj, company.get("name_zh"), REGISTRY)
    _name(obj, company.get("name_en"), REGISTRY, "name_en")
    listings = company["listings"]
    ticker = state.get("ticker")
    cik, declared = state.get("cik"), company.get("sec_cik")
    if declared:
        _anchor(obj, "cik", declared, REGISTRY)
    if declared and not cik and company.get("status") != "removed":
        # 礼来专用流程不存代码核验结果，资金层也按 SEC 股票清单查过 CIK。
        for li in listings:
            if li["exchange"] not in ("NYSE", "NASDAQ"):
                continue
            raw = "agent/funding/raw/" + li["code"] + ".json"
            if (root / raw).is_file():
                funding = _read(root, raw)
                if funding.get("id") == li["code"] and funding.get("sec", {}).get("cik"):
                    path, ticker, cik = raw, li["code"], funding["sec"]["cik"]
                    checked = funding.get("collected")
                    state = {"name": funding["sec"].get("sec_name")}
                    break
    if cik:
        agrees = (re.fullmatch(r"[0-9]{10}", cik) and (not declared or declared == cik)
                  and any(li["exchange"] in ("NYSE", "NASDAQ") and li["code"] == ticker
                          for li in listings))
        if not agrees:
            issues.append({"kind": "cik_conflict", "id": obj["id"], "source": path,
                           "ticker": ticker, "cik": cik, "declared": declared})
        date = checked if agrees else None
        _anchor(obj, "cik", cik, path, checked=date)
        if date:
            _name(obj, ticker, path, "ticker", date)
            _name(obj, state.get("name"), path, "name_en", date)

    for li in listings:
        ex, code = li["exchange"], li["code"]
        _anchor(obj, "listing", ex + ":" + code, REGISTRY, code)
        for text, typ in ticker_variants(ex, code):
            _name(obj, text, REGISTRY, typ, derived_from=code if text != code else None)
        if ex == "HKEX":
            sid = str(li.get("hkex_stock_id") or "")
            if sid:
                _anchor(obj, "hkex_stock_id", sid, REGISTRY)
            if company["source"] == "hkex" and state.get("hkex_stock_id"):
                current = str(state["hkex_stock_id"])
                date = checked if (not sid or current == sid) and current.isdigit() else None
                if sid and current != sid:
                    issues.append({"kind": "hkex_conflict", "id": obj["id"], "source": path,
                                   "stock_id": current, "declared": sid})
                _anchor(obj, "hkex_stock_id", current, path, checked=date)
                if date:
                    _name(obj, state.get("hkex_name"), path, "name_en", date)
        if li.get("cninfo_org_id"):
            org = li["cninfo_org_id"]
            _anchor(obj, "cninfo_org_id", org, REGISTRY)
            local = state.get("cninfo_name")
            _name(obj, local, path)
            hit = CNINFO.get(code)
            if company["source"] != "cninfo" or not hit or company.get("status") == "removed":
                continue
            # check_org 未命中时也会写 identity_checked，日期本身不构成证明。
            quote = json.dumps(hit, ensure_ascii=False, separators=(",", ":"))
            if (hit["orgId"] != org or hit["zwjc"] != company.get("name_zh")
                    or hit["zwjc"] != local or ex != ("SSE" if code.startswith("6") else "SZSE")):
                issues.append({"kind": "cninfo_conflict", "id": obj["id"], "source": CNINFO_URL,
                               "declared": org, "quote": quote})
                continue
            _anchor(obj, "cninfo_org_id", org, "master/registry.py", quote, CNINFO_DATE, CNINFO_URL)
            _name(obj, hit["zwjc"], CNINFO_URL, "name_zh", CNINFO_DATE)
            _name(obj, code, CNINFO_URL, "ticker", CNINFO_DATE)
    if company.get("status") == "removed":
        _statement(obj, "dashboard_status", "removed", REGISTRY, "removed")


def _other_listing(obj, row):
    # 只解析已写明市场的交易代码，瑞士标记仅表示国家。
    suffixes = {"SH": "SSE", "SZ": "SZSE", "HK": "HKEX", "T": "TSE"}
    suffix = row["id"].rsplit(".", 1)
    if len(suffix) == 2 and suffix[1] in suffixes:
        ex, code = suffixes[suffix[1]], suffix[0]
    else:
        match = re.search(r"(\d+)（东京）", row.get("codes", ""))
        if not match:
            _anchor(obj, "ticker", row["id"], TICKERS, row.get("codes") or row["id"])
            return
        ex, code = "TSE", match[1]
    if ex == "HKEX":
        code = code.zfill(5)
    _anchor(obj, "listing", ex + ":" + code, TICKERS, row["codes"])
    for text, typ in ticker_variants(ex, code):
        _name(obj, text, TICKERS, typ, derived_from=row["codes"])


def _companies(root, objects, maps, issues):
    dash, cat, pyr = (maps[k] for k in ("dashboard", "catalyst_companies", "pyramid_companies"))
    links = _read(root, LINKS)["companies"]
    contacts = defaultdict(set)
    for row in _read(root, REGISTRY)["companies"]:
        obj = _new(objects, "co", row["id"])
        dash[row["id"]] = obj["id"]
        _dashboard(root, row, obj, issues)
    for pid, cid in links.items():
        contacts[pid].add(dash.get(cid))
    tickers = _read(root, TICKERS)
    for row in tickers["tickers"]:
        code, cid = row["id"], row.get("dash")
        if code in cat:
            raise ValueError("重复催化剂股票编号 " + code)
        if cid and cid not in dash:
            issues.append({"kind": "unknown_dashboard", "old": code, "dashboard": cid})
            cat[code] = None
            continue
        # 股票所对应的母公司与金字塔药企有业务关系，不能当作同一法人。
        parent = "母公司" in row["name"]
        if cid:
            obj = objects[dash[cid]]
        else:
            slug = _slug(row["en"])
            obj = _new(objects, "co", slug if "co:" + slug not in objects else "cat_" + code)
            _other_listing(obj, row)
        cat[code] = obj["id"]
        _name(obj, row["name"], TICKERS)
        _name(obj, row.get("en"), TICKERS, "name_en")
        _name(obj, code, TICKERS, "ticker")
        for pid in row.get("pyr", []):
            if parent:
                issues.append({"kind": "parent_company", "old": pid, "parent": obj["id"],
                               "source": TICKERS, "quote": row["name"]})
            else:
                contacts[pid].add(obj["id"])

    path = PYR + "companies.json"
    for row in _read(root, path):
        pid = row["id"]
        ids = contacts[pid]
        # 已有跳转可能只指向公司组的一家，不能把整个组合并过去。
        if "/" in row["name"]:
            pyr[pid] = None
            issues.append({"kind": "company_group", "old": pid, "source": path,
                           "quote": row["name"], "candidates": sorted(ids - {None})})
            continue
        if len(ids) > 1 or None in ids:
            pyr[pid] = None
            issues.append({"kind": "company_conflict", "old": pid, "source": LINKS,
                           "candidates": sorted(ids - {None})})
            continue
        if ids:
            obj = objects[next(iter(ids))]
        else:
            slug = pid if "co:" + _slug(pid) not in objects else "pyr_" + pid
            obj = _new(objects, "co", slug)
        pyr[pid] = obj["id"]
        _name(obj, row["name"], path)
        _name(obj, row.get("en"), path, "name_en")
        _name(obj, tickers.get("unlisted", {}).get(pid), TICKERS)

    for obj in list(objects.values()):
        for name in list(obj["names"]):
            if name["type"] in ("name_en", "name_zh"):
                for short, typ in company_variants(name["text"]):
                    _name(obj, short, name["source"], typ, derived_from=name["text"])


def _concepts(root, objects, maps, cat):
    diseases, targets = maps["diseases"], maps["targets"]
    for filename in ("diseases", "catalog", "subtypes"):
        path = PYR + filename + ".json"
        for row in _read(root, path):
            did = row.get("key", row["id"])
            obj = _new(objects, "dis", did)
            diseases[did] = obj["id"]
            _name(obj, row["name"], path)
            _name(obj, row.get("en"), path, "name_en")
            if filename == "subtypes":
                _statement(obj, "is_a", diseases[row["dis"]], path, row["dis"])
    for did, name in cat["dis"].items():
        if did not in diseases:
            diseases[did] = _new(objects, "dis", did)["id"]
        _name(objects[diseases[did]], name, CAT)
    aliases = _read(root, PYR + "aliases.json")["ids"]
    for section in ("disease", "subtype"):
        for old, current in aliases.get(section, {}).items():
            if old in diseases and diseases[old] != diseases[current]:
                raise ValueError("疾病跳转与旧编号冲突 " + old)
            diseases[old] = diseases[current]
    path = PYR + "targets.json"
    for row in _read(root, path):
        obj = _new(objects, "tgt", row["id"])
        targets[row["id"]] = obj["id"]
        _name(obj, row.get("sym"), path, "symbol")
        _name(obj, row.get("name"), path)


def _trials(root, objects, maps, issues, cat):
    studies = PYR + "studies.json"
    snapshot = _read(root, SNAPSHOT) if (root / SNAPSHOT).exists() else {}
    # 同一 NCT 的分队列仍用一个试验号。组合行不按首个 NCT 或第一个名字归并。
    for module, path, rows in (("catalyst_trials", CAT, cat["trials"]),
                               ("studies", studies, _read(root, studies))):
        for row in rows:
            old = row["id"]
            if old in maps[module]:
                raise ValueError("重复试验编号 " + old)
            name = row.get("n") or row["name"]
            nct = (row.get("nct") or "").strip().upper()
            if (nct and not re.fullmatch("NCT[0-9]{8}", nct)) or re.search(r"\s/\s", name):
                issues.append({"kind": "trial_group", "module": module, "old": old,
                               "source": path, "quote": name, "nct": nct})
                maps[module][old] = None
                continue
            if nct:
                obj = objects.get("trl:" + nct.lower()) or _new(objects, "trl", nct)
                _anchor(obj, "nct", nct, path)
                _name(obj, nct, path, "nct")
                hit = snapshot.get(nct, {})
                if module == "catalyst_trials" and hit.get("ref") == old and hit.get("updated"):
                    _anchor(obj, "nct", nct, SNAPSHOT, checked=hit["updated"])
                    _name(obj, nct, SNAPSHOT, "nct", hit["updated"])
            else:
                obj = _new(objects, "trl", ("study_" if module == "studies" else "") + old)
            _name(obj, name, path)
            maps[module][old] = obj["id"]


def _aliases(root, objects, maps):
    if (root / SEEDS).exists():
        for row in _read(root, SEEDS)["aliases"]:
            kind, old = row["eid"].split(":", 1)
            module = {"dis": "diseases", "tgt": "targets", "co": "dashboard"}.get(kind)
            if module and maps[module].get(old):
                _name(objects[maps[module][old]], row["text"], SEEDS, row.get("type", "alias"))
    # SPEC §3 已知的地区歧义。两个名字都必须要求进一步区分。
    for mid in ("co:mrk", "co:merckkgaa"):
        if mid in objects:
            for text in ("Merck", "默克"):
                _name(objects[mid], text, "master/SPEC.md", "alias",
                      derived_from="Merck 指默沙东或德国默克")


def _check(objects, issues):
    names, anchors = defaultdict(set), defaultdict(set)
    for mid, obj in objects.items():
        for name in obj["names"]:
            names[obj["type"], key(name["text"])].add(mid)
        for stmt in obj["stmts"]:
            if stmt["p"] == "anchor":
                v = stmt["v"]
                anchors[v["kind"], v["value"]].add(mid)
    blocked = set()
    for (kind, value), ids in sorted(anchors.items()):
        if len(ids) > 1:
            blocked.update(ids)
            issues.append({"kind": "anchor_conflict", "anchor": kind,
                           "value": value, "candidates": sorted(ids)})
    for (kind, normalized), ids in sorted(names.items()):
        if len(ids) > 1:
            issues.append({"kind": "ambiguous_name", "type": kind, "key": normalized,
                           "candidates": sorted(ids)})
            for mid in ids:
                for name in objects[mid]["names"]:
                    if key(name["text"]) == normalized:
                        name["ambiguous"] = True
                        name["status"] = "pending"
    for mid, obj in objects.items():
        if mid in blocked:
            for row in obj["names"] + obj["stmts"]:
                row["status"] = "pending"
        elif any(s["p"] == "anchor" and s["status"] == "verified" for s in obj["stmts"]):
            obj["status"] = "verified"


def collect(root):
    """返回候选对象、按来源划分的旧编号对照和需复核的冲突。没有网络请求或写入。"""
    objects, issues = {}, []
    maps = {k: {} for k in ("dashboard", "pyramid_companies", "catalyst_companies",
                             "diseases", "targets", "catalyst_trials", "studies")}
    cat = _read(root, CAT)
    _companies(root, objects, maps, issues)
    _concepts(root, objects, maps, cat)
    _trials(root, objects, maps, issues, cat)
    _aliases(root, objects, maps)
    _check(objects, issues)
    return objects, maps, issues
