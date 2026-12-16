"""用无界面 Chrome 打开每家公司页，取出画完后看得见的文字（见 probe.js），每家一个字典。

网站目录由本地 HTTP 服务（只听 127.0.0.1）提供，和线上一样按网址取文件；请求 /c/<公司>/__audit.html 时
在 index.html 里注入错误监听和 probe.js，磁盘上的文件不改。Chrome 用 --dump-dom 输出页面，--virtual-time-budget
让页面里的定时器不用真的等。只用标准库。
"""
import functools
import http.server
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROBE = (Path(__file__).with_name("probe.js")).read_text(encoding="utf-8")
HEAD = "<script>window.__auditErrors=[];addEventListener('error',function(e){__auditErrors.push(String(e.message))});</script>"
CHROMES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
           "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def find_chrome():
    """Chrome 的位置：环境变量 CHROME，其次 PATH 里的 google-chrome / chromium，最后 macOS 的默认位置。找不到返回 None。"""
    for c in ((os.environ.get("CHROME") or ""),) + CHROMES:
        if c and (shutil.which(c) or os.path.isfile(c)):
            return shutil.which(c) or c
    return None


class _Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):                      # 不刷屏
        pass

    def do_GET(self):
        m = re.fullmatch(r"/c/([A-Za-z0-9_\-]+)/__audit\.html", self.path.split("?")[0])
        if not m:
            return super().do_GET()
        f = Path(self.directory) / "c" / m.group(1) / "index.html"
        if not f.is_file():
            return self.send_error(404)
        html = f.read_text(encoding="utf-8")
        html = html.replace("<head>", "<head>" + HEAD, 1).replace("</body>", "<script>" + PROBE + "</script></body>", 1)
        body = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def _dump(chrome, url, budget_ms, timeout):
    prof = tempfile.mkdtemp(prefix="page_audit_")
    try:
        out = subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars", "--no-first-run",
                              "--user-data-dir=" + prof, "--window-size=1440,1000", "--virtual-time-budget=%d" % budget_ms,
                              "--dump-dom", url], capture_output=True, text=True, timeout=timeout)
        return out.stdout
    finally:
        shutil.rmtree(prof, ignore_errors=True)


def parse_dump(dom):
    m = re.search(r'<script type="application/json" id="__audit">(.*?)</script>', dom or "", re.S)
    if not m:
        return None
    return json.loads(m.group(1).replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&"))


def render(site, ids, workers=4, budget_ms=40000, timeout=180, chrome=None):
    """{公司: 取出的内容}；某一页没取到时值为 {"probe_failed": 原因}。"""
    chrome = chrome or find_chrome()
    if not chrome:
        raise RuntimeError("找不到 Chrome（设环境变量 CHROME 指向 Chrome 或 Chromium）")
    handler = functools.partial(_Handler, directory=str(Path(site).resolve()))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % server.server_address[1]

    def one(cid):
        for attempt in (1, 2):                          # 偶尔 Chrome 启动慢、没等到页面画完：再试一次
            try:
                data = parse_dump(_dump(chrome, "%s/c/%s/__audit.html" % (base, cid), budget_ms, timeout))
            except subprocess.TimeoutExpired:
                data = None
            if data is not None:
                return cid, data
        return cid, {"probe_failed": "页面没有画完（Chrome 两次都没取到检查结果）"}

    try:
        with ThreadPoolExecutor(workers) as ex:
            return dict(ex.map(one, ids))
    finally:
        server.shutdown()
        server.server_close()
