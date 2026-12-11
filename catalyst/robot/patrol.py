"""内容巡检机器人：像人一样打开催化剂页面，点开“公司”页的每一家公司、每个标签、每个产品、每个药，
再点几条揭晓，按 config/rules 里的规则（config/inspect_rules.json）找出缺失、报错、点了没反应、过期没更新的地方。

只找问题、写报告，不改任何数据。报告：dist/inspect_report.json（逐条）和 dist/inspect_report.md（给人看）。
用法（在 catalyst/ 目录，先 python3 cat.py build）：
    python3 robot/patrol.py                    # 全部公司
    python3 robot/patrol.py --only VRTX LLY    # 只看几家
需要 playwright 和 chromium（工作流里安装）。
"""
import argparse
import asyncio
import datetime as dt
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES = os.path.join(ROOT, "config", "inspect_rules.json")
PAGE = os.path.join(ROOT, "dist", "catalysts.html")
DATA_JSON = os.path.join(ROOT, "dist", "catalysts.json")
OUT_JSON = os.path.join(ROOT, "dist", "inspect_report.json")
OUT_MD = os.path.join(ROOT, "dist", "inspect_report.md")
OUT_ISSUE = os.path.join(ROOT, "dist", "inspect_issue.md")
AREA = {"page": "页面", "fin": "经营", "prod": "产品", "cash": "资金", "pipe": "管线", "ev": "揭晓", "drug": "药物详情", "product": "产品详情",
        "asset": "管线资产详情", "event": "揭晓面板"}


def load_rules():
    with open(RULES, encoding="utf-8") as f:
        return json.load(f)


def need_of(rules, cat):
    for name, p in rules["profiles"].items():
        if cat in p["cats"]:
            return name, p["need"]
    return "其他", rules["default_need"]


class Report:
    def __init__(self):
        self.items = []

    def add(self, level, co, area, what, where="", name=""):
        self.items.append({"level": level, "co": co, "name": name, "area": area, "what": what, "where": where})


async def text_of(pg, sel):
    return await pg.evaluate("s => { const n = document.querySelector(s); return n ? n.innerText : null; }", sel)


def small_revenue(fin, rules):
    """近四季（或近两个半年、最近一年）营收合计折合不到 prod_min_revenue_musd 百万美元，例如还没有产品上市的生物技术公司：
    产品拆分本来就没有，不算缺失（只记信息）。日元等大面额币种按汇率粗换；没有财报的不算（财报缺失另报）。"""
    if not fin or not (fin.get("inc") or {}).get("revenue"):
        return False
    n = {"Q": 4, "H": 2}.get(fin.get("per"), 1)
    xs = [x for x in fin["inc"]["revenue"][-n:] if x is not None]
    if not xs:
        return True                 # 有财报、但没有营收这一行：还没有收入
    per_usd = rules.get("fx_per_usd", {}).get(fin.get("ccy") or "USD", 1.0)
    return sum(xs) / per_usd < rules.get("prod_min_revenue_musd", 100)


async def click_and_wait(pg, sel, check_js, ms):
    """点一个元素，等页面出现期待的变化（check_js 返回真）；返回用了多少毫秒，超时返回 None。"""
    t0 = time.time()
    await pg.click(sel)
    try:
        await pg.wait_for_function(check_js, timeout=ms)
    except Exception:  # noqa: BLE001  超时：点了没反应
        return None
    return int((time.time() - t0) * 1000)


