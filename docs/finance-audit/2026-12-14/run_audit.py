"""逐家打开 _site/c/<公司>/index.html（注入 probe.js），用无界面 Chrome 取出渲染后的内容，存成 JSON。"""
import json, os, re, subprocess, sys, shutil, tempfile
from concurrent.futures import ThreadPoolExecutor
SITE = sys.argv[1]
OUT = sys.argv[2]
SP = os.path.dirname(os.path.abspath(__file__))
PROBE = open(os.path.join(SP, 'probe.js'), encoding='utf-8').read()
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
os.makedirs(OUT, exist_ok=True)
def one(cid):
    src = os.path.join(SITE, 'c', cid, 'index.html')
    tmp = os.path.join(SITE, 'c', cid, '__audit.html')
    html = open(src, encoding='utf-8').read()
    open(tmp, 'w', encoding='utf-8').write(html.replace('</body>', '<script>' + PROBE + '</script></body>'))
    prof = tempfile.mkdtemp(prefix='audit_' + cid + '_')
    try:
        dom = subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--user-data-dir=' + prof, '--window-size=1440,1000',
                              '--virtual-time-budget=9000', '--allow-file-access-from-files', '--dump-dom', 'file://' + tmp],
                             capture_output=True, text=True, timeout=120).stdout
    finally:
        os.remove(tmp); shutil.rmtree(prof, ignore_errors=True)
    m = re.search(r'<script type="application/json" id="__audit">(.*?)</script>', dom, re.S)
    data = json.loads(m.group(1).replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')) if m else {'probe_failed': True}
    json.dump(data, open(os.path.join(OUT, cid + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return cid, 'probe_failed' not in data
ids = sorted(d for d in os.listdir(os.path.join(SITE, 'c')) if os.path.isdir(os.path.join(SITE, 'c', d)))
if len(sys.argv) > 3: ids = sys.argv[3].split(',')
with ThreadPoolExecutor(6) as ex:
    res = list(ex.map(one, ids))
print('ok', sum(1 for _, k in res if k), 'failed', [c for c, k in res if not k])
