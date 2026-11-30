'use strict';
/* 临床结果对比页。数据来自 data/trials.json（构建时打包为 #CLN）。
   页面不写任何具体疾病、药物、试验：幻灯片、三维世界、总表全部由数据生成。
   “可比”= 同一疾病 · 分型 · 治疗线 · 终点；跨试验只并排展示，不排名。 */
(function () {
  const DATA = JSON.parse(document.getElementById('CLN').textContent);
  const $ = s => document.querySelector(s), $$ = s => Array.from(document.querySelectorAll(s));
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const TX = DATA.tax, DR = DATA.drugs, CO = DATA.cos, DIS = DATA.dis, SUB = DATA.subs, PAGES = DATA.pages || {};
  const SET = Object.fromEntries(TX.settings.map((x, i) => [x.id, Object.assign({ i }, x)]));
  const EPT = Object.fromEntries(TX.endpoints.map((x, i) => [String(x.id).toUpperCase(), Object.assign({ i }, x)]));
  const TST = Object.fromEntries(TX.trialstatus.map(x => [x.id, x]));
  const TPH = Object.fromEntries(TX.trialphase.map(x => [x.id, x]));
  const epKey = s => String(s || '').toUpperCase();
  const epInfo = k => EPT[epKey(k)] || { id: k, name: k, better: 'high', hr: true, i: 99 };
  const drugName = id => (DR[id] || {}).name || id;
  const disName = id => (DIS[id] || {}).name || id;
  const subName = k => (SUB[k] || {}).name || '';
  const setName = k => (SET[k] || {}).name || k || '';
  const trim = v => String(+(+v).toFixed(2));
  const fmt = v => (v == null ? '—' : Math.abs(v) >= 1000 ? Math.round(v).toLocaleString('en-US') : trim(v));
  const unitTxt = u => (u === 'mo' ? ' 个月' : u === '%' ? '%' : u === 'pp' ? ' 个百分点' : u ? ' ' + u : '');
  const unitShort = u => (u === 'mo' ? '个月' : u === '%' ? '%' : u || '');
  const host = u => { try { return new URL(u).hostname.replace(/^www\d?\./, ''); } catch (e) { return ''; } };
  const uniq = a => Array.from(new Set(a));

  /* ---------- 数据整理 ---------- */
  const TR = DATA.trials.map((t, i) => {
    const date = t.readout || t.approx || '';
    const yr = date ? +date.slice(0, 4) + (((+date.slice(5, 7)) || 6) - 0.5) / 12 : null;
    return Object.assign({}, t, { i, eps: t.endpoints || [], date, approx: !t.readout && !!t.approx, yr, arms: [t.drug].concat(t.partners || []), cq: t.cq || [],
      grp: [t.dis, t.sub || '', t.setting].join('|') });
  });
  const hasVal = e => e && (e.hr != null || e.arm != null || e.arm_nr);
  const armsText = t => t.arms.map(drugName).join(' + ');
  const where = g => [g.sub ? subName(g.sub) : disName(g.dis), setName(g.setting)].filter(Boolean).join(' · ');
  const G = {};
  TR.forEach(t => t.eps.forEach(e => {
    if (!hasVal(e)) return;
    const k = t.grp + '|' + epKey(e.name);
    (G[k] = G[k] || { key: k, dis: t.dis, sub: t.sub || '', setting: t.setting, ep: epKey(e.name), rows: [] }).rows.push({ t, e });
  }));
  const GROUPS = Object.values(G);
  GROUPS.forEach(g => {
    const E = epInfo(g.ep);
    g.E = E; g.low = E.better === 'low';
    g.unit = (g.rows.find(r => r.e.unit) || { e: {} }).e.unit || '';
    g.subOrder = g.sub ? g.sub : '';
    g.relays = relaysOf(g.rows);
  });
  /* “接力”：后一项试验的对照组里有前一项试验的试验药（同一疾病、同一分型） */
  function relaysOf(rows) {
    // 同一个对照药只连到最早把它当试验药报告结果的那项试验（它最先把这个药立成标杆）
    const out = [];
    rows.forEach(b => b.t.cq.forEach(d => {
      const cands = rows.filter(a => a !== b && a.t.arms.includes(d) && !(a.t.yr != null && b.t.yr != null && a.t.yr > b.t.yr))
        .sort((x, y) => (x.t.yr == null ? 1e9 : x.t.yr) - (y.t.yr == null ? 1e9 : y.t.yr));
      if (cands.length) out.push({ a: cands[0], b, drug: d });
    }));
    return out;
  }
  const resultTrials = uniq(GROUPS.flatMap(g => g.rows.map(r => r.t.i)));
  const DIS_ORDER = uniq(GROUPS.map(g => g.dis)).sort((x, y) => {
    const n = d => uniq(GROUPS.filter(g => g.dis === d).flatMap(g => g.rows.map(r => r.t.i))).length;
    return n(y) - n(x) || disName(x).localeCompare(disName(y), 'zh');
  });
  const groupSort = (a, b) => (subName(a.sub) || '').localeCompare(subName(b.sub) || '', 'zh') || ((SET[a.setting] || {}).i ?? 99) - ((SET[b.setting] || {}).i ?? 99)
    || (b.rows.length > 1) - (a.rows.length > 1) || a.E.i - b.E.i;

  /* ---------- 状态 ---------- */
  const S = { mode: 'deck', dis: '', slide: 0, slides: [], tblSort: { k: 'dis', asc: true } };

  /* ---------- 幻灯片：按当前筛选生成 ---------- */
  function buildDeck() {
    const dlist = S.dis ? [S.dis] : DIS_ORDER;
    const out = [];
    out.push({ key: 'cover', type: 'cover', ch: '', title: '临床结果对比', sub: '封面' });
    dlist.forEach(d => {
      const gs = GROUPS.filter(g => g.dis === d).sort(groupSort);
      const multi = gs.filter(g => g.rows.length >= 2);
      const single = gs.filter(g => g.rows.length < 2);
      const chap = { key: 'ch:' + d, type: 'chapter', ch: disName(d), dis: d, title: disName(d), sub: `${multi.length} 组对比 · ${uniq(gs.flatMap(g => g.rows.map(r => r.t.i))).length} 项试验` };
      out.push(chap);
      const firstOfCh = out.length;
      multi.forEach(g => {
        out.push({ key: 'cmp:' + g.key, type: 'compare', ch: disName(d), g, title: `${where(g)} · ${g.E.id}`, sub: `${g.rows.length} 项试验并排` });
        const yrs = uniq(g.rows.filter(r => r.t.yr != null).map(r => Math.floor(r.t.yr)));
        if (g.relays.length || (g.rows.filter(r => r.e.arm != null || r.e.arm_nr).length >= 3 && yrs.length >= 2))
          out.push({ key: 'relay:' + g.key, type: 'relay', ch: disName(d), g, title: `${where(g)} · 标杆线`, sub: g.relays.length ? `${g.relays.length} 处接力` : '按公布时间' });
        if (g.rows.filter(r => r.e.arm != null && r.e.control != null && r.e.hr != null).length >= 4)
          out.push({ key: 'sc:' + g.key, type: 'scatter', ch: disName(d), g, title: `${where(g)} · 相对 × 绝对获益`, sub: '散点' });
      });
      // 只有一项试验的组：按试验合成卡片，每页 6 张
      const byT = {};
      single.forEach(g => g.rows.forEach(r => { (byT[r.t.i] = byT[r.t.i] || []).push({ g, e: r.e }); }));
      const ids = Object.keys(byT).map(Number).sort((a, b) => (TR[b].yr || 0) - (TR[a].yr || 0));
      for (let k = 0; k < ids.length; k += 6)
        out.push({ key: `cards:${d}:${k / 6}`, type: 'cards', ch: disName(d), dis: d, items: ids.slice(k, k + 6).map(i => ({ t: TR[i], list: byT[i] })),
          title: '其他关键试验' + (ids.length > 6 ? `（${k / 6 + 1}）` : ''), sub: `${ids.slice(k, k + 6).length} 项，暂无同组可比` });
      chap.list = out.slice(firstOfCh);
    });
    out.push({ key: 'method', type: 'method', ch: '', title: '怎么读 · 数据从哪里来', sub: '说明' });
    out.forEach((s, i) => { s.n = i; });
    S.slides = out;
  }

  /* ---------- 幻灯片通用外壳 ---------- */
  function shell(s, inner, opt = {}) {
    const cls = ['slide', opt.cls || ''].join(' ');
    const foot = opt.foot === false ? '' : `<div class="s-foot"><span class="src">${opt.src || ''}</span><span>数据截至 ${esc(DATA.built)} · 跨试验比较只作参考</span><span class="pgn">${s.n + 1} / ${S.slides.length}</span></div>`;
    return `<div class="${cls}" data-key="${esc(s.key)}">${opt.kick !== false ? `<div class="s-kick">${esc(opt.kick || s.ch || '')}</div>` : ''}${inner}${foot}</div>`;
  }
  const srcLine = rows => {
    const urls = uniq(rows.flatMap(r => (r.t.sources || []).map(x => x.url).filter(Boolean)));
    const hs = uniq(urls.map(host).filter(Boolean));
    return urls.length ? `来源：${esc(hs.slice(0, 4).join('、'))}${hs.length > 4 ? ' 等' : ''}，共 ${urls.length} 条（链接见总表）` : '来源：见总表';
  };

  function renderSlide(s) {
    if (s.type === 'cover') return slideCover(s);
    if (s.type === 'chapter') return slideChapter(s);
    if (s.type === 'compare') return slideCompare(s);
    if (s.type === 'relay') return slideRelay(s);
    if (s.type === 'scatter') return slideScatter(s);
    if (s.type === 'cards') return slideCards(s);
    return slideMethod(s);
  }

  function slideCover(s) {
    const shown = S.dis ? GROUPS.filter(g => g.dis === S.dis) : GROUPS;
    const nT = uniq(shown.flatMap(g => g.rows.map(r => r.t.i))).length;
    const nG = shown.filter(g => g.rows.length >= 2).length;
    const nD = uniq(shown.map(g => g.dis)).length;
    const pend = TR.filter(t => !t.eps.some(hasVal) && (!S.dis || t.dis === S.dis)).length;
    const chs = S.slides.filter(x => x.type === 'chapter');
    return shell(s, `<div class="s-title">临床结果对比</div>
      <div class="s-head">把同一疾病、同一分型、同一治疗线、同一终点的关键试验放在一起：一页一组，看清每个药站在哪里，标杆怎么被一步步抬高。</div>
      <div class="tiles"><div class="tile"><b>${nT}</b><span>项试验有结构化结果</span></div><div class="tile"><b>${nG}</b><span>组可以并排比较</span></div>
        <div class="tile"><b>${nD}</b><span>种疾病</span></div><div class="tile"><b>${pend}</b><span>项试验结果待补</span></div></div>
      <div class="toc">${chs.map(c => `<button data-go="${c.n}"><b>${esc(c.title)}</b><span>${c.n + 1}</span></button>`).join('')}</div>`,
    { cls: 'cover', kick: 'Clinical readouts · ' + esc(DATA.built) });
  }

  function slideChapter(s) {
    const d = DIS[s.dis] || {};
    return shell(s, `<div class="s-title">${esc(s.title)}</div>${d.en ? `<div class="en">${esc(d.en)}</div>` : ''}
      <div class="ch-list">${(s.list || []).map(x => `<button data-go="${x.n}"><i>${x.n + 1}</i><span>${esc(x.title)}</span><small>${esc(x.sub || '')}</small></button>`).join('')}</div>`,
    { cls: 'chapter', kick: '章节', foot: false });
  }

  /* 一组的排序：试验组越好越靠前（中位未达到排最前）；没有中位数的按 HR */
  function sortRows(g) {
    const score = r => (r.e.arm_nr ? Infinity : r.e.arm != null ? (g.low ? -r.e.arm : r.e.arm) : -Infinity);
    return g.rows.slice().sort((a, b) => score(b) - score(a) || (a.e.hr == null ? 9 : a.e.hr) - (b.e.hr == null ? 9 : b.e.hr));
  }
  const mag = (g, v) => (v == null ? null : g.low ? -v : v);      // 换成“越大越好”的量，图上越往右越好
  function niceTicks(lo, hi, n = 5) {
    const span = hi - lo || 1, step0 = span / n, p = Math.pow(10, Math.floor(Math.log10(step0)));
    const step = [1, 2, 2.5, 5, 10].map(m => m * p).find(x => x >= step0) || p * 10;
    const out = []; for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(6));
    return { ticks: out, step, max: Math.ceil(hi / step) * step, min: Math.floor(lo / step) * step };
  }
  const best = (g, rows) => rows.filter(r => r.e.arm != null).sort((a, b) => mag(g, b.e.arm) - mag(g, a.e.arm))[0];

  function headline(g, rows) {
    const E = g.E, parts = [], u = unitTxt(g.unit);
    const nr = rows.filter(r => r.e.arm_nr);
    if (nr.length) parts.push(`<b>${nr.map(r => esc(r.t.name)).join('、')}</b> 的中位 ${esc(E.id)} 尚未达到`);
    const b = best(g, rows);
    if (b) parts.push(g.low ? `${esc(E.name)}降幅最大的是 <b>${esc(b.t.name)}</b>（${fmt(b.e.arm)}${u}）` : `已报告的中位数里 <b>${esc(b.t.name)}</b> 最长（${fmt(b.e.arm)}${u}）`);
    const hrs = rows.filter(r => r.e.hr != null).sort((a, c) => a.e.hr - c.e.hr);
    if (hrs.length >= 2) parts.push(`HR 最低的是 <b>${esc(hrs[0].t.name)}</b>（${trim(hrs[0].e.hr)}）`);
    return parts.join('；') + '。';
  }
  function notesOf(g, rows) {
    const u = unitTxt(g.unit), out = [];
    const arms = rows.filter(r => r.e.arm != null).map(r => r.e.arm), ctl = rows.filter(r => r.e.control != null).map(r => r.e.control);
    const rg = a => { const lo = Math.min(...a), hi = Math.max(...a); return lo < 0 || hi < 0 ? `${fmt(hi)}${u} 到 ${fmt(lo)}${u}` : `${fmt(lo)}–${fmt(hi)}${u}`; };
    if (arms.length >= 2) out.push(`试验组 ${rg(arms)}${ctl.length ? `；对照组 ${rg(ctl)}` : ''}。`);
    const comps = uniq(rows.map(r => r.t.comparator).filter(Boolean));
    if (comps.length > 3) out.push(`对照组有 ${comps.length} 种（逐项见每行小字）：只能并排看，不能直接排名。`);
    else if (comps.length > 1) out.push(`对照组不同（${comps.map(esc).join(' / ')}）：只能并排看，不能直接排名。`);
    else if (comps.length === 1) out.push(`对照组都是 <b>${esc(comps[0])}</b>。`);
    const pops = uniq(rows.map(r => r.t.population).filter(Boolean));
    if (pops.length > 1) out.push(pops.length > 3 ? `人群不同（${pops.length} 种写法，见总表）。` : `人群不同：${pops.map(esc).join(' / ')}。`);
    const byA = {};
    g.relays.forEach(x => { const k = x.a.t.i + '|' + x.drug; (byA[k] = byA[k] || { a: x.a, drug: x.drug, bs: [] }).bs.push(x.b); });
    Object.values(byA).forEach(x => out.push(`<b>${x.bs.map(b => esc(b.t.name)).join('、')}</b> 用 <b>${esc(x.a.t.name)}</b> 的试验药（${esc(drugName(x.drug))}）做对照：上一代的试验组成了下一代的标杆。`));
    return out.slice(0, 4);
  }

  function slideCompare(s) {
    const g = s.g, rows = sortRows(g), E = g.E, u = unitShort(g.unit), notes = notesOf(g, rows);
    const rh = Math.max(44, Math.min(80, Math.floor((500 - notes.length * 30) / rows.length)));
    const hasHR = rows.some(r => r.e.hr != null);
    // 中位数轴
    const vals = rows.flatMap(r => [mag(g, r.e.arm), mag(g, r.e.control)]).filter(v => v != null);
    const anyNR = rows.some(r => r.e.arm_nr);
    const nt = niceTicks(Math.min(0, ...vals), Math.max(1, ...vals) * (anyNR ? 1.15 : 1.02));
    const DW = hasHR ? 478 : 1084, L = 12, R = 76, xs = v => L + (v - nt.min) / (nt.max - nt.min) * (DW - L - R);
    // HR 轴（对数）
    const hv = rows.flatMap(r => [r.e.hr, r.e.ci_lo, r.e.ci_hi]).filter(v => v != null && v > 0);
    const lo = Math.min(0.15, ...hv) * 0.9, hi = Math.max(1.3, ...hv) * 1.05, FW = 380;
    const xf = v => 12 + (Math.log(v) - Math.log(lo)) / (Math.log(hi) - Math.log(lo)) * (FW - 24);
    const gridD = nt.ticks.map(t => `<line x1="${xs(t)}" x2="${xs(t)}" y1="0" y2="${rh}" stroke="rgba(148,188,226,.07)"/>`).join('');
    const body = rows.map(r => {
      const e = r.e, t = r.t, y = rh / 2;
      const ca = mag(g, e.arm), cc = mag(g, e.control);
      let dd = gridD;
      if (cc != null && (ca != null || e.arm_nr)) {
        const xa = e.arm_nr ? DW - R + 8 : xs(ca);
        dd += `<line x1="${xs(cc)}" x2="${xa}" y1="${y}" y2="${y}" stroke="rgba(148,188,226,.38)" stroke-width="3"/>`;
      }
      if (cc != null) dd += `<circle cx="${xs(cc)}" cy="${y}" r="8" fill="#0a1422" stroke="var(--ctl)" stroke-width="3"/>` + (ca != null && xs(cc) - xs(ca) < -48 || e.arm_nr ? `<text x="${xs(cc) - 14}" y="${y + 5}" text-anchor="end" font-size="14" fill="var(--ink-2)" font-family="var(--f-num)">${fmt(e.control)}</text>` : '');
      if (e.arm_nr) dd += `<path d="M${DW - R - 6},${y - 10} L${DW - R + 12},${y} L${DW - R - 6},${y + 10} Z" fill="var(--arm)"/><text x="${DW - R + 18}" y="${y + 5}" font-size="15" fill="var(--ink)">未达到</text>`;
      else if (ca != null) dd += `<circle cx="${xs(ca)}" cy="${y}" r="10" fill="var(--arm)" stroke="#0a1422" stroke-width="2"/><text x="${xs(ca) + 16}" y="${y + 6}" font-size="17" fill="var(--ink)" font-family="var(--f-num)" font-weight="600">${fmt(e.arm)}</text>`;
      if (ca == null && cc == null && !e.arm_nr) dd += `<text x="${DW / 2}" y="${y + 5}" text-anchor="middle" font-size="14" fill="var(--ink-3)">未报告中位数</text>`;
      let ff = `<line x1="${xf(1)}" x2="${xf(1)}" y1="0" y2="${rh}" stroke="var(--axis)" stroke-dasharray="4 4"/>`;
      if (e.hr != null) {
        if (e.ci_lo != null && e.ci_hi != null) ff += `<line x1="${xf(e.ci_lo)}" x2="${xf(e.ci_hi)}" y1="${y}" y2="${y}" stroke="var(--arm)" stroke-width="2.5"/>`;
        ff += `<rect x="${xf(e.hr) - 7}" y="${y - 7}" width="14" height="14" rx="3" fill="var(--arm)" stroke="#0a1422" stroke-width="2"/>`;
      } else ff += `<text x="${FW / 2}" y="${y + 5}" text-anchor="middle" font-size="14" fill="var(--ink-3)">未报告 HR</text>`;
      const st = TST[t.status] || {};
      return `<div class="row" data-tip="${t.i}|${esc(g.ep)}">
        <div class="cell nm"><b>${esc(t.name)}${st.id && st.id !== 'positive' ? ` <span class="st" style="color:${esc(st.color || '#8b98a8')}">${esc(st.name)}</span>` : ''}</b><small>${esc(armsText(t))} <em>vs</em> ${esc(t.comparator || '—')}</small></div>
        <div class="cell"><svg width="${DW}" height="${rh}">${dd}</svg></div>
        ${hasHR ? `<div class="cell"><svg width="${FW}" height="${rh}">${ff}</svg></div>
        <div class="cell val">${e.hr != null ? `${trim(e.hr)}${e.ci_lo != null ? `<small>（${trim(e.ci_lo)}–${trim(e.ci_hi)}）</small>` : ''}` : '—'}</div>` : ''}</div>`;
    }).join('');
    const ftk = [0.1, 0.25, 0.5, 1, 2].filter(v => v >= lo && v <= hi);
    const axis = `<div class="cell ax"></div>
      <div class="cell ax">${nt.ticks.map(t => `<span style="left:${xs(t)}px">${fmt(g.low ? -t : t)}</span>`).join('')}</div>
      ${hasHR ? `<div class="cell ax">${ftk.map(v => `<span style="left:${xf(v)}px">${v}</span>`).join('')}</div><div class="cell ax"></div>` : ''}`;
    const epTitle = g.low ? `${esc(E.name)}（越往右降得越多）` : `中位 ${esc(E.id)}（${esc(u || '数值')}）`;
    const inner = `<div class="s-title">${esc(where(g))} · ${esc(E.id)}${E.name && E.name !== E.id ? `<span style="font-size:26px;color:var(--ink-2);margin-left:14px">${esc(E.name)}</span>` : ''}</div>
      <div class="s-head">${headline(g, rows)}</div>
      <div class="s-body">
        <div class="legend"><span><i class="ctl"></i>对照组</span><span><i class="arm"></i>试验组</span>${hasHR ? '<span><i class="ci"></i>风险比与 95% 置信区间</span><span style="color:var(--ink-3)">每一行 = 一项试验，左右两图同一行对齐</span>' : '<span style="color:var(--ink-3)">每一行 = 一项试验；这一组没有报告风险比</span>'}</div>
        <div class="cmp" style="--rh:${rh}px;${hasHR ? '' : 'grid-template-columns:330px 1084px'}">
          <div class="hd">试验 · 试验药 vs 对照</div><div class="hd">${epTitle}</div>${hasHR ? '<div class="hd">HR（对数刻度；竖线 = 1，越左越好）</div><div class="hd r">HR（95% CI）</div>' : ''}
          ${body}${axis}
        </div>
        <div class="notes">${notes.map(x => `<p>${x}</p>`).join('')}</div>
      </div>`;
    return shell(s, inner, { src: srcLine(rows) });
  }

  /* 标杆线：横轴 = 公布时间，纵轴 = 中位数；每项试验一根“蜡烛”（对照 → 试验组），虚线弧 = 接力 */
  function slideRelay(s) {
    const g = s.g, E = g.E, u = unitShort(g.unit);
    const rows = g.rows.filter(r => r.t.yr != null && (r.e.arm != null || r.e.arm_nr || r.e.control != null)).sort((a, b) => a.t.yr - b.t.yr);
    const W = 1456, H = 520, L = 70, R = 40, T = 40, B = 50;
    // 横轴按公布先后等距排列（日期写在每根蜡烛下面），时间挨得近的试验也不会挤在一起
    const slot = (W - L - R) / Math.max(1, rows.length), xi = new Map(rows.map((r, k) => [r, L + slot * (k + 0.5)]));
    const vals = rows.flatMap(r => [mag(g, r.e.arm), mag(g, r.e.control)]).filter(v => v != null);
    const anyNR = rows.some(r => r.e.arm_nr);
    const nt = niceTicks(Math.min(0, ...vals), Math.max(1, ...vals) * (anyNR ? 1.18 : 1.08));
    const Y = v => T + (1 - (v - nt.min) / (nt.max - nt.min)) * (H - T - B);
    const topY = T - 8;
    let svg = `<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="var(--ink)"/></marker></defs>`;
    nt.ticks.forEach(t => { svg += `<line x1="${L}" x2="${W - R}" y1="${Y(t)}" y2="${Y(t)}" stroke="rgba(148,188,226,.08)"/><text class="tk" x="${L - 10}" y="${Y(t) + 4}" text-anchor="end">${fmt(g.low ? -t : t)}</text>`; });
    rows.forEach(r => { svg += `<text class="tk" x="${xi.get(r)}" y="${H - B + 22}" text-anchor="middle">${r.t.approx ? '约 ' : ''}${esc((r.t.date || '').slice(0, 7))}</text>`; });
    svg += `<line x1="${L}" x2="${W - R}" y1="${H - B}" y2="${H - B}" stroke="var(--axis)"/>`;
    svg += `<text class="tk" x="${L}" y="${T - 18}">${g.low ? esc(E.name) + '（降幅）' : '中位 ' + esc(E.id) + '（' + esc(u) + '）'}</text>`;
    // 标杆线：截至每个时间点已报告的最好试验组
    let run = null; const pts = [];
    rows.forEach(r => { const v = r.e.arm_nr ? null : mag(g, r.e.arm); if (v != null && (run == null || v > run)) run = v; if (run != null) pts.push([xi.get(r), Y(run)]); });
    if (pts.length > 1) svg += `<path d="${pts.map((p, k) => (k ? `H${p[0]} V${p[1]}` : `M${p[0]},${p[1]}`)).join(' ')}" fill="none" stroke="rgba(132,185,243,.75)" stroke-width="2"/>`;
    // 接力弧
    const pos = new Map();
    rows.forEach(r => {
      const x = xi.get(r), ya = r.e.arm_nr ? topY : r.e.arm != null ? Y(mag(g, r.e.arm)) : null, yc = r.e.control != null ? Y(mag(g, r.e.control)) : null;
      pos.set(r, { x, ya, yc });
    });
    const labeled = new Set();
    g.relays.forEach(rl => {
      const A = pos.get(rl.a), Bp = pos.get(rl.b);
      if (!A || !Bp || A.ya == null || Bp.yc == null) return;
      const lk = rl.a.t.i + '|' + rl.drug, bs = g.relays.filter(x => x.a === rl.a && x.drug === rl.drug).map(x => x.b.t.name);
      const mx = (A.x + Bp.x) / 2, my = Math.min(A.ya, Bp.yc) - 60 - Math.abs(Bp.x - A.x) * 0.08;
      const P = k => [(1 - k) * (1 - k) * A.x + 2 * (1 - k) * k * mx + k * k * (Bp.x - 6), (1 - k) * (1 - k) * A.ya + 2 * (1 - k) * k * my + k * k * (Bp.yc - 4)];
      const lp = P(0.5);
      svg += `<path d="M${A.x},${A.ya} Q${mx},${my} ${Bp.x - 6},${Bp.yc - 4}" fill="none" stroke="var(--ink)" stroke-width="2" stroke-dasharray="6 6" marker-end="url(#ah)" opacity=".85"/>`;
      if (!labeled.has(lk)) { labeled.add(lk); svg += `<text class="rl" x="${lp[0]}" y="${lp[1] - 12}" text-anchor="middle">${esc(drugName(rl.drug))} → 成为 ${bs.map(esc).join('、')} 的对照</text>`; }
    });
    // 蜡烛
    const placed = [];
    rows.forEach(r => {
      const p = pos.get(r), e = r.e;
      if (p.yc != null && p.ya != null) svg += `<line x1="${p.x}" x2="${p.x}" y1="${p.yc}" y2="${p.ya}" stroke="rgba(148,188,226,.4)" stroke-width="3"/>`;
      if (p.yc != null) svg += `<circle cx="${p.x}" cy="${p.yc}" r="8" fill="#0a1422" stroke="var(--ctl)" stroke-width="3"/>`;
      if (e.arm_nr) svg += `<path d="M${p.x - 10},${p.ya + 14} L${p.x},${p.ya - 4} L${p.x + 10},${p.ya + 14} Z" fill="var(--arm)"/>`;
      else if (p.ya != null) svg += `<circle cx="${p.x}" cy="${p.ya}" r="10" fill="var(--arm)" stroke="#0a1422" stroke-width="2"/>`;
      // 标签：避开已放的标签
      let ly = (p.ya != null ? p.ya : p.yc) - 22;
      for (let k = 0; k < 8 && placed.some(q => Math.abs(q[0] - p.x) < 120 && Math.abs(q[1] - ly) < 34); k++) ly -= 34;
      placed.push([p.x, ly]);
      svg += `<text class="lb" x="${p.x}" y="${ly - 14}" text-anchor="middle">${esc(r.t.name)}</text><text class="vl" x="${p.x}" y="${ly + 2}" text-anchor="middle">${e.arm_nr ? '未达到' : fmt(e.arm)}${e.control != null ? ' vs ' + fmt(e.control) : ''}</text>`;
      svg += `<rect class="hit" x="${p.x - 24}" y="${Math.min(p.ya ?? p.yc, p.yc ?? p.ya) - 16}" width="48" height="${Math.abs((p.yc ?? p.ya) - (p.ya ?? p.yc)) + 32}" data-tip="${r.t.i}|${esc(g.ep)}"/>`;
    });
    const first = rows.find(r => r.e.arm != null), bestR = best(g, rows);
    const head = g.relays.length
      ? `后来的试验把前一代的试验药放进对照组：${uniq(g.relays.map(x => `<b>${esc(x.b.t.name)}</b> 对照 <b>${esc(drugName(x.drug))}</b>`)).join('，')}。`
      : first && bestR ? `已报告的最好中位 ${esc(E.id)}：从 <b>${esc(first.t.name)}</b> 的 ${fmt(first.e.arm)}${unitTxt(g.unit)} 到 <b>${esc(bestR.t.name)}</b> 的 ${fmt(bestR.e.arm)}${unitTxt(g.unit)}。` : '按公布时间排列。';
    const inner = `<div class="s-title">${esc(where(g))} · ${esc(E.id)} 的标杆线</div><div class="s-head">${head}</div>
      <div class="s-body"><div class="legend"><span><i class="ctl"></i>对照组</span><span><i class="arm"></i>试验组</span><span><i class="front"></i>当时已报告的最好试验组</span>${g.relays.length ? '<span><i class="relay"></i>接力：后一项试验的对照是前一项的试验药</span>' : ''}</div>
      <div class="chart"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">${svg}</svg></div></div>`;
    return shell(s, inner, { src: srcLine(rows) + (rows.some(r => r.t.approx) ? ' · 部分日期取自研究记录（约）' : '') });
  }

  /* 散点：横轴 HR（越往右越低），纵轴 绝对差（试验组 − 对照组） */
  function slideScatter(s) {
    const g = s.g, E = g.E, u = unitShort(g.unit);
    const rows = g.rows.filter(r => r.e.arm != null && r.e.control != null && r.e.hr != null);
    const W = 1456, H = 540, L = 80, R = 60, T = 30, B = 60;
    const gain = r => mag(g, r.e.arm) - mag(g, r.e.control);
    const hs = rows.map(r => r.e.hr), lo = Math.min(...hs) * 0.85, hi = Math.max(...hs) * 1.15;
    const nt = niceTicks(Math.min(0, ...rows.map(gain)), Math.max(...rows.map(gain)) * 1.15);
    const X = v => L + (Math.log(hi) - Math.log(v)) / (Math.log(hi) - Math.log(lo)) * (W - L - R), Y = v => T + (1 - (v - nt.min) / (nt.max - nt.min)) * (H - T - B);
    let svg = '';
    nt.ticks.forEach(t => { svg += `<line x1="${L}" x2="${W - R}" y1="${Y(t)}" y2="${Y(t)}" stroke="rgba(148,188,226,.08)"/><text class="tk" x="${L - 10}" y="${Y(t) + 4}" text-anchor="end">${fmt(t)}</text>`; });
    const xt = hi / lo < 2.2 ? Array.from({ length: 40 }, (_, k) => +(0.05 * (k + 1)).toFixed(2)) : [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1, 1.2];
    xt.filter(v => v >= lo && v <= hi).forEach(v => { svg += `<line x1="${X(v)}" x2="${X(v)}" y1="${T}" y2="${H - B}" stroke="rgba(148,188,226,.06)"/><text class="tk" x="${X(v)}" y="${H - B + 22}" text-anchor="middle">${v}</text>`; });
    svg += `<text class="tk" x="${W - R}" y="${H - B + 46}" text-anchor="end">HR → 越往右越低（相对获益越大）</text><text class="tk" x="${L}" y="${T - 10}">${g.low ? '降幅差' : '中位数差'}（${esc(u)}，试验组 − 对照组）</text>`;
    const placed = [];
    rows.slice().sort((a, b) => (b.t.n || 0) - (a.t.n || 0)).forEach(r => {
      const x = X(r.e.hr), y = Y(gain(r)), rr = 8 + Math.sqrt(r.t.n || 100) / 3;
      svg += `<circle cx="${x}" cy="${y}" r="${rr}" fill="rgba(51,140,237,.55)" stroke="var(--arm)" stroke-width="2"/>`;
      let ly = y - rr - 10;
      for (let k = 0; k < 6 && placed.some(q => Math.abs(q[0] - x) < 130 && Math.abs(q[1] - ly) < 22); k++) ly -= 22;
      placed.push([x, ly]);
      svg += `<text class="lb" x="${x}" y="${ly}" text-anchor="middle">${esc(r.t.name)}</text><circle class="hit" cx="${x}" cy="${y}" r="${rr + 8}" data-tip="${r.t.i}|${esc(g.ep)}"/>`;
    });
    const inner = `<div class="s-title">${esc(where(g))} · 相对获益 × 绝对获益</div>
      <div class="s-head">越往右，HR 越低；越往上，试验组比对照组多出的${g.low ? '降幅' : '中位数'}越大。圆的大小 = 入组人数。</div>
      <div class="s-body"><div class="chart"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">${svg}</svg></div>
      <div class="notes"><p>HR 相近的两项试验，绝对差可能差很多——它还取决于对照组本身的中位数。对照组、人群不同，位置只作参考。</p></div></div>`;
    return shell(s, inner, { src: srcLine(rows) });
  }

  const epLine = e => {
    const ab = e.arm_nr ? `未达到${e.control != null ? ' vs ' + fmt(e.control) : ''}` : e.arm != null ? `${fmt(e.arm)}${e.control != null ? ' vs ' + fmt(e.control) : ''}${unitTxt(e.unit)}` : '';
    const hr = e.hr != null ? `HR ${trim(e.hr)}${e.ci_lo != null ? `（${trim(e.ci_lo)}–${trim(e.ci_hi)}）` : ''}` : '';
    return [ab, hr].filter(Boolean).join(' · ');
  };
  function slideCards(s) {
    const html = s.items.map(({ t, list }) => {
      const st = TST[t.status] || {};
      return `<div class="card" data-tip="${t.i}|${esc(list[0].g.ep)}"><h4>${esc(t.name)}<span class="st" style="color:${esc(st.color || '#8b98a8')}">${esc(st.name || t.status)}</span></h4>
        <div class="meta">${esc(armsText(t))} vs ${esc(t.comparator || '—')}<br>${esc(where({ dis: t.dis, sub: t.sub, setting: t.setting }))}${t.n ? ` · n=${t.n}` : ''}${t.date ? ` · ${t.approx ? '约 ' : ''}${esc(t.date.slice(0, 7))}` : ''}</div>
        <div class="res">${list.map(x => `<div><b>${esc(x.g.E.id)}</b><span>${esc(epLine(x.e))}</span></div>`).join('')}</div></div>`;
    }).join('');
    return shell(s, `<div class="s-title">${esc(s.title)}</div><div class="s-head">这些试验在同一疾病、分型、治疗线、终点下暂时没有第二项有结果的试验；补齐后会自动生成对比页。</div>
      <div class="s-body"><div class="cards">${html}</div></div>`, { src: srcLine(s.items.map(x => ({ t: x.t }))) });
  }

  function slideMethod(s) {
    const shown = TR.filter(t => t.eps.some(hasVal));
    const conf = {}; shown.forEach(t => { conf[t.conf || 'C'] = (conf[t.conf || 'C'] || 0) + 1; });
    const nSrc = uniq(shown.flatMap(t => (t.sources || []).map(x => x.url))).length;
    return shell(s, `<div class="s-title">怎么读 · 数据从哪里来</div>
      <div class="s-body"><div class="method">
        <div><h4>可比的范围</h4><p>只把<b>同一疾病、同一分型、同一治疗线、同一终点</b>的试验放在一页。人群、对照组、分析时点不同的地方，页面会写出来；这些数只能并排看，不能直接排名。</p></div>
        <div><h4>图怎么读</h4><ul><li>空心圈 = 对照组，实心点 = 试验组，横线越长差距越大。</li><li>风险比（HR）用对数刻度，竖线是 1，越往左越好；横线是 95% 置信区间。</li><li>箭头 = 中位数尚未达到。标杆线 = 截至当时已报告的最好试验组；虚线弧 = 后一项试验拿前一项的试验药做对照。</li></ul></div>
        <div><h4>数据来源</h4><p>${shown.length} 项试验、${nSrc} 条来源（期刊论文、会议摘要、公司公告、监管文件）。可信度：${Object.entries(conf).map(([k, n]) => `${esc(k)} 级 ${n} 项`).join('，')}。每个数都只抄原文，不换算、不估算；链接见总表。</p></div>
        <div><h4>怎么补数据</h4><p><code>python3 pyr.py brief-trials 疾病…</code> 生成调研任务书 → 填好的表用 <code>python3 pyr.py import-trials 结果.csv</code> 导入（逐行核对）→ 重新构建，这里自动出现新的对比页。</p></div>
      </div></div>`, { kick: '说明' });
  }

  /* ---------- 幻灯片放映 ---------- */
  const stage = $('#stage');
  function fit() {
    const el = stage.firstElementChild; if (!el) return;
    const r = $('#stageWrap').getBoundingClientRect(), pad = document.fullscreenElement ? 0 : 36;
    const s = Math.max(0.1, Math.min((r.width - pad) / 1600, (r.height - pad) / 900));
    stage.style.width = 1600 * s + 'px'; stage.style.height = 900 * s + 'px'; el.style.transform = `scale(${s})`;
  }
  function go(n, push = true) {
    n = Math.max(0, Math.min(S.slides.length - 1, n));
    S.slide = n;
    const s = S.slides[n];
    stage.innerHTML = renderSlide(s);
    fit();
    $('#pg').textContent = `${n + 1} / ${S.slides.length}`;
    $$('.th').forEach(b => b.classList.toggle('on', +b.dataset.go === n));
    const on = $(`.th[data-go="${n}"]`); if (on) on.scrollIntoView({ block: 'nearest' });
    $('#toWorld').hidden = !s.g;
    if (push) setHash('s=' + encodeURIComponent(s.key));
  }
  function renderThumbs() {
    let ch = null, h = '';
    S.slides.forEach(s => {
      if (s.ch !== ch && s.type === 'chapter') { h += `<div class="th-ch">${esc(s.ch)}</div>`; }
      ch = s.type === 'chapter' ? s.ch : ch;
      if (s.type === 'chapter') return;
      h += `<button class="th" data-go="${s.n}"><i>${s.n + 1}</i><span><b>${esc(s.title)}</b><small>${esc(s.sub || '')}</small></span></button>`;
    });
    $('#thumbs').innerHTML = h;
  }

  /* ---------- 提示框 ---------- */
  const tip = $('#tip');
  function tipHtml(i, ep) {
    const t = TR[i]; const e = t.eps.find(x => epKey(x.name) === ep) || t.eps.find(hasVal) || {};
    const st = TST[t.status] || {};
    return `<b>${esc(t.name)}</b>${t.nct ? ` <span class="v">${esc(t.nct)}</span>` : ''}<br>${esc(armsText(t))} vs ${esc(t.comparator || '—')}<br>
      ${t.population ? esc(t.population) + '<br>' : ''}${esc(where({ dis: t.dis, sub: t.sub, setting: t.setting }))} · ${esc((TPH[t.phase] || {}).name || t.phase || '')}${t.n ? ' · n=' + t.n : ''}<br>
      <span class="v">${esc(epKey(e.name))} ${esc(epLine(e))}</span>${e.note ? `<br>${esc(e.note)}` : ''}<br>${esc(st.name || '')} · ${t.date ? (t.approx ? '约 ' : '') + esc(t.date) : '日期不详'} · 可信度 ${esc(t.conf || 'C')}`;
  }
  document.addEventListener('mousemove', ev => {
    const el = ev.target.closest && ev.target.closest('[data-tip]');
    if (!el || S.mode === 'world') { if (S.mode !== 'world') tip.hidden = true; return; }
    const [i, ep] = el.dataset.tip.split('|');
    tip.innerHTML = tipHtml(+i, ep); tip.hidden = false;
    const w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.min(innerWidth - w - 10, ev.clientX + 16) + 'px'; tip.style.top = Math.min(innerHeight - h - 10, ev.clientY + 14) + 'px';
  });

  /* ---------- 总表 ---------- */
  const TCOLS = [['dis', '疾病'], ['grp', '分型 · 治疗线'], ['ep', '终点'], ['name', '试验'], ['arms', '试验药'], ['comp', '对照'], ['pop', '人群'],
    ['arm', '试验组'], ['ctl', '对照组'], ['hr', 'HR（95% CI）'], ['date', '公布'], ['n', 'n'], ['conf', '可信度'], ['src', '来源'], ['go', '']];
  function tableRows() {
    return GROUPS.filter(g => !S.dis || g.dis === S.dis).flatMap(g => g.rows.map(r => ({ g, t: r.t, e: r.e })));
  }
  function renderTable() {
    const rows = tableRows(), k = S.tblSort.k, dir = S.tblSort.asc ? 1 : -1;
    const val = x => ({ dis: disName(x.g.dis), grp: where(x.g), ep: x.g.E.id, name: x.t.name, arms: armsText(x.t), comp: x.t.comparator || '', pop: x.t.population || '',
      arm: x.e.arm_nr ? 1e9 : (x.e.arm == null ? -1e9 : x.e.arm), ctl: x.e.control == null ? -1e9 : x.e.control, hr: x.e.hr == null ? 9 : x.e.hr, date: x.t.date || '', n: x.t.n || 0, conf: x.t.conf || 'C' }[k]);
    rows.sort((a, b) => { const va = val(a), vb = val(b); return (typeof va === 'number' ? va - vb : String(va).localeCompare(String(vb), 'zh')) * dir; });
    const cmpKey = x => S.slides.find(s => s.g === x.g && s.type === 'compare');
    $('#tbl').innerHTML = `<thead><tr>${TCOLS.map(([c, n]) => `<th data-sort="${c}" class="${c === k ? 'sorted' + (S.tblSort.asc ? ' asc' : '') : ''}">${n}</th>`).join('')}</tr></thead><tbody>${rows.map(x => {
      const e = x.e, t = x.t, cs = cmpKey(x);
      return `<tr data-tip="${t.i}|${esc(x.g.ep)}"><td>${esc(disName(x.g.dis))}</td><td>${esc(where(x.g))}</td><td>${esc(x.g.E.id)}${e.primary ? ' · 主要' : ''}</td><td><b>${esc(t.name)}</b>${t.nct ? `<br><span class="num" style="color:var(--ink-3)">${esc(t.nct)}</span>` : ''}</td>
        <td>${esc(armsText(t))}</td><td>${esc(t.comparator || '')}</td><td>${esc(t.population || '')}</td>
        <td class="n">${e.arm_nr ? '未达到' : fmt(e.arm)}${e.arm != null || e.arm_nr ? unitTxt(e.unit) : ''}</td><td class="n">${e.control != null ? fmt(e.control) + unitTxt(e.unit) : '—'}</td>
        <td class="n">${e.hr != null ? trim(e.hr) + (e.ci_lo != null ? `（${trim(e.ci_lo)}–${trim(e.ci_hi)}）` : '') : '—'}</td><td class="n">${t.date ? (t.approx ? '约 ' : '') + esc(t.date.slice(0, 7)) : ''}</td><td class="n">${t.n || ''}</td><td>${esc(t.conf || 'C')}</td>
        <td>${(t.sources || []).map((s, k2) => `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(host(s.url) || '链接' + (k2 + 1))}</a>`).join('<br>')}</td>
        <td>${cs ? `<button class="go" data-goslide="${cs.n}">看对比页 →</button>` : ''}</td></tr>`;
    }).join('')}</tbody>`;
    $('#tblNote').textContent = `${rows.length} 个终点 · 点表头排序`;
  }

  /* ---------- 三维世界 ---------- */
  let W = null;
  function lanesForWorld() {
    const dlist = S.dis ? [S.dis] : DIS_ORDER;
    const out = [];
    dlist.forEach(d => GROUPS.filter(g => g.dis === d).sort(groupSort).forEach(g => out.push(g)));
    return out;
  }
  function textSprite(lines, opt) {
    const T3 = window.THREE, dpr = 2, pad = (opt.pad == null ? 10 : opt.pad) * dpr;
    const c = document.createElement('canvas'), x = c.getContext('2d');
    const fonts = lines.map(l => `${l.w || 500} ${l.s * dpr}px "Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif`);
    let w = 0; lines.forEach((l, k) => { x.font = fonts[k]; w = Math.max(w, x.measureText(l.t).width); });
    const h = lines.reduce((a, l) => a + l.s * 1.35 * dpr, 0);
    c.width = Math.ceil(w + pad * 2); c.height = Math.ceil(h + pad * 2);
    if (opt.bg) { x.fillStyle = opt.bg; const r = 8 * dpr; x.beginPath(); x.moveTo(r, 0); x.arcTo(c.width, 0, c.width, c.height, r); x.arcTo(c.width, c.height, 0, c.height, r); x.arcTo(0, c.height, 0, 0, r); x.arcTo(0, 0, c.width, 0, r); x.fill(); }
    let y = pad; lines.forEach((l, k) => { x.font = fonts[k]; x.fillStyle = l.c || '#e8eef6'; x.textBaseline = 'top'; x.textAlign = opt.align || 'center';
      x.fillText(l.t, opt.align === 'left' ? pad : opt.align === 'right' ? c.width - pad : c.width / 2, y); y += l.s * 1.35 * dpr; });
    const tex = new T3.CanvasTexture(c); tex.minFilter = T3.LinearFilter;
    const m = new T3.SpriteMaterial({ map: tex, transparent: true, depthWrite: false, depthTest: opt.depthTest !== false });
    const sp = new T3.Sprite(m); const k = opt.scale || 0.03;
    sp.scale.set(c.width * k / dpr, c.height * k / dpr, 1);
    sp.center.set(opt.cx == null ? 0.5 : opt.cx, opt.cy == null ? 0 : opt.cy);
    return sp;
  }
  function initWorld() {
    if (W) { W.resize(); return; }
    const T3 = window.THREE;
    if (!T3 || !T3.OrbitControls) { $('#wfallback').hidden = false; return; }
    const hostEl = $('#wcanvas');
    const renderer = new T3.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
    hostEl.appendChild(renderer.domElement);
    const scene = new T3.Scene(); scene.background = new T3.Color(0x050b16); scene.fog = new T3.Fog(0x050b16, 140, 380);
    const camera = new T3.PerspectiveCamera(42, 1, 0.5, 1200);
    const controls = new T3.OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true; controls.dampingFactor = 0.08; controls.maxPolarAngle = Math.PI * 0.48; controls.minDistance = 8; controls.maxDistance = 420;
    scene.add(new T3.AmbientLight(0xffffff, 0.55));
    const dl = new T3.DirectionalLight(0xffffff, 0.75); dl.position.set(-40, 90, 70); scene.add(dl);
    scene.add(new T3.HemisphereLight(0x8fb6ff, 0x050b16, 0.35));
    const root = new T3.Group(); scene.add(root);
    W = { T3, renderer, scene, camera, controls, root, picks: [], lanes: [], anim: null, hover: null, running: false };
    W.resize = () => { const r = hostEl.getBoundingClientRect(); renderer.setSize(r.width, r.height); camera.aspect = r.width / Math.max(1, r.height); camera.updateProjectionMatrix(); };
    window.addEventListener('resize', () => { if (S.mode === 'world') W.resize(); });
    const ray = new T3.Raycaster(), mouse = new T3.Vector2();
    const pick = ev => {
      const r = renderer.domElement.getBoundingClientRect();
      mouse.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
      ray.setFromCamera(mouse, camera);
      const hit = ray.intersectObjects(W.picks, false)[0];
      return hit ? hit.object : null;
    };
    renderer.domElement.addEventListener('mousemove', ev => {
      const o = pick(ev);
      if (W.hover && W.hover !== o) { W.hover.material.emissiveIntensity = W.hover.userData.ei; W.hover = null; }
      if (o) {
        o.material.emissiveIntensity = 0.9; W.hover = o; renderer.domElement.style.cursor = 'pointer';
        tip.innerHTML = tipHtml(o.userData.t.i, o.userData.g.ep); tip.hidden = false;
        const w = tip.offsetWidth, h = tip.offsetHeight;
        tip.style.left = Math.min(innerWidth - w - 10, ev.clientX + 16) + 'px'; tip.style.top = Math.min(innerHeight - h - 10, ev.clientY + 14) + 'px';
      } else { renderer.domElement.style.cursor = ''; tip.hidden = true; }
    });
    renderer.domElement.addEventListener('mouseleave', () => { tip.hidden = true; });
    let down = null;
    renderer.domElement.addEventListener('pointerdown', ev => { down = [ev.clientX, ev.clientY]; });
    renderer.domElement.addEventListener('pointerup', ev => {
      if (!down || Math.hypot(ev.clientX - down[0], ev.clientY - down[1]) > 5) return;
      const o = pick(ev); if (o) { if (W.focus !== o.userData.g.key) { flyLane(o.userData.g); setHash('w=' + encodeURIComponent(o.userData.g.key)); } openCard(o.userData.t, o.userData.g); }
    });
    buildWorld();
    W.resize();
    loop();
  }
  function disposeGroup(gp) {
    gp.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) { if (o.material.map) o.material.map.dispose(); o.material.dispose(); } });
    while (gp.children.length) gp.remove(gp.children[0]);
  }
  function buildWorld() {
    const T3 = W.T3, root = W.root;
    disposeGroup(root); W.picks = []; W.lanes = [];
    const lanes = lanesForWorld();
    const yrs = lanes.flatMap(g => g.rows.map(r => r.t.yr)).filter(v => v != null);
    const Y0 = Math.floor(Math.min(...yrs)) - 0.6, Y1 = Math.ceil(Math.max(...yrs)) + 0.4, YW = 7.5;
    const X = yv => (yv - Y0) * YW, xUnknown = X(Y1 + 1.2);
    const LANE = 7.5, CH_GAP = 9, HMAX = 9;
    let z = 0, lastDis = null;
    const armMat = () => new T3.MeshStandardMaterial({ color: 0x338ced, emissive: 0x338ced, emissiveIntensity: 0.22, roughness: 0.45, metalness: 0.1 });
    const ctlMat = () => new T3.MeshStandardMaterial({ color: 0xe76624, emissive: 0xe76624, emissiveIntensity: 0.12, roughness: 0.6, transparent: true, opacity: 0.62 });
    const xEnd = Math.max(X(Y1), xUnknown) + 4;
    // 年份刻度
    for (let yv = Math.ceil(Y0); yv <= Y1; yv++) {
      const sp = textSprite([{ t: String(yv), s: 22, w: 600, c: '#6f8197' }], { scale: 0.045, cy: 0.5 });
      sp.position.set(X(yv), 0.1, -6); root.add(sp);
    }
    if (lanes.some(g => g.rows.some(r => r.t.yr == null))) { const sp = textSprite([{ t: '日期不详', s: 20, c: '#6f8197' }], { scale: 0.045, cy: 0.5 }); sp.position.set(xUnknown, 0.1, -6); root.add(sp); }
    const laneZ = new Map();
    lanes.forEach(g => {
      if (g.dis !== lastDis) {
        if (lastDis != null) z += CH_GAP;
        const ch = textSprite([{ t: disName(g.dis), s: 34, w: 700, c: '#f0b45a' }], { scale: 0.06, cx: 0, cy: 0.5, align: 'left' });
        ch.position.set(xEnd + 0.5, 0.2, z); ch.userData.role = 'chapter'; root.add(ch);
        lastDis = g.dis; z += 3.5;
      }
      laneZ.set(g, z);
      const lg = new T3.Group(); lg.userData.lane = g.key; root.add(lg);
      // 跑道
      const strip = new T3.Mesh(new T3.PlaneGeometry(xEnd + 2, LANE * 0.78), new T3.MeshBasicMaterial({ color: 0x8fb6ff, transparent: true, opacity: 0.035, depthWrite: false }));
      strip.rotation.x = -Math.PI / 2; strip.position.set((xEnd + 2) / 2 - 2, 0.01, z); lg.add(strip);
      // 跑道名写在右端（左边是面板）
      const lab = textSprite([{ t: `${where(g)} · ${g.E.id}`, s: 22, w: 600 }, { t: `${g.rows.length} 项试验${g.relays.length ? ' · 有接力' : ''}`, s: 15, c: '#a9b8c9' }], { scale: 0.04, cx: 0, cy: 0.5, align: 'left' });
      lab.position.set(xEnd + 0.5, 0.6, z); lab.userData.role = 'lane'; lg.add(lab);
      // 每条跑道单独定高：本组最大值 = HMAX
      const mags = g.rows.flatMap(r => [mag(g, r.e.arm), mag(g, r.e.control)]).filter(v => v != null && v > 0);
      const mx = Math.max(1e-6, ...mags);
      const hOf = v => Math.max(0.08, (v == null ? 0 : v) / mx * HMAX);
      // 同一跑道里时间太近的往后挪，不叠在一起
      const items = g.rows.map(r => ({ r, x: r.t.yr == null ? xUnknown : X(r.t.yr) })).sort((a, b) => a.x - b.x);
      for (let k = 1; k < items.length; k++) if (items[k].x - items[k - 1].x < 3.2) items[k].x = items[k - 1].x + 3.2;
      const tops = [];
      let prevX = -1e9, lvl = 0;
      items.forEach(({ r, x }) => {
        lvl = x - prevX < 7 ? (lvl + 1) % 3 : 0; prevX = x;      // 挨得近的标签错开高度
        const e = r.e, t = r.t;
        const hc = e.control != null ? hOf(mag(g, e.control)) : null;
        const ha = e.arm_nr ? HMAX * 1.12 : e.arm != null ? hOf(mag(g, e.arm)) : null;
        const ud = { t, g, ei: 0.22 };
        if (hc != null) { const m = new T3.Mesh(new T3.BoxGeometry(1, hc, 1), ctlMat()); m.position.set(x - 0.6, hc / 2, z); m.userData = Object.assign({}, ud, { ei: 0.12 }); lg.add(m); W.picks.push(m); }
        if (ha != null) {
          const m = new T3.Mesh(new T3.BoxGeometry(1, ha, 1), armMat()); m.position.set(x + 0.6, ha / 2, z); m.userData = ud; lg.add(m); W.picks.push(m);
          if (e.arm_nr) { const cone = new T3.Mesh(new T3.ConeGeometry(0.75, 1.4, 4), armMat()); cone.position.set(x + 0.6, ha + 0.7, z); cone.rotation.y = Math.PI / 4; cone.userData = ud; lg.add(cone); W.picks.push(cone); }
          tops.push({ x: x + 0.6, y: ha + (e.arm_nr ? 1.4 : 0), v: e.arm_nr ? Infinity : mag(g, e.arm), r });
        }
        if (ha == null && hc == null) {   // 只有 HR：放一个小方块占位
          const m = new T3.Mesh(new T3.BoxGeometry(1.2, 0.3, 1.2), armMat()); m.position.set(x, 0.15, z); m.userData = ud; lg.add(m); W.picks.push(m);
        }
        // 地面圆盘：越大 = HR 越低
        if (e.hr != null && e.hr < 1.2) {
          const rad = 0.7 + Math.max(0, 1 - e.hr) * 3.2;
          const disc = new T3.Mesh(new T3.CircleGeometry(rad, 40), new T3.MeshBasicMaterial({ color: 0x338ced, transparent: true, opacity: 0.18, depthWrite: false }));
          disc.rotation.x = -Math.PI / 2; disc.position.set(x, 0.02, z); lg.add(disc);
          const ring = new T3.Mesh(new T3.RingGeometry(rad - 0.08, rad, 48), new T3.MeshBasicMaterial({ color: 0x338ced, transparent: true, opacity: 0.55, depthWrite: false }));
          ring.rotation.x = -Math.PI / 2; ring.position.set(x, 0.03, z); lg.add(ring);
        }
        const top = Math.max(ha || 0, hc || 0) + (e.arm_nr ? 1.6 : 0.4);
        const vtxt = e.arm_nr ? '未达到' : e.arm != null ? `${fmt(e.arm)}${e.control != null ? ' vs ' + fmt(e.control) : ''}${unitTxt(e.unit)}` : '';
        const sp = textSprite([{ t: t.name, s: 20, w: 700 }].concat(vtxt ? [{ t: vtxt, s: 15, c: '#a9b8c9' }] : []).concat(e.hr != null ? [{ t: 'HR ' + trim(e.hr), s: 15, c: '#84b9f3' }] : []),
          { scale: 0.035, bg: 'rgba(8,17,31,.78)', pad: 6 });
        sp.position.set(x, top + 0.3 + lvl * 2.6, z); sp.userData.role = 'full'; sp.visible = false; lg.add(sp);
        const sn = textSprite([{ t: t.name, s: 18, w: 600 }], { scale: 0.032, pad: 3 });
        sn.position.set(x, top + 0.2 + lvl * 1.2, z); sn.userData.role = 'name'; lg.add(sn);
        r._w = { x, z, ha, hc };
      });
      // 标杆线：按时间连起当时最好的试验组顶端
      let run = -Infinity; const pts = [];
      tops.sort((a, b) => a.x - b.x).forEach(p => { if (p.v > run) { run = p.v; pts.push(new T3.Vector3(p.x, p.y + 0.05, z)); } });
      if (pts.length > 1) lg.add(new T3.Line(new T3.BufferGeometry().setFromPoints(pts), new T3.LineBasicMaterial({ color: 0x84b9f3, transparent: true, opacity: 0.6 })));
      g._lg = lg;
      W.lanes.push({ g, z, x0: items.length ? items[0].x : 0, x1: items.length ? items[items.length - 1].x : 0 });
      z += LANE;
    });
    // 接力弧：同一跑道内，前一项的试验组顶端 → 后一项的对照组顶端
    lanes.forEach(g => g.relays.forEach(rl => {
      const A = rl.a._w, B = rl.b._w; if (!A || !B || A.ha == null || B.hc == null) return;
      const p0 = new T3.Vector3(A.x + 0.6, A.ha, A.z), p2 = new T3.Vector3(B.x - 0.6, B.hc, B.z);
      const mid = p0.clone().lerp(p2, 0.5); mid.y = Math.max(p0.y, p2.y) + 4;
      const curve = new T3.QuadraticBezierCurve3(p0, mid, p2);
      const geo = new T3.BufferGeometry().setFromPoints(curve.getPoints(40));
      const line = new T3.Line(geo, new T3.LineDashedMaterial({ color: 0xe8eef6, dashSize: 0.5, gapSize: 0.35, transparent: true, opacity: 0.9 }));
      line.computeLineDistances(); g._lg.add(line);
      const cone = new T3.Mesh(new T3.ConeGeometry(0.28, 0.8, 10), new T3.MeshBasicMaterial({ color: 0xe8eef6 }));
      const tan = curve.getTangent(1); cone.position.copy(p2); cone.quaternion.setFromUnitVectors(new T3.Vector3(0, 1, 0), tan.normalize()); g._lg.add(cone);
      const lab = textSprite([{ t: `${drugName(rl.drug)} → 成为 ${rl.b.t.name} 的对照`, s: 15, c: '#e8eef6' }], { scale: 0.035, bg: 'rgba(8,17,31,.72)', pad: 5, cy: 0 });
      lab.position.copy(curve.getPoint(0.5)).add(new T3.Vector3(0, 0.4, 0)); lab.userData.role = 'full'; lab.visible = false; g._lg.add(lab);
    }));
    // 地面
    const depth = z + 12;
    const grid = new T3.GridHelper(Math.max(xEnd, depth) + 40, Math.round((Math.max(xEnd, depth) + 40) / YW), 0x1c2b40, 0x0f1a2a);
    grid.position.set(xEnd / 2, 0, depth / 2 - 6); root.add(grid);
    W.center = new T3.Vector3((xEnd + 18) / 2, 0, z / 2); W.extent = Math.max(xEnd + 18, z);
    renderLaneList();
    flyOverview(true);
  }
  function focusLane(key) {
    W.focus = key || null;
    W.root.children.forEach(lg => {
      if (lg.userData.lane == null) { if (lg.userData.role === 'chapter') lg.visible = !key; return; }
      const mine = lg.userData.lane === key, dim = key && !mine;
      lg.traverse(o => {
        if (o.isSprite) { const r = o.userData.role; o.visible = r === 'lane' ? !dim : r === 'name' ? !key : r === 'full' ? mine : true; return; }
        if (!o.material) return;
        if (o.userData.op0 == null) { o.userData.op0 = o.material.opacity; o.userData.tr0 = o.material.transparent; }
        o.material.transparent = dim ? true : o.userData.tr0; o.material.opacity = dim ? o.userData.op0 * 0.06 : o.userData.op0; o.material.needsUpdate = true;
      });
    });
  }
  function flyTo(target, eye, instant) {
    const c = W.controls, cam = W.camera;
    if (instant) { c.target.copy(target); cam.position.copy(eye); c.update(); return; }
    const t0 = performance.now(), fromT = c.target.clone(), fromE = cam.position.clone();
    W.anim = now => { const k = Math.min(1, (now - t0) / 700), s = k * k * (3 - 2 * k); c.target.lerpVectors(fromT, target, s); cam.position.lerpVectors(fromE, eye, s); if (k >= 1) W.anim = null; };
  }
  function flyOverview(instant) {
    focusLane(null);
    const T3 = W.T3, ctr = W.center, d = W.extent;
    const tgt = ctr.clone().add(new T3.Vector3(-d * 0.06, 0, 0));
    flyTo(tgt, new T3.Vector3(tgt.x - d * 0.1, d * 0.66 + 20, tgt.z + d * 0.7 + 26), instant);
  }
  function flyLane(g) {
    const L = W.lanes.find(x => x.g === g); if (!L) return;
    const T3 = W.T3, cx = (L.x0 + L.x1) / 2, span = Math.max(12, L.x1 - L.x0 + 8);
    focusLane(g.key);
    // 左边有面板：视线中心往左挪，让整条跑道落在画面右侧
    const tx = cx - span * 0.14;
    flyTo(new T3.Vector3(tx, 4.5, L.z), new T3.Vector3(tx - span * 0.06, 10 + span * 0.24, L.z + 14 + span * 0.78));
    $$('.wl').forEach(b => b.classList.toggle('on', b.dataset.lane === g.key));
  }
  function renderLaneList() {
    let last = null, h = `<button class="wl" data-lane="">全景</button>`;
    W.lanes.forEach(L => {
      if (L.g.dis !== last) { h += `<div class="wl-ch">${esc(disName(L.g.dis))}</div>`; last = L.g.dis; }
      h += `<button class="wl" data-lane="${esc(L.g.key)}">${esc(where(L.g))} · ${esc(L.g.E.id)}<small>${L.g.rows.length}</small></button>`;
    });
    $('#wlanes').innerHTML = h;
    $('#wlegend').innerHTML = `<span><i class="arm"></i>试验组（柱高 = 中位数，每条跑道单独定高）</span><span><i class="ctl"></i>对照组</span><span><i class="disc"></i>地面圆盘越大 = HR 越低</span><span><i class="relay"></i>接力：后一项的对照 = 前一项的试验药</span><span style="color:var(--ink-3)">尖顶 = 中位数尚未达到；细蓝线 = 标杆线</span>`;
  }
  function openCard(t, g) {
    const st = TST[t.status] || {};
    const cs = S.slides.find(s => s.type === 'compare' && s.g === g) || S.slides.find(s => s.type === 'cards' && s.items.some(x => x.t === t));
    const pyr = PAGES.pyramid ? `${PAGES.pyramid}#r-${encodeURIComponent(t.drug)}` : '';
    $('#wcard').innerHTML = `<button class="x" title="关闭">×</button><h3>${esc(t.name)}</h3>
      <div class="meta">${esc(armsText(t))} vs ${esc(t.comparator || '—')}<br>${t.population ? esc(t.population) + '<br>' : ''}${esc(where(g))} · ${esc((TPH[t.phase] || {}).name || '')}${t.n ? ' · n=' + t.n : ''}<br>
      <span style="color:${esc(st.color || '#8b98a8')}">${esc(st.name || '')}</span> · ${t.date ? (t.approx ? '约 ' : '') + esc(t.date) : '日期不详'} · 可信度 ${esc(t.conf || 'C')}</div>
      <div class="res">${t.eps.filter(hasVal).map(e => `<div><b>${esc(epKey(e.name))}${e.primary ? ' · 主要' : ''}</b><span>${esc(epLine(e))}</span>${e.note ? `<br><small style="color:var(--ink-3)">${esc(e.note)}</small>` : ''}</div>`).join('')}</div>
      <div class="btns">${cs ? `<button data-goslide="${cs.n}">在幻灯片里看这一组</button>` : ''}${pyr ? `<a href="${esc(pyr)}">在疾病金字塔里看 ${esc(drugName(t.drug))}</a>` : ''}</div>
      <div class="src">${(t.sources || []).map(s => `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(host(s.url) || s.url)}</a>`).join(' · ')}</div>`;
    $('#wcard').hidden = false;
  }
  function loop(now) {
    if (S.mode !== 'world') { W.running = false; return; }
    W.running = true;
    if (W.anim) W.anim(now || performance.now());
    W.controls.update(); W.renderer.render(W.scene, W.camera);
    requestAnimationFrame(loop);
  }

  /* ---------- 模式、筛选、地址 ---------- */
  function setHash(h) { try { history.replaceState(null, '', '#' + h); } catch (e) { /* 托管页可能不允许改地址 */ } }
  function setMode(m, opt = {}) {
    S.mode = m;
    $$('.modes button').forEach(b => b.classList.toggle('on', b.dataset.mode === m));
    $$('.mode').forEach(x => x.classList.toggle('on', x.id === m));
    tip.hidden = true;
    if (m === 'deck') { fit(); if (!opt.keepHash) setHash('s=' + encodeURIComponent(S.slides[S.slide].key)); }
    if (m === 'table') { renderTable(); if (!opt.keepHash) setHash('t'); }
    if (m === 'world') { initWorld(); if (W) { W.resize(); if (!W.running) loop(); } if (!opt.keepHash) setHash('w'); }
  }
  function setDis(d) {
    S.dis = d;
    const key = (S.slides[S.slide] || {}).key;
    buildDeck(); renderThumbs();
    const k = S.slides.findIndex(s => s.key === key);
    go(k >= 0 ? k : 0, S.mode === 'deck');
    if (S.mode === 'table') renderTable();
    if (W) buildWorld();
  }
  function readHash() {
    const h = decodeURIComponent((location.hash || '').replace(/^#/, ''));
    if (!h) return false;
    if (h === 't') { setMode('table', { keepHash: true }); return true; }
    if (h === 'w' || h.startsWith('w=')) { setMode('world', { keepHash: true }); const g = GROUPS.find(x => x.key === h.slice(2)); if (g && W) flyLane(g); return true; }
    let key = h.startsWith('s=') ? h.slice(2) : h.startsWith('g=') ? 'cmp:' + h.slice(2) : null;
    if (!key) return false;
    let k = S.slides.findIndex(s => s.key === key);
    if (k < 0 && h.startsWith('g=')) {   // 这一组只有一项试验：去它所在的卡片页
      const gk = h.slice(2), g = G[gk];
      if (g) k = S.slides.findIndex(s => s.type === 'cards' && s.items.some(x => g.rows.some(r => r.t === x.t)));
      if (k < 0 && g) k = S.slides.findIndex(s => s.key === 'ch:' + g.dis);
    }
    if (k >= 0) { setMode('deck', { keepHash: true }); go(k, false); return true; }
    return false;
  }

  function boot() {
    $('#disSel').innerHTML = `<option value="">全部（${DIS_ORDER.length}）</option>` + DIS_ORDER.map(d => `<option value="${esc(d)}">${esc(disName(d))}</option>`).join('');
    if (PAGES.pyramid) $('#toPyr').href = PAGES.pyramid; else $('#toPyr').hidden = true;
    if (PAGES.sandbox) $('#btnPrint').hidden = true;      // 在线页面的沙盒框不允许打印；看板网站和离线文件里可以
    buildDeck(); renderThumbs();
    if (!readHash()) go(0, false);
    document.addEventListener('click', ev => {
      const t = ev.target.closest('[data-go],[data-goslide],[data-mode],[data-lane],[data-sort],.wcard .x');
      if (!t) return;
      if (t.matches('.wcard .x')) { $('#wcard').hidden = true; return; }
      if (t.dataset.mode) { setMode(t.dataset.mode); return; }
      if (t.dataset.go != null) { go(+t.dataset.go); return; }
      if (t.dataset.goslide != null) { setMode('deck', { keepHash: true }); go(+t.dataset.goslide); return; }
      if (t.dataset.lane != null) { const g = GROUPS.find(x => x.key === t.dataset.lane); if (g) { flyLane(g); setHash('w=' + encodeURIComponent(g.key)); } else { flyOverview(); $$('.wl').forEach(b => b.classList.remove('on')); setHash('w'); } return; }
      if (t.dataset.sort) { const k = t.dataset.sort; if (k === 'go' || k === 'src') return; S.tblSort = { k, asc: S.tblSort.k === k ? !S.tblSort.asc : true }; renderTable(); }
    });
    $('#prev').onclick = () => go(S.slide - 1);
    $('#next').onclick = () => go(S.slide + 1);
    $('#toWorld').onclick = () => { const s = S.slides[S.slide]; setMode('world'); if (W && s.g) { flyLane(s.g); setHash('w=' + encodeURIComponent(s.g.key)); } };
    $('#disSel').onchange = e => setDis(e.target.value);
    $('#btnFull').onclick = () => { if (S.mode !== 'deck') setMode('deck'); const el = $('#stageWrap'); if (el.requestFullscreen) el.requestFullscreen().catch(() => {}); };
    document.addEventListener('fullscreenchange', () => setTimeout(fit, 50));
    $('#btnPrint').onclick = () => {
      $('#printDeck').innerHTML = S.slides.map(s => `<div class="pslide">${renderSlide(s)}</div>`).join('');
      setTimeout(() => window.print(), 60);
    };
    window.addEventListener('afterprint', () => { $('#printDeck').innerHTML = ''; });
    window.addEventListener('resize', () => { if (S.mode === 'deck') fit(); });
    window.addEventListener('hashchange', readHash);
    document.addEventListener('keydown', ev => {
      if (S.mode !== 'deck' || /INPUT|SELECT|TEXTAREA/.test((ev.target || {}).tagName || '')) return;
      if (['ArrowRight', 'PageDown', ' '].includes(ev.key)) { ev.preventDefault(); go(S.slide + 1); }
      else if (['ArrowLeft', 'PageUp'].includes(ev.key)) { ev.preventDefault(); go(S.slide - 1); }
      else if (ev.key === 'Home') go(0); else if (ev.key === 'End') go(S.slides.length - 1);
      else if (ev.key === 'f' || ev.key === 'F') $('#btnFull').click();
    });
  }
  boot();
})();