async def inspect(only=None):
    from playwright.async_api import async_playwright
    rules = load_rules()
    rep = Report()
    errors = []
    url = "file://" + PAGE
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1440, "height": 950})
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        await pg.goto(url + "#companies")
        await pg.wait_for_timeout(800)
        with open(DATA_JSON, encoding="utf-8") as f:
            data = json.load(f)       # 页面用的同一份数据：只拿来知道“应该有什么”（公司类型、药的阶段、待核的揭晓）
        drugs = data.get("drugs") or {}
        meta = {"asof": (data.get("meta") or {}).get("asof"), "built": (data.get("meta") or {}).get("built"),
                "due": [{"id": e["id"], "title": e.get("title"), "t": [x["t"] for x in e.get("ex") or [] if x.get("k") == "own"], "e": e.get("e") or e.get("s")}
                        for e in data["events"] if not e.get("past") and e.get("status") in rules["events"]["flag_status"]],
                "tickers": [{"id": t["id"], "name": t["name"], "cat": t.get("cat") or t.get("group")} for t in data["tickers"]]}
        for d in meta["due"]:
            for t in d["t"] or ["—"]:
                rep.add("stale", t, "ev", "日期已过还没更新结果：%s（窗口到 %s）" % (d["title"], d["e"]), "#e-" + d["id"])
        rows = await pg.evaluate("Array.from(document.querySelectorAll('#cov .cotr[data-co]')).map(n => n.dataset.co)")
        cats = {t["id"]: t for t in meta["tickers"]}
        for cid in rows:
            if only and cid not in only:
                continue
            t = cats.get(cid, {"name": cid, "cat": ""})
            name = t["name"]
            prof, need = need_of(rules, t.get("cat"))
            n_err = len(errors)
            ms = await click_and_wait(pg, '#cov .cotr[data-co="%s"]' % cid, "() => !!document.querySelector('#card [data-co-panel]')", rules["max_click_ms"])
            if ms is None:
                rep.add("error", cid, "page", "点公司这一行，右侧没有打开公司面板", "#companies", name)
                continue
            for tab in ("ov", "prod", "fin", "cash", "pipe", "ev"):
                js = "() => { const n = document.querySelector('#card [data-co-sec]'); return !!n && n.dataset.coSec === '%s'; }" % tab
                ms = await click_and_wait(pg, '#card [data-co-tab="%s"]' % tab, js, rules["max_click_ms"])
                where = "#companies/c-%s/t-%s" % (cid.lower(), tab)
                if ms is None:
                    rep.add("error", cid, tab, "点“%s”标签没有反应" % rules["tab_names"][tab], where, name)
                    continue
                body = await text_of(pg, "#card") or ""
                for bad in rules["bad_text"]:
                    if bad in body:
                        rep.add("error", cid, tab, "页面上出现了“%s”" % bad, where, name)
                empties = await pg.evaluate("Array.from(document.querySelectorAll('#card [data-empty]')).map(n => n.dataset.empty)")
                if tab in need and tab != "ov":
                    small = tab == "prod" and small_revenue(data.get("fin", {}).get(cid), rules)
                    for e in empties:
                        lvl = "info" if e.startswith("过去一年") or small else "gap"
                        rep.add(lvl, cid, tab, e + ("（营收很少，没有产品拆分不算缺）" if small else ""), where, name)
                if tab == "prod":
                    prods = await pg.evaluate("Array.from(document.querySelectorAll('#card [data-co-prod]')).map(n => n.dataset.coProd)")
                    for i, m in enumerate(prods):
                        sel = '#card [data-co-prod="%s"]' % m.replace('"', '\\"')
                        ok = await click_and_wait(pg, sel, "() => !!document.querySelector('#card .coback')", rules["max_click_ms"])
                        if ok is None:
                            rep.add("error", cid, "product", "点产品“%s”没有打开详情" % m, where, name)
                            continue
                        det = await text_of(pg, "#card") or ""
                        if "没找到这个产品" in det:
                            rep.add("error", cid, "product", "产品“%s”详情打不开（数据对不上）" % m, where, name)
                        for bad in rules["bad_text"]:
                            if bad in det:
                                rep.add("error", cid, "product", "产品“%s”详情里出现了“%s”" % (m, bad), where, name)
                        await pg.click("#card .coback")
                        await pg.wait_for_function("() => !!document.querySelector('#card [data-co-sec]')", timeout=rules["max_click_ms"])
                if tab == "pipe":
                    ids = await pg.evaluate("Array.from(document.querySelectorAll('#card [data-co-drug]')).map(n => n.dataset.coDrug)")
                    for did in ids:
                        d = {"id": did, "ph": (drugs.get(did) or {}).get("ph"), "n": (drugs.get(did) or {}).get("n") or did}
                        sel = '#card [data-co-drug="%s"]' % d["id"]
                        ok = await click_and_wait(pg, sel, "() => !!document.querySelector('#card .coback')", rules["max_click_ms"])
                        dw = "#companies/c-%s/d-%s" % (cid.lower(), d["id"])
                        if ok is None:
                            rep.add("error", cid, "drug", "点药“%s”没有打开详情" % d["n"], dw, name)
                            continue
                        dem = await pg.evaluate("Array.from(document.querySelectorAll('#card [data-empty]')).map(n => n.dataset.empty)")
                        det = await text_of(pg, "#card") or ""
                        if "没找到这个药" in det:
                            rep.add("error", cid, "drug", "药“%s”详情打不开" % d["n"], dw, name)
                        if rules["drug"]["need_indication"] and "适应证待补" in dem:
                            rep.add("gap", cid, "drug", "药“%s”没有适应证" % d["n"], dw, name)
                        if rules["drug"]["need_pipeline_record"] and any(x.startswith("没有管线原文记录") for x in dem) and d["ph"] not in ("approved",):
                            rep.add("gap", cid, "drug", "在研药“%s”没有管线原文记录" % d["n"], dw, name)
                        if d["ph"] in rules["drug"]["need_upcoming_event_phases"] and any("没有登记接下来" in x for x in dem):
                            rep.add("gap", cid, "drug", "%s药“%s”没有登记接下来的读出或审批" % ({"p3": "III 期", "filed": "已申报"}.get(d["ph"], ""), d["n"]), dw, name)
                        for bad in rules["bad_text"]:
                            if bad in det:
                                rep.add("error", cid, "drug", "药“%s”详情里出现了“%s”" % (d["n"], bad), dw, name)
                        await pg.click("#card .coback")
                        await pg.wait_for_function("() => !!document.querySelector('#card [data-co-sec]')", timeout=rules["max_click_ms"])
                if tab == "pipe":
                    # 还没归并到药物库的资产（申报原文）：抽几个点开，看详情打得开、有适应证和出处
                    xas = await pg.evaluate("Array.from(document.querySelectorAll('#card [data-co-asset]')).map(n => n.dataset.coAsset)")
                    for aid in xas[:rules.get("asset", {}).get("click_per_company", 3)]:
                        aw = "#companies/c-%s/x-%s" % (cid.lower(), aid)
                        ok = await click_and_wait(pg, '#card [data-co-asset="%s"]' % aid.replace('"', '\\"'), "() => !!document.querySelector('#card .coback')", rules["max_click_ms"])
                        if ok is None:
                            rep.add("error", cid, "asset", "点管线资产“%s”没有打开详情" % aid, aw, name)
                            continue
                        det = await text_of(pg, "#card") or ""
                        if "没找到这个资产" in det:
                            rep.add("error", cid, "asset", "管线资产“%s”详情打不开（数据对不上）" % aid, aw, name)
                        elif not await pg.query_selector("#card .copr a"):
                            rep.add("gap", cid, "asset", "管线资产“%s”没有带出处的适应证" % aid, aw, name)
                        for bad in rules["bad_text"]:
                            if bad in det:
                                rep.add("error", cid, "asset", "管线资产“%s”详情里出现了“%s”" % (aid, bad), aw, name)
                        await pg.click("#card .coback")
                        await pg.wait_for_function("() => !!document.querySelector('#card [data-co-sec]')", timeout=rules["max_click_ms"])
            # 揭晓：点几条，看事件面板有没有标题和时间
            await pg.click('#card [data-co-tab="ev"]')
            await pg.wait_for_timeout(80)
            evn = await pg.evaluate("document.querySelectorAll('#card [data-co-sec=ev] .crow').length")
            for i in range(min(evn, rules["events"]["click_per_company"])):
                rows_ev = await pg.query_selector_all("#card [data-co-sec=ev] .crow")
                if i >= len(rows_ev):
                    break
                label = (await rows_ev[i].inner_text()).split("\n")[0]
                await rows_ev[i].click()
                try:
                    await pg.wait_for_function("() => location.hash.indexOf('e-') >= 0 && document.querySelector('#card .vz h2')", timeout=rules["max_click_ms"])
                    vz = await text_of(pg, "#card .vz") or ""
                    if len(vz.strip()) < 20:
                        rep.add("error", cid, "event", "揭晓“%s”的面板几乎是空的" % label, "", name)
                except Exception:  # noqa: BLE001
                    rep.add("error", cid, "event", "点揭晓“%s”没有打开事件面板" % label, "", name)
                await pg.goto(url + "#companies/c-%s/t-ev" % cid.lower())
                await pg.wait_for_timeout(250)
            if len(errors) > n_err:
                for e in errors[n_err:][:3]:
                    rep.add("error", cid, "page", "脚本报错：%s" % e[:160], "#companies/c-%s" % cid.lower(), name)
            await pg.goto(url + "#companies")
            await pg.wait_for_timeout(150)
        await b.close()
    return meta, rep


