/* ===== 空间盒子: stable industry space (L0) → box unfolds into a cross net with simple bars (L1) → bar opens full 2D page (L2) ===== */
const FACES = [
  { id: 'fin', n: '财务', cell: [0, 0], tok: 'f-fin', d: '营收、利润、研发、现金' },
  { id: 'mkt', n: '产品', cell: [0, -1], tok: 'f-mkt', d: '单品销售与专利到期' },
  { id: 'pipe', n: '管线', cell: [0, 1], tok: 'f-pipe', d: '代表资产按阶段' },
  { id: 'org', n: '人才', cell: [-1, 0], tok: 'f-org', d: '高管与人才流动' },
  { id: 'deal', n: '资本·投资', cell: [1, 0], tok: 'f-deal', d: '交易、融资与合作' },
  { id: 'pol', n: '政策', cell: [2, 0], tok: 'f-pol', d: '政策敞口与监管事件' },
];
const FACE = Object.fromEntries(FACES.map(f => [f.id, f]));
const COLS = [{ id: 'cxo', n: '外包与工具', s: 'CXO · 仪器 · 生产服务', w: 34 }, { id: 'bio', n: '创新生物科技', s: '平台与首创药物', w: 72 }, { id: 'pharma', n: '大型药企', s: '规模化开发与商业化', w: 72 }];
const ROWS = [{ id: 'us', n: '北美' }, { id: 'eu', n: '欧洲' }, { id: 'asia', n: '亚洲' }];
const WINS = [{ id: 'p30', n: '近 30 天' }, { id: 'p90', n: '近 90 天' }, { id: 'f90', n: '未来 90 天' }];
const PH_ORDER = ['preclin', 'p1', 'p2', 'p3', 'filed', 'approved'];
const PH_SHORT = { preclin: '临床前', p1: 'I期', p2: 'II期', p3: 'III期', filed: '申报', approved: '上市', stopped: '终止', out: '授出' };
const REL = { comp: { n: '竞争', tok: 'bad' }, part: { n: '合作', tok: 'good' }, talent: { n: '人才流动', tok: 'cool' } };
const NET_S = 26, NET_LIFT = 19, PLATE_T = 0.7;

function inWin(e, win) {
  if (win === 'f90') return e.fut && e.d > ASOF && daysBetween(ASOF, e.d) <= 90 && e.p !== 'year' && e.p !== 'half';
  const days = win === 'p90' ? 90 : 30;
  return !e.fut && e.d <= ASOF && daysBetween(e.d, ASOF) < days && (e.p === 'day' || e.p === 'month');
}
function shortPeriod(p) {
  let m = p.match(/^([QH]\d) (\d{4})$/); if (m) return m[1] + '’' + m[2].slice(2);
  m = p.match(/^(Q\d) FY(\d{4})$/); if (m) return 'FY' + m[2].slice(2) + m[1];
  return p;
}
function shortName(n, k = 9) {
  n = String(n || '').replace(/（.*?）|\(.*?\)/g, '').split('/')[0].trim();
  return n.length > k ? n.slice(0, k - 1) + '…' : n;
}
function coName(id) { const c = DATA.cos[id]; return c ? c.zh : (DATA.tree.coNames[id] || id); }

