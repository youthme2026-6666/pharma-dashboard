"""生成独立网页版（GitHub Pages）：沿用 page/ 下同一份页面、计算和绘图代码，数据来自 data/。

礼来的页面是标准页面；其他公司传入 company（agent/core/pagedata.py 的 company_page 结果），
用同一份页面，数据换成由统一格式换算的 7 个数据集，公司专属文字按 data-co 替换。"""
import csv
import datetime as dt
import html
import json
import os
import re
import shutil

from .datasets import NAMES
from ..core.segment_names import copy_download

D3_URL = "https://cdnjs.cloudflare.com/ajax/libs/d3/7.9.0/d3.min.js"
FILES = {"income_statement": "利润表（季度）", "income_annual": "利润表（年度）", "balance_sheet": "资产负债表",
         "product_revenue": "分产品收入", "price_volume": "价格/汇率/销量（季度）", "price_volume_annual": "价格/汇率/销量（年度）",
         "events": "重大事件"}


def _cell(v):
    """与 Claude 看板读取数据的方式一致：CSV 单元格去掉首尾空格，空的变成 null；JSON 里的嵌套值转成字符串。"""
    if v is None:
        return None
    if isinstance(v, str):
        v = v.strip()
        return v or None
    if isinstance(v, (int, float, bool)):
        return v
    return json.dumps(v, ensure_ascii=False)


def load_rows(data_dir):
    out = {}
    for n in NAMES:
        if n == "events":
            with open(os.path.join(data_dir, "events.json"), encoding="utf-8") as f:
                out[n] = [{k: _cell(v) for k, v in r.items()} for r in json.load(f)]
        else:
            with open(os.path.join(data_dir, n + ".csv"), encoding="utf-8", newline="") as f:
                out[n] = [{k: _cell(v) for k, v in r.items()} for r in csv.DictReader(f)]
    return out


def _wrap(code, name):
    # Claude 看板把每个脚本包在函数里执行；这里照做，两个文件里的顶层变量就不会互相冲突。
    return "(function () {\n" + code + "\n}).call(this);\n//# sourceURL=" + name + "\n"


