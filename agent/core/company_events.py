"""Build company event timelines from primary announcements and dated disclosures.

The pipeline feed records when a company disclosed a change. Its date is never
promoted to a regulatory decision date. Absent assets and inferred downgrades
are not discontinuations. The source archives stay read-only.
"""
import csv
import datetime as dt
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

EVENT_NOTE = ("日期按原文的决定日、公告日或披露日列示。管线披露可能回顾更早的进展，"
              "同一事项可有多次披露。例行的定期财报申报默认不列，点“财报披露”可查看。点击标题查原文，点击期间联动报表或产品。")
_EVENT = {"approval": "获批", "filing": "申报", "start": "临床", "readout+": "临床",
          "readout-": "临床", "stop": "临床", "other": "管线"}
_PHASE = {"preclin": "临床前", "p1": "Ⅰ 期", "p2": "Ⅱ 期", "p3": "Ⅲ 期",
          "filed": "已申报", "approved": "已获批"}
_SEC = {"424B2": "招股书补充文件", "424B4": "招股书", "424B5": "招股书补充文件",
        "424B7": "招股书补充文件", "S-3": "证券发行登记", "S-3ASR": "自动储架登记",
        "F-3ASR": "自动储架登记", "S-1": "证券发行登记",
        "SC TO-T": "收购要约文件", "DEFM14A": "合并或收购相关股东表决文件"}


def _read(path, default):
    return json.loads(path.read_text(encoding="utf8")) if path.is_file() else default


