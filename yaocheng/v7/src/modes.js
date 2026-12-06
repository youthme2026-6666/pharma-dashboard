/* ===== modes: the same space read eight ways — positions never move, only what lights up and what flows =====
   d = [tech tier, material tier, boxes, chips] brightness */
const MODES = [
  { id: 'overview', n: '总览', d: [1, 1, 1, 0.75], trace: true,
    hint: '角度是技术方向，半径是研发链条：中心是靶点发现，外圈是生产与交付。上层技术 · 中层物料 · 底层公司。' },
  { id: 'tech', n: '技术', d: [1, 0.3, 0.34, 0.28], trace: true,
    hint: '拖动底部年份看技术树生长；点任一技术，金线会追到它消耗的物料和背后的公司。' },
  { id: 'mat', n: '物料监控', d: [0.32, 1, 1, 1], trace: true,
    hint: '晶体颜色是供应状态：红 紧缺涨价 · 橙 进口卡口 · 黄 替代推进 · 绿 国产可控 · 紫 新兴待验证。' },
  { id: 'prod', n: '产品管线', d: [0.2, 0.14, 1, 0.3], trace: false,
    hint: '公司上方环绕的是主力产品：越大收入越高；红色在 2028 年前失去核心专利。点公司看它的管线金字塔。' },
  { id: 'cap', n: '资金', d: [0.16, 0.12, 1, 0.3], trace: false,
    hint: '光柱高度是近 12 个月营收，颜色是上一财年增速；金色粒子沿交易从付款方流向收款方。' },
  { id: 'talent', n: '人才', d: [0.14, 0.1, 1, 0.25], trace: false,
    hint: '蓝色粒子是人才流向：从前东家流向现雇主；中心是监管与政府的“旋转门”。点公司看组织架构与履历。' },
  { id: 'policy', n: '政策', d: [0, 0, 1, 0], trace: false,
    hint: '公司落回总部所在地，监管机构悬在辖区上空；红色光束是不利政策，绿色是利好。' },
  { id: 'map', n: '映射', d: [0.25, 1, 1, 1], trace: true,
    hint: '研究僧随笔的公开映射：蓝 能力对标 · 米 关系证据 · 金 收入兑现。底部时间轴可回放它的挖掘路径。' },
];
const MODE = by(MODES);
const OV = {};
const FX = { USD: 1, CHF: 1.24, EUR: 1.16, JPY: 0.0068, DKK: 0.155, CNY: 0.139, HKD: 0.128, GBP: 1.33 }; // only for sizing glyphs, never displayed
const PH_ORDER = ['approved', 'filed', 'p3', 'p2', 'p1', 'preclin'];
const PH_C = { approved: '#5ce6a0', filed: '#a6f0c8', p3: '#5ad1ff', p2: '#7fb6ff', p1: '#b493ff', preclin: '#8d84b8', out: '#ffb347', stopped: '#ff6b8a' };
let GOV_ = null; const gov = () => GOV_ || (GOV_ = V3(0, Y.co + 9, 0)); // revolving-door anchor at the centre of the company ring

