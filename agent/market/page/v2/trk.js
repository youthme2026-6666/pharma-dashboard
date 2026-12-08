/* ---------- 四个新赛道和总览：计算 ---------- */
dash.calc('trk_tiles', {
  title: '各赛道关键数', description: '自免、非小细胞肺癌、乳腺癌、胰腺癌 2025 年合计、区间、同比和最大产品（十亿美元）；胰腺癌主口径是病人流',
  inputs: ['trk_summary', 'trk_flow'],
  fn: function (trk_summary, trk_flow) {
    var bn = function (x) { return x == null || isNaN(x) ? null : Math.round(x / 100) / 10; };
    return ['自免', '非小细胞肺癌', '乳腺癌', '胰腺癌'].map(function (t) {
      var s = trk_summary.find(function (r) { return r.track === t; }) || {}, pc = t === '胰腺癌';
      return {
        track: t, how: s.main_how, main_bn: bn(+s.main),
        low_bn: bn(pc ? +s.flow_low : +s.sum2025_low), high_bn: bn(pc ? +s.flow_high : +s.sum2025_high),
        prod_bn: Math.round(+s.sum2025 / 10) / 100, sum24_bn: pc ? null : bn(+s.sum2024),
        growth_pct: s.growth == null ? null : Math.round(+s.growth * 1000) / 10,
        top: pc ? null : s.top, top_pct: pc || s.top_share == null ? null : Math.round(+s.top_share * 100), n: +s.n,
        cases: pc ? d3.sum(trk_flow, function (r) { return +r.cases; }) : null
      };
    });
  }
});
dash.calc('overview', {
  title: '五个赛道对比', description: '每个赛道 2025 年的主口径、区间、同比、最大产品的占比，和一个可比参照的差额（%）；十亿美元',
  inputs: ['scopes', 'realized', 'assumptions', 'refs', 'trk_summary', 'trk_refs'],
  fn: function (scopes, realized, assumptions, refs, trk_summary, trk_refs) {
    var r1 = function (x) { return Math.round(x * 10) / 10; };
    var a = function (k) { var r = assumptions.find(function (x) { return x.key === k; }); return r ? +r.value : 0; };
    var C = function (y, k) { return d3.sum(scopes.filter(function (r) { return +r.year === y && r.scope === 'C'; }), function (r) { return +r[k] || 0; }) / 1000; };
    var parts = {};
    realized.filter(function (r) { return +r.year === 2025; }).forEach(function (r) {
      var v = 0;
      if (r.brand_use === '减重品牌') v = +r.usd_m;
      else if (r.product === 'Mounjaro') v = +r.usd_m * (r.region === '美国' ? a('us_offlabel_share') : a('mounjaro_exus_obesity_share'));
      else if (r.product === 'Ozempic' && r.region === '美国') v = +r.usd_m * a('us_offlabel_share');
      var k = r.product === 'Wegovy pill' ? 'Wegovy' : r.product;
      if (v) parts[k] = (parts[k] || 0) + v;
    });
    var top = Object.keys(parts).sort(function (p, q) { return parts[q] - parts[p]; })[0];
    var c25 = C(2025, 'usd_m'), c24 = C(2024, 'usd_m'), iq = refs.find(function (r) { return r.id === 'iqvia25'; }) || {};
    var out = [{
      track: '减重', how: '公司财报加总（减重用途）', main_bn: r1(c25), low_bn: r1(C(2025, 'low')), high_bn: r1(C(2025, 'high')),
      growth_pct: r1((c25 - c24) / c24 * 100), top: top, top_pct: Math.round(parts[top] / 1000 / c25 * 100),
      ref_who: 'IQVIA 2025（换成目录价再比）', ref_diff_pct: iq.diff_pct == null ? null : Math.round(+iq.diff_pct * 100)
    }];
    ['自免', '非小细胞肺癌', '乳腺癌', '胰腺癌'].forEach(function (t) {
      var s = trk_summary.find(function (r) { return r.track === t; }) || {}, pc = t === '胰腺癌';
      var ref = trk_refs.find(function (r) { return r.track === t && r.diff_pct != null; });
      out.push({
        track: t, how: s.main_how, main_bn: r1(+s.main / 1000),
        low_bn: r1((pc ? +s.flow_low : +s.sum2025_low) / 1000), high_bn: r1((pc ? +s.flow_high : +s.sum2025_high) / 1000),
        growth_pct: s.growth == null ? null : r1(+s.growth * 100), top: pc ? null : s.top, top_pct: pc || s.top_share == null ? null : Math.round(+s.top_share * 100),
        ref_who: ref ? ref.who + ' ' + ref.year : null, ref_diff_pct: ref ? +ref.diff_pct : null
      });
    });
    return out;
  }
});
dash.calc('cotrack', {
  title: '公司 × 赛道', description: '各公司 2025 年在四个赛道的收入（十亿美元）：减重是减重用途口径，其他是本赛道部分；胰腺癌以仿制化疗为主，不按公司拆',
  inputs: ['realized', 'assumptions', 'trk_products'],
  fn: function (realized, assumptions, trk_products) {
    var a = function (k) { var r = assumptions.find(function (x) { return x.key === k; }); return r ? +r.value : 0; };
    var m = {}, add = function (co, t, v) { var k = co + '|' + t; m[k] = (m[k] || 0) + v; };
    realized.filter(function (r) { return +r.year === 2025; }).forEach(function (r) {
      var v = 0;
      if (r.brand_use === '减重品牌') v = +r.usd_m;
      else if (r.product === 'Mounjaro') v = +r.usd_m * (r.region === '美国' ? a('us_offlabel_share') : a('mounjaro_exus_obesity_share'));
      else if (r.product === 'Ozempic' && r.region === '美国') v = +r.usd_m * a('us_offlabel_share');
      if (v) add(r.company, '减重', v);
    });
    trk_products.filter(function (r) { return r.track !== '胰腺癌'; }).forEach(function (r) { add(r.company, r.track, +r.trk2025); });
    return Object.keys(m).map(function (k) { var p = k.split('|'); return { key: k, company: p[0], track: p[1], usd_bn: Math.round(m[k] / 100) / 10 }; });
  }
});
dash.calc('ovnums', {
  title: '一个对不上的例子', description: 'Global Market Insights 的非小细胞肺癌市场和默沙东份额，对比 Keytruda 2024 年收入（十亿美元）',
  inputs: ['trk_products', 'trk_refs'],
  fn: function (trk_products, trk_refs) {
    var r1 = function (x) { return Math.round(x * 10) / 10; };
    var g = trk_refs.find(function (r) { return r.track === '非小细胞肺癌' && r.top_share != null; }) || {};
    var k = trk_products.find(function (r) { return r.product === 'Keytruda（肺癌部分）'; }) || {};
    return [{ gmi_bn: +g.usd_bn, gmi_share_pct: Math.round(+g.top_share * 100), gmi_merck_bn: r1(+g.usd_bn * +g.top_share),
      ktr24_bn: r1(+k.y2024 / 1000), ktr24_lung_low_bn: r1(+k.y2024 * +k.share_low / 1000) }];
  }
});

