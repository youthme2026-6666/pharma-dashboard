/* ===== 技术树: one stable tree for the whole field. Height = year, 8 limbs = 8 technology directions,
   leaves = technologies, fruits = a company's drugs, a path through the fruits = the company's technology route. ===== */
const TR = DATA.tree;
const PILLAR_ORDER = ['ai_comp', 'omics_dx', 'pre_model', 'sm_pep', 'ab_conj', 'na_mrna', 'gene_cell', 'cmc_form'];
const NODE = Object.fromEntries(TR.nodes.map(n => [n.id, n]));
const SUBDIR = Object.fromEntries(TR.subdirs.map(s => [s.id, s]));
const PILLAR = Object.fromEntries(TR.pillars.map(p => [p.id, p]));
const DRUG = Object.fromEntries(TR.drugs.map(d => [d.id, d]));
const STAGE = Object.fromEntries(TR.stages.map(s => [s.id, s.n]));
const SIG_SD = { sm: 'sm_sbdd', pep: 'pep_eng', ab: 'ab_opt', adc: 'adc_eng', na: 'na_mech', mrna: 'mrna_eng', gene: 'viral_vec', cell: 'cell_eng', rad: 'rad_eng' };
const MOD_PL = { sm: 'sm_pep', pep: 'sm_pep', ab: 'ab_conj', adc: 'ab_conj', rad: 'ab_conj', na: 'na_mrna', mrna: 'na_mrna', gene: 'gene_cell', cell: 'gene_cell' };
const PH_FRUIT = { approved: 'fruit', filed: 'flower', p3: 'flower', p2: 'bud', p1: 'bud', preclin: 'bud', stopped: 'withered', out: 'given' };
const FRUIT_N = { fruit: '已上市', flower: 'III 期 / 申报', bud: '早中期临床', withered: '已终止', given: '已授出' };
const STAGE_GROUPS = [
  { n: '发现', ids: ['dis', 'tgt', 'hit', 'lead'] }, { n: '临床前', ids: ['pre'] }, { n: '临床', ids: ['ec', 'piv'] },
  { n: '审评', ids: ['reg'] }, { n: '工艺与生产', ids: ['cmc', 'ds', 'dp', 'qa'] }, { n: '流通与使用', ids: ['dist', 'dx', 'acc', 'pt'] },
];
// children index
const KIDS = {}; TR.nodes.forEach(n => n.pre.forEach(p => { (KIDS[p] = KIDS[p] || []).push(n.id); }));
// drugs per tech
const USED_BY = {}; TR.drugs.forEach(d => d.techs.forEach(t => { (USED_BY[t] = USED_BY[t] || []).push(d.id); }));

const yOf = yr => (yr < 1950 ? -(1950 - yr) * 0.26 : yr <= 1990 ? (yr - 1950) * 1.0 : 40 + (yr - 1990) * 3.0);
const Y_NOW = yOf(2026);
const Y_T = yOf(1962);
const rOf = yr => (yr < 1950 ? 6 + (1950 - yr) * 0.22 : 6 + 98 * Math.pow(Math.max(0, yOf(yr) - Y_T) / (Y_NOW - Y_T), 1.05));
const PA = {}; PILLAR_ORDER.forEach((p, i) => { PA[p] = -Math.PI / 2 + i * Math.PI * 2 / 8; });
const SDA = {}, SDI = {};
PILLAR_ORDER.forEach(p => {
  const sds = TR.subdirs.filter(s => s.pl === p).map(s => s.id), k = sds.length, spread = 34 * Math.PI / 180;
  sds.forEach((sd, j) => { SDA[sd] = PA[p] + (k > 1 ? (j / (k - 1) - 0.5) * spread : 0); });
});
TR.subdirs.forEach(s => {
  const ns = TR.nodes.filter(n => n.sd === s.id && !n.fut);
  const ys = ns.map(n => n.y);
  SDI[s.id] = { pl: s.pl, y0: ys.length ? Math.min(...ys) : 2000, y1: ys.length ? Math.max(...ys) : 2000, n: ns.length };
});
const PLI = {}; PILLAR_ORDER.forEach(p => { const ys = TR.nodes.filter(n => n.pl === p && !n.fut).map(n => n.y); PLI[p] = { y0: Math.min(...ys), y1: Math.max(...ys) }; });
function sdAngle(sd, yr) {
  const s = SDI[sd]; const fork = Math.max(1950, s.y0);
  if (yr < 1950) return SDA[sd];
  return PA[s.pl] + (SDA[sd] - PA[s.pl]) * smooth(fork - 2, fork + 9, yr);
}
function branchPt(sd, yr, dr = 0) {
  const a = sdAngle(sd, yr), r = rOf(yr) + dr;
  return new THREE.Vector3(r * Math.cos(a), yOf(yr), r * Math.sin(a));
}
function limbPt(pl, yr) { const r = rOf(yr); return new THREE.Vector3(r * Math.cos(PA[pl]), yOf(yr), r * Math.sin(PA[pl])); }
const nodeSize = n => ({ 1: 3.0, 2: 2.3, 3: 1.8, 4: 1.45 }[n.imp] || 1.6);

