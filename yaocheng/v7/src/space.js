/* ===== space: one pyramid, three tiers sharing polar coordinates =====
   angle = technology lane · radius = position on the chain (discovery at the centre → market at the rim)
   tiers: 技术 (top) · 关键物料 (middle) · 公司 (base, the "space boxes") */
const S = { sel: null, mode: 'overview', rel: null, morph: 0, hover: null, focus: null, year: 2030, matLens: 'st', techLens: 'lane', artDate: null };
const Y = { tech: TIER.tech.y, mat: TIER.mat.y, co: TIER.co.y };
const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
const tpos = t => V3(t.p[0], Y.tech, t.p[1]);
const mpos = m => V3(m.p[0], Y.mat, m.p[1]);
function cpos(c, top = false) {
  const k = S.morph, h = c.kind === 'box' ? c.s * 0.45 : 0.3;
  let x = c.p[0], z = c.p[1];
  if (k > 0 && c.g) { x = lerp(x, c.g[0], k); z = lerp(z, c.g[1], k); }
  return V3(x, Y.co + (top ? h * 2 : h), z);
}
function laneMid(l) { return (l.a0 + l.a1) / 2; }
function polarV(th, u, R, y) { return V3(R * u * Math.sin(th), y, R * u * Math.cos(th)); }
function laneColor(id) { return (LANE[id] || {}).color || '#8fb3d9'; }
const L = {}; // scene layers
const POL = by(DATA.policies, 'key');