function growthOf(id) {
  const d = DET[id]; if (!d || !d.fin || !d.fin.annual) return null;
  const a = d.fin.annual; if (a.length < 2 || !a[a.length - 2].rev) return null;
  return a[a.length - 1].rev / a[a.length - 2].rev - 1;
}
function growthColor(g) { if (g == null) return '#8fb3d9'; if (g < -0.03) return '#ff6b8a'; if (g < 0.04) return '#f0c75a'; if (g < 0.15) return '#5ce6a0'; return '#ffd98a'; }
const normName = s => String(s || '').split(/[（(]/)[0].split(/[\/／]/)[0].trim().toLowerCase();
function loeOf(d, name) {
  const key = normName(name); if (!key) return null;
  for (const l of d.loe || []) { const k2 = normName(l.p); if (k2 && (k2.includes(key) || key.includes(k2))) return l.yr || null; }
  return null;
}
function loeColor(y) { if (!y) return '#7fb6ff'; if (y <= 2028) return '#ff5e6c'; if (y <= 2031) return '#ffb347'; return '#5ce6a0'; }
function ringSegs(cx, y, cz, r, n, color, k, out) { for (let i = 0; i < n; i++) { const a0 = i / n * Math.PI * 2, a1 = (i + 1) / n * Math.PI * 2; out.push({ p: [cx + r * Math.cos(a0), y, cz + r * Math.sin(a0), cx + r * Math.cos(a1), y, cz + r * Math.sin(a1)], c: color, k }); } return out; }
function arcC(A, B, h) { const c = A.clone().add(B).multiplyScalar(0.5); c.y = Math.max(A.y, B.y) + h; return c; }
function dashSegs(a, c, b, n, color, k, out) { const tmp = curveSegs(a, c, b, n, color, k); tmp.forEach((s, i) => { if (i % 2 === 0) out.push(s); }); return out; }
function disposeObj(o) { if (!o) return; scene.remove(o); o.traverse && o.traverse(x => { if (x.geometry) x.geometry.dispose(); if (x.material) x.material.dispose(); }); }
function removeLayer(l) { if (!l) return; scene.remove(l.obj); l.g.dispose(); l.mat.dispose(); const i = LAYERS.indexOf(l); if (i >= 0) LAYERS.splice(i, 1); }

/* ---------- dims, guides, morph ---------- */
let coDimA = null;
function coDim(v, dur = 420) {
  L.boxGlow.dim(v, dur); cancelAnim(coDimA);
  const m0 = L.boxMesh.material.opacity, e0 = L.boxEdges.material.opacity;
  coDimA = anim(dur, k => { const e = ease(k); L.boxMesh.material.opacity = lerp(m0, 0.2 * v, e); L.boxEdges.material.opacity = lerp(e0, v, e); });
}
function fadeGuides(v) {
  const o0 = L.guides.material.opacity, f0 = L.fills.map(m => m.material.opacity), fT = L.fills.map((m, i) => (i === 0 ? 0.035 : 0.028) * v);
  anim(520, k => { const e = ease(k); L.guides.material.opacity = lerp(o0, v, e); L.fills.forEach((m, i) => { m.material.opacity = lerp(f0[i], fT[i], e); }); });
}
function applyDims() {
  const d = MODE[S.mode].d;
  L.tech.dim(d[0]); L.mat.dim(d[1]); coDim(d[2]); L.chip.dim(d[3]);
  fadeGuides(S.mode === 'policy' ? 0 : 1);
  if (L.fam) L.fam.material.opacity = S.mode === 'policy' ? 0 : ['prod', 'cap', 'talent'].includes(S.mode) ? 0.35 : 1;
  if (L.apex) L.apex.dim(S.mode === 'policy' ? 0 : 1);
}
let morphA = null;
function morphTo(t, done) {
  if (Math.abs(S.morph - t) < 1e-3) { if (done) done(); return; }
  cancelAnim(morphA); const m0 = S.morph; clearTrace();
  if (t > 0) ensurePolicy();
  morphA = anim(1500, k => {
    S.morph = lerp(m0, t, ease(k)); layoutBoxes();
    L.chip.setAlpha(it => chipBaseAlpha(it.c) * (1 - S.morph));
    if (OV.policy) { OV.policy.dots.mat.uniforms.uDim.value = S.morph; OV.policy.coast.material.opacity = S.morph * 0.85; }
  }, () => { morphA = null; applyHighlight(); buildTrace(); ModeSelect(); if (done) done(); });
}

/* ---------- family threads (always present, quiet) ---------- */
function buildFamilies() {
  const segs = [];
  DATA.fam.forEach(f => {
    const head = f.m.map(x => CO[x]).find(c => c && c.kind === 'box') || CO[f.m[0]]; if (!head) return;
    f.head = head.id;
    f.m.forEach(x => { const c = CO[x]; if (!c || c === head) return; const A = cpos(head), B = cpos(c); curveSegs(A, arcC(A, B, 2 + A.distanceTo(B) * 0.06), B, 16, '#e8eef8', 0.16, segs); });
    const p = cpos(head);
    ringSegs(p.x, Y.co + 0.05, p.z, head.s * 0.95 + 1.6, 36, '#ffffff', 0.22, segs);
    f.lbl = LBL.add({ pos: V3(p.x, Y.co - 1.2, p.z), html: esc(f.n), cls: 'fam', anchor: 't', pri: 3, on: false, onClick: () => select('co', head.id) });
  });
  L.fam = lineSegs(segs, { order: 2 }); scene.add(L.fam);
}

/* ---------- 产品管线: product planets + pipeline pyramid on selection ---------- */
function ensureProd() {
  if (OV.prod) return OV.prod;
  const o = OV.prod = { items: [], segs: [], lbls: [] };
  BOX.list.forEach(c => {
    const d = DET[c.id]; if (!d || !(d.mkt || []).length) return;
    const cur = (d.fin && d.fin.cur) || 'USD', fx = FX[cur] || 1;
    const top = d.mkt.filter(x => x.v > 0 && !/^其他|^other/i.test(x.n)).slice(0, 8);
    const p = cpos(c, true), r = c.s * 0.72 + 3.4, y = p.y + 2.4;
    ringSegs(p.x, y, p.z, r, 44, boxColor(c), 0.2, o.segs);
    top.forEach((x, k) => {
      const a = k / top.length * Math.PI * 2 + c.p[0] * 0.013;
      o.items.push({ co: c.id, n: x.n, v: x.v, cur, g: x.g, loe: loeOf(d, x.n), usd: x.v * fx / 1000, x: p.x + r * Math.cos(a), y, z: p.z + r * Math.sin(a), k });
    });
  });
  const mx = Math.max(...o.items.map(i => i.usd), 1);
  o.layer = new PointLayer(o.items.map(i => Object.assign({}, i, { color: loeColor(i.loe), size: 1.5 + 3.8 * Math.sqrt(i.usd / mx), alpha: 1, shape: 0 })), { order: 5, dim: 0 });
  scene.add(o.layer.obj);
  o.orbit = lineSegs(o.segs, { order: 2, opacity: 0 }); scene.add(o.orbit);
  o.items.forEach((it, i) => {
    PICK.push({ pos: V3(it.x, it.y, it.z), r: 1.6, kind: 'prod', id: it.co + ':' + i, data: { n: it.n, co: it.co, m: `${fmtMoney(it.v, it.cur)} · ${DET[it.co].mktPeriod || ''}${it.g != null ? ' · ' + fmtPct(it.g) : ''}${it.loe ? ' · 核心专利 ' + it.loe : ''}` }, on: () => S.mode === 'prod', w: 0.3 });
    it.lbl = LBL.add({ pos: V3(it.x, it.y + 1.6, it.z), html: esc(short(it.n, 14)), cls: 'prod', cvar: loeColor(it.loe), pri: 6, on: false, onClick: () => select('co', it.co) });
  });
  o.pyr = null;
  return o;
}
function prodPyramid() {
  const o = OV.prod; if (!o) return;
  disposeObj(o.pyr); o.pyr = null; (o.pyrL || []).forEach(l => LBL.set(l, { on: false }));
  const s = S.sel; if (S.mode !== 'prod' || !s || s.k !== 'co' || !DET[s.id] || !DET[s.id].pipe) return;
  const c = CO[s.id], as = DET[s.id].pipe.assets || []; const cnt = {}; as.forEach(a => { cnt[a.ph] = (cnt[a.ph] || 0) + 1; });
  const p = cpos(c, true), segs = []; let y = p.y + 6.5; o.pyrL = o.pyrL || [];
  let li = 0;
  PH_ORDER.forEach(ph => {
    const n = cnt[ph]; if (!n) return;
    const r = 1.4 + 1.5 * Math.sqrt(n);
    ringSegs(p.x, y, p.z, r, 40, PH_C[ph], 1.1, segs); ringSegs(p.x, y, p.z, r * 0.62, 30, PH_C[ph], 0.35, segs);
    const lbl = o.pyrL[li] || (o.pyrL[li] = LBL.add({ pos: V3(0, 0, 0), html: '', cls: 'ph', anchor: 'l', pri: 9, on: false }));
    LBL.set(lbl, { pos: V3(p.x + r + 0.8, y, p.z), html: `${esc(DATA.phases[ph] || ph)} <b>${n}</b>`, on: true }); lbl.el.style.setProperty('--c', PH_C[ph]);
    li++; y += 3.1;
  });
  segs.push({ p: [p.x, p.y, p.z, p.x, y, p.z], c: '#ffffff', k: 0.25 });
  o.pyr = lineSegs(segs, { order: 6 }); scene.add(o.pyr);
}
function prodEnter() { const o = ensureProd(); o.layer.dim(1); anim(420, k => { o.orbit.material.opacity = ease(k); }); }
function prodExit() { const o = OV.prod; if (!o) return; o.layer.dim(0); o.orbit.material.opacity = 0; disposeObj(o.pyr); o.pyr = null; (o.pyrL || []).forEach(l => LBL.set(l, { on: false })); o.items.forEach(it => LBL.set(it.lbl, { on: false })); }

/* ---------- 资金: revenue columns + deal arcs ---------- */
function dealList() {
  if (dealList.v) return dealList.v;
  const out = [];
  DATA.deals.forEach(d => { if (d.b && CO[d.a] && CO[d.b]) out.push({ a: d.a, b: d.b, pay: d.pay, usd: d.usd, t: d.t, v: d.v, d: d.d, k: d.k, src: '' }); });
  DATA.rels.forEach(r => { if (r.k === 'deal' && CO[r.a] && CO[r.b]) out.push({ a: r.a, b: r.b, pay: r.pay, usd: null, t: r.t, v: '', d: (ART[r.src] || {}).d, k: 'license', src: r.src }); });
  return (dealList.v = out);
}
function ensureCap() {
  if (OV.cap) return OV.cap;
  const o = OV.cap = { cols: [] };
  const list = BOX.list.filter(c => DET[c.id] && DET[c.id].cap && DET[c.id].cap.rev);
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending }), list.length);
  mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(list.length * 3), 3); mesh.frustumCulled = false; mesh.renderOrder = 3;
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), col = new THREE.Color(), segs = [];
  list.forEach((c, i) => {
    const rev = DET[c.id].cap.rev, g = growthOf(c.id), h = 3 + 40 * Math.sqrt(rev / 80), p = cpos(c, true), w = 1.7;
    m4.compose(V3(p.x, p.y + h / 2, p.z), q, V3(w, h, w)); mesh.setMatrixAt(i, m4);
    col.set(growthColor(g)).multiplyScalar(0.55); mesh.instanceColor.setXYZ(i, col.r, col.g, col.b);
    [[-1, -1], [1, -1], [1, 1], [-1, 1]].forEach(([sx, sz]) => segs.push({ p: [p.x + sx * w / 2, p.y, p.z + sz * w / 2, p.x + sx * w / 2, p.y + h, p.z + sz * w / 2], c: growthColor(g), k: 0.9 }));
    o.cols.push({ c, rev, g, h, top: V3(p.x, p.y + h, p.z) });
  });
  o.mesh = mesh; scene.add(mesh);
  o.edges = lineSegs(segs, { order: 3, opacity: 0 }); scene.add(o.edges);
  o.caps = new PointLayer(o.cols.map(x => ({ x: x.top.x, y: x.top.y + 0.3, z: x.top.z, color: growthColor(x.g), size: 4.2, alpha: 1, shape: 0 })), { order: 5, dim: 0 }); scene.add(o.caps.obj);
  o.cols.forEach(x => { x.lbl = LBL.add({ pos: x.top.clone().add(V3(0, 1.4, 0)), html: `<b>${fmtBn(x.rev).replace(' 亿美元', '')}</b><i>亿美元</i> <small class="${pctCls(x.g)}">${fmtPct(x.g)}</small>`, cls: 'col', cvar: growthColor(x.g), pri: 7, on: false, onClick: () => select('co', x.c.id) }); });
  return o;
}
function capArcs() {
  const s = S.sel, sid = s && s.k === 'co' ? s.id : null, segs = [], flows = [];
  dealList().forEach(d => {
    const A = cpos(CO[d.a], true), B = cpos(CO[d.b], true), on = !sid || d.a === sid || d.b === sid, k = on ? 1 : 0.12;
    const c = arcC(A, B, 8 + A.distanceTo(B) * 0.2);
    if (d.pay) {
      curveSegs(A, c, B, 22, COLORS.ev.rev, 0.7 * k, segs);
      if (on) { const [P, Q] = d.pay === 'a' ? [A, B] : [B, A]; const n = 2 + Math.round(Math.log10((d.usd || 0.3) * 10 + 1) * 2); flows.push({ a: P, c, b: Q, color: '#ffd98a', n, size: 1.9, spd: 0.2 }); }
    } else dashSegs(A, c, B, 22, COLORS.ev.rev, 0.6 * k, segs);
  });
  return { segs, flows };
}
function capDraw() {
  const o = OV.cap; disposeObj(o.arcs);
  const s = S.sel, R = S.rel, col = new THREE.Color();
  o.cols.forEach((x, i) => { const on = !s || !R || R.cos.has(x.c.id); col.set(growthColor(x.g)).multiplyScalar(on ? 0.55 : 0.1); o.mesh.instanceColor.setXYZ(i, col.r, col.g, col.b); });
  o.mesh.instanceColor.needsUpdate = true;
  o.caps.setAlpha((it, i) => (!s || !R || R.cos.has(o.cols[i].c.id) ? 1 : 0.12));
  const { segs, flows } = capArcs(); o.arcs = lineSegs(segs, { order: 4 }); scene.add(o.arcs); L.mflow.set(flows);
}
function capEnter() {
  const o = ensureCap(); o.caps.dim(1);
  anim(500, k => { const e = ease(k); o.mesh.material.opacity = 0.42 * e; o.edges.material.opacity = e; });
  capDraw();
}
function capExit() { const o = OV.cap; if (!o) return; o.caps.dim(0); o.mesh.material.opacity = 0; o.edges.material.opacity = 0; disposeObj(o.arcs); o.arcs = null; L.mflow.clear(); o.cols.forEach(x => LBL.set(x.lbl, { on: false })); }