/* company footprint data */
function primaryTech(d) {
  const ts = d.techs.map(t => NODE[t]).filter(Boolean);
  return ts.find(n => n.mod === d.mod) || ts.find(n => n.pl === MOD_PL[d.mod]) || ts[0] || null;
}
function drugYear(d) { if (d.y) return { y: d.y, est: false }; if (d.evd) return { y: +d.evd.slice(0, 4) + (+d.evd.slice(5, 7) || 6) / 12, est: true }; return { y: 2026, est: true }; }
function footprint(co) {
  const exact = TR.drugs.filter(d => d.cos.some(c => c[0] === co)).map(d => {
    const role = d.cos.find(c => c[0] === co)[1];
    const pt = primaryTech(d), dy = drugYear(d);
    return { kind: 'drug', id: d.id, d, role, sd: pt ? pt.sd : SIG_SD[d.mod], pl: pt ? pt.pl : MOD_PL[d.mod], year: dy.y, est: dy.est, shape: PH_FRUIT[d.ph] || 'bud' };
  }).filter(f => f.sd);
  const C = DATA.cos[co];
  const exactIds = new Set(exact.map(f => f.id));
  const inf = {};
  (C ? C.pipe.assets : []).forEach(a => {
    if (a.pyr && exactIds.has(a.pyr)) return;
    if (a.pyr && DRUG[a.pyr]) { // linked drug not listed under this company in the tech data
      const d = DRUG[a.pyr]; const pt = primaryTech(d), dy = drugYear(d);
      exact.push({ kind: 'drug', id: d.id, d, role: '管线', sd: pt ? pt.sd : SIG_SD[d.mod], pl: pt ? pt.pl : MOD_PL[d.mod], year: dy.y, est: dy.est, shape: PH_FRUIT[a.ph] || PH_FRUIT[d.ph] || 'bud' });
      exactIds.add(d.id); return;
    }
    if (!SIG_SD[a.mod]) return;
    (inf[a.mod] = inf[a.mod] || []).push(a);
  });
  const infl = Object.entries(inf).map(([mod, as]) => ({ kind: 'inf', id: 'inf:' + mod, mod, assets: as, sd: SIG_SD[mod], pl: MOD_PL[mod], year: 2026.2, shape: 'bud' }));
  exact.sort((a, b) => a.year - b.year);
  return { exact, inf: infl };
}

const TREE = { st: { co: 'az', sel: null, year: 2030, playing: false }, pickables: [], nodeObj: {}, fruitObjs: [], hl: [], hoverId: null };

function taper(geo, path, segs, radial, f) {
  const pos = geo.attributes.position, P = new THREE.Vector3(), V = new THREE.Vector3();
  for (let i = 0; i <= segs; i++) {
    path.getPointAt(i / segs, P);
    const k = f(i / segs);
    for (let j = 0; j <= radial; j++) {
      const idx = i * (radial + 1) + j;
      V.fromBufferAttribute(pos, idx).sub(P).multiplyScalar(k).add(P);
      pos.setXYZ(idx, V.x, V.y, V.z);
    }
  }
  pos.needsUpdate = true; geo.computeVertexNormals();
}
function tubeFrom(points, years, r0, r1, mat) {
  const path = new THREE.CatmullRomCurve3(points, false, 'centripetal');
  const segs = Math.max(8, points.length * 3), radial = 7;
  const geo = new THREE.TubeGeometry(path, segs, 1, radial, false);
  taper(geo, path, segs, radial, u => lerp(r0, r1, u));
  const m = new THREE.Mesh(geo, mat);
  // year → draw range fraction (arc-length)
  const L = [0]; for (let i = 1; i < points.length; i++) L.push(L[i - 1] + points[i].distanceTo(points[i - 1]));
  m.userData.grow = { years, L, total: L[L.length - 1], segs, radial };
  return m;
}
function growTube(m, yr) {
  const g = m.userData.grow; if (!g) return;
  const ys = g.years; let len;
  if (yr <= ys[0]) len = 0; else if (yr >= ys[ys.length - 1]) len = g.total;
  else { let i = 1; while (ys[i] < yr) i++; const k = (yr - ys[i - 1]) / (ys[i] - ys[i - 1]); len = lerp(g.L[i - 1], g.L[i], k); }
  const segs = Math.round(g.segs * (g.total ? len / g.total : 0));
  m.geometry.setDrawRange(0, segs * g.radial * 6);
  m.visible = segs > 0;
}