/* ---------- per-face simple bars (L1) ---------- */
function faceBars(co, fid) {
  const C = DATA.cos[co], cur = C.fin.cur;
  if (fid === 'fin') {
    const q = C.fin.q;
    const A = C.fin.annual, a1 = A[A.length - 1], a0 = A[A.length - 2];
    const g = a0 && a1 && a0.rev ? a1.rev / a0.rev - 1 : null;
    return {
      items: q.map((x, i) => ({ key: 'q:' + x.p, label: shortPeriod(x.p), v: x.rev, txt: fmtYi(x.rev), hl: i === q.length - 1 })),
      kv: `${a1.p} 营收 ${fmtMoney(a1.rev, cur)}`, kvs: fmtMoney(a1.rev, cur).replace(' ', ''), kv2: g == null ? '' : fmtPct(g), unitNote: CUR[cur] || cur,
    };
  }
  if (fid === 'mkt') {
    const m = C.mkt.filter(x => !/^其他/.test(x.n) && x.v != null).sort((a, b) => b.v - a.v).slice(0, 5);
    if (!m.length) return { items: [], kv: '未披露单品拆分', empty: '这家公司没有披露单品收入' };
    return { items: m.map(x => ({ key: 'p:' + x.n, label: shortName(x.n, 8), v: x.v, txt: fmtYi(x.v), g: x.g })), kv: `最大 ${shortName(m[0].n, 10)} ${fmtYi(m[0].v)}`, kvs: `前五 ${m.length} 项` };
  }
  if (fid === 'pipe') {
    const as = C.pipe.assets;
    if (!as.length) {
      const seg = (C.segments || []).filter(s => s[1] != null).slice(0, 5);
      return { items: seg.map(s => ({ key: 'seg:' + s[0], label: shortName(s[0], 7), v: s[1], txt: Math.round(s[1] * 100) + '%' })), kv: '服务型公司 · 无自有管线', kvs: '业务结构', alt: 'seg' };
    }
    const cnt = Object.fromEntries(PH_ORDER.map(p => [p, 0]));
    as.forEach(a => { if (cnt[a.ph] != null) cnt[a.ph]++; });
    return { items: PH_ORDER.map(p => ({ key: 'ph:' + p, label: PH_SHORT[p], v: cnt[p], txt: String(cnt[p]) })), kv: `代表资产 ${as.length} 项`, kvs: `${as.length} 项`, minZero: true };
  }
  if (fid === 'org') {
    const yr = C.ev.filter(e => e.f === 'org' && !e.fut && daysBetween(e.d, ASOF) <= 365).length;
    const ceo = C.people.find(p => p.r === 'ceo');
    return {
      items: [
        { key: 'o:team', label: '高管团队', v: C.people.length, txt: String(C.people.length) },
        { key: 'o:in', label: '来自同行', v: C.tin.length, txt: String(C.tin.length) },
        { key: 'o:out', label: '流向同行', v: C.tout.length, txt: String(C.tout.length) },
        { key: 'o:ev', label: '近一年变动', v: yr, txt: String(yr) },
      ], kv: ceo ? `CEO ${ceo.n}${ceo.since ? ' · ' + ceo.since.slice(0, 7) + ' 起' : ''}` : '', kvs: `${C.people.length} 位高管`, minZero: true,
    };
  }
  if (fid === 'deal') {
    const ds = C.deals.slice(-5);
    if (!ds.length) return { items: [], kv: '暂无记录', empty: '没有登记交易或融资' };
    const known = ds.filter(d => d.usd != null);
    const sum = known.reduce((s, d) => s + d.usd, 0);
    return {
      items: ds.map(d => ({ key: 'd:' + d.d + ':' + d.w, label: shortName(d.w, 7), v: d.usd || 0, txt: d.usd == null ? '未披露' : fmtBn(d.usd).replace(' 亿美元', '亿$'), stub: d.usd == null })),
      kv: `${ds.length} 笔 · ${known.length ? '已披露约 ' + fmtBn(sum) : '金额均未披露'}`, kvs: `${ds.length} 笔`,
    };
  }
  if (fid === 'pol') {
    const p = C.pol;
    const neg = p.filter(x => x.imp < 0).length, pos = p.filter(x => x.imp > 0).length;
    return { items: p.map(x => ({ key: 'pol:' + x.n, label: shortName(x.n, 7), v: Math.abs(x.imp), sv: x.imp, txt: (x.imp > 0 ? '+' : '') + x.imp })), kv: `不利 ${neg} · 有利 ${pos}`, kvs: `不利${neg} 有利${pos}`, signed: true };
  }
  return { items: [] };
}

/* ---------- world layout ---------- */
function worldLayout() {
  const gapX = 26, gapZ = 16, stepX = 23, stepZ = 21;
  let x = 0; const colX = {};
  COLS.forEach(c => { colX[c.id] = { x0: x, x1: x + c.w, cx: x + c.w / 2 }; x += c.w + gapX; });
  const totalW = x - gapX;
  const cells = {};
  DATA.order.forEach(id => { const c = DATA.cos[id]; const k = c.col + '|' + c.row; (cells[k] = cells[k] || []).push(id); });
  Object.values(cells).forEach(arr => arr.sort((a, b) => (DATA.cos[b].cap.mcap || 0) - (DATA.cos[a].cap.mcap || 0)));
  const rowDepth = {}; ROWS.forEach(r => { let n = 1; COLS.forEach(c => { const m = (cells[c.id + '|' + r.id] || []).length; n = Math.max(n, Math.ceil(m / 3)); }); rowDepth[r.id] = n; });
  let z = 0; const rowZ = {};
  ROWS.forEach(r => { const d = rowDepth[r.id] * stepZ + 6; rowZ[r.id] = { z0: z, z1: z + d, cz: z + d / 2 }; z += d + gapZ; });
  const totalD = z - gapZ;
  const ox = -totalW / 2, oz = -totalD / 2;
  const pos = {};
  Object.entries(cells).forEach(([k, arr]) => {
    const [c, r] = k.split('|');
    const n = arr.length, rows = Math.ceil(n / 3);
    arr.forEach((id, i) => {
      const ri = Math.floor(i / 3), ci = i % 3, inRow = Math.min(3, n - ri * 3);
      const px = colX[c].cx + (ci - (inRow - 1) / 2) * stepX + ox;
      const pz = rowZ[r].cz + (ri - (rows - 1) / 2) * stepZ + oz;
      pos[id] = new THREE.Vector3(px, 0, pz);
    });
  });
  return { pos, colX, rowZ, ox, oz, totalW, totalD };
}
function boxSide(id) { const m = DATA.cos[id].cap.mcap || 5; return clamp(5 + 4 * Math.log10(Math.max(m, 2)), 7, 17); }

const BOX = {
  st: { win: 'p30', co: null, face: null, item: null },
  cos: {}, pickables: [], arcs: [], flows: [], netA: null, hoverKey: null, hoverCo: null,
};
const COLC = { cxo: 'g-cxo', bio: 'g-biotech', pharma: 'g-pharma' };
function grpColor(id) { return TK['g-' + DATA.cos[id].grp] || TK['g-pharma']; }
function faceColor(fid) { return TK[FACE[fid].tok]; }

