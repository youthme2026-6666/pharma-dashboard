
/* ---------- 页签 ---------- */
(function () {
  function openTab(id) {
    var found = false;
    document.querySelectorAll('.ob-tab').forEach(function (s) { if (s.id === id) found = true; });
    if (!found) return;
    document.querySelectorAll('.ob-tab').forEach(function (s) { s.hidden = s.id !== id; });
    document.querySelectorAll('.ob-tabs button').forEach(function (b) {
      var on = b.dataset.tab === id;
      b.setAttribute('aria-selected', on ? 'true' : 'false');
      b.classList.toggle('on', on);
    });
    if (dash.setLink) dash.setLink(id);
  }
  document.querySelectorAll('.ob-tabs button').forEach(function (b) { b.addEventListener('click', function () { openTab(b.dataset.tab); }); });
  var h = (location.hash || '').replace('#', '');
  if (h) openTab(h);
  var was = null;
  window.addEventListener('beforeprint', function () {
    was = Array.prototype.map.call(document.querySelectorAll('.ob-tab'), function (s) { return s.hidden; });
    document.querySelectorAll('.ob-tab').forEach(function (s) { s.hidden = false; });
  });
  window.addEventListener('afterprint', function () {
    if (!was) return;
    document.querySelectorAll('.ob-tab').forEach(function (s, i) { s.hidden = was[i]; });
    was = null;
  });
})();

/* ---------- 通用：环形图、矩形树图 ---------- */
(function () {
  var O = window.OB;
  O.donut = function (el, items, opt) {
    opt = opt || {};
    el.replaceChildren();
    var tot = d3.sum(items, function (d) { return d.value; });
    var w = Math.max(280, el.clientWidth), size = Math.min(220, w * 0.5), r = size / 2;
    var wrap = document.createElement('div'); wrap.className = 'ob-donut'; el.appendChild(wrap);
    var s = d3.select(wrap).append('svg').attr('viewBox', '0 0 ' + size + ' ' + size).attr('width', size).attr('height', size).attr('role', 'img').attr('aria-label', opt.label || '构成');
    var g = s.append('g').attr('transform', 'translate(' + r + ',' + r + ')');
    var arc = d3.arc().innerRadius(r * 0.58).outerRadius(r - 2).padAngle(0.01);
    var tp = O.tip(el);
    g.selectAll('path').data(d3.pie().sort(null).value(function (d) { return d.value; })(items)).join('path').attr('d', arc)
      .style('fill', function (d, i) { return items[i].color || dash.colors[i % dash.colors.length]; })
      .on('mousemove', function (ev, d) { tp.show([d.data.label, O.f1(d.data.value) + (opt.unit || '') + '（' + d3.format('.0%')(d.data.value / tot) + '）'].concat(d.data.extra || []), ev); })
      .on('mouseleave', tp.hide);
    g.append('text').attr('class', 'ob-lab').attr('text-anchor', 'middle').attr('dy', '-0.1em').style('font-size', 'var(--cds-font-size-heading)').text(opt.center != null ? opt.center : O.f1(tot));
    g.append('text').attr('text-anchor', 'middle').attr('dy', '1.3em').text(opt.centerSub || opt.unit || '');
    var ul = document.createElement('ul'); ul.className = 'ob-dleg'; wrap.appendChild(ul);
    items.forEach(function (d, i) {
      var li = document.createElement('li');
      var sw = document.createElement('span'); sw.className = 'ob-sw'; sw.style.background = d.color || dash.colors[i % dash.colors.length]; li.appendChild(sw);
      li.appendChild(document.createTextNode(d.label + '  ' + d3.format('.0%')(d.value / tot)));
      ul.appendChild(li);
    });
  };
  O.treemap = function (el, root, opt) {
    el.replaceChildren();
    var w = Math.max(280, el.clientWidth), h = opt && opt.h || 300, tp = O.tip(el);
    var s = d3.select(el).append('svg').attr('viewBox', '0 0 ' + w + ' ' + h).attr('height', h).attr('role', 'img').attr('aria-label', opt && opt.label || '矩形树图');
    var hier = d3.hierarchy(root).sum(function (d) { return d.value || 0; }).sort(function (a, b) { return b.value - a.value; });
    d3.treemap().size([w, h]).paddingInner(2).paddingTop(18).round(true)(hier);
    var groups = hier.children || [];
    var col = {}; groups.forEach(function (g, i) { col[g.data.name] = (opt && opt.colors && opt.colors[g.data.name]) || (g.data.name === '其他公司' ? 'var(--cds-chart-muted)' : dash.colors[i % dash.colors.length]); });
    s.selectAll('text.grp').data(groups).join('text').attr('class', 'ob-lab').attr('x', function (d) { return d.x0 + 3; }).attr('y', function (d) { return d.y0 + 13; })
      .text(function (d) { return d.x1 - d.x0 > 60 ? d.data.name + ' ' + O.f1(d.value) : ''; });
    var leaf = s.selectAll('g.leaf').data(hier.leaves()).join('g').attr('transform', function (d) { return 'translate(' + d.x0 + ',' + d.y0 + ')'; })
      .on('mousemove', function (ev, d) { tp.show([d.parent.data.name + ' · ' + d.data.name, O.f1(d.value) + (opt && opt.unit || '')], ev); }).on('mouseleave', tp.hide);
    leaf.append('rect').attr('width', function (d) { return Math.max(0, d.x1 - d.x0); }).attr('height', function (d) { return Math.max(0, d.y1 - d.y0); })
      .style('fill', function (d) { return col[d.parent.data.name]; }).style('opacity', 0.85);
    leaf.append('text').attr('x', 4).attr('y', 14).style('fill', 'var(--color-bg)')
      .text(function (d) { return (d.x1 - d.x0 > 54 && d.y1 - d.y0 > 18) ? d.data.name : ''; });
    leaf.append('text').attr('x', 4).attr('y', 28).style('fill', 'var(--color-bg)')
      .text(function (d) { return (d.x1 - d.x0 > 40 && d.y1 - d.y0 > 32) ? O.f1(d.value) : ''; });
  };
})();