function buildTreeScene() {
  const S = new THREE.Scene(); TREE.scene = S;
  TREE.labels = new Labels($('#lb-tree'));
  S.background = col(TK['bg-2']);
  S.fog = new THREE.FogExp2(col(TK['bg-2']).getHex(), 0.0009);
  S.add(starfield(1600, 700, 1600));
  S.add(dust(320, 170, -30, 190, 170));
  // soil: a soft glow disc (roots show through)
  const gc = document.createElement('canvas'); gc.width = gc.height = 128;
  const gx = gc.getContext('2d'), gr = gx.createRadialGradient(64, 64, 0, 64, 64, 64);
  gr.addColorStop(0, 'rgba(111,168,255,.30)'); gr.addColorStop(0.5, 'rgba(111,168,255,.09)'); gr.addColorStop(1, 'rgba(111,168,255,0)');
  gx.fillStyle = gr; gx.fillRect(0, 0, 128, 128);
  const ground = new THREE.Mesh(new THREE.CircleGeometry(70, 64), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(gc), transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending }));
  ground.rotation.x = -Math.PI / 2; ground.position.y = -0.2; S.add(ground); TREE.ground = ground;
  TREE.flows = []; TREE.hlFlows = [];
  TREE.secLines = [];
  // coloured rim on the crown edge: one arc per direction; it rises with the year slider
  TREE.rims = {};
  buildRims(2026);
  // year rings
  TREE.rings = [];
  [1970, 1990, 2000, 2010, 2020, 2026].forEach(yr => {
    const pts = []; const r = rOf(yr) + 3;
    for (let i = 0; i <= 120; i++) { const a = i / 120 * Math.PI * 2; pts.push(new THREE.Vector3(r * Math.cos(a), yOf(yr), r * Math.sin(a))); }
    const g = new THREE.BufferGeometry().setFromPoints(pts);
    const now = yr === 2026;
    const m = now ? new THREE.LineDashedMaterial({ color: col(TK.gold), dashSize: 2.2, gapSize: 1.8, transparent: true, opacity: 0.75 }) : lineMat('#2c4262', { transparent: true, opacity: 0.75 });
    const l = new THREE.Line(g, m); if (now) l.computeLineDistances();
    l.userData = { yr, r }; S.add(l); TREE.rings.push(l);
    TREE.labels.add({ pos: () => ringLabelPos(yr, r), html: now ? '2026 现在' : String(yr), cls: 'year' + (now ? ' now' : ''), anchor: 'r', dx: -6, pri: 7, group: 'year', yr });
  });
  // bark material
  TREE.barkMat = basicMat(TK.bark, { opacity: 0.3, blending: THREE.AdditiveBlending });
  // trunk
  const trunkPts = [new THREE.Vector3(0, -8, 0), new THREE.Vector3(0, 6, 0), new THREE.Vector3(0, 20, 0), new THREE.Vector3(0, 30, 0)];
  const trunk = tubeFrom(trunkPts, [1900, 1956, 1970, 1980], 6.2, 3.4, TREE.barkMat); S.add(trunk); TREE.trunk = trunk;
  // limbs
  TREE.limbs = {};
  PILLAR_ORDER.forEach(p => {
    const y0 = Math.max(1951, PLI[p].y0), y1 = 2026;
    const pts = [new THREE.Vector3(0, Math.max(-2, yOf(y0) - 10), 0)], yrs = [y0 - 4];
    for (let yr = y0; yr <= y1; yr += 2) { pts.push(limbPt(p, yr)); yrs.push(yr); }
    const m = tubeFrom(pts, yrs, 1.5, 0.45, basicMat(mixHex(TK.bark, TK['p-' + p], 0.35), { opacity: 0.34, blending: THREE.AdditiveBlending })); m.userData.pl = p; m.userData.op = 0.34; S.add(m); TREE.limbs[p] = m;
  });
  // subdir branches
  TREE.branches = {};
  TR.subdirs.forEach(s => {
    const I = SDI[s.id]; if (!I.n) return;
    const y0 = Math.max(1951, I.y0), y1 = I.y1 >= 2015 ? 2026 : I.y1 + 1.5;
    const pts = [], yrs = [];
    for (let yr = Math.max(1951, y0 - 3); yr <= y1; yr += 1.5) { pts.push(branchPt(s.id, yr)); yrs.push(yr); }
    if (pts.length < 2) { pts.push(branchPt(s.id, y1 + 1)); yrs.push(y1 + 1); }
    const mat = basicMat(TK['p-' + s.pl], { opacity: 0.5, blending: THREE.AdditiveBlending });
    const m = tubeFrom(pts, yrs, 0.75, 0.26, mat); m.userData.pl = s.pl; m.userData.sd = s.id; m.userData.op = 0.5;
    S.add(m); TREE.branches[s.id] = m;
  });
  // roots (techs before 1950)
  TREE.roots = [];
  TR.nodes.filter(n => n.y < 1950).forEach(n => {
    const end = branchPt(n.sd, n.y);
    const mid = new THREE.Vector3(end.x * 0.45, end.y * 0.4 - 3, end.z * 0.45);
    const curve = new THREE.QuadraticBezierCurve3(new THREE.Vector3(0, -4, 0), mid, end);
    const m = new THREE.Mesh(new THREE.TubeGeometry(curve, 16, 1.0, 5, false), TREE.barkMat);
    S.add(m); TREE.roots.push(m);
  });
  // nodes with relaxation
  const P0 = {};
  TR.nodes.forEach(n => { P0[n.id] = branchPt(n.sd, n.y, n.fut ? 6 : 0); });
  const P = {}; TR.nodes.forEach(n => { P[n.id] = P0[n.id].clone(); });
  const ids = TR.nodes.map(n => n.id);
  for (let it = 0; it < 60; it++) {
    for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++) {
      const a = P[ids[i]], b = P[ids[j]];
      const dmin = nodeSize(NODE[ids[i]]) + nodeSize(NODE[ids[j]]) + 2.2;
      const dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z, d = Math.sqrt(dx * dx + dy * dy + dz * dz) || 0.01;
      if (d < dmin) { const k = (dmin - d) / d * 0.5; a.x -= dx * k; a.y -= dy * k * 0.6; a.z -= dz * k; b.x += dx * k; b.y += dy * k * 0.6; b.z += dz * k; }
    }
    ids.forEach(id => { const o = P0[id], p = P[id]; const v = p.clone().sub(o); const L = v.length(); if (L > 10) { v.multiplyScalar(10 / L); p.copy(o).add(v); } });
  }
  TREE.P = P;
  const sph = new THREE.SphereGeometry(1, 14, 10), ico = new THREE.IcosahedronGeometry(1, 0), hit = new THREE.SphereGeometry(1, 8, 6), hitMat = new THREE.MeshBasicMaterial({ visible: false });
  TR.nodes.forEach(n => {
    const c = TK['p-' + n.pl];
    const m = n.fut
      ? new THREE.Mesh(ico, new THREE.MeshBasicMaterial({ color: col(c), wireframe: true, transparent: true, opacity: 0.95, blending: THREE.AdditiveBlending }))
      : new THREE.Mesh(sph, new THREE.MeshBasicMaterial({ color: col(c), transparent: true, opacity: 0.95 }));
    const s = nodeSize(n);
    m.scale.setScalar(s * (n.fut ? 1.2 : 0.62)); m.position.copy(P[n.id]);
    const glow = glowSprite(c, n.fut ? 3.4 : 6.2, n.fut ? 0.35 : 0.5); m.add(glow);
    const pk = new THREE.Mesh(hit, hitMat); pk.scale.setScalar(Math.max(2.6, s * 1.5)); pk.position.copy(P[n.id]);
    pk.userData = { kind: 'node', id: n.id, s };
    S.add(m, pk); TREE.pickables.push(pk);
    const sg = new THREE.BufferGeometry().setFromPoints([branchPt(n.sd, n.y), P[n.id]]);
    const stem = new THREE.Line(sg, lineMat(c, { transparent: true, opacity: 0.22, depthWrite: false }));
    S.add(stem);
    const o = { n, m, glow, pk, stem, base: s * (n.fut ? 1.2 : 0.62), deflt: n.imp <= 2 || n.fut };
    o.label = TREE.labels.add({ pos: P[n.id].clone().add(new THREE.Vector3(0, s + 1.2, 0)), html: esc(n.n), cls: 'node' + (n.imp === 1 ? ' big' : ''), cvar: c, anchor: 'b', pri: n.imp === 1 ? 5 : n.fut ? 4.5 : 3, group: 'node', on: o.deflt });
    TREE.nodeObj[n.id] = o;
  });
  // prerequisite links (faint web)
  const lp = [], lc = [];
  TR.nodes.forEach(n => n.pre.forEach(p => { if (P[p]) { lp.push(P[p].x, P[p].y, P[p].z, P[n.id].x, P[n.id].y, P[n.id].z); } }));
  const lg = new THREE.BufferGeometry(); lg.setAttribute('position', new THREE.Float32BufferAttribute(lp, 3));
  TREE.web = new THREE.LineSegments(lg, lineMat('#7f9cc4', { transparent: true, opacity: 0.08, depthWrite: false, blending: THREE.AdditiveBlending }));
  S.add(TREE.web);
  // pillar labels
  TREE.plLabels = {};
  PILLAR_ORDER.forEach(p => {
    const a = PA[p];
    TREE.plLabels[p] = TREE.labels.add({ pos: () => { const yr = rimYear(), r = rOf(yr) + 24; return new THREE.Vector3(r * Math.cos(a), yOf(yr) + 3, r * Math.sin(a)); }, html: pillarHtml(p, Math.min(TREE.st.year, 2026)), cls: 'pillar', cvar: TK['p-' + p], anchor: 'c', pri: 40, group: 'pl', onClick: () => treeSelect({ k: 'pillar', id: p }), onEnter: () => treeRefHover('tp:' + p), onLeave: () => treeRefHover(null) });
  });
  TREE.labels.add({ pos: new THREE.Vector3(0, -30, 0), html: '树根 · 1950 年前的奠基技术', cls: 'year', anchor: 't', pri: 2, group: 'root' });
  TREE.fruitGroup = new THREE.Group(); S.add(TREE.fruitGroup);
  TREE.hlGroup = new THREE.Group(); S.add(TREE.hlGroup);
  onTheme(applyTreeTheme); applyTreeTheme();
  controls.addEventListener('start', () => { stopTour(); TREE.userCam = true; });
  setFootprint(TREE.st.co, false);
  applyYear(TREE.st.year);
}
function rimYear() { return Math.min(Math.max(TREE.st.year, 1972), 2026); }
function buildRims(yr) {
  Object.values(TREE.rims || {}).forEach(m => { TREE.scene.remove(m); m.geometry.dispose(); m.material.dispose(); });
  TREE.rims = {};
  PILLAR_ORDER.forEach(p => {
    const R = rOf(yr) + 6, Y = yOf(yr), pts = [];
    for (let i = 0; i <= 24; i++) { const a = PA[p] - Math.PI / 8 + 0.04 + (Math.PI / 4 - 0.08) * i / 24; pts.push(new THREE.Vector3(R * Math.cos(a), Y, R * Math.sin(a))); }
    const rim = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 24, 0.9, 5, false), new THREE.MeshBasicMaterial({ color: col(TK['p-' + p]), transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending }));
    rim.userData.pl = p; TREE.scene.add(rim); TREE.rims[p] = rim;
  });
  TREE.rimY = yr;
}
function pillarStat(p, yr) {
  const ns = TR.nodes.filter(n => n.pl === p && !n.fut && n.y <= yr);
  return { latest: ns.length ? Math.max(...ns.map(n => n.y)) : null, recent: ns.filter(n => n.y > yr - 10).length, n: ns.length };
}
function pillarHtml(p, yr) { const st = pillarStat(p, Math.floor(yr)); return '<b>' + esc(PILLAR[p].n) + '</b>' + `<small>${st.latest ? '最新 ' + st.latest + ' · ' : '尚未出现 · '}近十年 ${st.recent} 项</small>`; }
function mixHex(a, b, t) { const A = col(a), B = col(b); return '#' + A.lerp(B, t).getHexString(); }
function ringLabelPos(yr, r) {
  if (!camera) return null;
  const a = Math.atan2(camera.position.z - controls.target.z, camera.position.x - controls.target.x) + 0.95;
  return new THREE.Vector3(r * Math.cos(a), yOf(yr), r * Math.sin(a));
}
function applyTreeTheme() { if (TREE.scene) { restyleFruits(); refreshTreeHL(); } }