/* ---------------- build ---------------- */
function buildScene() {
  LBL = new Labels($('#labels'));
  scene.add(starfield(MOBILE ? 800 : 1500));
  buildGuides();
  buildTechLayer();
  buildMatLayer();
  buildCoLayer();
  L.trace = new THREE.Group(); scene.add(L.trace);
  L.flow = new FlowLayer(7); scene.add(L.flow.obj);
  L.mflow = new FlowLayer(6); scene.add(L.mflow.obj);
  buildStaticLabels();
}
function buildGuides() {
  const segs = [];
  const T = [['tech', TIER.tech.R, Y.tech, '#5ad1ff'], ['mat', TIER.mat.R, Y.mat, '#f0b45a'], ['co', TIER.co.R, Y.co, '#8fb3d9']];
  T.forEach(([id, R, y, c]) => {
    circleSegs(R, y, 180, c, 0.30, segs);
    BANDS.slice(1).forEach(b => circleSegs(R * b.u0, y, 140, c, 0.075, segs));
    circleSegs(R * 0.10, y, 48, c, 0.12, segs);
    LANES.forEach(l => { const a = l.a0; segs.push({ p: [R * 0.1 * Math.sin(a), y, R * 0.1 * Math.cos(a), R * (id === 'co' ? 1.17 : 1) * Math.sin(a), y, R * (id === 'co' ? 1.17 : 1) * Math.cos(a)], c, k: 0.12 }); });
    // lane colour arcs on the rim
    LANES.forEach(l => circleSegs(R * (id === 'co' ? 1.17 : 1.0) + 0.6, y, 28, l.color, 0.55, segs, l.a0 + 0.01, l.a1 - 0.01));
    if (id === 'co') circleSegs(R * 1.0, y, 160, c, 0.14, segs);
  });
  // the pyramid's frame: eight slanted edges along the lane boundaries, and the gold axis through the centre
  LANES.forEach(l => {
    const a = l.a0, s0 = Math.sin(a), c0 = Math.cos(a);
    const P = [[TIER.co.R * 1.17, Y.co], [TIER.mat.R, Y.mat], [TIER.tech.R, Y.tech]];
    for (let i = 0; i < 2; i++) { const [r1, y1] = P[i], [r2, y2] = P[i + 1]; for (let k = 0; k < 6; k++) { const t0 = k / 6, t1 = (k + 1) / 6; const ra = lerp(r1, r2, t0), rb = lerp(r1, r2, t1); segs.push({ p: [ra * s0, lerp(y1, y2, t0), ra * c0, rb * s0, lerp(y1, y2, t1), rb * c0], c: '#8fb3d9', k: 0.05 + 0.09 * Math.sin(Math.PI * (k + 0.5) / 6) }); } }
  });
  for (let k = 0; k < 12; k++) { const y0 = lerp(Y.co, Y.tech + 24, k / 12), y1 = lerp(Y.co, Y.tech + 24, (k + 1) / 12); segs.push({ p: [0, y0, 0, 0, y1, 0], c: '#ffd98a', k: 0.1 + 0.25 * (k / 12) }); }
  L.guides = lineSegs(segs, { order: 1 }); scene.add(L.guides);
  L.apex = new PointLayer([{ x: 0, y: Y.tech + 24, z: 0, color: '#ffd98a', size: 6, alpha: 1, shape: 0 }, { x: 0, y: Y.mat, z: 0, color: '#ffd98a', size: 2.6, alpha: 0.8, shape: 0 }, { x: 0, y: Y.co, z: 0, color: '#ffd98a', size: 2.6, alpha: 0.8, shape: 0 }], { order: 3 });
  scene.add(L.apex.obj);
  // faint tier fills
  L.fills = [];
  T.forEach(([id, R, y, c]) => {
    const r = id === 'co' ? R * 1.17 : R;
    const m = new THREE.Mesh(new THREE.CircleGeometry(r, 96), new THREE.MeshBasicMaterial({ color: new THREE.Color(c), transparent: true, opacity: id === 'tech' ? 0.035 : 0.028, depthWrite: false }));
    m.rotation.x = -Math.PI / 2; m.position.y = y - 0.05; m.renderOrder = 0; scene.add(m); L.fills.push(m);
  });
}
const TECH_SIZE = { 1: 3.9, 2: 3.0, 3: 2.35, 4: 1.9 };
function buildTechLayer() {
  const items = TECHS.map(t => ({ id: t.id, t, x: t.p[0], y: Y.tech, z: t.p[1], color: laneColor(t.ln), size: TECH_SIZE[t.imp] || 2.2, alpha: 1, shape: 0 }));
  L.tech = new PointLayer(items, { order: 4 }); scene.add(L.tech.obj);
  // lineage curves (child colour), slightly arched above the tier
  const segs = [];
  TECHS.forEach(t => t.pre.forEach(pid => {
    const a = tpos(TECH[pid]), b = tpos(t), c = a.clone().add(b).multiplyScalar(0.5); c.y += 3 + a.distanceTo(b) * 0.08;
    curveSegs(a, c, b, 8, laneColor(t.ln), 0.20, segs);
  }));
  L.lineage = lineSegs(segs, { order: 2 }); scene.add(L.lineage);
  TECHS.forEach(t => PICK.push({ pos: tpos(t), r: TECH_SIZE[t.imp] * 0.55, kind: 'tech', id: t.id, on: () => L.tech.mat.uniforms.uDim.value > 0.3 && techVisible(t), w: S.mode === 'tech' ? 0.2 : 0 }));
}
function techVisible(t) { return !(S.mode === 'tech' && t.y && t.y > S.year + 0.5); }
function matColor(m) {
  if (S.matLens === 'cov') { const d = firstCover(m.id); return d ? (S.artDate && d > S.artDate ? '#34465c' : COLORS.gold) : '#34465c'; }
  if (S.matLens === 'lane') return laneColor(m.lane);
  return COLORS.st[m.st] || '#ccc';
}
function buildMatLayer() {
  const items = MATS.map(m => ({ id: m.id, m, x: m.p[0], y: Y.mat, z: m.p[1], color: matColor(m), size: 7.4, alpha: 1, shape: 1 }));
  L.mat = new PointLayer(items, { order: 4 }); scene.add(L.mat.obj);
  MATS.forEach(m => PICK.push({ pos: mpos(m), r: 3.2, kind: 'mat', id: m.id, on: () => L.mat.mat.uniforms.uDim.value > 0.3, w: S.mode === 'mat' ? 0.3 : 0.1 }));
}
/* companies: glass boxes (tracked) + chips (suppliers and mapped companies) */
const BOX = { list: COS.filter(c => c.kind === 'box'), k: [] };
const CHIPS = COS.filter(c => c.kind === 'chip');
function boxColor(c) { return COLORS.box[c.grp] || '#8fb3d9'; }
const CUBE = [[-.5, -.5, -.5], [.5, -.5, -.5], [.5, .5, -.5], [-.5, .5, -.5], [-.5, -.5, .5], [.5, -.5, .5], [.5, .5, .5], [-.5, .5, .5]];
const CE = [[0, 1], [1, 2], [2, 3], [3, 0], [4, 5], [5, 6], [6, 7], [7, 4], [0, 4], [1, 5], [2, 6], [3, 7]];
function buildCoLayer() {
  const n = BOX.list.length;
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.2, depthWrite: false, blending: THREE.AdditiveBlending }), n);
  mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(n * 3), 3);
  mesh.frustumCulled = false; mesh.renderOrder = 3; L.boxMesh = mesh; scene.add(mesh);
  const eg = new THREE.BufferGeometry();
  eg.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 24 * 3), 3));
  eg.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 24 * 3), 3));
  L.boxEdges = new THREE.LineSegments(eg, new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
  L.boxEdges.frustumCulled = false; L.boxEdges.renderOrder = 3; scene.add(L.boxEdges);
  L.boxGlow = new PointLayer(BOX.list.map(c => ({ id: c.id, c, x: c.p[0], y: Y.co + c.s * 0.45, z: c.p[1], color: boxColor(c), size: c.s * 2.6, alpha: 0.32, shape: 0 })), { order: 2 });
  scene.add(L.boxGlow.obj);
  BOX.k = BOX.list.map(() => 1);
  layoutBoxes();
  L.chip = new PointLayer(CHIPS.map(c => ({ id: c.id, c, x: c.p[0], y: Y.co + 0.3, z: c.p[1], color: c.r === 'cn' ? COLORS.cn : COLORS.ov, size: 3.0, alpha: 1, shape: 3 })), { order: 4 });
  scene.add(L.chip.obj);
  BOX.list.forEach(c => PICK.push({ pos: () => cpos(c), r: c.s * 0.7, kind: 'co', id: c.id, on: () => L.boxGlow.mat.uniforms.uDim.value > 0.2, w: 0.15 }));
  CHIPS.forEach(c => PICK.push({ pos: () => cpos(c), r: 1.4, kind: 'co', id: c.id, on: () => L.chip.mat.uniforms.uDim.value > 0.25 && S.morph < 0.5 }));
}
function layoutBoxes() {
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), sc = new THREE.Vector3(), col = new THREE.Color();
  const ep = L.boxEdges.geometry.attributes.position.array, ec = L.boxEdges.geometry.attributes.color.array;
  BOX.list.forEach((c, i) => {
    const p = cpos(c), s = c.s, h = s * 0.9, k = BOX.k[i];
    m4.compose(p, q, sc.set(s, h, s)); L.boxMesh.setMatrixAt(i, m4);
    col.set(boxColor(c)).multiplyScalar(0.55 * k); L.boxMesh.instanceColor.setXYZ(i, col.r, col.g, col.b);
    col.set(boxColor(c)).multiplyScalar(Math.min(1.6, 0.25 + 0.85 * k));
    CE.forEach(([a, b], e) => {
      const A = CUBE[a], B = CUBE[b], o = (i * 24 + e * 2) * 3;
      ep[o] = p.x + A[0] * s; ep[o + 1] = p.y + A[1] * h; ep[o + 2] = p.z + A[2] * s;
      ep[o + 3] = p.x + B[0] * s; ep[o + 4] = p.y + B[1] * h; ep[o + 5] = p.z + B[2] * s;
      ec.set([col.r, col.g, col.b, col.r, col.g, col.b], o);
    });
    L.boxGlow.setPos(i, p.x, p.y, p.z);
  });
  L.boxMesh.instanceMatrix.needsUpdate = true; L.boxMesh.instanceColor.needsUpdate = true;
  L.boxEdges.geometry.attributes.position.needsUpdate = true; L.boxEdges.geometry.attributes.color.needsUpdate = true;
  L.boxGlow.flushPos();
}
function setBoxK(fn) { BOX.list.forEach((c, i) => { BOX.k[i] = fn(c); }); layoutBoxes(); }

