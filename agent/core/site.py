"""多公司网站：首页（按方向分组的公司）、每家公司的页面（/c/<id>/）、统一格式数据下载（/data/<id>/），
以及疾病金字塔（/pyramid/，源在 disease_pyramid/，由它自己的工具 pyr.py 生成）、
临床催化剂（/catalyst/，源在 catalyst/，由它自己的工具 cat.py 生成并提交 catalyst/dist/site/，这里只复制）。

首页是静态生成的公司目录；横向比较表在第 2 阶段补上（见 agent/SPEC.md）。
公司页面以礼来的页面为标准（agent/pipeline/site.py，page/ 下同一份页面、计算和绘图代码）：
礼来用自己的 7 份细数据；其他已上线公司用 agent/core/pagedata.py 把统一格式数据换算成同样的数据集。
每个已上线公司都有页面，首页卡片的链接不会落空。
"""
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from master.catalog import Catalog
from master.m import export as export_registry, put
from .company_modules import details as module_details, prepare
from .company_events import CompanyEvents, event_note

from ..pipeline.site import build_site as build_deep_page
from . import registry as RG
from . import hub as HB
from ..search import build as SEARCH
from . import pages as PG
from .pagedata import company_page, page_flags, _read_csv
from .page_contents import conditions_for
from . import funds as FD
from .store import UnifiedStore
from .segment_names import copy_download

CURRENCY_YI = {"USD": "亿美元", "CNY": "亿元", "HKD": "亿港元", "EUR": "亿欧元", "GBP": "亿英镑", "DKK": "亿丹麦克朗", "CHF": "亿瑞士法郎", "JPY": "亿日元"}
STATUS = {"active": ("已上线", "Live"), "onboarding": ("接入中", "Onboarding"), "planned": ("待接入", "Planned"), "paused": ("暂停", "Paused")}


def load_glossary(root):
    with open(os.path.join(root, "agent", "glossary.json"), encoding="utf-8") as f:
        return json.load(f)


def _f(v):
    return None if v in (None, "") else float(v)


# 营业利润率超过 ±1000%（营业利润或亏损是营收的 10 倍以上）时不显示比率，写“不适用”：
# 研发阶段的公司营收很小（Beam 2026 年三季度 31 万美元营收、1.41 亿美元营业亏损，比率 −46,033%），
# 这样的比率只说明营收小，没有可比性；数据商的惯例同样以 1000% 为界标 NM。公司页、横向比较用同一界限（page/calcs.js、agent/web/cp.js）。
OP_MARGIN_CAP = 10.0


def summary(data_root, co):
    """首页卡片上的数字：最近一个季度（没有季度就用半年或全年）的营收、同比、毛利率、营业利润率，全部由统一格式数据算出。
    最近一期没有列营收（研发阶段的公司，Cullinan、Praxis、Summit、Dyne、Metsera）时仍用这一期，营收及相关比率显示“—”：
    不能退回到早年列过营收（哪怕是 0）的旧期间，否则卡片停在几年前（Cullinan 曾显示 2022 Q4）。"""
    d = os.path.join(data_root, co["id"])
    if not os.path.exists(os.path.join(d, "income.csv")):
        return None
    rows = UnifiedStore(d).rows["income"]
    rs = [r for r in rows if _f(r["months"]) in (3, 6, 12)]
    if not rs:
        return None
    cur = max(rs, key=lambda r: (r["period_end"], -_f(r["months"])))
    prior = next((r for r in rs if r["fiscal_period"] == cur["fiscal_period"] and str(int(cur["fiscal_year"]) - 1) == str(r["fiscal_year"])), None)
    rev = _f(cur["revenue"])
    out = {"period": "%s %s" % (cur["fiscal_year"], cur["fiscal_period"]), "period_end": cur["period_end"], "currency": cur["currency"],
           "revenue": rev, "yoy": (rev / _f(prior["revenue"]) - 1) if rev is not None and prior and (_f(prior["revenue"]) or 0) > 0 else None}
    gp, oi = _f(cur.get("gross_profit")), _f(cur.get("operating_income"))
    if gp is None and rev is not None and _f(cur.get("cost_of_sales")) is not None:
        gp = rev - _f(cur["cost_of_sales"])
    out["gross_margin"] = gp / rev if gp is not None and rev else None
    out["op_margin"] = oi / rev if oi is not None and rev else None
    out["op_margin_nm"] = out["op_margin"] is not None and abs(out["op_margin"]) > OP_MARGIN_CAP
    if out["op_margin_nm"]:
        out["op_margin"] = None
    return out