/* ---------- footprint (fruits + route) ---------- */
function fruitMesh(shape) {
  const g = new THREE.Group();
  const add = (geo, role, op = 0.95) => { const m = new THREE.Mesh(geo, basicMat(TK[role], { opacity: op, depthWrite: true })); m.userData.role = role; g.add(m); return m; };
  if (shape === 'fruit') { add(new THREE.SphereGeometry(1.6, 18, 12), 'gold-2'); g.add(glowSprite(TK.gold, 9, 0.55)); }
  else if (shape === 'flower') { add(new THREE.TorusGeometry(1.4, 0.38, 8, 22), 'gold-2'); add(new THREE.SphereGeometry(0.6, 10, 8), 'new'); g.add(glowSprite(TK.gold, 7.5, 0.45)); }
  else if (shape === 'bud') { add(new THREE.ConeGeometry(0.9, 2.5, 10), 'gold-2'); g.add(glowSprite(TK.gold, 6, 0.4)); }
  else if (shape === 'withered') add(new THREE.SphereGeometry(0.9, 10, 8), 'ink-3', 0.7);
  else add(new THREE.TorusGeometry(1.25, 0.22, 6, 18), 'ink-2', 0.8);
  return g;
}
function restyleFruits() {
  TREE.fruitObjs.forEach(f => f.g.traverse(c => { if (c.isMesh && c.userData.role) c.material.color.set(TK[c.userData.role]); }));
}
function clearFootprint() {
  TREE.labels.remove(it => it.group === 'fruit');
  TREE.pickables = TREE.pickables.filter(m => m.userData.kind !== 'fruit');
  disposeTree(TREE.fruitGroup); TREE.scene.remove(TREE.fruitGroup);
  TREE.fruitGroup = new THREE.Group(); TREE.scene.add(TREE.fruitGroup);
  TREE.fruitObjs = []; TREE.route = null; TREE.routeHalo = null; TREE.used = null;
  TREE.flows.forEach(f => { TREE.scene.remove(f.g); f.sprites.forEach(sp => sp.material.dispose()); }); TREE.flows = [];
}
function setFootprint(co, fly = true) {
  if (TREE.scene) clearFootprint();
  TREE.st.co = co;
  if (!co) { TREE.fp = null; TREE.used = null; if (TREE.scene) { refreshTreeHL(); applyYear(TREE.st.year); } renderLedger(); renderCrumbs(); renderTools(); return; }
  const fp = footprint(co); TREE.fp = fp;
  const used = new Set();
  fp.exact.forEach(f => f.d.techs.forEach(t => used.add(t)));
  TREE.used = used;
  if (!TREE.scene) { renderLedger(); renderCrumbs(); return; }
  const slot = {};
  const all = [...fp.exact, ...fp.inf];
  all.forEach(f => {
    const key = f.sd + '|' + Math.round(f.year * 2);
    const k = slot[key] = (slot[key] || 0) + 1;
    const p = branchPt(f.sd, Math.min(f.year, 2026.4), 7 + (k - 1) * 3.2);
    p.y -= 2.4 + (k - 1) * 0.6;
    const g = fruitMesh(f.shape);
    g.position.copy(p);
    if (f.kind === 'inf') { g.scale.setScalar(0.75); g.children.forEach(c => { c.material.transparent = true; c.material.opacity = 0.55; }); }
    const hitM = new THREE.Mesh(new THREE.SphereGeometry(2.6, 8, 6), new THREE.MeshBasicMaterial({ visible: false }));
    hitM.userData = { kind: 'fruit', fid: f.id }; g.add(hitM); TREE.pickables.push(hitM);
    TREE.fruitGroup.add(g);
    // hang thread to branch
    const tg = new THREE.BufferGeometry().setFromPoints([p.clone().add(new THREE.Vector3(0, 1.6, 0)), branchPt(f.sd, Math.min(f.year, 2026.4))]);
    const thr = new THREE.Line(tg, lineMat(TK.gold, { transparent: true, opacity: 0.45, depthWrite: false })); TREE.fruitGroup.add(thr);
    const label = f.kind === 'inf' ? `${esc(TR.mods[f.mod] || f.mod)} ×${f.assets.length}` : esc(f.d.n);
    f.label = TREE.labels.add({ pos: p.clone().add(new THREE.Vector3(0, -2.4, 0)), html: label, cls: 'fruit' + (f.kind === 'inf' ? ' inf' : ''), anchor: 't', pri: f.kind === 'inf' ? 8 : 9, group: 'fruit' });
    TREE.fruitObjs.push({ f, g, p, thr });
  });
  // route: a vine that climbs the canopy through the dated fruits, then the newest buds
  const seqObjs = [...fp.exact.filter(f => !f.est).map(f => TREE.fruitObjs.find(o => o.f === f)), ...TREE.fruitObjs.filter(o => o.f.est || o.f.kind === 'inf').sort((a, b) => a.p.y - b.p.y)];
  if (seqObjs.length > 1) {
    const pts = [], yrs = [], N = 18;
    for (let i = 1; i < seqObjs.length; i++) {
      const A = seqObjs[i - 1], B = seqObjs[i];
      vinePts(A.p, B.p, N).forEach((q, j) => { if (i > 1 && j === 0) return; pts.push(q); yrs.push(lerp(Math.min(A.f.year, 2026.4), Math.min(B.f.year, 2026.4), j / N)); });
    }
    const path = new THREE.CatmullRomCurve3(pts, false, 'centripetal');
    const segs = pts.length * 2;
    TREE.route = new THREE.Mesh(new THREE.TubeGeometry(path, segs, 0.3, 6, false), basicMat(TK['gold-2'], { opacity: 0.9 }));
    TREE.routeHalo = new THREE.Mesh(new THREE.TubeGeometry(path, segs, 1.3, 8, false), basicMat(TK.gold, { opacity: 0.08, blending: THREE.AdditiveBlending }));
    TREE.routePath = path;
    const L = [0]; for (let i = 1; i < pts.length; i++) L.push(L[i - 1] + pts[i].distanceTo(pts[i - 1]));
    TREE.route.userData.grow = { years: yrs, L, total: L[L.length - 1], segs, radial: 6 };
    TREE.routeHalo.userData.grow = { years: yrs, L, total: L[L.length - 1], segs, radial: 8 };
    TREE.fruitGroup.add(TREE.route, TREE.routeHalo);
    const fl = makeFlow(path, clamp(Math.round(L[L.length - 1] / 18), 10, 40), TK['gold-2'], 3.6, 0.035, 0.9);
    TREE.scene.add(fl.g); TREE.flows.push(fl); TREE.routeFlow = fl;
  }
  refreshTreeHL(); applyYear(TREE.st.year);
  if (fly) treeView('free');
  renderLedger(); renderCrumbs(); renderTools();
}

