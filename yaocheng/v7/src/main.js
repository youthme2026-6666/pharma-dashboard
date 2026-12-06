/* ===== main: mode tabs, trace chain, controls, legend, search, echo, routing, boot ===== */
function buildModesNav() {
  $('#modes').innerHTML = MODES.map((m, i) => `<button data-m="${m.id}" title="${esc(m.hint)}"><span class="k num">${i + 1}</span>${esc(m.n)}</button>`).join('');
  $('#modes').addEventListener('click', e => { const b = e.target.closest('button[data-m]'); if (b) setMode(b.dataset.m); });
}
function buildTools() {
  $('#tools').innerHTML = `<button data-v="pan" class="on">全景</button><button data-v="top">俯视</button><button data-v="side">层视</button><span class="sep"></span><button data-v="plane">拆解平面</button>`;
  $('#tools').addEventListener('click', e => {
    const b = e.target.closest('button[data-v]'); if (!b) return;
    const v = b.dataset.v;
    if (v === 'plane') { openPlane(S.sel && S.sel.k === 'frame' ? S.sel.id : null); return; }
    $$('#tools button[data-v]').forEach(x => x.classList.toggle('on', x === b));
    resetView(v === 'pan' ? null : v);
  });
}

/* ---------- trace chain (bottom bar, left) ---------- */
const crumb = (k, id, label, c) => `<button class="cb" data-k="${k}" data-id="${esc(id)}" style="--c:${c}">${esc(short(label, 12))}</button>`;
function hop(title, items, more) { return `<span class="hop"><span class="hl">${title}</span>${items.join('')}${more > 0 ? `<span class="more num">+${more}</span>` : ''}</span>`; }
function renderChain() {
  const el = $('#chain'); if (!el) return;
  const s = S.sel, R = S.rel;
  if (!s) {
    const m = S.mode;
    const txt = { overview: `${TECHS.length} 项技术 · ${MATS.length} 类物料 · ${COS.length} 家公司 · 点任一点开始追踪`, tech: '点一项技术：金线追到它消耗的物料，再追到供应商', mat: '点一类物料：向上看用到它的技术，向下看海外与国内供应商', prod: '点一家公司：上方立起它的管线金字塔', cap: '点一家公司：只留下它的交易流', talent: '点一家公司：看人从哪里来、去了哪里', policy: '点监管机构或公司：光束只留下相关政策', map: '点文章、框架、物料或公司：只留下这条映射链' }[m];
    el.innerHTML = `<span class="lbl">${esc(MODE[m].n)}</span><span class="note">${esc(txt)}</span>`;
    return;
  }
  const back = HIST.length ? `<button class="cb back" data-act="back" title="返回">←</button>` : '';
  let h = '';
  const top = (arr, n, f) => [arr.slice(0, n).map(f), Math.max(0, arr.length - n)];
  if (s.k === 'tech') {
    const t = TECH[s.id], mats = t.mt.map(x => MAT[x]), cos = [...R.cos].map(x => CO[x]).filter(Boolean);
    const [mi, mm] = top(mats, 3, m => crumb('mat', m.id, m.n, COLORS.st[m.st])), [ci, cm] = top(cos.filter(c => c.kind === 'box').concat(cos.filter(c => c.kind !== 'box')), 3, c => crumb('co', c.id, c.n, c.kind === 'box' ? boxColor(c) : c.r === 'cn' ? COLORS.cn : COLORS.ov));
    h = hop('技术', [`<button class="cb on" style="--c:${laneColor(t.ln)}">${esc(short(t.n, 14))}</button>`]) + (mats.length ? '<i class="ar">→</i>' + hop('物料', mi, mm) : '') + (cos.length ? '<i class="ar">→</i>' + hop('公司', ci, cm) : '');
  } else if (s.k === 'mat') {
    const m = MAT[s.id], tx = m.tx.map(x => TECH[x]).filter(Boolean), ov = m.sup.filter(x => x[1] === 'ov' && CO[x[0]]), cn = m.sup.filter(x => x[1] === 'cn' && CO[x[0]]);
    const [ti, tm] = top(tx, 2, t => crumb('tech', t.id, t.n, laneColor(t.ln)));
    const [oi, om] = top(ov, 2, x => crumb('co', x[0], CO[x[0]].n, COLORS.ov)), [ni, nm] = top(cn.sort((a, b) => EV_RANK[b[3]] - EV_RANK[a[3]]), 3, x => crumb('co', x[0], CO[x[0]].n, COLORS.cn));
    h = (tx.length ? hop('技术', ti, tm) + '<i class="ar">←</i>' : '') + hop('物料', [`<button class="cb on" style="--c:${COLORS.st[m.st]}">${esc(m.n)}</button>`]) + (ov.length ? '<i class="ar">→</i>' + hop('海外', oi, om) : '') + (cn.length ? hop('国内', ni, nm) : '');
  } else if (s.k === 'co') {
    const c = CO[s.id], mats = (c.mt || []).map(x => MAT[x]), tx = (c.tx || []).map(x => TECH[x]).filter(Boolean);
    const [mi, mm] = top(mats, 3, m => crumb('mat', m.id, m.n, COLORS.st[m.st])), [ti, tm] = top(tx, 2, t => crumb('tech', t.id, t.n, laneColor(t.ln)));
    const fam = c.fam && FAM[c.fam] ? hop(FAM[c.fam].n, FAM[c.fam].m.filter(x => x !== c.id && CO[x]).slice(0, 3).map(x => crumb('co', x, CO[x].n, '#e8eef8')), FAM[c.fam].m.length - 4) : '';
    h = (tx.length ? hop('技术', ti, tm) + '<i class="ar">←</i>' : '') + (mats.length ? hop('物料', mi, mm) + '<i class="ar">←</i>' : '') + hop('公司', [`<button class="cb on" style="--c:${c.kind === 'box' ? boxColor(c) : c.r === 'cn' ? COLORS.cn : COLORS.ov}">${esc(c.n)}</button>`]) + (fam ? '<i class="ar">·</i>' + fam : '');
  } else {
    const name = { drug: () => DRUG[s.id].n, art: () => ART[s.id].title, frame: () => FRAME[s.id].n, reg: () => REG[s.id].n, pol: () => POL[s.id].name, person: () => PEOPLE[s.id].n }[s.k];
    const kn = { drug: '药物', art: '文章', frame: '框架', reg: '监管', pol: '政策', person: '人物' }[s.k];
    const cos = [...(R ? R.cos : [])].map(x => CO[x]).filter(Boolean), mats = [...(R ? R.mats : [])].map(x => MAT[x]);
    const [ci, cm] = top(cos, 4, c => crumb('co', c.id, c.n, c.kind === 'box' ? boxColor(c) : c.r === 'cn' ? COLORS.cn : COLORS.ov)), [mi, mm] = top(mats, 3, m => crumb('mat', m.id, m.n, COLORS.st[m.st]));
    h = hop(kn, [`<button class="cb on" style="--c:${COLORS.gold}">${esc(short(name ? name() : s.id, 16))}</button>`]) + (mats.length ? '<i class="ar">→</i>' + hop('物料', mi, mm) : '') + (cos.length ? '<i class="ar">→</i>' + hop('公司', ci, cm) : '');
  }
  el.innerHTML = back + h + `<button class="cb x" data-act="clear" title="取消选择">✕</button>`;
}
function bindChain() {
  $('#bbar').addEventListener('click', e => {
    const a = e.target.closest('[data-act]');
    if (a) {
      const v = a.dataset.act;
      if (v === 'back') { const p = HIST.pop(); if (p) select(p.k, p.id, { noHist: true }); }
      else if (v === 'clear') { HIST.length = 0; select(null, null, { reset: true }); }
      else if (v === 'play-year') playYear();
      else if (v === 'replay') { replayT ? (stopReplay(), renderTimeline()) : startReplay(); }
      else if (v === 'all') { stopReplay(); S.artDate = null; mapDraw(); applyHighlight(); renderTimeline(); }
      return;
    }
    const lens = e.target.closest('[data-lens]');
    if (lens) { if (S.mode === 'tech') S.techLens = lens.dataset.lens; else { S.matLens = lens.dataset.lens; S.matLensUser = S.matLens; } applyHighlight(); renderBar(); renderLegend(); return; }
    const tk = e.target.closest('[data-tick]');
    if (tk) { stopReplay(); const a2 = ART[tk.dataset.tick]; S.artDate = a2.d; select('art', a2.id); renderTimeline(); return; }
    const k = e.target.closest('[data-k]'); if (k && k.dataset.id) select(k.dataset.k, k.dataset.id);
  });
  $('#bbar').addEventListener('input', e => {
    if (e.target.id === 'yr') { S.year = +e.target.value; yearChanged(); }
  });
  $('#bbar').addEventListener('mouseover', e => { const k = e.target.closest('[data-k]'); if (k && k.dataset.id) echo(k.dataset.k, k.dataset.id); });
  $('#bbar').addEventListener('mouseleave', () => echo(null));
}