/* ---------------- labels ---------------- */
const TL = {}, ML = {}, CL = {}, LANE_L = [], TIER_L = [];
function buildStaticLabels() {
  LANES.forEach(l => {
    const th = laneMid(l);
    LANE_L.push(LBL.add({ pos: polarV(th, 1.27, TIER.co.R, Y.co), html: `<b>${esc(l.n)}</b>`, cls: 'lane', cvar: l.color, pri: 9, always: true, anchor: 'c', onClick: () => faceLane(l.id) }));
  });
  BANDS.forEach((b, i) => {
    const u = (b.u0 + b.u1) / 2;
    LBL.add({ pos: polarV(-0.035, u, TIER.tech.R, Y.tech + 1.5), html: `${esc(b.n)}`, cls: 'band', pri: 8, anchor: 'c', on: true, mode: 'band' });
  });
  [['tech', '技术', TECHS.length + ' 项'], ['mat', '关键物料', MATS.length + ' 类'], ['co', '公司', COS.length + ' 家']].forEach(([id, n, c]) => {
    const R = TIER[id].R * (id === 'co' ? 1.17 : 1);
    TIER_L.push(LBL.add({ id, pos: V3(-R - 6, Y[id], 0), html: `<b>${n}</b><small>${c}</small>`, cls: 'tier tier-' + id, pri: 9.5, anchor: 'r' }));
  });
  TECHS.forEach(t => { TL[t.id] = LBL.add({ pos: V3(t.p[0], Y.tech + 2.2, t.p[1]), html: esc(short(t.n, 12)), cls: 'node' + (t.imp === 1 ? ' big' : ''), cvar: laneColor(t.ln), pri: t.imp === 1 ? 3 : 1, on: false, onClick: () => select('tech', t.id) }); });
  MATS.forEach(m => { ML[m.id] = LBL.add({ pos: V3(m.p[0], Y.mat + 3.4, m.p[1]), html: esc(short(m.n, 11)), cls: 'mat st-' + m.st, cvar: COLORS.st[m.st], pri: m.st === 'hot' ? 4 : m.st === 'lock' ? 3 : 2, on: false, onClick: () => select('mat', m.id) }); });
  COS.forEach(c => {
    const isBox = c.kind === 'box';
    CL[c.id] = LBL.add({ pos: () => { const p = cpos(c, true); p.y += isBox ? 1.2 : 1.2; return p; }, html: esc(short(c.n, 10)), cls: isBox ? 'co g-' + c.grp : 'chip r-' + c.r,
      cvar: isBox ? boxColor(c) : (c.r === 'cn' ? COLORS.cn : COLORS.ov), pri: isBox ? (c.tier === 'core' ? 4 : 2) + Math.min(2, (c.mcap || 0) / 400) : 1, on: false, onClick: () => select('co', c.id) });
  });
}
function faceLane(id) {
  const l = LANE[id]; if (!l || !G.ok) return;
  const s = camSph(); flyTo({ yaw: laneMid(l), pitch: Math.max(0.42, s.pitch), dist: s.d, target: [0, (Y.tech + Y.co) / 2 - 4, 0] }, 900);
}