function vinePts(a, b, n) {
  const ra = Math.hypot(a.x, a.z), rb = Math.hypot(b.x, b.z);
  const ta = Math.atan2(a.z, a.x); let d = Math.atan2(b.z, b.x) - ta;
  while (d > Math.PI) d -= 2 * Math.PI; while (d < -Math.PI) d += 2 * Math.PI;
  const out = [];
  for (let i = 0; i <= n; i++) { const t = i / n, th = ta + d * t, r = lerp(ra, rb, t) + Math.sin(Math.PI * t) * (4 + Math.abs(d) * 4); out.push(new THREE.Vector3(r * Math.cos(th), lerp(a.y, b.y, t), r * Math.sin(th))); }
  return out;
}
/* ---------- highlight logic ---------- */
function lineage(id, depthUp = 12, depthDown = 3) {
  const up = new Set(), down = new Set();
  const q = [[id, 0]];
  while (q.length) { const [x, d] = q.shift(); (NODE[x] ? NODE[x].pre : []).forEach(p => { if (!up.has(p) && d < depthUp) { up.add(p); q.push([p, d + 1]); } }); }
  const q2 = [[id, 0]];
  while (q2.length) { const [x, d] = q2.shift(); (KIDS[x] || []).forEach(k => { if (!down.has(k) && d < depthDown) { down.add(k); q2.push([k, d + 1]); } }); }
  return { up, down };
}
function clearHL() {
  TREE.hl.forEach(m => { TREE.hlGroup.remove(m); m.geometry.dispose(); m.material.dispose(); }); TREE.hl = [];
  (TREE.hlFlows || []).forEach(f => { TREE.hlGroup.remove(f.g); f.sprites.forEach(sp => sp.material.dispose()); }); TREE.hlFlows = [];
}
function hlLink(a, b, color, r = 0.28, delay = 0) {
  const A = TREE.P[a], B = TREE.P[b]; if (!A || !B) return;
  const curve = new THREE.LineCurve3(A, B);
  const m = new THREE.Mesh(new THREE.TubeGeometry(curve, 2, r, 5, false), new THREE.MeshBasicMaterial({ color: col(color), transparent: true, opacity: delay ? 0 : 0.95, depthWrite: false, blending: THREE.AdditiveBlending }));
  m.userData.delay = delay; TREE.hlGroup.add(m); TREE.hl.push(m);
  if (TREE.hlFlows.length < 60) { const f = makeFlow(curve, 2, color, 3.2, 0.32 + Math.random() * 0.1, 0.9); TREE.hlGroup.add(f.g); TREE.hlFlows.push(f); }
}
function depthMap(id, key) { const dep = { [id]: 0 }, q = [id]; while (q.length) { const x = q.shift(); (key === 'up' ? (NODE[x] ? NODE[x].pre : []) : (KIDS[x] || [])).forEach(p => { if (dep[p] == null) { dep[p] = dep[x] + 1; q.push(p); } }); } return dep; }
function hlThread(p, id, color) {
  const B = TREE.P[id]; if (!B) return;
  const curve = new THREE.LineCurve3(p, B);
  const m = new THREE.Mesh(new THREE.TubeGeometry(curve, 2, 0.3, 5, false), new THREE.MeshBasicMaterial({ color: col(color), transparent: true, opacity: 0.9, depthWrite: false, blending: THREE.AdditiveBlending }));
  if (TREE.hlFlows.length < 60) { const f = makeFlow(new THREE.LineCurve3(B, p), 2, color, 3.2, 0.35, 0.9); TREE.hlGroup.add(f.g); TREE.hlFlows.push(f); }
  TREE.hlGroup.add(m); TREE.hl.push(m);
}
function refreshTreeHL() {
  if (!TREE.scene) return;
  clearHL();
  const st = TREE.st, sel = st.sel;
  let focus = null, label = new Set();
  if (sel && sel.k === 'node') {
    const L = lineage(sel.id), du = depthMap(sel.id, 'up'), dd = depthMap(sel.id, 'down');
    focus = new Set([sel.id, ...L.up, ...L.down]);
    TR.nodes.forEach(n => n.pre.forEach(p => {
      if ((L.up.has(p) || p === sel.id) && (L.up.has(n.id) || n.id === sel.id)) hlLink(p, n.id, TK['gold-2'], 0.55, 60 + (du[n.id] || 0) * 150);
      else if ((p === sel.id || L.down.has(p)) && L.down.has(n.id)) hlLink(p, n.id, TK.cool, 0.45, 60 + (dd[p] || 0) * 150);
    }));
    focus.forEach(x => label.add(x));
    const total = 400 + 150 * Math.max(...Object.values(du), ...Object.values(dd), 1);
    cancelAnim(TREE.hlA);
    TREE.hlA = anim(total, k => { const t = k * total; TREE.hl.forEach(m => { const d = m.userData.delay || 0; if (d) m.material.opacity = clamp((t - d) / 240, 0, 1) * 0.95; }); });
  } else if (sel && sel.k === 'fruit') {
    const fo = TREE.fruitObjs.find(o => o.f.id === sel.id);
    if (fo) {
      const techs = fo.f.kind === 'inf' ? TR.nodes.filter(n => n.sd === fo.f.sd && n.mod !== 'uni').map(n => n.id) : fo.f.d.techs;
      focus = new Set(techs);
      techs.forEach(t => { hlThread(fo.p, t, TK['gold-2']); label.add(t); });
      techs.forEach(t => { const L = lineage(t, 2, 0); L.up.forEach(u => { focus.add(u); hlLink(u, t, TK.gold, 0.26); }); });
    }
  } else if (sel && sel.k === 'pillar') {
    focus = new Set(TR.nodes.filter(n => n.pl === sel.id).map(n => n.id));
  }
  const used = TREE.used;
  Object.values(TREE.nodeObj).forEach(o => {
    const id = o.n.id;
    let op = 1, sc = o.base, glow = false;
    if (focus) { if (!focus.has(id)) op = 0.16; else glow = true; }
    else if (used) { if (!used.has(id)) op = 0.28; else { glow = true; sc = o.base * 1.25; } }
    if (sel && sel.k === 'node' && sel.id === id) sc = o.base * 1.6;
    if (TREE.hoverId === id) sc = o.base * 1.5;
    o.m.material.opacity = op < 1 ? op * 0.8 : 0.95; o.cur = sc; o.m.scale.setScalar(o.cur);
    o.glow.material.opacity = glow ? 0.95 : op < 1 ? op * 0.25 : (o.n.fut ? 0.35 : 0.5);
    o.stem.material.opacity = op * 0.22;
    const isSel = sel && sel.k === 'node' && sel.id === id;
    let want;
    if (focus) want = label.has(id) || (o.n.imp === 1 && focus.has(id));
    else if (used) want = used.has(id) && o.n.imp <= 3 || o.deflt && o.n.imp === 1;
    else want = o.deflt;
    if (TREE.hoverId === id) want = true;
    o.wantLabel = want;
    TREE.labels.set(o.label, { on: want && nodeYearOK(id), cls: 'node' + (o.n.imp === 1 ? ' big' : '') + (isSel || label.has(id) || TREE.hoverId === id ? ' on' : ''), pri: isSel ? 30 : TREE.hoverId === id ? 28 : label.has(id) ? 14 : (used && used.has(id)) ? 7 : (o.n.imp === 1 ? 5 : o.n.fut ? 4.5 : 3) });
  });
  TREE.web.material.opacity = focus ? 0.03 : (used ? 0.05 : 0.08);
  if (TREE.route) { const d = sel ? (sel.k === 'fruit' ? 0.45 : 0.12) : 1; TREE.route.material.opacity = 0.9 * d; TREE.routeHalo.material.opacity = 0.08 * d; if (TREE.routeFlow) TREE.routeFlow.op = 0.9 * d; }
  const keepSd = new Set(), keepPl = new Set();
  if (focus) focus.forEach(id => { if (NODE[id]) { keepSd.add(NODE[id].sd); keepPl.add(NODE[id].pl); } });
  Object.values(TREE.branches).forEach(m => { const dim = sel && (sel.k === 'pillar' ? m.userData.pl !== sel.id : focus ? !keepSd.has(m.userData.sd) : false); m.material.opacity = m.userData.op * (dim ? 0.18 : 1); });
  Object.values(TREE.limbs).forEach(m => { const dim = sel && (sel.k === 'pillar' ? m.userData.pl !== sel.id : focus ? !keepPl.has(m.userData.pl) : false); m.material.opacity = m.userData.op * (dim ? 0.22 : 1); });
  invalidate();
}
function applyYear(yr) {
  TREE.st.year = yr;
  const show = id => NODE[id].y <= yr + 0.01 || (yr >= 2026.5 && NODE[id].fut);
  Object.values(TREE.nodeObj).forEach(o => { const v = o.n.fut ? yr >= 2026.5 : o.n.y <= yr + 0.01; o.m.visible = v; o.pk.visible = v; o.stem.visible = v; o.label.on = !!o.wantLabel && v; });
  Object.values(TREE.branches).forEach(m => growTube(m, yr));
  Object.values(TREE.limbs).forEach(m => growTube(m, yr));
  // web: rebuild index of visible links
  const lp = [];
  TR.nodes.forEach(n => n.pre.forEach(p => { if (TREE.P[p] && show(p) && show(n.id)) { const A = TREE.P[p], B = TREE.P[n.id]; lp.push(A.x, A.y, A.z, B.x, B.y, B.z); } }));
  TREE.web.geometry.setAttribute('position', new THREE.Float32BufferAttribute(lp, 3)); TREE.web.geometry.computeBoundingSphere();
  TREE.rings.forEach(l => { l.visible = l.userData.yr <= Math.max(yr, 1970); });
  TREE.labels.items.forEach(it => { if (it.group === 'year') it.on = it.yr <= Math.max(yr, 1970); });
  TREE.fruitObjs.forEach(o => { const v = o.f.year <= yr + 0.01 || (o.f.kind === 'inf' && yr >= 2026); o.g.visible = v; o.thr.visible = v; if (o.f.label) o.f.label.on = v; });
  if (TREE.route) { growTube(TREE.route, yr); growTube(TREE.routeHalo, yr); if (TREE.routeFlow) TREE.routeFlow.g.visible = yr >= 2026; }
  const ry = rimYear();
  if (TREE.rims && Math.abs(ry - (TREE.rimY || 0)) > 0.3) buildRims(ry);
  const iy = Math.floor(Math.min(yr, 2026));
  if (TREE.plLabels && iy !== TREE.plYear) { TREE.plYear = iy; Object.entries(TREE.plLabels).forEach(([p, it]) => TREE.labels.set(it, { html: pillarHtml(p, iy) })); }
  invalidate();
}
function nodeYearOK(id) { const n = NODE[id]; return n.fut ? TREE.st.year >= 2026.5 : n.y <= TREE.st.year + 0.01; }