def _period(day, periods, profile):
    """Use actual fiscal boundaries first, including 52/53-week quarters."""
    date = dt.date.fromisoformat(day)
    for start, end, label in periods:
        if start <= day <= end:
            return label
    month = profile.get("fiscal_year_end_month", 12)
    year = date.year + int(date.month > month)
    pos = (date.month - month - 1) % 12
    return str(year) + ("H%d" % (1 + pos // 6) if profile.get("half") else "Q%d" % (1 + pos // 3))


def _pipeline(r):
    if not r.get("quote") or not r.get("src") or not r.get("asset"):
        return None
    kind, stage = r["kind"], r.get("to")
    if kind == "event" and r.get("note"):
        category, text = _EVENT.get(r.get("event"), "管线"), r["note"]
    elif kind in ("new", "up") and stage in _PHASE and r.get("ind"):
        # First appearance in a pipeline table is not an actual start date.
        if kind == "new" and stage not in ("p3", "filed", "approved"):
            return None
        category = "管线"
        text = "管线列示%s · %s" % (_PHASE[stage], r["ind"])
    else:
        return None
    return dict(id="pipe-" + r["id"], date=r["as_of"], type=category, product=r["asset"],
                title=text, url=r["src"], basis="管线披露", asset_id=r.get("aid"))


def _funding(r):
    form = r["form"]
    what = r["what"] if form == "8-K" else _SEC.get(form)
    if not what or not r.get("url"):
        return None
    # A filing by a security holder is evidence of the filing, not a completed
    # transaction, financing amount or delisting of the company itself.
    category = {"收购": "并购", "8-K": "重大事项"}.get(r["type"], "融资")
    return dict(id="sec-" + r["url"].split("/")[-2] + "-" + form, date=r["date"],
                type=category, product="", title="%s · %s" % (form, what),
                url=r["url"], basis="证券申报")


def _reports(folder):
    """Filing date, not period end. Do not infer publication from comparative values."""
    for path in sorted((folder / "reports").glob("*.json")):
        r = _read(path, {})
        if r.get("status") != "ok" or r.get("kind") != "report" or not r.get("published"):
            continue
        if r.get("title") and r.get("url"):
            yield dict(id="report-" + path.stem, date=r["published"], type="财报披露",
                       title=r["title"], url=r["url"].replace("http://static.cninfo.com.cn/", "https://static.cninfo.com.cn/"),
                       product="", basis="报告发布")
    cik = str(_read(folder / "state.json", {}).get("cik") or "").lstrip("0")
    if not cik.isdigit():
        return
    for acc, r in _read(folder / "sec_segments.json", {}).get("filings", {}).items():
        kind = {"10-K": "年度报告", "20-F": "年度报告", "10-Q": "季度报告"}.get(r.get("form"))
        if not kind or not r.get("filed") or not re.fullmatch(r"\d{10}-\d{2}-\d{6}", acc):
            continue
        url = "https://www.sec.gov/Archives/edgar/data/%s/%s/%s-index.html" % (cik, acc.replace("-", ""), acc)
        yield dict(id="report-" + acc, date=r["filed"], type="财报披露", product="",
                   title="向 SEC 提交%s（%s）" % (kind, r["form"]), url=url, basis="证券申报")


class ProductLinks:
    """Only exact names or unambiguous, verified identities link to sales."""

    def __init__(self, catalog, cid, names):
        self.catalog = catalog
        self.co = catalog.maps["dashboard"].get(cid) if catalog else None
        self.by_name, self.by_product, self.by_sub = (defaultdict(set) for _ in range(3))
        for member, name in names.items():
            sale = catalog.sales.get(cid + "/" + member, {}) if catalog else {}
            if sale.get("status") == "conflict":
                continue
            self.by_name[name.casefold()].add(name)
            if sale.get("product"):
                self.by_product[sale["product"]].add(name)
                if sale.get("sub"):
                    self.by_sub[sale["sub"]].add(name)

    def resolve(self, asset):
        if not asset:
            return {}
        matches = self.by_name.get(asset.casefold(), set())
        if not self.co:
            return {"product": next(iter(matches))} if len(matches) == 1 else {}
        brand, ingredient = (self.catalog.matcher.resolve(asset, kind, self.co) for kind in ("prd", "sub"))
        if any(x["status"] == "ambiguous" for x in (brand, ingredient)):
            return {}
        product, sub = brand["id"], ingredient["id"]
        # A named brand cannot inherit a different brand's revenue even if
        # there is only one reported brand for that substance.
        candidates = self.by_product.get(product, set()) if product else self.by_sub.get(sub, set())
        names = matches | candidates
        info = {}
        if len(names) == 1:
            info["product"] = next(iter(names))
        if product:
            info["product_id"] = product
        if sub:
            info["sub_id"] = sub
            info["aliases"] = " ".join(a["text"] for a in self.catalog.names_for(sub, product)
                                       if product or a["owner"] == sub)
        return info


class CompanyEvents:
    def __init__(self, root, catalog):
        self.catalog = catalog
        self.rows = defaultdict(list)
        root = Path(root)
        self.state = root / "state"
        for record in _read(root / "agent/core/company_announcements.json", []):
            self.rows[record["company"]].append(record)
        if catalog:
            dashboard = {value: cid for cid, value in catalog.maps["dashboard"].items() if value}
            for r in _read(root / "disease_pyramid/data/pipechanges.json", []):
                cid = dashboard.get(catalog.maps["pyramid_companies"].get(r["co"]))
                event = _pipeline(r)
                if cid and event:
                    self.rows[cid].append(event)
        for company in _read(root / "agent/funding/out/funding.json", {}).get("companies", []):
            for r in company.get("events", []):
                event = _funding(r)
                if company.get("dash") and event:
                    self.rows[company["dash"]].append(event)

    def archive_aliases(self, cid, src):
        """Lilly's curated event archive is immutable. Index its names alongside it."""
        links = ProductLinks(self.catalog, cid, {})
        names = {name for row in _read(Path(src) / "events.json", [])
                 for name in (row.get("product") or "").split("、") if name}
        return {name: links.resolve(name).get("aliases", "") for name in sorted(names)}

    def for_company(self, co, src, page):
        profile = page["profile"]
        available = {x["quarter"] for x in page["rows"]["income_statement"]}
        with (Path(src) / "income.csv").open(encoding="utf8", newline="") as f:
            periods = [(r["period_start"], r["period_end"], r["fiscal_year"] + r["fiscal_period"])
                       for r in csv.DictReader(f) if r["fiscal_year"] + r["fiscal_period"] in available]
        links = ProductLinks(self.catalog, co["id"], profile.get("product_names", {}))
        out, seen, products = [], set(), {}
        sources = page["rows"]["events"] + self.rows[co["id"]] + list(_reports(self.state / co["id"]))
        for source in sources:
            record = dict(source)
            url = urlsplit(record["url"])
            if url.scheme not in ("https", "http") or not url.hostname:
                raise ValueError("事件出处无效 " + record["id"])
            record["quarter"] = _period(record["date"], periods, profile)
            # A product may be reported quarterly while the financial statements
            # in this dataset only have half years. Retain both time axes.
            if profile.get("half") and profile.get("product_mode") == "q":
                record["product_period"] = _period(record["date"], [], dict(profile, half=False))
            asset = record.get("product", "")
            if asset:
                if asset not in products:
                    products[asset] = links.resolve(asset)
                record["asset"] = asset
                record.update(products[asset])
            signature = (record["date"], record.get("product"), record["type"], record["title"], record["url"])
            if signature in seen:
                continue
            seen.add(signature)
            out.append(record)
        if len({r["id"] for r in out}) != len(out):
            raise ValueError("事件编号重复 " + co["id"])
        return sorted(out, key=lambda x: x["date"], reverse=True)