/* ---------- 人才: talent arcs, revolving door ---------- */
function talentDraw() {
  const o = OV.talent || (OV.talent = {}); disposeObj(o.arcs);
  const s = S.sel, sid = s && s.k === 'co' ? s.id : null, pid = s && s.k === 'person' ? s.id : null, segs = [], flows = [];
  DATA.talent.forEach(f => {
    const A = CO[f.a] ? cpos(CO[f.a], true) : gov(), B = CO[f.b] ? cpos(CO[f.b], true) : gov();
    let on = !sid && !pid; if (sid) on = f.a === sid || f.b === sid; if (pid) on = f.ppl.some(x => x.p === pid);
    const k = on ? 1 : 0.1, isGov = !CO[f.a];
    const c = arcC(A, B, 6 + A.distanceTo(B) * 0.17), col = isGov ? '#c3a6ff' : '#7fd4ff';
    curveSegs(A, c, B, 22, col, (0.35 + 0.18 * Math.min(f.n, 4)) * k, segs);
    if (on) flows.push({ a: A, c, b: B, color: isGov ? '#d9c6ff' : '#bfe8ff', n: 1 + f.n * 2, size: 1.5 + 0.25 * f.n, spd: 0.17 });
  });
  o.arcs = lineSegs(segs, { order: 4 }); scene.add(o.arcs); L.mflow.set(flows);
}
function talentEnter() {
  const o = OV.talent || (OV.talent = {});
  if (!o.gov) {
    o.gov = new PointLayer([{ x: gov().x, y: gov().y, z: gov().z, color: '#c3a6ff', size: 7, alpha: 1, shape: 2 }], { order: 5, dim: 0 }); scene.add(o.gov.obj);
    o.govL = LBL.add({ pos: gov().clone().add(V3(0, 2.6, 0)), html: '监管与政府<small>旋转门</small>', cls: 'gov', pri: 8, on: false });
  }
  o.gov.dim(1); LBL.set(o.govL, { on: true }); talentDraw();
}
function talentExit() { const o = OV.talent; if (!o) return; disposeObj(o.arcs); o.arcs = null; L.mflow.clear(); if (o.gov) { o.gov.dim(0); LBL.set(o.govL, { on: false }); } }

