"""发布前看图：把每家公司页里指定的模块截下来，几家拼成一张图，逐张看排版。

文字检查（checks.py）查不出的问题靠看图：大片空白、标签重叠、图挤成一团、颜色不对。用法：

    python3 -m master.page_audit.shots _site --cards cashflow,funds --out /tmp/shots [--companies lly,dyn] [--per 4]

每张图 --per 家（两列），文件名 sheet-01.png、sheet-02.png……；每格上方写公司代码。
做法和 render.py 一样：本地 HTTP 服务提供网站目录；请求 /c/<公司>/__shot.html?cards=… 时只显示这几个模块（其余隐藏，
磁盘上的文件不改），拼图页 /__sheet.html 用 iframe 把几家放在一起，再用无界面 Chrome 截图。只用标准库。
"""
import argparse
import functools
import http.server
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.parse
from pathlib import Path

from .render import find_chrome

CELL_W, CELL_H, SCALE = 1440, 1150, 0.5


def _only(cards):
    """只显示这几个模块的样式：板块里别的卡片、页头、导航都藏起来。"""
    keep = ",".join("#%s" % c for c in cards)
    secs = ", .ly-page > ".join("section.ly-section:has(#%s)" % c for c in cards)
    return ("<style>body > nav, .ly-module-nav, #periodbar, .ly-page > :not(section.ly-section), body > footer, .site-footer {display:none !important}"
            ".ly-page > section.ly-section {display:none !important} .ly-page > %s {display:block !important}"
            "section.ly-section article.ly-card:not(%s) {display:none !important}"
            "main {padding-top:8px !important}</style>" % (secs, keep))


def _sheet(ids, cards):
    cols = 2
    cells = "".join('<figure><figcaption>%s</figcaption><iframe src="/c/%s/__shot.html?cards=%s" scrolling="no"></iframe></figure>'
                    % (i, i, ",".join(cards)) for i in ids)
    return ("<!doctype html><meta charset=utf-8><style>body{margin:0;background:#111;color:#ddd;font:14px sans-serif;"
            "display:grid;grid-template-columns:repeat(%d,%dpx);gap:8px;padding:8px}"
            "figure{margin:0;width:%dpx;height:%dpx;overflow:hidden;position:relative}"
            "figcaption{position:absolute;z-index:2;left:6px;top:2px;background:#000c;padding:1px 6px;font-weight:bold}"
            "iframe{border:0;width:%dpx;height:%dpx;transform:scale(%s);transform-origin:0 0}</style>%s"
            % (cols, CELL_W * SCALE, CELL_W * SCALE, CELL_H * SCALE, CELL_W, CELL_H, SCALE, cells))


class _Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, html):
        body = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(url.query)
        cards = [c for c in (q.get("cards") or [""])[0].split(",") if re.fullmatch(r"[A-Za-z0-9_\-]+", c)]
        if url.path == "/__sheet.html":
            ids = [i for i in (q.get("ids") or [""])[0].split(",") if re.fullmatch(r"[A-Za-z0-9_\-]+", i)]
            return self._send(_sheet(ids, cards))
        m = re.fullmatch(r"/c/([A-Za-z0-9_\-]+)/__shot\.html", url.path)
        if not m:
            return super().do_GET()
        f = Path(self.directory) / "c" / m.group(1) / "index.html"
        if not f.is_file():
            return self.send_error(404)
        html = f.read_text(encoding="utf-8").replace("</head>", _only(cards) + "</head>", 1)
        # 相对路径（data/…）按公司目录解析
        html = html.replace("<head>", '<head><base href="/c/%s/">' % m.group(1), 1)
        return self._send(html)


def shoot(site, ids, cards, out, per=4, chrome=None, budget_ms=60000):
    chrome = chrome or find_chrome()
    if not chrome:
        raise RuntimeError("找不到 Chrome（设环境变量 CHROME 指向 Chrome 或 Chromium）")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    handler = functools.partial(_Handler, directory=str(Path(site).resolve()))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % server.server_address[1]
    files = []
    try:
        for n in range(math.ceil(len(ids) / per)):
            group = ids[n * per:(n + 1) * per]
            rows = math.ceil(len(group) / 2)
            w, h = int(CELL_W * SCALE * 2 + 24), int((CELL_H * SCALE + 8) * rows + 16)
            path = out / ("sheet-%02d.png" % (n + 1))
            prof = tempfile.mkdtemp(prefix="page_shots_")
            try:
                subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars", "--no-first-run",
                                "--user-data-dir=" + prof, "--window-size=%d,%d" % (w, h), "--virtual-time-budget=%d" % budget_ms,
                                "--screenshot=" + str(path), "%s/__sheet.html?ids=%s&cards=%s" % (base, ",".join(group), ",".join(cards))],
                               capture_output=True, text=True, timeout=300)
            finally:
                shutil.rmtree(prof, ignore_errors=True)
            files.append((path, group))
    finally:
        server.shutdown()
        server.server_close()
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("site")
    ap.add_argument("--cards", required=True, help="要看的模块 id，逗号分隔（如 cashflow,funds）")
    ap.add_argument("--out", required=True)
    ap.add_argument("--companies", help="只截这些公司；默认网站里全部上线公司")
    ap.add_argument("--per", type=int, default=4)
    args = ap.parse_args(argv)
    site = Path(args.site)
    ids = args.companies.split(",") if args.companies else \
        [c["id"] for c in json.loads((site / "master/companies.json").read_text(encoding="utf-8"))]
    for path, group in shoot(site, ids, args.cards.split(","), args.out, args.per):
        print("%s  %s" % (path, " ".join(group)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
