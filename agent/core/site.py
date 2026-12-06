"""多公司网站：首页（按方向分组的公司）、每家公司的页面（/c/<id>/）、统一格式数据下载（/data/<id>/），
以及疾病金字塔（/pyramid/，源在 disease_pyramid/，由它自己的工具 pyr.py 生成）。

首页是静态生成的公司目录；横向比较表在第 2 阶段补上（见 agent/SPEC.md）。
公司页面以礼来的页面为标准（agent/pipeline/site.py，page/ 下同一份页面、计算和绘图代码）：
礼来用自己的 7 份细数据；其他已上线公司用 agent/core/pagedata.py 把统一格式数据换算成同样的数据集。
每个已上线公司都有页面，首页卡片的链接不会落空。
"""
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile

from ..pipeline.site import build_site as build_deep_page
from . import registry as RG
from . import hub as HB
from . import pages as PG
from .pagedata import company_page
from .store import UnifiedStore

CURRENCY_YI = {"USD": "亿美元", "CNY": "亿元", "HKD": "亿港元", "EUR": "亿欧元", "GBP": "亿英镑", "DKK": "亿丹麦克朗", "CHF": "亿瑞士法郎", "JPY": "亿日元"}
STATUS = {"active": ("已上线", "Live"), "onboarding": ("接入中", "Onboarding"), "planned": ("待接入", "Planned"), "paused": ("暂停", "Paused")}


def load_glossary(root):
    with open(os.path.join(root, "agent", "glossary.json"), encoding="utf-8") as f:
        return json.load(f)


def _f(v):
    return None if v in (None, "") else float(v)


def summary(data_root, co):
    """首页卡片上的数字：最近一个季度（没有季度就用半年或全年）的营收、同比、毛利率、营业利润率，全部由统一格式数据算出。"""
    d = os.path.join(data_root, co["id"])
    if not os.path.exists(os.path.join(d, "income.csv")):
        return None
    rows = UnifiedStore(d).rows["income"]
    for months in (3, 6, 12):
        rs = sorted((r for r in rows if _f(r["months"]) == months and _f(r["revenue"]) is not None), key=lambda r: r["period_end"])
        if rs:
            break
    else:
        return None
    cur = rs[-1]
    prior = next((r for r in rs if r["fiscal_period"] == cur["fiscal_period"] and str(int(cur["fiscal_year"]) - 1) == str(r["fiscal_year"])), None)
    rev = _f(cur["revenue"])
    out = {"period": "%s %s" % (cur["fiscal_year"], cur["fiscal_period"]), "period_end": cur["period_end"], "currency": cur["currency"],
           "revenue": rev, "yoy": (rev / _f(prior["revenue"]) - 1) if prior and _f(prior["revenue"]) else None}
    gp, oi = _f(cur.get("gross_profit")), _f(cur.get("operating_income"))
    out["gross_margin"] = gp / rev if gp is not None and rev else None
    out["op_margin"] = oi / rev if oi is not None and rev else None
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
        body = ('<dl class="hm-kpis">'
                '<div><dt>营收 <span class="hm-en">Revenue</span> · %s</dt><dd>%.1f <small>%s</small></dd></div>'
                '<div><dt>同比 <span class="hm-en">YoY</span></dt><dd class="%s">%s</dd></div>'
                '<div><dt>毛利率 <span class="hm-en">Gross margin</span></dt><dd>%s</dd></div>'
                '<div><dt>营业利润率 <span class="hm-en">Operating margin</span></dt><dd>%s</dd></div></dl>') % (
            e(info["period"]), info["revenue"] / 100, unit, "hm-up" if (info["yoy"] or 0) >= 0 else "hm-down",
            _pct(info["yoy"], True), _pct(info["gross_margin"]), _pct(info["op_margin"]))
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


