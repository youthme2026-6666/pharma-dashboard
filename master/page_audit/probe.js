/* 逐页检查用：页面画完后，按块取出看得见的文字（隐藏下拉框和图形），写进 <script id="__audit">。
   只在检查时由 master/page_audit/render.py 注入，上线的页面里没有这段。 */
(function () {
  function T(s) { return (s || '').replace(/[ \t]+/g, ' ').replace(/\n\s*\n+/g, '\n').trim(); }
  function run() {
    var o = { blocks: [] };
    var meta = document.querySelector('meta[name="ly-conditions"]');
    o.conds = meta ? meta.content.split(' ') : null;
    // 产品板块里画出来的名字（热力图、版图的 data-product），连同页面数据里这个名字的类型
    var drawn = {};
    document.querySelectorAll('#sec-products [data-product]').forEach(function (e) {
      if (e.checkVisibility && !e.checkVisibility()) return;
      drawn[e.getAttribute('data-product')] = true;
    });
    var data = window.__DASH_DATA__ || {}, kinds = {};
    ((data.product_revenue) || []).forEach(function (r) {
      if (!drawn[r.product]) return;
      (kinds[r.product] = kinds[r.product] || {})[r.kind || 'product'] = true;
    });
    o.products = Object.keys(drawn).map(function (n) { return { name: n, kinds: Object.keys(kinds[n] || {}) }; });
    // 看得见、但里面什么都没画的图框（股价走势、图表区）：要在隐藏图形之前取
    o.emptyCharts = Array.prototype.map.call(document.querySelectorAll('main .ly-chart'), function (e) {
      if (!e.checkVisibility || !e.checkVisibility({ visibilityProperty: true })) return null;
      if (e.querySelector('svg, canvas, table, img, [data-product]') || T(e.innerText)) return null;
      var card = e.closest('[id]');
      return (card ? card.id : '?') + ':' + (e.getAttribute('data-draw') || e.className);
    }).filter(Boolean);
    var mk = document.getElementById('market');
    o.priceChart = mk && mk.checkVisibility && mk.checkVisibility() ? !!mk.querySelector('[data-draw="pxchart"] svg') : null;
    var st = document.createElement('style'); st.textContent = 'select, option, svg { display: none !important; }'; document.head.appendChild(st);
    var eb = document.getElementById('dash-errors'); o.err = eb && !eb.hidden ? T(eb.textContent) : null;
    o.jsErrors = window.__auditErrors || [];       // render.py 在 <head> 开头注入的监听收到的脚本错误
    o.nav = Array.prototype.map.call(document.querySelectorAll('.ly-module-nav button'), function (b) { return T(b.innerText); });
    document.querySelectorAll('main > header, main section[id]:not(.ly-section), main article.ly-card[id]').forEach(function (b) {
      o.blocks.push({ id: b.id, text: T(b.innerText) });
    });
    o.sections = Array.prototype.map.call(document.querySelectorAll('main section.ly-section'), function (x) {
      var t = x.querySelector('.ly-section-title');
      return { id: x.id, shown: x.checkVisibility ? x.checkVisibility() : true, title: t ? T(t.textContent) : null, titleShown: t ? t.checkVisibility() : false,
               cards: Array.prototype.map.call(x.querySelectorAll('article.ly-card[id]'), function (a) { return a.id; }) };
    });
    var pb = document.getElementById('periodbar'); o.periodbar = pb ? { pos: getComputedStyle(pb).position, text: T(pb.innerText) } : null;
    o.selects = Array.prototype.map.call(document.querySelectorAll('main select'), function (x) { var c = x.closest('[id]'); return (c ? c.id : '?') + ':' + (x.getAttribute('aria-label') || x.id || x.dataset.draw || ''); });
    o.kpis = Array.prototype.map.call(document.querySelectorAll('#kpis .ly-kpi'), function (e) { return T(e.innerText); });
    // 看得见、但只写了“—”的数字位（哪张卡、哪个 data-draw）
    o.dash = Array.prototype.map.call(document.querySelectorAll('[data-draw]'), function (e) {
      if (!e.checkVisibility || !e.checkVisibility({ visibilityProperty: true })) return null;
      var t = T(e.innerText); var card = e.closest('[id]');
      return (t === '—' || t === '— 倍' || t === '—%') ? (card ? card.id : '?') + ':' + e.getAttribute('data-draw') + (e.dataset.k ? '.' + e.dataset.k : '') : null;
    }).filter(Boolean);
    var s = document.createElement('script'); s.type = 'application/json'; s.id = '__audit'; s.textContent = JSON.stringify(o); document.body.appendChild(s);
  }
  if (document.readyState === 'complete') setTimeout(run, 3000); else window.addEventListener('load', function () { setTimeout(run, 3000); });
})();