/* ---------- 通用：带标记的单个数或词 ---------- */
(function () {
  var O = window.OB;
  dash.draw('mk', function (el) {
    var src = el.getAttribute('data-source'), field = el.getAttribute('data-field'), row = +el.getAttribute('data-row') || 0, fmt = el.getAttribute('data-fmt');
    if (O.hold(el, [src])) return;
    var r = (dash.data(src).data || [])[row], v = r ? r[field] : null;
    if (v == null || v === '') { el.textContent = '—'; return; }
    if (fmt === 'sgn') v = (v > 0 ? '+' : '') + v;
    else if (fmt === '1') v = d3.format('.1f')(v);
    else if (fmt === '2') v = d3.format('.2f')(v);
    else if (fmt === 'int') v = d3.format(',.0f')(v);
    el.textContent = String(v);
  });
})();

/* ---------- 减重：新加的计算 ---------- */
dash.calc('mix2025', {
  title: '2025 年减重用途的构成', description: '减重品牌按产品（Wegovy 含口服片），加上 Mounjaro 美国以外、美国超适应证的减重用途（按假设比例），十亿美元',
  inputs: ['realized', 'assumptions'],
  fn: function (realized, assumptions) {
    var a = function (k) { var r = assumptions.find(function (x) { return x.key === k; }); return r ? +r.value : 0; };
    var y = realized.filter(function (r) { return +r.year === 2025; }), parts = {};
    var add = function (k, v) { if (v) parts[k] = (parts[k] || 0) + v; };
    y.forEach(function (r) {
      if (r.brand_use === '减重品牌') add(r.product === 'Wegovy pill' ? 'Wegovy' : r.product, +r.usd_m);
      else if (r.product === 'Mounjaro' && r.region !== '美国') add('Mounjaro 美国以外的减重用途', +r.usd_m * a('mounjaro_exus_obesity_share'));
      else if ((r.product === 'Mounjaro' || r.product === 'Ozempic') && r.region === '美国') add('美国超适应证减重用途', +r.usd_m * a('us_offlabel_share'));
    });
    return Object.keys(parts).map(function (k) { return { part: k, usd_bn: Math.round(parts[k] / 100) / 10 }; })
      .sort(function (p, q) { return q.usd_bn - p.usd_bn; });
  }
});
dash.calc('coshare', {
  title: '两家在减重用途里的份额', description: '按年，诺和诺德和礼来各占 C 口径的百分比（2026 年是前三季度）', inputs: ['realized', 'assumptions'],
  fn: function (realized, assumptions) {
    var a = function (k) { var r = assumptions.find(function (x) { return x.key === k; }); return r ? +r.value : 0; };
    var c = function (r) {
      if (r.brand_use === '减重品牌') return +r.usd_m;
      if (r.product === 'Mounjaro' && r.region !== '美国') return +r.usd_m * a('mounjaro_exus_obesity_share');
      if ((r.product === 'Mounjaro' || r.product === 'Ozempic') && r.region === '美国') return +r.usd_m * a('us_offlabel_share');
      return 0;
    };
    return [2021, 2022, 2023, 2024, 2025, 2026].map(function (y) {
      var rs = realized.filter(function (r) { return +r.year === y; });
      var nv = d3.sum(rs.filter(function (r) { return r.company === '诺和诺德'; }), c), ll = d3.sum(rs.filter(function (r) { return r.company === '礼来'; }), c);
      return { year: y === 2026 ? '2026 前三季' : String(y), novo_pct: Math.round(nv / (nv + ll) * 100), lilly_pct: Math.round(ll / (nv + ll) * 100) };
    });
  }
});
dash.calc('regyear', {
  title: 'C 口径按地区和年份', description: '十亿美元，2026 年为前三季度年化', inputs: ['scopes'],
  fn: function (scopes) {
    var out = [];
    scopes.filter(function (r) { return r.scope === 'C'; }).forEach(function (r) {
      out.push({ key: r.region + ' ' + r.year, region: r.region, year: +r.year === 2026 ? '2026 年化' : String(r.year), usd_bn: Math.round(+r.annualized_usd_m / 100) / 10 });
    });
    return out;
  }
});

