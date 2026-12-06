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
        arenas=[{k: a.get(k) for k in ('id', 'name', 'dis', 'sub', 'setting')} for a in db.recs.get('arena', [])], **(extra or {}))


# ---------------------------------------------------------------- 临床结果对比页（clinical.html）
CL_TITLE = '临床竞争'


def _comparator_drugs(db):
    """对照组文字里提到的已有药物（中文名、英文名或 id），用来画“上一项试验的试验药成了下一项的对照”。"""
    needles = []
    for r in db.recs['drug']:
        for nm in (r.get('name'), r.get('en'), r['id']):
            nm = (nm or '').strip()
            if not nm:
                continue
            cjk = any('\u4e00' <= ch <= '\u9fff' for ch in nm)
            if (cjk and len(nm) >= 3) or (not cjk and len(nm) >= 6 and '_' not in nm):
                needles.append((nm.lower(), r['id']))
    needles.sort(key=lambda x: -len(x[0]))

    def find(text):
        t, hit = (text or '').lower(), []
        for nm, i in needles:
            k = t.find(nm)
            if k >= 0:
                hit.append(i)
                t = t[:k] + ' ' * len(nm) + t[k + len(nm):]
        return sorted(set(hit))
    return find


def _norm_name(s):
    return ''.join(ch for ch in (s or '').lower() if ch.isalnum())


def _approvals(db, aix):
    """适应证 → 试验：同名试验优先；适应证没写试验名时，同一战场上同一个药只有一项试验才对上。
    返回 {试验 id: {us/cn: {status, date}}} 和 {战场 id: [对不上试验的适应证]}。"""
    from . import arenas as AR
    by_arena = {}
    for t in db.recs['trial']:
        a = AR.arena_of(db, t, aix)
        if a:
            by_arena.setdefault(a['id'], []).append(t)
    out, loose = {}, {}
    for ix in db.recs['indication']:
        a = AR.arena_of(db, ix, aix)
        if not a:
            continue
        pool = by_arena.get(a['id'], [])
        nm = _norm_name(ix.get('trialName') or '')
        hit = [t for t in pool if nm and (_norm_name(t['name']) == nm or nm in _norm_name(t['name']).split('_'))]
        if not hit and nm:
            hit = [t for t in pool if nm and (nm in _norm_name(t['name']) or _norm_name(t['name']) in nm) and t['drug'] in (ix['drug'], *(t.get('partners') or []))]
        if not hit and not nm:
            same = [t for t in pool if t['drug'] == ix['drug']]
            hit = same if len(same) == 1 else []
        reg = {g: {'status': (ix.get(g) or {}).get('status'), 'date': (ix.get(g) or {}).get('date')} for g in ('us', 'cn') if (ix.get(g) or {}).get('status')}
        if hit:
            for t in hit[:1]:
                cur = out.setdefault(t['id'], {})
                for g, v in reg.items():
                    old = cur.get(g)
                    if not old or (v['status'] == 'approved' and old['status'] != 'approved'):
                        cur[g] = v
        else:
            loose.setdefault(a['id'], []).append({'drug': ix['drug'], 'partners': ix.get('partners') or [], 'population': ix.get('population'),
                                                  'trialName': ix.get('trialName'), **reg})
    return out, loose


def clinical_payload(db, pages):
    """临床页用的精简数据：试验（含终点）、涉及的药物 / 公司 / 疾病 / 分型、战场与方案、词表。"""
    from . import arenas as AR
    from .schema import TRIAL_REGIONS, RX_CLASSES
    find = _comparator_drugs(db)
    studies = {s['id']: s for s in db.recs['study']}
    aix = AR.index(db)
    appr, loose = _approvals(db, aix)
    trials, dr_ids = [], set()
    for t in db.recs['trial']:
        o = {k: t.get(k) for k in ('id', 'name', 'nct', 'drug', 'partners', 'comparator', 'dis', 'sub', 'setting', 'population', 'phase', 'design', 'n',
                                   'status', 'readout', 'endpoints', 'sources', 'conf', 'by', 'note',
                                   'arm_rx', 'ctrl_rx', 'extra', 'region', 'expect', 'expect_note') if t.get(k) not in (None, '', [])}
        if t.get('cells') is not None:
            o['cells'] = t['cells']
        a = AR.arena_of(db, t, aix)
        if a:
            o['arena'] = a['id']
        if appr.get(t['id']):
            o['appr'] = appr[t['id']]
        o['cq'] = find(t.get('comparator'))
        if not t.get('readout') and studies.get(t.get('study'), {}).get('date'):
            o['approx'] = studies[t['study']]['date']        # 没有公布日期：用研究记录的日期，页面上标“约”
        trials.append(o)
        dr_ids |= {t['drug'], *(t.get('partners') or []), *o['cq']}
    regimens = {r['id']: {k: r.get(k) for k in ('name', 'drugs', 'backbone', 'note', 'cls') if r.get(k)} for r in db.recs.get('regimen', [])}
    for r in regimens.values():
        dr_ids |= set(r.get('drugs') or [])
    for lst in loose.values():
        for x in lst:
            dr_ids |= {x['drug'], *x['partners']}
    arenas = sorted(({k: a.get(k) for k in ('id', 'name', 'en', 'dis', 'sub', 'setting', 'axes', 'note', 'order') if a.get(k) not in (None, '')}
                     for a in db.recs.get('arena', [])), key=lambda a: (a.get('order') or 99, a['id']))
    for a in arenas:
        a['loose'] = loose.get(a['id'], [])
    drugs, co_ids = {}, set()
    for r in db.recs['drug']:
        if r['id'] in dr_ids:
            drugs[r['id']] = {'name': r.get('name'), 'en': r.get('en'), 'phase': r.get('phase'), 'mod': r.get('mod'), 'cos': r.get('cos') or []}
            co_ids |= {x.get('c') for x in r.get('cos') or []}
    cos = {c['id']: {'name': c.get('name'), 'en': c.get('en'), 'region': c.get('region')} for c in db.recs['company'] if c['id'] in co_ids}
    dis = {r['id']: {'name': r.get('name'), 'en': r.get('en'), 'area': r.get('area'), 'deep': kind == 'disease'}
           for kind in ('disease', 'catalog') for r in db.recs[kind]}
    subs = {s['key']: {'name': s.get('name'), 'dis': s.get('dis')} for s in db.recs['subtype']}
    t = db.taxonomy
    return dict(meta=db.meta, built=datetime.date.today().isoformat(), pages=pages,
                tax=dict(settings=t['settings'], endpoints=t['endpoints'], trialstatus=t['trialstatus'], trialphase=t['trialphase'], areas=t['areas'], conf=t['conf'],
                         mods=t['mods'], regstatus=t['regstatus'], regions=TRIAL_REGIONS, rxcls=RX_CLASSES),
                trials=trials, drugs=drugs, cos=cos, dis=dis, subs=subs, arenas=arenas, regimens=regimens)


