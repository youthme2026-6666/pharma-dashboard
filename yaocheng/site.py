#!/usr/bin/env python3
"""药城两个三维页面的拼装：统一空间（v7）→ space/index.html，空间盒子与技术树（v6）→ box/index.html。

只用标准库，兼容 Python 3.9。页面 = src/ 下的 HTML、CSS、JS + 已生成的 data.json（数据由各自的 build_data.py 生成，
这里不重新计算）。三维库 three.js r128 从 CDN 加载；没有 WebGL 时右侧二维页面照常可用。

    python3 yaocheng/site.py --out _site --home ../ --hub ../hub/ --xlinks xl.json   # 网站版（财务看板的 site 构建调用）
    python3 yaocheng/site.py --out /tmp/yc --variant artifact                         # claude.ai artifact 版（只有页面主体）

--xlinks 是 JSON：{"space": {co|drug|tech|mat: {页面 id: 全景页键}}, "box": {co|tech: {...}}}，
由 agent/core/hub.py 生成；有了它，页面里的公司、药物、技术、物料可以跳到全景页（在整个项目里看）。
"""
import argparse
import json
import os
import sys

H = os.path.dirname(os.path.abspath(__file__))

PAGES = {
    # 输出目录: (源目录, 标题, JS 拼接顺序, 页面说明)
    "space": ("v7", "药城统一空间", ["core.js", "space.js", "modes.js", "ledger.js", "plane.js", "main.js"],
              "技术、关键物料、公司三层同一空间：角度是技术方向，半径是研发链条位置。"),
    "box": ("v6", "空间盒子与技术树", ["core.js", "charts.js", "box.js", "tree.js", "ledger.js", "main.js"],
            "空间盒子看公司（财务、市场、管线、组织、交易、政策六个面），技术树看技术的来龙去脉和公司的技术路径。"),
}
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Noto+Sans+SC:wght@400;500;700&family=Noto+Serif+SC:wght@600;700;900&display=swap">')
THREE = ('<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>'
         '<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js"></script>')
# artifact 宿主会给页面加这几条基础样式；网站版自己带上，两边看起来一样
BASE_CSS = (":root{color-scheme:light;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}"
            "body{margin:0;font-size:14px;font-family:system-ui,sans-serif}img{max-width:100%}[hidden]{display:none!important}")


def _read(*p):
    with open(os.path.join(H, *p), encoding="utf-8") as f:
        return f.read()


def _json_script(id_, obj_or_text):
    text = obj_or_text if isinstance(obj_or_text, str) else json.dumps(obj_or_text, ensure_ascii=False, separators=(",", ":"))
    return '<script id="%s" type="application/json">%s</script>' % (id_, text.replace("</", "<\\/"))


def body(key, xl=None):
    """页面主体（artifact 版就是它；网站版外面再包一层文档头）。xl 为 None 时不写 XL，跳转按钮不出现。"""
    src, title, order, _ = PAGES[key]
    parts = ["<title>%s</title>" % title, '<meta name="claude:viewport-fit-sides" content="cover">', FONTS,
             "<style>\n%s\n</style>" % _read(src, "src", "style.css"), _read(src, "src", "body.html"),
             _json_script("DATA", _read(src, "data.json"))]
    if xl is not None:
        parts.append(_json_script("XL", xl))
    parts += [THREE, "<script>\n%s\n</script>" % "\n".join(_read(src, "src", f) for f in order)]
    return "\n".join(parts) + "\n"


def document(key, xl):
    _, title, _, desc = PAGES[key]
    return ('<!doctype html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
            '<meta name="description" content="%s">\n<style>%s</style>\n</head>\n<body>\n%s</body>\n</html>\n'
            % (desc, BASE_CSS, body(key, xl)))


def build(out, variant="site", home=None, hub=None, xlinks=None):
    """写出两个页面，返回 {输出目录: 字节数}。"""
    sizes = {}
    for key in PAGES:
        if variant == "artifact":
            path = os.path.join(out, key + ".html")
            doc = body(key)
        else:
            ids = (xlinks or {}).get(key, {})
            xl = {"home": home or "", "hub": hub or "", "ids": ids}
            path = os.path.join(out, key, "index.html")
            doc = document(key, xl)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(doc)
        sizes[key] = len(doc.encode("utf-8"))
    return sizes


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--out", required=True, help="输出目录（网站版写 <out>/space/、<out>/box/；artifact 版写 <out>/space.html、box.html）")
    p.add_argument("--variant", choices=["site", "artifact"], default="site")
    p.add_argument("--home", help="网站版“财务看板”链接，例如 ../")
    p.add_argument("--hub", help="网站版全景页链接，例如 ../hub/")
    p.add_argument("--xlinks", help="网站版跳转表 JSON 文件（agent/core/hub.py 生成）")
    a = p.parse_args(argv)
    xl = None
    if a.xlinks:
        with open(a.xlinks, encoding="utf-8") as f:
            xl = json.load(f)
    sizes = build(a.out, a.variant, a.home, a.hub, xl)
    for k, n in sizes.items():
        print("%s %d bytes" % (k, n))
    return 0


if __name__ == "__main__":
    sys.exit(main())