/* ---------- mode controls (bottom bar, right) ---------- */
function lensBtns(cur, list) { return `<span class="lens">${list.map(([k, n]) => `<button data-lens="${k}" class="${cur === k ? 'on' : ''}">${n}</button>`).join('')}</span>`; }
function renderBar() {
  const el = $('#ctl'); if (!el) return; const m = S.mode;
  if (m === 'tech') el.innerHTML = `<div class="yr"><button class="play" data-act="play-year">${yearT ? '暂停' : '▶ 生长'}</button><input id="yr" type="range" min="1950" max="2030" step="1" value="${S.year}" aria-label="年份"><b class="num" id="yrv">${S.year >= 2030 ? '全部' : S.year}</b></div>` + lensBtns(S.techLens, [['lane', '赛道'], ['era', '年代'], ['heat', '新闻热度']]);
  else if (m === 'mat') el.innerHTML = lensBtns(S.matLens, [['st', '供应状态'], ['lane', '赛道'], ['cov', '研究僧覆盖']]);
  else if (m === 'map') { el.innerHTML = `<div class="tl" id="tl"></div>`; renderTimeline(); }
  else el.innerHTML = '';
  el.classList.toggle('wide', m === 'map');
  requestAnimationFrame(resize);
}
function renderTimeline() {
  const el = $('#tl'); if (!el) return;
  // ordinal axis: one slot per article, so the dense autumn of 2026 is readable; month marks where the month changes
  const list = ARTS.filter(a => a.d), n = list.length, X = i => (i + 0.5) / n * 100;
  const cur = S.artDate;
  const ticks = list.map((a, i) => `<button class="tick${cur && a.d <= cur ? ' on' : ''}${S.sel && S.sel.k === 'art' && S.sel.id === a.id ? ' sel' : ''}" data-tick="${a.id}" style="left:${X(i).toFixed(2)}%;--c:${ROLE_C[a.t] || '#9fb3c8'}" title="${esc(a.d + ' · ' + a.t + ' · ' + a.title)}"></button>`).join('');
  const marks = []; let lastM = '';
  list.forEach((a, i) => { const m = a.d.slice(0, 7); if (m !== lastM) { marks.push(`<span class="yl" style="left:${X(i).toFixed(2)}%">${m.slice(2).replace('-', '.')}</span>`); lastM = m; } });
  const ci = cur ? list.reduce((k, a, i) => (a.d <= cur ? i : k), -1) : -1, ca = ci >= 0 ? list[ci] : null;
  el.innerHTML = `<button class="play" data-act="replay">${replayT ? '暂停' : '▶ 回放'}</button><div class="track">${marks.join('')}${ticks}${ca ? `<span class="head" style="left:${X(ci).toFixed(2)}%"></span>` : ''}</div><div class="tl-cap">${ca ? `<b class="num">${esc(ca.d.slice(5))}</b> ${tag(ca.t, ROLE_C[ca.t])} ${esc(short(ca.title, 22))}` : `<b>全部 ${ARTS.length} 篇</b> 点刻度看单篇`}</div>${cur ? '<button data-act="all">全部</button>' : ''}`;
}
let yearT = 0;
function yearChanged() {
  const v = $('#yrv'); if (v) v.textContent = S.year >= 2030 ? '全部' : S.year;
  const big = $('#bigyear'); if (big) { big.hidden = S.year >= 2030; big.textContent = S.year; }
  applyHighlight();
}
function playYear() {
  if (yearT) { clearInterval(yearT); yearT = 0; renderBar(); return; }
  if (S.year >= 2030) S.year = 1950;
  yearT = setInterval(() => {
    S.year += 1; const r = $('#yr'); if (r) r.value = S.year; yearChanged();
    if (S.year >= 2030) { clearInterval(yearT); yearT = 0; renderBar(); const big = $('#bigyear'); if (big) big.hidden = true; }
  }, 110);
  renderBar();
}

