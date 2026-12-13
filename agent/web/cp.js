/* 横向比较表（第 2 阶段）：所有有数据的公司按报告期末日期对齐，比较利润率、增速、资产负债。
   页面里嵌着各公司的统一格式数据（#cp-data）；全部数字由这里算出。静态文字在 HTML 里，脚本只往 data-draw 元素里写内容。
   不同币种不换算：营收只看本币，不按营收排序；比较只用比率。 */
(function () {
  'use strict';
  var D = JSON.parse(document.getElementById('cp-data').textContent);
  var T = D.terms || {};
  var DAY = 86400000;
  function draw(k) { return document.querySelector('[data-draw="' + k + '"]'); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function zh(k) { return (T[k] && T[k].zh) || k; }
  function en(k) { return (T[k] && T[k].en) || ''; }
  function lab(k) { return esc(zh(k)) + (en(k) ? '<span class="co-en">' + esc(en(k)) + '</span>' : ''); }
  function num(v) { return v == null || v === '' || isNaN(+v) ? null : +v; }
  function div(a, b) { return a == null || b == null || b === 0 ? null : a / b; }
  function growth(a, b) { return a == null || b == null || b <= 0 ? null : a / b - 1; }
  var OP_MARGIN_CAP = 10;   // 营业利润率超过 ±1000% 写“不适用”（与首页 agent/core/site.py 的 OP_MARGIN_CAP 相同）
  function capped(v) { return v != null && Math.abs(v) > OP_MARGIN_CAP ? 'nm' : v; }
  function pct(v, s) { return v == null || !isFinite(v) ? '—' : (s && v > 0 ? '+' : '') + (v * 100).toFixed(1) + '%'; }
  function fmtYi(v) { return v == null ? '—' : (v / 100).toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 }); }
  function t(d) { return Date.parse(d + 'T00:00:00Z'); }
  function sum(rows, f) { var s = 0; for (var i = 0; i < rows.length; i++) { var v = num(rows[i][f]); if (v == null) return null; s += v; } return s; }

  var CO = D.companies;
  CO.forEach(function (c) {
    c.inc.sort(function (a, b) { return a.pe < b.pe ? -1 : a.pe > b.pe ? 1 : a.m - b.m; });
    c.bs.sort(function (a, b) { return a.pe < b.pe ? -1 : 1; });
  });
  var S = { pe: null, basis: 'period', cat: '', metric: 'op_margin', sort: 'op_margin', dir: -1 };

  /* 一家公司在期末 pe 附近（前后 46 天内，取最近的）的一期；同一期末有季度就不用半年、全年 */
  function pick(c, pe) {
    var best = null, bd = 1e9, T0 = t(pe);
    c.inc.forEach(function (r) { var d = Math.abs(t(r.pe) - T0) / DAY; if (d > 46) return;
      if (d < bd - 0.5 || (Math.abs(d - bd) <= 0.5 && r.m < best.m)) { best = r; bd = d; } });
    return best;
  }
  function priorOf(c, r) { return c.inc.filter(function (x) { return +x.fy === +r.fy - 1 && x.fp === r.fp; })[0] || null; }
  /* 截至 end 的近 12 个月：全年一行，或连续 4 个季度，或连续 2 个半年 */
  function ttm(c, end) {
    var fy = c.inc.filter(function (r) { return r.pe === end && r.m === 12; })[0];
    if (fy) return { rows: [fy], end: end };
    var tries = [[3, 4], [6, 2]];
    for (var k = 0; k < tries.length; k++) {
      var m = tries[k][0], n = tries[k][1];
      var rs = c.inc.filter(function (r) { return r.m === m && r.pe <= end; });
      rs = rs.slice(-n);
      if (rs.length === n && rs[n - 1].pe === end) {
        var span = (t(end) - t(rs[0].ps)) / DAY;
        var continuous = rs.slice(1).every(function (r, i) { return t(r.ps) - t(rs[i].pe) === DAY; });
        if (continuous && span > 355 && span < 375) return { rows: rs, end: end };
      }
    }
    return null;
  }
  function latestEnd(c, pe) {   // 期末 pe 之前（含 31 天内之后）最近的一个报告期末
    var lim = t(pe) + 31 * DAY, e = null;
    c.inc.forEach(function (r) { if (t(r.pe) <= lim && t(r.pe) >= t(pe) - 184 * DAY) e = r.pe; });
    return e;
  }
  function bsNear(c, pe) { var best = null, bd = 21; c.bs.forEach(function (b) { var d = Math.abs(t(b.pe) - t(pe)) / DAY; if (d < bd) { best = b; bd = d; } }); return best; }
  function agg(rows) {
    var o = { revenue: sum(rows, 'revenue'), gross_profit: sum(rows, 'gross_profit'), cost_of_sales: sum(rows, 'cost_of_sales'), rnd: sum(rows, 'rnd'), operating_income: sum(rows, 'operating_income'), net_income: sum(rows, 'net_income') };
    if (o.gross_profit == null && o.cost_of_sales != null && o.revenue != null) o.gross_profit = o.revenue - o.cost_of_sales;
    return o;
  }
  function measure(c) {
    var r, p, label, months, end, period;
    if (S.basis === 'ttm') {
      end = latestEnd(c, S.pe); if (!end) return null;
      var cur = ttm(c, end); if (!cur) return null;
      var py = new Date(t(end) - 365 * DAY).toISOString().slice(0, 10), pend = null;
      c.inc.forEach(function (x) { if (Math.abs(t(x.pe) - t(py)) / DAY <= 20) pend = x.pe; });
      var prev = pend ? ttm(c, pend) : null;
      r = agg(cur.rows); p = prev ? agg(prev.rows) : null; label = zh('ttm'); months = 12; period = pick(c, end);
    } else {
      var row = pick(c, S.pe); if (!row) return null;
      period = row; var pr = priorOf(c, row); r = agg([row]); p = pr ? agg([pr]) : null; end = row.pe;
      label = row.m === 12 ? String(row.fy) : row.fy + ' ' + row.fp; months = row.m;
    }
    var b = bsNear(c, end), cash = null;
    if (b) { cash = num(b.cash_and_sti); if (cash == null && num(b.cash) != null) cash = b.cash + (num(b.short_term_investments) || 0); }
    return { c: c, detail: period.fy + (period.fp === 'FY' ? '' : period.fp), end: end, label: label, months: months, revenue: r.revenue, yoy: growth(r.revenue, p && p.revenue),
      gross_margin_pct: div(r.gross_profit, r.revenue), rnd_ratio: div(r.rnd, r.revenue), op_margin: capped(div(r.operating_income, r.revenue)), net_margin: div(r.net_income, r.revenue),
      cash: cash, debt: b ? num(b.total_debt) : null, liab_ratio: b ? div(num(b.total_liabilities), num(b.total_assets)) : null };
  }

  /* ---------- 期末选项：季末日期，至少 3 家公司有数据 ---------- */
  function quarterEnds() {
    var cnt = {};
    CO.forEach(function (c) { var seen = {}; c.inc.forEach(function (r) { var d = new Date(t(r.pe) + 46 * DAY), mm = d.getUTCMonth(), y = d.getUTCFullYear();
      var qm = Math.floor(mm / 3) * 3, qe = new Date(Date.UTC(y, qm, 0)).toISOString().slice(0, 10);
      if (Math.abs(t(qe) - t(r.pe)) / DAY <= 46 && !seen[qe]) { seen[qe] = 1; cnt[qe] = (cnt[qe] || 0) + 1; } }); });
    return Object.keys(cnt).filter(function (k) { return cnt[k] >= 3; }).sort().reverse().map(function (k) { return { pe: k, n: cnt[k] }; });
  }
  var QE = quarterEnds();
  var need = Math.max(3, Math.ceil(CO.length * 0.5));
  S.pe = (QE.filter(function (q) { return q.n >= need; })[0] || QE[0] || { pe: '' }).pe;

  function renderControls() {
    var sel = draw('cp-pe');
    if (sel) sel.innerHTML = QE.map(function (q) { return '<option value="' + q.pe + '"' + (q.pe === S.pe ? ' selected' : '') + '>' + q.pe + ' · ' + q.n + '</option>'; }).join('');
    document.querySelectorAll('[data-basis]').forEach(function (b) { b.classList.toggle('on', b.dataset.basis === S.basis); });
    document.querySelectorAll('[data-cat]').forEach(function (b) { b.classList.toggle('on', b.dataset.cat === S.cat); });
    document.querySelectorAll('[data-metric]').forEach(function (b) { b.classList.toggle('on', b.dataset.metric === S.metric); });
  }

  var COLS = [
    { k: 'yoy', f: function (m) { return pct(m.yoy, true); }, cls: function (m) { return m.yoy == null ? '' : m.yoy >= 0 ? 'co-up' : 'co-down'; } },
    { k: 'gross_margin_pct', f: function (m) { return pct(m.gross_margin_pct); } },
    { k: 'rnd_ratio', f: function (m) { return pct(m.rnd_ratio); } },
    { k: 'op_margin', f: function (m) { return m.op_margin === 'nm' ? lab('not_meaningful') : pct(m.op_margin); } },
    { k: 'net_margin', f: function (m) { return pct(m.net_margin); } },
    { k: 'liab_ratio', f: function (m) { return pct(m.liab_ratio); } }
  ];
  function rows() {
    var out = [], miss = [];
    CO.forEach(function (c) { if (S.cat && c.cats.indexOf(S.cat) < 0) return; var m = measure(c); (m ? out : miss).push(m || c); });
    out.sort(function (a, b) { var x = a[S.sort], y = b[S.sort]; if (x === 'nm') x = null; if (y === 'nm') y = null; if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1; return (x - y) * S.dir; });
    return { out: out, miss: miss };
  }
  function renderTable(R) {
    var el = draw('cp-table'); if (!el) return;
    var head = '<tr><th>' + lab('company') + '</th><th>' + lab('fiscal_period') + '</th><th class="co-num">' + lab('revenue') + '</th>'
      + COLS.map(function (c) { return '<th class="co-num cp-sort' + (S.sort === c.k ? ' on' : '') + '" data-sort="' + c.k + '">' + lab(c.k) + (S.sort === c.k ? (S.dir < 0 ? ' ↓' : ' ↑') : '') + '</th>'; }).join('')
      + '<th class="co-num">' + lab('cash_and_sti') + '</th><th class="co-num">' + lab('total_debt') + '</th></tr>';
    var body = R.out.map(function (m) {
      var c = m.c, name = esc(c.zh) + (c.en !== c.zh ? '<span class="co-en">' + esc(c.en) + '</span>' : '');
      return '<tr><th>' + (c.href ? '<a href="' + esc(c.href + '#q=' + encodeURIComponent(m.detail)) + '">' + name + '</a>' : name) + '</th>'
        + '<td>' + esc(m.label) + '<span class="co-en">' + esc(m.end) + (m.months !== 3 && S.basis !== 'ttm' ? ' · ' + m.months + ' ' + esc(zh('months')) : '') + '</span></td>'
        + '<td class="co-num">' + fmtYi(m.revenue) + ' <small>' + esc(c.unit_yi) + '</small></td>'
        + COLS.map(function (col) { return '<td class="co-num ' + (col.cls ? col.cls(m) : '') + '">' + col.f(m) + '</td>'; }).join('')
        + '<td class="co-num">' + fmtYi(m.cash) + ' <small>' + esc(c.unit_yi) + '</small></td><td class="co-num">' + fmtYi(m.debt) + ' <small>' + esc(c.unit_yi) + '</small></td></tr>';
    }).join('');
    el.innerHTML = '<div class="co-scroll"><table class="co-stmt cp-table">' + head + body + '</table></div>';
    var ms = draw('cp-missing');
    if (ms) ms.innerHTML = R.miss.length ? R.miss.map(function (c) { return esc(c.zh); }).join('、') : '—';
    var cnt = draw('cp-count'); if (cnt) cnt.textContent = R.out.length;
  }
  function renderChart(R) {
    var el = draw('cp-chart'); if (!el) return;
    var k = S.metric, list = R.out.filter(function (m) { return m[k] != null && m[k] !== 'nm'; }).sort(function (a, b) { return b[k] - a[k]; });
    var W = Math.max(360, el.clientWidth || 720), rowH = 22, P = { l: 150, r: 64, t: 8, b: 24 }, H = P.t + P.b + list.length * rowH;
    var vals = list.map(function (m) { return m[k]; });
    var lo = Math.max(-1, Math.min(0, Math.min.apply(null, vals.concat([0])))), hi = Math.min(1.5, Math.max(0.05, Math.max.apply(null, vals.concat([0]))));
    var x = function (v) { return P.l + ((Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo)) * (W - P.l - P.r); };
    var h = '<line x1="' + x(0) + '" x2="' + x(0) + '" y1="' + P.t + '" y2="' + (H - P.b) + '" class="co-zero"/>';
    var step = hi - lo > 1 ? 0.25 : 0.1;
    for (var tk = Math.ceil(lo / step) * step; tk <= hi + 1e-9; tk += step) h += '<text x="' + x(tk) + '" y="' + (H - 6) + '" class="co-ax" text-anchor="middle">' + Math.round(tk * 100) + '%</text>';
    list.forEach(function (m, i) {
      var y = P.t + i * rowH, v = m[k], x0 = x(Math.min(0, v)), x1 = x(Math.max(0, v)), clip = v < lo || v > hi;
      h += '<g class="cp-row" data-i="' + i + '"><text x="' + (P.l - 8) + '" y="' + (y + 15) + '" text-anchor="end" class="cp-name">' + esc(m.c.zh) + '</text>'
        + '<rect x="' + x0 + '" y="' + (y + 5) + '" width="' + Math.max(1, x1 - x0) + '" height="' + (rowH - 10) + '" rx="2" class="cp-bar' + (v < 0 ? ' neg' : '') + '"/>'
        + '<text x="' + (v < 0 ? x0 - 4 : x1 + 4) + '" y="' + (y + 15) + '" text-anchor="' + (v < 0 ? 'end' : 'start') + '" class="co-ax">' + pct(v, k === 'yoy') + (clip ? ' ›' : '') + '</text></g>';
    });
    el.innerHTML = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="100%" height="' + H + '" role="img">' + h + '</svg>';
    var lt = draw('cp-metric-name'); if (lt) lt.innerHTML = lab(k);
  }
  function renderAll() { renderControls(); var R = rows(); renderTable(R); renderChart(R); }

  document.addEventListener('click', function (ev) {
    var b;
    if ((b = ev.target.closest('[data-basis]'))) { S.basis = b.dataset.basis; renderAll(); }
    else if ((b = ev.target.closest('[data-cat]'))) { S.cat = b.dataset.cat; renderAll(); }
    else if ((b = ev.target.closest('[data-metric]'))) { S.metric = b.dataset.metric; S.sort = b.dataset.metric; S.dir = -1; renderAll(); }
    else if ((b = ev.target.closest('[data-sort]'))) { if (S.sort === b.dataset.sort) S.dir = -S.dir; else { S.sort = b.dataset.sort; S.dir = -1; } renderAll(); }
  });
  document.addEventListener('change', function (ev) { if (ev.target.matches('[data-draw="cp-pe"]')) { S.pe = ev.target.value; renderAll(); } });
  var rt = 0; window.addEventListener('resize', function () { clearTimeout(rt); rt = setTimeout(function () { renderChart(rows()); }, 150); });
  renderAll();
})();
