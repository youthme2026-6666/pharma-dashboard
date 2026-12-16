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

from . import cn_announcements

EVENT_NOTE = ("默认列近两年的获批与申报、临床、管线、并购与合作、融资；公司事项和财报点对应类型查看，更早的勾“含两年以前”。"
              "日期按原文的决定日、公告日或披露日列示；管线披露可能回顾更早的进展，同一事项可有多次披露。")


def event_note(events):
    """事件说明：证券申报、交易所公告的两句只在有这类事件的公司出现。"""
    ids = [e["id"] for e in events]
    note = EVENT_NOTE
    if any(i.startswith("sec-") for i in ids):
        note += "证券申报只说明公司提交了文件，不代表交易完成。"
    if any(i.startswith("ann-") for i in ids):
        note += "交易所公告按标题归类，例行公告不列；药名取自公告标题或正文，取不到的写“见原文”。"
    return note + "点击标题查原文，点击期间联动报表或产品。"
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


_OFFER = ("424B2", "424B3", "424B4", "424B5", "424B7")
_SHELF = ("S-3", "S-3ASR", "F-3", "F-3ASR", "S-1")
# 8-K 事项：(类型, 读者看的说法)。2.03 借款、3.02 非公开发行算融资，其余是公司事项
_ITEM = {"2.03": ("融资", "新增借款或债务"), "3.02": ("融资", "非公开发行股份"), "1.01": ("重大事项", "签署重大协议"),
         "2.05": ("重大事项", "裁员或重组"), "2.06": ("重大事项", "资产减值"), "1.03": ("重大事项", "破产或接管"),
         "3.01": ("重大事项", "收到不符合上市标准的通知或申请退市")}
_NEAR = 5                                       # 同一次发行的申报前后相隔的天数


def _days(a, b):
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


def _acc(url):
    return url.rstrip("/").split("/")[-2]


def _sec_events(rows):
    """资金层记下的证券申报 → 事件。标题写公司做了什么，不写表格编号（编号放在依据里）：
    - 同一次发行的招股书补充文件（初步和定价两份、费用附件）和前后 5 天内只报承销协议、借款、非公开发行的 8-K，合成一行“发行证券”，
      日期和链接取最后一份招股书补充文件（定价后的那份）；
    - 储架登记一份一行（登记后可以分批发行，本身不是融资）；
    - 其余 8-K 按事项写，借款、非公开发行算融资，其余算公司事项；收购要约、合并表决文件算并购。
    申报只说明公司提交了这份文件，不代表交易完成或金额。"""
    rows = sorted((r for r in rows if r.get("url")), key=lambda r: (r["date"], r["url"]))
    out, used = [], set()
    offers = [r for r in rows if r["form"] in _OFFER]
    groups = []
    for r in offers:
        if groups and _days(groups[-1][-1]["date"], r["date"]) <= _NEAR:
            groups[-1].append(r)
        else:
            groups.append([r])
    for g in groups:
        lo, hi = g[0]["date"], g[-1]["date"]
        side = [r for r in rows if r["form"] == "8-K" and id(r) not in used
                and set(re.findall(r"\d\.\d\d", r["what"])) <= {"1.01", "2.03", "3.02"}
                and -_NEAR <= _days(lo, r["date"]) and _days(hi, r["date"]) <= _NEAR]
        main = [r for r in g if "filingfees" not in r["url"].lower()] or g
        last = main[-1]
        used.update(id(r) for r in g + side)
        forms = sorted({r["form"] for r in g + side})
        n = len({_acc(r["url"]) for r in g + side})
        out.append(dict(id="sec-offer-" + _acc(last["url"]), date=last["date"], type="融资", product="",
                        title="发行证券（股票或债券）" + ("，同时提交承销或借款协议" if side else ""), url=last["url"],
                        basis="证券申报 · %s%s" % ("、".join(forms), " 共 %d 份" % n if n > 1 else "")))
    for r in rows:
        if id(r) in used:
            continue
        form, items = r["form"], re.findall(r"\d\.\d\d", r.get("what") or "")
        if form in _SHELF:
            kind, title = "融资", "提交证券发行登记（储架，之后可以分批发行）"
        elif form == "8-K" and items:
            got = [_ITEM[i] for i in items if i in _ITEM]
            if not got:
                continue
            kind = "融资" if any(k == "融资" for k, _ in got) else "重大事项"
            title = "、".join(t for _, t in got)
        elif form == "SC TO-T":
            kind, title = "并购", "要约收购文件（收购方提交）"
        elif form == "DEFM14A":
            kind, title = "并购", "合并或收购的股东表决文件"
        else:
            continue
        basis = "证券申报 · " + form + (" " + "、".join(items) if form == "8-K" else "")
        same = next((e for e in out if (e["date"], e["type"], e["title"]) == (r["date"], kind, title)), None)
        if same:                                # 同一天同样的申报（母公司和子公司各报一份储架登记）只列一行
            same["n"] = same.get("n", 1) + 1
            continue
        out.append(dict(id="sec-" + _acc(r["url"]) + "-" + form, date=r["date"], type=kind, product="",
                        title=title, url=r["url"], basis=basis))
    for e in out:
        n = e.pop("n", 1)
        if n > 1:
            e["basis"] += "，同日共 %d 份" % n
    return out