function buildBoxScene() {
  const S = new THREE.Scene();
  BOX.scene = S;
  S.background = col(TK['bg-2']);
  S.fog = new THREE.FogExp2(col(TK['bg-2']).getHex(), 0.0011);
  BOX.labels = new Labels($('#lb-box'));
  const L = worldLayout(); BOX.L = L;
  S.add(starfield(1500, 800, 1700));
  S.add(dust(240, 230, 6, 110, 150));
  // ground: a dark plate, a hairline grid and a faint luminous frame (the pyramid's wire layers)
  const gw = L.totalW + 70, gd = L.totalD + 56;
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(gw, gd), new THREE.MeshBasicMaterial({ color: col(TK.ground), transparent: true, opacity: 0.94 }));
  ground.rotation.x = -Math.PI / 2; ground.position.y = -0.12; S.add(ground);
  const grid = new THREE.GridHelper(gw * 1.9, 56, col('#1d2d45'), col('#111d2e'));
  grid.material.transparent = true; grid.material.opacity = 0.6; grid.position.y = -0.18; S.add(grid);
  const frame = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.PlaneGeometry(gw, gd)), new THREE.LineBasicMaterial({ color: col(TK.cool), transparent: true, opacity: 0.32 }));
  frame.rotation.x = -Math.PI / 2; frame.position.y = -0.05; S.add(frame);
  COLS.forEach(c => ROWS.forEach(r => {
    const cx = L.colX[c.id], rz = L.rowZ[r.id], w = cx.x1 - cx.x0, d = rz.z1 - rz.z0, cc = TK[COLC[c.id]];
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, d), basicMat(cc, { opacity: 0.05 }));
    m.rotation.x = -Math.PI / 2; m.position.set(cx.cx + L.ox, 0.02, rz.cz + L.oz); S.add(m);
    const e = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.PlaneGeometry(w, d)), new THREE.LineBasicMaterial({ color: col(cc), transparent: true, opacity: 0.42 }));
    e.rotation.x = -Math.PI / 2; e.position.set(m.position.x, 0.06, m.position.z); S.add(e);
  }));
  COLS.forEach(c => BOX.labels.add({ pos: new THREE.Vector3(L.colX[c.id].cx + L.ox, 0, L.oz - 14), html: `<b>${esc(c.n)}</b><small>${esc(c.s)}</small>`, cls: 'zone', cvar: TK[COLC[c.id]], pri: 4, group: 'zone', anchor: 'b' }));
  ROWS.forEach(r => BOX.labels.add({ pos: new THREE.Vector3(L.ox - 3, 0.5, L.rowZ[r.id].cz + L.oz), html: esc(r.n), cls: 'row', pri: 9, always: true, group: 'zone', anchor: 'r' }));
  const gx1 = (L.colX.cxo.x1 + L.colX.bio.x0) / 2 + L.ox, gx2 = (L.colX.bio.x1 + L.colX.pharma.x0) / 2 + L.ox;
  BOX.labels.add({ pos: new THREE.Vector3(gx1, 0, L.oz - 4), html: '服务 →', cls: 'flow', pri: 3, group: 'zone', anchor: 'b' });
  BOX.labels.add({ pos: new THREE.Vector3(gx2, 0, L.oz - 4), html: '授权 · 并购 →', cls: 'flow', pri: 3, group: 'zone', anchor: 'b' });
  // companies: glass cubes, luminous edges, a soft core glow
  const boxGeo = new THREE.BoxGeometry(1, 1, 1), edgeGeo = new THREE.EdgesGeometry(boxGeo);
  DATA.order.forEach(id => {
    const p = L.pos[id], s = boxSide(id), gc = grpColor(id);
    const mesh = new THREE.Mesh(boxGeo, basicMat(gc, { opacity: 0.09 }));
    mesh.scale.set(s, s, s); mesh.position.set(p.x, s / 2 + 0.3, p.z);
    mesh.userData = { kind: 'co', co: id };
    const edges = new THREE.LineSegments(edgeGeo, new THREE.LineBasicMaterial({ color: col(gc), transparent: true, opacity: 0.92 }));
    edges.scale.copy(mesh.scale); edges.position.copy(mesh.position);
    const glow = glowSprite(gc, s * 2.3, 0.26); glow.position.copy(mesh.position);
    S.add(mesh, edges, glow); BOX.pickables.push(mesh);
    const o = { id, mesh, edges, glow, gc, pos: p, side: s, tiles: [], top: s + 0.3, dim: 1 };
    o.label = BOX.labels.add({ pos: () => new THREE.Vector3(p.x, o.stackTop + 1.2, p.z), html: esc(DATA.cos[id].zh), cls: 'co', cvar: gc, pri: 5 + s / 10, group: 'co', anchor: 'b' });
    BOX.cos[id] = o;
  });
  BOX.tileGeo = new THREE.BoxGeometry(3.6, 0.55, 3.6);
  buildStacks();
}
function coStyle(o) {
  const k = o.dim, hot = BOX.hoverCo === o.id && !BOX.st.co;
  o.mesh.material.opacity = (hot ? 0.22 : 0.09) * k;
  o.edges.material.opacity = (hot ? 1 : 0.92) * k;
  o.glow.material.opacity = (hot ? 0.6 : 0.26) * k;
  invalidate();
}
function disposeKids(obj) { obj.traverse(n => { if (n !== obj && n.geometry) n.geometry.dispose(); if (n.material) n.material.dispose(); }); }
function buildStacks() {
  const S = BOX.scene, win = BOX.st.win, fut = win === 'f90';
  Object.values(BOX.cos).forEach(o => {
    o.tiles.forEach(t => { S.remove(t); disposeKids(t); });
    BOX.pickables = BOX.pickables.filter(m => !(m.userData.kind === 'tile' && m.userData.co === o.id));
    o.tiles = [];
    const C = DATA.cos[o.id];
    const evs = C.ev.map((e, i) => ({ e, i })).filter(x => inWin(x.e, win));
    const FO = FACES.map(f => f.id);
    evs.sort((a, b) => FO.indexOf(a.e.f) - FO.indexOf(b.e.f) || a.e.d.localeCompare(b.e.d));
    evs.slice(0, 12).forEach((x, k) => {
      const fc = faceColor(x.e.f), op = fut ? 0.14 : 0.8;
      const m = new THREE.Mesh(BOX.tileGeo, basicMat(fc, { opacity: op }));
      edgesOf(m, fc, 0.95);
      m.position.set(o.pos.x, o.top + 1.0 + k * 0.95, o.pos.z);
      m.userData = { kind: 'tile', co: o.id, ev: x.i, face: x.e.f, op };
      S.add(m); o.tiles.push(m); BOX.pickables.push(m);
    });
    o.count = evs.length;
    o.stackTop = o.top + (o.tiles.length ? 1.0 + o.tiles.length * 0.95 : 0.4);
    BOX.labels.set(o.label, { html: esc(C.zh) + (o.count ? `<span class="n">${o.count}</span>` : '') });
  });
  invalidate();
}
function tileHot(t, on) { t.material.color.set(on ? TK['gold-2'] : faceColor(t.userData.face)); t.material.opacity = on ? 1 : t.userData.op; }