/* ---------- 政策: world map, regulators, policy beams ---------- */
function ensurePolicy() {
  if (OV.policy) return OV.policy;
  const o = OV.policy = {}, J = DATA.geo.J, JC = {};
  REGS.forEach(r => { if (J[r.jur] != null && JC[J[r.jur]] == null) JC[J[r.jur]] = r.color; });
  o.dots = new PointLayer(DATA.geo.dots.map(([x, z, j]) => ({ x, y: Y.co - 0.7, z, color: j ? (JC[j] || '#6c87a8') : '#34465c', size: j ? 1.15 : 0.85, alpha: j ? 0.5 : 0.3, shape: 0 })), { order: 1, dim: 0 });
  scene.add(o.dots.obj);
  const cs = DATA.geo.coast, segs = [];
  for (let i = 0; i + 3 < cs.length; i += 4) if (cs[i] !== cs[i + 2] || cs[i + 1] !== cs[i + 3]) segs.push({ p: [cs[i], Y.co - 0.6, cs[i + 1], cs[i + 2], Y.co - 0.6, cs[i + 3]], c: '#7896b8', k: 0.55 });
  o.coast = lineSegs(segs, { order: 1, opacity: 0 }); scene.add(o.coast);
  o.regs = REGS.filter(r => r.g);
  o.beacon = new PointLayer(o.regs.map(r => ({ id: r.id, x: r.g[0], y: Y.co + REG_H, z: r.g[1], color: r.color, size: 6.2, alpha: 1, shape: 2 })), { order: 6, dim: 0 }); scene.add(o.beacon.obj);
  const bs = []; o.regs.forEach(r => bs.push({ p: [r.g[0], Y.co, r.g[1], r.g[0], Y.co + REG_H, r.g[1]], c: r.color, k: 0.4 }));
  o.stem = lineSegs(bs, { order: 3, opacity: 0 }); scene.add(o.stem);
  o.rl = {}; o.regs.forEach(r => { o.rl[r.id] = LBL.add({ pos: V3(r.g[0], Y.co + REG_H + 2.4, r.g[1]), html: esc(r.n), cls: 'reg', cvar: r.color, pri: r.ha ? 7 : 5, on: false, onClick: () => select('reg', r.id) }); });
  o.regs.forEach(r => PICK.push({ pos: V3(r.g[0], Y.co + REG_H, r.g[1]), r: 2.6, kind: 'reg', id: r.id, on: () => S.mode === 'policy' && S.morph > 0.9, w: 0.3 }));
  // continent labels
  o.zl = [['北美', -150, -10], ['欧洲', -12, -38], ['中国', 128, -4], ['日本', 176, -10]].map(([n, x, z]) => LBL.add({ pos: V3(x, Y.co - 1, z), html: n, cls: 'zone', pri: 1, on: false, always: true }));
  return o;
}
function policyBeams() {
  const o = OV.policy; disposeObj(o.beams); o.beams = null;
  if (S.mode !== 'policy') return;
  const s = S.sel, R = S.rel, segs = [], flows = [];
  DATA.policies.forEach(p => {
    const r = REG[p.reg]; if (!r || !r.g) return;
    const A = V3(r.g[0], Y.co + REG_H, r.g[1]);
    (p.aff || []).forEach(a => {
      const c = CO[a.c]; if (!c || !c.g) return;
      let on = !s; if (s) on = (s.k === 'pol' && s.id === p.key) || (s.k === 'reg' && (p.reg === s.id || (p.also || []).includes(s.id))) || (s.k === 'co' && s.id === a.c);
      const B = V3(c.g[0], Y.co + c.s * 0.9, c.g[1]), col = a.i < 0 ? '#ff6b8a' : a.i > 0 ? '#5ce6a0' : '#b8c4d9';
      const cc = arcC(A, B, 4);
      curveSegs(A, cc, B, 16, col, (on ? (s ? 0.95 : 0.34) : 0.06) * (0.6 + 0.2 * Math.abs(a.i || 1)), segs);
      if (on && s) flows.push({ a: A, c: cc, b: B, color: col, n: 2 + Math.abs(a.i || 1), size: 1.6, spd: 0.24 });
    });
  });
  o.beams = lineSegs(segs, { order: 4 }); scene.add(o.beams); L.mflow.set(flows);
  o.beacon.setAlpha(it => (!s ? 1 : (R && R.regs.has(it.id)) || (s.k === 'reg' && s.id === it.id) ? 1.6 : 0.25));
}
function policyEnter() {
  const o = ensurePolicy();
  morphTo(1, () => { o.beacon.dim(1); anim(500, k => { o.stem.material.opacity = ease(k); }); policyBeams(); ModeLabels(); });
}
function policyExit() {
  const o = OV.policy; if (!o) return;
  o.beacon.dim(0); o.stem.material.opacity = 0; disposeObj(o.beams); o.beams = null; L.mflow.clear();
  Object.values(o.rl).forEach(l => LBL.set(l, { on: false })); o.zl.forEach(l => LBL.set(l, { on: false }));
  morphTo(0);
}