_CAT_KIND = {"readout": "临床", "interim": "临床", "update": "临床", "present": "临床", "filing": "申报", "accept": "申报",
             "adcom": "申报", "decision": "获批"}
_CAT_RES = {"pos": "结果阳性", "neg": "结果阴性", "mixed": "结果不一"}
_CAT_NAME = {"readout": "读出", "interim": "期中分析", "update": "数据更新", "present": "大会全文", "filing": "递交上市申请",
             "accept": "上市申请获受理", "adcom": "专家会", "decision": "监管决定"}


def _catalysts(doc):
    """临床催化剂（catalyst/dist/site/catalysts.json）里已经揭晓、日期到日或到月的读出和监管事件 → {看板公司: [事件]}。
    只取药物权益方（own）；财报日、政策、医保目录这类全行业的不取；交易事件本来就取自看板，不再取回来。
    药物带主数据编号（mid），产品详情按编号挂。"""
    dash = {t["id"]: t.get("dash") for t in doc.get("tickers", [])}
    out = defaultdict(list)
    for e in doc.get("events", []):
        kind = _CAT_KIND.get(e.get("kind"))
        src = next((s["u"] for s in e.get("src") or [] if s.get("u")), "")
        if any((s.get("n") or "").startswith("财务看板事件") for s in e.get("src") or []):
            continue                                       # 本来就取自看板
        if not kind or not e.get("past") or e.get("status") != "done" or e.get("p") not in ("D", "M") or not src:
            continue
        if kind == "获批" and e.get("res") != "approved":
            kind = "申报"                                  # 完全回复函等没批的监管决定
        title = (e.get("title") or "").strip() or "%s %s" % (e.get("tn") or e.get("dn") or e.get("drug") or "", _CAT_NAME[e["kind"]])
        if kind == "临床" and e.get("res") in _CAT_RES:
            title += "：" + _CAT_RES[e["res"]] + ("，" + e["rt"] if e.get("rt") else "")
        day = e["s"] if e["p"] == "D" else e.get("e") or e["s"]
        record = dict(id="cat-" + e["id"], date=day, type=kind, product=e.get("dn") or e.get("drug") or "", title=title, url=src,
                      basis="临床催化剂" + ("" if e["p"] == "D" else " · 日期只到月"), mid=e.get("mid") or "")
        if e["p"] == "M":
            record["date_text"] = e["s"][:7]
        for owner in {dash.get(x.get("t")) for x in e.get("ex") or [] if x.get("k") == "own"} - {None}:
            out[owner].append(dict(record))
    return out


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


def _rank(r):
    return 2 if r["id"].startswith("cat-") else 1 if r["id"].startswith("ann-") else 0