/* ---------- relation arcs (luminous lines with particles flowing along them) ---------- */
function relationsOf(co) {
  const C = DATA.cos[co], out = [];
  C.comp.filter(x => x.in && DATA.cos[x.id]).forEach(x => out.push({ to: x.id, rel: 'comp', w: x.w, why: x.why }));
  C.part.filter(x => DATA.cos[x.id] && x.id !== co).forEach(x => { if (!out.find(o => o.to === x.id && o.rel === 'part')) out.push({ to: x.id, rel: 'part', w: 6, why: x.t }); });
  const tl = {};
  C.tin.forEach(t => { if (DATA.cos[t.co]) tl[t.co] = (tl[t.co] || 0) + 1; });
  C.tout.forEach(t => { if (DATA.cos[t.co]) tl[t.co] = (tl[t.co] || 0) + 1; });
  Object.entries(tl).forEach(([id, n]) => out.push({ to: id, rel: 'talent', w: n * 3, why: `${n} 位高管在两家之间流动` }));
  return out;
}
function showArcs(co) {
  clearArcs();
  if (!co || !BOX.cos[co]) return;
  const a = BOX.cos[co];
  const off = { comp: 0, part: 1.4, talent: -1.4 };
  relationsOf(co).forEach(r => {
    const b = BOX.cos[r.to]; if (!b) return;
    const p0 = new THREE.Vector3(a.pos.x + off[r.rel], a.side * 0.6, a.pos.z), p1 = new THREE.Vector3(b.pos.x + off[r.rel], b.side * 0.6, b.pos.z);
    const dist = p0.distanceTo(p1);
    const curve = arcCurve(p0, p1, 10 + dist * 0.32 + (r.rel === 'part' ? 6 : r.rel === 'talent' ? -3 : 0));
    const rad = r.rel === 'comp' ? clamp(0.12 + r.w * 0.025, 0.14, 0.5) : r.rel === 'part' ? 0.26 : clamp(0.12 + r.w * 0.02, 0.12, 0.36);
    const c = TK[REL[r.rel].tok];
    const m = new THREE.Mesh(new THREE.TubeGeometry(curve, 48, rad, 6, false), basicMat(c, { opacity: 0.6, blending: THREE.AdditiveBlending }));
    m.userData = { rel: r.rel, to: r.to, from: co };
    BOX.scene.add(m); BOX.arcs.push(m);
    const f = makeFlow(curve, r.rel === 'comp' ? 3 : 2, c, 3.4, 0.22 + (r.w % 5) * 0.02, 0.95);
    BOX.scene.add(f.g); BOX.flows.push(f);
  });
  invalidate();
}
function clearArcs() {
  BOX.arcs.forEach(m => { BOX.scene.remove(m); m.geometry.dispose(); m.material.dispose(); }); BOX.arcs = [];
  BOX.flows.forEach(f => { BOX.scene.remove(f.g); f.sprites.forEach(sp => sp.material.dispose()); }); BOX.flows = [];
  invalidate();
}