def clinical_page(db, data_json, libs, skeleton):
    web = os.path.join(db.root, 'web', 'clinical')
    rd = lambda f: open(os.path.join(web, f), encoding='utf-8').read()
    css, body, js = rd('style.css'), rd('body.html'), rd('app.js')
    data_json = data_json.replace('</', '<\\/')
    tail = f'<script id="CLN" type="application/json">{data_json}</script>\n{libs}\n<script>\n{js}\n</script>\n'
    if not skeleton:
        return f'<title>{CL_TITLE}</title>\n<meta name="claude:viewport-fit-sides" content="cover">\n{FONTS}\n<style>\n{css}\n</style>\n{body}\n' + tail
    return ('<!doctype html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n'
            f'<title>{CL_TITLE}</title>\n<meta name="description" content="{CL_TITLE}：同一群病人上的试验，谁、何时、在哪群人身上碰面，证据按可比程度分级">\n{FONTS}\n'
            f'<style>[hidden]{{display:none!important}}\n{css}\n</style>\n</head>\n<body>\n{body}\n{tail}</body>\n</html>\n')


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
      这时每个实体面板多一个“在整个项目里看”按钮，临床竞争页的试验卡片也能跳到药物的全景。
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
    hub = (extra.get('links') or {}).get('hub') or {}
    data = json.dumps(payload(db, res, issues, dict(extra, pages={'pyramid': 'index.html', 'clinical': 'clinical.html'})), ensure_ascii=False, separators=(',', ':'))
    out_dir = out_dir or os.path.join(db.root, 'dist')
    os.makedirs(out_dir, exist_ok=True)
    def cl(pages):
        return json.dumps(clinical_payload(db, pages), ensure_ascii=False, separators=(',', ':'))
    if variant == 'site':
        html = page(db, data, CDN, skeleton=True)
        cpages = {'pyramid': 'index.html', 'clinical': 'clinical.html', 'home': home}
        if hub.get('base'):
            cpages.update(hub=hub['base'], hubR=hub.get('r') or {})
        chtml = clinical_page(db, cl(cpages), '', skeleton=True)   # 临床页不用三维库
        for name, h in (('index.html', html), ('clinical.html', chtml)):
            with open(os.path.join(out_dir, name), 'w', encoding='utf-8') as f:
                f.write(h)
        if not quiet:
            print(f'构建完成 → {out_dir}/index.html  {len(html.encode()) / 1e6:.2f} MB · clinical.html {len(chtml.encode()) / 1e6:.2f} MB')
        return res, issues
    vend = os.path.join(db.root, 'vendor')
    local = ''.join(f'<script>\n{open(os.path.join(vend, f), encoding="utf-8").read()}\n</script>' for f in ('three.r128.min.js', 'OrbitControls.r128.js'))
    # 页面之间的链接：离线文件互相指向文件名；在线页面发布时 index.html + clinical.html 两个文件
    off = {'pyramid': 'disease_pyramid.html', 'clinical': 'clinical.html'}
    onl = {'pyramid': 'index.html', 'clinical': 'clinical.html'}
    onl_cl = dict(onl, sandbox=True)      # 在线页面在沙盒框里：不能打印，页面会收起“打印”按钮
    data_off = json.dumps(payload(db, res, issues, dict(extra, pages=off)), ensure_ascii=False, separators=(',', ':'))
    data_onl = json.dumps(payload(db, res, issues, dict(extra, pages=onl)), ensure_ascii=False, separators=(',', ':'))
    files = {
        'disease_pyramid.html': page(db, data_off, local, skeleton=True),          # 离线可用：双击打开
        'clinical.html': clinical_page(db, cl(off), '', skeleton=True),             # 离线临床竞争页（和上面放在同一个文件夹；地形是 SVG，不用三维库）
        'disease_pyramid_artifact.html': page(db, data_onl, CDN, skeleton=False),  # 发布为在线页面用（三维库走 CDN），发布名 index.html
        'clinical_artifact.html': clinical_page(db, cl(onl_cl), '', skeleton=True),   # 发布名 clinical.html（完整 HTML 文档）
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
