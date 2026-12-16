"""Offline reconciliation. Source IDs and reported amounts always survive a match.
Only the evidence ledger and explicitly reviewed additions can establish a new identity.
"""
import csv
from agent.core.product_sources import merge_segments
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

from agent.core.segment_names import public_zh, public_en
from agent.search.names import key, is_cjk, latin_type


def read(path, default=None):
    if default is not None and not path.is_file():
        return default
    return json.loads(path.read_text(encoding="utf8"))


def slug(s):
    s = re.sub(r"[^a-z0-9_.]+", "_", s.lower()).strip(".")
    return s


def stable(s):
    return slug(s) if slug(s).strip("_.") else hashlib.sha256(s.encode()).hexdigest()[:16]


def combo(text):
    return bool(re.search(r"[+＋/／、;；&]|\band\b|\bwith\b|联合|复方", text, re.I))


def sales_brand(text):
    """收入表里“品牌名 + Sales / Revenue（, Net）”这一行就是这个品牌的销售额（Ionis “TRYNGOLZA Sales, Net”），按品牌名认。
    只认剩下的是一个全大写的品牌词；“TEGSEDI and WAYLIVRA Revenue, Net”这类多品牌合计、“Product sales”这类收入类型不动。"""
    m = re.fullmatch(r"([A-Z][A-Z0-9\-]{2,})\s+(?:Product\s+)?(?:Sales|Revenues?)(?:,?\s+Net)?", (text or "").strip(), re.I)
    return m.group(1) if m and m.group(1).isupper() else text


def quoted(text, quote):
    # Allow typography changes in codes, but MK-34 cannot prove MK-3475.
    if not text or not quote:
        return False
    if is_cjk(text):
        return text in quote
    words = re.split(r"[\s‐‑–—-]+", text.strip())
    pat = r"[\s‐‑–—-]*".join(map(re.escape, words))
    return bool(re.search(r"(?<![a-z0-9])" + pat + r"(?![a-z0-9])", quote, re.I))


def evidence_rows(rows):
    """Resolve linked multilingual evidence independent of the order it was added."""
    available = defaultdict(set)
    waiting = list(rows)
    while waiting:
        left = []
        for r in waiting:
            inn = r["sub"].strip()
            label = r.get("brand") or ""
            cn = r.get("brand_zh") or ""
            src = {x: r.get(x, "") for x in ("date", "url", "quote")}
            q = src["quote"]
            if (not inn or not q or not urlparse(src["url"]).hostname or
                    not src["url"].startswith("https://") or
                    combo(inn) or combo(label)):
                raise ValueError("药名证据缺少来源或含组合，需复核 " + str(r)[:150])
            new = set(r.get("names") or []) | {n for n in (label, cn) if n}
            known = available[inn] | {inn}
            if not any(quoted(n, q) for n in known) or any(not quoted(n, q) for n in new - known):
                left.append(r)
                continue
            if label and not quoted(label, q) and (label not in known or not quoted(cn, q)):
                left.append(r)
                continue
            available[inn].update(new)
            yield r, src
        if len(left) == len(waiting):
            raise ValueError("证据与已知名称未连通或摘句缺词 (%d) %s" % (len(left), str(left[:2])[:600]))
        waiting = left


def add_name(obj, text, typ, source, status="pending", **kw):
    if not text or not key(text):
        return
    a = dict(text=text, type=typ, source=source, status=status, **kw)
    if a not in obj["names"]:
        obj["names"].append(a)


def statement(obj, prop, value, src, status="pending", method="curated"):
    s = dict(p=prop, v=value, src=src, method=method, status=status)
    if s not in obj["stmts"]:
        obj["stmts"].append(s)


def links(obj, predicate):
    return [s["v"] for s in obj["stmts"] if s["p"] == predicate and s["status"] == "verified"]


