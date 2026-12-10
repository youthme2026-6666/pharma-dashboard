# 导航走查：点遍顶栏、事件、结果页、日历面板、公司页、筛选，检查每一步都能回去、没有报错。
# 用法：在包根目录 python3 cat.py build 之后，python3 tests/walk_nav.py（需要 playwright + chromium）
import asyncio, sys, os
from playwright.async_api import async_playwright

ARG = sys.argv[1] if len(sys.argv) > 1 else 'dist/catalysts.html'
URL = ARG if ARG.startswith('http') else 'file://' + os.path.abspath(ARG)
problems = []

def check(cond, msg):
    if not cond: problems.append(msg)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={'width': 1440, 'height': 950})
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        await pg.goto(URL); await pg.wait_for_timeout(500)
        nav = lambda v: pg.click(f'.nav button[data-view="{v}"]')
        hidden = lambda sel: pg.evaluate(f"(() => {{ const n = document.querySelector('{sel}'); return !n || n.hidden || getComputedStyle(n).display === 'none'; }})()")
        # 1. 顶栏五个页面来回切，后退能回到上一个页面
        for v in ['cal', 'res', 'co', 'about', 'six']:
            await nav(v); await pg.wait_for_timeout(120)
            check(not await hidden(f'#{v}v'), f'页面 {v} 没显示')
            check(await pg.evaluate(f"document.querySelector('.nav button[data-view=\"{v}\"]').getAttribute('aria-pressed')") == 'true', f'顶栏没高亮 {v}')
        await pg.go_back(); await pg.wait_for_timeout(150)
        check(not await hidden('#aboutv'), '浏览器后退没有回到上一个页面（说明）')
        await nav('six'); await pg.wait_for_timeout(150)
        # 2. 时间带：药多时按病种收起，先点开第一组（也检查分组能展开）；点一行 → 右侧面板出现 → × 关掉；Esc 也能关
        if not await pg.query_selector('#sixtl .drow'):
            await pg.click('#sixtl .grow'); await pg.wait_for_timeout(150)
            check(await pg.query_selector('#sixtl .drow') is not None, '时间带的分组点了展不开')
        await pg.click('#sixtl .drow'); await pg.wait_for_timeout(120)
        check(not await hidden('#card'), '点一行后右侧面板没出现')
        await pg.click('#card .vz > .x'); await pg.wait_for_timeout(120)
        check(await hidden('#card'), '右侧面板 × 关不掉')
        await pg.click('#sixtl .drow'); await pg.wait_for_timeout(120)
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(120)
        check(await hidden('#card'), 'Esc 关不掉右侧面板')
        # 3. 结果页：从“结果”列表打开 → × 关；再打开 → 浏览器后退关；再打开 → Esc 关
        await nav('res'); await pg.wait_for_timeout(150)
        n = await pg.evaluate("document.querySelectorAll('#resv .rli').length")
        check(n > 10, f'结果列表只有 {n} 行')
        for how in ['x', 'back', 'esc']:
            await pg.click('#resv .rli'); await pg.wait_for_timeout(150)
            check(not await hidden('#rp'), '结果页没打开')
            if how == 'x': await pg.click('#rp .rpb > .x')
            elif how == 'back': await pg.go_back()
            else: await pg.keyboard.press('Escape')
            await pg.wait_for_timeout(200)
            check(await hidden('#rp'), f'结果页用 {how} 关不掉')
            check(not await hidden('#resv'), f'用 {how} 关掉结果页后没回到结果列表')
        # 4. 结果页里点“历次读出” → 回到时间带并打开那个事件，结果页已关
        await pg.click('#resv .rli'); await pg.wait_for_timeout(150)
        await pg.evaluate("document.querySelectorAll('#rp details').forEach(d => d.open = true)")
        hb = await pg.query_selector('#rp .hb')
        if hb:
            await hb.click(); await pg.wait_for_timeout(300)
            check(await hidden('#rp'), '点历次读出后结果页没关')
            check(not await hidden('#sixv'), '点历次读出后没回到时间带')
            check(not await hidden('#card'), '点历次读出后右侧面板没打开')
        # 5. 时间带面板里的按钮：打开结果页 / 资料与来源 / 股票代码筛选
        await nav('six'); await pg.wait_for_timeout(150)
        await pg.evaluate("window.__cat.select('t.keynote_d46_evoke_03.readout')"); await pg.wait_for_timeout(200)
        btn = await pg.query_selector('#card .openr')
        if btn:
            await btn.click(); await pg.wait_for_timeout(200)
            check(not await hidden('#rp'), '面板里“打开结果页”没打开')
            await pg.keyboard.press('Escape'); await pg.wait_for_timeout(200)
            check(await hidden('#rp'), '从面板打开的结果页 Esc 关不掉')
            check(not await hidden('#card'), '关掉结果页后右侧面板丢了')
        await pg.evaluate("document.querySelector('#card details.full').open = true"); await pg.wait_for_timeout(100)
        tk = await pg.query_selector('#card .tkc')
        if tk:
            await tk.click(); await pg.wait_for_timeout(200)
            chip = await pg.query_selector('#sixbar .xt[aria-pressed=true]')
            check(chip is not None, '点股票代码后时间带没有“× 代码”可以清掉')
            if chip: await pg.click('#sixbar .xt[aria-pressed=true] >> text=×'); await pg.wait_for_timeout(150)
        # 6. 日历：点会议 / 某天 / 加日程表单，每个都能用 × 或 Esc 回到本月概要
        await nav('cal'); await pg.wait_for_timeout(200)
        for target in ['.cbar', '.cday']:
            if target == '.cday':
                ok = await pg.evaluate("(() => { const c = [...document.querySelectorAll('#calgrid .cday')].find(d => !d.querySelector('button')); if (!c) return false; c.click(); return true; })()")
                if not ok: continue
            else:
                el = await pg.query_selector('#calgrid ' + target)
                if not el: continue
                await el.click()
            await pg.wait_for_timeout(150)
            check(await pg.evaluate("!!document.querySelector('#card .calside > .x')"), f'日历点 {target} 后右侧没有 ×')
            await pg.keyboard.press('Escape'); await pg.wait_for_timeout(150)
            check(await pg.evaluate("!document.querySelector('#card .calside > .x')"), f'日历 {target} 面板 Esc 回不到本月概要')
        await pg.click('#calbar .addme'); await pg.wait_for_timeout(150)
        await pg.click('#card .calside > .x'); await pg.wait_for_timeout(150)
        check(await pg.evaluate("!document.querySelector('#card .fld')"), '加日程表单 × 关不掉')
        # 6b. 公司页：点一行 → 右侧面板 → × 关；再点 → Esc 关；地址带 /c-代码，直接打开也能用；面板里的揭晓能回到时间带
        await nav('co'); await pg.wait_for_timeout(250)
        n = await pg.evaluate("document.querySelectorAll('#cov button.cotr').length")
        check(n >= 20, f'公司页只有 {n} 行')
        check(await pg.evaluate("!!document.querySelector('#cov svg.cochart .corow')"), '公司页没有“跑道 vs 揭晓”图')
        for how in ['x', 'esc', 'nav']:
            await pg.click('#cov button.cotr'); await pg.wait_for_timeout(200)
            check(not await hidden('#card') and await pg.evaluate("!!document.querySelector('#card .copanel')"), '公司页点一行后右侧面板没出现')
            check('/c-' in pg.url, '公司页选中后地址里没有 /c-代码')
            if how == 'x': await pg.click('#card .vz > .x')
            elif how == 'esc': await pg.keyboard.press('Escape')
            else: await nav('co')
            await pg.wait_for_timeout(200)
            check(await hidden('#card'), f'公司面板用 {how} 关不掉')
        await pg.click('#cov svg.cochart .corow'); await pg.wait_for_timeout(200)
        check(await pg.evaluate("!!document.querySelector('#card .copanel')"), '点图里的一行没打开公司面板')
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(150)
        await pg.goto(URL + '#companies/c-smmt'); await pg.wait_for_timeout(350)
        check(not await hidden('#cov') and await pg.evaluate("!!document.querySelector('#card .copanel')"), '直接打开 #companies/c-smmt 失败')
        crow = await pg.query_selector('#card .copanel .crow')
        if crow:
            await crow.click(); await pg.wait_for_timeout(250)
            check(not await hidden('#sixv') and not await hidden('#card'), '公司面板里点揭晓没回到时间带并打开它')
            await pg.go_back(); await pg.wait_for_timeout(250)
            check(not await hidden('#cov'), '从公司面板跳到时间带后，后退回不到公司页')
        # 事件面板里“直接相关公司的钱” → 公司页
        await nav('six'); await pg.wait_for_timeout(150)
        ok = await pg.evaluate("(() => { const e = window.__cat.firstFunded && window.__cat.firstFunded(); if (!e) return false; window.__cat.select(e); return true; })()")
        if ok:
            await pg.wait_for_timeout(200)
            await pg.evaluate("document.querySelectorAll('#card details').forEach(d => d.open = true)"); await pg.wait_for_timeout(100)
            fl = await pg.query_selector('#card .cofl')
            check(fl is not None, '事件面板里没有“直接相关公司的钱”')
            if fl:
                await fl.click(); await pg.wait_for_timeout(250)
                check(not await hidden('#cov') and await pg.evaluate("!!document.querySelector('#card .copanel')"), '从事件面板点公司没打开公司页')
                await pg.go_back(); await pg.wait_for_timeout(250)
                check(not await hidden('#sixv'), '从事件面板到公司页后，后退回不到时间带')
        # 7. 旧地址：#chat #panorama #space #focus #note #list #timeline #agenda 都回到时间带
        for h in ['chat', 'panorama', 'space', 'focus', 'note', 'list', 'timeline', 'agenda']:
            await pg.goto(URL + '#' + h); await pg.wait_for_timeout(250)
            check(not await hidden('#sixv'), f'旧地址 #{h} 没回到时间带')
        # 8. 直接打开结果页地址，× 后留在页面里（不会跳出）
        await pg.goto(URL + '#r-keynote_189'); await pg.wait_for_timeout(300)
        check(not await hidden('#rp'), '直接打开结果页地址失败')
        await pg.click('#rp .rpb > .x'); await pg.wait_for_timeout(200)
        check(await hidden('#rp') and pg.url.startswith(URL.split('#')[0]), '直接打开的结果页关掉后跳出了页面')
        # 9. 页面里不该再有旧视图的痕迹
        left = await pg.evaluate("['#spv','#mxv','#mapv','#thv','#ntv','#clv','#tl','#ag','#pool','.mmenu','.mask'].filter(s => document.querySelector(s))")
        check(not left, '还有旧视图元素：' + ', '.join(left))
        check(not errs, '页面报错：' + ' | '.join(errs[:5]))
        await b.close()

asyncio.run(main())
if problems:
    print('走查发现 %d 个问题：' % len(problems)); [print(' -', x) for x in problems]; sys.exit(1)
print('走查通过：五个页面、右侧面板、结果页、日历面板、公司页、旧地址都能回去，没有报错。')