/* ---------------- related sets ---------------- */
function rel0() { return { techs: new Set(), mats: new Set(), cos: new Set(), drugs: new Set(), rels: [], arts: new Set(), people: new Set(), regs: new Set(), anc: new Set(), desc: new Set() }; }
function ancestors(id, depth, out) { if (!depth) return; (TECH[id].pre || []).forEach(p => { out.add(p); ancestors(p, depth - 1, out); }); }
function computeRelated() {
  const s = S.sel; if (!s) { S.rel = null; return; }
  const R = rel0();
  if (s.k === 'tech') {
    const t = TECH[s.id]; R.techs.add(t.id);
    ancestors(t.id, 3, R.anc); (t.nx || []).forEach(x => R.desc.add(x));
    R.anc.forEach(x => R.techs.add(x)); R.desc.forEach(x => R.techs.add(x));
    t.dr.forEach(d => R.drugs.add(d)); t.mt.forEach(m => R.mats.add(m));
    (TECH_COS[t.id] || []).forEach(c => R.cos.add(c));
    t.mt.forEach(m => MAT[m].sup.slice(0, 8).forEach(x => R.cos.add(x[0])));
    const dos = t.dos && DOS[t.dos]; if (dos) (dos.mats || []).forEach(m => R.mats.add(m));
  } else if (s.k === 'mat') {
    const m = MAT[s.id]; R.mats.add(m.id);
    m.tx.forEach(t => { R.techs.add(t); (TECH[t].dr || []).forEach(d => R.drugs.add(d)); });
    m.sup.forEach(x => R.cos.add(x[0]));
    (REL_OF[m.id] || []).forEach(r => { R.rels.push(r); R.cos.add(r.a === m.id ? r.b : r.a); });
    (m.arts || []).forEach(a => R.arts.add(a));
  } else if (s.k === 'co') {
    const c = CO[s.id]; R.cos.add(c.id);
    (c.mt || []).forEach(m => R.mats.add(m));
    (c.tx || []).forEach(t => R.techs.add(t));
    (c.dr || []).forEach(d => R.drugs.add(d));
    (REL_OF[c.id] || []).forEach(r => { R.rels.push(r); const o = r.a === c.id ? r.b : r.a; if (CO[o]) R.cos.add(o); else if (MAT[o]) R.mats.add(o); R.arts.add(r.src); });
    if (c.fam && FAM[c.fam]) FAM[c.fam].m.forEach(x => R.cos.add(x));
    if (S.mode === 'talent') DATA.talent.forEach(f => { if (f.a === c.id || f.b === c.id) { R.cos.add(f.a); R.cos.add(f.b); } });
    if (S.mode === 'cap') DATA.deals.forEach(d => { if ((d.a === c.id || d.b === c.id) && d.b) { R.cos.add(d.a); R.cos.add(d.b); } });
    if (S.mode === 'policy' && DET[c.id]) (DET[c.id].pol || []).forEach(p => R.regs.add(p.reg));
  } else if (s.k === 'drug') {
    const d = DRUG[s.id]; R.drugs.add(d.id); d.techs.forEach(t => R.techs.add(t)); d.cos.forEach(c => R.cos.add(c));
    d.techs.forEach(t => (TECH[t].mt || []).forEach(m => R.mats.add(m)));
  } else if (s.k === 'art') {
    const a = ART[s.id]; R.arts.add(a.id); a.cov.forEach(m => R.mats.add(m));
    (ART_REL[a.id] || []).forEach(r => { R.rels.push(r); [r.a, r.b].forEach(x => { if (CO[x]) R.cos.add(x); else if (MAT[x]) R.mats.add(x); }); });
  } else if (s.k === 'frame') {
    const f = FRAME[s.id];
    f.segs.forEach(sg => { sg.mat.forEach(m => R.mats.add(m)); (sg.dm || []).forEach(x => R.cos.add(x[0])); });
    R.mats.forEach(m => MAT[m].sup.forEach(x => { if (x[3] === 'rel' || x[3] === 'rev') R.cos.add(x[0]); }));
    f.src.forEach(a => R.arts.add(a));
  } else if (s.k === 'reg') {
    R.regs.add(s.id);
    Object.entries(DET).forEach(([cid, d]) => (d.pol || []).forEach(p => { if (p.reg === s.id) R.cos.add(cid); }));
    DATA.policies.forEach(p => { if (p.reg === s.id || (p.also || []).includes(s.id)) (p.aff || []).forEach(a => R.cos.add(a.c)); });
  } else if (s.k === 'pol') {
    const p = POL[s.id]; if (p) { R.regs.add(p.reg); (p.also || []).forEach(x => R.regs.add(x)); (p.aff || []).forEach(a => R.cos.add(a.c)); }
  } else if (s.k === 'person') {
    const p = PEOPLE[s.id]; if (p) { R.people.add(p.id); R.cos.add(p.co); (p.prev || []).forEach(x => { if (x.oid && CO[x.oid]) R.cos.add(x.oid); }); }
  }
  S.rel = R;
}