/* ---------- 减重：新加的图 ---------- */
(function () {
  var O = window.OB;
  dash.draw('c-donut-reg', function (el) {
    if (O.hold(el, ['scopes'])) return;
    var d = dash.data('scopes').data.filter(function (r) { return r.scope === 'C' && +r.year === 2025; });
    O.donut(el, ['美国', '欧洲', '中国', '其他'].map(function (g) {
      return { label: g, value: d3.sum(d.filter(function (r) { return r.region === g; }), function (r) { return +r.usd_m; }) / 1000 };
    }), { unit: ' 十亿美元', centerSub: '2025 · 十亿美元', label: '2025 年减重用途按地区' });
  });
  dash.draw('c-donut-mix', function (el) {
    if (O.hold(el, ['mix2025'])) return;
    var d = dash.data('mix2025').data;
    O.donut(el, d.map(function (r) { return { label: r.part, value: r.usd_bn }; }), { unit: ' 十亿美元', centerSub: '2025 · 十亿美元', label: '2025 年减重用途的构成' });
  });
  dash.draw('c-tree', function (el) {
    if (O.hold(el, ['prod2025'])) return;
    var d = dash.data('prod2025').data, by = {};
    d.forEach(function (r) { (by[r.company] = by[r.company] || []).push({ name: r.product, value: r.total }); });
    O.treemap(el, { name: 'B', children: Object.keys(by).map(function (k) { return { name: k, children: by[k] }; }) },
      { h: 280, unit: ' 十亿美元', label: '2025 年两家全部肠促胰素按公司和产品', colors: { '诺和诺德': dash.colors[0], '礼来': dash.colors[1] } });
  });
  dash.draw('c-coshare', function (el) {
    if (O.hold(el, ['coshare'])) return;
    el.replaceChildren();
    var d = dash.data('coshare').data, g = O.svg(el, d.length * 34 + 30), tp = O.tip(el);
    g.s.attr('aria-label', '诺和诺德和礼来在减重用途里的份额，按年');
    var lw = O.textW(g.s, d.map(function (r) { return r.year; })) + 10, m = { t: 6, r: 8, b: 22, l: lw };
    var x = d3.scaleLinear().domain([0, 100]).range([m.l, g.w - m.r]);
    var y = d3.scaleBand().domain(d.map(function (r) { return r.year; })).range([m.t, g.h - m.b]).padding(0.25);
    g.s.append('g').attr('class', 'ob-axis').attr('transform', 'translate(0,' + (g.h - m.b) + ')').call(d3.axisBottom(x).ticks(5).tickFormat(function (v) { return v + '%'; }));
    g.s.append('g').selectAll('text').data(d).join('text').attr('x', m.l - 6).attr('y', function (r) { return y(r.year) + y.bandwidth() / 2; }).attr('dy', '0.35em').attr('text-anchor', 'end').text(function (r) { return r.year; });
    var row = g.s.append('g').selectAll('g').data(d).join('g')
      .on('mousemove', function (ev, r) { tp.show([r.year, '诺和诺德 ' + r.novo_pct + '%', '礼来 ' + r.lilly_pct + '%'], ev); }).on('mouseleave', tp.hide);
    row.append('rect').attr('x', x(0)).attr('y', function (r) { return y(r.year); }).attr('height', y.bandwidth()).attr('width', function (r) { return x(r.novo_pct) - x(0); }).style('fill', dash.colors[0]);
    row.append('rect').attr('x', function (r) { return x(r.novo_pct); }).attr('y', function (r) { return y(r.year); }).attr('height', y.bandwidth()).attr('width', function (r) { return x(100) - x(r.novo_pct); }).style('fill', dash.colors[1]);
    row.append('text').attr('x', function (r) { return x(r.novo_pct) - 4; }).attr('y', function (r) { return y(r.year) + y.bandwidth() / 2; }).attr('dy', '0.35em').attr('text-anchor', 'end').style('fill', 'var(--color-bg)').text(function (r) { return r.novo_pct >= 12 ? r.novo_pct + '%' : ''; });
    row.append('text').attr('x', function (r) { return x(100) - 4; }).attr('y', function (r) { return y(r.year) + y.bandwidth() / 2; }).attr('dy', '0.35em').attr('text-anchor', 'end').style('fill', 'var(--color-bg)').text(function (r) { return r.lilly_pct >= 12 ? r.lilly_pct + '%' : ''; });
  });
  dash.draw('c-heat', function (el) {
    if (O.hold(el, ['regyear'])) return;
    el.replaceChildren();
    var d = dash.data('regyear').data, regs = ['美国', '欧洲', '中国', '其他'], yrs = Array.from(new Set(d.map(function (r) { return r.year; })));
    var g = O.svg(el, regs.length * 40 + 34), tp = O.tip(el);
    g.s.attr('aria-label', '减重用途收入按地区和年份的热力图');
    var lw = O.textW(g.s, regs) + 12, m = { t: 22, r: 4, b: 4, l: lw };
    var x = d3.scaleBand().domain(yrs).range([m.l, g.w - m.r]).padding(0.06), y = d3.scaleBand().domain(regs).range([m.t, g.h - m.b]).padding(0.08);
    var mx = d3.max(d, function (r) { return r.usd_bn; });
    var op = d3.scaleSqrt().domain([0, mx]).range([0.06, 1]);
    g.s.append('g').selectAll('text').data(yrs).join('text').attr('x', function (k) { return x(k) + x.bandwidth() / 2; }).attr('y', m.t - 7).attr('text-anchor', 'middle').text(function (k) { return k; });
    g.s.append('g').selectAll('text').data(regs).join('text').attr('x', m.l - 8).attr('y', function (k) { return y(k) + y.bandwidth() / 2; }).attr('dy', '0.35em').attr('text-anchor', 'end').text(function (k) { return k; });
    var cell = g.s.append('g').selectAll('g').data(d).join('g').on('mousemove', function (ev, r) { tp.show([r.region + ' · ' + r.year, r.usd_bn + ' 十亿美元'], ev); }).on('mouseleave', tp.hide);
    cell.append('rect').attr('x', function (r) { return x(r.year); }).attr('y', function (r) { return y(r.region); }).attr('width', x.bandwidth()).attr('height', y.bandwidth()).attr('rx', 3)
      .style('fill', dash.colors[0]).style('opacity', function (r) { return op(r.usd_bn); });
    cell.append('text').attr('x', function (r) { return x(r.year) + x.bandwidth() / 2; }).attr('y', function (r) { return y(r.region) + y.bandwidth() / 2; }).attr('dy', '0.35em').attr('text-anchor', 'middle')
      .style('fill', function (r) { return op(r.usd_bn) > 0.55 ? 'var(--color-bg)' : 'var(--color-fg)'; }).text(function (r) { return r.usd_bn; });
  });
  dash.draw('c-rev', function (el) {
    if (O.hold(el, ['revisions'])) return;
    el.replaceChildren();
    var d = dash.data('revisions').data, who = Array.from(new Set(d.map(function (r) { return r.who; })));
    var g = O.svg(el, 280), tp = O.tip(el), m = { t: 14, r: 120, b: 26, l: 40 };
    g.s.attr('aria-label', '各机构对减重药市场远期预测的修订');
    var x = d3.scaleLinear().domain([2023.2, 2027.1]).range([m.l, g.w - m.r]);
    var y = d3.scaleLinear().domain([0, d3.max(d, function (r) { return r.usd_bn; }) * 1.1]).nice().range([g.h - m.b, m.t]);
    g.s.append('g').attr('class', 'ob-grid').attr('transform', 'translate(' + m.l + ',0)').call(d3.axisLeft(y).ticks(5).tickSize(-(g.w - m.l - m.r)).tickFormat(''));
    g.s.append('g').attr('class', 'ob-axis').attr('transform', 'translate(' + m.l + ',0)').call(d3.axisLeft(y).ticks(5));
    g.s.append('g').attr('class', 'ob-axis').attr('transform', 'translate(0,' + (g.h - m.b) + ')').call(d3.axisBottom(x).tickValues([2024, 2025, 2026, 2027]).tickFormat(d3.format('d')));
    var labs = [];
    who.forEach(function (w, i) {
      var pts = d.filter(function (r) { return r.who === w; }).sort(function (a, b) { return a.t - b.t; }), c = dash.colors[i % dash.colors.length];
      g.s.append('path').datum(pts).attr('d', d3.line().x(function (r) { return x(r.t); }).y(function (r) { return y(r.usd_bn); })).style('fill', 'none').style('stroke', c).style('stroke-width', 2);
      g.s.append('g').selectAll('circle').data(pts).join('circle').attr('cx', function (r) { return x(r.t); }).attr('cy', function (r) { return y(r.usd_bn); }).attr('r', 5).style('fill', c)
        .on('mousemove', function (ev, r) { tp.show([r.who + ' · ' + r.pub, r.usd_bn + ' 十亿美元（' + r.target + '）'].concat(r.note ? [r.note] : []), ev); }).on('mouseleave', tp.hide);
      var last = pts[pts.length - 1];
      labs.push({ x: x(last.t) + 8, y: y(last.usd_bn), text: w + ' ' + last.usd_bn });
    });
    labs.sort(function (a, b) { return a.y - b.y; });
    labs.forEach(function (l, i) {
      for (var j = 0; j < i; j++) { var o = labs[j]; if (Math.abs(o.x - l.x) < 140 && l.y - o.y < 14) l.y = o.y + 14; }
      g.s.append('text').attr('class', 'ob-lab').attr('x', l.x).attr('y', l.y).attr('dy', '0.35em').text(l.text);
    });
  });
})();