/* ---------- keep labels off the overlays ---------- */
function updateObstacles() {
  const vp = $('#vp'); if (!vp) return; const vr = vp.getBoundingClientRect();
  const bb = $('#bbar'), lg = $('#legend');
  if (bb && lg) lg.style.bottom = (bb.offsetHeight + 20) + 'px';
  G.obst = ['#legend', '#tools', '#hint'].map(q => $(q)).filter(e => e && !e.hidden && e.offsetWidth && getComputedStyle(e).display !== 'none' && +getComputedStyle(e).opacity !== 0).map(e => { const r = e.getBoundingClientRect(); return { x0: r.left - vr.left - 4, y0: r.top - vr.top - 3, x1: r.right - vr.left + 4, y1: r.bottom - vr.top + 3 }; });
  G.labelsDirty = true; if (G.ok) invalidate();
}
G.onResize = () => requestAnimationFrame(updateObstacles);
/* ---------- legend ---------- */
function renderLegend() {
  const el = $('#legend'); if (!el) return; const m = S.mode;
  const sw = (c, t, sq) => `<span class="k"><i style="background:${c}${sq ? ';border-radius:2px' : ''}"></i>${esc(t)}</span>`;
  const ln = (c, t, dash) => `<span class="k"><span class="ln${dash ? ' dash' : ''}" style="color:${c};background:${dash ? 'transparent' : c}"></span>${esc(t)}</span>`;
  const st = ST_ORDER.map(k => sw(COLORS.st[k], ST_NAME[k])).join('');
  const co = sw(COLORS.box.pharma, '大型药企', 1) + sw(COLORS.box.biotech, '生物科技', 1) + sw(COLORS.box.china, '中国创新药', 1) + sw(COLORS.box.cxo, '外包与工具', 1) + sw(COLORS.ov, '海外供应商', 1) + sw(COLORS.cn, '国内供应商', 1);
  let rows = [];
  if (m === 'overview') rows = [`<b>上层</b>技术 · 颜色是赛道`, `<b>中层</b>物料 · ${st}`, `<b>底层</b>${co}`];
  else if (m === 'tech') rows = S.techLens === 'era' ? [`<b>年代</b>${sw('hsl(223,75%,60%)', '1950')}${sw('hsl(130,75%,60%)', '1990')}${sw('hsl(25,75%,60%)', '2030')}`] : S.techLens === 'heat' ? [`<b>热度</b>${sw('#3d5a80', '少')}${sw(COLORS.gold2, '近 90 天新闻多')}`] : [`<b>赛道</b>${LANES.map(l => sw(l.color, l.n)).join('')}`];
  else if (m === 'mat') rows = S.matLens === 'cov' ? [`<b>覆盖</b>${sw(COLORS.gold, '研究僧写过')}${sw('#34465c', '尚未覆盖')}`] : S.matLens === 'lane' ? [`<b>赛道</b>${LANES.map(l => sw(l.color, l.n)).join('')}`] : [`<b>物料</b>${st}`, `<b>公司</b>${sw(COLORS.ov, '海外', 1)}${sw(COLORS.cn, '国内', 1)} · 金线 = 供应关系`];
  else if (m === 'prod') rows = [`<b>核心专利</b>${sw('#ff5e6c', '≤2028')}${sw('#ffb347', '2029–2031')}${sw('#5ce6a0', '更晚')}${sw('#7fb6ff', '未标注')}`, `<b>管线</b>${PH_ORDER.map(p => sw(PH_C[p], DATA.phases[p])).join('')}`];
  else if (m === 'cap') rows = [`<b>增速</b>${sw('#ff6b8a', '下滑')}${sw('#f0c75a', '持平')}${sw('#5ce6a0', '增长')}${sw('#ffd98a', '>15%')}`, `<b>交易</b>${ln(COLORS.ev.rev, '付款方 → 收款方')}${ln(COLORS.ev.rev, '方向未写明', 1)}`];
  else if (m === 'talent') rows = [`<b>流向</b>${ln('#7fd4ff', '前东家 → 现雇主')}${ln('#c3a6ff', '来自监管与政府')}`];
  else if (m === 'policy') rows = [`<b>光束</b>${ln('#ff6b8a', '不利')}${ln('#5ce6a0', '利好')}${ln('#b8c4d9', '中性')}`, `<b>辖区</b>${sw('#6fa8ff', '美国')}${sw('#ff8a5c', '中国')}${sw('#ffd34d', '欧盟')}${sw('#c3a6ff', '英国')}${sw('#ff9ec7', '日本')}${sw('#6fe0a8', '韩国')}`];
  else if (m === 'map') rows = [`<b>证据</b>${ln(COLORS.ev.cap, '能力对标', 1)}${ln(COLORS.ev.rel, '关系证据')}${ln(COLORS.ev.rev, '收入兑现')}`, `<b>物料</b>${sw(COLORS.gold, '研究僧写过')}${sw('#34465c', '尚未覆盖')}`];
  el.innerHTML = rows.map(r => `<div class="row">${r}</div>`).join('');
  requestAnimationFrame(updateObstacles);
}

