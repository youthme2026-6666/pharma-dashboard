"""构建页面：检查 → 布局 → 连线 → 打包成单文件 HTML。dist/ 里的文件全部由这里生成，不要手改。"""
import json, os, datetime
from collections import Counter
from . import checks as C, layout as LY, edges as ED
from .store import key_of

LET = {'disease': 'd', 'catalog': 'x', 'subtype': 's', 'target': 'g', 'drug': 'r', 'node': 't'}
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Noto+Sans+SC:wght@400;500;700&family=Noto+Serif+SC:wght@600;700;900&display=swap">')
CDN = ('<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>'
       '<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js"></script>')
TITLE = '疾病金字塔'


def health(issues):
    by = Counter(i.code for i in issues)
    items = [dict(level=C.CODES[c][0], n=n, text=C.CODES[c][1]) for c, n in sorted(by.items(), key=lambda x: ({'error': 0, 'warn': 1, 'info': 2}[C.CODES[x[0]][0]], -x[1]))]
    return dict(items=items)


def payload(db, res, issues, extra=None):
    P = res['pos']
    def withp(kind):
        out = []
        for r in db.recs[kind]:
            o = dict(r); o['p'] = P[kind].get(key_of(kind, r)); out.append(o)
        return out
    idx = {k: {key_of(k, r): i for i, r in enumerate(db.recs[k])} for k in LET}
    E = [[t, LET[ak], idx[ak][a], LET[bk], idx[bk][b], y] for (t, ak, a, bk, b, y) in ED.derive(db)]
    cfg = db.layout_cfg
    layers = [dict(id=l['id'], name=l['name'], y=l['y'], halfWidth=l['halfWidth'], stages=l.get('stages')) for l in cfg['layers']]
    t = db.taxonomy
    return dict(
        meta=db.meta, built=datetime.date.today().isoformat(),
        tax=dict(stages=t['stages'], mods=t['mods'], domains=t['domains'], subs=t['subs'], areas=t['areas'], gaps=t['gaps'],
                 tclasses=t['tclasses'], phases=t['phases'], regions=t['regions'], settings=t['settings'], regstatus=t['regstatus'], conf=t['conf'],
                 dealtypes=t['dealtypes'], territories=t['territories'], rightkinds=t['rightkinds'], dealstatus=t['dealstatus'],
                 trialstatus=t['trialstatus'], trialphase=t['trialphase'], endpoints=t['endpoints'], coregions=t.get('coregions', []), roletypes=t.get('roletypes', [])),
        layers=layers, sectors={m: list(v) for m, v in res['sectors'].items()}, cfg=dict(trace=cfg['trace']),
        d=withp('disease'), x=withp('catalog'), grp=db.recs['group'], s=withp('subtype'), g=withp('target'), r=withp('drug'),
        t=withp('node'), j=db.recs['journey'], u=db.recs['study'], c=db.recs['company'], y=db.recs['synergy'], ix=db.recs['indication'], dl=db.recs['deal'], tr=db.recs['trial'],
        E=E, parked=res['parked'], health=health(issues), al=db.aliases.get('ids', {}),
        pp=[{k: r[k] for k in PIPE_KEEP if r.get(k)} for r in db.recs.get('pipe', [])],
        pc=[{k: v for k, v in r.items() if k != 'quote'} for r in db.recs.get('pipechange', [])],
        pa=[{k: r[k] for k in ('id', 'co', 'name', 'names', 'drug', 'mech', 'mod', 'first', 'last') if r.get(k)} for r in db.recs.get('asset', [])],
        **(extra or {}))


# 公司管线条目交给页面的字段（其余字段如 by、checked、scope 只在维护时用）
PIPE_KEEP = ('id', 'co', 'aid', 'asset', 'drug', 'ind', 'dis', 'phase', 'status', 'first', 'last', 'since', 'hist', 'regions', 'combos', 'trials',
             'mech', 'mod', 'areaId', 'partner', 'src', 'conf', 'series', 'note')


# 临床竞争页（clinical.html）2026-12 起不再生成：页面代码已从仓库删除，需要时从分支 archive/space-box-clinical 找回。
# 试验、战场、方案的数据仍在 data/ 里，金字塔面板的“临床”页照常使用。