def _covered(r, rows):
    """补充来源的这一条，是否已经由更可靠的来源记过（见 for_company 里的说明）。"""
    k = _rank(r)
    if not k:
        return False
    name = (r.get("product") or "").casefold()
    for o in rows:
        if _rank(o) >= k or o["type"] != r["type"]:
            continue
        if not (abs(_days(r["date"], o["date"])) <= 1 or (r.get("date_text") and o["date"][:7] == r["date_text"])):
            continue
        other = (o.get("product") or "").casefold()
        if (r.get("sub_id") and r.get("sub_id") == o.get("sub_id")) or not name or not other or name in other or other in name:
            return True
    return False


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

    def scan(self, text):
        """标题里没取到药名时（交易所公告）：找标题里原样出现的、这家公司已核对产品的名字（品牌名、通用名、研发代号）。
        只对上一个药才挂；对上的名字写进 product。"""
        if not self.catalog or not text:
            return {}
        if not hasattr(self, "_names"):
            mine = set(self.by_product) | set(self.by_sub)
            self._names = []
            for sub, names in self.catalog.aliases.items():
                for a in names:
                    t = a["text"].strip()
                    if (sub in self.by_sub or a["owner"] in mine) and len(t) >= (3 if t.isascii() else 2):
                        rx = re.compile(r"(?<![A-Za-z0-9])" + re.escape(t) + r"(?![A-Za-z0-9])", re.I) if t.isascii() else None
                        self._names.append((t, rx, sub, a["owner"]))
        hits = defaultdict(list)
        for t, rx, sub, owner in self._names:
            if (rx.search(text) if rx else t in text):
                hits[sub].append((t, owner))
        if len(hits) != 1:
            return {}
        sub, found = next(iter(hits.items()))
        prd = next((o for _, o in found if o in self.by_product), None)
        info = self.resolve_mid(prd or sub, "")
        info.setdefault("product", max((t for t, _ in found), key=len))
        return info

    def resolve_mid(self, mid, asset):
        """按主数据编号挂产品：产品编号（prd:）或成分编号（sub:）在这家公司的销售行里只对上一个名字时才挂。"""
        if not mid or not self.catalog:
            return self.resolve(asset)
        names = set(self.by_product.get(mid, ())) if mid.startswith("prd:") else set(self.by_sub.get(mid, ())) if mid.startswith("sub:") else set()
        info = {"product_id": mid} if mid.startswith("prd:") else {"sub_id": mid} if mid.startswith("sub:") else {}
        if len(names) == 1:
            info["product"] = next(iter(names))
        if info.get("sub_id"):
            info["aliases"] = " ".join(a["text"] for a in self.catalog.names_for(mid, None) if a["owner"] == mid)
        return info or self.resolve(asset)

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
        for cid, events in _catalysts(_read(root / "catalyst/dist/site/catalysts.json", {})).items():
            self.rows[cid] += events
        for company in _read(root / "agent/funding/out/funding.json", {}).get("companies", []):
            if company.get("dash"):
                self.rows[company["dash"]] += _sec_events(company.get("events", []))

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
        sources = (page["rows"]["events"] + self.rows[co["id"]] + list(_reports(self.state / co["id"]))
                   + cn_announcements.events(self.state / co["id"], co))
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
            asset, mid = record.get("product", ""), record.pop("mid", "")
            if not asset and record["id"].startswith("ann-"):
                record.update(links.scan(record["title"]))
            if asset:
                key = (asset, mid)
                if key not in products:
                    products[key] = links.resolve_mid(mid, asset) if mid else links.resolve(asset)
                record["asset"] = asset
                record.update(products[key])
            signature = (record["date"], record.get("product"), record["type"], record["title"], record["url"])
            if signature in seen:
                continue
            seen.add(signature)
            out.append(record)
        # 补充来源（临床催化剂 cat-、交易所公告 ann-）和看板已有的记了同一件事时，留已有的那条；催化剂和公告记了同一件事时留公告
        # （日期到日、是原文）。同一件事：同类、日期差不过一天（催化剂只到月的，同月），并且是同一个药（主数据编号相同，
        # 或者一个名字包含另一个，例如“注射用泰它西普”和“泰它西普”），或者有一条没写药名
        out = [r for r in out if not _covered(r, out)]
        if len({r["id"] for r in out}) != len(out):
            raise ValueError("事件编号重复 " + co["id"])
        return sorted(out, key=lambda x: x["date"], reverse=True)