/* ---------- the net (opened box): dark glass boards, neon edges, light columns ---------- */
function buildNet(co) {
  const s = NET_S, o = BOX.cos[co];
  const root = new THREE.Group();
  root.position.set(o.pos.x, 0, o.pos.z);
  const faces = {};
  const mkFace = fid => {
    const g = new THREE.Group(), fc = faceColor(fid);
    const plate = new THREE.Mesh(new THREE.BoxGeometry(s - 0.5, PLATE_T, s - 0.5), basicMat(TK.model, { opacity: 0.9, depthWrite: true }));
    plate.userData = { kind: 'plate', co, face: fid };
    edgesOf(plate, fc, 0.9);
    const half = (s - 0.5) / 2, nG = 6, gl = [];
    for (let i = 1; i < nG; i++) { const t = -half + 2 * half * i / nG; gl.push(t, 0, -half, t, 0, half, -half, 0, t, half, 0, t); }
    const gg = new THREE.BufferGeometry(); gg.setAttribute('position', new THREE.Float32BufferAttribute(gl, 3));
    const gridL = new THREE.LineSegments(gg, new THREE.LineBasicMaterial({ color: col(fc), transparent: true, opacity: 0.12, depthWrite: false }));
    gridL.position.y = PLATE_T / 2 + 0.03;
    const band = new THREE.Mesh(new THREE.BoxGeometry(s - 0.5, PLATE_T + 0.08, 2.2), basicMat(fc, { opacity: 0.85, depthWrite: true }));
    band.position.set(0, 0.04, -s / 2 + 1.35);
    band.userData = { kind: 'plate', co, face: fid };
    g.add(plate, gridL, band);
    const fb = faceBars(co, fid);
    const n = Math.max(fb.items.length, 1);
    const span = s * 0.8, step = span / n, bw = clamp(step * 0.58, 1.4, 3.6);
    const vmax = fb.signed ? 3 : Math.max(...fb.items.map(i => i.v || 0), 1e-9);
    const HMAX = 11.5;
    const bars = [];
    fb.items.forEach((it, i) => {
      const h = it.stub ? 0.35 : Math.max(fb.minZero && !it.v ? 0.12 : 0.45, HMAX * (it.v || 0) / vmax);
      const c = fb.signed ? (it.sv < 0 ? TK.bad : TK.good) : fc;
      const op = it.stub ? 0.1 : 0.3;
      const m = new THREE.Mesh(new THREE.BoxGeometry(bw, 1, bw), basicMat(c, { opacity: op }));
      const e = edgesOf(m, c, it.stub ? 0.45 : 0.95);
      m.position.set(-span / 2 + step * (i + 0.5), PLATE_T / 2 + 0.001, 2.2);
      m.scale.set(1, 0.001, 1);
      m.userData = { kind: 'bar', co, face: fid, key: it.key, idx: i, h, base: c, item: it, edge: e, op, eop: it.stub ? 0.45 : 0.95, dimK: 1 };
      g.add(m); bars.push(m);
    });
    const tiles = [];
    const evs = DATA.cos[co].ev.map((e, i) => ({ e, i })).filter(x => x.e.f === fid && inWin(x.e, BOX.st.win));
    evs.slice(0, 6).forEach((x, k) => {
      const t = new THREE.Mesh(BOX.tileGeo, basicMat(fc, { opacity: BOX.st.win === 'f90' ? 0.2 : 0.85 }));
      edgesOf(t, fc, 0.95);
      t.scale.set(0.62, 1, 0.62);
      t.position.set(s / 2 - 2.6, PLATE_T / 2 + 0.3 + k * 0.62, -s / 2 + 5);
      t.userData = { kind: 'ftile', co, face: fid, ev: x.i, y0: t.position.y, op: BOX.st.win === 'f90' ? 0.2 : 0.85 };
      t.visible = false;
      g.add(t); tiles.push(t);
    });
    faces[fid] = { g, plate, band, bars, fb, tiles, evCount: evs.length };
    return g;
  };
  const center = mkFace('fin'); root.add(center);
  const pv = (parent, pos, fid, axis, ang) => {
    const p = new THREE.Group(); p.position.copy(pos); parent.add(p);
    const g = mkFace(fid);
    g.position.set(axis === 'z' ? Math.sign(pos.x) * s / 2 : 0, 0, axis === 'x' ? Math.sign(pos.z) * s / 2 : 0);
    p.add(g);
    return { p, axis, ang, g };
  };
  const hinges = [];
  const hR = pv(center, new THREE.Vector3(s / 2, 0, 0), 'deal', 'z', Math.PI / 2); hinges.push(hR);
  hinges.push(pv(center, new THREE.Vector3(-s / 2, 0, 0), 'org', 'z', -Math.PI / 2));
  hinges.push(pv(center, new THREE.Vector3(0, 0, -s / 2), 'mkt', 'x', Math.PI / 2));
  hinges.push(pv(center, new THREE.Vector3(0, 0, s / 2), 'pipe', 'x', -Math.PI / 2));
  hinges.push(pv(hR.g, new THREE.Vector3(s / 2, 0, 0), 'pol', 'z', Math.PI / 2));
  BOX.scene.add(root);
  const net = { co, root, faces, hinges, u: 0 };
  Object.values(faces).forEach(f => { BOX.pickables.push(f.plate, f.band, ...f.bars, ...f.tiles); });
  const wp = (obj, local) => () => { obj.updateWorldMatrix(true, false); return obj.localToWorld(local.clone()); };
  FACES.forEach(fd => {
    const F = faces[fd.id];
    const nw = F.evCount ? `<span class="nw">${BOX.st.win === 'f90' ? '将' : '新'} ${F.evCount}</span>` : '';
    F.title = BOX.labels.add({ pos: wp(F.g, new THREE.Vector3(-s / 2 + 1.2, 0.5, -s / 2 + 1.35)), html: `${esc(fd.n)}<span class="kv">${esc(F.fb.kvs || '')}${F.fb.kv2 ? ' <b class="' + (F.fb.kv2[0] === '+' ? 'up' : 'dn') + '">' + esc(F.fb.kv2) + '</b>' : ''}</span>${nw}`, cls: 'face', cvar: faceColor(fd.id), anchor: 'l', pri: 20, always: true, group: 'net' });
    if (F.fb.empty) F.emptyL = BOX.labels.add({ pos: wp(F.g, new THREE.Vector3(0, 1, 2)), html: esc(F.fb.empty), cls: 'cat', anchor: 'c', pri: 6, group: 'net' });
    F.barL = F.bars.map(b => BOX.labels.add({ pos: wp(b, new THREE.Vector3(0, 0.5, 0)), html: esc(b.userData.item.txt), cls: 'bar', anchor: 'b', dy: -4, pri: 9, group: 'net', on: false }));
    F.catL = F.bars.map(b => { const bw = b.geometry.parameters.width; return BOX.labels.add({ pos: wp(b, new THREE.Vector3(0, -0.5, bw / 2 + 1.0)), html: esc(b.userData.item.label), cls: 'cat', anchor: 't', dy: 1, pri: 8, group: 'net', on: false }); });
  });
  net.applyU = u => {
    root.scale.setScalar(lerp(o.side / s, 1, smooth(0, 0.28, u)));
    root.position.y = lerp(0.4, NET_LIFT, smooth(0, 0.3, u));
    const k = 1 - easeOut(smooth(0.22, 0.82, u));
    hinges.forEach(h => { h.p.rotation[h.axis] = h.ang * k; });
    const bk = smooth(0.62, 1, u);
    Object.values(faces).forEach(F => {
      F.bars.forEach(b => { const hh = b.userData.h * bk; b.scale.y = Math.max(0.001, hh); b.position.y = PLATE_T / 2 + hh / 2; });
      F.tiles.forEach((t, i) => { const tk = smooth(0.8 + i * 0.02, 1, u); t.visible = tk > 0.01; t.position.y = t.userData.y0 + (1 - tk) * 14; });
    });
    const lv = u > 0.9;
    Object.values(faces).forEach(F => { BOX.labels.set(F.title, { on: lv }); if (F.emptyL) BOX.labels.set(F.emptyL, { on: lv }); });
    net.u = u; updateBarLabels(); invalidate();
  };
  net.applyU(0);
  return net;
}
function disposeNet(net) {
  BOX.scene.remove(net.root);
  const objs = new Set(); net.root.traverse(n => objs.add(n));
  BOX.pickables = BOX.pickables.filter(m => !objs.has(m));
  disposeTree(net.root);
  BOX.labels.remove(it => it.group === 'net');
}
function updateBarLabels() {
  const net = BOX.net; if (!net) return;
  const st = BOX.st, show = net.u > 0.95;
  Object.entries(net.faces).forEach(([fid, F]) => {
    const focus = st.face === fid;
    F.bars.forEach((b, i) => {
      const hot = BOX.hoverKey === fid + '|' + b.userData.key || (focus && st.item === b.userData.key);
      const lab = show && (focus || hot || (!st.face && fid === 'fin'));
      BOX.labels.set(F.barL[i], { on: lab, cls: 'bar' + (hot ? ' on' : '') });
      BOX.labels.set(F.catL[i], { on: show && (focus || (!st.face && fid === 'fin') || hot), cls: 'cat' + (hot ? ' on' : '') });
      const u = b.userData;
      b.material.color.set(hot ? TK['gold-2'] : u.base); b.material.opacity = hot ? 0.85 : u.op * u.dimK;
      u.edge.material.color.set(hot ? TK['gold-2'] : u.base); u.edge.material.opacity = hot ? 1 : u.eop * (u.dimK < 1 ? 0.45 : 1);
    });
  });
}
function faceWorldCenter(fid) {
  const F = BOX.net.faces[fid];
  F.g.updateWorldMatrix(true, false);
  return F.g.localToWorld(new THREE.Vector3(0, 0, 1));
}