def write(meta, rep, only):
    items = rep.items
    lv = ("error", "stale", "gap", "info")
    by_area = {}
    for x in items:
        by_area.setdefault(x["area"], {}).setdefault(x["level"], 0)
        by_area[x["area"]][x["level"]] += 1
    out = {"at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "data_asof": meta.get("asof"), "built": meta.get("built"),
           "only": only or None, "counts": {k: sum(1 for x in items if x["level"] == k) for k in lv}, "by_area": by_area, "items": items}
    prev = None
    if os.path.exists(OUT_JSON):
        try:
            with open(OUT_JSON, encoding="utf-8") as f:
                prev = json.load(f)
        except ValueError:
            prev = None
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    names = {"error": "错误", "stale": "过期", "gap": "缺失", "info": "提示"}
    L = ["# 催化剂 · 内容巡检报告", "",
         "机器人在 %s 点遍了“公司”页（数据截至 %s）。只报告，不改数据；规则在 `catalyst/config/inspect_rules.json`。" % (out["at"], out["data_asof"]), ""]
    cnt = out["counts"]
    pc = (prev or {}).get("counts") or {}
    L.append("| 级别 | 条数 | 上次 |")
    L.append("|---|---|---|")
    for k in lv:
        L.append("| %s | %d | %s |" % (names[k], cnt[k], pc.get(k, "—")))
    L += ["", "## 按栏目", "", "| 栏目 | 错误 | 过期 | 缺失 | 提示 |", "|---|---|---|---|---|"]
    for a in sorted(by_area, key=lambda a: -sum(by_area[a].values())):
        L.append("| %s | %s |" % (AREA.get(a, a), " | ".join(str(by_area[a].get(k, 0)) for k in lv)))
    L += ["", "## 按公司（错误、过期在前）", ""]
    cos = {}
    for x in items:
        cos.setdefault(x["co"], []).append(x)
    order = sorted(cos, key=lambda c: (-sum(1 for x in cos[c] if x["level"] in ("error", "stale")), -len(cos[c]), c))
    for c in order:
        xs = sorted(cos[c], key=lambda x: (lv.index(x["level"]), x["area"]))
        L.append("### %s %s（%d 条）" % (c, xs[0].get("name") or "", len(xs)))
        for x in xs[:40]:
            L.append("- [%s · %s] %s%s" % (names[x["level"]], AREA.get(x["area"], x["area"]), x["what"], (" `%s`" % x["where"]) if x["where"] else ""))
        if len(xs) > 40:
            L.append("- ……还有 %d 条" % (len(xs) - 40))
        L.append("")
    md = "\n".join(L)
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(md)
    # 给 issue 用的版本（GitHub 正文最多 65536 字）：太长时截断，完整版看仓库里的 dist/inspect_report.md
    tail = "\n\n……报告太长，后面截掉了；完整版见仓库 `catalyst/dist/inspect_report.md`。"
    with open(OUT_ISSUE, "w", encoding="utf-8") as f:
        f.write(md if len(md) <= 60000 else md[:60000].rsplit("\n", 1)[0] + tail)
    return out


def main():
    ap = argparse.ArgumentParser(description="内容巡检机器人：只找问题，不改数据")
    ap.add_argument("--only", nargs="*", help="只看这些公司（股票代码）")
    a = ap.parse_args()
    if not os.path.exists(PAGE):
        sys.exit("没有 dist/catalysts.html：先运行 python3 cat.py build")
    meta, rep = asyncio.run(inspect(set(a.only) if a.only else None))
    out = write(meta, rep, a.only)
    c = out["counts"]
    print("巡检完成：错误 %d、过期 %d、缺失 %d、提示 %d → dist/inspect_report.md" % (c["error"], c["stale"], c["gap"], c["info"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