def build(root, out_dir, reg, updated, data_root=None):
    """生成整个网站；返回 {pages, bytes, problems}。

    先生成各公司页面，再生成首页：一家公司的页面生成失败只记进 problems（工作流报告里显示），
    首页上这家公司的卡片不加链接，其他公司照常。"""
    data_root = data_root or os.path.join(root, "data")
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    os.makedirs(out_dir)
    glossary = load_glossary(root)
    pages, total, problems, linked = [], 0, [], set()
    # 全景页的键要在公司页面之前算好（公司页顶部有“在整个项目里看”）；全景页出错不影响其他页面
    feed = HB.pyramid_feed(root)
    v7, v6 = HB.yaocheng_data(root)
    try:
        hub_keys = HB.company_keys(root, reg, None if feed.get("error") else feed, v7, v6)
    except Exception as ex:  # noqa: BLE001
        problems.append("全景页的公司对照没有生成：%s" % ex)
        hub_keys = {}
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
            if co["source"] == "lilly_deep":
                info = build_deep_page(root, page_dir, updated=updated, data_dir=src, home="../../", glossary=glossary, hub=hub)
            else:
                page = company_page(src, co, glossary)
                info = build_deep_page(root, page_dir, updated=updated, data_dir=src, home="../../", glossary=glossary,
                                       company=page, hub=hub)
                problems += ["%s：%s" % (co["id"], w) for w in page.get("warnings", [])]
        except Exception as ex:  # noqa: BLE001 — 一家公司的页面出错不影响其他公司
            if os.path.isdir(page_dir):
                shutil.rmtree(page_dir)
            problems.append("%s 的页面没有生成：%s" % (co["id"], ex))
        else:
            pages.append("c/%s/index.html" % co["id"])
            total += info["bytes"]
            linked.add(co["id"])
        dl = os.path.join(out_dir, "data", co["id"])
        os.makedirs(dl, exist_ok=True)
        for fn in ("income.csv", "balance.csv", "cashflow.csv", "segments.csv", "events.json", "meta.json"):
            if os.path.exists(os.path.join(src, fn)):
                shutil.copy(os.path.join(src, fn), os.path.join(dl, fn))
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
    try:
        idx = HB.build_index(root, reg, linked, feed, v7, v6, lambda c: summary(data_root, c), problems)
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
        if pyr.get("clinical"):
            pages.append("pyramid/clinical.html")
            total += pyr["clinical"]
        features.append(PYRAMID_LINK)
        have.add("hub_m_pyr")
        if pyr.get("clinical"):
            have.add("hub_m_clin")
    yc = build_yaocheng(root, out_dir, idx["maps"] if idx else None)
    if yc.get("error"):
        problems.append("药城统一空间、空间盒子没有生成：%s" % yc["error"])
    else:
        for k, n in sorted(yc["sizes"].items()):
            pages.append("%s/index.html" % k)
            total += n
        features += [SPACE_LINK, BOX_LINK]
        have |= {"hub_m_space", "hub_m_box", "hub_m_tree"}
    if idx:
        try:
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
    doc = render_home(root, reg, updated, data_root, linked=linked, features=features)
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(doc)
    pages.insert(0, "index.html")
    total += len(doc.encode("utf-8"))
    open(os.path.join(out_dir, ".nojekyll"), "w").close()
    return {"pages": pages, "bytes": total, "problems": problems}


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
    cl = os.path.join(out, "clinical.html")      # 临床结果对比页（同一次构建生成）
    return {"bytes": os.path.getsize(page), "clinical": os.path.getsize(cl) if os.path.exists(cl) else 0}


# ---------------- 药城：统一空间（v7）、空间盒子与技术树（v6） ----------------
YAOCHENG_DIR = "yaocheng"


def build_yaocheng(root, out_dir, maps):
    """用 yaocheng/site.py 生成 _site/space/、_site/box/（子进程，标准库）。maps：全景页跳转表，有了它页面里的公司、药物、
    技术、物料可以跳到全景页。返回 {sizes} 或 {error}。"""
    d = os.path.join(root, YAOCHENG_DIR)
    if not os.path.exists(os.path.join(d, "site.py")):
        return {"error": "仓库里没有 %s/" % YAOCHENG_DIR}
    with tempfile.TemporaryDirectory() as tmp:
        cmd = [sys.executable, os.path.join(d, "site.py"), "--out", out_dir, "--home", "../"]
        if maps:
            xp = os.path.join(tmp, "xlinks.json")
            with open(xp, "w", encoding="utf-8") as f:
                json.dump({"space": maps["space"], "box": maps["box"]}, f, ensure_ascii=False)
            cmd += ["--hub", "../hub/", "--xlinks", xp]
        try:
            r = subprocess.run(cmd, cwd=d, capture_output=True, text=True, timeout=300)
        except (OSError, subprocess.SubprocessError) as e:
            return {"error": str(e)}
    sizes = {}
    for line in (r.stdout or "").splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[2] == "bytes" and parts[1].isdigit():
            sizes[parts[0]] = int(parts[1])
    if r.returncode != 0 or not all(os.path.exists(os.path.join(out_dir, k, "index.html")) for k in ("space", "box")):
        return {"error": (r.stderr or r.stdout or "").strip()[-400:] or "site.py 返回 %d" % r.returncode}
    return {"sizes": sizes}


HUB_LINK = feature_link("hub/", "全景", "Project hub",
                        "同一家公司、药物、技术、疾病在整个项目里的样子：财务、管线与获批、临床试验、技术方向、物料与关系，一处查到、一键跳转",
                        "One entity across every module, with links into each")
SPACE_LINK = feature_link("space/", "统一空间", "Unified space",
                          "技术、关键物料、公司三层同一空间：角度是技术方向，半径是研发链条位置；八种读法看产品、资本、人才、政策",
                          "Technologies, key materials and companies in one 3D space")
BOX_LINK = feature_link("box/", "空间盒子与技术树", "Space box & tech tree",
                        "公司六个面（财务、市场、管线、组织、交易、政策）和技术的来龙去脉、公司的技术路径",
                        "Six faces of each company; how technologies grew and which ones each company uses")
COMPARE_LINK = feature_link("compare/", "横向比较", "Compare companies",
                            "所有已有数据的公司按报告期末对齐：增速、毛利率、研发费用率、营业利润率、净利率、资产负债率",
                            "Growth, margins, R&D intensity and leverage, aligned by period end")
PYRAMID_LINK = feature_link("pyramid/", "疾病金字塔", "Disease Pyramid",
                            "疾病在顶、技术在底的三维地图：一病多药（分型 × 治疗线）、一药多病（适应证扩张）、美国与中国的获批状态；临床竞争页看同一群病人里的试验",
                            "Diseases, drugs, indications and technologies in one 3D view, with clinical competition by patient group")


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