/* ---------- 映射: the archive's public relations, replayable by article date ---------- */
function relDate(r) { return (ART[r.src] || {}).d || ''; }
function mapDraw() {
  const o = OV.map || (OV.map = {}); disposeObj(o.arcs);
  const s = S.sel, R = S.rel, D = S.artDate, segs = [], flows = [];
  const cur = D ? ARTS.filter(a => a.d <= D).slice(-1)[0] : null;
  DATA.rels.forEach(r => {
    const dt = relDate(r); if (D && dt > D) return;
    const A = CO[r.a] ? cpos(CO[r.a], true) : MAT[r.a] ? mpos(MAT[r.a]) : null, B = CO[r.b] ? cpos(CO[r.b], true) : MAT[r.b] ? mpos(MAT[r.b]) : null;
    if (!A || !B) return;
    let on = true;
    if (s) on = (R && ((R.cos.has(r.a) || R.mats.has(r.a)) && (R.cos.has(r.b) || R.mats.has(r.b)))) || (s.k === 'art' && r.src === s.id);
    const fresh = cur && r.src === cur.id;
    const both = CO[r.a] && CO[r.b], c = both ? arcC(A, B, 5 + A.distanceTo(B) * 0.17) : A.clone().add(B).multiplyScalar(0.5);
    const col = COLORS.ev[r.ev], k = (on ? 1 : 0.08) * (fresh ? 1.5 : 1);
    if (r.ev === 'cap') dashSegs(A, c, B, 24, col, 0.75 * k, segs);
    else { curveSegs(A, c, B, 20, col, (r.ev === 'rev' ? 1.25 : 0.85) * k, segs); if (r.ev === 'rev') { const o2 = V3(0, 0.45, 0); curveSegs(A.clone().add(o2), c.clone().add(o2), B.clone().add(o2), 20, col, 0.8 * k, segs); } }
    if ((on && (s || fresh)) || (!s && !D && r.ev !== 'cap')) flows.push({ a: A, c, b: B, color: col, n: r.ev === 'rev' ? 4 : r.ev === 'rel' ? 2 : 1, size: r.ev === 'rev' ? 2.1 : 1.5, spd: 0.16 });
  });
  o.arcs = lineSegs(segs, { order: 4 }); scene.add(o.arcs); L.mflow.set(flows.slice(0, 600));
}
function mapEnter() { mapDraw(); }
function mapExit() { const o = OV.map; if (!o) return; disposeObj(o.arcs); o.arcs = null; L.mflow.clear(); stopReplay(); S.artDate = null; }
let replayT = 0;
function startReplay() {
  stopReplay(); const list = ARTS.filter(a => a.d).map(a => a.d); const uniq = [...new Set(list)].sort(); let i = 0;
  const step = () => { if (S.mode !== 'map') return stopReplay(); S.artDate = uniq[i]; mapDraw(); applyHighlight(); renderTimeline(); i++; if (i < uniq.length) replayT = setTimeout(step, 700); else replayT = setTimeout(() => { S.artDate = null; mapDraw(); applyHighlight(); replayT = 0; renderTimeline(); }, 1600); };
  step();
}
function stopReplay() { if (replayT) { clearTimeout(replayT); replayT = 0; } }