def build_site(root, out_dir, updated=None, latest=None, data_dir=None, home=None, glossary=None, company=None, hub=None, funds=None, disclosure=None,
               conditions=None):
    """home：首页的相对地址（多公司网站里显示“返回全部公司”）；hub：这家公司在全景页的地址（显示“在整个项目里看”）；
    glossary：中英术语表（agent/glossary.json），页面据此显示英文；
    company：其他公司的页面内容（见 agent/core/pagedata.py），不传时生成礼来页面；
    funds：现金流量、资金层和行情的数据集（见 agent/core/funds.py）；不传时这几块整块不出现；
    conditions：这家公司满足的出现条件（page/contents.json），写进 <meta name="ly-conditions">，发布前逐家核对。"""
    page_dir, web_dir = os.path.join(root, "page"), os.path.join(root, "agent", "web")
    data_dir = data_dir or os.path.join(root, "data", "lly")
    with open(os.path.join(page_dir, "index.html"), encoding="utf-8") as f:
        page = f.read()
    body = re.sub(r'<meta name="dash-one-writer"\s*/?>\s*', "", page)
    body = re.sub(r'\s*<script src="(calcs|app)\.js"></script>', "", body).strip()
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    os.makedirs(os.path.join(out_dir, "data"))
    if company:
        from ..core.pagedata import apply_subs
        rows = {n: [{k: _cell(v) for k, v in r.items()} for r in company["rows"][n]] for n in NAMES}
        body = apply_subs(body, company["subs"])
        for old, new in company.get("replace", []):      # 报告币种不是美元：“亿美元”“百万美元”换成“亿元”“百万港元”等
            body = body.replace(old, new)
        for fn, _ in company["downloads"]:
            copy_download(os.path.join(data_dir, fn), os.path.join(out_dir, "data", fn))
        links = " · ".join('<a href="data/%s">%s</a>' % (fn, html.escape(t)) for fn, t in company["downloads"])
    else:
        from ..core.pagedata import apply_subs
        if disclosure:
            copy_download(os.path.join(data_dir, "segments.csv"), os.path.join(out_dir, "data", "segments.csv"))
        else:
            body = apply_subs(body, {"segments-link": None})
        rows = load_rows(data_dir)
        if disclosure:
            # 礼来的产品表来自细数据流程，名字就是 segments.csv 的成员：带上每项是什么（kind）和口径（scheme），页面照同一规则算同比
            tag = {(r["fy"] + r["fp"], r["member"]): (r.get("kind") or "", r.get("scheme") or "")
                   for r in disclosure["filings"]["segments"] if r["axis"] == "product"}
            for r in rows["product_revenue"]:
                r["kind"], r["scheme"] = tag.get((r["quarter"], r["product"]), ("", ""))
        for n in NAMES:
            fn = n + (".json" if n == "events" else ".csv")
            shutil.copy(os.path.join(data_dir, fn), os.path.join(out_dir, "data", fn))
        links = " · ".join('<a href="data/%s">%s</a>' % (n + (".json" if n == "events" else ".csv"), html.escape(t)) for n, t in FILES.items())
    from ..core.funds import drops as fund_drops
    from ..core.pagedata import apply_subs as _subs
    if funds:
        rows.update({k: [{c: _cell(v) for c, v in r.items()} for r in vs] for k, vs in funds.items()})
    # 所有公司同一个板块顺序（docs/page-design.md）：「现金与资金」不再因为公司在烧钱而挪到前面
    body = _subs(body, fund_drops(funds or {}))
    quarters = [r["quarter"] for r in rows["income_statement"]]
    latest = latest or (max(quarters) if quarters else "—")
    updated = updated or dt.date.today().isoformat()

    def read(path):
        with open(path, encoding="utf-8") as f:
            return f.read()

    def script(code):
        # 内联脚本里不能出现 "</script"，统一写成 "<\/script"
        return "<script>\n" + code.replace("</script", "<\\/script") + "\n</script>"

    # 页面生成日：关键事件默认只列这一天往前两年（docs/page-design.md 第 5 步）
    rows["page_meta"] = [{"updated": updated}]
    data_js = "window.__DASH_DATA__ = " + json.dumps(rows, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";"
    if company or disclosure:
        data_js += "\nwindow.__COMPANY__ = " + json.dumps(company["profile"] if company else disclosure, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";"
    if glossary:
        data_js += "\nwindow.__GLOSSARY__ = " + json.dumps(glossary, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";"
    hub_a = ('<a class="site-hub" href="%s">在整个项目里看 <span class="site-en">Project hub</span></a>' % html.escape(hub)) if hub else ""
    nav = ('<nav class="site-nav"><a href="%s">← 医药行业财务看板 <span class="site-en">All companies</span></a>%s</nav>' % (html.escape(home), hub_a)) if home else ""
    parts = {
        "css": read(os.path.join(web_dir, "theme.css")),
        "body": body,
        "nav": nav,
        "updated": html.escape(updated),
        "latest": html.escape(latest),
        "links": links,
        "d3": D3_URL,
        "conditions": html.escape(" ".join(conditions or [])),
        "scripts": "\n".join([
            script(read(os.path.join(web_dir, "dash-shim.js"))),
            script(data_js),
            script(_wrap(read(os.path.join(page_dir, "calcs.js")), "calcs.js")),
            script(_wrap(read(os.path.join(page_dir, "app.js")), "app.js")),
            script("dash.__start();"),
        ]),
    }
    if company:
        parts["title"] = html.escape(company["title"])
        parts["description"] = html.escape(company["description"])
        parts["source"] = html.escape(company["footer"])
    else:
        parts.update(title=LILLY_TITLE, description=LILLY_DESCRIPTION, source=LILLY_SOURCE)
    doc = TEMPLATE
    for k, v in parts.items():
        doc = doc.replace("{{" + k + "}}", v)
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(doc)
    open(os.path.join(out_dir, ".nojekyll"), "w").close()
    return {"files": sorted(os.listdir(out_dir)), "rows": {k: len(v) for k, v in rows.items()}, "bytes": len(doc.encode("utf-8"))}


LILLY_TITLE = "礼来财务看板 · Eli Lilly"
LILLY_DESCRIPTION = "礼来（Eli Lilly）季度财务数据看板：营收、利润、产品、价格与销量、资产负债表和重大事件，每天自动检查更新。"
LILLY_SOURCE = "非官方看板，仅供参考，不构成投资建议。数据来自礼来向美国证监会（SEC）提交的 10-Q、10-K 和 8-K 业绩新闻稿；2026 年第三季度及以前的细分产品和分地区明细来自礼来投资者关系网站的财务数据表。"

TEMPLATE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{title}}</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 viewBox=%270 0 16 16%27%3E%3Crect x=%271%27 y=%279%27 width=%273%27 height=%276%27 fill=%27%232a78d6%27/%3E%3Crect x=%276.5%27 y=%275%27 width=%273%27 height=%2710%27 fill=%27%231baf7a%27/%3E%3Crect x=%2712%27 y=%271%27 width=%273%27 height=%2714%27 fill=%27%23eb6834%27/%3E%3C/svg%3E">
<meta name="description" content="{{description}}">
<meta name="ly-conditions" content="{{conditions}}">
<style>
{{css}}
</style>
</head>
<body>
{{nav}}
<div id="dash-errors" class="site-errors" hidden></div>
<main class="site-main">
{{body}}
</main>
<footer class="site-foot">
<p>{{source}}</p>
<p>数据每天自动检查，最近更新 {{updated}}，最新季度 {{latest}}。下载数据：{{links}}</p>
</footer>
<script src="{{d3}}"></script>
{{scripts}}
</body>
</html>
"""