/* ---------------- highlight & trace ---------------- */
function isSel(k, id) { return S.sel && S.sel.k === k && S.sel.id === id; }
function applyHighlight() {
  const R = S.rel, has = !!R;
  const yr = S.year, tm = S.mode === 'tech';
  L.tech.setAlpha(it => {
    const t = it.t; if (tm && t.y && t.y > yr + 0.5) return 0;
    if (!has) return S.techLens === 'heat' ? 0.35 + Math.min(0.75, (t.cp.n1 || 0) / 60) : 1;
    if (isSel('tech', t.id)) return 1.6;
    return R.techs.has(t.id) ? 1 : 0.1;
  });
  L.tech.setColor(it => techColor(it.t));
  L.mat.setAlpha(it => { if (!has) return matBaseAlpha(it.m); if (isSel('mat', it.id)) return 1.6; return R.mats.has(it.id) ? 1 : 0.12; });
  L.mat.setColor(it => matColor(it.m));
  L.chip.setAlpha(it => {
    const c = it.c, k = 1 - S.morph;
    if (!has) return chipBaseAlpha(c) * k;
    if (isSel('co', c.id)) return 1.6 * Math.max(k, 0.01);
    return (R.cos.has(c.id) ? 1 : 0.1) * k;
  });
  setBoxK(c => { if (!has) return boxBaseK(c); if (isSel('co', c.id)) return 1.5; return R.cos.has(c.id) ? 1.05 : 0.22; });
  L.boxGlow.setAlpha(it => { if (!has) return 0.3; if (isSel('co', it.id)) return 0.9; return S.rel.cos.has(it.id) ? 0.38 : 0.06; });
  // lineage dim when a selection exists
  L.lineage.material.opacity = (has ? 0.3 : (S.mode === 'tech' ? 1 : 0.6)) * Math.min(1, MODE[S.mode].d[0] * 1.2);
  updateLabels();
  invalidate();
}
function techColor(t) {
  if (S.techLens === 'era') { const y = t.y || 1990; const k = clamp((y - 1950) / 80, 0, 1); return new THREE.Color().setHSL(0.62 - 0.55 * k, 0.75, 0.6); }
  if (S.techLens === 'heat') { const h = Math.min(1, (t.cp.n1 || 0) / 80); return new THREE.Color('#3d5a80').lerp(new THREE.Color(COLORS.gold2), h); }
  return laneColor(t.ln);
}
function matBaseAlpha(m) {
  if (S.matFilter && S.mode === 'mat') return m.st === S.matFilter ? 1.3 : 0.12;
  if (S.matLens === 'cov') { const d = firstCover(m.id); return d && (!S.artDate || d <= S.artDate) ? 1 : 0.3; }
  return 1;
}
function coFirstDate(id) { if (!coFirstDate.m) { coFirstDate.m = {}; DATA.rels.forEach(r => { const d = (ART[r.src] || {}).d || ''; [r.a, r.b].forEach(x => { if (!coFirstDate.m[x] || d < coFirstDate.m[x]) coFirstDate.m[x] = d; }); }); } return coFirstDate.m[id]; }
function chipBaseAlpha(c) {
  if (S.mode === 'map') { const d = coFirstDate(c.id); return d != null && (!S.artDate || d <= S.artDate) ? 1 : (c.arts && c.arts.length && !S.artDate ? 0.8 : 0.16); }
  if (S.mode === 'mat') return 0.95;
  return 0.7;
}
function boxBaseK(c) { return c.tier === 'core' ? 1 : 0.7; }
function firstCover(mid) { if (!firstCover.map) { firstCover.map = {}; ARTS.forEach(a => a.cov.forEach(m => { if (!firstCover.map[m]) firstCover.map[m] = a.d; })); } return firstCover.map[mid]; }

function clearTrace() { while (L.trace.children.length) { const o = L.trace.children.pop(); o.geometry.dispose(); o.material.dispose(); } L.flow.clear(); }
function addCurve(segs, flows, a, b, color, opt = {}) {
  const c = a.clone().add(b).multiplyScalar(0.5);
  if (opt.arch != null) c.y += opt.arch; else c.y = lerp(a.y, b.y, 0.5) + (opt.lift || 0);
  curveSegs(a, c, b, opt.n || 14, color, opt.k == null ? 0.9 : opt.k, segs);
  if (flows && opt.flow !== false) flows.push({ a, c, b, color, n: opt.np || 3, size: opt.size || 1.7, spd: opt.spd || 0.22 });
}
function buildTrace() {
  clearTrace();
  const R = S.rel, s = S.sel; if (!R) return;
  if (S.morph > 0.01) return;
  if (!MODE[S.mode].trace && !['tech', 'mat', 'drug', 'art', 'frame'].includes(s.k)) return;
  const segs = [], flows = [];
  const gold = COLORS.gold, gold2 = COLORS.gold2;
  if (s.k === 'tech') {
    const t = TECH[s.id], tp = tpos(t);
    R.anc.forEach(p => (TECH[p].nx || []).forEach(n => { if (R.anc.has(n) || n === t.id) addCurve(segs, flows, tpos(TECH[p]), tpos(TECH[n]), gold2, { arch: 5, k: 1, np: 2 }); }));
    R.desc.forEach(n => addCurve(segs, flows, tp, tpos(TECH[n]), '#5ad1ff', { arch: 5, k: 0.8, np: 2 }));
    t.mt.forEach(m => { const mp = mpos(MAT[m]); addCurve(segs, flows, tp, mp, gold, { lift: 2, k: 1, np: 4 });
      MAT[m].sup.slice(0, 8).forEach(x => { const c = CO[x[0]]; if (c) addCurve(segs, flows, mp, cpos(c), COLORS.ev[x[3]] || (x[1] === 'cn' ? COLORS.cn : COLORS.ov), { lift: -3, k: 0.55, np: 2, size: 1.3 }); }); });
    (TECH_COS[t.id] || []).forEach(cid => { const c = CO[cid]; if (c && c.kind === 'box') addCurve(segs, flows, tp, cpos(c, true), '#c9a8ff', { lift: 6, k: 0.45, np: 2, size: 1.3, spd: 0.15 }); });
  } else if (s.k === 'mat') {
    const m = MAT[s.id], mp = mpos(m);
    m.tx.forEach(tid => addCurve(segs, flows, mp, tpos(TECH[tid]), gold, { lift: 2, k: 1, np: 3, spd: 0.26 }));
    m.sup.forEach(x => { const c = CO[x[0]]; if (c) addCurve(segs, flows, cpos(c), mp, COLORS.ev[x[3]] || (x[1] === 'cn' ? COLORS.cn : COLORS.ov), { lift: -3, k: x[3] === 'rev' ? 1.1 : 0.75, np: 3, size: x[3] === 'rev' ? 2 : 1.5 }); });
  } else if (s.k === 'co') {
    const c = CO[s.id], cp = cpos(c, true);
    (c.mt || []).forEach(m => { const mp = mpos(MAT[m]); addCurve(segs, flows, cp, mp, gold, { lift: -2, k: 0.95, np: 3 }); });
    if (c.kind === 'box') (c.tx || []).slice(0, 10).forEach(t => addCurve(segs, flows, cp, tpos(TECH[t]), '#c9a8ff', { lift: 4, k: 0.5, np: 2, size: 1.3, spd: 0.16 }));
    (REL_OF[c.id] || []).forEach(r => {
      const o = r.a === c.id ? r.b : r.a, oc = CO[o], om = MAT[o];
      const op = oc ? cpos(oc, true) : om ? mpos(om) : null; if (!op) return;
      addCurve(segs, flows, cp, op, COLORS.ev[r.ev], { arch: oc ? 6 + cp.distanceTo(op) * 0.16 : null, lift: om ? 0 : undefined, k: r.ev === 'cap' ? 0.55 : 1, np: r.ev === 'cap' ? 2 : 3, size: r.ev === 'rev' ? 2 : 1.5 });
    });
    if (c.fam && FAM[c.fam]) FAM[c.fam].m.forEach(x => { if (x !== c.id && CO[x]) addCurve(segs, null, cp, cpos(CO[x], true), '#ffffff', { arch: 4, k: 0.5, flow: false }); });
  } else if (s.k === 'drug') {
    const d = DRUG[s.id];
    d.cos.forEach(cid => { const c = CO[cid]; if (!c) return; d.techs.forEach(t => addCurve(segs, flows, cpos(c, true), tpos(TECH[t]), gold, { lift: 5, k: 0.8, np: 2 })); });
  } else if (s.k === 'art' || s.k === 'frame') {
    const rs = s.k === 'art' ? R.rels : DATA.rels.filter(r => R.cos.has(r.a) && R.cos.has(r.b));
    rs.forEach(r => drawRel(r, segs, flows));
    if (s.k === 'frame') R.mats.forEach(m => MAT[m].sup.forEach(x => { if (R.cos.has(x[0]) && CO[x[0]]) addCurve(segs, flows, cpos(CO[x[0]]), mpos(MAT[m]), COLORS.ev[x[3]] || COLORS.gold, { lift: -3, k: 0.7, np: 2 }); }));
  }
  if (segs.length) L.trace.add(lineSegs(segs, { order: 5 }));
  L.flow.set(flows.slice(0, 900));
}
function drawRel(r, segs, flows) {
  const A = CO[r.a] ? cpos(CO[r.a], true) : MAT[r.a] ? mpos(MAT[r.a]) : null;
  const B = CO[r.b] ? cpos(CO[r.b], true) : MAT[r.b] ? mpos(MAT[r.b]) : null;
  if (!A || !B) return;
  const bothCo = CO[r.a] && CO[r.b];
  addCurve(segs, flows, A, B, COLORS.ev[r.ev], { arch: bothCo ? 5 + A.distanceTo(B) * 0.17 : null, k: r.ev === 'cap' ? 0.5 : r.ev === 'rev' ? 1.15 : 0.9, np: r.ev === 'cap' ? 1 : 3, size: r.ev === 'rev' ? 2.1 : 1.5, spd: 0.18 });
}