def _pct(x, signed=False):
    return "—" if x is None else (("%+.1f%%" if signed else "%.1f%%") % (x * 100))


def _card(co, info, linked=True):
    e = html.escape
    st_zh, st_en = STATUS.get(co["status"], (co["status"], co["status"]))
    head = '<div class="hm-name">%s<span class="hm-en">%s</span></div><div class="hm-code">%s</div>' % (
        e(co["name_zh"]), e(co["name_en"]) if co["name_en"] != co["name_zh"] else "", e(RG.ticker(co)))
    badge = '<span class="hm-badge hm-%s">%s <span class="hm-en">%s</span></span>' % (e(co["status"]), st_zh, st_en)
    body = ""
    if info:
        unit = CURRENCY_YI.get(info["currency"], "亿 " + info["currency"])
        rev = "—" if info["revenue"] is None else "%.1f <small>%s</small>" % (info["revenue"] / 100, unit)
        opm = '不适用 <span class="hm-en">Not meaningful</span>' if info.get("op_margin_nm") else _pct(info["op_margin"])
        body = ('<dl class="hm-kpis">'
                '<div><dt>营收 <span class="hm-en">Revenue</span> · %s</dt><dd>%s</dd></div>'
                '<div><dt>同比 <span class="hm-en">YoY</span></dt><dd class="%s">%s</dd></div>'
                '<div><dt>毛利率 <span class="hm-en">Gross margin</span></dt><dd>%s</dd></div>'
                '<div><dt>营业利润率 <span class="hm-en">Operating margin</span></dt><dd>%s</dd></div></dl>') % (
            e(info["period"]), rev, "hm-up" if (info["yoy"] or 0) >= 0 else "hm-down",
            _pct(info["yoy"], True), _pct(info["gross_margin"]), opm)
    inner = head + badge + body
    if co["status"] == "active" and linked:
        return '<a class="hm-card hm-live" id="co-%s" href="c/%s/">%s</a>' % (e(co["id"]), e(co["id"]), inner)
    return '<div class="hm-card" id="co-%s">%s</div>' % (e(co["id"]), inner)


def currency_yi(cur):
    return CURRENCY_YI.get(cur, "亿 " + cur)


def feature_link(href, zh, en, desc_zh, desc_en):
    e = html.escape
    return ('<a class="hm-feature" href="%s"><b>%s <span class="hm-en">%s</span></b><span class="hm-desc">%s <span class="hm-en">%s</span></span>'
            '<span class="hm-go">打开 <span class="hm-en">Open</span> →</span></a>') % (e(href), e(zh), e(en), e(desc_zh), e(desc_en))


def render_home(root, reg, updated, data_root=None, linked=None, features=None):
    """linked：已生成页面的公司 id；不在其中的已上线公司卡片不加链接（页面生成失败时不会点出 404）。
    features：首页顶部的入口（疾病金字塔等），由 build() 按实际生成的页面给出。"""
    e = html.escape
    cos = [c for c in reg["companies"] if c.get("status") != "removed"]
    live = [c for c in cos if c["status"] == "active"]
    data_root = data_root or os.path.join(root, "data")
    infos = {c["id"]: summary(data_root, c) for c in live}
    sections = []
    for cat in reg["categories"]:
        members = [c for c in cos if cat["id"] in c["categories"]]
        if not members:
            continue
        members.sort(key=lambda c: ({"active": 0, "onboarding": 1, "planned": 2, "paused": 3}.get(c["status"], 9), c["batch"], c["id"]))
        sections.append('<section class="hm-sec"><h2>%s <span class="hm-en">%s</span><span class="hm-count">%d</span></h2><div class="hm-grid">%s</div></section>' % (
            e(cat["zh"]), e(cat["en"]), len(members), "".join(_card(c, infos.get(c["id"]), linked is None or c["id"] in linked) for c in members)))
    with open(os.path.join(root, "agent", "web", "theme.css"), encoding="utf-8") as f:
        css = f.read()
    return HOME.replace("{{css}}", css + HOME_CSS).replace("{{sections}}", "\n".join(sections)).replace("{{features}}", "".join(features or [])).replace(
        "{{n}}", str(len(cos))).replace("{{live}}", str(len(live))).replace("{{updated}}", e(updated))