/* ---------- views, selection ---------- */
function treeCam(kind) {
  const W = 2 * (rOf(2026) + 30), H = Y_NOW + 48;
  if (kind === 'side') return { target: [0, 60, 0], yaw: 0.35, pitch: 0.1, dist: fitDist(W, H + 16) };
  if (kind === 'top') return { target: [0, 40, 0], yaw: 0, pitch: 1.52, dist: fitDist(W + 90, W + 90) };
  const p = 0.52; return { target: [0, 70, 0], yaw: 0.62, pitch: p, dist: fitDist(W, H * Math.cos(p) + W * Math.sin(p) * 0.85) };
}
function treeView(kind) {
  TREE.view = kind;
  if (!G.ok) return;
  flyTo(treeCam(kind));
  renderTools();
}
function fitYearView() {
  if (!G.ok || TREE.st.playing) return;
  const yr = Math.min(TREE.st.year, 2026), base = treeCam(TREE.view === 'top' ? 'top' : 'free');
  const k = clamp((rOf(yr) + 46) / (rOf(2026) + 46), 0.42, 1);
  flyTo({ target: [0, clamp(yOf(yr) * 0.5, 8, base.target[1]), 0], dist: base.dist * k }, 700);
}
function treeSelect(sel, fly = true) {
  TREE.st.sel = sel;
  refreshTreeHL();
  if (!G.ok || !TREE.P || !fly) { renderLedger(); renderCrumbs(); return; }
  if (sel && sel.k === 'node') { const p = TREE.P[sel.id]; const s = camSph(); flyTo({ target: [p.x * 0.6, p.y, p.z * 0.6], dist: Math.min(s.d, 300) }); }
  else if (sel && sel.k === 'fruit') { const fo = TREE.fruitObjs.find(o => o.f.id === sel.id); if (fo) { const s = camSph(); flyTo({ target: [fo.p.x * 0.5, fo.p.y, fo.p.z * 0.5], dist: Math.min(s.d, 300) }); } }
  else if (sel && sel.k === 'pillar') { const a = PA[sel.id]; flyTo({ target: [Math.cos(a) * 40, 80, Math.sin(a) * 40], yaw: Math.atan2(Math.cos(a), Math.sin(a)), pitch: 0.32, dist: 330 }); }
  renderLedger(); renderCrumbs();
}
function treeRefHover(ref) {
  TREE.hoverId = null;
  if (ref && ref.startsWith('tn:')) TREE.hoverId = ref.slice(3);
  refreshTreeHL();
  if (ref && ref.startsWith('tf:')) { const fo = TREE.fruitObjs.find(o => o.f.id === ref.slice(3)); if (fo) fo.g.scale.setScalar(fo.f.kind === 'inf' ? 1.1 : 1.4); }
  else TREE.fruitObjs.forEach(o => o.g.scale.setScalar(o.f.kind === 'inf' ? 0.75 : 1));
  if (ref && ref.startsWith('tp:')) { const p = ref.slice(3); Object.values(TREE.nodeObj).forEach(o => { if (o.n.pl !== p) o.m.material.opacity = Math.min(o.m.material.opacity, 0.2); }); }
  invalidate();
}
function stopTour() { if (!TREE.touring) return; TREE.touring = false; clearTimeout(TREE.tourT); renderTools(); }
function tourPath() {
  if (TREE.touring) { stopTour(); return; }
  if (!G.ok || !TREE.fruitObjs.length) return;
  const seq = TREE.fruitObjs.filter(o => o.f.kind === 'drug').sort((a, b) => a.f.year - b.f.year);
  if (!seq.length) return;
  if (TREE.st.year < 2026.5) { applyYear(2030); syncYearUI(); }
  TREE.touring = true; renderTools();
  let i = 0;
  const step = () => {
    if (!TREE.touring) return;
    if (i >= seq.length) { TREE.touring = false; renderTools(); treeSelect(null, false); treeView('free'); return; }
    const o = seq[i++], a = Math.atan2(o.p.z, o.p.x);
    flyTo({ target: [o.p.x * 0.8, o.p.y + 6, o.p.z * 0.8], yaw: Math.atan2(Math.cos(a), Math.sin(a)) + 0.25, pitch: 0.3, dist: 170 }, 1500, () => {
      if (!TREE.touring) return;
      treeSelect({ k: 'fruit', id: o.f.id }, false);
      TREE.tourT = setTimeout(step, 2000);
    });
  };
  step();
}
let playA = null;
function playGrowth() {
  const st = TREE.st;
  if (st.playing) { st.playing = false; cancelAnim(playA); controls.autoRotate = false; renderTools(); return; }
  stopTour(); if (st.sel) treeSelect(null, false);
  st.playing = true; controls.autoRotate = !REDUCED; controls.autoRotateSpeed = 0.7;
  const from = st.year >= 2029.5 ? 1950 : Math.max(1950, st.year < 2026 ? st.year : 1950), to = 2030;
  renderTools();
  TREE.userCam = false;
  playA = anim((to - from) * 160, k => {
    applyYear(lerp(from, to, k)); syncYearUI();
    if (!TREE.userCam && G.ok) {
      const yr = Math.min(TREE.st.year, 2026), base = treeCam('free');
      const want = base.dist * clamp((rOf(yr) + 46) / (rOf(2026) + 46), 0.42, 1);
      const s = camSph(); controls.target.y = lerp(controls.target.y, clamp(yOf(yr) * 0.5, 8, 70), 0.08);
      placeCam(controls.target, s.yaw, s.pitch, lerp(s.d, want, 0.08));
    }
  }, () => { st.playing = false; controls.autoRotate = false; applyYear(2030); syncYearUI(); renderTools(); renderLedger(); });
}
let bigT = 0;
function syncYearUI() {
  const r = $('#yr'), b = $('#yrv'), yr = TREE.st.year, txt = yr >= 2026.5 ? '2026+' : String(Math.floor(yr));
  if (r) r.value = yr; if (b) b.textContent = txt;
  const by = $('#bigyear');
  if (by && G.modeId === 'tree') { by.textContent = txt; by.hidden = false; by.style.opacity = 1; clearTimeout(bigT); bigT = setTimeout(() => { if (!TREE.st.playing) { by.style.opacity = 0; setTimeout(() => { if (!TREE.st.playing) by.hidden = true; }, 500); } }, 1400); }
}