/* ---------- mode switch & hooks ---------- */
const ENTER = { prod: prodEnter, cap: capEnter, talent: talentEnter, policy: policyEnter, map: mapEnter };
const EXIT = { prod: prodExit, cap: capExit, talent: talentExit, policy: policyExit, map: mapExit };
function setMode(id, opt = {}) {
  if (!MODE[id]) id = 'overview';
  const prev = S.mode; if (prev === id && !opt.force) return;
  if (G.ok && EXIT[prev]) EXIT[prev]();
  S.mode = id;
  S.matLens = id === 'map' ? 'cov' : (S.matLensUser || 'st');
  if (id !== 'tech') { S.year = 2030; if (yearT) { clearInterval(yearT); yearT = 0; } const big = $('#bigyear'); if (big) big.hidden = true; }
  if (id !== 'mat') S.matFilter = null;
  if (S.sel && !selValidIn(id)) S.sel = null;
  if (G.ok) {
    applyDims();
    if (ENTER[id]) ENTER[id]();
    if (id !== 'policy' && S.morph > 0) morphTo(0);
  }
  computeRelated();
  if (G.ok) { applyHighlight(); buildTrace(); ModeSelect(); }
  $$('#modes button').forEach(b => b.classList.toggle('on', b.dataset.m === id));
  document.body.dataset.mode = id;
  renderLedger(); renderChain(); renderLegend(); renderBar();
  setHint(MODE[id].hint);
  if (opt.fly !== false && G.ok) { if (S.sel) flyToSel(); else if (id === 'policy') flyTo(defaultView(), 1500); else resetView(); }
  writeHash();
}
function selValidIn(id) { if (!S.sel) return true; if (id === 'policy') return ['co', 'reg', 'pol'].includes(S.sel.k); if (['reg', 'pol'].includes(S.sel.k)) return id === 'policy'; return true; }
function ModeSelect() {
  if (S.mode === 'prod') prodPyramid();
  else if (S.mode === 'cap' && OV.cap) capDraw();
  else if (S.mode === 'talent') talentDraw();
  else if (S.mode === 'policy' && OV.policy && S.morph > 0.9) policyBeams();
  else if (S.mode === 'map') mapDraw();
  ModeLabels();
}
function ModeLabels() {
  const m = S.mode, s = S.sel, R = S.rel;
  DATA.fam.forEach(f => { if (f.lbl) LBL.set(f.lbl, { on: (m === 'overview' || m === 'map' || m === 'mat') && (!s || (R && R.cos.has(f.head))) }); });
  if (OV.prod) OV.prod.items.forEach(it => LBL.set(it.lbl, { on: m === 'prod' && !!s && s.k === 'co' && s.id === it.co }));
  if (OV.cap) OV.cap.cols.forEach(x => LBL.set(x.lbl, { on: m === 'cap' && (!s || (R && R.cos.has(x.c.id))) }));
  if (OV.policy) {
    const pm = m === 'policy' && S.morph > 0.9;
    Object.entries(OV.policy.rl).forEach(([id, l]) => LBL.set(l, { on: pm && (!s || (R && R.regs.has(id)) || (s.k === 'reg' && s.id === id)) }));
    OV.policy.zl.forEach(l => LBL.set(l, { on: pm }));
  }
  if (m === 'policy' && S.morph > 0.5) BOX.list.forEach(c => LBL.set(CL[c.id], { on: !s || (R && R.cos.has(c.id)), pri: s && s.k === 'co' && s.id === c.id ? 10 : (c.tier === 'core' ? 5 : 3) }));
  if (m === 'talent' || m === 'cap' || m === 'prod') BOX.list.forEach(c => { if (!s) LBL.set(CL[c.id], { on: true }); });
}