def _contract_input(co, src, page_dir, page, funds):
    """公司页实际用的数据，交给出图规格核对。礼来的产品、价量读细数据文件，其他公司读换算好的同名行。"""
    from .product_sources import merge_segments
    with open(Path(page_dir) / "data/events.json", encoding="utf8") as f:
        events = json.load(f)
    if page is None:
        prows, pv, names = _read_csv(os.path.join(src, "product_revenue.csv")), _read_csv(os.path.join(src, "price_volume.csv")), {}
        groups = {r["product"] for r in prows if re.match(r"Other\b", r["product"])}
        prows = [dict(r, kind="brand_group" if r["product"] in groups else "product") for r in prows]
    else:
        prows, pv, names = page["rows"]["product_revenue"], page["rows"]["price_volume"], page["profile"].get("product_names") or {}
    rows = {n: _read_csv(os.path.join(src, n + ".csv")) for n in ("income", "balance", "cashflow", "segments")}
    rows["segments"] = merge_segments(src, rows["segments"])
    return {"rows": rows, "prows": prows, "pv": pv, "fund": ((funds or {}).get("funding") or [None])[0], "events": events, "names": names}


def build(root, out_dir, reg, updated, data_root=None):
    """生成整个网站；返回 {pages, bytes, problems}。

    先生成各公司页面，再生成首页：一家公司的页面生成失败只记进 problems（工作流报告里显示），
    首页上这家公司的卡片不加链接，其他公司照常。"""
    data_root = data_root or os.path.join(root, "data")
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    os.makedirs(out_dir)
    glossary = load_glossary(root)
    catalog = None
    # The finance-only checkout can be built without the optional research modules.
    if (Path(root) / "master").is_dir():
        catalog = Catalog(root).add_sales(data_root)
        errors = catalog.check()
        if errors:
            raise ValueError("主数据校验失败 %s" % errors[:3])
        export_registry(catalog, Path(out_dir) / "master")
    event_source = CompanyEvents(root, catalog)
    modules = []
    pages, total, problems, linked = [], 0, [], set()
    try:
        funding, funding_common = FD.load_funding(root)
    except Exception as ex:  # noqa: BLE001 — 资金层读不到只影响公司页的资金两块
        problems.append("资金层输出读不到，公司页不显示现金与资金、股价与估值：%s" % ex)
        funding, funding_common = {}, {}
    # 全景页的键要在公司页面之前算好（公司页顶部有“在整个项目里看”）；全景页出错不影响其他页面
    feed = HB.pyramid_feed(root)
    try:
        hub_keys = HB.company_keys(root, reg, None if feed.get("error") else feed)
    except Exception as ex:  # noqa: BLE001
        problems.append("全景页的公司对照没有生成：%s" % ex)
        hub_keys = {}
    contract_inputs = []                       # 每家公司页面实际用的数据，建完站一起按出图规格核对（agent/core/contract.py）
    for co in reg["companies"]:
        if co.get("status") != "active":
            continue
        src = os.path.join(data_root, co["id"])
        page_dir = os.path.join(out_dir, "c", co["id"])
        if co["source"] != "lilly_deep" and not os.path.exists(os.path.join(src, "income.csv")):
            problems.append("%s 还没有数据，没有生成页面" % co["id"])
            continue
        try:
            hub = ("../../hub/#" + hub_keys[co["id"]]) if co["id"] in hub_keys else None
            funds = FD.page_rows(src, FD.match(co, funding, funding_common), funding_common)
            if co["source"] == "lilly_deep":
                disclosure = {"currency": co["currency"], "cik": str(int(co["sec_cik"])), "filings": PG.company_data(src),
                              "event_aliases": event_source.archive_aliases(co["id"], src)}
                # 礼来的细数据页：产品、构成、价量拆分都有；营收和外购在研照统一格式的利润表判断
                flags = page_flags(_read_csv(os.path.join(src, "income.csv")), has_products=True, has_mix=True, has_prv=True)
                info = build_deep_page(root, page_dir, updated=updated, data_dir=src, home="../../", glossary=glossary,
                                       hub=hub, funds=funds, disclosure=disclosure,
                                       conditions=conditions_for(co, flags, funds))
            else:
                page = company_page(src, co, glossary)
                if catalog:
                    # 产品详情默认打开已核对的产品（docs/page-design.md F）：页面上用的名字是 product_names 换过的
                    names = page["profile"].get("product_names") or {}
                    page["profile"]["verified_products"] = sorted({names.get(m, m) for m, it in module_details(catalog, co["id"]).items()
                                                                   if it.get("product")})
                page["rows"]["events"] = event_source.for_company(co, src, page)
                page["subs"]["ev-note"] = event_note(page["rows"]["events"])
                info = build_deep_page(root, page_dir, updated=updated, data_dir=src, home="../../", glossary=glossary,
                                       company=page, hub=hub, funds=funds,
                                       conditions=conditions_for(co, page["flags"], funds, page["source_key"]))
                put(Path(page_dir) / "data/events.json", page["rows"]["events"])
                problems += ["%s：%s" % (co["id"], w) for w in page.get("warnings", [])]
            if catalog:
                modules.append(prepare(root, page_dir, src, co, catalog))
        except Exception as ex:  # noqa: BLE001 — 一家公司的页面出错不影响其他公司
            if os.path.isdir(page_dir):
                shutil.rmtree(page_dir)
            problems.append("%s 的页面没有生成：%s" % (co["id"], ex))
        else:
            pages.append("c/%s/index.html" % co["id"])
            total += info["bytes"]
            linked.add(co["id"])
            contract_inputs.append((co, _contract_input(co, src, page_dir, None if co["source"] == "lilly_deep" else page, funds)))
        dl = os.path.join(out_dir, "data", co["id"])
        os.makedirs(dl, exist_ok=True)
        if co["id"] in linked:
            shutil.copyfile(Path(page_dir) / "data/events.json", Path(dl) / "events.json")
        for fn in ("income.csv", "balance.csv", "cashflow.csv", "segments.csv", "meta.json"):
            if os.path.exists(os.path.join(src, fn)):
                copy_download(os.path.join(src, fn), os.path.join(dl, fn))
        if co["id"] in linked and co["source"] != "lilly_deep":
            meta = Path(dl) / "meta.json"
            if meta.exists():
                download_meta = json.loads(meta.read_text(encoding="utf8"))
                download_meta["events"] = len(page["rows"]["events"])
                download_meta.setdefault("rows", {})["segments"] = len(page["profile"]["filings"]["segments"])
                put(meta, download_meta)
    if catalog:
        put(Path(out_dir) / "master/companies.json", modules)
    features = []
    try:
        doc = PG.render_compare(root, reg, data_root, glossary, updated, currency_yi, {cid: "../c/%s/" % cid for cid in linked})
    except Exception as ex:  # noqa: BLE001 — 比较表出错不影响其他页面
        problems.append("横向比较表没有生成：%s" % ex)
    else:
        os.makedirs(os.path.join(out_dir, "compare"), exist_ok=True)
        with open(os.path.join(out_dir, "compare", "index.html"), "w", encoding="utf-8") as f:
            f.write(doc)
        pages.append("compare/index.html")
        total += len(doc.encode("utf-8"))
        features.append(COMPARE_LINK)
    ev_feed = evidence_feed(root)
    try:
        idx = HB.build_index(root, reg, linked, feed, lambda c: summary(data_root, c), problems, evidence=ev_feed)
    except Exception as ex:  # noqa: BLE001
        problems.append("全景页没有生成：%s" % ex)
        idx = None
    have = {"hub_m_dash"}
    if "compare/index.html" in pages:
        have.add("hub_m_compare")
    pyr = build_pyramid(root, out_dir, reg, linked, hub=HB.module_maps_for_pyramid(idx["maps"]) if idx else None)
    if pyr.get("error"):
        problems.append("疾病金字塔没有生成：%s" % pyr["error"])
    else:
        pages.append("pyramid/index.html")
        total += pyr["bytes"]
        features.append(PYRAMID_LINK)
        have.update(("hub_m_pyr", "hub_m_pipe"))       # 公司管线在金字塔里（#pl-公司）
    ev = build_evidence(root, out_dir, updated)
    if ev.get("error"):
        problems.append("临床证据页没有生成：%s" % ev["error"])
    elif ev:
        pages.append("evidence/index.html")
        total += ev["bytes"]
        features.append(EVIDENCE_LINK)
        have.add("hub_m_ev")
    cat = copy_catalyst(root, out_dir, catalog)
    if cat.get("error"):
        problems.append("临床催化剂没有放上网站：%s" % cat["error"])
    elif cat:
        pages.append("catalyst/index.html")
        total += cat["bytes"]
        features.append(CATALYST_LINK)
    if idx:
        try:
            for entity in idx["entities"].values() if catalog else ():
                module = {"co": "pyramid_companies", "drug": "pyramid_drugs", "tgt": "targets", "dis": "diseases"}.get(entity["k"])
                mid = catalog.maps.get(module, {}).get(entity["id"])
                if not mid:
                    continue
                entity["mid"] = mid
                aliases = [a["text"] for a in catalog.names_for(mid)]
                aliases += [a["text"] for a in catalog.objects[mid]["names"] if a["status"] == "verified"]
                entity["al"] = list(dict.fromkeys(entity.get("al", []) + aliases))
            doc = HB.render_hub(root, idx, glossary, updated, CURRENCY_YI, STATUS, have)
        except Exception as ex:  # noqa: BLE001
            problems.append("全景页没有生成：%s" % ex)
        else:
            os.makedirs(os.path.join(out_dir, "hub"), exist_ok=True)
            with open(os.path.join(out_dir, "hub", "index.html"), "w", encoding="utf-8") as f:
                f.write(doc)
            pages.append("hub/index.html")
            total += len(doc.encode("utf-8"))
            features.insert(0, HUB_LINK)
    sr = SEARCH.build(root, os.path.join(out_dir, "search"), data_root=data_root, catalog=catalog)
    if sr.get("error"):
        problems.append("检索页没有生成：%s" % sr["error"])
    else:
        pages.append("search/index.html")
        total += sr["bytes"]
        features.insert(0, SEARCH_LINK)
    doc = render_home(root, reg, updated, data_root, linked=linked, features=features)
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(doc)
    pages.insert(0, "index.html")
    total += len(doc.encode("utf-8"))
    if not sr.get("error"):
        SEARCH.inject_widget(os.path.join(out_dir, "search"), out_dir)   # 每个页面右下角的检索入口
    open(os.path.join(out_dir, ".nojekyll"), "w").close()
    contract = None
    if (Path(root) / "page" / "contract.json").is_file():
        from .contract import evaluate_site
        try:
            contract = evaluate_site(root, contract_inputs, out_dir, updated, catalog)
        except Exception as ex:  # noqa: BLE001 — 核对本身出错不影响页面；发布前那一道读不到结果会拦下
            problems.append("出图核对没有完成：%s" % ex)
    return {"pages": pages, "bytes": total, "problems": problems, "contract": contract}