def page(db, data_json, libs, skeleton):
    """skeleton=False：在线页面（由托管方补外壳）；skeleton=True：完整 HTML（离线文件、看板网站）。"""
    web = os.path.join(db.root, 'web')
    rd = lambda f: open(os.path.join(web, f), encoding='utf-8').read()
    css, body, js = rd('style.css'), rd('body.html'), rd('engine.js') + '\n' + rd('app.js')
    data_json = data_json.replace('</', '<\\/')
    tail = f'<script id="PYR" type="application/json">{data_json}</script>\n{libs}\n<script>\n{js}\n</script>\n'
    if not skeleton:
        return (f'<title>{TITLE}</title>\n<meta name="claude:viewport-fit-sides" content="cover">\n{FONTS}\n<style>\n{css}\n</style>\n{body}\n' + tail)
    desc = db.meta.get('subtitle') or ''
    return ('<!doctype html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n'
            f'<title>{TITLE}</title>\n<meta name="description" content="{TITLE}：{desc}">\n{FONTS}\n<style>[hidden]{{display:none!important}}\n{css}\n</style>\n'
            f'</head>\n<body>\n{body}\n{tail}</body>\n</html>\n')


def build(db, force=False, out_dir=None, quiet=False, variant='all', home=None, links=None):
    """variant：
    - all（默认）：dist/disease_pyramid.html（离线，three.js 内置）+ dist/disease_pyramid_artifact.html（在线页面）
    - site：out_dir/index.html，给财务看板网站用（完整 HTML、three.js 走 CDN）；home 是“返回看板”的链接，
      links 是 {金字塔公司 id: 看板网址}，页面上对得上的公司可以点回看板；
      也可以是 {"c": {公司 id: 看板网址}, "hub": {"base": 全景页网址, "d"/"x"/"g"/"r"/"t"/"c": {id: 全景页键}}}，
      这时每个实体面板多一个“在整个项目里看”按钮。
    """
    res = LY.compute(db)
    issues, g = C.run(db, res)
    errors = [i for i in issues if i.level == 'error']
    if errors and not force:
        for i in errors[:30]:
            print(i)
        raise SystemExit(f'有 {len(errors)} 个 error，先修好再构建（或加 --force 只做预览）')
    extra = {}
    if home:
        extra['home'] = home
    if links:
        extra['links'] = links if ('c' in links and isinstance(links['c'], dict)) or 'hub' in links else {'c': links}
    data = json.dumps(payload(db, res, issues, dict(extra, pages={'pyramid': 'index.html'})), ensure_ascii=False, separators=(',', ':'))
    out_dir = out_dir or os.path.join(db.root, 'dist')
    os.makedirs(out_dir, exist_ok=True)
    if variant == 'site':
        html = page(db, data, CDN, skeleton=True)
        with open(os.path.join(out_dir, 'index.html'), 'w', encoding='utf-8') as f:
            f.write(html)
        if not quiet:
            print(f'构建完成 → {out_dir}/index.html  {len(html.encode()) / 1e6:.2f} MB')
        return res, issues
    vend = os.path.join(db.root, 'vendor')
    local = ''.join(f'<script>\n{open(os.path.join(vend, f), encoding="utf-8").read()}\n</script>' for f in ('three.r128.min.js', 'OrbitControls.r128.js'))
    off = {'pyramid': 'disease_pyramid.html'}
    onl = {'pyramid': 'index.html'}
    data_off = json.dumps(payload(db, res, issues, dict(extra, pages=off)), ensure_ascii=False, separators=(',', ':'))
    data_onl = json.dumps(payload(db, res, issues, dict(extra, pages=onl)), ensure_ascii=False, separators=(',', ':'))
    files = {
        'disease_pyramid.html': page(db, data_off, local, skeleton=True),          # 离线可用：双击打开
        'disease_pyramid_artifact.html': page(db, data_onl, CDN, skeleton=False),  # 发布为在线页面用（三维库走 CDN），发布名 index.html
    }
    for name, html in files.items():
        with open(os.path.join(out_dir, name), 'w', encoding='utf-8') as f:
            f.write(html)
    if not quiet:
        by, lv = C.summarize(issues)
        print(f'构建完成 → {out_dir}')
        for name, html in files.items():
            print(f'  {name}  {len(html.encode()) / 1e6:.2f} MB')
        print(f'  问题：error {lv.get("error", 0)} · warn {lv.get("warn", 0)} · info {lv.get("info", 0)}（详情：python3 pyr.py check）')
    return res, issues