/* ---------- search ---------- */
let SIDX = null;
function buildIndex() {
  SIDX = [];
  const add = (k, id, n, sub, extra = '') => SIDX.push({ k, id, n, sub, key: (n + ' ' + extra).toLowerCase() });
  TECHS.forEach(t => add('tech', t.id, t.n, '技术 · ' + LANE[t.ln].n, t.en + ' ' + (t.dos ? (DOS[t.dos].n || '') : '')));
  MATS.forEach(m => add('mat', m.id, m.n, '物料 · ' + ST_NAME[m.st], m.cat));
  COS.forEach(c => add('co', c.id, c.n, c.kind === 'box' ? '公司 · ' + (GRP_NAME[c.grp] || '') : (c.r === 'cn' ? '国内供应商' : '海外供应商'), c.en || ''));
  DRUGS.forEach(d => add('drug', d.id, d.n, '药物 · ' + (DATA.mods[d.mod] || ''), d.en || ''));
  DATA.people.forEach(p => add('person', p.id, p.n, '人物 · ' + ((CO[p.co] || {}).n || '') + ' ' + short(p.t, 12), p.t));
  DATA.policies.forEach(p => add('pol', p.key, p.name, '政策 · ' + p.reg, p.sum));
  REGS.forEach(r => add('reg', r.id, r.n, '监管 · ' + r.full, r.en || ''));
  ARTS.forEach(a => add('art', a.id, a.title, '文章 · ' + a.d, a.trig || ''));
  FRAMES.forEach(f => add('frame', f.id, f.n, '框架 · ' + (KIND_N[f.kind] || ''), f.q));
}
const KIND_MODE = { reg: 'policy', pol: 'policy', person: 'talent', art: 'map', frame: 'map' };
function bindSearch() {
  const q = $('#q'), box = $('#sres');
  const run = () => {
    if (!SIDX) buildIndex();
    const v = q.value.trim().toLowerCase(); if (!v) { box.hidden = true; return; }
    const hits = SIDX.filter(x => x.key.includes(v)).sort((a, b) => (a.n.toLowerCase().startsWith(v) ? 0 : 1) - (b.n.toLowerCase().startsWith(v) ? 0 : 1) || a.n.length - b.n.length).slice(0, 14);
    box.innerHTML = hits.length ? hits.map(h => `<button data-k="${h.k}" data-id="${esc(h.id)}"><b>${esc(short(h.n, 28))}</b><small>${esc(h.sub)}</small></button>`).join('') : '<div class="none">没有找到</div>';
    box.hidden = false;
  };
  q.addEventListener('input', run); q.addEventListener('focus', run);
  q.addEventListener('keydown', e => { if (e.key === 'Enter') { const b = $('button', box); if (b) b.click(); } if (e.key === 'Escape') { q.blur(); box.hidden = true; } });
  box.addEventListener('click', e => {
    const b = e.target.closest('button[data-k]'); if (!b) return;
    box.hidden = true; q.value = '';
    const want = KIND_MODE[b.dataset.k]; if (want && S.mode !== want) setMode(want, { fly: false });
    if (S.mode === 'policy' && !['co', 'reg', 'pol'].includes(b.dataset.k)) setMode('overview', { fly: false });
    select(b.dataset.k, b.dataset.id);
  });
  document.addEventListener('click', e => { if (!e.target.closest('.search')) box.hidden = true; });
}