# ---------------- 临床证据 ----------------
def evidence_feed(root):
    """全景页的“临床证据”一块：{实体键: [[试验, 网址]]}；没有 evidence/ 或出错时返回 {}。"""
    if not os.path.isdir(os.path.join(root, "evidence", "data")):
        return {}
    try:
        from evidence import build as EV
        return EV.hub_feed(root)
    except Exception:  # noqa: BLE001 — 证据页数据出问题时全景页照常生成
        return {}


def build_evidence(root, out_dir, updated=""):
    """生成 _site/evidence/（evidence/build.py）。仓库里没有 evidence/ 就不放（返回 {}）；数据核对不过返回 {"error"}。"""
    if not os.path.isdir(os.path.join(root, "evidence", "data")):
        return {}
    try:
        from evidence import build as EV
        return EV.build(root, os.path.join(out_dir, "evidence"), updated)
    except Exception as ex:  # noqa: BLE001 — 证据页出错只记进 problems，不影响其他页面
        return {"error": str(ex)}


# ---------------- 临床催化剂 ----------------
CATALYST_FILES = ("index.html", "catalysts.json")


def copy_catalyst(root, out_dir, catalog=None):
    """把 catalyst/dist/site/ 的两个文件复制到 _site/catalyst/。页面由催化剂自己的工作流（catalyst-daily.yml）
    或维护会话用 cat.py build 生成、核对通过后提交；这里不重新生成，没有就不放（返回 {}）。"""
    src = os.path.join(root, "catalyst", "dist", "site")
    if not os.path.isdir(src):
        return {}
    missing = [f for f in CATALYST_FILES if not os.path.exists(os.path.join(src, f))]
    if missing:
        return {"error": "catalyst/dist/site 缺少 %s" % "、".join(missing)}
    dst = os.path.join(out_dir, "catalyst")
    os.makedirs(dst, exist_ok=True)
    size = 0
    for f in CATALYST_FILES:
        shutil.copyfile(os.path.join(src, f), os.path.join(dst, f))
        size += os.path.getsize(os.path.join(dst, f))
    if catalog:
        from catalyst import cat
        from master.bridge import connect_catalyst
        data = json.loads((Path(dst) / "catalysts.json").read_text(encoding="utf8"))
        for t in data["tickers"]:
            if t.get("dash"):
                fresh = cat.dashboard_fin(root, t["dash"])
                if fresh:
                    data["fin"][t["id"]] = fresh
        connect_catalyst(data, catalog)
        (Path(dst) / "catalysts.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
        template = (Path(root) / "catalyst/web/template.html").read_text(encoding="utf8")
        (Path(dst) / "index.html").write_text(template.replace("/*__CAT_DATA__*/null", "null"), encoding="utf8")
        size = sum((Path(dst) / f).stat().st_size for f in CATALYST_FILES)
    return {"bytes": size}


# ---------------- 疾病金字塔 ----------------
PYRAMID_DIR = "disease_pyramid"


def pyramid_links(root, reg, built):
    """金字塔里的公司 → 看板网址：有公司页的指向公司页，其余指向首页上这家公司的卡片（#co-<id>）。
    对照表在 disease_pyramid/config/dashboard_links.json，只登记确认是同一家公司的。"""
    p = os.path.join(root, PYRAMID_DIR, "config", "dashboard_links.json")
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        table = json.load(f).get("companies", {})
    live = {c["id"] for c in reg["companies"] if c.get("status") != "removed"}
    return {pc: ("../c/%s/" % cid if cid in built else "../#co-%s" % cid) for pc, cid in sorted(table.items()) if cid in live}


def pyramid_companies(root):
    """看板公司 id → 金字塔里的公司 id（对照表反过来）。"""
    p = os.path.join(root, PYRAMID_DIR, "config", "dashboard_links.json")
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        table = json.load(f).get("companies", {})
    out = {}
    for pc, cid in sorted(table.items()):
        out.setdefault(cid, pc)
    return out


def build_pyramid(root, out_dir, reg, built, hub=None):
    """用金字塔自己的工具生成 _site/pyramid/index.html。它是独立的子项目（只用标准库），在子进程里运行，
    出错只记提醒、不影响财务看板本身。hub：全景页跳转表（{base, 类型字母: {id: 键}}），有了它每个实体面板能跳到全景页。
    返回 {bytes} 或 {error}。"""
    d = os.path.join(root, PYRAMID_DIR)
    if not os.path.exists(os.path.join(d, "pyr.py")):
        return {"error": "仓库里没有 %s/" % PYRAMID_DIR}
    out = os.path.join(out_dir, "pyramid")
    with tempfile.TemporaryDirectory() as tmp:
        lp = os.path.join(tmp, "links.json")
        with open(lp, "w", encoding="utf-8") as f:
            links = pyramid_links(root, reg, built)
            json.dump({"c": links, "hub": hub} if hub else links, f, ensure_ascii=False)
        try:
            r = subprocess.run([sys.executable, os.path.join(d, "pyr.py"), "build", "--variant", "site", "--out", out, "--home", "../",
                                "--links", lp], cwd=d, capture_output=True, text=True, timeout=300)
        except (OSError, subprocess.SubprocessError) as e:
            return {"error": str(e)}
    page = os.path.join(out, "index.html")
    if r.returncode != 0 or not os.path.exists(page):
        return {"error": (r.stderr or r.stdout or "").strip()[-400:] or "pyr.py 返回 %d" % r.returncode}
    return {"bytes": os.path.getsize(page)}


SEARCH_LINK = feature_link("search/", "检索", "Search",
                           "一个框认所有叫法（中文名、通用名、品牌、代号、公司简称或股票代码），再按「一组药 × 一个方面」看销售、进展、读出、结果；每个页面右下角都能打开",
                           "One box for every name of a drug, company or disease; then sales, pipeline, catalysts and results for a set")
HUB_LINK = feature_link("hub/", "全景", "Project hub",
                        "同一家公司、药物、技术、疾病在财务看板和疾病金字塔里的样子：财务数字、管线与获批，一处查到、一键跳转",
                        "One entity across the dashboard and the pyramid, with links into each")
COMPARE_LINK = feature_link("compare/", "横向比较", "Compare companies",
                            "所有已有数据的公司按报告期末对齐：增速、毛利率、研发费用率、营业利润率、净利率、资产负债率",
                            "Growth, margins, R&D intensity and leverage, aligned by period end")
CATALYST_LINK = feature_link("catalyst/", "临床催化剂", "Clinical catalysts",
                             "接下来会揭晓什么（时间带）、按月怎么排（日历）、已经揭晓的成没成（结果），以及相关公司的现金跑道",
                             "Upcoming readouts and approvals, a calendar, results, and each company's cash runway")
EVIDENCE_LINK = feature_link("evidence/", "临床证据", "Clinical evidence",
                             "常见癌种、代谢病、心衰、MASH 和神经精神疾病的关键试验放在同一把尺上，每个差值写明能不能比；每项试验有完整的详情页",
                             "Key trials in cancer, metabolic, cardio-hepatic and neuro-psychiatric diseases, compared only where comparable, each with a full trial page")
PYRAMID_LINK = feature_link("pyramid/", "疾病金字塔", "Disease Pyramid",
                            "疾病在顶、技术在底的三维地图：一病多药（分型 × 治疗线）、一药多病（适应证扩张）、美国与中国的获批状态",
                            "Diseases, drugs, indications and technologies in one 3D view")


HOME_CSS = """
.hm-wrap { max-width: 84rem; margin: 0 auto; }
.hm-head h1 { font-size: var(--cds-font-size-title); font-weight: var(--cds-font-weight-medium); margin: 0 0 4px; }
.hm-head p { margin: 0 0 4px; color: var(--cds-text-secondary); }
.hm-en { color: var(--color-fg-muted); font-weight: 400; margin-left: 0.35em; font-size: 0.92em; }
.hm-sec { margin-top: var(--cds-gap-xl); }
.hm-sec h2 { font-size: var(--cds-font-size-heading); font-weight: var(--cds-font-weight-medium); margin: 0 0 var(--cds-gap-md); display: flex; align-items: baseline; gap: 2px; }
.hm-count { margin-left: auto; color: var(--color-fg-muted); font-weight: 400; font-size: var(--cds-font-size-caption); }
.hm-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(15rem, 1fr)); gap: var(--cds-gap-md); }
.hm-card { display: block; background: var(--color-panel); border: 1px solid var(--color-border-line); border-radius: var(--cds-radius); padding: var(--cds-pad-lg); color: inherit; text-decoration: none; min-width: 0; }
a.hm-card:hover { border-color: color-mix(in srgb, var(--color-fg) 35%, transparent); }
.hm-name { font-weight: var(--cds-font-weight-medium); overflow-wrap: anywhere; }
.hm-name .hm-en { display: block; margin-left: 0; font-size: var(--cds-font-size-caption); }
.hm-code { color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); margin-top: 2px; font-variant-numeric: tabular-nums; }
.hm-badge { display: inline-block; margin-top: var(--cds-gap-sm); font-size: var(--cds-font-size-caption); padding: 1px 6px; border-radius: 999px; background: color-mix(in srgb, var(--color-fg) 6%, transparent); color: var(--cds-text-secondary); }
.hm-badge .hm-en { font-size: inherit; }
.hm-active { background: color-mix(in srgb, var(--color-ok) 14%, transparent); color: var(--color-ok); }
.hm-active .hm-en { color: inherit; opacity: 0.8; }
.hm-kpis { display: grid; grid-template-columns: 1fr 1fr; gap: var(--cds-gap-sm) var(--cds-gap-md); margin: var(--cds-gap-md) 0 0; }
.hm-kpis div { min-width: 0; }
.hm-kpis dt { color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); }
.hm-kpis dt .hm-en { display: block; margin-left: 0; font-size: inherit; }
.hm-kpis dd { margin: 0; font-size: var(--cds-font-size-heading); font-weight: var(--cds-font-weight-medium); font-variant-numeric: tabular-nums; }
.hm-kpis small { font-size: var(--cds-font-size-caption); font-weight: 400; color: var(--color-fg-muted); }
.hm-up { color: var(--color-ok); }
.hm-features { display: grid; grid-template-columns: repeat(auto-fit, minmax(22rem, 1fr)); gap: var(--cds-gap-md); margin-top: var(--cds-gap-lg); }
.hm-feature { display: flex; flex-wrap: wrap; align-items: baseline; gap: var(--cds-gap-sm) var(--cds-gap-md); padding: var(--cds-pad-lg); background: var(--color-panel); border: 1px solid var(--color-border-line); border-radius: var(--cds-radius); color: inherit; text-decoration: none; min-width: 0; }
.hm-feature:hover { border-color: color-mix(in srgb, var(--color-fg) 35%, transparent); }
.hm-feature b { font-weight: var(--cds-font-weight-medium); }
.hm-feature span.hm-desc { color: var(--cds-text-secondary); flex: 1 1 18rem; min-width: 0; }
.hm-feature .hm-go { color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); }
.hm-card:target { outline: 2px solid var(--color-ok); outline-offset: 2px; }
.hm-down { color: var(--color-bad); }
"""

HOME = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>医药行业财务看板</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 viewBox=%270 0 16 16%27%3E%3Crect x=%271%27 y=%279%27 width=%273%27 height=%276%27 fill=%27%232a78d6%27/%3E%3Crect x=%276.5%27 y=%275%27 width=%273%27 height=%2710%27 fill=%27%231baf7a%27/%3E%3Crect x=%2712%27 y=%271%27 width=%273%27 height=%2714%27 fill=%27%23eb6834%27/%3E%3C/svg%3E">
<meta name="description" content="医药行业上市公司财务看板：头部药企、RNA、细胞与基因疗法、中国创新药、医疗器械、供应链与 AI，数据来自 SEC、港交所和巨潮资讯的官方文件，每天自动更新。">
<style>
{{css}}
</style>
</head>
<body>
<main class="site-main"><div class="hm-wrap">
<header class="hm-head">
<h1>医药行业财务看板 <span class="hm-en">Pharma Financial Dashboard</span></h1>
<p>覆盖 {{n}} 家公司，已上线 {{live}} 家，其余按批次接入。数据来自各公司向 SEC、港交所、上交所/深交所提交的官方文件，每天自动检查更新。</p>
<p>点击已上线的公司查看完整看板；指标均为最近一个报告期，“同比”与上年同期比较。</p>
<div class="hm-features">{{features}}</div>
</header>
{{sections}}
</div></main>
<footer class="site-foot">
<p>非官方看板，仅供参考，不构成投资建议。金额为各公司报告币种；亿 = 1 亿（100 百万）。</p>
<p>最近更新 {{updated}}。想加公司：在仓库的 <code>companies/watchlist.md</code> 里写上公司名，GPT 会自动核对并接入。</p>
</footer>
</body>
</html>
"""