/* ---------------- labels per mode/selection ---------------- */
function updateLabels() {
  const R = S.rel, m = S.mode, sel = S.sel;
  const techMode = m === 'tech' || m === 'overview', matMode = m === 'mat' || m === 'map' || m === 'overview', coMode = !['tech'].includes(m);
  TECHS.forEach(t => {
    const lb = TL[t.id]; let on = false, pri = t.imp === 1 ? 3 : 1;
    if (R) { on = R.techs.has(t.id) && (MODE[m].d[0] >= 0.25 || sel.k === 'tech' || sel.k === 'drug'); pri = isSel('tech', t.id) ? 10 : 5; }
    else on = techMode && (t.imp === 1 || (m === 'tech' && t.imp === 2)) && techVisible(t);
    if (S.morph > 0.5) on = false;
    LBL.set(lb, { on, pri, cls: 'node' + (t.imp === 1 ? ' big' : '') + (isSel('tech', t.id) ? ' on' : '') });
  });
  MATS.forEach(x => {
    const lb = ML[x.id]; let on = false, pri = lb.pri;
    if (R) { on = R.mats.has(x.id) && (MODE[m].d[1] >= 0.25 || sel.k === 'mat' || sel.k === 'tech'); pri = isSel('mat', x.id) ? 10 : 6; }
    else on = matMode && (m === 'mat' ? (!S.matFilter || x.st === S.matFilter) : m === 'map' ? !!firstCover(x.id) && (!S.artDate || firstCover(x.id) <= S.artDate) : (x.st === 'hot' || x.st === 'lock'));
    if (S.morph > 0.5) on = false;
    LBL.set(lb, { on, pri, cls: 'mat st-' + x.st + (isSel('mat', x.id) ? ' on' : '') });
  });
  COS.forEach(c => {
    const lb = CL[c.id], isBox = c.kind === 'box'; let on = false, pri = lb.pri;
    if (R) { on = R.cos.has(c.id); pri = isSel('co', c.id) ? 10 : isBox ? 6 : 5; }
    else if (isBox) on = coMode && (m !== 'overview' || c.tier === 'core');
    else on = (m === 'map' && (REL_OF[c.id] || []).some(r => r.ev !== 'cap' && (!S.artDate || relDate(r) <= S.artDate))) || (m === 'mat' && (c.mt || []).length >= 2);
    if (S.morph > 0.5 && !isBox) on = false;
    LBL.set(lb, { on, pri, cls: (isBox ? 'co g-' + c.grp : 'chip r-' + c.r) + (isSel('co', c.id) ? ' on' : '') });
  });
  const pm = S.morph > 0.5;
  LANE_L.forEach(l => LBL.set(l, { on: !pm }));
  TIER_L.forEach(l => LBL.set(l, { on: !pm }));
  LBL.items.forEach(it => { if (it.mode === 'band') LBL.set(it, { on: !pm && (m === 'tech' || m === 'overview') }); });
  ModeLabels();
}