/* ---------- navigation ---------- */
function boxView(kind, animate = true) {
  if (!G.ok || !BOX.scene) return;
  if ((kind === 'net' || kind === 'face') && !BOX.net) return;
  const dur = animate ? 1100 : 1;
  const L = BOX.L, gw = L.totalW + 70, gd = L.totalD + 56;
  if (kind === 'world') { const v = worldCam(); flyTo(v, dur); }
  else if (kind === 'top') flyTo({ target: [0, 0, 0], yaw: 0, pitch: 1.5, dist: fitDist(gw, gd) }, dur);
  else if (kind === 'net') {
    const o = BOX.cos[BOX.st.co], pitch = 1.0;
    flyTo({ target: [o.pos.x + NET_S * 0.5, NET_LIFT, o.pos.z + 3], yaw: -0.05, pitch, dist: fitDist(NET_S * 4 + 6, NET_S * 3 * Math.sin(pitch) + 16, 1.04) }, dur);
  } else if (kind === 'face') {
    const c = faceWorldCenter(BOX.st.face), pitch = 0.9;
    flyTo({ target: [c.x, c.y + 3, c.z + 1], yaw: -0.08, pitch, dist: fitDist(NET_S + 8, NET_S * Math.sin(pitch) + 16, 1.05) }, dur);
  }
}
function worldCam() {
  const L = BOX.L, gw = L.totalW + 40, gd = L.totalD + 40, pitch = 0.98;
  return { target: [-6, 0, 14], yaw: -0.12, pitch, dist: fitDist(gw + 24, gd * Math.sin(pitch) + 30, 0.95) };
}
function openCompany(co, face, item) {
  const st = BOX.st;
  hideTip();
  if (!BOX.scene) { st.co = co; st.face = face || null; st.item = item || null; renderLedger(); renderCrumbs(); return; }
  if (st.co === co) { if (face) focusFace(face, item); return; }
  if (st.co) closeCompany(true);
  st.co = co; st.face = null; st.item = null;
  const o = BOX.cos[co];
  // dim others
  const rels = new Set(relationsOf(co).map(r => r.to));
  BOX.hoverCo = null;
  Object.values(BOX.cos).forEach(x => {
    const me = x.id === co, rel = rels.has(x.id);
    x.dim = me ? 1 : rel ? 0.4 : 0.14; coStyle(x);
    x.tiles.forEach(t => { t.visible = false; });
    BOX.labels.set(x.label, { on: false, cls: 'co dim' });
  });
  BOX.labels.items.forEach(it => { if (it.group === 'zone') it.on = false; });
  clearArcs();
  o.mesh.visible = false; o.edges.visible = false; o.glow.visible = false;
  BOX.net = buildNet(co);
  cancelAnim(BOX.netA);
  BOX.netA = anim(1500, k => BOX.net && BOX.net.applyU(k), () => { if (face) focusFace(face, item); });
  boxView('net');
  renderLedger(); renderCrumbs(); renderTools();
}
function closeCompany(immediate) {
  const st = BOX.st; if (!st.co) return;
  hideTip();
  if (!BOX.scene) { st.co = null; st.face = null; st.item = null; renderLedger(); renderCrumbs(); return; }
  const co = st.co, net = BOX.net, o = BOX.cos[co];
  st.co = null; st.face = null; st.item = null;
  cancelAnim(BOX.netA);
  const finish = () => {
    if (net) disposeNet(net);
    if (BOX.net === net) BOX.net = null;
    o.mesh.visible = true; o.edges.visible = true; o.glow.visible = true;
    BOX.labels.items.forEach(it => { if (it.group === 'zone') it.on = true; });
    Object.values(BOX.cos).forEach(x => {
      x.dim = 1; coStyle(x);
      x.tiles.forEach(t => { t.visible = true; });
      BOX.labels.set(x.label, { on: true, cls: 'co' });
    });
    clearArcs(); invalidate();
  };
  if (immediate || !net) finish();
  else { BOX.netA = anim(800, k => net.applyU(1 - k), finish); }
  if (!immediate) { boxView('world'); renderLedger(); renderCrumbs(); renderTools(); }
}
function focusFace(face, item) {
  const st = BOX.st; if (!st.co) return;
  hideTip();
  if (!BOX.net) { st.face = face; st.item = item || null; renderLedger(); renderCrumbs(); return; }
  st.face = face; st.item = item || null;
  // dim other faces slightly
  Object.entries(BOX.net.faces).forEach(([fid, F]) => { F.bars.forEach(b => { b.userData.dimK = fid === face ? 1 : 0.35; }); });
  updateBarLabels();
  Object.values(BOX.cos).forEach(x => { if (x.id !== st.co) BOX.labels.set(x.label, { on: false }); });
  boxView('face');
  renderLedger(); renderCrumbs();
}
function unfocusFace() {
  const st = BOX.st; st.face = null; st.item = null;
  if (BOX.net) Object.values(BOX.net.faces).forEach(F => F.bars.forEach(b => { b.userData.dimK = 1; }));
  updateBarLabels();
  boxView('net'); renderLedger(); renderCrumbs();
}
function setWin(w) {
  BOX.st.win = w;
  if (BOX.scene) buildStacks();
  if (BOX.st.co && BOX.net) { // rebuild net badges by reopening in place
    const co = BOX.st.co, face = BOX.st.face, item = BOX.st.item;
    disposeNet(BOX.net); BOX.net = buildNet(co); BOX.net.applyU(1);
    Object.values(BOX.cos).forEach(x => x.tiles.forEach(t => { t.visible = false; }));
    if (face) { BOX.st.face = face; BOX.st.item = item; Object.entries(BOX.net.faces).forEach(([fid, F]) => F.bars.forEach(b => { b.userData.dimK = fid === face ? 1 : 0.35; })); updateBarLabels(); }
  }
  renderLedger(); renderTools();
}

