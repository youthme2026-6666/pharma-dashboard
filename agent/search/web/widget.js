/* 检索入口：网站每个页面右下角一个「检索」按钮，Ctrl/⌘+K 也能打开。
   打开后输入任何叫法（中文名、英文名、品牌、代号、公司简称或股票代码），列出认到的对象；回车去「问一个问题」页。
   样式放在 Shadow DOM 里，不影响、也不受所在页面的样式影响；按键不会传给所在页面。
   名录（names.json）第一次打开时才读。key() 和 agent/search/names.py 的规则一致（样例见 agent/search/cases.json）。 */
(function () {
  'use strict';
  if (window.__ycSearchWidget) return;
  window.__ycSearchWidget = true;
  var me = document.currentScript || document.querySelector('script[data-yc-search]');
  var BASE = me ? me.src.replace(/widget\.js(\?.*)?$/, '') : 'search/';

  /* key-start */
var GREEK = { 'α': 'alpha', 'β': 'beta', 'γ': 'gamma', 'δ': 'delta', 'ε': 'epsilon', 'κ': 'kappa', 'λ': 'lambda', 'μ': 'mu', 'ω': 'omega' };
  var PUNCT = /[\s\-‐-―_.,·・/\\()（）\[\]【】'’‘"“”:：;；+®™©*、，。]+/g;
  function key(s) {
    var t = String(s == null ? '' : s).normalize('NFKC').toLowerCase();
    for (var g in GREEK) t = t.split(g).join(GREEK[g]);
    return t.replace(PUNCT, '').replace(/([a-z])tm$/, '$1');
  }
/* key-end */
  var CJK = /[㐀-鿿]/;
  var KIND = { drug: '药', asset: '在研资产', co: '公司', dis: '疾病', tgt: '靶点', cls: '一类药', mod: '形态', trial: '试验' };
  var TYPE = { name_zh: '中文名', name_en: '英文名', inn: '通用名', brand: '品牌名', code: '研发代号', ticker: '股票代码', symbol: '基因符号', abbr: '简称', short: '简称', nick: '俗称', legacy: '旧名', alias: '别名', nct: '登记号', part: '名字的一部分' };
  var TRANK = { name_zh: 0, name_en: 0, inn: 0, symbol: 0, brand: 1, code: 1, ticker: 1, nct: 1, abbr: 2, short: 2, nick: 2, legacy: 3, alias: 3, part: 4 };
  var KRANK = { drug: 0, cls: 1, tgt: 2, dis: 3, co: 4, mod: 5, asset: 6, trial: 7 };
  var PHN = { approved: '已上市', filed: '已申报', p3: 'III 期', p2: 'II 期', p1: 'I 期', preclin: '临床前' };
  // 方面词（和检索页一致）：联想时跳过，回车后由问题页解析
  var FACET = '概览 全部 情况 销售 销售额 销量 收入 营收 卖得 卖了 放量 进展 管线 研发 临床 阶段 获批 上市 适应症 适应证 读出 催化剂 日程 揭晓 什么时候 下一步 结果 数据 疗效 成绩 终点 交易 授权 合作 叫什么 别名 名字 代号 sales revenue pipeline progress approval catalyst catalysts readout pdufa result results efficacy deal deals license overview'.split(' ');
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };

  var N = null, E = {}, ROWS = [], loading = null;
  function R(id) { var n = 0; while (N.redirect[id] && n++ < 20) id = N.redirect[id]; return id; }
  function load() {
    if (loading) return loading;
    loading = fetch(BASE + 'names.json').then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }).then(function (d) {
      N = d;
      d.ents.forEach(function (e) { e.k = e.i.split(':')[0]; E[e.i] = e; e.a.forEach(function (a) { var k = key(a[0]); if (k) ROWS.push([k, e.i, a[0], a[1], a[2] ? 1 : 0]); }); });
    });
    return loading;
  }
  function suggest(q, limit) {
    var qk = key(q); if (!qk) return [];
    var best = {}, short = qk.length < (CJK.test(q) ? 2 : 3);
    function put(row, tier, how) {
      var id = R(row[1]); if (!E[id]) return;
      var s = [tier, TRANK[row[3]] == null ? 3 : TRANK[row[3]], row[0].length], o = best[id];
      if (!o || s[0] < o.s[0] || (s[0] === o.s[0] && (s[1] < o.s[1] || (s[1] === o.s[1] && s[2] < o.s[2])))) best[id] = { id: id, text: row[2], typ: row[3], pending: row[4], how: how, s: s };
    }
    for (var i = 0; i < ROWS.length; i++) {
      var row = ROWS[i];
      if (row[0] === qk) put(row, 0, '完全一致');
      else if (!short && row[0].indexOf(qk) === 0) put(row, 1, '开头一致');
      else if (!short && row[0].indexOf(qk) > 0) put(row, 2, '包含');
    }
    var out = Object.keys(best).map(function (k) { return best[k]; });
    if (!out.length && !short && !CJK.test(q) && qk.length >= 5) {
      var lim = qk.length < 9 ? 1 : 2;
      for (var j = 0; j < ROWS.length; j++) if (Math.abs(ROWS[j][0].length - qk.length) <= lim && edit(qk, ROWS[j][0], lim) <= lim) put(ROWS[j], 3, '拼写相近');
      out = Object.keys(best).map(function (k) { return best[k]; });
    }
    out.sort(function (a, b) { return a.s[0] - b.s[0] || KRANK[E[a.id].k] - KRANK[E[b.id].k] || a.s[1] - b.s[1] || a.s[2] - b.s[2]; });
    return out.slice(0, limit || 8);
  }
  function edit(a, b, lim) {
    if (Math.abs(a.length - b.length) > lim) return lim + 1;
    var prev = [], prev2 = null, i, j;
    for (j = 0; j <= b.length; j++) prev.push(j);
    for (i = 1; i <= a.length; i++) {
      var cur = [i], best = i;
      for (j = 1; j <= b.length; j++) {
        cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
        if (prev2 && i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) cur[j] = Math.min(cur[j], prev2[j - 2] + 1);
        best = Math.min(best, cur[j]);
      }
      if (best > lim) return lim + 1;
      prev2 = prev; prev = cur;
    }
    return prev[b.length];
  }
  // 各模块里的位置（相对检索页）
  function links(e) {
    var L = e.L || {}, out = [], id = e.i.split(':').slice(1).join(':');
    if (L.dash) out.push(['财务看板', BASE + '../c/' + L.dash + '/']);
    if (L.hub) out.push(['全景', BASE + '../hub/#' + L.hub]);
    if (L.pyr) { var p = { drug: 'r-', co: 'c-', dis: id.indexOf(':') > 0 ? 's-' : 'd-', tgt: 'g-' }[e.k]; if (p) out.push(['疾病金字塔', BASE + '../pyramid/#' + p + String(L.pyr).replace(/:/g, '~')]); }
    if (L.cat && e.k === 'co') out.push(['催化剂', BASE + '../catalyst/#companies/c-' + String(L.cat).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')]);
    return out;
  }
  function askUrl(q) { return BASE + 'index.html?q=' + encodeURIComponent(q); }

  // ---------------- 界面 ----------------
  var host = document.createElement('div');
  host.setAttribute('data-yc-search-host', '');
  var root = host.attachShadow ? host.attachShadow({ mode: 'open' }) : host;
  root.innerHTML = '<style>' +
    ':host{all:initial}' +
    '*{box-sizing:border-box;font-family:ui-sans-serif,system-ui,-apple-system,"Segoe UI","PingFang SC","Hiragino Sans GB","Microsoft YaHei","Noto Sans CJK SC",sans-serif}' +
    '.w{--fg:#0b0b0b;--sec:#52514e;--mu:#898781;--bg:#fff;--soft:rgba(11,11,11,.04);--ln:rgba(11,11,11,.12);--ac:#2a78d6;--warn:#8a5a00}' +
    '@media (prefers-color-scheme:dark){.w{--fg:#f0efec;--sec:#c3c2b7;--mu:#8f8d86;--bg:#1d1d1b;--soft:rgba(255,255,255,.06);--ln:rgba(255,255,255,.14);--warn:#e3b45a}}' +
    '.fab{position:fixed;right:16px;bottom:16px;z-index:2147483000;display:flex;align-items:center;gap:6px;height:40px;padding:0 14px;border-radius:999px;border:1px solid var(--ln);background:var(--bg);color:var(--fg);font-size:13px;cursor:pointer;box-shadow:0 4px 16px rgba(0,0,0,.14)}' +
    '.fab:hover{border-color:var(--sec)}.fab:focus-visible,.x:focus-visible,input:focus-visible{outline:2px solid var(--ac);outline-offset:2px}' +
    '.fab kbd{font:11px ui-monospace,monospace;color:var(--mu);border:1px solid var(--ln);border-radius:4px;padding:0 4px}' +
    '.bd{position:fixed;inset:0;z-index:2147483001;background:rgba(0,0,0,.32);display:flex;justify-content:center;align-items:flex-start;padding:10vh 12px 12px}' +
    '.pn{width:min(680px,100%);max-height:78vh;display:flex;flex-direction:column;background:var(--bg);color:var(--fg);border:1px solid var(--ln);border-radius:10px;box-shadow:0 16px 48px rgba(0,0,0,.28);overflow:hidden}' +
    '.top{display:flex;gap:8px;align-items:center;padding:10px 12px;border-bottom:1px solid var(--ln)}' +
    'input{flex:1;min-width:0;font-size:16px;border:0;background:transparent;color:var(--fg);padding:8px 4px;outline:none}' +
    '.x{width:36px;height:36px;border-radius:8px;border:0;background:transparent;color:var(--sec);font-size:20px;cursor:pointer}.x:hover{background:var(--soft);color:var(--fg)}' +
    '.ls{overflow:auto;padding:4px 0}' +
    '.it{display:grid;grid-template-columns:4.6rem 1fr auto;gap:10px;align-items:start;padding:9px 14px;cursor:pointer;text-decoration:none;color:inherit;border-left:3px solid transparent}' +
    '.it:hover,.it.on{background:var(--soft);border-left-color:var(--ac)}' +
    '.k{font-size:11px;color:var(--mu);padding-top:2px}.n{font-size:14px;font-weight:600}.en{font-size:12px;color:var(--mu);font-weight:400;margin-left:6px}' +
    '.via{font-size:11px;color:var(--sec);margin-top:2px}.pend{color:var(--warn)}' +
    '.mods{display:flex;flex-wrap:wrap;gap:4px 10px;margin-top:4px}.mods a{font-size:11px;color:var(--sec)}.mods a:hover{color:var(--fg)}' +
    '.ask{font-size:12px;color:var(--sec);white-space:nowrap;padding-top:2px}' +
    '.msg{padding:14px;font-size:12px;color:var(--sec);line-height:1.6}' +
    '.ft{display:flex;flex-wrap:wrap;justify-content:space-between;gap:6px;padding:8px 14px;border-top:1px solid var(--ln);font-size:11px;color:var(--mu)}.ft a{color:var(--sec)}' +
    '@media (max-width:600px){.fab span.t{display:none}.fab kbd{display:none}.fab{padding:0 12px}.bd{padding:0}.pn{max-height:100vh;height:100%;border-radius:0}}' +
    '@media print{.fab{display:none}}' +
    '</style><div class="w"><button class="fab" type="button" aria-label="检索（Ctrl+K）"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg><span class="t">检索</span><kbd>⌘K</kbd></button></div>';
  var W = root.querySelector('.w'), fab = root.querySelector('.fab');
  var bd = null, inp = null, ls = null, sel = -1, items = [], pushed = false, lastFocus = null;

  function open() {
    if (bd) return;
    lastFocus = document.activeElement;
    bd = document.createElement('div'); bd.className = 'bd';
    bd.innerHTML = '<div class="pn" role="dialog" aria-modal="true" aria-label="检索"><div class="top"><input type="text" enterkeyhint="search" autocomplete="off" placeholder="药名、代号、品牌、公司、疾病、靶点；也可以加「销售」「进展」「读出」" aria-label="检索"><button class="x" type="button" aria-label="关闭（Esc）">×</button></div><div class="ls" role="listbox"></div><div class="ft"><span>↑↓ 选择 · 回车打开 · Esc 关闭</span><a href="' + esc(BASE) + 'index.html">问一个问题 →</a></div></div>';
    W.appendChild(bd);
    inp = bd.querySelector('input'); ls = bd.querySelector('.ls');
    bd.addEventListener('mousedown', function (ev) { if (ev.target === bd) close(); });
    bd.querySelector('.x').addEventListener('click', close);
    inp.addEventListener('input', function () { sel = -1; draw(); });
    bd.addEventListener('keydown', onKey);
    try { history.pushState({ ycSearch: 1 }, '', location.href); pushed = true; } catch (err) { pushed = false; }
    inp.focus();
    ls.innerHTML = '<div class="msg">正在读取名录…</div>';
    load().then(draw, function (err) { ls.innerHTML = '<div class="msg">名录读取失败：' + esc(err.message) + '。可以直接去 <a href="' + esc(BASE) + 'index.html">检索页</a>。</div>'; });
  }
  function close(fromPop) {
    if (!bd) return;
    W.removeChild(bd); bd = null; inp = null; ls = null; items = [];
    if (pushed && fromPop !== true) { pushed = false; try { history.back(); } catch (err) { } } else pushed = false;
    if (lastFocus && lastFocus.focus) try { lastFocus.focus(); } catch (err) { }
  }
  addEventListener('popstate', function () { if (bd) { pushed = false; close(true); } });
  function onKey(ev) {
    ev.stopPropagation();
    if (ev.key === 'Escape') { ev.preventDefault(); close(); return; }
    if (ev.key === 'ArrowDown' && items.length) { ev.preventDefault(); sel = (sel + 1) % items.length; mark(); return; }
    if (ev.key === 'ArrowUp' && items.length) { ev.preventDefault(); sel = (sel - 1 + items.length) % items.length; mark(); return; }
    if (ev.key === 'Enter') { ev.preventDefault(); var q = inp.value.trim(); if (!q) return; go(sel >= 0 && items[sel] ? items[sel] : askUrl(q)); }
    if ((ev.key === 'k' || ev.key === 'K') && (ev.metaKey || ev.ctrlKey)) { ev.preventDefault(); close(); }
  }
  function go(url) { pushed = false; location.href = url; }
  function mark() { var a = ls.querySelectorAll('.it'); for (var i = 0; i < a.length; i++) a[i].classList.toggle('on', i === sel); if (a[sel]) a[sel].scrollIntoView({ block: 'nearest' }); }
  function draw() {
    if (!ls || !N) return;
    var q = inp.value.trim();
    if (!q) { items = []; ls.innerHTML = '<div class="msg">一个框认所有叫法：替尔泊肽 · tirzepatide · Mounjaro · LY3298176 · K药 · 康方 · 9926 · 非小细胞肺癌 · GLP-1。<br>加上「销售」「进展」「读出」「结果」，回车去问题页看一组药的一个方面，例如「GLP-1 销售」「ADC 乳腺癌 进展」。</div>'; return; }
    var toks = q.split(/\s+/).filter(function (t) { return FACET.indexOf(t.toLowerCase()) < 0; });
    var last = toks.pop() || '', sg = last ? suggest(last, 8) : [], html = '';
    items = [];
    html += '<a class="it" href="' + esc(askUrl(q)) + '"><span class="k">问</span><span><span class="n">' + esc(q) + '</span><div class="via">在问题页拆成「对象 × 方面」，拼出销售、进展、读出、结果</div></span><span class="ask">回车 ↵</span></a>';
    items.push(askUrl(q));
    sg.forEach(function (x) {
      var e = E[x.id], url = askUrl(e.n), mods = links(e);
      var via = key(x.text) !== key(e.n) ? '“' + esc(x.text) + '”是' + (TYPE[x.typ] || '别名') + (x.pending ? '<span class="pend">（待核）</span>' : '') + (x.how !== '完全一致' ? ' · ' + x.how : '') : (x.how !== '完全一致' ? x.how : '');
      html += '<a class="it" href="' + esc(url) + '"><span class="k">' + (KIND[e.k] || e.k) + '</span><span><span class="n">' + esc(e.n) + (e.en && e.en !== e.n ? '<span class="en">' + esc(e.en) + '</span>' : '') + '</span>' +
        (via ? '<div class="via">' + via + '</div>' : '') + (e.ph ? '<div class="via">' + (PHN[e.ph] || e.ph) + '</div>' : '') +
        (mods.length ? '<div class="mods">' + mods.map(function (m) { return '<a href="' + esc(m[1]) + '">' + esc(m[0]) + ' ↗</a>'; }).join('') + '</div>' : '') + '</span><span class="ask"></span></a>';
      items.push(url);
    });
    if (!sg.length && last) html += '<div class="msg">名录里还没有「' + esc(last) + '」这个叫法。回车也可以去问题页试试。</div>';
    ls.innerHTML = html;
    var a = ls.querySelectorAll('.mods a');
    for (var i = 0; i < a.length; i++) a[i].addEventListener('click', function (ev) { ev.stopPropagation(); pushed = false; });
  }
  fab.addEventListener('click', open);
  document.addEventListener('keydown', function (ev) {
    if ((ev.key === 'k' || ev.key === 'K') && (ev.metaKey || ev.ctrlKey) && !ev.altKey) { ev.preventDefault(); if (bd) close(); else open(); }
  });
  function mount() { if (!host.isConnected) document.body.appendChild(host); }
  if (document.body) mount(); else document.addEventListener('DOMContentLoaded', mount);
  if (navigator.platform && !/Mac|iPhone|iPad/.test(navigator.platform)) { var kb = root.querySelector('.fab kbd'); if (kb) kb.textContent = 'Ctrl K'; }
})();