/* ---------- 四个新赛道和总览：图 ---------- */
(function () {
  var O = window.OB;
  var muted = 'var(--cds-chart-muted)';
  var TR = [['ai', '自免'], ['lc', '非小细胞肺癌'], ['bc', '乳腺癌'], ['pc', '胰腺癌']];
  var prods = function (t) {
    return dash.data('trk_products').data.filter(function (r) { return r.track === t; }).slice().sort(function (p, q) { return q.trk2025 - p.trk2025; });
  };
  var pct = d3.format('.0%');

  function refsChart(el, t, lines) {
    var d = dash.data('trk_refs').data.filter(function (r) { return r.track === t; });
    var lab = function (r) { return r.who + ' · ' + r.year + (r.cmp_year && r.cmp_year !== r.year ? '→' + r.cmp_year : '') + (r.region ? '（' + r.region + '）' : ''); };
    var rv = function (r) { return r.ref_aligned != null ? +r.ref_aligned : +r.usd_bn; };
    var g = O.svg(el, d.length * 32 + 56), tp = O.tip(el);
    g.s.attr('aria-label', t + '：各机构的数和我们的数');
    var lw = Math.min(g.w * 0.46, O.textW(g.s, d.map(lab)) + 10), m = { t: 26, r: 54, b: 24, l: lw };
    var mx = d3.max(d, function (r) { return Math.max(rv(r), r.ours_high || r.ours || 0); });
    mx = Math.max(mx, d3.max(lines, function (l) { return l.v; }));
    var x = d3.scaleLinear().domain([0, mx * 1.08]).nice().range([m.l, g.w - m.r]);
    var y = d3.scaleBand().domain(d.map(function (r) { return r.id; })).range([m.t, g.h - m.b]).padding(0.3);
    var cy = function (r) { return y(r.id) + y.bandwidth() / 2; };
    g.s.append('g').attr('class', 'ob-grid').attr('transform', 'translate(0,' + (g.h - m.b) + ')').call(d3.axisBottom(x).ticks(5).tickSize(-(g.h - m.t - m.b)).tickFormat(''));
    g.s.append('g').attr('class', 'ob-axis').attr('transform', 'translate(0,' + (g.h - m.b) + ')').call(d3.axisBottom(x).ticks(5));
    lines.forEach(function (l, i) {
      g.s.append('line').attr('x1', x(l.v)).attr('x2', x(l.v)).attr('y1', m.t - 4).attr('y2', g.h - m.b).style('stroke', 'var(--color-fg)').style('stroke-dasharray', '4 3');
      g.s.append('text').attr('class', 'ob-lab').attr('x', x(l.v)).attr('y', m.t - 10 - i * 0).attr('text-anchor', i ? 'end' : 'start').attr('dx', i ? -4 : 4).text(l.label + ' ' + l.v);
    });
    g.s.append('g').selectAll('text').data(d).join('text').attr('x', m.l - 8).attr('y', cy).attr('dy', '0.35em').attr('text-anchor', 'end').text(lab);
    var cmp = d.filter(function (r) { return r.ours != null; });
    g.s.append('g').selectAll('line').data(cmp.filter(function (r) { return r.ours_low != null; })).join('line')
      .attr('x1', function (r) { return x(r.ours_low); }).attr('x2', function (r) { return x(r.ours_high); }).attr('y1', cy).attr('y2', cy)
      .style('stroke', dash.colors[1]).style('stroke-width', 4).style('opacity', 0.45);
    g.s.append('g').selectAll('line.c').data(cmp).join('line').attr('class', 'c')
      .attr('x1', function (r) { return x(Math.min(rv(r), r.ours)); }).attr('x2', function (r) { return x(Math.max(rv(r), r.ours)); }).attr('y1', cy).attr('y2', cy)
      .style('stroke', 'var(--cds-chart-reference)');
    var show = function (ev, r) {
      tp.show([lab(r), '机构 ' + r.year + ' 年 ' + r.usd_bn + ' 十亿美元' + (r.cny_bn ? '（' + r.cny_bn + ' 十亿元）' : '') + (r.ref_aligned != null && r.cmp_year !== r.year ? '，按它的增速倒推到 ' + r.cmp_year + ' 年 ' + r.ref_aligned : ''), r.scope].concat(r.ours != null ? ['我们 ' + r.ours + '：' + r.ours_how] : ['不同年份或范围，只看量级']), ev);
    };
    g.s.append('g').selectAll('circle').data(cmp).join('circle').attr('cx', function (r) { return x(r.ours); }).attr('cy', cy).attr('r', 5).style('fill', dash.colors[1])
      .on('mousemove', show).on('mouseleave', tp.hide);
    g.s.append('g').selectAll('circle').data(d).join('circle').attr('cx', function (r) { return x(rv(r)); }).attr('cy', cy).attr('r', 5)
      .style('fill', function (r) { return r.ours != null ? dash.colors[0] : 'var(--color-bg)'; }).style('stroke', dash.colors[0]).style('stroke-width', 2)
      .on('mousemove', show).on('mouseleave', tp.hide);
    g.s.append('g').selectAll('text').data(d).join('text').attr('class', function (r) { return r.ours != null ? 'ob-lab' : ''; })
      .attr('x', function (r) { return x(Math.max(rv(r), r.ours_high || r.ours || 0)) + 9; }).attr('y', cy).attr('dy', '0.35em')
      .text(function (r) { return r.diff_pct != null ? (r.diff_pct > 0 ? '+' : '') + r.diff_pct + '%' : '不可比'; });
  }

  TR.forEach(function (p) {
    var id = p[0], t = p[1];
    dash.draw(id + '-donut', function (el) {
      if (O.hold(el, [t === '胰腺癌' ? 'trk_flow' : 'trk_products'])) return;
      var items;
      if (t === '胰腺癌') {
        items = dash.data('trk_flow').data.map(function (r) { return { label: r.region, value: r.usd_m_mid / 1000 }; });
      } else {
        var ps = prods(t), top = ps.slice(0, 6), rest = ps.slice(6);
        items = top.map(function (r) { return { label: r.product.replace(/（.*）/, ''), value: r.trk2025 / 1000, extra: [r.company] }; });
        if (rest.length) items.push({ label: '其他 ' + rest.length + ' 个', value: d3.sum(rest, function (r) { return r.trk2025; }) / 1000, color: muted, extra: rest.map(function (r) { return r.product; }).slice(0, 8) });
      }
      O.donut(el, items, { unit: ' 十亿美元', centerSub: '2025 · 十亿美元', label: t + ' 2025 年构成' });
    });
    if (t === '胰腺癌') return;
    dash.draw(id + '-tree', function (el) {
      if (O.hold(el, ['trk_products'])) return;
      var ps = prods(t), by = {};
      ps.forEach(function (r) { (by[r.company] = by[r.company] || []).push({ name: r.product.replace(/（.*）/, ''), value: r.trk2025 / 1000 }); });
      var cos = Object.keys(by).sort(function (a, b) { return d3.sum(by[b], function (x) { return x.value; }) - d3.sum(by[a], function (x) { return x.value; }); });
      var kids = cos.slice(0, 6).map(function (c) { return { name: c, children: by[c] }; });
      if (cos.length > 6) kids.push({ name: '其他公司', children: [].concat.apply([], cos.slice(6).map(function (c) { return by[c].map(function (x) { return { name: c + ' ' + x.name, value: x.value }; }); })) });
      O.treemap(el, { name: t, children: kids }, { h: 300, unit: ' 十亿美元', label: t + ' 2025 年按公司和产品' });
    });
    dash.draw(id + '-dumb', function (el) {
      if (O.hold(el, ['trk_products'])) return;
      el.replaceChildren();
      var d = prods(t), lab = function (r) { return r.product; };
      var g = O.svg(el, d.length * 28 + 34), tp = O.tip(el);
      g.s.attr('aria-label', t + '：每个产品 2024 年到 2025 年的本赛道收入');
      var lw = Math.min(g.w * 0.42, O.textW(g.s, d.map(lab)) + 10), m = { t: 6, r: 52, b: 24, l: lw };
      var x = d3.scaleLinear().domain([0, d3.max(d, function (r) { return Math.max(r.trk2025_high, r.trk2024 || 0); }) / 1000 * 1.05]).nice().range([m.l, g.w - m.r]);
      var y = d3.scaleBand().domain(d.map(lab)).range([m.t, g.h - m.b]).padding(0.35), cy = function (r) { return y(lab(r)) + y.bandwidth() / 2; };
      g.s.append('g').attr('class', 'ob-grid').attr('transform', 'translate(0,' + (g.h - m.b) + ')').call(d3.axisBottom(x).ticks(5).tickSize(-(g.h - m.t - m.b)).tickFormat(''));
      g.s.append('g').attr('class', 'ob-axis').attr('transform', 'translate(0,' + (g.h - m.b) + ')').call(d3.axisBottom(x).ticks(5));
      g.s.append('g').selectAll('text').data(d).join('text').attr('x', m.l - 8).attr('y', cy).attr('dy', '0.35em').attr('text-anchor', 'end').text(lab);
      var row = g.s.append('g').selectAll('g').data(d).join('g')
        .on('mousemove', function (ev, r) {
          tp.show([r.product + ' · ' + r.company, '本赛道 2025：' + O.f0(r.trk2025) + ' 百万美元' + (r.share < 1 ? '（占比 ' + pct(r.share) + '，区间 ' + O.f0(r.trk2025_low) + '–' + O.f0(r.trk2025_high) + '）' : ''),
            '2024：' + (r.trk2024 == null ? '无' : O.f0(r.trk2024)), r.how], ev);
        }).on('mouseleave', tp.hide);
      row.append('rect').attr('x', function (r) { return x(r.trk2025_low / 1000); }).attr('width', function (r) { return Math.max(0, x(r.trk2025_high / 1000) - x(r.trk2025_low / 1000)); })
        .attr('y', function (r) { return cy(r) - 6; }).attr('height', 12).attr('rx', 3).style('fill', dash.colors[0]).style('opacity', 0.18);
      row.append('line').attr('x1', function (r) { return x((r.trk2024 == null ? r.trk2025 : r.trk2024) / 1000); }).attr('x2', function (r) { return x(r.trk2025 / 1000); })
        .attr('y1', cy).attr('y2', cy).style('stroke', 'var(--cds-chart-reference)').style('stroke-width', 2);
      row.filter(function (r) { return r.trk2024 != null; }).append('circle').attr('cx', function (r) { return x(r.trk2024 / 1000); }).attr('cy', cy).attr('r', 4.5)
        .style('fill', 'var(--color-bg)').style('stroke', dash.colors[0]).style('stroke-width', 2);
      row.append('circle').attr('cx', function (r) { return x(r.trk2025 / 1000); }).attr('cy', cy).attr('r', 5).style('fill', dash.colors[0]);
      row.append('text').attr('class', 'ob-lab').attr('x', function (r) { return x(Math.max(r.trk2025_high, r.trk2024 || 0) / 1000) + 8; }).attr('y', cy).attr('dy', '0.35em')
        .text(function (r) { if (r.trk2024 == null) return ''; var c = (r.trk2025 - r.trk2024) / r.trk2024; return (c > 0 ? '+' : '') + d3.format('.0%')(c); });
    });
    dash.draw(id + '-refs', function (el) {
      if (O.hold(el, ['trk_refs', 'trk_tiles'])) return;
      el.replaceChildren();
      var s = dash.data('trk_tiles').data.find(function (r) { return r.track === t; }) || {};
      refsChart(el, t, [{ label: '我们 2025', v: s.main_bn }]);
    });
    dash.draw(id + '-tb', function (el) {
      if (O.st(['trk_products']) !== 'ok') { el.replaceChildren(); return; }
      O.rows(el, prods(t), [{ k: 'product', link: 'src' }, { k: 'company' }, { k: 'y2025', cls: 'n' }, { k: 'y2024', cls: 'n' }, { k: 'share', cls: 'n' },
        { k: 'trk2025', cls: 'n' }, { k: 'trk2025_low', cls: 'n' }, { k: 'trk2025_high', cls: 'n' }, { k: 'why', cls: 'w', f: function (r) { return [r.why, r.note, r.how].filter(Boolean).join('；'); } }]);
    });
  });

  TR.forEach(function (p) {
    var id = p[0], t = p[1];
    dash.draw(id + '-rtb', function (el) {
      if (O.st(['trk_refs']) !== 'ok') { el.replaceChildren(); return; }
      O.rows(el, dash.data('trk_refs').data.filter(function (r) { return r.track === t; }), [{ k: 'who', link: 'src' }, { k: 'pub' }, { k: 'year', cls: 'n' }, { k: 'usd_bn', cls: 'n' }, { k: 'ref_aligned', cls: 'n' },
        { k: 'scope', cls: 'w' }, { k: 'ours', cls: 'n' }, { k: 'diff_pct', cls: 'n', f: function (r) { return r.diff_pct == null ? '' : (r.diff_pct > 0 ? '+' : '') + r.diff_pct; } }, { k: 'ours_how', cls: 'w' }]);
    });
  });

  // 胰腺癌
  dash.draw('pc-refs', function (el) {
    if (O.hold(el, ['trk_refs', 'trk_tiles'])) return;
    el.replaceChildren();
    var s = dash.data('trk_tiles').data.find(function (r) { return r.track === '胰腺癌'; }) || {};
    refsChart(el, '胰腺癌', [{ label: '我们 2025（病人流）', v: s.main_bn }, { label: '品牌药加总', v: s.prod_bn }]);
  });
  dash.draw('pc-flow', function (el) {
    if (O.hold(el, ['trk_flow'])) return;
    el.replaceChildren();
    var d = dash.data('trk_flow').data, g = O.svg(el, d.length * 46 + 34), tp = O.tip(el);
    g.s.attr('aria-label', '胰腺癌各地区新发病例、接受药物治疗的人数和药费');
    var lw = O.textW(g.s, d.map(function (r) { return r.region; })) + 12, m = { t: 6, r: 130, b: 24, l: lw };
    var x = d3.scaleLinear().domain([0, d3.max(d, function (r) { return r.cases; })]).nice().range([m.l, g.w - m.r]);
    var y = d3.scaleBand().domain(d.map(function (r) { return r.region; })).range([m.t, g.h - m.b]).padding(0.3);
    g.s.append('g').attr('class', 'ob-axis').attr('transform', 'translate(0,' + (g.h - m.b) + ')').call(d3.axisBottom(x).ticks(4).tickFormat(d3.format('~s')));
    g.s.append('g').selectAll('text').data(d).join('text').attr('x', m.l - 8).attr('y', function (r) { return y(r.region) + y.bandwidth() / 2; }).attr('dy', '0.35em').attr('text-anchor', 'end').text(function (r) { return r.region; });
    var row = g.s.append('g').selectAll('g').data(d).join('g').on('mousemove', function (ev, r) {
      tp.show([r.region, '新发病例 ' + O.f0(r.cases), '接受药物治疗 ' + pct(r.rate_mid) + '（' + pct(r.rate_low) + '–' + pct(r.rate_high) + '）≈ ' + O.f0(r.treated_mid) + ' 人',
        '每人一年药费 ' + O.f0(r.cost_mid) + ' 美元（' + O.f0(r.cost_low) + '–' + O.f0(r.cost_high) + '）', '合计 ' + O.f0(r.usd_m_mid) + ' 百万美元（' + O.f0(r.usd_m_low) + '–' + O.f0(r.usd_m_high) + '）'], ev);
    }).on('mouseleave', tp.hide);
    row.append('rect').attr('x', m.l).attr('y', function (r) { return y(r.region); }).attr('height', y.bandwidth()).attr('width', function (r) { return x(r.cases) - m.l; }).attr('rx', 3).style('fill', muted).style('opacity', 0.5);
    row.append('rect').attr('x', m.l).attr('y', function (r) { return y(r.region) + y.bandwidth() * 0.2; }).attr('height', y.bandwidth() * 0.6).attr('width', function (r) { return x(r.treated_mid) - m.l; }).attr('rx', 3).style('fill', dash.colors[0]);
    row.append('text').attr('class', 'ob-lab').attr('x', function (r) { return x(r.cases) + 8; }).attr('y', function (r) { return y(r.region) + y.bandwidth() / 2; }).attr('dy', '0.35em')
      .text(function (r) { return O.f0(r.usd_m_mid) + ' 百万美元'; });
  });
  dash.draw('pc-ftb', function (el) {
    if (O.st(['trk_flow']) !== 'ok') { el.replaceChildren(); return; }
    O.rows(el, dash.data('trk_flow').data, [{ k: 'region', link: 'src' }, { k: 'cases', cls: 'n' }, { k: 'rate_mid', cls: 'n' }, { k: 'treated_mid', cls: 'n' }, { k: 'cost_mid', cls: 'n' },
      { k: 'usd_m_low', cls: 'n' }, { k: 'usd_m_mid', cls: 'n' }, { k: 'usd_m_high', cls: 'n' }, { k: 'why', cls: 'w' }]);
  });
  dash.draw('l-notes', function (el) {
    if (O.st(['trk_notes']) !== 'ok') { el.replaceChildren(); return; }
    el.replaceChildren();
    var want = el.getAttribute('data-track');
    dash.data('trk_notes').data.filter(function (r) { return r.track === want; }).forEach(function (r) {
      var li = document.createElement('li'); O.link(li, r.src, r.text); el.appendChild(li);
    });
  });

  // 总览
  dash.draw('ov-bars', function (el) {
    if (O.hold(el, ['overview'])) return;
    el.replaceChildren();
    var d = dash.data('overview').data, g = O.svg(el, d.length * 40 + 30), tp = O.tip(el);
    g.s.attr('aria-label', '五个赛道 2025 年的市场规模和区间');
    var lw = O.textW(g.s, d.map(function (r) { return r.track; })) + 12, m = { t: 6, r: 70, b: 24, l: lw };
    var x = d3.scaleLinear().domain([0, d3.max(d, function (r) { return r.high_bn; }) * 1.05]).nice().range([m.l, g.w - m.r]);
    var y = d3.scaleBand().domain(d.map(function (r) { return r.track; })).range([m.t, g.h - m.b]).padding(0.3), cy = function (r) { return y(r.track) + y.bandwidth() / 2; };
    g.s.append('g').attr('class', 'ob-grid').attr('transform', 'translate(0,' + (g.h - m.b) + ')').call(d3.axisBottom(x).ticks(5).tickSize(-(g.h - m.t - m.b)).tickFormat(''));
    g.s.append('g').attr('class', 'ob-axis').attr('transform', 'translate(0,' + (g.h - m.b) + ')').call(d3.axisBottom(x).ticks(5));
    g.s.append('g').selectAll('text').data(d).join('text').attr('x', m.l - 8).attr('y', cy).attr('dy', '0.35em').attr('text-anchor', 'end').text(function (r) { return r.track; });
    var row = g.s.append('g').selectAll('g').data(d).join('g')
      .on('mousemove', function (ev, r) { tp.show([r.track, r.main_bn + ' 十亿美元（' + r.low_bn + '–' + r.high_bn + '）', r.how], ev); }).on('mouseleave', tp.hide);
    row.append('rect').attr('x', m.l).attr('y', function (r) { return y(r.track); }).attr('height', y.bandwidth()).attr('width', function (r) { return x(r.main_bn) - m.l; })
      .style('fill', function (r, i) { return dash.colors[i]; });
    row.append('line').attr('x1', function (r) { return x(r.low_bn); }).attr('x2', function (r) { return x(r.high_bn); }).attr('y1', cy).attr('y2', cy).style('stroke', 'var(--color-fg)').style('stroke-width', 1.5);
    row.append('text').attr('class', 'ob-lab').attr('x', function (r) { return x(Math.max(r.main_bn, r.high_bn)) + 6; }).attr('y', cy).attr('dy', '0.35em').text(function (r) { return r.main_bn; });
  });
  dash.draw('ov-radar', function (el) {
    if (O.hold(el, ['overview'])) return;
    el.replaceChildren();
    var d = dash.data('overview').data, tp = O.tip(el);
    var mxS = d3.max(d, function (r) { return r.main_bn; }), mxG = d3.max(d, function (r) { return r.growth_pct || 0; });
    var axes = [
      { k: '规模', f: function (r) { return r.main_bn / mxS; }, t: function (r) { return r.main_bn + ' 十亿美元'; } },
      { k: '增速', f: function (r) { return r.growth_pct == null ? 0 : Math.max(0, r.growth_pct) / mxG; }, t: function (r) { return r.growth_pct == null ? '无可比增速' : (r.growth_pct > 0 ? '+' : '') + r.growth_pct + '%'; } },
      { k: '集中度', f: function (r) { return r.top_pct == null ? 0 : r.top_pct / 100; }, t: function (r) { return r.top_pct == null ? '不按产品' : '最大产品占 ' + r.top_pct + '%'; } },
      { k: '确定性', f: function (r) { return Math.max(0, 1 - (r.high_bn - r.low_bn) / r.main_bn); }, t: function (r) { return '区间宽度 ' + Math.round((r.high_bn - r.low_bn) / r.main_bn * 100) + '%（越窄越确定）'; } }
    ];
    var w = Math.max(280, el.clientWidth), cols = Math.max(2, Math.min(d.length, Math.floor(w / 170))), cw = w / cols, rows = Math.ceil(d.length / cols);
    var R = Math.min(cw * 0.28, 70), ch = 2 * R + 70;
    var s = d3.select(el).append('svg').attr('viewBox', '0 0 ' + w + ' ' + rows * ch).attr('height', rows * ch).attr('role', 'img')
      .attr('aria-label', '五个赛道的规模、增速、集中度和确定性，每个赛道一张雷达图');
    var ang = function (i) { return -Math.PI / 2 + i * 2 * Math.PI / axes.length; };
    d.forEach(function (r, n) {
      var x0 = (n % cols) * cw, y0 = Math.floor(n / cols) * ch, g = s.append('g').attr('transform', 'translate(' + (x0 + cw / 2) + ',' + (y0 + 40 + R) + ')');
      s.append('text').attr('class', 'ob-lab').attr('x', x0 + cw / 2).attr('y', y0 + 14).attr('text-anchor', 'middle').style('font-weight', 'var(--cds-font-weight-medium)').text(r.track);
      [0.5, 1].forEach(function (k) {
        g.append('polygon').attr('points', axes.map(function (a, i) { return [Math.cos(ang(i)) * R * k, Math.sin(ang(i)) * R * k].join(','); }).join(' '))
          .style('fill', 'none').style('stroke', 'var(--cds-chart-grid)');
      });
      axes.forEach(function (a, i) {
        g.append('line').attr('x2', Math.cos(ang(i)) * R).attr('y2', Math.sin(ang(i)) * R).style('stroke', 'var(--cds-chart-grid)');
        var lx = Math.cos(ang(i)) * (R + 6), ly = Math.sin(ang(i)) * (R + 6);
        g.append('text').attr('x', lx).attr('y', ly).attr('dy', i === 0 ? '-0.2em' : i === 2 ? '0.9em' : '0.35em')
          .attr('text-anchor', i === 1 ? 'start' : i === 3 ? 'end' : 'middle').text(a.k);
      });
      g.append('polygon').attr('points', axes.map(function (a, i) { var v = Math.max(0.03, a.f(r)); return [Math.cos(ang(i)) * R * v, Math.sin(ang(i)) * R * v].join(','); }).join(' '))
        .style('fill', dash.colors[n]).style('fill-opacity', 0.35).style('stroke', dash.colors[n]).style('stroke-width', 2)
        .on('mousemove', function (ev) { tp.show([r.track].concat(axes.map(function (a) { return a.k + '：' + a.t(r); })), ev); }).on('mouseleave', tp.hide);
    });
  });
  dash.draw('ov-heat', function (el) {
    if (O.hold(el, ['cotrack'])) return;
    el.replaceChildren();
    var d = dash.data('cotrack').data, cols = ['减重', '自免', '非小细胞肺癌', '乳腺癌'], tot = {};
    d.forEach(function (q) { tot[q.company] = (tot[q.company] || 0) + q.usd_bn; });
    var cos = Object.keys(tot).sort(function (a, b) { return tot[b] - tot[a]; }).slice(0, 10);
    var g = O.svg(el, cos.length * 30 + 30), tp = O.tip(el);
    g.s.attr('aria-label', '各公司在四个赛道的收入热力图');
    var lw = O.textW(g.s, cos) + 12, m = { t: 24, r: 4, b: 4, l: lw };
    var x = d3.scaleBand().domain(cols).range([m.l, g.w - m.r]).padding(0.06), y = d3.scaleBand().domain(cos).range([m.t, g.h - m.b]).padding(0.08);
    var op = d3.scaleSqrt().domain([0, d3.max(d, function (q) { return q.usd_bn; })]).range([0.08, 1]);
    g.s.append('g').selectAll('text').data(cols).join('text').attr('x', function (k) { return x(k) + x.bandwidth() / 2; }).attr('y', m.t - 8).attr('text-anchor', 'middle').text(function (k) { return k; });
    g.s.append('g').selectAll('text').data(cos).join('text').attr('x', m.l - 8).attr('y', function (k) { return y(k) + y.bandwidth() / 2; }).attr('dy', '0.35em').attr('text-anchor', 'end').text(function (k) { return k; });
    var cells = d.filter(function (q) { return cos.indexOf(q.company) >= 0 && cols.indexOf(q.track) >= 0; });
    var c = g.s.append('g').selectAll('g').data(cells).join('g').on('mousemove', function (ev, q) { tp.show([q.company + ' · ' + q.track, q.usd_bn + ' 十亿美元'], ev); }).on('mouseleave', tp.hide);
    c.append('rect').attr('x', function (q) { return x(q.track); }).attr('y', function (q) { return y(q.company); }).attr('width', x.bandwidth()).attr('height', y.bandwidth()).attr('rx', 3)
      .style('fill', dash.colors[0]).style('opacity', function (q) { return op(q.usd_bn); });
    c.append('text').attr('x', function (q) { return x(q.track) + x.bandwidth() / 2; }).attr('y', function (q) { return y(q.company) + y.bandwidth() / 2; }).attr('dy', '0.35em').attr('text-anchor', 'middle')
      .style('fill', function (q) { return op(q.usd_bn) > 0.55 ? 'var(--color-bg)' : 'var(--color-fg)'; }).text(function (q) { return q.usd_bn; });
  });
  dash.draw('ov-tb', function (el) {
    if (O.st(['overview']) !== 'ok') { el.replaceChildren(); return; }
    var sg = function (v) { return v == null ? '' : (v > 0 ? '+' : '') + v; };
    O.rows(el, dash.data('overview').data, [{ k: 'track' }, { k: 'how' }, { k: 'main_bn', cls: 'n' }, { k: 'low_bn', cls: 'n' }, { k: 'high_bn', cls: 'n' },
      { k: 'growth_pct', cls: 'n', f: function (r) { return sg(r.growth_pct); } }, { k: 'top' }, { k: 'top_pct', cls: 'n' }, { k: 'ref_who' }, { k: 'ref_diff_pct', cls: 'n', f: function (r) { return sg(r.ref_diff_pct); } }]);
  });
})();