/* ---------- mode object ---------- */
const BoxMode = {
  get scene() { return BOX.scene; }, get labels() { return BOX.labels; }, get pickables() { return BOX.pickables; },
  hover(h, ptr) {
    const st = BOX.st;
    let key = null, html = null, coHover = null, ref = null;
    if (h) {
      const d = h.data;
      if (d.kind === 'co') { coHover = d.co; const C = DATA.cos[d.co]; const o = BOX.cos[d.co]; html = `<b>${esc(C.zh)}</b> <span class="m">${esc(C.en)}</span><br>市值 ${fmtBn(C.cap.mcap)} · ${esc(C.city)}<br><span class="m">${o.count ? WINS.find(w => w.id === st.win).n + ' ' + o.count + ' 条消息 · ' : ''}点击打开盒子</span>`; }
      else if (d.kind === 'tile' || d.kind === 'ftile') { const e = DATA.cos[d.co].ev[d.ev]; html = `<span class="m">${esc(fmtDate(e.d, e.p))} · ${esc(FACE[e.f].n)} · ${esc(coName(d.co))}</span><br><b>${esc(e.t)}</b>`; ref = 'ev:' + d.co + ':' + d.ev; coHover = d.kind === 'tile' ? d.co : null; }
      else if (d.kind === 'bar') { key = d.face + '|' + d.key; const it = d.item; html = `<span class="m">${esc(FACE[d.face].n)}</span><br><b>${esc(it.label)}</b> ${esc(it.txt)}${it.g != null ? ' <span class="' + pctCls(it.g) + '">' + fmtPct(it.g) + '</span>' : ''}<br><span class="m">点击看完整数据</span>`; ref = 'bar:' + d.face + ':' + d.key; }
      else if (d.kind === 'plate') { html = `<b>${esc(FACE[d.face].n)}</b><br><span class="m">${esc(FACE[d.face].d)} · 点击展开</span>`; }
    }
    if (key !== BOX.hoverKey) { BOX.hoverKey = key; updateBarLabels(); }
    if (!st.co) {
      if (coHover !== BOX.hoverCo) { const prev = BOX.hoverCo; BOX.hoverCo = coHover; showArcs(coHover); [prev, coHover].forEach(id => { if (id && BOX.cos[id]) { coStyle(BOX.cos[id]); BOX.labels.set(BOX.cos[id].label, { cls: 'co' + (id === coHover ? ' hot' : '') }); } }); }
    }
    echoLedger(ref);
    if (html) showTip(html, ptr); else hideTip();
    invalidate();
  },
  click(h) {
    const st = BOX.st;
    if (!h) { if (st.face) unfocusFace(); return; }
    const d = h.data;
    if (d.kind === 'co') openCompany(d.co);
    else if (d.kind === 'tile') { openCompany(d.co, d.face); BOX.pendingEv = d.ev; }
    else if (d.kind === 'bar') focusFace(d.face, d.key);
    else if (d.kind === 'plate' || d.kind === 'ftile') focusFace(d.face, null);
    hideTip();
  },
  back() { const st = BOX.st; if (st.face) unfocusFace(); else if (st.co) closeCompany(); },
  tick(t) {
    if (!BOX.flows.length || REDUCED) return false;
    if (t - (BOX.lastTick || 0) < 33) return false;
    BOX.lastTick = t; tickFlows(BOX.flows, t); return true;
  },
  refHover(ref) { // ledger → 3D
    const st = BOX.st;
    if (!ref) { BOX.hoverKey = null; updateBarLabels(); Object.values(BOX.cos).forEach(o => o.tiles.forEach(t => tileHot(t, false))); if (!st.co && BOX.hoverCo) { const prev = BOX.hoverCo; BOX.hoverCo = null; showArcs(null); if (BOX.cos[prev]) { coStyle(BOX.cos[prev]); BOX.labels.set(BOX.cos[prev].label, { cls: 'co' }); } } invalidate(); return; }
    const [k, a, b] = ref.split(':');
    if (k === 'bar') { BOX.hoverKey = a + '|' + ref.split(':').slice(2).join(':'); updateBarLabels(); }
    if (k === 'ev') { const o = BOX.cos[a]; if (o) { o.tiles.forEach(t => tileHot(t, t.userData.ev === +b)); if (!st.co && BOX.hoverCo !== a) { const prev = BOX.hoverCo; BOX.hoverCo = a; showArcs(a); [prev, a].forEach(id => { if (id && BOX.cos[id]) coStyle(BOX.cos[id]); }); } } }
    if (k === 'co' && !st.co && BOX.cos[a]) { const prev = BOX.hoverCo; BOX.hoverCo = a; showArcs(a); [prev, a].forEach(id => { if (id && BOX.cos[id]) coStyle(BOX.cos[id]); }); }
    invalidate();
  },
};