/* ---------- echo: hovering anything in 2D lights its place in 3D ---------- */
let echoOn = false;
function echoPos(k, id) {
  if (k === 'tech' && TECH[id]) return S.mode === 'policy' ? null : tpos(TECH[id]);
  if (k === 'mat' && MAT[id]) return S.mode === 'policy' ? null : mpos(MAT[id]);
  if (k === 'co' && CO[id]) return cpos(CO[id], true);
  if (k === 'reg' && REG[id] && S.morph > 0.9) return V3(REG[id].g[0], Y.co + REG_H, REG[id].g[1]);
  if (k === 'person' && PEOPLE[id] && CO[PEOPLE[id].co]) return cpos(CO[PEOPLE[id].co], true);
  return null;
}
function echo(k, id) {
  if (!G.ok || !L.focus) return;
  const p = k ? echoPos(k, id) : null;
  if (!p) { if (echoOn) { L.focus.setAlpha(() => 0); echoOn = false; G.animating--; } if (L.focusLbl) LBL.set(L.focusLbl, { on: false }); return; }
  L.focus.setPos(0, p.x, p.y + 0.4, p.z); L.focus.flushPos(); L.focus.setAlpha(() => 1.6);
  if (!echoOn) { echoOn = true; G.animating++; }
  const name = { tech: () => TECH[id].n, mat: () => MAT[id].n, co: () => CO[id].n, reg: () => REG[id].n, person: () => PEOPLE[id].n }[k];
  LBL.set(L.focusLbl, { pos: p.clone().add(V3(0, 4.2, 0)), html: esc(name ? name() : ''), on: true });
}
function buildFocus() {
  L.focus = new PointLayer([{ x: 0, y: 0, z: 0, color: '#ffd98a', size: 13, alpha: 0, shape: 4 }], { order: 8 }); scene.add(L.focus.obj);
  L.focusLbl = LBL.add({ pos: V3(0, 0, 0), html: '', cls: 'echo', pri: 20, always: true, on: false });
}

