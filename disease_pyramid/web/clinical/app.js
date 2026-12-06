/* 临床竞争页（clinical.html）：按“同一群病人”组织临床试验。
   战场 = 疾病 + 分型 + 治疗线，再按入组条件切成格子；试验站在它覆盖的格子上，向上是时间。
   证据按可比程度分级：头对头 / 同一对照 / 经中间方案相连（只看路径，不换算）/ 只能并排。
   本文件不写任何具体疾病、药物、试验：全部来自 #CLN 数据（由 pyramid/build.py 生成）。 */
(function () {
  const DATA = JSON.parse(document.getElementById('CLN').textContent);
  const $ = s => document.querySelector(s), $$ = s => Array.from(document.querySelectorAll(s));
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const TX = DATA.tax, DR = DATA.drugs, DIS = DATA.dis, SUB = DATA.subs, PAGES = DATA.pages || {}, RX = DATA.regimens || {}, ARENAS = DATA.arenas || [];
  const SET = Object.fromEntries(TX.settings.map((x, i) => [x.id, Object.assign({ i }, x)]));
  const EPT = Object.fromEntries(TX.endpoints.map((x, i) => [String(x.id).toUpperCase(), Object.assign({ i }, x)]));
  const TST = Object.fromEntries(TX.trialstatus.map(x => [x.id, x]));
  const TPH = Object.fromEntries(TX.trialphase.map(x => [x.id, x]));
  const RST = Object.fromEntries((TX.regstatus || []).map(x => [x.id, x]));
  const REGION = TX.regions || {}, RXCLS = TX.rxcls || {};
  const CLS_COLOR = { tki: '#c98500', mab: '#3987e5', bsab: '#199e70', adc: '#9085e9', chemo: '#7d8a9c' };   // 与 style.css 顶部注释一致
  const BAD = '#ff6b7f', GOLD = '#f0b45a', SURF = '#0a1422';
  const epKey = s => String(s || '').toUpperCase();
  const epInfo = k => EPT[epKey(k)] || { id: k, name: k, better: 'high', hr: false, i: 99 };
  const drugName = id => (DR[id] || {}).name || id;
  const disName = id => (DIS[id] || {}).name || id;
  const subName = k => (SUB[k] || {}).name || '';
  const setName = k => (SET[k] || {}).name || k || '';
  const rxName = id => (RX[id] || {}).name || id || '—';
  const rxCls = id => (RX[id] || {}).cls || 'chemo';
  const rxColor = id => CLS_COLOR[rxCls(id)] || CLS_COLOR.chemo;
  const trim = v => String(+(+v).toFixed(3));
  const fmt = v => (v == null ? '—' : Math.abs(v) >= 1000 ? Math.round(v).toLocaleString('en-US') : trim(v));
  const unitTxt = u => (u === 'mo' ? ' 个月' : u === '%' ? '%' : u === 'pp' ? ' 个百分点' : u ? ' ' + u : '');
  const unitShort = u => (u === 'mo' ? '月' : u === '%' ? '%' : u || '');
  const host = u => { try { return new URL(u).hostname.replace(/^www\d?\./, ''); } catch (e) { return ''; } };
  const uniq = a => Array.from(new Set(a));
  const hasVal = e => e && (e.hr != null || e.arm != null || e.arm_nr);
  const TODAY = DATA.built || new Date().toISOString().slice(0, 10);
  const ym2y = s => { if (!s) return null; const y = +s.slice(0, 4), m = +s.slice(5, 7); return y + ((m || 6.5) - 0.5) / 12; };
  const Y_TODAY = ym2y(TODAY);
  const darken = (hex, f) => { const n = parseInt(hex.slice(1), 16); return `rgb(${[(n >> 16) & 255, (n >> 8) & 255, n & 255].map(v => Math.round(v * f)).join(',')})`; };
  const regionTag = r => (r ? `<span class="tag${r === 'cn' ? ' cn' : ''}">${esc(REGION[r] || r)}</span>` : '');

  /* 预计读出：YYYY-MM / YYYY-Q1…Q4 / YYYY-H1、H2 / YYYY / >YYYY → 时间窗 [a, b] */
  function expectWin(s) {
    if (!s) return null;
    const m = /^(>)?(\d{4})(?:-(\d{2}|Q[1-4]|H[12]))?$/.exec(s); if (!m) return null;
    const y = +m[2], p = m[3];
    if (m[1]) return { a: y + 1, b: y + 1.75, open: true, label: `${y} 年之后` };
    if (!p) return { a: y, b: y + 1, label: `${y} 年内` };
    if (p[0] === 'Q') { const q = +p[1]; return { a: y + (q - 1) / 4, b: y + q / 4, label: `${y} 年第 ${q} 季度` }; }
    if (p[0] === 'H') { const h = +p[1]; return { a: y + (h - 1) / 2, b: y + h / 2, label: `${y} 年${h === 1 ? '上' : '下'}半年` }; }
    const mo = +p; return { a: y + (mo - 1) / 12, b: y + mo / 12, label: `${y}-${p}` };
  }

  /* ---------- 试验 ---------- */
  const TR = DATA.trials.map((t, i) => {
    const date = t.readout || t.approx || '';
    return Object.assign({}, t, { i, eps: t.endpoints || [], date, approx: !t.readout && !!t.approx, yr: ym2y(date), arms: [t.drug].concat(t.partners || []),
      ongoing: t.status === 'ongoing', win: expectWin(t.expect), neg: t.status === 'negative' || t.status === 'terminated' });
  });
  const armsText = t => t.arms.map(drugName).join(' + ');
  const primaryEp = t => t.eps.find(e => e.primary && hasVal(e)) || t.eps.find(hasVal);
  const epLine = e => {
    if (!e) return '结果待补';
    const u = unitTxt(e.unit), parts = [];
    if (e.arm != null || e.arm_nr || e.control != null) parts.push(`${e.arm_nr ? '未达到' : fmt(e.arm)}${e.arm != null ? u : ''} vs ${e.control != null ? fmt(e.control) + u : '—'}`);
    if (e.hr != null) parts.push(`HR ${trim(e.hr)}${e.ci_lo != null ? `（${trim(e.ci_lo)}–${trim(e.ci_hi)}）` : ''}`);
    return parts.join('，') || '—';
  };

  /* ---------- 战场模型 ---------- */
  const A_BY = Object.fromEntries(ARENAS.map(a => [a.id, a]));
  function covered(a, cells) {
    const lists = a.axes.map(ax => { const all = ax.values.map(v => v.id), pick = (cells || {})[ax.id]; return pick && pick.length ? all.filter(v => pick.includes(v)) : all; });
    let out = [[]]; lists.forEach(l => { out = out.flatMap(p => l.map(v => p.concat(v))); });
    return out.map(p => p.join('|'));
  }
  function cellName(a, key) { const ids = key.split('|'); return a.axes.map((ax, k) => (ax.values.find(v => v.id === ids[k]) || {}).name).join(' · '); }
  function covText(a, t) {
    return a.axes.map(ax => { const pick = (t.cells || {})[ax.id]; if (!pick || pick.length === ax.values.length) return `${ax.name}不限`;
      return ax.values.filter(v => pick.includes(v.id)).map(v => v.name).join('、'); }).join(' · ');
  }
  const MODEL = {};
  function model(aid) {
    if (MODEL[aid]) return MODEL[aid];
    const a = A_BY[aid], ax = a.axes, nc = ax[0].values.length, nr = ax[1] ? ax[1].values.length : 1;
    const trials = TR.filter(t => t.arena === aid);
    trials.forEach(t => { t.cov = new Set(covered(a, t.cells)); });
    const cells = covered(a, {});
    const ys = trials.filter(t => !t.ongoing && t.yr != null).map(t => t.yr);
    const t0 = Math.floor(Math.min(...ys, Y_TODAY - 4)) - 0.25;
    const t1 = Math.max(Y_TODAY + 1, ...trials.filter(t => t.win).map(t => t.win.b), ...ys) + 0.4;
    return (MODEL[aid] = { a, ax, nc, nr, trials, cells, t0, t1, unknown: trials.some(t => t.ongoing && !t.win) });
  }
  const inCell = (t, cell) => !cell || (t.cov && t.cov.has(cell));
  const approvedIn = t => Object.entries(t.appr || {}).filter(([, v]) => v.status === 'approved' || v.status === 'accel');

  /* ---------- 状态 ---------- */
  const S = { mode: 'niche', arena: ARENAS.length ? ARENAS[0].id : '', cell: null, trial: null, rx: null, ep: '', yaw: -0.6, pitch: 0.74, tblSort: { k: 'arena', asc: true } };
  const scope = () => model(S.arena).trials.filter(t => inCell(t, S.cell));

  /* =====================================================================  地形（SVG 里的三维）  */
  const C = 10, PAD = 1.7, TH = 0.36;
  function geometry(M) {
    const k = Math.max(0.9, Math.min(2.2, (Math.max(M.nc, M.nr) * C * 0.62) / (M.t1 - M.t0)));
    const yOf = yr => (yr - M.t0) * k;
    const top = yOf(M.t1) + (M.unknown ? 2.6 : 0.5);
    const idx = (axIdx, id) => (M.ax[axIdx] ? M.ax[axIdx].values.findIndex(v => v.id === id) : 0);
    /* 每项试验在它覆盖的每一格上放一块板：一格一座“塔”，塔高 = 这群病人上的试验随时间堆起来 */
    const slabs = [];
    M.trials.forEach(t => {
      let y0, y1, kind;
      if (t.ongoing) {
        if (t.win) { y0 = yOf(t.win.a); y1 = Math.max(y0 + TH, yOf(t.win.b)); } else { y0 = yOf(M.t1) + 1.2; y1 = y0 + TH; }
        kind = 'ghost';
      } else if (t.yr != null) { y0 = yOf(t.yr) - TH / 2; y1 = y0 + TH; kind = t.neg ? 'neg' : 'solid'; }
      else return;
      t.cov.forEach(c => {
        const ids = c.split('|'), ci = idx(0, ids[0]), ri = idx(1, ids[1]);
        slabs.push({ t, cell: c, x0: ci * C + PAD, x1: (ci + 1) * C - PAD, z0: (M.nr - 1 - ri) * C + PAD, z1: (M.nr - ri) * C - PAD, y0, y1, kind });
      });
    });
    /* 同一座塔里时间太近的板往上让一让 */
    slabs.sort((p, q) => p.y0 - q.y0);
    const GAP = 0.1, top_ = {};
    slabs.forEach(sl => {
      const prev = top_[sl.cell];
      if (prev != null && sl.y0 < prev + GAP) { const h = sl.y1 - sl.y0; sl.y0 = prev + GAP; sl.y1 = sl.y0 + h; }
      top_[sl.cell] = Math.max(prev == null ? -1e9 : prev, sl.y1);
    });
    return { k, yOf, top, slabs, W: M.nc * C, D: M.nr * C };
  }

  let VIEW = null;   // 当前一次绘制的投影（拾取与标注用）
  function renderTerrain() {
    const svg = $('#terrain'), box = $('#tStage').getBoundingClientRect();
    const Wpx = Math.max(320, box.width), Hpx = Math.max(300, box.height);
    svg.setAttribute('viewBox', `0 0 ${Wpx} ${Hpx}`);
    const M = model(S.arena), G = geometry(M);
    const cy = Math.cos(S.yaw), sy = Math.sin(S.yaw), cp = Math.cos(S.pitch), sp = Math.sin(S.pitch);
    const ox = G.W / 2, oz = G.D / 2, oy = G.top / 2;
    const raw = (x, y, z) => { const X = x - ox, Y = y - oy, Z = z - oz; const xr = X * cy - Z * sy, zr = X * sy + Z * cy;
      return [xr, -(Y * cp - zr * sp), Y * sp + zr * cp]; };
    // 先算外框，按画布缩放；右侧留给标注
    const corners = []; [0, G.W].forEach(x => [0, G.top].forEach(y => [0, G.D].forEach(z => corners.push(raw(x, y, z)))));
    const bx0 = Math.min(...corners.map(c => c[0])), bx1 = Math.max(...corners.map(c => c[0]));
    const by0 = Math.min(...corners.map(c => c[1])), by1 = Math.max(...corners.map(c => c[1]));
    const labW = Math.min(270, Wpx * 0.27), m = 30;
    const s = Math.min((Wpx - labW - m * 2) / (bx1 - bx0), (Hpx - m * 2 - 16) / (by1 - by0));
    const offX = m + 40 + Math.max(0, (Wpx - labW - m * 2 - 40 - (bx1 - bx0) * s) / 2) - bx0 * s;
    const offY = m + Math.max(0, (Hpx - m * 2 - 16 - (by1 - by0) * s) / 2) - by0 * s;
    const sceneR = offX + bx1 * s;
    const P = (x, y, z) => { const r = raw(x, y, z); return [offX + r[0] * s, offY + r[1] * s, r[2]]; };
    const pts = arr => arr.map(p => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join(' ');
    const sel = S.trial != null ? TR[S.trial] : null;
    const challenged = sel ? new Set(M.trials.filter(t => !t.ongoing && t.arm_rx && t.arm_rx === sel.ctrl_rx && [...t.cov].some(c => sel.cov.has(c))).map(t => t.i)) : new Set();
    const vis = t => inCell(t, S.cell);
    let h = '';
    /* 地面格子：颜色深浅 = 站在这一格上、已读出阳性结果的试验数 */
    const counts = Object.fromEntries(M.cells.map(c => [c, { pos: 0, on: 0 }]));
    M.trials.forEach(t => t.cov.forEach(c => { if (!counts[c]) return; if (t.ongoing) counts[c].on++; else if (!t.neg && t.yr != null) counts[c].pos++; }));
    const maxPos = Math.max(1, ...Object.values(counts).map(c => c.pos));
    const shade = v => { const f = v / maxPos, a = [15, 29, 48], b = [42, 84, 130]; return `rgb(${a.map((x, i) => Math.round(x + (b[i] - x) * f)).join(',')})`; };
    M.cells.forEach(c => {
      const ids = c.split('|'), ci = M.ax[0].values.findIndex(v => v.id === ids[0]), ri = M.ax[1] ? M.ax[1].values.findIndex(v => v.id === ids[1]) : 0;
      const x0 = ci * C + 0.25, x1 = (ci + 1) * C - 0.25, z0 = (M.nr - 1 - ri) * C + 0.25, z1 = (M.nr - ri) * C - 0.25;
      const on = S.cell === c;
      h += `<g><polygon class="tile" data-cell="${esc(c)}" points="${pts([P(x0, 0, z0), P(x1, 0, z0), P(x1, 0, z1), P(x0, 0, z1)])}" fill="${shade(counts[c].pos)}" stroke="${on ? GOLD : 'rgba(148,188,226,.28)'}" stroke-width="${on ? 2.2 : 1}"/>`;
      h += `<title>${esc(cellName(M.a, c))}：${counts[c].pos} 项已读出${counts[c].on ? `，${counts[c].on} 项进行中` : ''}</title></g>`;
    });
    /* 轴：列名在前沿，行名在左沿 */
    const front = M.nr * C, labelGap = 2.2;
    M.ax[0].values.forEach((v, i) => { const p = P((i + 0.5) * C, 0, front + labelGap); h += `<text class="ax" x="${p[0].toFixed(1)}" y="${(p[1] + 8).toFixed(1)}" text-anchor="middle">${esc(v.name)}</text>`; });
    { const p = P(G.W / 2, 0, front + labelGap + 3.2); h += `<text class="ax-n" x="${p[0].toFixed(1)}" y="${(p[1] + 10).toFixed(1)}" text-anchor="middle">${esc(M.ax[0].name)}</text>`; }
    if (M.ax[1]) {
      M.ax[1].values.forEach((v, j) => { const p = P(-labelGap, 0, (M.nr - j - 0.5) * C); h += `<text class="ax" x="${(p[0] - 4).toFixed(1)}" y="${(p[1] + 4).toFixed(1)}" text-anchor="end">${esc(v.name)}</text>`; });
      const p = P(-labelGap - 1, 0, -1.2); h += `<text class="ax-n" x="${(p[0] - 4).toFixed(1)}" y="${p[1].toFixed(1)}" text-anchor="end">${esc(M.ax[1].name)}</text>`;
    }
    /* 时间轴：离观者最远的地角立一根尺，两条后沿画年份线 */
    const gc = [[0, 0], [G.W, 0], [G.W, G.D], [0, G.D]].map(([x, z]) => ({ x, z, d: P(x, 0, z)[2] }));
    const far = gc.reduce((p, q) => (q.d < p.d ? q : p));
    const nb = gc.filter(c => (c.x === far.x) !== (c.z === far.z));
    const span = M.t1 - M.t0, step = span > 16 ? 4 : span > 8 ? 2 : 1;
    const lc = gc.reduce((p, q) => (P(q.x, 0, q.z)[0] < P(p.x, 0, p.z)[0] ? q : p));     // 屏幕上最左的地角：立时间尺
    const rx0 = -3.5 * (lc.x === 0 ? 1 : -1), rz0 = -3.5 * (lc.z === 0 ? 1 : -1);      // 尺子往外让一点，不贴着塔
    const R = y => P(lc.x + rx0, y, lc.z + rz0);
    for (let y = Math.ceil(M.t0); y <= M.t1; y += step) {
      const yy = G.yOf(y); const a = P(far.x, yy, far.z), r = R(yy);
      nb.forEach(n => { const b = P(n.x, yy, n.z); h += `<line x1="${a[0].toFixed(1)}" y1="${a[1].toFixed(1)}" x2="${b[0].toFixed(1)}" y2="${b[1].toFixed(1)}" stroke="rgba(148,188,226,.10)"/>`; });
      if (Math.abs(y - Y_TODAY) * G.k * s * Math.cos(S.pitch) > 11) h += `<line x1="${(r[0] - 4).toFixed(1)}" y1="${r[1].toFixed(1)}" x2="${r[0].toFixed(1)}" y2="${r[1].toFixed(1)}" stroke="var(--axis)"/><text class="yr" x="${(r[0] - 7).toFixed(1)}" y="${(r[1] + 3.5).toFixed(1)}" text-anchor="end">${y}</text>`;
    }
    { const a = R(0), b = R(G.top); h += `<line x1="${a[0].toFixed(1)}" y1="${a[1].toFixed(1)}" x2="${b[0].toFixed(1)}" y2="${b[1].toFixed(1)}" stroke="var(--axis)"/>`; }
    if (M.unknown) { const a = R(G.yOf(M.t1) + 1.4); h += `<text class="yr" x="${(a[0] - 7).toFixed(1)}" y="${(a[1] + 3.5).toFixed(1)}" text-anchor="end">未公布</text>`; }
    /* 叠层：面按远近排序（画家算法）；“今天”平面夹在中间 */
    const faces = [];
    const N = [[0, 1, 0], [0, 0, 1], [0, 0, -1], [1, 0, 0], [-1, 0, 0]];
    const facing = n => { const xr = n[0] * cy - n[2] * sy, zr = n[0] * sy + n[2] * cy; return n[1] * sp + zr * cp > 1e-6; };
    G.slabs.forEach((sl, si) => {
      const { x0, x1, y0, y1, z0, z1 } = sl;
      const quads = [[[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]], [[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]],
        [[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]], [[x1, y0, z0], [x1, y0, z1], [x1, y1, z1], [x1, y1, z0]], [[x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0]]];
      quads.forEach((q, fi) => { if (!facing(N[fi])) return; const pp = q.map(v => P(...v)); faces.push({ sl, si, fi, pp, d: pp.reduce((a, p) => a + p[2], 0) / 4, above: y0 >= G.yOf(Y_TODAY) }); });
    });
    const yT = G.yOf(Y_TODAY);
    const drawFace = f => {
      const t = f.sl.t, col = rxColor(t.arm_rx), on = S.cell ? f.sl.cell === S.cell : true, isSel = sel && sel.i === t.i, isCh = challenged.has(t.i);
      const dimA = on ? 1 : 0.1;
      let fill, op, stroke = 'none', sw = 0, dash = '';
      if (f.sl.kind === 'ghost') { fill = col; op = (f.fi === 0 ? 0.16 : 0.08) * dimA; stroke = col; sw = 1; dash = ' stroke-dasharray="3 2.5"'; }
      else if (f.sl.kind === 'neg') { fill = BAD; op = (f.fi === 0 ? 0.28 : 0.16) * dimA; stroke = BAD; sw = 1; }
      else { fill = col; op = (f.fi === 0 ? 0.92 : 0.62) * dimA; stroke = f.fi === 0 ? 'rgba(255,255,255,.35)' : 'none'; sw = f.fi === 0 ? 0.6 : 0; }
      if (isSel) { stroke = '#ffffff'; sw = 2; dash = ''; op = Math.max(op, f.sl.kind === 'ghost' ? 0.3 : op); }
      else if (isCh) { stroke = GOLD; sw = 1.6; dash = ' stroke-dasharray="4 3"'; }
      if (f.fi !== 0) fill = darken(fill, f.fi === 1 || f.fi === 2 ? 0.68 : 0.52);     // 侧面压暗，顶面保持原色
      return `<polygon class="slab" data-trial="${t.i}" data-tip="${t.i}" points="${pts(f.pp)}" fill="${fill}" fill-opacity="${op.toFixed(3)}" stroke="${stroke}" stroke-width="${sw}"${dash}/>`;
    };
    const below = faces.filter(f => !f.above).sort((a, b) => a.d - b.d), above = faces.filter(f => f.above).sort((a, b) => a.d - b.d);
    h += below.map(drawFace).join('');
    { const q = [P(0, yT, 0), P(G.W, yT, 0), P(G.W, yT, G.D), P(0, yT, G.D)];
      h += `<polygon points="${pts(q)}" fill="rgba(240,180,90,.06)" stroke="rgba(240,180,90,.55)" stroke-dasharray="5 4" pointer-events="none"/>`;
      const a = R(yT), b = P(lc.x, yT, lc.z); h += `<line x1="${a[0].toFixed(1)}" y1="${a[1].toFixed(1)}" x2="${b[0].toFixed(1)}" y2="${b[1].toFixed(1)}" stroke="rgba(240,180,90,.55)" stroke-dasharray="3 3"/><text class="today" x="${(a[0] - 7).toFixed(1)}" y="${(a[1] + 4).toFixed(1)}" text-anchor="end">今天</text>`; }
    h += above.map(drawFace).join('');
    /* 挑战连线：选中试验 → 它的对照方案当初站上来的那些试验 */
    if (sel && sel.cov) {
      /* 每座塔里：选中试验的板 → 同一格里它的对照方案当初站上来的那块板（同一群病人上的“接班”） */
      G.slabs.filter(x => x.t.i === sel.i && (!S.cell || x.cell === S.cell)).forEach(src => {
        const a = P(src.x1 - 0.6, (src.y0 + src.y1) / 2, src.z1 - 0.6);
        G.slabs.filter(x => x.cell === src.cell && challenged.has(x.t.i)).forEach(x => {
          const b = P(x.x1 - 0.6, (x.y0 + x.y1) / 2, x.z1 - 0.6), mx = Math.max(a[0], b[0]) + 14, my = (a[1] + b[1]) / 2;
          h += `<path d="M${a[0].toFixed(1)},${a[1].toFixed(1)} Q${mx.toFixed(1)},${my.toFixed(1)} ${b[0].toFixed(1)},${b[1].toFixed(1)}" fill="none" stroke="${GOLD}" stroke-width="1.4" stroke-dasharray="4 3" pointer-events="none"/>`;
          h += `<circle cx="${b[0].toFixed(1)}" cy="${b[1].toFixed(1)}" r="2.6" fill="${GOLD}" pointer-events="none"/>`;
        });
      });
    }
    /* 标注：每项试验一个，放在它最右侧叠层的右上角，竖直方向避让 */
    /* 标注策略：整块战场只标“即将碰面”的（进行中）和选中的；选了格子就把这座塔上的全标出来 */
    const labelOf = sl => vis(sl.t) && (S.cell ? sl.cell === S.cell : (sl.t.ongoing || (sel && sel.i === sl.t.i)));
    const anchors = {};
    G.slabs.forEach(sl => {
      if (!labelOf(sl)) return;
      const tp = [P(sl.x0, sl.y1, sl.z0), P(sl.x1, sl.y1, sl.z0), P(sl.x1, sl.y1, sl.z1), P(sl.x0, sl.y1, sl.z1)];
      const r = tp.reduce((p, q) => (q[0] > p[0] ? q : p));
      const cur = anchors[sl.t.i];
      if (!cur || r[0] > cur.x) anchors[sl.t.i] = { x: r[0], y: r[1], t: sl.t };
    });
    const labs = Object.values(anchors).sort((p, q) => p.y - q.y);
    const placed = [], LH = labs.length > 24 ? 12 : 13.5;
    labs.forEach(L => {
      const t = L.t, when = t.ongoing ? (t.win ? '预计 ' + t.win.label : '时间未公布') : (t.date ? (t.approx ? '约 ' : '') + t.date.slice(0, 7) : '');
      const txt = t.name, w = (txt.length + when.length * 0.62) * 6.6 + 16;
      let x = Math.max(L.x + 12, sceneR + 14), y = L.y;
      for (let pass = 0; pass < 60; pass++) {
        const hit = placed.find(p => p.x < x + w && x < p.x + p.w && Math.abs(p.y - y) < LH);
        if (!hit) break; y = hit.y + LH;
      }
      if (y > Hpx - 40) y = Hpx - 40;
      placed.push({ x, y, w });
      const isSel = sel && sel.i === t.i;
      h += `<path d="M${L.x.toFixed(1)},${L.y.toFixed(1)} L${(x - 10).toFixed(1)},${(y - 4).toFixed(1)} L${(x - 3).toFixed(1)},${(y - 4).toFixed(1)}" fill="none" stroke="rgba(148,188,226,.32)" stroke-width=".8" pointer-events="none"/><circle cx="${L.x.toFixed(1)}" cy="${L.y.toFixed(1)}" r="1.8" fill="rgba(232,238,246,.7)" pointer-events="none"/>`;
      h += `<text class="lab${t.ongoing ? ' dim' : ''}" data-trial="${t.i}" data-tip="${t.i}" x="${x.toFixed(1)}" y="${y.toFixed(1)}" style="paint-order:stroke;stroke:${SURF};stroke-width:3px;cursor:pointer${isSel ? ';font-weight:700' : ''}"${t.neg ? ` fill="${BAD}"` : ''}>${esc(txt)}<tspan class="d"> ${esc(when)}</tspan></text>`;
    });
    svg.innerHTML = h;
    VIEW = { M, G };
  }

  /* ---------- 地形：拖动、点选 ---------- */
  function bindTerrain() {
    const svg = $('#terrain'); let drag = null, raf = 0;
    const redraw = () => { if (raf) return; raf = requestAnimationFrame(() => { raf = 0; renderTerrain(); }); };
    svg.addEventListener('pointerdown', ev => { drag = { x: ev.clientX, y: ev.clientY, yaw: S.yaw, pitch: S.pitch, moved: false }; svg.setPointerCapture(ev.pointerId); });
    svg.addEventListener('pointermove', ev => {
      if (!drag) return;
      const dx = ev.clientX - drag.x, dy = ev.clientY - drag.y;
      if (!drag.moved && Math.hypot(dx, dy) < 4) return;
      drag.moved = true; svg.classList.add('drag'); tip.hidden = true;
      S.yaw = drag.yaw + dx * 0.008; S.pitch = Math.max(0.12, Math.min(1.25, drag.pitch + dy * 0.006)); redraw();
    });
    const end = ev => {
      if (!drag) return; const d = drag; drag = null; svg.classList.remove('drag');
      if (d.moved) return;
      const el = document.elementFromPoint(ev.clientX, ev.clientY), tEl = el && el.closest('[data-trial]'), cEl = el && el.closest('[data-cell]');
      if (tEl) selectTrial(+tEl.dataset.trial, true);
      else if (cEl) selectCell(S.cell === cEl.dataset.cell ? null : cEl.dataset.cell);
    };
    svg.addEventListener('pointerup', end); svg.addEventListener('pointercancel', () => { drag = null; svg.classList.remove('drag'); });
    $('#rotL').onclick = () => { S.yaw -= 0.35; renderTerrain(); };
    $('#rotR').onclick = () => { S.yaw += 0.35; renderTerrain(); };
    $('#rotReset').onclick = () => { S.yaw = -0.6; S.pitch = 0.74; renderTerrain(); };
  }

  /* =====================================================================  这一格  */
  function renderCell() {
    const M = model(S.arena), a = M.a, ts = scope();
    const done = ts.filter(t => !t.ongoing && t.yr != null), ongo = ts.filter(t => t.ongoing), neg = done.filter(t => t.neg);
    const head = S.cell ? cellName(a, S.cell) : '整块战场';
    const regs = { us: [], cn: [] };
    ts.forEach(t => approvedIn(t).forEach(([g, v]) => { if (regs[g]) regs[g].push({ t, v }); }));
    const regCol = g => regs[g].length ? uniq(regs[g].sort((p, q) => String(p.v.date || '').localeCompare(String(q.v.date || ''))).map(x => x.t.arm_rx + '|' + x.t.i))
      .map(k => { const t = TR[+k.split('|')[1]], v = (t.appr || {})[g] || {}; return `<div class="rx" data-trial="${t.i}" data-tip="${t.i}" style="cursor:pointer"><i class="sw" style="background:${rxColor(t.arm_rx)}"></i><span>${esc(rxName(t.arm_rx))}<span class="muted"> · ${esc(t.name)}</span></span><em>${esc((v.date || '').slice(0, 7))}${v.status === 'accel' ? ' 附条件' : ''}</em></div>`; }).join('') : '<div class="muted">无</div>';
    const ongoSorted = ongo.slice().sort((p, q) => (p.win ? p.win.a : 1e9) - (q.win ? q.win.a : 1e9));
    const incumbent = new Set(ts.filter(t => approvedIn(t).length).map(t => t.arm_rx));
    const upHtml = ongoSorted.map(t => `<div class="up${S.trial === t.i ? ' on' : ''}" data-trial="${t.i}" data-tip="${t.i}">
        <div class="r1"><i class="sw" style="background:${rxColor(t.arm_rx)}"></i><b>${esc(t.name)}</b>${regionTag(t.region)}<em>${esc(t.win ? '预计 ' + t.win.label : '时间未公布')}</em></div>
        <div class="r2">${esc(rxName(t.arm_rx))} <span class="muted">对</span> ${esc(rxName(t.ctrl_rx))}</div>
        <div class="r3">${incumbent.has(t.ctrl_rx) ? '对照是这里已获批的方案 · ' : ''}覆盖：${esc(covText(a, t))}</div></div>`).join('') || '<div class="muted">没有录入进行中的试验</div>';
    const loose = (a.loose || []).map(x => `${esc(drugName(x.drug))}${x.partners.length ? ' + ' + x.partners.map(drugName).map(esc).join(' + ') : ''}（${['us', 'cn'].filter(g => x[g] && x[g].status).map(g => `${g === 'us' ? '美' : '中'} ${esc((RST[x[g].status] || {}).name || x[g].status)}${x[g].date ? ' ' + esc(x[g].date.slice(0, 7)) : ''}`).join('，')}）`);
    let det = '';
    if (S.trial != null) {
      const t = TR[S.trial];
      det = `<div class="tdet"><b>${esc(t.name)}</b>${regionTag(t.region)}${t.neg ? '<span class="tag neg">未达到主要终点</span>' : ''}${t.ongoing ? '<span class="tag on">进行中</span>' : ''}
        <dl><dt>试验组</dt><dd><i class="sw" style="background:${rxColor(t.arm_rx)};vertical-align:-1px"></i> ${esc(rxName(t.arm_rx))}</dd>
        <dt>对照组</dt><dd>${esc(t.comparator || rxName(t.ctrl_rx))}</dd>
        <dt>人群</dt><dd>${esc(t.population || '—')}</dd><dt>覆盖</dt><dd>${esc(covText(a, t))}</dd>
        ${t.extra ? `<dt>另有限定</dt><dd>${esc(t.extra)}</dd>` : ''}
        <dt>阶段</dt><dd>${esc((TPH[t.phase] || {}).name || t.phase || '')}${t.n ? ' · n=' + t.n : ''}${t.nct ? ' · ' + esc(t.nct) : ''}</dd>
        <dt>${t.ongoing ? '预计读出' : '结果公布'}</dt><dd>${t.ongoing ? esc(t.win ? t.win.label : '未公布') + (t.expect_note ? `<br><span class="muted">${esc(t.expect_note)}</span>` : '') : esc(t.date ? (t.approx ? '约 ' : '') + t.date : '不详')}</dd>
        ${t.eps.filter(hasVal).map(e => `<dt>${esc(epKey(e.name))}${e.primary ? '·主' : ''}</dt><dd class="num">${esc(epLine(e))}${e.note ? `<br><span class="muted" style="font-family:var(--f-body)">${esc(e.note)}</span>` : ''}</dd>`).join('')}
        ${t.note ? `<dt>备注</dt><dd>${esc(t.note)}</dd>` : ''}
        <dt>来源</dt><dd>${(t.sources || []).map((x, k) => `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(host(x.url) || '链接' + (k + 1))}</a>`).join(' · ') || '—'} · 可信度 ${esc(t.conf || 'C')}</dd></dl>${hubDrug(t.drug)}</div>`;
    }
    $('#cellCard').innerHTML = `<div class="cc-h"><b>${esc(head)}</b>${S.cell ? '<button data-act="clearCell">看整块战场</button>' : ''}</div>
      <div class="cc-sub">${S.cell ? '站在这一格上的试验（人群覆盖这一格）' : '点地面上的格子，只看那一群病人'}</div>
      <div class="kpis"><div class="kpi"><b>${done.length}</b><span>已读出${neg.length ? `（${neg.length} 项未达到）` : ''}</span></div>
        <div class="kpi"><b>${ongo.length}</b><span>进行中</span></div>
        <div class="kpi"><b>${uniq(ts.filter(t => approvedIn(t).length).map(t => t.arm_rx)).length}</b><span>已获批方案</span></div></div>
      <div class="blk"><h4>在位：已获批的方案<small>按获批先后</small></h4><div class="reg2"><div><i>美国</i>${regCol('us')}</div><div><i>中国</i>${regCol('cn')}</div></div>
        ${loose.length ? `<div class="loose">另有已获批、还没录入关键试验（覆盖格子未标注）：${loose.join('；')}</div>` : ''}</div>
      <div class="blk"><h4>即将碰面：进行中的试验<small>按预计读出排序</small></h4>${upHtml}</div>
      ${neg.length ? `<div class="blk"><h4>没站住：未达到主要终点</h4>${neg.map(t => `<div class="rx" data-trial="${t.i}" data-tip="${t.i}" style="cursor:pointer"><i class="sw neg"></i><span>${esc(t.name)} <span class="muted">· ${esc(rxName(t.arm_rx))}</span></span><em>${esc((t.date || '').slice(0, 7))}</em></div>`).join('')}</div>` : ''}
      ${det}`;
  }

  /* =====================================================================  证据网络  */
  function netModel(ts) {
    const nodes = {}, edges = [];
    ts.forEach(t => {
      if (!t.arm_rx || !t.ctrl_rx) return;
      [t.arm_rx, t.ctrl_rx].forEach(r => { nodes[r] = nodes[r] || { id: r, inE: [], outE: [], first: 1e9 }; });
      const e = { t, from: t.ctrl_rx, to: t.arm_rx }; edges.push(e);
      nodes[t.ctrl_rx].outE.push(e); nodes[t.arm_rx].inE.push(e);
      if (!t.ongoing && t.yr != null) nodes[t.arm_rx].first = Math.min(nodes[t.arm_rx].first, t.yr);
    });
    const ids = Object.keys(nodes); ids.forEach(id => { nodes[id].depth = 0; });
    for (let it = 0; it < ids.length + 1; it++) {     // 最长路径层级；成环时最多迭代 n 次
      let ch = false;
      edges.forEach(e => { if (e.from !== e.to && nodes[e.to].depth < nodes[e.from].depth + 1 && nodes[e.from].depth < ids.length) { nodes[e.to].depth = nodes[e.from].depth + 1; ch = true; } });
      if (!ch) break;
    }
    return { nodes, edges };
  }
  /* 两个方案之间：直接比过 / 经过一个中间方案 / 不相连（只用已读出的试验；在研的另算） */
  function relation(net, a, b) {
    const r = relation_(net, a, b, false);
    if (r.hop) return r;
    return relation_(net, a, b, true).hop ? { hop: -1 } : r;      // -1：只有进行中的试验把它们连起来
  }
  function relation_(net, a, b, withOngoing) {
    const adj = id => net.edges.filter(e => (withOngoing || !e.t.ongoing) && (e.from === id || e.to === id)).map(e => (e.from === id ? e.to : e.from));
    if (adj(a).includes(b)) return { hop: 1 };
    const mids = uniq(adj(a).filter(x => adj(x).includes(b)));
    if (mids.length) return { hop: 2, via: mids };
    const seen = new Set([a]); let fr = [a], hop = 0;
    while (fr.length && hop < 8) { hop++; const nx = []; fr.forEach(x => adj(x).forEach(y => { if (!seen.has(y)) { seen.add(y); nx.push(y); } })); if (seen.has(b)) return { hop }; fr = nx; }
    return { hop: 0 };
  }
  function renderNet() {
    const ts = scope(), net = netModel(ts), svg = $('#net');
    const W = Math.max(360, svg.parentNode.getBoundingClientRect().width);
    const ids = Object.keys(net.nodes); if (!ids.length) { svg.setAttribute('viewBox', '0 0 10 10'); svg.innerHTML = ''; $('#netInfo').innerHTML = '<div class="empty">这里还没有标注方案的试验。</div>'; return net; }
    const maxD = Math.max(...ids.map(i => net.nodes[i].depth));
    const cols = maxD + 1, colW = (W - 16) / cols, bw = Math.min(196, colW - 34), bh = 34, gapY = 10;
    const byCol = Array.from({ length: cols }, () => []);
    ids.forEach(i => byCol[net.nodes[i].depth].push(net.nodes[i]));
    byCol.forEach(col => col.sort((p, q) => p.first - q.first || rxName(p.id).localeCompare(rxName(q.id), 'zh')));
    const rows = Math.max(...byCol.map(c => c.length)), H = 26 + rows * (bh + gapY) + 10;
    byCol.forEach((col, d) => { const off = 26 + ((rows - col.length) * (bh + gapY)) / 2; col.forEach((n, k) => { n.x = 8 + d * colW; n.y = off + k * (bh + gapY); }); });
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.style.height = H + 'px';
    const E = epKey(S.ep), selT = S.trial != null ? TR[S.trial] : null;
    const touch = e => !S.rx || e.from === S.rx || e.to === S.rx;
    let h = '';
    for (let d = 0; d < cols; d++) h += `<text class="gen" x="${(8 + d * colW).toFixed(1)}" y="14">${d === 0 ? '起点（只做过对照）' : `第 ${d} 代挑战者`}</text>`;
    const pairN = {}, pairHR = {};
    const drawEdge = e => {
      const a = net.nodes[e.from], b = net.nodes[e.to], key = e.from + '>' + e.to, k = (pairN[key] = (pairN[key] || 0) + 1) - 1;
      const x1 = a.x + bw, y1 = a.y + bh / 2 + k * 4 - 2, x2 = b.x, y2 = b.y + bh / 2 + k * 4 - 2;
      const back = x2 <= x1 + 4;
      const d = back ? `M${x1},${y1} C${x1 + 40},${y1 - 50} ${x2 - 40},${y2 - 50} ${x2},${y2}` : `M${x1},${y1} C${(x1 + x2) / 2},${y1} ${(x1 + x2) / 2},${y2} ${x2},${y2}`;
      const on = touch(e), isSel = selT && selT.i === e.t.i;
      const col = e.t.ongoing ? '#7d8a9c' : e.t.neg ? BAD : rxColor(e.to);
      const dash = e.t.ongoing ? ' stroke-dasharray="4 3"' : e.t.neg ? ' stroke-dasharray="2 2"' : '';
      let s = `<path d="${d}" fill="none" stroke="${isSel ? GOLD : col}" stroke-width="${isSel ? 3 : 1.5}" stroke-opacity="${on ? (e.t.ongoing ? 0.75 : 0.9) : 0.12}"${dash} data-trial="${e.t.i}" data-tip="${e.t.i}" style="cursor:pointer"/>`;
      const ep = e.t.eps.find(x => epKey(x.name) === E && x.hr != null);
      if (ep && on && !back) { const L = pairHR[key] = pairHR[key] || { x: x2 - 4, y: b.y + bh / 2 - 4, v: [] }; L.v.push(trim(ep.hr)); }
      return s;
    };
    h += net.edges.filter(e => !touch(e)).map(drawEdge).join('') + net.edges.filter(touch).map(drawEdge).join('');
    ids.forEach(id => {
      const n = net.nodes[id], first = {};
      ts.filter(t => t.arm_rx === id).forEach(t => approvedIn(t).forEach(([g, v]) => { const y = (v.date || '').slice(0, 4); if (y && (!first[g] || y < first[g])) first[g] = y; }));
      const ap = ['us', 'cn'].filter(g => first[g]).map(g => `${g === 'us' ? '美' : '中'} ${first[g]}`);
      const on = !S.rx || S.rx === id || net.edges.some(e => (e.from === S.rx && e.to === id) || (e.to === S.rx && e.from === id));
      const name = rxName(id), short = name.length > 15 ? name.slice(0, 14) + '…' : name;
      h += `<g class="nd" data-rx="${esc(id)}" opacity="${on ? 1 : 0.28}"><rect x="${n.x}" y="${n.y}" width="${bw}" height="${bh}" rx="5" fill="${S.rx === id ? '#1a2d48' : '#0f1d30'}" stroke="${S.rx === id ? GOLD : 'rgba(148,188,226,.25)'}"/>
        <rect x="${n.x}" y="${n.y}" width="4" height="${bh}" rx="2" fill="${rxColor(id)}"/>
        <text class="nl" x="${n.x + 10}" y="${n.y + 14}"><title>${esc(name)}</title>${esc(short)}</text>
        <text class="nl2" x="${n.x + 10}" y="${n.y + 27}">${esc(ap.join(' · ') || RXCLS[rxCls(id)] || '')}</text></g>`;
    });
    svg.innerHTML = h + Object.values(pairHR).map(L => `<text class="el" x="${L.x}" y="${L.y}" text-anchor="end" style="paint-order:stroke;stroke:${SURF};stroke-width:3px">${L.v.join(' · ')}</text>`).join('');
    // 说明：选中方案时，列出它和其他方案的关系
    let info = '';
    if (S.rx && net.nodes[S.rx]) {
      const others = ids.filter(x => x !== S.rx), groups = { 1: [], 2: [], 3: [], 0: [], '-1': [] };
      others.forEach(o => { const r = relation(net, S.rx, o); groups[r.hop >= 3 ? 3 : r.hop].push({ o, r }); });
      const nm = x => `<b>${esc(rxName(x))}</b>`;
      info = `${nm(S.rx)}：` + [groups[1].length ? `直接比过 ${groups[1].map(x => nm(x.o)).join('、')}` : '',
        groups[2].length ? `经过一个中间方案相连 ${groups[2].map(x => `${nm(x.o)}（经 ${x.r.via.map(rxName).map(esc).join('、')}）`).join('、')}` : '',
        groups[3].length ? `要经过两个以上中间方案 ${groups[3].map(x => nm(x.o)).join('、')}` : '',
        groups['-1'].length ? `只有进行中的试验把它们连起来（结果未出）${groups['-1'].map(x => nm(x.o)).join('、')}` : '',
        groups[0].length ? `没有任何试验把它们连起来，只能并排 ${groups[0].map(x => nm(x.o)).join('、')}` : ''].filter(Boolean).join('；') + '。间接相连只说明有路径，页面不换算、不排名。';
    } else info = '点一个方块，看它和其他方案是直接比过、经过中间方案相连，还是完全接不上。线上的数字是所选终点的 HR（每项试验自己的对照）。';
    $('#netInfo').innerHTML = info;
    return net;
  }

  /* =====================================================================  按对照分组的梯子  */
  const LO = 0.2, HI = 1.6, FW = 230;
  const xHR = v => ((Math.log(Math.max(LO, Math.min(HI, v))) - Math.log(LO)) / (Math.log(HI) - Math.log(LO))) * (FW - 16) + 8;
  function forest(e, color, neg) {
    if (!e) return '';
    if (e.hr != null) {
      const x = xHR(e.hr), a = e.ci_lo != null ? xHR(e.ci_lo) : null, b = e.ci_hi != null ? xHR(e.ci_hi) : null;
      return `<svg width="${FW}" height="18"><line x1="${xHR(1)}" x2="${xHR(1)}" y1="0" y2="18" stroke="#3a4a5e" stroke-dasharray="3 3"/>${a != null ? `<line x1="${a}" x2="${b}" y1="9" y2="9" stroke="${neg ? BAD : color}" stroke-width="2"/>` : ''}<rect x="${x - 5}" y="4" width="10" height="10" rx="2" fill="${neg ? 'none' : color}" stroke="${neg ? BAD : color}" stroke-width="1.6"/></svg>`;
    }
    if (e.unit === '%' && (e.arm != null || e.control != null)) {
      const X = v => 8 + (Math.max(0, Math.min(100, v)) / 100) * (FW - 16);
      return `<svg width="${FW}" height="18"><line x1="8" x2="${FW - 8}" y1="9" y2="9" stroke="#3a4a5e"/>${e.control != null ? `<circle cx="${X(e.control)}" cy="9" r="4.5" fill="${SURF}" stroke="#a9b8c9" stroke-width="1.6"/>` : ''}${e.arm != null ? `<circle cx="${X(e.arm)}" cy="9" r="5" fill="${color}"/>` : ''}</svg>`;
    }
    return '<span class="fp" style="font-size:11.5px;color:var(--ink-3)">只有中位数，没有 HR</span>';
  }
  function renderLadder(net) {
    const a = model(S.arena).a, ts = scope().filter(t => t.arm_rx && t.ctrl_rx), E = epKey(S.ep), EI = epInfo(E);
    const groups = {};
    ts.forEach(t => { (groups[t.ctrl_rx] = groups[t.ctrl_rx] || []).push(t); });
    const armOf = new Set(ts.filter(t => !t.ongoing && !t.neg).map(t => t.arm_rx));
    const approvedRx = new Set(ts.filter(t => approvedIn(t).length).map(t => t.arm_rx));
    const order = Object.keys(groups).sort((p, q) => ((net.nodes[p] || {}).depth || 0) - ((net.nodes[q] || {}).depth || 0) || groups[q].length - groups[p].length);
    const rowSort = (p, q) => (p.ongoing - q.ongoing) || ((p.ongoing ? (p.win ? p.win.a : 1e9) : p.yr || 0) - (q.ongoing ? (q.win ? q.win.a : 1e9) : q.yr || 0));
    const axisRow = EI.hr || ts.some(t => t.eps.some(x => epKey(x.name) === E && x.hr != null))
      ? `<div class="lad-axis"><span>试验 · 试验组方案</span><span class="md" style="text-align:right">中位数</span><svg width="${FW}" height="14">${[0.25, 0.5, 1, 1.5].map(v => `<text x="${xHR(v)}" y="11" text-anchor="middle" fill="#6f8197" font-size="10" font-family="IBM Plex Mono,monospace">${v}</text>`).join('')}</svg><span style="text-align:right">HR · ← 越左越好</span></div>`
      : `<div class="lad-axis"><span>试验 · 试验组方案</span><span class="md" style="text-align:right">数值</span><span>0 ← ${esc(EI.name || E)} → 100%（空心 = 对照）</span><span></span></div>`;
    const row = t => {
      const e = t.eps.find(x => epKey(x.name) === E && hasVal(x));
      const on = S.trial === t.i, dim = S.rx && t.arm_rx !== S.rx && t.ctrl_rx !== S.rx;
      const sub = `${esc(rxName(t.arm_rx))} · ${esc(covText(a, t))}${t.extra ? ' · 另有限定' : ''}`;
      if (t.ongoing) return `<div class="lr ongo${on ? ' on' : ''}${dim ? ' dim' : ''}" data-trial="${t.i}" data-tip="${t.i}"><div class="nm"><b>${esc(t.name)}</b>${regionTag(t.region)}<span class="tag on">进行中</span><div>${sub}</div></div><span class="md">—</span><span class="fp">预计 ${esc(t.win ? t.win.label : '未公布')}</span><span class="hr">—</span></div>`;
      const pe = primaryEp(t);
      return `<div class="lr${on ? ' on' : ''}${dim ? ' dim' : ''}" data-trial="${t.i}" data-tip="${t.i}"><div class="nm"><b>${esc(t.name)}</b>${regionTag(t.region)}${t.neg ? '<span class="tag neg">未达到</span>' : ''}<div>${sub}</div></div>
        <span class="md">${e && (e.arm != null || e.arm_nr || e.control != null) ? `${e.arm_nr ? 'NR' : fmt(e.arm)} vs ${fmt(e.control)} ${unitShort(e.unit)}` : '—'}</span>
        <span>${e ? forest(e, rxColor(t.arm_rx), t.neg) : `<span class="fp" style="font-size:11.5px;color:var(--ink-3)">没有录入 ${esc(E)}${pe ? `；主要终点 ${esc(epKey(pe.name))} ${esc(epLine(pe))}` : ''}</span>`}</span>
        <span class="hr">${e && e.hr != null ? trim(e.hr) + (e.ci_lo != null ? `<small>${trim(e.ci_lo)}–${trim(e.ci_hi)}</small>` : '') : e && e.arm != null && e.unit === '%' ? `${fmt(e.arm)}%` : '—'}</span></div>`;
    };
    const html = order.map(c => {
      const rs = groups[c].sort(rowSort), done = rs.filter(t => !t.ongoing).length, ongo = rs.length - done;
      const has = t => t.ongoing || t.eps.some(x => epKey(x.name) === E && hasVal(x));
      const main = rs.filter(has), rest = rs.filter(t => !has(t));
      const lvl = armOf.has(c) || approvedRx.has(c) ? '<span class="lvl h2h">头对头：对照是这里已经站住的方案</span>' : done >= 2 ? '<span class="lvl anchor">同一对照，可以并排</span>' : '<span class="lvl single">只有一项</span>';
      const note = (RX[c] || {}).note;
      const restLine = rest.length ? `<div class="lr-rest">没有录入 ${esc(E)} 的：${rest.map(t => { const pe = primaryEp(t); return `<a data-trial="${t.i}" data-tip="${t.i}">${esc(t.name)}</a>${pe ? `<span class="muted">（${esc(epKey(pe.name))}）</span>` : '<span class="muted">（结果待补）</span>'}`; }).join('、')}</div>` : '';
      return `<div class="grp"><div class="grp-h"><i class="sw" style="background:${rxColor(c)}"></i><b>对照：${esc(rxName(c))}</b>${lvl}<small>${done} 项已读出${ongo ? ` · ${ongo} 项进行中` : ''}${note ? ` · ${esc(note)}` : ''}</small></div>${main.map(row).join('')}${restLine}</div>`;
    }).join('');
    $('#ladder').innerHTML = html ? axisRow + html : '<div class="empty">这一格里还没有标注方案的试验。</div>';
  }

  function epTabs() {
    const ts = scope(), cnt = {};
    ts.forEach(t => t.eps.filter(hasVal).forEach(e => { const k = epKey(e.name); cnt[k] = cnt[k] || { n: 0, pri: 0 }; cnt[k].n++; if (e.primary) cnt[k].pri++; }));
    const keys = Object.keys(cnt).sort((p, q) => cnt[q].pri - cnt[p].pri || cnt[q].n - cnt[p].n || epInfo(p).i - epInfo(q).i);
    if (!keys.includes(S.ep)) S.ep = keys.includes('PFS') ? 'PFS' : keys[0] || '';
    $('#epTabs').innerHTML = keys.map(k => `<button data-ep="${esc(k)}" class="${k === S.ep ? 'on' : ''}" title="${esc(epInfo(k).name || k)}">${esc(k)}<small>${cnt[k].n}</small></button>`).join('');
  }

  /* =====================================================================  顶部、说明  */
  function renderHead() {
    $('#arenaTabs').innerHTML = ARENAS.map(a => { const M = model(a.id); const on = M.trials.filter(t => t.ongoing).length;
      return `<button data-arena="${esc(a.id)}" class="${a.id === S.arena ? 'on' : ''}" role="tab">${esc(a.name)}<small>${M.trials.length - on} 项已读出 · ${on} 项进行中</small></button>`; }).join('');
    const M = model(S.arena), a = M.a;
    $('#aTitle').textContent = a.name;
    $('#aSub').textContent = `地面 = ${a.axes.map(x => x.name).join(' × ')} 切出的 ${M.cells.length} 格病人 · 向上 = 时间（结果公布 / 预计读出）· 金色虚线平面 = 今天`;
    $('#aNote').textContent = a.note || '';
    const present = uniq(M.trials.map(t => rxCls(t.arm_rx)));
    $('#tLegend').innerHTML = Object.keys(CLS_COLOR).filter(k => present.includes(k)).map(k => `<span><i class="sw" style="background:${CLS_COLOR[k]}"></i>${esc(RXCLS[k] || k)}</span>`).join('')
      + '<span><i class="sw ghost"></i>进行中（高度 = 预计读出窗口）</span><span><i class="sw neg"></i>未达到主要终点</span><span><i class="sw tile"></i>地面越亮 = 已读出的试验越多</span>';
    $('#evScope').textContent = S.cell ? `只看 ${cellName(a, S.cell)} 这一格` : '整块战场';
  }
  function renderMethod() {
    $('#method').innerHTML = `<div><b>头对头</b>对照组就是这块地上已经获批或已经赢过的方案，比如新药直接对现行标准。可信度最高。</div>
      <div><b>同一对照，可以并排</b>几项试验都对同一个方案（化疗方案细节可能不同，见每组说明）。可以并排看 HR，但人群、地区、分析时点不同，不能直接排名。</div>
      <div><b>经中间方案相连</b>A 对 B、B 对 C：A 和 C 之间只有一条路径。页面只画出路径，不换算 HR，也不排名。</div>
      <div><b>口径</b>数字都是各试验全人群（意向治疗）的结果，不是所选格子的亚组。试验覆盖哪些格子按入组条件标注；预计读出来自登记或申办方，是估计。</div>`;
  }


  /* =====================================================================  粒子流  */
  /* 每一行 = 一群病人（一个格子），横轴 = 时间。每项试验 = 一股粒子流：从对照方案的位置流向试验组方案（在这一行里第一次读出的时间）。
     流速只编码这项试验自己的 HR（所选终点，没有就用主要终点），密度编码入组人数；在研试验停在预计读出处，未达到主要终点的半路散开。
     方案在行内的高度 = 它是第几代挑战者（只做过对照的在最下面、最左边）。 */
  const FL = { raf: 0, parts: [], streams: [], lanes: [], stations: [], sel: null, hover: null, focus: null, W: 0, H: 0 };
  const FM = { l: 186, r: 36, t: 30, b: 14 };
  const reduced = (() => { try { return matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (e) { return false; } })();
  function flowHR(t) {
    const E = epKey(S.ep), e = t.eps.find(x => epKey(x.name) === E && x.hr != null), pe = primaryEp(t);
    return e ? e.hr : pe && pe.hr != null ? pe.hr : null;
  }
  function flowLayout() {
    const M = model(S.arena), box = $('#flStage').getBoundingClientRect();
    const W = Math.max(640, box.width), H = Math.max(380, box.height);
    FL.W = W; FL.H = H;
    const lanes = M.cells.map(c => ({ cell: c, name: cellName(M.a, c), trials: M.trials.filter(t => t.cov.has(c) && t.arm_rx && t.ctrl_rx && (t.ongoing || t.yr != null)) }));
    const inner = H - FM.t - FM.b, n = lanes.length;
    let y = FM.t;
    lanes.forEach(L => { L.h = FL.focus && n > 1 ? (L.cell === FL.focus ? inner * 0.58 : (inner * 0.42) / (n - 1)) : inner / n; L.y0 = y; y += L.h; });
    const t0 = M.t0, t1 = M.t1 + 0.2, xOf = yr => FM.l + 26 + ((yr - t0) / (t1 - t0)) * (W - FM.l - FM.r - 26);
    Object.assign(FL, { lanes, t0, t1, xOf, M });
    const streams = [], stations = [];
    lanes.forEach(L => {
      const ts = L.trials, net = netModel(ts), ids = Object.keys(net.nodes);
      const maxD = Math.max(1, ...ids.map(i => net.nodes[i].depth));
      const pad = Math.min(16, L.h * 0.16), yOfD = d => L.y0 + L.h - pad - ((L.h - pad * 2) * d) / maxD;
      const node = {};
      ids.forEach(id => {
        const arm = ts.filter(t => t.arm_rx === id), done = arm.filter(t => !t.ongoing);
        let time, kind;
        if (done.length) { time = Math.min(...done.map(t => t.yr)); kind = done.every(t => t.neg) ? 'neg' : 'done'; }
        else if (arm.length) { const w = arm.map(t => t.win).filter(Boolean); time = w.length ? Math.min(...w.map(x => (x.a + x.b) / 2)) : t1 - 0.25; kind = 'gate'; }
        else { time = t0; kind = 'root'; }
        node[id] = { id, lane: L, d: net.nodes[id].depth, time, kind, x: kind === 'root' ? FM.l + 12 : xOf(time), y: yOfD(net.nodes[id].depth),
          appr: arm.some(t => approvedIn(t).length) };
      });
      /* 同一代、时间很近的方案上下错开一点 */
      const byD = {}; Object.values(node).forEach(nd => (byD[nd.d] = byD[nd.d] || []).push(nd));
      Object.values(byD).forEach(arr => { arr.sort((p, q) => p.x - q.x); let last = -1e9, k = 0; arr.forEach(nd => { k = nd.x - last < 14 ? k + 1 : 0; last = nd.x; nd.y += [0, -6, 6, -12, 12][k % 5] * Math.min(1, L.h / 90); }); });
      Object.values(node).forEach(nd => stations.push(nd));
      ts.forEach(t => {
        const a = node[t.ctrl_rx], b = node[t.arm_rx]; if (!a || !b) return;
        const x3 = t.ongoing ? (t.win ? xOf((t.win.a + t.win.b) / 2) : xOf(t1 - 0.25)) : xOf(t.yr), y3 = b.y;
        let x0 = a.x, y0 = a.y; if (x3 - x0 < 30) x0 = x3 - 30;
        const dx = x3 - x0, P = [[x0, y0], [x0 + dx * 0.5, y0], [x3 - dx * 0.5, y3], [x3, y3]];
        const pt = u => { const v = 1 - u; return [0, 1].map(k => v * v * v * P[0][k] + 3 * v * v * u * P[1][k] + 3 * v * u * u * P[2][k] + u * u * u * P[3][k]); };
        const samp = Array.from({ length: 25 }, (_, k) => pt(k / 24));
        let len = 0; for (let k = 1; k < samp.length; k++) len += Math.hypot(samp[k][0] - samp[k - 1][0], samp[k][1] - samp[k - 1][1]);
        const hr = flowHR(t), str = hr != null ? Math.max(0.05, Math.min(1.4, -Math.log(hr))) : null;
        const kind = t.ongoing ? 'gate' : t.neg ? 'neg' : 'done';
        const color = kind === 'neg' ? BAD : str == null && kind === 'done' ? '#8b98a8' : rxColor(t.arm_rx);
        const sp = str == null ? 1.5 : 0.9 + (2.8 * str) / 1.4;      // 像素 / 帧：HR 越低越快
        const nn = Math.max(0.6, Math.min(2.2, Math.sqrt((t.n || 300) / 300)));
        const rate = 0.06 * nn, wid = 2.5 + 3.2 * nn;          // 入组越多：粒子越密、流越宽
        streams.push({ t, lane: L, P, pt, samp, len, hr, kind, color, sp, rate, wid, acc: Math.random(), d: `M${x0.toFixed(1)},${y0.toFixed(1)} C${P[1].map(v => v.toFixed(1))} ${P[2].map(v => v.toFixed(1))} ${x3.toFixed(1)},${y3.toFixed(1)}` });
      });
    });
    /* 收窄的行里流挤在一起，叠加发光会变成一片白：按每行的拥挤程度压低亮度 */
    lanes.forEach(L => { const k = streams.filter(sm => sm.lane === L).length; L.dens = Math.max(0.22, Math.min(1, (L.h / Math.max(1, k)) / 9)); });
    FL.streams = streams; FL.stations = stations; FL.parts = [];
    ['flBg', 'flPt'].forEach(id => { const c = $('#' + id), r = devicePixelRatio || 1; c.width = Math.round(W * r); c.height = Math.round(H * r); c.getContext('2d').setTransform(r, 0, 0, r, 0, 0); });
    $('#flSvg').setAttribute('viewBox', `0 0 ${W} ${H}`);
    flowStatic(); flowOverlay();
    if (reduced) flowStill();
  }
  function flowStatic() {
    const g = $('#flBg').getContext('2d'), { W, H, lanes, xOf, t0, t1 } = FL;
    g.clearRect(0, 0, W, H);
    lanes.forEach((L, i) => {
      g.fillStyle = L.cell === FL.focus ? 'rgba(240,180,90,.05)' : i % 2 ? 'rgba(148,188,226,.025)' : 'rgba(0,0,0,0)'; g.fillRect(0, L.y0, W, L.h);
      g.fillStyle = 'rgba(148,188,226,.12)'; g.fillRect(0, L.y0 + L.h - 0.5, W, 1);
    });
    const xT = xOf(Y_TODAY);
    g.fillStyle = 'rgba(148,188,226,.035)'; g.fillRect(xT, FM.t, W - xT, H - FM.t - FM.b);
    for (let y = Math.ceil(t0); y <= t1; y++) { const x = xOf(y); g.fillStyle = 'rgba(148,188,226,.06)'; g.fillRect(x, FM.t, 1, H - FM.t - FM.b); }
    /* 方案站住之后，一条淡线一直延到今天：它还在这群病人身上 */
    FL.stations.forEach(nd => {
      if (nd.kind !== 'done') return;
      const c = rxColor(nd.id); g.strokeStyle = c; g.globalAlpha = 0.14; g.lineWidth = 1;
      g.beginPath(); g.moveTo(nd.x, nd.y); g.lineTo(Math.max(nd.x, xT), nd.y); g.stroke(); g.globalAlpha = 1;
    });
    g.fillStyle = 'rgba(240,180,90,.75)'; g.fillRect(xT - 0.5, FM.t - 6, 1.2, H - FM.t - FM.b + 6);
  }
  function flowOverlay() {      // 不随悬停变化的部分：年份、行名、拾取用的透明线（放在最上层，悬停时不重建，点击才不会丢）
    const { lanes, xOf, t0, t1 } = FL;
    let h = '<g id="flDyn"></g><g id="flHit">';
    const step = t1 - t0 > 14 ? 2 : 1;
    for (let y = Math.ceil(t0); y <= t1; y += step) if (Math.abs(xOf(y) - xOf(Y_TODAY)) > 34) h += `<text class="yr" x="${xOf(y).toFixed(1)}" y="18" text-anchor="middle">${y}</text>`;
    h += `<text class="today" x="${xOf(Y_TODAY).toFixed(1)}" y="18" text-anchor="middle">今天</text>`;
    lanes.forEach(L => {
      const done = L.trials.filter(t => !t.ongoing).length, on = L.trials.length - done, big = L.h > 46;
      h += `<g class="hit" data-lane="${esc(L.cell)}"><rect x="0" y="${L.y0}" width="${FM.l - 6}" height="${L.h}" fill="transparent"/>
        <text class="ln" x="14" y="${(L.y0 + L.h / 2 + (big ? -2 : 4)).toFixed(1)}"${L.cell === FL.focus ? ' style="fill:var(--gold-2)"' : ''}>${esc(L.name)}</text>
        ${big ? `<text class="ln2" x="14" y="${(L.y0 + L.h / 2 + 13).toFixed(1)}">${done} 已读出 · ${on} 在研</text>` : ''}</g>`;
    });
    FL.streams.forEach(sm => { h += `<path class="hit" d="${sm.d}" fill="none" stroke="transparent" stroke-width="10" pointer-events="stroke" data-trial="${sm.t.i}" data-tip="${sm.t.i}"/>`; });
    $('#flSvg').innerHTML = h + '</g>';
    flowDyn();
  }
  function flowDyn() {         // 随选中 / 悬停变化的部分：方案站点、标注、描边
    const focusT = FL.sel != null ? FL.sel : FL.hover;
    let h = '';
    FL.streams.forEach(sm => {
      if (focusT == null || sm.t.i !== focusT) return;
      const e = sm.samp[24];
      h += `<path d="${sm.d}" fill="none" stroke="${sm.color}" stroke-opacity=".85" stroke-width="1.4"/><circle cx="${e[0].toFixed(1)}" cy="${e[1].toFixed(1)}" r="6" fill="none" stroke="${GOLD}" stroke-width="1.5"/>`;
    });
    const placed = [], related = nd => focusT != null && (TR[focusT].arm_rx === nd.id || TR[focusT].ctrl_rx === nd.id) && TR[focusT].cov.has(nd.lane.cell);
    FL.stations.slice().sort((p, q) => p.x - q.x).forEach(nd => {
      const c = rxColor(nd.id), dim = focusT != null && !related(nd), op = dim ? 0.28 : 1;
      if (nd.kind === 'root') h += `<rect x="${nd.x - 4}" y="${nd.y - 4}" width="8" height="8" rx="1.5" fill="#7d8a9c" opacity="${op}"/>`;
      else if (nd.kind === 'gate') h += `<line x1="${nd.x}" x2="${nd.x}" y1="${nd.y - 8}" y2="${nd.y + 8}" stroke="${GOLD}" stroke-width="1.4" stroke-dasharray="2 2" opacity="${op * 0.9}"/>`;
      else h += `<circle cx="${nd.x}" cy="${nd.y}" r="4" fill="${nd.appr ? c : '#040912'}" stroke="${nd.kind === 'neg' ? BAD : c}" stroke-width="1.6" opacity="${op}"/>`;
      const show = nd.lane.cell === FL.focus ? !dim : related(nd);
      if (!show) return;
      const name = rxName(nd.id), w = name.length * 11.5 + 10;
      let lx = nd.x + 8, ly = nd.y + 4;
      if (lx + w > FL.W - 6) lx = nd.x - 8 - w;   // 靠右边的标签放到点的左边
      const free = y => !placed.some(p => p.lane === nd.lane && Math.abs(p.y - y) < 13 && p.x < lx + w && lx < p.x + p.w);
      const lo = nd.lane.y0 + 12, hi = nd.lane.y0 + nd.lane.h - 4;
      for (let k = 1; k < 30 && !free(ly); k++) { const y2 = nd.y + 4 + 13 * (k % 2 ? Math.ceil(k / 2) : -Math.ceil(k / 2)); if (y2 > lo && y2 < hi) ly = y2; }
      if (!free(ly)) return;                 // 实在放不下：悬停 / 点选时再看
      placed.push({ lane: nd.lane, x: lx, y: ly, w });
      if (Math.abs(ly - nd.y - 4) > 3) h += `<line x1="${nd.x + 4}" y1="${nd.y}" x2="${lx - 2}" y2="${ly - 4}" stroke="rgba(148,188,226,.3)" stroke-width=".8"/>`;
      h += `<text class="st on" x="${lx.toFixed(1)}" y="${ly.toFixed(1)}" style="paint-order:stroke;stroke:#040912;stroke-width:3px">${esc(name)}</text>`;
    });
    const g = document.getElementById('flDyn'); if (g) g.innerHTML = h;
  }
  function flowStep(draw = true) {
    const g = $('#flPt').getContext('2d'), { W, H } = FL, focusT = FL.sel != null ? FL.sel : FL.hover;
    if (draw) { g.globalCompositeOperation = 'destination-out'; g.fillStyle = 'rgba(0,0,0,0.13)'; g.fillRect(0, 0, W, H); g.globalCompositeOperation = 'lighter'; }
    FL.streams.forEach((sm, si) => { sm.acc += sm.rate; while (sm.acc >= 1) { sm.acc -= 1; if (FL.parts.length < 7000) FL.parts.push({ s: si, u: 0, j: (Math.random() - 0.5) * sm.wid, age: 0, a: Math.random() * 6.283 }); } });
    const keep = [];
    FL.parts.forEach(p => {
      const sm = FL.streams[p.s]; p.age++;
      let alpha = 0.85, x, y;
      if (sm.kind === 'gate' && p.u >= 0.96) {
        /* 到了预计读出处：围着闸口打转，等结果 */
        const e = sm.samp[24]; p.a += 0.05; const r = 3 + (p.age % 97) / 97 * 5;
        x = e[0] - 3 + Math.cos(p.a) * r * 0.7; y = e[1] + Math.sin(p.a) * r; alpha = 0.6;
        if (p.age > 520) return;
      } else {
        p.u += sm.sp / sm.len;
        if (sm.kind === 'neg' && p.u > 0.55) { p.j += (Math.random() - 0.5) * 2.4; alpha = Math.max(0, 0.85 - (p.u - 0.55) * 4); if (alpha <= 0) return; }
        if (sm.kind === 'done' && p.u >= 1) return;
        const q = sm.pt(Math.min(1, p.u)); x = q[0]; y = q[1] + p.j;
        if (sm.kind === 'done' && p.u > 0.9) alpha = (1 - p.u) * 8.5;
      }
      if (focusT != null && sm.t.i !== focusT) alpha *= 0.1;
      if (draw) { g.globalAlpha = alpha * 0.62 * sm.lane.dens; g.drawImage(sprite(sm.color), x - 3, y - 3, 6, 6); }
      keep.push(p);
    });
    FL.parts = keep; if (draw) { g.globalAlpha = 1; g.globalCompositeOperation = 'source-over'; }
  }
  const SPR = {};
  function sprite(color) {      // 发光的小点：中间亮、边缘淡
    if (SPR[color]) return SPR[color];
    const c = document.createElement('canvas'); c.width = c.height = 12; const g = c.getContext('2d'), gr = g.createRadialGradient(6, 6, 0, 6, 6, 6);
    gr.addColorStop(0, color); gr.addColorStop(0.45, color); gr.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = gr; g.fillRect(0, 0, 12, 12); return (SPR[color] = c);
  }
  function flowStill() {   // 不动画时：沿每股流画一串点
    const g = $('#flPt').getContext('2d'); g.clearRect(0, 0, FL.W, FL.H);
    FL.streams.forEach(sm => { const n = Math.max(6, Math.round(sm.len / 9)); for (let k = 0; k <= n; k++) { const u = k / n; if (sm.kind === 'neg' && u > 0.7) break; const q = sm.pt(u); g.globalAlpha = 0.75; g.fillStyle = sm.color; g.fillRect(q[0] - 1, q[1] - 1, 2, 2); } });
    g.globalAlpha = 1;
  }
  function flowLoop() { flowStep(); FL.raf = requestAnimationFrame(flowLoop); }
  function flowStart() { flowStop(); flowHead(); flowLayout(); if (!reduced) { for (let k = 0; k < 900; k++) flowStep(false); for (let k = 0; k < 30; k++) flowStep(); flowLoop(); } }
  function flowStop() { if (FL.raf) cancelAnimationFrame(FL.raf); FL.raf = 0; }
  function flowHead() {
    const M = model(S.arena), ts = M.trials, cnt = {};
    $('#flTitle').textContent = M.a.name;
    const present = uniq(ts.map(t => rxCls(t.arm_rx)));
    $('#flLegend').innerHTML = Object.keys(CLS_COLOR).filter(k => present.includes(k) && k !== 'chemo').map(k => `<span><i class="sw" style="background:${CLS_COLOR[k]}"></i>${esc(RXCLS[k] || k)}</span>`).join('')
      + `<span><i class="sw" style="background:#8b98a8"></i>没有这个终点的 HR</span><span><i class="sw neg"></i>未达到</span><span><i class="sw" style="background:transparent;border-left:2px dashed ${GOLD}"></i>预计读出</span>`;
    ts.forEach(t => t.eps.filter(e => e.hr != null).forEach(e => { const k = epKey(e.name); cnt[k] = (cnt[k] || 0) + 1; }));
    const keys = Object.keys(cnt).sort((p, q) => cnt[q] - cnt[p]);
    if (!keys.includes(S.ep)) S.ep = keys.includes('PFS') ? 'PFS' : keys[0] || '';
    $('#flEp').innerHTML = keys.map(k => `<button data-ep="${esc(k)}" class="${k === S.ep ? 'on' : ''}">${esc(k)} HR<small>${cnt[k]}</small></button>`).join('');
  }
  function flowCard() {
    const c = $('#flCard');
    if (FL.sel == null) { c.hidden = true; return; }
    const t = TR[FL.sel], a = A_BY[t.arena], pe = primaryEp(t), hr = flowHR(t);
    const lanes = FL.lanes.filter(L => t.cov.has(L.cell)).map(L => L.name);
    c.innerHTML = `<button class="x" data-flclose="1" aria-label="关闭">×</button><b>${esc(t.name)}</b>${regionTag(t.region)}${t.neg ? '<span class="tag neg">未达到</span>' : ''}${t.ongoing ? '<span class="tag on">进行中</span>' : ''}
      <div>${esc(rxName(t.arm_rx))} <span class="muted">对</span> ${esc(t.comparator || rxName(t.ctrl_rx))}</div>
      <div class="muted">${t.ongoing ? `预计 ${esc(t.win ? t.win.label : '未公布')}` : `${esc((t.date || '').slice(0, 7))} · ${pe ? esc(epKey(pe.name)) + ' ' + esc(epLine(pe)) : '结果待补'}`}</div>
      <div style="margin-top:6px">同时出现在 ${lanes.length} 群病人里：${lanes.map(esc).join('、')}</div>
      ${hr != null ? `<div class="muted">流速用的 HR：${trim(hr)}${t.eps.some(e => epKey(e.name) === epKey(S.ep) && e.hr != null) ? `（${esc(S.ep)}）` : '（主要终点）'}</div>` : ''}
      <div class="row"><button data-flfield="${t.i}">在战场里看</button></div>`;
    /* 卡片放在离这股流终点最远的角上，别挡住它要去的地方 */
    const ends = FL.streams.filter(sm => sm.t.i === t.i).map(sm => sm.samp[24]);
    const ex = ends.length ? ends.reduce((a, e) => a + e[0], 0) / ends.length : FL.W, ey = ends.length ? ends.reduce((a, e) => a + e[1], 0) / ends.length : 0;
    const left = ex > FL.W * 0.55, top = ey > FL.H * 0.5;
    c.style.left = left ? (FM.l + 12) + 'px' : 'auto'; c.style.right = left ? 'auto' : '12px';
    c.style.top = top ? '12px' : 'auto'; c.style.bottom = top ? 'auto' : '12px';
    c.hidden = false;
  }
  function bindFlow() {
    const svg = $('#flSvg');
    svg.addEventListener('mouseover', ev => { const el = ev.target.closest('[data-trial]'); const v = el ? +el.dataset.trial : null; if (v !== FL.hover) { FL.hover = v; if (FL.sel == null) flowDyn(); } });
    svg.addEventListener('mouseleave', () => { FL.hover = null; if (FL.sel == null) flowDyn(); });
    svg.addEventListener('click', ev => {
      const tEl = ev.target.closest('[data-trial]'), lEl = ev.target.closest('[data-lane]');
      if (tEl) { const i = +tEl.dataset.trial; FL.sel = FL.sel === i ? null : i; flowDyn(); flowCard(); return; }
      if (lEl) { FL.focus = FL.focus === lEl.dataset.lane ? null : lEl.dataset.lane; flowLayout(); if (!reduced) for (let k = 0; k < 900; k++) flowStep(false); return; }
      FL.sel = null; flowDyn(); flowCard();
    });
    $('#flCard').addEventListener('click', ev => {
      const b = ev.target.closest('button'); if (!b) return;
      if (b.dataset.flclose) { FL.sel = null; flowDyn(); flowCard(); }
      if (b.dataset.flfield) { const i = +b.dataset.flfield; S.trial = i; S.cell = null; S.rx = null; setMode('field'); }
    });
  }

  /* =====================================================================  生态位  */
  /* 横轴 = 试验首次公布主要结果的时间；纵轴 = 同一个口径：两组中位数（月）/ 试验组比对照组多出的月数 / HR。
     每项试验一根竖线（空心 = 对照组，实心 = 试验组）。关注的药全部点亮；和关注的试验对同一个（或同一类）对照的次之；
     把这个对照扶上位的试验也标出来；其余变淡。这一口径没有数据的、还在进行中的，放在图下方的两条带里，横轴对齐。 */
  const NI = { ep: '', y: '', filt: {}, focus: null, arena: null, boxes: [] };
  const NY = { med: '两组中位数', gain: '多出几个月', hr: 'HR' };
  const MC = document.createElement('canvas').getContext('2d');
  const tw = (s, px) => { MC.font = `${px}px "PingFang SC","Hiragino Sans GB","Microsoft YaHei","Noto Sans CJK SC",sans-serif`; return MC.measureText(s).width; };
  const niEp = (t, ep) => t.eps.find(e => epKey(e.name) === ep);
  const hasAny = e => hasVal(e) || (e && e.diff != null);
  const f1 = v => (+v).toFixed(1);
  const gainOf = e => (!e ? null : e.diff != null ? e.diff : e.arm != null && e.control != null ? +(e.arm - e.control).toFixed(2) : null);
  const epDate = (t, e) => (e && e.date) || t.date || '';
  const isNew = (t, e) => { const y = ym2y(epDate(t, e)); return y != null && Y_TODAY - y <= 0.75 && Y_TODAY - y >= -0.1; };
  const latestDate = t => t.eps.map(e => e.date || '').concat(t.date || '').filter(Boolean).sort().pop() || '';
  const rxSimilar = (p, q) => p && q && p !== q && RX[p] && RX[q] && rxCls(p) === rxCls(q) && (RX[p].backbone || '') === (RX[q].backbone || '');
  function niVal(t, ep, mode) {
    const e = niEp(t, ep); if (!e) return null;
    if (mode === 'med') return e.control != null && (e.arm != null || e.arm_nr) ? { c: e.control, a: e.arm_nr ? null : e.arm, nr: !!e.arm_nr, e } : null;
    if (mode === 'gain') { const g = gainOf(e); return g != null ? { g, e } : null; }
    return e.hr != null ? { h: e.hr, lo: e.ci_lo, hi: e.ci_hi, e } : null;
  }
  function niMatch(a, t) {
    const sel = a.axes.map(ax => NI.filt[ax.id] || null);
    return sel.every(v => !v) || [...t.cov].some(k => k.split('|').every((v, j) => !sel[j] || sel[j] === v));
  }
  function niFocus(i, adapt) {        // adapt：换关注对象时，纵轴口径、病人群跟着它走
    NI.focus = i; const t = i != null ? TR[i] : null; if (!t || !adapt) return;
    const a = A_BY[t.arena]; NI.filt = {};
    a.axes.forEach(ax => { const pick = (t.cells || {})[ax.id]; if (pick && pick.length === 1) NI.filt[ax.id] = pick[0]; });
    const pe = t.eps.find(e => e.primary && hasAny(e)) || t.eps.find(hasAny);
    if (pe) NI.ep = epKey(pe.name);
    NI.y = ['med', 'gain', 'hr'].find(m => niVal(t, NI.ep, m)) || 'med';
  }
  function niDefaults() {
    const M = model(S.arena); NI.arena = S.arena;
    const done = M.trials.filter(t => !t.ongoing && t.eps.some(hasAny)).sort((p, q) => latestDate(q).localeCompare(latestDate(p)));
    NI.ep = 'PFS'; NI.y = 'med'; NI.filt = {};
    niFocus(done.length ? done[0].i : null, true);
  }
  function niHead() {
    const M = model(S.arena), a = M.a;
    $('#niTitle').textContent = a.name;
    const cnt = {}; M.trials.forEach(t => t.eps.forEach(e => { if (hasAny(e)) { const k = epKey(e.name); cnt[k] = (cnt[k] || 0) + 1; } }));
    const keys = Object.keys(cnt).filter(k => cnt[k] >= 2).sort((p, q) => (epInfo(p).i - epInfo(q).i) || (cnt[q] - cnt[p]));
    if (!keys.includes(NI.ep) && keys.length) NI.ep = keys.includes('PFS') ? 'PFS' : keys[0];
    $('#niEp').innerHTML = keys.map(k => `<button data-niep="${esc(k)}" class="${k === NI.ep ? 'on' : ''}">${esc(k)}<small>${cnt[k]}</small></button>`).join('');
    $('#niY').innerHTML = Object.entries(NY).map(([k, n]) => `<button data-niy="${k}" class="${k === NI.y ? 'on' : ''}">${n}</button>`).join('');
    $('#niFilt').innerHTML = a.axes.map(ax => `<div class="ni-ax"><span>${esc(ax.name)}</span><button data-niax="${esc(ax.id)}" data-niv="" class="${!NI.filt[ax.id] ? 'on' : ''}">不限</button>${ax.values.map(v => `<button data-niax="${esc(ax.id)}" data-niv="${esc(v.id)}" class="${NI.filt[ax.id] === v.id ? 'on' : ''}">${esc(v.name)}</button>`).join('')}</div>`).join('');
    const by = {}; M.trials.filter(t => !t.ongoing && t.eps.some(hasAny)).forEach(t => { const d = latestDate(t); if (!by[t.drug] || d > by[t.drug].d) by[t.drug] = { d, i: t.i }; });
    const ft = NI.focus != null ? TR[NI.focus] : null;
    $('#niDrug').innerHTML = Object.entries(by).sort((p, q) => q[1].d.localeCompare(p[1].d)).map(([d, o]) => `<option value="${o.i}"${ft && ft.drug === d ? ' selected' : ''}>${esc(drugName(d))} · ${esc(o.d.slice(0, 7))}</option>`).join('');
    const yTxt = { med: `纵轴：中位 ${NI.ep}（月）。空心 = 对照组，实心 = 试验组，竖线越长 = 多出越多`,
      gain: `纵轴：试验组比对照组多出的中位 ${NI.ep}（月）。杆的颜色 = 对照方案的类别，圆点 = 试验组方案的类别`,
      hr: `纵轴：${NI.ep} HR（对数刻度，越往上 HR 越低）。每项试验对的是它自己的对照`}[NI.y];
    $('#niSub').textContent = `横轴：试验首次公布结果的时间 · ${yTxt}`;
    const present = uniq(M.trials.flatMap(t => [rxCls(t.arm_rx), rxCls(t.ctrl_rx)]));
    $('#niLegend').innerHTML = Object.keys(CLS_COLOR).filter(k => present.includes(k)).map(k => `<span><i class="sw" style="background:${CLS_COLOR[k]}"></i>${esc(RXCLS[k] || k)}</span>`).join('')
      + `<span><i class="sw" style="background:transparent;border:2px solid ${GOLD};border-radius:50%"></i>正在看的试验</span><span><i class="sw neg"></i>未达到主要终点</span><span><b style="color:${GOLD};font-weight:500">新</b> 近 9 个月公布</span>`;
  }
  function niRender() {
    const M = model(S.arena), a = M.a, stage = $('#niStage'), svg = $('#niSvg');
    const W = Math.max(620, stage.clientWidth), ep = NI.ep, mode = NI.y;
    const ft = NI.focus != null ? TR[NI.focus] : null;
    const ts = M.trials.filter(t => niMatch(a, t));
    const shown = [], miss = [], ongo = [];
    ts.forEach(t => { if (t.ongoing) { ongo.push(t); return; } if (t.yr == null) return; const v = niVal(t, ep, mode); (v ? shown : miss).push(v ? { t, v } : t); });
    const role = t => !ft ? 'other' : t.i === ft.i ? 'focus' : t.drug === ft.drug ? 'me' : ft.ctrl_rx && t.arm_rx === ft.ctrl_rx ? 'base'
      : ft.ctrl_rx && t.ctrl_rx === ft.ctrl_rx ? 'peer' : rxSimilar(t.ctrl_rx, ft.ctrl_rx) ? 'kin' : 'other';
    const P = { l: 60, r: 150, t: 28 };
    const ys = shown.map(s => s.t.yr).concat(miss.map(t => t.yr));
    const wins = ongo.filter(t => t.win).map(t => Math.min((t.win.a + t.win.b) / 2, Y_TODAY + 3.6));
    const t0 = Math.floor(Math.min(...ys, Y_TODAY - 4)) - 0.35, t1 = Math.max(Y_TODAY + 0.8, ...wins, ...ys) + 0.35;
    const xOf = y => P.l + ((y - t0) / (t1 - t0)) * (W - P.l - P.r);
    const PH = Math.round(Math.max(280, Math.min(430, innerHeight * 0.42)));
    const yTop = P.t, yBot = P.t + PH;
    /* 纵轴 */
    let yOf, ticks = [], yLab;
    if (mode === 'hr') {
      const lo = 0.2, hi = 1.4; yOf = v => yTop + ((Math.log(Math.max(lo, Math.min(hi, v))) - Math.log(lo)) / (Math.log(hi) - Math.log(lo))) * PH;
      ticks = [0.25, 0.4, 0.5, 0.6, 0.7, 0.8, 1, 1.25]; yLab = `${ep} HR`;
    } else {
      const vals = mode === 'med' ? shown.flatMap(s => [s.v.c, s.v.a].filter(v => v != null)) : shown.map(s => s.v.g);
      const vmax = Math.max(mode === 'med' ? 8 : 3, ...vals), vmin = mode === 'med' ? 0 : Math.min(0, ...vals);
      const step = vmax - vmin > 30 ? 5 : vmax - vmin > 12 ? 2 : 1;
      const top = Math.ceil((vmax * 1.06 + (mode === 'med' ? 1 : 0.4)) / step) * step, bot = Math.floor(vmin / step) * step;
      yOf = v => yBot - ((v - bot) / (top - bot)) * PH;
      for (let v = bot; v <= top + 1e-9; v += step) ticks.push(+v.toFixed(2));
      yLab = mode === 'med' ? `中位 ${ep}（月）` : `多出的中位 ${ep}（月）`;
    }
    let h = '';
    ticks.forEach(v => { const y = yOf(v); h += `<line x1="${P.l}" x2="${W - P.r + 30}" y1="${y.toFixed(1)}" y2="${y.toFixed(1)}" stroke="${(mode === 'hr' && v === 1) || (mode === 'gain' && v === 0) ? 'rgba(148,188,226,.4)' : 'rgba(148,188,226,.08)'}"/>
      <text class="ax" x="${P.l - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end">${mode === 'gain' && v > 0 ? '+' : ''}${trim(v)}</text>`; });
    if (mode === 'hr') h += `<text class="sh" x="${W - P.r + 30}" y="${(yOf(1) - 5).toFixed(1)}" text-anchor="end">HR = 1：和对照一样</text>`;
    if (mode === 'gain') h += `<text class="sh" x="${W - P.r + 30}" y="${(yOf(0) - 5).toFixed(1)}" text-anchor="end">0 = 和对照一样</text>`;
    h += `<text class="axt" x="12" y="${(yTop + PH / 2).toFixed(1)}" transform="rotate(-90 12 ${(yTop + PH / 2).toFixed(1)})" text-anchor="middle">${esc(yLab)}${mode === 'hr' ? ' ↑ 越低' : ''}</text>`;
    const yStep = t1 - t0 > 12 ? 2 : 1;
    for (let y = Math.ceil(t0); y <= t1; y += yStep) if (Math.abs(xOf(y) - xOf(Y_TODAY)) > 26) h += `<text class="ax" x="${xOf(y).toFixed(1)}" y="${yBot + 18}" text-anchor="middle">${y}</text>`;
    /* 两组中位数口径：把“对手”在它自己站上来的试验里的水平画成一条参考线（只是参照，不是关注试验的对照组数值） */
    if (mode === 'med' && ft) shown.filter(s => ft.ctrl_rx && s.t.arm_rx === ft.ctrl_rx && s.v.a != null).forEach(s => {
      const yy = yOf(s.v.a), x0 = xOf(s.t.yr);
      h += `<line x1="${x0.toFixed(1)}" x2="${W - P.r + 30}" y1="${yy.toFixed(1)}" y2="${yy.toFixed(1)}" stroke="${rxColor(s.t.arm_rx)}" stroke-opacity=".45" stroke-dasharray="2 4"/>
        <text class="sh" x="${W - P.r + 30}" y="${(yy - 5).toFixed(1)}" text-anchor="end">${esc(rxName(s.t.arm_rx))} 在 ${esc(s.t.name)} 里：${trim(s.v.a)} 月</text>`; });
    /* 点的横向位置：同一时间的错开一点 */
    shown.sort((p, q) => p.t.yr - q.t.yr || p.t.i - q.t.i);
    let px = -1e9; shown.forEach(s => { let x = xOf(s.t.yr); if (x - px < 8) x = px + 8; s.x = x; px = x; });
    const order = { other: 0, kin: 1, peer: 2, base: 3, me: 4, focus: 5 };
    shown.sort((p, q) => order[role(p.t)] - order[role(q.t)]);
    const labels = [];
    shown.forEach(s => {
      const t = s.t, r = role(t), x = s.x, op = r === 'other' ? 0.38 : r === 'kin' ? 0.62 : 1, armC = rxColor(t.arm_rx), ctlC = rxColor(t.ctrl_rx);
      const sw = r === 'focus' || r === 'me' ? 2.6 : 1.6, nw = isNew(t, s.v.e);
      let g = `<g data-nitrial="${t.i}" data-tip="${t.i}" opacity="${op}">`, ya;
      if (mode === 'med') {
        const yc = yOf(s.v.c); ya = s.v.nr ? yTop + 6 : yOf(s.v.a);
        g += `<line x1="${x}" x2="${x}" y1="${yc.toFixed(1)}" y2="${ya.toFixed(1)}" stroke="${armC}" stroke-width="${sw}" stroke-opacity=".75"${s.v.nr ? ' stroke-dasharray="3 3"' : ''}/>
          <circle cx="${x}" cy="${yc.toFixed(1)}" r="4.2" fill="#040912" stroke="${ctlC}" stroke-width="1.8"/>`;
        g += s.v.nr ? `<path d="M${x - 5} ${ya + 7} L${x} ${ya - 2} L${x + 5} ${ya + 7} Z" fill="${t.neg ? BAD : armC}"/>` : `<circle cx="${x}" cy="${ya.toFixed(1)}" r="5.2" fill="${t.neg ? '#040912' : armC}" stroke="${t.neg ? BAD : '#040912'}" stroke-width="${t.neg ? 2 : 1.5}"/>`;
      } else if (mode === 'gain') {
        const y0 = yOf(0); ya = yOf(s.v.g);
        g += `<line x1="${x}" x2="${x}" y1="${y0.toFixed(1)}" y2="${ya.toFixed(1)}" stroke="${ctlC}" stroke-width="${sw + 0.6}"${s.v.e.diff != null && s.v.e.arm == null ? ' stroke-dasharray="4 3"' : ''}/>
          <circle cx="${x}" cy="${ya.toFixed(1)}" r="5.2" fill="${t.neg ? '#040912' : armC}" stroke="${t.neg ? BAD : '#040912'}" stroke-width="${t.neg ? 2 : 1.5}"/>`;
      } else {
        ya = yOf(s.v.h);
        if (s.v.lo != null && s.v.hi != null) g += `<line x1="${x}" x2="${x}" y1="${yOf(s.v.lo).toFixed(1)}" y2="${yOf(s.v.hi).toFixed(1)}" stroke="${ctlC}" stroke-width="${sw}" stroke-opacity=".8"/>`;
        g += `<circle cx="${x}" cy="${ya.toFixed(1)}" r="5.2" fill="${t.neg ? '#040912' : armC}" stroke="${t.neg ? BAD : ctlC}" stroke-width="2"/>`;
      }
      if (r === 'focus') g += `<circle cx="${x}" cy="${ya.toFixed(1)}" r="10" fill="none" stroke="${GOLD}" stroke-width="1.6"/>`;
      g += `<rect x="${x - 5}" y="${Math.min(ya, yBot) - 8}" width="10" height="${Math.abs(yBot - ya) + 16}" fill="transparent"/></g>`;
      h += g;
      if (r !== 'other') {
        const val = mode === 'med' ? `${s.v.nr ? '未到中位' : trim(s.v.a)} vs ${trim(s.v.c)}` : mode === 'gain' ? `${s.v.g > 0 ? '+' : ''}${f1(s.v.g)} 月${s.v.e.diff != null && s.v.e.arm == null ? '（只公布差值）' : ''}` : `HR ${trim(s.v.h)}`;
        labels.push({ t, r, x, y: ya, name: t.name + (t.neg ? '（未达到）' : ''), val, nw });
      }
    });
    /* 标注：优先级高的先放；放不下就上下挪，挪太远就省掉（悬停仍可看） */
    const placed = [];
    labels.sort((p, q) => order[q.r] - order[p.r]).forEach(L => {
      const fs = L.r === 'peer' || L.r === 'kin' ? 11.5 : 12, w = tw(L.name, fs) + tw(' ' + L.val, 11) + (L.nw ? 18 : 0) + 4;
      let lx = L.x + 10; if (lx + w > W - 6) lx = L.x - 10 - w;
      const free = y => !placed.some(p => Math.abs(p.y - y) < 14 && p.x < lx + w && lx < p.x + p.w) && y > yTop - 6 && y < yBot + 4;
      let ly = L.y + 4;
      for (let k = 1; k < 16 && !free(ly); k++) ly = L.y + 4 + 14 * (k % 2 ? Math.ceil(k / 2) : -Math.ceil(k / 2));
      if (!free(ly)) return;
      placed.push({ x: lx, y: ly, w });
      if (Math.abs(ly - L.y - 4) > 3) h += `<line x1="${L.x + (lx > L.x ? 6 : -6)}" y1="${L.y.toFixed(1)}" x2="${lx > L.x ? lx - 2 : lx + w + 2}" y2="${(ly - 4).toFixed(1)}" stroke="rgba(148,188,226,.35)" stroke-width=".8"/>`;
      h += `<text class="lab${L.r === 'peer' || L.r === 'kin' ? ' peer' : ''}" x="${lx.toFixed(1)}" y="${ly.toFixed(1)}" data-nitrial="${L.t.i}">${esc(L.name)} <tspan class="v">${esc(L.val)}</tspan>${L.nw ? ' <tspan class="new">新</tspan>' : ''}</text>`;
    });
    /* 下方两条带：这一口径没有数据的 / 进行中的 */
    let y = yBot + 34;
    const chipRow = (items, title, hot) => {
      if (!items.length) return;
      h += `<text class="sh" x="12" y="${y + 4}">${esc(title)}</text>`; y += 12;
      const rows = []; const out = [];
      items.forEach(it => { const w = tw(it.txt, 11.5) + 20; let x = Math.max(P.l, Math.min(W - w - 6, it.x - w / 2)); if (it.right) x = W - w - 6;
        let r = rows.findIndex(end => end < x - 5); if (r < 0) { r = rows.length; rows.push(-1e9); } if (r > 7) return; rows[r] = x + w; out.push({ ...it, x, w, r }); });
      out.forEach(c => { const cy = y + c.r * 24; h += `<g class="chip${hot(c.t) === 2 ? ' hot' : hot(c.t) === 1 ? ' me' : ''}" data-nitrial="${c.t.i}" data-tip="${c.t.i}"><rect x="${c.x.toFixed(1)}" y="${cy}" width="${c.w.toFixed(1)}" height="19" rx="9.5"/><text x="${(c.x + 7).toFixed(1)}" y="${cy + 13.5}">${esc(c.txt)}</text></g>`; });
      y += Math.min(rows.length, 8) * 24 + 14;
    };
    const missTxt = t => { const e = niEp(t, ep); if (!e) return `${t.name} · 未录 ${ep}`; const g = gainOf(e);
      return `${t.name} · ${e.arm_nr ? '试验组未到中位' : g != null && mode !== 'gain' ? `+${f1(g)} 月` : e.hr != null ? `HR ${trim(e.hr)}` : '数值未公布'}`; };
    const hotOf = t => !ft ? 0 : t.i === ft.i || t.drug === ft.drug ? 2 : ft.ctrl_rx && (t.ctrl_rx === ft.ctrl_rx || rxSimilar(t.ctrl_rx, ft.ctrl_rx)) ? 1 : 0;
    chipRow(miss.sort((p, q) => p.yr - q.yr).map(t => ({ t, x: xOf(t.yr), txt: missTxt(t) })), `这个口径没有数据（${miss.length}）`, hotOf);
    const dated = ongo.filter(t => t.win).sort((p, q) => p.win.a - q.win.a), undated = ongo.filter(t => !t.win);
    chipRow(dated.map(t => ({ t, x: xOf(Math.min((t.win.a + t.win.b) / 2, Y_TODAY + 3.6)), txt: `${t.name} · ${t.win.label.replace(/ 年/, '')}` })), `进行中 · 预计读出（${dated.length}）`, hotOf);
    if (undated.length) {        // 没公布读出时间的：不按时间放，顺排一行
      h += `<text class="sh" x="12" y="${y + 4}">进行中 · 读出时间未公布（${undated.length}）</text>`; y += 12;
      let x = P.l, row = 0;
      undated.forEach(t => { const w = tw(t.name, 11.5) + 20; if (x + w > W - 8) { x = P.l; row++; } const hv = hotOf(t);
        h += `<g class="chip${hv === 2 ? ' hot' : hv === 1 ? ' me' : ''}" data-nitrial="${t.i}" data-tip="${t.i}"><rect x="${x.toFixed(1)}" y="${y + row * 24}" width="${w.toFixed(1)}" height="19" rx="9.5"/><text x="${(x + 7).toFixed(1)}" y="${y + row * 24 + 13.5}">${esc(t.name)}</text></g>`; x += w + 6; });
      y += (row + 1) * 24 + 10;
    }
    const H = y + 4, xt = xOf(Y_TODAY);
    h = `<line x1="${xt}" x2="${xt}" y1="${yTop - 10}" y2="${H - 8}" stroke="${GOLD}" stroke-opacity=".5" stroke-dasharray="4 4"/><text x="${xt}" y="${yTop - 14}" text-anchor="middle" style="fill:${GOLD};font-size:11px">今天</text>` + h;
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('height', H); svg.innerHTML = h;
  }
  function niRow(t, M, why) {
    const e = t.eps.find(x => epKey(x.name) === NI.ep && hasAny(x)) || primaryEp(t) || t.eps.find(hasAny);
    const g = gainOf(e), out = !niMatch(M.a, t);
    const r2 = t.ongoing ? `进行中 · 预计 ${t.win ? t.win.label : '未公布'}` : `${(t.date || '').slice(0, 7)} · ${e ? `${epKey(e.name)} ${epLine(e)}${g != null && e.arm == null ? `，多出 ${f1(g)} 个月` : g != null ? `（+${f1(g)}）` : ''}` : '结果待补'}${t.neg ? ' · 未达到' : ''}`;
    return `<button class="ni-row${out ? ' out' : ''}" data-nitrial="${t.i}"><b>${esc(t.name)}</b> ${esc(rxName(t.arm_rx))}${why ? ` <span class="muted">对 ${esc(rxName(t.ctrl_rx))}</span>` : ''}${regionTag(t.region)}<span class="r2">${esc(r2)}${out ? ' · 不在当前病人群' : ''}</span></button>`;
  }
  /* 全景页（网站版）：PAGES.hub 是全景页网址，PAGES.hubR = {药物 id: 全景页键} */
  const hubDrug = id => { const key = PAGES.hub && (PAGES.hubR || {})[id]; return key ? `<a class="hublink" href="${esc(PAGES.hub + '#' + key)}" target="_top">在整个项目里看${esc(drugName(id))} ↗</a>` : ''; };
  function niCard() {
    const c = $('#niCard'), M = model(S.arena), a = M.a, t = NI.focus != null ? TR[NI.focus] : null;
    if (!t || t.arena !== S.arena) { c.innerHTML = '<div class="muted">点图里的任意一项试验，看它在这块战场里的位置：打的是谁、谁还在打同一个对手、同一个药还有哪些试验。</div>'; return; }
    const eps = t.eps.filter(e => hasAny(e) || e.note).sort((p, q) => (q.primary ? 1 : 0) - (p.primary ? 1 : 0));
    const epH = eps.map(e => { const g = gainOf(e), nv = isNew(t, e);
      const main = hasVal(e) || e.diff != null ? `${epLine(e)}${e.diff != null && e.arm == null ? `${e.hr != null ? '；' : ''}中位数多出 ${f1(e.diff)} 个月（两组中位数未公布）` : g != null ? `（+${f1(g)}）` : ''}` : '数值未公布';
      return `<div class="ni-ep"><b>${esc(epKey(e.name))}${e.primary ? '<small>主要</small>' : ''}</b><span>${esc(main)}</span>${e.note ? `<i>${esc(e.note)}</i>` : ''}<em class="${nv ? 'new' : ''}">${esc(epDate(t, e).slice(0, 10))}${nv ? ' · 新' : ''}</em></div>`; }).join('');
    const pool = M.trials.filter(x => x.i !== t.i);
    const base = pool.filter(x => t.ctrl_rx && x.arm_rx === t.ctrl_rx && !x.ongoing);
    const peers = pool.filter(x => t.ctrl_rx && x.ctrl_rx === t.ctrl_rx && x.drug !== t.drug);
    const kin = pool.filter(x => rxSimilar(x.ctrl_rx, t.ctrl_rx) && x.drug !== t.drug);
    const mine = pool.filter(x => x.drug === t.drug);
    const sortT = l => l.sort((p, q) => (p.ongoing - q.ongoing) || String(p.date || (p.win ? p.win.a : 'z')).localeCompare(String(q.date || (q.win ? q.win.a : 'z'))));
    const apr = approvedIn(t).map(([g, v]) => `${g === 'cn' ? '中国' : g === 'us' ? '美国' : g}${v.status === 'accel' ? '加速' : ''}获批${v.date ? ' ' + String(v.date).slice(0, 7) : ''}`).join('、');
    c.innerHTML = `<h3>${esc(t.name)}</h3>${regionTag(t.region)}${t.neg ? '<span class="tag neg">未达到</span>' : ''}${t.n ? `<span class="tag">n=${t.n}</span>` : ''}${t.nct ? `<span class="tag">${esc(t.nct)}</span>` : ''}
      <div class="who">${esc(rxName(t.arm_rx))} <span class="muted">对</span> ${esc(rxName(t.ctrl_rx))}</div>
      ${hubDrug(t.drug)}
      <div class="cov">覆盖：${esc(covText(a, t))}${t.population ? ' · ' + esc(t.population) : ''}${apr ? ' · ' + esc(apr) : ''}</div>
      ${epH || '<div class="muted" style="margin-top:6px">结果待补</div>'}
      ${t.note ? `<div class="cov" style="margin-top:4px">${esc(t.note)}</div>` : ''}
      <h4>它打的对手怎么站上来的<small>${esc(rxName(t.ctrl_rx))}</small></h4>
      ${base.length ? sortT(base).map(x => niRow(x, M, true)).join('') : `<div class="muted">这块战场上没有录到“${esc(rxName(t.ctrl_rx))}”自己作为试验组的试验。</div>`}
      <h4>同一个对手的其他挑战者<small>${peers.length} 项</small></h4>
      ${peers.length ? sortT(peers).map(x => niRow(x, M)).join('') : '<div class="muted">没有别的试验也对这个方案。</div>'}
      <h4>${esc(drugName(t.drug))}在这块战场的其他试验<small>${mine.length} 项</small></h4>
      ${mine.length ? sortT(mine).map(x => niRow(x, M, true)).join('') : '<div class="muted">没有。</div>'}
      ${kin.length ? `<h4>对照同类、但不是同一个方案<small>${esc(RXCLS[rxCls(t.ctrl_rx)] || '')}${RX[t.ctrl_rx] && RX[t.ctrl_rx].backbone ? ' + 化疗' : ''} · ${kin.length} 项</small></h4>${sortT(kin).reverse().slice(0, 4).map(x => niRow(x, M, true)).join('')}${kin.length > 4 ? `<div class="muted">另有 ${kin.length - 4} 项更早的</div>` : ''}` : ''}
      <div class="src">来源：${(t.sources || []).map((s, k) => `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(host(s.url) || '链接' + (k + 1))}</a>`).join(' · ') || '—'}（可信度 ${esc(t.conf || 'C')}）</div>`;
  }
  function nicheAll() { if (NI.arena !== S.arena) niDefaults(); niHead(); niRender(); niCard(); }
  function bindNiche() {
    $('#niche').addEventListener('click', ev => {
      const b = ev.target.closest('[data-niep],[data-niy],[data-niax],[data-nitrial]'); if (!b) return;
      if (b.dataset.niep) NI.ep = b.dataset.niep;
      else if (b.dataset.niy) NI.y = b.dataset.niy;
      else if (b.dataset.niax) NI.filt[b.dataset.niax] = b.dataset.niv || null;
      else if (b.dataset.nitrial != null) { const i = +b.dataset.nitrial; niFocus(i, false); if (!niMatch(A_BY[S.arena], TR[i])) niFocus(i, true); }
      niHead(); niRender(); niCard();
    });
    $('#niDrug').addEventListener('change', ev => { niFocus(+ev.target.value, true); niHead(); niRender(); niCard(); });
  }

  /* ---------- 选择 ---------- */
  function renderField() { renderHead(); renderTerrain(); renderCell(); epTabs(); const net = renderNet(); renderLadder(net); }
  function selectArena(id, push = true) {
    if (!A_BY[id]) return; S.arena = id; S.cell = null; S.trial = null; S.rx = null; FL.sel = null; FL.focus = null;
    if (S.mode === 'flow') { renderHead(); flowStart(); flowCard(); if (push) setHash('flow-' + id); }
    else if (S.mode === 'niche') { renderHead(); nicheAll(); if (push) setHash('niche-' + id); } else { renderField(); if (push) setHash(id); }
  }
  function selectCell(c) { S.cell = c; if (S.trial != null && !inCell(TR[S.trial], c)) S.trial = null; S.rx = null; renderField(); setHash(S.arena + (c ? '-' + c.split('|').join('-') : '')); }
  function selectTrial(i, scroll, fromCard) {
    S.trial = S.trial === i ? null : i; renderTerrain(); renderCell(); const net = renderNet(); renderLadder(net);
    if (S.trial != null && !fromCard) { const d = $('#cellCard .tdet'); if (d) $('#cellCard').scrollTop = d.offsetTop - 12; }
    if (scroll && S.trial != null) { const el = document.querySelector(`.lr[data-trial="${i}"]`); if (el && el.scrollIntoView) el.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); }
  }

  /* ---------- 提示框 ---------- */
  const tip = $('#tip');
  function tipHtml(i) {
    const t = TR[i], a = A_BY[t.arena], pe = primaryEp(t), st = TST[t.status] || {};
    return `<b>${esc(t.name)}</b>${t.nct ? ` <span class="v">${esc(t.nct)}</span>` : ''}<br>${esc(rxName(t.arm_rx) !== '—' ? rxName(t.arm_rx) : armsText(t))} 对 ${esc(t.comparator || rxName(t.ctrl_rx))}<br>
      ${t.population ? esc(t.population) + '<br>' : ''}${a ? '覆盖：' + esc(covText(a, t)) + '<br>' : ''}${esc(REGION[t.region] || '')}${t.n ? ' · n=' + t.n : ''}<br>
      ${t.ongoing ? `进行中 · 预计 ${esc(t.win ? t.win.label : '未公布')}` : `<span class="v">${pe ? esc(epKey(pe.name)) + ' ' + esc(epLine(pe)) : '结果待补'}</span><br>${esc(st.name || '')} · ${t.date ? (t.approx ? '约 ' : '') + esc(t.date) : '日期不详'}`}`;
  }
  document.addEventListener('mousemove', ev => {
    const el = ev.target.closest && ev.target.closest('[data-tip]');
    if (!el || $('#terrain').classList.contains('drag')) { tip.hidden = true; return; }
    tip.innerHTML = tipHtml(+el.dataset.tip); tip.hidden = false;
    const w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.min(innerWidth - w - 10, ev.clientX + 16) + 'px'; tip.style.top = Math.min(innerHeight - h - 10, ev.clientY + 14) + 'px';
  });

  /* =====================================================================  总表  */
  const TCOLS = [['arena', '战场'], ['grp', '疾病 · 分型 · 治疗线'], ['ep', '终点'], ['name', '试验'], ['arms', '试验组'], ['comp', '对照'], ['pop', '人群'],
    ['arm', '试验组'], ['ctl', '对照组'], ['hr', 'HR（95% CI）'], ['date', '公布'], ['n', 'n'], ['conf', '可信度'], ['src', '来源']];
  const where = t => [t.sub ? subName(t.sub) : disName(t.dis), setName(t.setting)].filter(Boolean).join(' · ');
  function renderTable() {
    const rows = TR.flatMap(t => t.eps.filter(hasVal).map(e => ({ t, e }))), k = S.tblSort.k, dir = S.tblSort.asc ? 1 : -1;
    const val = x => ({ arena: x.t.arena ? (A_BY[x.t.arena] || {}).name || '' : '~', grp: where(x.t), ep: epKey(x.e.name), name: x.t.name, arms: x.t.arm_rx ? rxName(x.t.arm_rx) : armsText(x.t),
      comp: x.t.comparator || '', pop: x.t.population || '', arm: x.e.arm_nr ? 1e9 : (x.e.arm == null ? -1e9 : x.e.arm), ctl: x.e.control == null ? -1e9 : x.e.control,
      hr: x.e.hr == null ? 9 : x.e.hr, date: x.t.date || '', n: x.t.n || 0, conf: x.t.conf || 'C' }[k]);
    rows.sort((a, b) => { const va = val(a), vb = val(b); return (typeof va === 'number' ? va - vb : String(va).localeCompare(String(vb), 'zh')) * dir; });
    $('#tbl').innerHTML = `<thead><tr>${TCOLS.map(([c, n]) => `<th data-sort="${c}" class="${c === k ? 'sorted' + (S.tblSort.asc ? ' asc' : '') : ''}">${n}</th>`).join('')}</tr></thead><tbody>${rows.map(({ t, e }) => `<tr data-tip="${t.i}">
      <td>${t.arena ? `<button class="go" data-goarena="${esc(t.arena)}">${esc((A_BY[t.arena] || {}).name)} →</button>` : ''}</td><td>${esc(where(t))}</td><td>${esc(epKey(e.name))}${e.primary ? ' · 主要' : ''}</td>
      <td><b>${esc(t.name)}</b>${t.nct ? `<br><span class="num" style="color:var(--ink-3)">${esc(t.nct)}</span>` : ''}</td><td>${esc(t.arm_rx ? rxName(t.arm_rx) : armsText(t))}</td><td>${esc(t.comparator || '')}</td><td>${esc(t.population || '')}</td>
      <td class="n">${e.arm_nr ? '未达到' : fmt(e.arm)}${e.arm != null || e.arm_nr ? unitTxt(e.unit) : ''}</td><td class="n">${e.control != null ? fmt(e.control) + unitTxt(e.unit) : '—'}</td>
      <td class="n">${e.hr != null ? trim(e.hr) + (e.ci_lo != null ? `（${trim(e.ci_lo)}–${trim(e.ci_hi)}）` : '') : '—'}</td><td class="n">${t.date ? (t.approx ? '约 ' : '') + esc(t.date.slice(0, 7)) : ''}</td><td class="n">${t.n || ''}</td><td>${esc(t.conf || 'C')}</td>
      <td>${(t.sources || []).map((s, k2) => `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(host(s.url) || '链接' + (k2 + 1))}</a>`).join('<br>')}</td></tr>`).join('')}</tbody>`;
    $('#tblNote').textContent = `${rows.length} 个终点 · 点表头排序 · 跨试验只并排，不排名`;
  }

  /* ---------- 模式与地址：#<战场>、#<战场>-<值>-<值>、#t ---------- */
  function setHash(h) { try { history.replaceState(null, '', '#' + h); } catch (e) { /* 托管页可能不允许改地址 */ } }
  function setMode(m, keep) {
    S.mode = m; $$('.modes button').forEach(b => b.classList.toggle('on', b.dataset.mode === m)); $$('.mode').forEach(x => x.classList.toggle('on', x.id === m)); tip.hidden = true;
    if (m !== 'flow') flowStop();
    if (m === 'table') { renderTable(); if (!keep) setHash('t'); }
    else if (m === 'flow') { renderHead(); flowStart(); flowCard(); if (!keep) setHash('flow-' + S.arena); }
    else if (m === 'niche') { renderHead(); nicheAll(); if (!keep) setHash('niche-' + S.arena); }
    else { renderField(); if (!keep) setHash(S.arena); }
  }
  function readHash() {
    const h = decodeURIComponent((location.hash || '').replace(/^#/, ''));
    if (h === 't') { setMode('table', true); return; }
    if (h.startsWith('flow')) { const aid = h.split('-')[1]; if (A_BY[aid]) S.arena = aid; setMode('flow', true); return; }
    if (!h || h.startsWith('niche')) {
      const aid = h.split('-')[1];
      if (A_BY[aid]) S.arena = aid;
      else if (!h) {             // 没指定战场：打开最近有新结果的那块
        const last = a => model(a.id).trials.filter(t => !t.ongoing).map(latestDate).sort().pop() || '';
        S.arena = ARENAS.slice().sort((p, q) => last(q).localeCompare(last(p)))[0].id;
      }
      setMode('niche', true); return;
    }
    const [aid, ...vals] = h.split('-');
    if (A_BY[aid]) { S.arena = aid; S.trial = null; S.rx = null; const c = vals.join('|'); S.cell = vals.length && model(aid).cells.includes(c) ? c : null; }
    setMode('field', true);
  }

  function boot() {
    if (PAGES.pyramid) $('#toPyr').href = PAGES.pyramid; else $('#toPyr').hidden = true;
    renderMethod(); bindTerrain(); bindFlow(); bindNiche();
    if (!ARENAS.length) { $('#field').innerHTML = '<div class="empty" style="padding:30px">还没有定义临床战场（data/arenas.json）。总表里能看到全部试验结果。</div>'; setMode('table'); return; }
    readHash();
    document.addEventListener('click', ev => {
      const t = ev.target.closest('[data-mode],[data-arena],[data-ep],[data-rx],[data-act],[data-sort],[data-goarena],#cellCard [data-trial],#ladder [data-trial],#net [data-trial]');
      if (!t) return;
      if (t.dataset.mode) { setMode(t.dataset.mode); return; }
      if (t.dataset.arena) { selectArena(t.dataset.arena); return; }
      if (t.dataset.goarena) { S.arena = t.dataset.goarena; S.cell = null; S.trial = null; S.rx = null; setMode('field'); return; }
      if (t.dataset.ep != null) { S.ep = t.dataset.ep; if (S.mode === 'flow') { flowHead(); flowLayout(); if (!reduced) for (let k = 0; k < 900; k++) flowStep(false); } else { epTabs(); renderLadder(renderNet()); } return; }
      if (t.dataset.rx) { S.rx = S.rx === t.dataset.rx ? null : t.dataset.rx; renderLadder(renderNet()); return; }
      if (t.dataset.act === 'clearCell') { selectCell(null); return; }
      if (t.dataset.sort) { const k = t.dataset.sort; if (k === 'src') return; S.tblSort = { k, asc: S.tblSort.k === k ? !S.tblSort.asc : true }; renderTable(); return; }
      if (t.dataset.trial != null) selectTrial(+t.dataset.trial, !t.closest('#ladder'), !!t.closest('#cellCard'));
    });
    let rt = 0; window.addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(() => { if (S.mode === 'field') { renderTerrain(); renderLadder(renderNet()); } if (S.mode === 'flow') flowLayout(); if (S.mode === 'niche') niRender(); }, 120); });
    window.addEventListener('hashchange', readHash);
  }
  boot();
})();