const TreeMode = {
  get scene() { return TREE.scene; }, get labels() { return TREE.labels; }, get pickables() { return TREE.pickables; },
  hover(h, ptr) {
    let html = null, id = null, ref = null;
    if (h && h.data.kind === 'node') {
      const n = NODE[h.data.id]; id = n.id; ref = 'tn:' + n.id;
      html = `<span class="m">${n.fut ? '未来趋势 · ' : ''}${n.ax ? '约 ' : ''}${n.y} 年 · ${esc(PILLAR[n.pl].n)}</span><br><b>${esc(n.n)}</b><br><span class="m">${esc(STAGE[n.st] || '')} · ${esc(n.kind)}${USED_BY[n.id] ? ' · ' + USED_BY[n.id].length + ' 个药物用到' : ''}</span>`;
    } else if (h && h.data.kind === 'fruit') {
      const fo = TREE.fruitObjs.find(o => o.f.id === h.data.fid); ref = 'tf:' + h.data.fid;
      if (fo) { const f = fo.f; html = f.kind === 'inf' ? `<b>${esc(TR.mods[f.mod])} 管线 ×${f.assets.length}</b><br><span class="m">按药物形态推断挂在这根枝上</span>` : `<b>${esc(f.d.n)}</b> <span class="m">${esc(f.d.en)}</span><br><span class="m">${f.est ? '最近动态 ' + esc(f.d.evd || '') : Math.floor(f.year) + ' 年'} · ${esc(FRUIT_N[f.shape])} · ${esc(f.role)}</span>`; }
    }
    if (id !== TREE.hoverId) { TREE.hoverId = id; refreshTreeHL(); hoverLinks(id); }
    echoLedger(ref);
    if (html) showTip(html, ptr); else hideTip();
  },
  click(h) {
    if (!h) { if (TREE.st.sel) treeSelect(null); return; }
    if (h.data.kind === 'node') treeSelect({ k: 'node', id: h.data.id });
    else if (h.data.kind === 'fruit') treeSelect({ k: 'fruit', id: h.data.fid });
    hideTip();
  },
  back() { if (TREE.st.sel) treeSelect(null); else if (TREE.st.co) setFootprint(null); },
  refHover: treeRefHover,
  tick(t) {
    if (REDUCED || !TREE.scene) return false;
    if (t - (TREE.lastTick || 0) < 40) return false;
    TREE.lastTick = t;
    const yr = TREE.st.year;
    Object.values(TREE.nodeObj).forEach((o, i) => {
      if (o.n.fut) { o.m.rotation.y = t / 2400 + i; o.m.rotation.x = t / 3100; }
      else if (o.n.y >= 2021 && o.n.y <= yr) o.m.scale.setScalar((o.cur || o.base) * (1 + 0.22 * Math.sin(t / 420 + i)));
    });
    tickFlows(TREE.flows, t); tickFlows(TREE.hlFlows || [], t);
    return true;
  },
};
function hoverLinks(id) {
  if (TREE.hovG) { TREE.scene.remove(TREE.hovG); disposeTree(TREE.hovG); TREE.hovG = null; }
  if (!id || !TREE.P[id]) { invalidate(); return; }
  const g = new THREE.Group(), P = TREE.P[id];
  const add = (q, c) => { if (!TREE.P[q] || !nodeYearOK(q)) return; const geo = new THREE.BufferGeometry().setFromPoints([TREE.P[q], P]); g.add(new THREE.Line(geo, lineMat(c, { transparent: true, opacity: 0.95, depthWrite: false, blending: THREE.AdditiveBlending }))); };
  NODE[id].pre.forEach(q => add(q, TK['gold-2']));
  (KIDS[id] || []).forEach(q => add(q, TK.cool));
  TREE.scene.add(g); TREE.hovG = g; invalidate();
}