class Matcher:
    """Exact matches only. A brand can identify an ingredient, never vice versa."""
    def __init__(self, objects):
        self.objects = objects
        self.index = defaultdict(lambda: defaultdict(set))
        self.candidates = defaultdict(lambda: defaultdict(set))
        self.scope = defaultdict(set)
        for mid, o in objects.items():
            kind = o["type"]
            for a in o["names"]:
                k = key(a["text"])
                self.candidates[k][kind].add(mid)
                if a["status"] != "verified" or a["type"] in ("nick", "short", "part"):
                    continue
                self.index[k][kind].add(mid)
                if kind == "prd":
                    self.index[k]["sub"].update(links(o, "contains"))
                if a.get("context"):
                    self.scope[k, mid].add(a["context"])

    def resolve(self, text, kind="sub", company=None):
        k = key(text)
        if not k or (kind in ("sub", "prd") and combo(text)):
            return {"status": "blocked", "id": None, "candidates": []}
        ids = set(self.index.get(k, {}).get(kind, ()))
        if company:
            ids = {i for i in ids if not self.scope.get((k, i)) or company in self.scope[k, i]}
        candidates = sorted(ids or self.candidates.get(k, {}).get(kind, ()))
        decision = ("verified" if len(ids) == 1 else "ambiguous" if len(candidates) > 1
                    else "pending" if candidates else "unmatched")
        return {"status": decision, "id": next(iter(ids)) if len(ids) == 1 else None, "candidates": candidates}