/* ---------------- interaction ---------------- */
function tipHtml(h) {
  if (h.kind === 'tech') { const t = TECH[h.id]; return `<b>${esc(t.n)}</b><div class="m">${esc(LANE[t.ln].n)} · ${esc(STAGE_NAME[t.st] || '')}${t.y ? ' · ' + t.y + (t.ap ? ' 前后' : '') : ''}</div>${t.dos ? '<div class="m g">有深度档案</div>' : ''}`; }
  if (h.kind === 'mat') { const m = MAT[h.id]; return `<b>${esc(m.n)}</b><div class="m"><span style="color:${COLORS.st[m.st]}">●</span> ${esc(ST_NAME[m.st])}</div><div class="m">${esc(short(m.stt, 40))}</div>`; }
  if (h.kind === 'co') { const c = CO[h.id]; return `<b>${esc(c.n)}</b><div class="m">${c.kind === 'box' ? esc(GRP_NAME[c.grp] || '') : (c.r === 'cn' ? '国内' : '海外')}${c.city ? ' · ' + esc(c.city) : ''}</div>${(c.mt || []).length ? `<div class="m">供应 ${c.mt.length} 类物料</div>` : ''}`; }
  if (h.kind === 'reg') { const r = REG[h.id]; return `<b>${esc(r.n)}</b><div class="m">${esc(r.full)}</div>`; }
  if (h.kind === 'prod') return `<b>${esc(h.data.n)}</b><div class="m">${esc(h.data.m)}</div>`;
  if (h.kind === 'person') { const p = PEOPLE[h.id]; return `<b>${esc(p.n)}</b><div class="m">${esc(p.t)}</div>`; }
  return '';
}
function onHover(h, ptr) {
  if (!h) { hideTip(); S.hover = null; return; }
  S.hover = h; showTip(tipHtml(h), ptr);
}
function onClick(h) {
  if (!h) { if (S.sel) select(null); return; }
  if (h.kind === 'prod') { select('co', h.data.co); return; }
  select(h.kind, h.id);
}
const HIST = [];
function select(kind, id, opt = {}) {
  if (S.sel && !opt.noHist && !(kind && S.sel.k === kind && S.sel.id === id)) { HIST.push(S.sel); if (HIST.length > 40) HIST.shift(); }
  S.sel = kind ? { k: kind, id } : null;
  if (!REDUCED) { const want = S.sel ? 1 : 0; if (want !== (G.selPulse || 0)) { G.animating += want ? 1 : -1; G.selPulse = want; } }
  computeRelated();
  if (G.ok) { applyHighlight(); buildTrace(); ModeSelect(); }
  renderLedger(opt.section); renderChain();
  hideTip();
  if (kind && opt.fly !== false && G.ok) flyToSel();
  if (!kind && opt.fly !== false && opt.reset) resetView();
  writeHash();
}
function selPos() {
  const s = S.sel; if (!s) return null;
  if (s.k === 'tech') return tpos(TECH[s.id]);
  if (s.k === 'mat') return mpos(MAT[s.id]);
  if (s.k === 'co') return cpos(CO[s.id]);
  if (s.k === 'reg') { const r = REG[s.id]; return V3(r.g[0], Y.co + REG_H, r.g[1]); }
  if (s.k === 'pol') { const r = REG[(POL[s.id] || {}).reg]; return r && r.g ? V3(r.g[0], Y.co + REG_H, r.g[1]) : null; }
  if (s.k === 'person') { const pp = PEOPLE[s.id]; return pp && CO[pp.co] ? cpos(CO[pp.co]) : null; }
  if (s.k === 'drug') { const d = DRUG[s.id]; return d && d.techs[0] ? tpos(TECH[d.techs[0]]) : null; }
  if (s.k === 'art' || s.k === 'frame') { const R = S.rel; const m = R && [...R.mats][0]; return m ? mpos(MAT[m]) : null; }
  return null;
}
function camBasis(yaw, pitch) {
  return { r: V3(Math.cos(yaw), 0, -Math.sin(yaw)), u: V3(-Math.sin(pitch) * Math.sin(yaw), Math.cos(pitch), -Math.sin(pitch) * Math.cos(yaw)) };
}
function relPoints() {
  const s = S.sel, R = S.rel, pts = [], p0 = selPos(); if (p0) pts.push(p0);
  if (!R) return pts;
  if (S.mode === 'policy') {
    R.cos.forEach(id => { const c = CO[id]; if (c && c.g) pts.push(V3(c.g[0], Y.co, c.g[1])); });
    R.regs.forEach(id => { const r = REG[id]; if (r && r.g) pts.push(V3(r.g[0], Y.co + REG_H, r.g[1])); });
    return pts;
  }
  if (s.k === 'co' && !MODE[S.mode].trace) {
    const c = CO[s.id], p = cpos(c, true);
    if (S.mode === 'prod') { const r = c.s * 0.72 + 3.6; pts.push(p.clone().add(V3(r, 0, r)), p.clone().add(V3(-r, 22, -r))); return pts; }
    R.cos.forEach(id => { const o = CO[id]; if (o) pts.push(cpos(o, true)); });
    if (S.mode === 'talent' && DATA.talent.some(f => !CO[f.a] && f.b === s.id)) pts.push(gov());
    return pts;
  }
  R.techs.forEach(id => pts.push(tpos(TECH[id])));
  R.mats.forEach(id => pts.push(mpos(MAT[id])));
  R.cos.forEach(id => { const c = CO[id]; if (c) pts.push(cpos(c, true)); });
  return pts;
}
function fitView(pts, yaw, pitch, minW = 70, minH = 56) {
  const B = camBasis(yaw, pitch), C = V3(0, 0, 0); pts.forEach(p => C.add(p)); C.multiplyScalar(1 / pts.length);
  let r0 = 1e9, r1 = -1e9, u0 = 1e9, u1 = -1e9;
  pts.forEach(p => { const d = p.clone().sub(C), a = d.dot(B.r), b = d.dot(B.u); r0 = Math.min(r0, a); r1 = Math.max(r1, a); u0 = Math.min(u0, b); u1 = Math.max(u1, b); });
  const T = C.clone().add(B.r.clone().multiplyScalar((r0 + r1) / 2)).add(B.u.clone().multiplyScalar((u0 + u1) / 2));
  return { target: [T.x, T.y, T.z], yaw, pitch, dist: clamp(fitDist(Math.max(minW, r1 - r0), Math.max(minH, u1 - u0), 1.22), 90, 760) };
}
function fitExact(pts, yaw, pitch, minW, minH) {
  // start from the analytic estimate, then refine by projecting the points through a scratch camera
  const v = fitView(pts, yaw, pitch, minW, minH); if (!G.ok || pts.length < 2) return v;
  const cam = camera.clone(), T = new THREE.Vector3(...v.target), B = camBasis(yaw, pitch), p = new THREE.Vector3();
  const W = G.w, Hh = G.h, ax0 = -1 + 0.06, ax1 = 1 - 2 * (G.padR || 0) / W - 0.06, ay0 = -1 + 2 * (G.padB || 0) / Hh + 0.08, ay1 = 1 - 2 * (G.padT || 0) / Hh - 0.1;
  const tf = Math.tan(cam.fov * Math.PI / 360);
  for (let it = 0; it < 4; it++) {
    cam.position.set(T.x + v.dist * Math.cos(pitch) * Math.sin(yaw), T.y + v.dist * Math.sin(pitch), T.z + v.dist * Math.cos(pitch) * Math.cos(yaw));
    cam.lookAt(T); cam.updateMatrixWorld(); cam.updateProjectionMatrix();
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    pts.forEach(q => { p.copy(q).project(cam); x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); y0 = Math.min(y0, p.y); y1 = Math.max(y1, p.y); });
    const minNx = minW / (v.dist * tf * cam.aspect), minNy = minH / (v.dist * tf);
    const sx = Math.max(x1 - x0, minNx) / (ax1 - ax0), sy = Math.max(y1 - y0, minNy) / (ay1 - ay0);
    const dx = (x0 + x1) / 2 - (ax0 + ax1) / 2, dy = (y0 + y1) / 2 - (ay0 + ay1) / 2;
    T.add(B.r.clone().multiplyScalar(dx * v.dist * tf * cam.aspect)).add(B.u.clone().multiplyScalar(dy * v.dist * tf));
    v.dist = clamp(v.dist * Math.max(sx, sy), 70, 820);
  }
  v.target = [T.x, T.y, T.z];
  return v;
}
function flyToSel() {
  if (!G.ok) return;
  const p = selPos(); if (!p) return;
  const sph = camSph(), pts = relPoints();
  if (S.mode === 'policy') { flyTo(fitExact(pts, 0, 0.8, 90, 50), 900); return; }
  const rr = Math.hypot(p.x, p.z);
  const spread = pts.length > 2 && pts.some(q => Math.hypot(q.x, q.z) > 60 && Math.abs(Math.atan2(q.x, q.z) - Math.atan2(p.x, p.z)) > 1.2);
  const yaw = rr > 22 && !spread ? Math.atan2(p.x, p.z) : sph.yaw;
  const pitch = spread ? clamp(sph.pitch, 0.6, 0.95) : clamp(sph.pitch, 0.4, 0.9);
  flyTo(fitExact(pts, yaw, pitch, S.mode === 'prod' ? 46 : 64, S.mode === 'prod' ? 40 : 50), 950);
}
const REG_H = 40;
function defaultView(kind) {
  if (S.mode === 'policy') return { target: [6, Y.co + 12, 8], yaw: 0, pitch: 0.78, dist: fitDist(410, 190, 1.0) };
  if (kind === 'top') return { target: [0, Y.co, 0], yaw: 0, pitch: 1.5, dist: fitDist(450, 450, 1.04) };
  if (kind === 'side') return { target: [0, (Y.tech + Y.co) / 2 + 4, 0], yaw: 0, pitch: 0.12, dist: fitDist(470, 140, 1.05) };
  if (MOBILE) return { target: [0, Y.mat - 10, 10], yaw: 0, pitch: 0.95, dist: fitDist(470, 420, 1.0) };
  return { target: [0, (Y.tech + Y.co) / 2 - 12, 18], yaw: 0, pitch: 0.54, dist: fitDist(450, 330, 1.0) };
}
function resetView(kind) { flyTo(defaultView(kind), 900); }