/* ---------- keyboard & routing ---------- */
function bindKeys() {
  window.addEventListener('keydown', e => {
    if (e.target.closest && e.target.closest('input,textarea')) return;
    if (e.key === 'Escape') { if (!$('#plane').hidden) return; if (S.sel) { HIST.length = 0; select(null, null, { reset: true }); } }
    else if (e.key === 'Backspace') { const p = HIST.pop(); if (p) { e.preventDefault(); select(p.k, p.id, { noHist: true }); } }
    else if (/^[1-8]$/.test(e.key)) setMode(MODES[+e.key - 1].id);
    else if (e.key === '/') { e.preventDefault(); $('#q').focus(); }
  });
}
// shareable views are bare tokens: #policy, #tech.gwas, #mat.nhp, #co.wuxi_apptec (':' in person ids travels as '~')
const KINDS = ['tech', 'mat', 'co', 'drug', 'art', 'frame', 'reg', 'pol', 'person'];
const MODE_KIND = { tech: ['tech'], mat: ['mat'], policy: ['pol', 'reg', 'co'], map: ['frame', 'art', 'mat', 'co'], talent: ['person', 'co'], prod: ['co', 'drug'], cap: ['co'], overview: ['co', 'tech', 'mat', 'drug'] };
function hashOf() {
  if (!S.sel) return S.mode;
  const id = String(S.sel.id).replace(/:/g, '~');
  return (MODE_KIND[S.mode] || [])[0] === S.sel.k ? S.mode + '.' + id : S.mode + '.' + S.sel.k + '.' + id;
}
function writeHash() { try { history.replaceState(null, '', '#' + hashOf()); } catch (e) { } }
function route() {
  const h = (location.hash || '').slice(1).split('.').filter(Boolean);
  if (!h.length) return { mode: 'overview' };
  if (KINDS.includes(h[0]) && !MODE[h[0]]) { const id = h.slice(1).join('.').replace(/~/g, ':'); return { mode: KIND_MODE[h[0]] || 'overview', k: h[0], id }; }
  const mode = MODE[h[0]] ? h[0] : 'overview';
  if (h.length >= 3 && KINDS.includes(h[1])) return { mode, k: h[1], id: h.slice(2).join('.').replace(/~/g, ':') };
  if (h.length >= 2) { const id = h.slice(1).join('.').replace(/~/g, ':'); const k = (MODE_KIND[mode] || []).concat(KINDS).find(k2 => validSel(k2, id)); return { mode, k, id }; }
  return { mode };
}
function validSel(k, id) { return ({ tech: TECH, mat: MAT, co: CO, drug: DRUG, art: ART, frame: FRAME, reg: REG, pol: POL, person: PEOPLE }[k] || {})[id]; }

/* ---------- boot ---------- */
function boot() {
  xlHome(); buildModesNav(); buildTools(); bindLedger(); bindPlane(); bindChain(); bindSearch(); bindKeys();
  const ok = initGL();
  if (ok) {
    buildScene(); buildFamilies(); buildFocus();
    placeCam(new THREE.Vector3(...defaultView().target), 0, 0.62, defaultView().dist);
  } else { $('#nogl').hidden = false; document.body.classList.add('no-gl'); }
  const r = route();
  setMode(r.mode, { force: true, fly: false });
  if (r.k && validSel(r.k, r.id)) select(r.k, r.id, { fly: !!ok });
  if (ok) { const v = defaultView(); if (!S.sel) placeCam(new THREE.Vector3(...v.target), v.yaw, v.pitch, v.dist); }
  window.addEventListener('hashchange', () => { if (location.hash.slice(1) === hashOf()) return; const q = route(); if (q.mode !== S.mode) setMode(q.mode); if (q.k && validSel(q.k, q.id) && !(S.sel && S.sel.k === q.k && S.sel.id === q.id)) select(q.k, q.id); });
  window.__ready = true;
}
boot();