class Catalog:
    def __init__(self, root):
        from .registry import collect
        self.root = Path(root)
        self.objects, self.maps, self.issues = collect(self.root)
        self.redirects = {}
        self.sales = {}
        self.history = {}
        self.aliases = defaultdict(list)
        self.eids = {}
        self._drugs()
        self.matcher = Matcher(self.objects)
        self._programs()
        self.matcher = Matcher(self.objects)
        self._index()
        self._conflicts()

    def obj(self, kind, short, status="pending"):
        mid = kind + ":" + stable(short)
        o = self.objects.setdefault(mid, dict(id=mid, type=kind, status=status, names=[], stmts=[]))
        if status == "verified":
            o["status"] = status
        return o

    def bind(self, module, ident, mid):
        table = self.maps.setdefault(module, {})
        if ident in table and table[ident] != mid:
            raise ValueError("重复映射 %s/%s" % (module, ident))
        table[ident] = mid

    def _drugs(self):
        folder = self.root / "disease_pyramid/data"
        cat = read(self.root / "catalyst/dist/site/catalysts.json")
        drugs = read(folder / "drugs.json")
        pending = read(self.root / "agent/search/aliases_pending.json")
        evidence = read(self.root / "master/evidence/drugs.json", [])
        evidence += read(self.root / "master/evidence/reviewed.json", [])
        inn_by_id, brand_by_id = {}, {}
        translated = {(r["sub"], r["brand_zh"]): r["brand"] for r in evidence if r.get("brand") and r.get("brand_zh")}
        for r, src in evidence_rows(evidence):
            inn = r["sub"]
            o = self.obj("sub", inn, "verified")
            if inn_by_id.setdefault(o["id"], inn) != inn:
                raise ValueError("成分编号冲突 " + inn)
            kw = dict(status="verified", quote=src["quote"], date=src["date"])
            if quoted(inn, src["quote"]):
                add_name(o, inn, "inn", src["url"], **kw)
                statement(o, "anchor", dict(kind="inn", value=inn), src, "verified", "company")
            for n in r.get("names") or []:
                if quoted(n, src["quote"]):
                    typ = "name_zh" if is_cjk(n) else latin_type(n)
                    ctx = {"context": r["company"]} if r.get("company") and typ == "code" else {}
                    add_name(o, n, typ, src["url"], **kw, **ctx)
            if r.get("brand") or r.get("brand_zh"):
                brand = r.get("brand") or translated.get((inn, r["brand_zh"]), r["brand_zh"])
                prod = self.obj("prd", brand, "verified")
                if brand_by_id.setdefault(prod["id"], (key(brand), o["id"])) != (key(brand), o["id"]):
                    raise ValueError("同品牌成分冲突，须核对剂型 " + brand)
                for label in (brand, r.get("brand_zh")):
                    if quoted(label, src["quote"]):
                        add_name(prod, label, "brand", src["url"], **kw)
                statement(prod, "contains", o["id"], src, "verified", "company")
        matcher = Matcher(self.objects)
        # Preserve the original IDs even when the same legacy ID occurs in both modules.
        for module, rows, path in [
                ("pyramid_drugs", drugs, "disease_pyramid/data/drugs.json"),
                ("catalyst_drugs", [dict(d, id=i, name=d.get("n")) for i, d in cat["drugs"].items()],
                 "catalyst/dist/site/catalysts.json")]:
            for d in rows:
                did = d["id"]
                labels = [n for n in (d.get("en"), d.get("name")) if n]
                regimen = did.startswith("reg_") or any(combo(n) for n in labels)
                hits = {matcher.resolve(t)["id"] for t in labels} - {None}
                # Some sources put an INN / sponsor code in one field. Accept it
                # only if every part independently resolves to the same verified ID.
                if regimen and not did.startswith("reg_") and any("/" in n for n in labels):
                    parts = [part.strip() for n in labels for part in n.split("/")]
                    ids = {matcher.resolve(n)["id"] for n in parts}
                    if len(ids) == 1 and None not in ids:
                        hits, regimen = ids, False
                prior = self.maps.get("pyramid_drugs", {}).get(did)
                if prior and (not hits or hits == {prior}):
                    obj = self.objects[prior]
                elif len(hits) == 1 and not regimen:
                    obj = self.objects[next(iter(hits))]
                else:
                    if len(hits) > 1:
                        self.issues.append(["drug_conflict", did, sorted(hits)])
                    candidate = "sub:" + stable(did)
                    obj = self.obj("rgm" if regimen else "sub",
                                   ("legacy." if candidate in inn_by_id else "") + did)
                self.bind(module, did, obj["id"])
                for n in labels:
                    add_name(obj, n, "name_zh" if is_cjk(n) else latin_type(n), path + "#" + did)
                self.eids.setdefault(obj["id"], "drug:" + did)
        redirects = read(folder / "aliases.json")["ids"]["drug"]
        for old, to in redirects.items():
            seen = {old}
            while to in redirects:
                if to in seen:
                    raise ValueError("跳转环 " + old)
                seen.add(to)
                to = redirects[to]
            dest = self.maps["pyramid_drugs"].get(to)
            self.bind("legacy_drugs", old, dest)
            if dest:
                self.redirects["drug:" + old] = dest
        for a in pending["aliases"]:
            if a["eid"].startswith("drug:"):
                mid = self.maps["pyramid_drugs"].get(a["eid"][5:]) or self.maps["catalyst_drugs"].get(a["eid"][5:])
                if mid:
                    add_name(self.objects[mid], a["text"], a["type"], "agent/search/aliases_pending.json")
        for r in read(folder / "regimens.json"):
            o = self.obj("rgm", r["id"])
            add_name(o, r["name"], "name_zh", "disease_pyramid/data/regimens.json")
            self.bind("regimens", r["id"], o["id"])
        for x in cat["events"]:
            prior = self.maps["catalyst_drugs"].get(x.get("drug"))
            exact = matcher.resolve(x.get("dn") or "")["id"]
            if prior and exact and prior != exact:
                self.issues.append(["event_conflict", x["id"], prior, exact])
            self.bind("events", x["id"], prior or (exact if not x.get("drug") else None))

    def _programs(self):
        folder = self.root / "disease_pyramid/data"
        for a in read(folder / "assets.json"):
            aid = a["id"]
            co = self.maps["pyramid_companies"].get(a["co"])
            if not co:
                self.bind("assets", aid, None)
                self.issues.append(["unknown_sponsor", aid, a["co"]])
                continue
            obj = self.obj("prg", aid)
            self.bind("assets", aid, obj["id"])
            path = "disease_pyramid/data/assets.json#" + aid
            src = {"path": path, "quote": a["name"]}
            statement(obj, "sponsor", co, src)
            labels = [n for n, typ in a.get("names", []) if typ in ("inn", "brand", "code")]
            for n, typ in a.get("names", []):
                if typ in ("inn", "brand", "code", "name_zh"):
                    add_name(obj, n, typ, path, context=co)
            add_name(obj, a["name"], "name_en", path, context=co)
            labels.append(a["name"])
            hits = {self.matcher.resolve(t, company=co)["id"] for t in labels} - {None}
            prior = self.maps["pyramid_drugs"].get(a.get("drug"))
            if not hits and prior:
                statement(obj, "contains", prior, src)
            elif (len(hits) == 1 and (not prior or prior in hits)
                  and not any(combo(n) for n in labels)
                  and len({key(n) for n, typ in a.get("names", []) if typ == "inn"}) <= 1):
                mid = next(iter(hits))
                statement(obj, "contains", mid, src, "verified", "exact")
            elif hits:
                self.issues.append(["program_conflict", aid, prior, sorted(hits)])
        for r in read(folder / "pipeline.json"):
            self.bind("pipeline", r["id"], self.maps["assets"].get(r["aid"]))

    def _index(self):
        for mid, o in self.objects.items():
            if o["type"] not in ("sub", "prd"):
                continue
            for target in ([mid] if o["type"] == "sub" else links(o, "contains")):
                for a in o["names"]:
                    if a["status"] == "verified":
                        self.aliases[target].append(dict(a, owner=mid))
        for mid in self.aliases:
            self.eids.setdefault(mid, "drug:" + mid[4:])

    def _conflicts(self):
        for k, types in sorted(self.matcher.candidates.items()):
            for kind, ids in sorted(types.items()):
                if len(ids) > 1:
                    self.issues.append(["ambiguous", kind, k, sorted(ids)])

    def add_sales(self, directory):
        records = defaultdict(list)
        for path in sorted(Path(directory).glob("*/segments.csv")):
            with path.open(encoding="utf8", newline="") as f:
                for r in merge_segments(path.parent, csv.DictReader(f)):
                    # 只有“产品”类（revenue_items：kind=product；还没定类型的也先试着认）才当药；治疗领域、收入类型、余额、多品牌合计不进来
                    if (r.get("axis") == "product" and r.get("member") and (r.get("value") or "").strip()
                            and (r.get("kind") or "product") == "product"):
                        records[path.parent.name, r["member"]].append(r)
        series = defaultdict(list)
        for (cid, member), rows in records.items():
            labels = sorted({(public_en(r).strip() or r["member"], public_zh(r)) for r in rows})
            hits, ingredients = set(), set()
            blocked = False
            for en, zh in labels:
                # Internal XBRL member IDs are not drug names. No splitting / substring matching.
                if combo(en) or combo(zh):
                    blocked = True
                for label in (sales_brand(en), zh):
                    if not label:
                        continue
                    for kind, result in [("prd", hits), ("sub", ingredients)]:
                        match = self.matcher.resolve(label, kind, self.maps["dashboard"].get(cid))
                        if match["status"] == "ambiguous":
                            blocked = True
                        if match["id"]:
                            result.add(match["id"])
            ident = cid + "/" + member
            blocked |= len(hits) > 1 or len(ingredients) > 1
            if len(labels) > 1 and len({key(sales_brand(en)) for en, zh in labels}) > 1:
                # An XBRL tag can be re-used after a restatement. Each label must agree.
                blocked |= not hits or any(self.matcher.resolve(sales_brand(en), "prd")["id"] not in hits for en, _ in labels)
            product = next(iter(hits)) if hits and not blocked else None
            sub = next(iter(ingredients)) if ingredients and not blocked else None
            self.bind("sales", ident, product)
            self.sales[ident] = dict(product=product, sub=sub, rows=len(rows),
                                     labels=labels, status="verified" if product else "conflict" if blocked
                                     else "ingredient_only" if sub else "unmatched")
            self.history[ident] = member
            if product:
                series[cid, product].append((ident, rows))
            if blocked:
                self.issues.append(["sales_scope", ident, sorted(hits), sorted(ingredients)])
        for (cid, product), matches in series.items():
            if len(matches) == 1:
                continue
            rows = [r for _, seq in matches for r in seq]
            periods = {(r["fiscal_year"], r["fiscal_period"]) for r in rows}
            scopes = {(r["currency"], r.get("unit"), r.get("group")) for r in rows}
            if len(periods) != len(rows) or len(scopes) > 1:
                self.issues.append(["separate_sales", cid, product, [k for k, _ in matches]])
                continue
            # Historical member-name changes only. Never add two reported amounts together.
            member = min(matches, key=lambda x: min(r["period_end"] for r in x[1]))[1][0]["member"]
            for ident, _ in matches:
                self.history[ident] = member
        return self

    def names_for(self, sub, product=None):
        # Restrict brand aliases to the selected product when displaying a sales record.
        seen = set()
        for a in self.aliases.get(sub, []):
            if product and a["owner"] not in (sub, product):
                continue
            if key(a["text"]) not in seen:
                seen.add(key(a["text"]))
                yield a

    def coverage(self):
        counts = Counter(o["type"] for o in self.objects.values())
        verified = Counter(o["type"] for o in self.objects.values() if o["status"] == "verified")
        anchors = Counter((o["type"], kind) for o in self.objects.values()
                          for kind in {v["kind"] for v in links(o, "anchor") if isinstance(v, dict) and "kind" in v})
        return {
            "objects": {k: dict(total=counts[k], verified=verified[k]) for k in sorted(counts)},
            "anchors": {k: anchors[kind, k] for kind, k in sorted(set(anchors) | {("dis", "mondo"), ("sub", "unii"), ("sub", "inn")})},
            "modules": {m: dict(total=len(rows), mapped=sum(bool(v) for v in rows.values())) for m, rows in self.maps.items()},
            "dashboard_verified": sum(self.objects[i]["status"] == "verified" for i in self.maps["dashboard"].values() if i),
            "sales_rows": sum(r["rows"] for r in self.sales.values()),
            "sales_matched_rows": sum(r["rows"] for r in self.sales.values() if r["product"]),
            "issues": len(self.issues)
        }

    def check(self):
        errors = []
        for mid, o in self.objects.items():
            if mid != o["id"] or not re.fullmatch(o["type"] + ":[a-z0-9_.]+", mid):
                errors.append(("bad_id", mid))
            if o["type"] == "prd" and not links(o, "contains"):
                errors.append(("no_ingredient", mid))
            if o["type"] == "prg" and sum(s["p"] == "sponsor" for s in o["stmts"]) != 1:
                errors.append(("no_sponsor", mid))
            for s in o["stmts"]:
                if s["p"] in ("contains", "sponsor") and s["v"] not in self.objects:
                    errors.append(("unknown_object", mid, s["v"]))
                if s["status"] == "verified" and not s["src"]:
                    errors.append(("no_source", mid))
            for a in o["names"]:
                if a["status"] == "verified" and not a["source"]:
                    errors.append(("no_source", mid, a["text"]))
        for module, rows in self.maps.items():
            for legacy, target in rows.items():
                if target is not None and target not in self.objects:
                    errors.append(("bad_mapping", module, legacy, target))
        return errors
