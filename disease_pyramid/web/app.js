'use strict';
/* ===== app：疾病金字塔的场景、选中追踪、面板。
   只读 build 生成的 PYR 数据，不含任何针对具体疾病、药物的特例代码：内容要改就改 data/，这里不用动。 ===== */
const PYR = JSON.parse(document.getElementById('PYR').textContent);
const TX = PYR.tax, LY = PYR.layers, CFG = PYR.cfg;
const KINDS = ['d', 'x', 's', 'g', 'r', 't'];
const KN = { d: '疾病', x: '疾病目录', s: '分型', g: '靶点', r: '药物', t: '技术节点', j: '研发路线', c: '公司' };
const by = (arr, k = 'id') => new Map(arr.map((x, i) => [x[k], i]));
const IDX = { d: by(PYR.d), x: by(PYR.x), s: by(PYR.s, 'key'), g: by(PYR.g), r: by(PYR.r), t: by(PYR.t), j: by(PYR.j), u: by(PYR.u), c: by(PYR.c) };
const tx = (name) => Object.fromEntries((TX[name] || []).map(x => [x.id, x]));
const STG = TX.stages, STI = by(STG), MOD = tx('mods'), DOM = tx('domains'), GAP = tx('gaps'), AREA = tx('areas'), PHASE = tx('phases'), TCLS = tx('tclasses');
const AREAI = by(TX.areas);
const AREAC = ['#ff7a8a', '#ffd34d', '#ff9a5c', '#a985ff', '#ff62c4', '#47e3ec', '#6fe0a8', '#9fb3c8'];
const DOMC = { tech: '#7fd4ff', method: '#c3a6ff', policy: '#ffd27a', industry: '#ff9d7a', science: '#e9e3ff' };
const PHC = { preclin: '#8aa0b8', p1: '#7fc8ff', p2: '#5aa9ff', p3: '#a985ff', filed: '#ffd27a', approved: '#6fe0a8', out: '#ffb347', stopped: '#ff6b8a' };
const PH_ORD = ['approved', 'filed', 'p3', 'p2', 'p1', 'preclin', 'out', 'stopped'];
const GROUPC = { dis: '#e9d2ff', rd: '#6fa8ff', reg: '#f4f1e6', sup: '#f0b45a' };
const TGC = Object.fromEntries((TX.tclasses || []).map((c, i) => [c.id, new THREE.Color().setHSL((i * 0.61) % 1, 0.6, 0.7).getStyle()]));
const LAYER_OF_STAGE = {}; LY.forEach((l, li) => (l.stages || []).forEach((s, k) => { LAYER_OF_STAGE[s] = { li, k, n: l.stages.length }; }));
const stNum = si => (si === 0 ? '↺' : String(si).padStart(2, '0'));
const short = (s, n) => { s = String(s || ''); return s.length > n ? s.slice(0, n - 1) + '…' : s; };
const uniq = a => [...new Set(a)];

/* ---------- 关系（全部从数据字段推出，规则见 docs/LINK_RULES.md） ---------- */
const D = PYR.d, X = PYR.x, SB = PYR.s, TG = PYR.g, DR = PYR.r, ND = PYR.t, JR = PYR.j, ST = PYR.u, CO = PYR.c;
D.forEach(d => { d.sb = []; d.dr = []; d.ti = (d.techs || []).map(t => IDX.t.get(t)).filter(i => i != null); d.ji = (d.journeys || []).map(j => IDX.j.get(j)).filter(i => i != null); });
X.forEach(x => { x.dr = []; });
SB.forEach((s, b) => { s.di = IDX.d.get(s.dis); s.tg = (s.targets || []).map(t => IDX.g.get(t)).filter(i => i != null); s.ti = (s.techs || []).map(t => IDX.t.get(t)).filter(i => i != null); s.dr = []; if (s.di != null) D[s.di].sb.push(b); });
TG.forEach(t => { t.sb = []; t.dr = []; });
SB.forEach((s, b) => s.tg.forEach(g => TG[g].sb.push(b)));
ND.forEach(n => { n.pi = (n.pre || []).map(p => IDX.t.get(p)).filter(i => i != null); n.ci = []; n.dz = []; n.sbs = []; n.drugs = []; n.syn = []; n.si = STI.get(n.stage); n.li = (LAYER_OF_STAGE[n.stage] || {}).li; });
ND.forEach((n, i) => n.pi.forEach(p => ND[p].ci.push(i)));
D.forEach((d, di) => d.ti.forEach(t => ND[t].dz.push(di)));
SB.forEach((s, b) => s.ti.forEach(t => ND[t].sbs.push(b)));
(PYR.y || []).forEach(y => { const a = IDX.t.get(y.a), b = IDX.t.get(y.b); if (a != null && b != null) { ND[a].syn.push([b, y.label]); ND[b].syn.push([a, y.label]); } });
DR.forEach((r, q) => {
  r.tg = (r.targets || []).map(t => IDX.g.get(t)).filter(i => i != null);
  r.ti = (r.techs || []).map(t => IDX.t.get(t)).filter(i => i != null);
  r.ind = (r.inds || []).map(x => ({ d: IDX.d.has(x.dis) ? IDX.d.get(x.dis) : -1, x: IDX.x.has(x.dis) ? IDX.x.get(x.dis) : -1, s: x.sub && IDX.s.has(x.sub) ? IDX.s.get(x.sub) : -1, year: x.year, text: x.text }));
  { const seen = new Set(); r.indU = r.ind.filter(x => { const k = x.s >= 0 ? 's' + x.s : x.d >= 0 ? 'd' + x.d : x.x >= 0 ? 'x' + x.x : ''; if (!k || seen.has(k)) return false; seen.add(k); return true; }); }
  r.co = (r.cos || []).map(x => ({ c: IDX.c.get(x.c), role: x.role })).filter(x => x.c != null);
  r.ind.forEach(x => { if (x.d >= 0 && !D[x.d].dr.includes(q)) D[x.d].dr.push(q); if (x.x >= 0 && !X[x.x].dr.includes(q)) X[x.x].dr.push(q); if (x.s >= 0 && !SB[x.s].dr.includes(q)) SB[x.s].dr.push(q); });
  r.tg.forEach(g => TG[g].dr.push(q));
  r.ti.forEach(t => { if (!ND[t].drugs.includes(q)) ND[t].drugs.push(q); });
});
JR.forEach(j => { j.st = (j.steps || []).map(s => ({ k: s.k === 'g' ? 'g' : 't', i: s.k === 'g' ? IDX.g.get(s.id) : IDX.t.get(s.id), cap: s.cap })).filter(s => s.i != null); });
const GRP_OF = {}; (PYR.grp || []).forEach(g => g.members.forEach(m => { GRP_OF[m] = g; }));
const PARKED = new Set(PYR.parked || []);
/* 适应证（PYR.ix）：药物 × 疾病（分型）× 治疗线 × 地区。只按字段归到药物、疾病、分型上，规则见 docs/LINK_RULES.md L25–L29 */
const IXS = PYR.ix || [], SETG = tx('settings'), SETO = by(TX.settings || []), RS = tx('regstatus'), CONF = tx('conf');
const IXREG = (TX.regions || []).filter(g => IXS.some(x => x[g.id]));
const RSC = { approved: '#41d98a', accel: '#41d98a', filed: '#ffcc4d', p3: '#9483ff', crl: '#ff8a5b', failed: '#ff5470', withdrawn: '#8b98a8', none: '#3a4656' };
/* 已批准与加速 / 附条件批准同一个绿色，加速用斜纹区分；颜色只表达“走到哪一步”，失败、撤回一眼可辨 */
const stBg = st => (st === 'accel' ? 'repeating-linear-gradient(135deg,#41d98a 0 2px,rgba(65,217,138,.28) 2px 4px)' : (RSC[st] || '#93a3b4'));
const STK = ['approved', 'accel', 'filed', 'p3', 'crl', 'failed', 'withdrawn'];
const rank = st => (RS[st] || {}).rank || 0;
const RK_OK = Math.max(0, ...(TX.regstatus || []).map(s => s.rank || 0)) - 1;  // 最高两档（已批准、加速 / 附条件批准）算“已获批”
[DR, D, X, SB].forEach(arr => arr.forEach(o => { o.ixs = []; })); DR.forEach(r => { r.pixs = []; });
IXS.forEach((x, n) => {
  x.q = IDX.r.has(x.drug) ? IDX.r.get(x.drug) : -1; x.d = IDX.d.has(x.dis) ? IDX.d.get(x.dis) : -1; x.xi = IDX.x.has(x.dis) ? IDX.x.get(x.dis) : -1;
  x.b = x.sub && IDX.s.has(x.sub) ? IDX.s.get(x.sub) : -1; x.pq = (x.partners || []).map(p => IDX.r.get(p)).filter(i => i != null);
  x.best = IXREG.map(g => (x[g.id] || {}).status).filter(Boolean).sort((a, b) => rank(b) - rank(a))[0] || null; x.rk = rank(x.best);
  x.so = SETO.has(x.setting) ? SETO.get(x.setting) : 99;
  if (x.q < 0) return;
  DR[x.q].ixs.push(n); if (x.d >= 0) D[x.d].ixs.push(n); if (x.xi >= 0) X[x.xi].ixs.push(n); if (x.b >= 0) SB[x.b].ixs.push(n);
  x.pq.forEach(p => { if (p !== x.q && !DR[p].pixs.includes(n)) DR[p].pixs.push(n); });
});
/* 一个药物涉及的疾病（深度疾病与目录都算，分型归到所属疾病），面板顶部的计数用它 */
const disKey = (d, xi) => (d >= 0 ? 'd' + d : xi >= 0 ? 'x' + xi : null);
DR.forEach(r => { r.disN = uniq([...r.ind.map(x => disKey(x.s >= 0 ? (SB[x.s].di ?? -1) : x.d, x.x)), ...r.ixs.map(n => disKey(IXS[n].d, IXS[n].xi))].filter(Boolean)).length; });
/* 每个“药物 × 疾病”的最高状态与最早年份：三维扇出线按它着色、按年份出现 */
const ixYear = x => Math.min(...IXREG.map(g => { const v = x[g.id]; return v && v.date && rank(v.status) >= 4 ? +String(v.date).slice(0, 4) : 9999; }));
function drugDis(q, d, xi, b) {
  let best = null, yr = 9999, any = false;
  DR[q].ixs.forEach(n => { const y = IXS[n]; if (b >= 0 ? y.b !== b : d >= 0 ? y.d !== d : y.xi !== xi) return; any = true; if (y.rk > rank(best)) best = y.best; yr = Math.min(yr, ixYear(y)); });
  return { any, best, yr: yr === 9999 ? null : yr };
}
/* 公司、权益交易（PYR.dl）、临床试验结果（PYR.tr）：全部按字段归到药物、公司、疾病上，规则见 docs/LINK_RULES.md L30–L38 */
const DL = PYR.dl || [], TRL = PYR.tr || [];
const DTYPE = tx('dealtypes'), TERR = tx('territories'), RIGHT = tx('rightkinds'), DSTAT = tx('dealstatus'), TSTAT = tx('trialstatus'), TPH = tx('trialphase'), CREG = tx('regions'), CROLE = tx('roletypes');
const epKey = v => String(v || '').toUpperCase();
const EPI = Object.fromEntries((TX.endpoints || []).map(e => [epKey(e.id), e]));
CO.forEach(c => { c.dr = []; c.role = {}; c.dl = []; c.tr = []; });
DR.forEach(r => { r.dl = []; r.tr = []; });
DR.forEach((r, q) => r.co.forEach(x => { const c = CO[x.c]; if (!c.dr.includes(q)) c.dr.push(q); c.role[q] = x.role; }));
DL.forEach((d, n) => {
  d.q = IDX.r.has(d.drug) ? IDX.r.get(d.drug) : -1; d.a = IDX.c.has(d.licensor) ? IDX.c.get(d.licensor) : -1; d.b = IDX.c.has(d.licensee) ? IDX.c.get(d.licensee) : -1;
  if (d.q >= 0) DR[d.q].dl.push(n);
  [d.a, d.b].forEach(c => { if (c < 0) return; CO[c].dl.push(n); if (d.q >= 0 && !CO[c].dr.includes(d.q)) { CO[c].dr.push(d.q); CO[c].role[d.q] = c === d.a ? '出让方' : '受让方'; } });
});
TRL.forEach((t, n) => {
  t.q = IDX.r.has(t.drug) ? IDX.r.get(t.drug) : -1; t.d = IDX.d.has(t.dis) ? IDX.d.get(t.dis) : -1; t.xi = IDX.x.has(t.dis) ? IDX.x.get(t.dis) : -1;
  t.b = t.sub && IDX.s.has(t.sub) ? IDX.s.get(t.sub) : -1; t.pq = (t.partners || []).map(p => IDX.r.get(p)).filter(i => i != null);
  t.grp = [t.dis, t.sub || '', t.setting].join('|'); t.eps = t.endpoints || [];
  if (t.q >= 0) DR[t.q].tr.push(n);
  t.pq.forEach(p => { if (!DR[p].tr.includes(n)) DR[p].tr.push(n); });
});
const TGRP = {}; TRL.forEach((t, n) => { (TGRP[t.grp] = TGRP[t.grp] || []).push(n); });
CO.forEach(c => { c.tr = uniq(c.dr.flatMap(q => DR[q].tr)); });
/* 公司管线（PYR.pp 条目、PYR.pc 每期变化）：公司 × 资产 × 适应证 × 阶段，来自公司自己的披露；规则见 docs/LINK_RULES.md L44–L48。
   对到金字塔药物的条目（drug 字段）让三维里多亮出这家公司的这些药物；对不上的只在面板和公司管线页里显示。 */
const PP = PYR.pp || [], PCH = PYR.pc || [], PA = new Map((PYR.pa || []).map(a => [a.id, a]));
const PP_PH = ['preclin', 'p1', 'p2', 'p3', 'filed', 'approved'];
const EVN = { approval: '获批', filing: '递交上市申请', 'readout+': '读出达标', 'readout-': '读出未达标', start: '启动试验', stop: '终止', other: '其他进展' };
const EVC = { approval: PHC.approved, filing: PHC.filed, 'readout+': '#6fe0a8', 'readout-': '#ff6b8a', start: PHC.p2, stop: '#ff6b8a', other: '#9fb3c8' };
const CHN = { new: '新进入管线', up: '阶段推进', down: '阶段退回', unlisted: '未再列出', stopped: '终止', removed: '移出管线', back: '重新出现', event: '研发事件' };
const CHC = { new: '#6fe0a8', up: '#7fc8ff', down: '#ffb347', unlisted: '#9fb3c8', stopped: '#ff6b8a', removed: '#ff6b8a', back: '#c3a6ff' };
const STN = { unlisted: '未再列出', stopped: '已终止' };
CO.forEach(c => { c.pp = []; c.pc = []; c.pdr = []; });
PP.forEach((p, n) => {
  p.c = IDX.c.get(p.co); p.q = IDX.r.has(p.drug) ? IDX.r.get(p.drug) : -1; p.on = !p.status || p.status === 'active' || p.status === 'approved'; p.ak = p.aid || String(p.id).split('.')[1] || p.asset;
  p.pi = PP_PH.indexOf(p.phase);
  if (p.c == null) return;
  CO[p.c].pp.push(n); if (p.q >= 0 && p.on && !CO[p.c].pdr.includes(p.q)) CO[p.c].pdr.push(p.q);
});
PCH.forEach((x, n) => { const c = IDX.c.get(x.co); if (c != null) CO[c].pc.push(n); });
/* 同一资产各期写法不同（“Tirzepatide”“Tirzepatide (Mounjaro, Zepbound)”）：显示时统一用最短的写法 */
const PPN = new Map(); PP.forEach(p => { const k = p.co + '|' + p.ak, v = PPN.get(k), a = PA.get(p.aid); if (a) PPN.set(k, a.name); else if (!v || p.asset.length < v.length) PPN.set(k, p.asset); });
const coDrugs = c => uniq([...CO[c].dr, ...CO[c].pdr]);
/* 药物归到哪个治疗领域：按它的适应证所在疾病的领域，取出现最多的那个 */
const areaOfDis = (d, xi, b) => (b >= 0 && SB[b].di != null ? D[SB[b].di].area : d >= 0 ? D[d].area : xi >= 0 ? X[xi].area : null);
DR.forEach(r => { const n = {}; [...r.ind.map(x => areaOfDis(x.d, x.x, x.s)), ...r.ixs.map(k => areaOfDis(IXS[k].d, IXS[k].xi, IXS[k].b))].filter(Boolean).forEach(a => { n[a] = (n[a] || 0) + 1; }); r.area = Object.keys(n).sort((a, b) => n[b] - n[a])[0] || null; });
const CHECKS = ['现状与缺口', '缺口数字有出处', '分型与靶点', '药物层', '技术链 ≥ 5 项', '药物路线'];
const checksOf = d => [!!(d.status && d.gapText), !!(d.src && d.src.length), d.sb.length > 0, d.dr.length > 0, d.ti.length >= 5, d.ji.length > 0];
const STUDY = id => (IDX.u.has(id) ? ST[IDX.u.get(id)] : null);
const POS = { d: D.map(o => VP(o.p)), x: X.map(o => VP(o.p)), s: SB.map(o => VP(o.p)), g: TG.map(o => VP(o.p)), r: DR.map(o => VP(o.p)), t: ND.map(o => VP(o.p || [0, 0, 0])) };

/* ---------- 状态 ---------- */
const S = { sel: null, solo: true, cp: null, year: 2026, lens: 'mod', allLabels: false, journey: null, hist: [], legendUser: null, tab: {}, ixReg: 'all', mx: {}, bg: 'lite', railTab: 'gap' };
try { const v = JSON.parse(localStorage.getItem('pyr.view') || '{}'); ['tab', 'ixReg', 'bg', 'railTab'].forEach(k => { if (v[k] != null) S[k] = v[k]; }); } catch (e) { }
const saveView = () => { try { localStorage.setItem('pyr.view', JSON.stringify({ tab: S.tab, ixReg: S.ixReg, bg: S.bg, railTab: S.railTab })); } catch (e) { } };
const techOn = i => (ND[i].year || 0) <= S.year;
const L = {};

/* ---------- 场景 ---------- */
function curveBetween(a, b) {
  if (Math.abs(a.y - b.y) < 5) { const lift = 6 + a.distanceTo(b) * 0.14; return [a, V3(a.x, a.y + lift, a.z), V3(b.x, b.y + lift, b.z), b]; }
  const my = (a.y + b.y) / 2; return [a, V3(a.x, my, a.z), V3(b.x, my, b.z), b];
}
function buildFrame() {
  const segs = [];
  LY.forEach((l, li) => {
    const W = l.halfWidth, y = l.y, grp = l.stages ? (STG[STI.get(l.stages[0])] || {}).group : 'dis', c = GROUPC[grp] || '#9fb3c8';
    const C = [[-W, -W], [W, -W], [W, W], [-W, W]];
    for (let k = 0; k < 4; k++) { const [x1, z1] = C[k], [x2, z2] = C[(k + 1) % 4]; segs.push({ p: [x1, y, z1, x2, y, z2], c, k: 0.42 }); }
    if (l.stages && l.stages.length > 1) for (let k = 1; k < l.stages.length; k++) { const z = -W + 2 * W * k / l.stages.length; segs.push({ p: [-W, y, z, W, y, z], c, k: 0.1 }); }
    if (li < LY.length - 1) { const n = LY[li + 1], W2 = n.halfWidth; C.forEach(([x, z]) => segs.push({ p: [x, y, z, x * W2 / W, n.y, z * W2 / W], c: '#8fb3d9', k: 0.12 })); }
    const m = new THREE.Mesh(new THREE.PlaneGeometry(2 * W, 2 * W), new THREE.MeshBasicMaterial({ color: new THREE.Color(c), transparent: true, opacity: li < 4 ? 0.028 : 0.022, depthWrite: false, side: THREE.DoubleSide }));
    m.rotation.x = -Math.PI / 2; m.position.y = y - 0.2; m.renderOrder = 0; scene.add(m);
  });
  L.frame = lineSegs(segs, { order: 1 }); scene.add(L.frame);
}
const SIZE = { d: 6.4, x: 3.0, s: 3.6, g: 2.9, r: 2.3 };
const nodeSize = n => [0, 4.8, 3.8, 3.0, 2.4][Math.min(4, Math.max(1, n.imp || 3))];
function baseColor(k, o) {
  if (k === 'd') return (GAP[o.gap] || {}).color || '#e9d2ff';
  if (k === 'x') return AREAC[AREAI.get(o.area) || 0];
  if (k === 's') { const d = D[o.di]; return new THREE.Color((GAP[d && d.gap] || {}).color || '#e9d2ff').lerp(new THREE.Color('#ffffff'), 0.35).getStyle(); }
  if (k === 'g') return TGC[o.cls] || '#e9d2ff';
  if (k === 'r') return (MOD[o.mod] || {}).color || '#c9d4e0';
  if (S.lens === 'dom') return DOMC[o.dom] || '#9fb3c8';
  if (S.lens === 'heat') { const h = Math.min(1, Math.sqrt(((o.cp || {}).n1 || 0) / 120)); return new THREE.Color('#2e4466').lerp(new THREE.Color('#ffd98a'), h).getStyle(); }
  return (MOD[o.mod] || {}).color || '#c9d4e0';
}
function buildPoints() {
  const mk = (k, arr, shape, size) => {
    const items = arr.map((o, i) => ({ k, i, o, x: POS[k][i].x, y: POS[k][i].y, z: POS[k][i].z, color: baseColor(k, o), size: size(o, i), alpha: 1, shape: shape(o, i) }));
    L[k] = new PointLayer(items, { order: 4 }); scene.add(L[k].obj);
    arr.forEach((o, i) => PICK.push({ pos: POS[k][i], r: size(o, i) * 0.45, kind: k, i, on: () => L[k].alpha[i] > 0.02, w: k === 'd' ? 0.25 : 0 }));
  };
  mk('d', D, () => 0, () => SIZE.d);
  mk('x', X, () => 0, () => SIZE.x);
  mk('s', SB, () => 1, () => SIZE.s);
  mk('g', TG, () => 2, () => SIZE.g);
  mk('r', DR, (o) => (PARKED.has(o.id) ? 4 : 0), () => SIZE.r);
  mk('t', ND, (o) => (o.research ? 2 : 0), (o) => nodeSize(o));
}
function edgeSegs(dim) {
  const segs = [];
  PYR.E.forEach(e => {
    const [ty, ak, ai, bk, bi, yr] = e;
    if (yr && yr > S.year) return;
    if (S.bg === 'lite' && ty === 'E5') return;
    if (ak === 't' && !techOn(ai)) return;
    if (bk === 't' && !techOn(bi)) return;
    const a = POS[ak][ai], b = POS[bk][bi];
    let c = '#7f93b0', k = 0.16;
    if (ty === 'E1') { c = (GAP[D[ai].gap] || {}).color; k = 0.42; }
    else if (ty === 'E2') { c = '#e9d2ff'; k = 0.24; }
    else if (ty === 'E3') { c = (MOD[DR[bi].mod] || {}).color; k = 0.36 / Math.pow(Math.max(1, TG[ai].dr.length), 0.5); }
    else if (ty === 'E4') { c = (MOD[DR[bi].mod] || {}).color; k = ak === 'x' ? (S.bg === 'lite' ? 0.07 : 0.12) : 0.18; }
    else if (ty === 'E5') { c = (MOD[DR[ai].mod] || {}).color; k = 0.08; }
    else if (ty === 'E6') { c = '#7fa3c8'; k = 0.13; }
    curveSegs(curveBetween(a, b), ty === 'E6' && Math.abs(a.y - b.y) < 5 ? 8 : 6, c, k * dim, segs);
  });
  return segs;
}
function buildEdges() { dispose(L.edges); L.edges = lineSegs(edgeSegs(1), { order: 2 }); L.edges.material.opacity = S.sel || S.journey ? 0.28 : 1; scene.add(L.edges); }
function buildLabels() {
  LBL = new Labels($('#labels'));
  L.lbl = { layer: [], stage: [], d: [], x: [], s: [], g: [], r: [], t: [], misc: [], area: [] };
  LY.forEach((l, li) => {
    L.lbl.layer.push(LBL.add({ pos: V3(-l.halfWidth - 4, l.y, l.halfWidth), html: `${l.stages ? `<small>${l.stages.map(s => stNum(STI.get(s))).join(' ')}</small>` : '<small>实体层</small>'}<b>${esc(l.name)}</b>`, cls: 'layer', anchor: 'r', pri: 9, always: true }));
    (l.stages || []).forEach((s, k) => {
      const z = -l.halfWidth + 2 * l.halfWidth * (k + 0.5) / l.stages.length, si = STI.get(s);
      L.lbl.stage.push(LBL.add({ pos: V3(l.halfWidth + 3, l.y, z), html: `<small>${stNum(si)}</small>${esc(STG[si].name)}`, cls: 'stage', anchor: 'l', pri: 7, onClick: () => showStage(si) }));
    });
  });
  // 顶层的领域、技术层的形态分区
  TX.areas.forEach((a, i) => { const W = LY[0].halfWidth, x = -W + 2 * W * (i + 0.5) / TX.areas.length; L.lbl.misc.push(LBL.add({ pos: V3(x, LY[0].y - 4, W + 14), html: esc(a.name), cls: 'area', cvar: AREAC[i], pri: 1, anchor: 'c' })); L.lbl.area.push(L.lbl.misc[L.lbl.misc.length - 1]); });
  Object.entries(PYR.sectors).forEach(([m, [f0, f1]]) => { const l = LY[4], W = l.halfWidth; L.lbl.misc.push(LBL.add({ pos: V3(-W + 2 * W * (f0 + f1) / 2, l.y + 2, W + 5), html: esc((MOD[m] || {}).name || m), cls: 'sector', cvar: (MOD[m] || {}).color, pri: 2, anchor: 'c' })); });
  const lab = (k, arr, name, cls) => arr.forEach((o, i) => { L.lbl[k].push(LBL.add({ pos: POS[k][i].clone().add(V3(0, 2.8, 0)), html: esc(short(name(o), 14)), cls, cvar: baseColor(k, o), pri: k === 'd' ? 6 : 3, on: false, onClick: () => select(k, i) })); });
  lab('d', D, o => o.name, 'nd big'); lab('x', X, o => o.name, 'nd'); lab('s', SB, o => o.name, 'nd'); lab('g', TG, o => o.sym || o.name, 'nd'); lab('r', DR, o => o.name, 'nd'); lab('t', ND, o => o.name, 'nd');
  L.gapLbl = LBL.add({ pos: V3(0, 0, 0), html: '', cls: 'gapmark', anchor: 'l', pri: 12, always: true, clamp: true, on: false });
}

/* ---------- 选中：关系集合与追踪线 ---------- */
function chainTechs(T, start, ids, color, w) {
  const valid = ids.filter(techOn);
  const byLayer = new Map();
  valid.forEach(t => { const li = ND[t].li; if (li == null) return; if (!byLayer.has(li)) byLayer.set(li, []); byLayer.get(li).push(t); });
  let prev = [start];
  [4, 5, 6, 7, 8].forEach(li => {
    const cur = (byLayer.get(li) || []).slice().sort((a, b) => Number(!!ND[b].research) - Number(!!ND[a].research)).slice(0, CFG.trace.perLayer);
    if (!cur.length) return;
    const pts = cur.map(t => POS.t[t]);
    pts.forEach((p, k) => T.c.push([prev[k % prev.length], p, color, w]));
    cur.forEach(t => T.rel.t.add(t));
    prev = pts;
  });
  valid.forEach(t => T.rel.t.add(t));
}
const phaseRank = r => { const i = PH_ORD.indexOf(r.phase); return i < 0 ? 9 : i; };
function repDrugs(list) { return list.slice().sort((a, b) => Number(!!DR[b].research) - Number(!!DR[a].research) || phaseRank(DR[a]) - phaseRank(DR[b]) || (DR[a].year || 9999) - (DR[b].year || 9999)).slice(0, CFG.trace.representativeDrugs); }
function trace(sel) {
  const T = { rel: { d: new Set(), x: new Set(), s: new Set(), g: new Set(), r: new Set(), t: new Set(), c: new Set() }, c: [], gap: null };
  const add = (k, i) => T.rel[k].add(i);
  const line = (a, b, color, w = 0.9) => T.c.push([a, b, color, w]);
  const modc = q => (MOD[DR[q].mod] || {}).color;
  const gapc = di => (GAP[D[di].gap] || {}).color;
  const drugDown = (q, from, w) => {
    const r = DR[q]; add('r', q);
    if (r.tg.length) r.tg.forEach(g => { add('g', g); line(POS.g[g], POS.r[q], modc(q), w); });
    else if (from) line(from, POS.r[q], modc(q), w);
    chainTechs(T, POS.r[q], r.ti, modc(q), w * 0.75);
  };
  const { k, i } = sel;
  add(k, i);
  if (k === 'd') {
    const d = D[i];
    d.sb.forEach(b => { add('s', b); line(POS.d[i], POS.s[b], gapc(i), 1); SB[b].tg.forEach(g => { add('g', g); line(POS.s[b], POS.g[g], '#e9d2ff', 0.8); }); });
    const reps = repDrugs(d.dr);
    reps.forEach(q => drugDown(q, POS.d[i], 0.85));
    d.dr.forEach(q => add('r', q));
    chainTechs(T, reps.length ? POS.r[reps[0]] : POS.d[i], d.ti, gapc(i), 1.1);
    const gs = LAYER_OF_STAGE[d.gapStage];
    if (gs) { const l = LY[gs.li]; T.gap = { pos: V3(l.halfWidth, l.y, -l.halfWidth + 2 * l.halfWidth * (gs.k + 0.5) / gs.n), color: gapc(i), text: `${(GAP[d.gap] || {}).name}`, stage: d.gapStage }; }
  } else if (k === 'x') {
    X[i].dr.forEach(q => { add('r', q); line(POS.x[i], POS.r[q], modc(q), 0.7); });
    repDrugs(X[i].dr).forEach(q => chainTechs(T, POS.r[q], DR[q].ti, modc(q), 0.6));
  } else if (k === 's') {
    const s = SB[i];
    if (s.di != null) { add('d', s.di); line(POS.d[s.di], POS.s[i], gapc(s.di), 1); }
    s.tg.forEach(g => { add('g', g); line(POS.s[i], POS.g[g], '#e9d2ff', 0.9); });
    s.dr.forEach(q => drugDown(q, POS.s[i], 0.8));
    chainTechs(T, POS.s[i], s.ti, s.di != null ? gapc(s.di) : '#e9d2ff', 0.9);
  } else if (k === 'g') {
    const t = TG[i];
    t.sb.forEach(b => { add('s', b); const s = SB[b]; if (s.di != null) { add('d', s.di); line(POS.d[s.di], POS.s[b], gapc(s.di), 0.9); } line(POS.s[b], POS.g[i], '#e9d2ff', 1); });
    t.dr.forEach(q => { add('r', q); line(POS.g[i], POS.r[q], modc(q), 0.9); chainTechs(T, POS.r[q], DR[q].ti, modc(q), 0.6); });
  } else if (k === 'r') {
    const r = DR[i];
    /* 有适应证记录时，连到疾病 / 分型的线按该处最高状态着色（同面板图例），并且只在该适应证首次获批（或申报）那一年之后出现；
       只有 III 期或失败、没有日期的，只在“2026+”显示。没有适应证记录的旧连线按药物年份 */
    const show = info => (info.any ? (info.yr ? info.yr <= S.year : S.year >= 2026) : true);
    const wOf = info => (info.best && rank(info.best) <= 1 ? 0.45 : 0.9);
    r.tg.forEach(g => { add('g', g); line(POS.g[g], POS.r[i], '#e9d2ff', 1); });
    const to = r.tg.length ? r.tg.map(g => POS.g[g]) : [POS.r[i]];
    r.indU.forEach(x => {
      if (x.s >= 0) {
        const s = SB[x.s], info = drugDis(i, -1, -1, x.s); if (!show(info)) return;
        const sc = info.best ? RSC[info.best] : '#e9d2ff';
        add('s', x.s); if (s.di != null) { add('d', s.di); line(POS.d[s.di], POS.s[x.s], gapc(s.di), 0.9); }
        to.forEach(p => line(POS.s[x.s], p, sc, wOf(info)));
      } else if (x.d >= 0) {
        const info = drugDis(i, x.d, -1, -1); if (!show(info)) return;
        add('d', x.d); to.forEach(p => line(POS.d[x.d], p, info.best ? RSC[info.best] : gapc(x.d), wOf(info)));
      } else if (x.x >= 0) {
        const info = drugDis(i, -1, x.x, -1); if (!show(info)) return;
        add('x', x.x); to.forEach(p => line(POS.x[x.x], p, info.best ? RSC[info.best] : modc(i), wOf(info) * 0.8));
      }
    });
    chainTechs(T, POS.r[i], r.ti, modc(i), 1);
  } else if (k === 'c') {
    /* 公司：亮出它的全部药物，药物 → 靶点 → 疾病 / 分型，代表药物再往下追到技术 */
    coDrugs(i).forEach(q => {
      const r = DR[q]; add('r', q);
      r.tg.forEach(g => { add('g', g); line(POS.g[g], POS.r[q], modc(q), 0.75); });
      const to = r.tg.length ? r.tg.map(g => POS.g[g]) : [POS.r[q]];
      r.indU.forEach(x => {
        if (x.s >= 0) { add('s', x.s); if (SB[x.s].di != null) add('d', SB[x.s].di); to.forEach(p => line(POS.s[x.s], p, modc(q), 0.6)); }
        else if (x.d >= 0) { add('d', x.d); to.forEach(p => line(POS.d[x.d], p, modc(q), 0.6)); }
        else if (x.x >= 0) { add('x', x.x); to.forEach(p => line(POS.x[x.x], p, modc(q), 0.45)); }
      });
    });
    repDrugs(coDrugs(i)).forEach(q => chainTechs(T, POS.r[q], DR[q].ti, modc(q), 0.6));
  } else if (k === 't') {
    const n = ND[i];
    n.pi.filter(techOn).forEach(p => { add('t', p); line(POS.t[p], POS.t[i], '#47e3ec', 1); });
    n.ci.filter(techOn).forEach(c => { add('t', c); line(POS.t[i], POS.t[c], '#f0b45a', 1); });
    n.syn.forEach(([o]) => { if (techOn(o)) { add('t', o); line(POS.t[i], POS.t[o], '#ff6ea7', 0.9); } });
    n.drugs.slice(0, 14).forEach(q => { add('r', q); line(POS.r[q], POS.t[i], modc(q), 0.6); });
    uniq([...n.dz, ...n.drugs.flatMap(q => DR[q].ind.map(x => x.d))]).filter(d => d >= 0).slice(0, 10).forEach(d => { add('d', d); });
    n.sbs.forEach(b => add('s', b));
  }
  return T;
}

/* ---------- 高亮 ---------- */
function baseAlpha(k, o, i) {
  if (k === 't') return techOn(i) ? (o.research ? 0.95 : [0, 1, 0.9, 0.72, 0.6][o.imp || 3]) : 0;
  if (k === 'x') return 0.7;
  if (k === 'r') return PARKED.has(o.id) ? 0.55 : 0.78;
  return 1;
}
function applyHighlight(T) {
  const sel = S.sel, J = S.journey, solo = !!(T && S.solo && sel && sel.k === 'c');
  KINDS.forEach(k => {
    L[k].setAlpha((it, i) => {
      if (k === 't' && !techOn(i)) return 0;
      if (!T) return baseAlpha(k, it.o, i);
      if (sel && sel.k === k && sel.i === i) return 1.6;
      if (J && J.cur && J.cur.k === k && J.cur.i === i) return 1.6;
      return T.rel[k].has(i) ? 1 : solo ? 0 : 0.07;
    });
    L[k].setColor(it => baseColor(k, it.o));
  });
  L.edges.material.opacity = T ? (solo ? 0 : 0.25) : 1;
  // labels
  KINDS.forEach(k => L.lbl[k].forEach((lb, i) => {
    let on = false, pri = k === 'd' ? 6 : 3;
    if (T) { on = T.rel[k].has(i); pri = sel && sel.k === k && sel.i === i ? 11 : k === 'd' || k === 's' ? 7 : k === 'g' ? 6 : 5; }
    else on = k === 'd' || (S.allLabels && (k !== 't' || techOn(i))) || (k === 't' && ND[i].imp === 1 && techOn(i));
    if (k === 't' && !techOn(i)) on = false;
    LBL.set(lb, { on, pri });
  }));
  /* 选中后，顶层的领域名让位给被追踪到的疾病名 */
  L.lbl.area.forEach(lb => LBL.set(lb, { on: !T }));
  invalidate();
}
let TR = null;
function drawTrace(T) {
  dispose(L.trace); L.trace = null; L.flow.clear();
  LBL.set(L.gapLbl, { on: false });
  if (!T) return;
  const segs = [], flows = [];
  T.c.slice(0, 900).forEach(([a, b, color, w]) => {
    const c = curveBetween(a, b);
    curveSegs(c, 16, color, 0.55 + 0.6 * w, segs);
    if (flows.length < 420) flows.push({ c, color, n: w >= 0.9 ? 3 : 2, size: 1.4 + w * 0.8, spd: 0.2 });
  });
  L.trace = lineSegs(segs, { order: 5 }); scene.add(L.trace);
  L.flow.set(flows);
  if (T.gap) {
    const si = STI.get(T.gap.stage);
    LBL.set(L.gapLbl, { pos: T.gap.pos.clone().add(V3(6, 0, 0)), html: `⚡ 缺口卡在这里：${esc(T.gap.text)}<small>${stNum(si)} ${esc(STG[si].name)}</small>`, on: true });
    L.gapLbl.el.style.setProperty('--c', T.gap.color);
  }
}

/* ---------- 交互 ---------- */
function select(k, i, opt = {}) {
  if (S.cp != null) { S.cp = null; renderCPage(); }          /* 从公司管线页点进任何实体：回到三维 */
  if (S.journey && !opt.keepJourney) stopJourney(false);
  if (S.sel && !opt.noHist) S.hist.push(S.sel);
  S.sel = k ? { k, i } : null;
  TR = S.sel ? trace(S.sel) : null;
  if (G.ok) { applyHighlight(TR); drawTrace(TR); if (S.sel && opt.fly !== false) flyToSet(TR); if (!S.sel && opt.reset) overview(); }
  renderPanel(); renderRail();
  writeHash();
  hideTip();
}
function flyToSet(T) {
  const pts = [];
  KINDS.forEach(k => T.rel[k].forEach(i => pts.push(POS[k][i])));
  if (!pts.length) return;
  const s = camSph();
  flyTo(fitPoints(pts.slice(0, 260), s.yaw, clamp(s.pitch, 0.2, 0.75), 90, 70), 950);
}
function overviewView() {
  const pts = [];
  LY.forEach(l => [[-1, -1], [1, -1], [1, 1], [-1, 1]].forEach(([a, b]) => pts.push(V3(a * l.halfWidth, l.y, b * l.halfWidth))));
  return fitPoints(pts, 0.63, 0.3, 200, 200);
}
function overview() { flyTo(overviewView(), 1100); }
function showStage(si) {
  const s = STG[si], ids = ND.map((n, i) => (n.si === si && techOn(i) ? i : -1)).filter(i => i >= 0);
  S.sel = null; TR = { rel: { d: new Set(), x: new Set(), s: new Set(), g: new Set(), r: new Set(), t: new Set(ids) }, c: [] };
  applyHighlight(TR); drawTrace(null); flyToSet(TR);
  $('#ledger').innerHTML = `<div class="lg">${ptop(`<span class="tag" style="--c:${GROUPC[s.group]}">${stNum(si)} 阶段</span>`)}<h2>${esc(s.name)}</h2><p class="en">${esc(s.en || '')}</p><p class="desc">${esc(s.note || '')}</p>${sec('这一阶段的节点', chips(ids.map(chipT)), ids.length + ' 个')}</div>`;
}
function onHover(h, ptr) {
  if (!h) { hideTip(); return; }
  const o = { d: D, x: X, s: SB, g: TG, r: DR, t: ND }[h.kind][h.i];
  let m = '';
  if (h.kind === 'd') m = `${(GAP[o.gap] || {}).name} · 缺口卡在 ${STG[STI.get(o.gapStage)].name}`;
  else if (h.kind === 'x') m = `疾病目录 · ${(AREA[o.area] || {}).name} · ${o.dr.length} 个药物`;
  else if (h.kind === 's') m = `分型 · ${D[o.di] ? D[o.di].name : ''}`;
  else if (h.kind === 'g') m = `靶点 · ${(TCLS[o.cls] || {}).name || ''} · ${o.dr.length} 个药物`;
  else if (h.kind === 'r') m = `${(MOD[o.mod] || {}).name || ''} · ${(PHASE[o.phase] || {}).name || ''}${PARKED.has(o.id) ? ' · 待补适应证' : ''}`;
  else m = `${stNum(o.si)} ${STG[o.si].name} · ${o.year}${o.approx ? ' 前后' : ''} · ${o.kind}`;
  showTip(`<b>${esc(o.name || o.sym)}</b><div class="m">${esc(m)}</div>`, ptr);
}
function onClick(h) { if (!h) { if (S.sel) select(null, null, { reset: true }); return; } select(h.kind, h.i); }

/* ---------- 研发路线播放 ---------- */
let jTimer = 0;
function startJourney(ji) {
  const j = JR[ji]; if (!j || !j.st.length) return;
  S.sel = null; S.journey = { ji, k: 0, cur: null, playing: true };
  const pts = j.st.map(s => POS[s.k][s.i]);
  flyTo(fitPoints(pts, camSph().yaw, clamp(camSph().pitch, 0.2, 0.7), 90, 80), 900);
  goStep(0);
}
function goStep(k) {
  const J = S.journey; if (!J) return;
  const j = JR[J.ji]; k = clamp(k, 0, j.st.length - 1); J.k = k; J.cur = j.st[k];
  const T = { rel: { d: new Set(), x: new Set(), s: new Set(), g: new Set(), r: new Set(), t: new Set() }, c: [] };
  j.st.forEach(s => T.rel[s.k].add(s.i));
  const col = (MOD[j.mod] || {}).color || '#ffd98a';
  for (let q = 1; q <= k; q++) T.c.push([POS[j.st[q - 1].k][j.st[q - 1].i], POS[j.st[q].k][j.st[q].i], col, q === k ? 1.2 : 0.8]);
  TR = T; applyHighlight(T); drawTrace(T);
  renderJHud(); renderPanel();
  clearTimeout(jTimer);
  if (J.playing && k < j.st.length - 1) jTimer = setTimeout(() => goStep(k + 1), 2600);
  else if (J.playing) J.playing = false, renderJHud();
}
function stopJourney(redraw = true) {
  clearTimeout(jTimer); S.journey = null; $('#jhud').hidden = true;
  if (redraw) { TR = null; applyHighlight(null); drawTrace(null); renderPanel(); }
}
function renderJHud() {
  const J = S.journey, el = $('#jhud'); if (!J) { el.hidden = true; return; }
  const j = JR[J.ji], s = j.st[J.k], name = s.k === 'g' ? '靶点 ' + (TG[s.i].sym || TG[s.i].name) : ND[s.i].name;
  el.hidden = false;
  el.innerHTML = `<div class="jh-top"><b>${esc(j.name)}</b><span class="num">${J.k + 1} / ${j.st.length}</span></div><div class="jh-step"><em>${esc(name)}</em><p>${esc(s.cap || '')}</p></div><div class="jh-btns"><button data-j="prev">←</button><button data-j="play">${J.playing ? '暂停' : '▶ 继续'}</button><button data-j="next">→</button><button data-j="stop">结束</button></div>`;
}

/* ---------- 年代 ---------- */
let yTimer = 0;
function setYear(y) {
  S.year = y; $('#yr').value = y; $('#yrv').textContent = y >= 2026 ? '2026+' : y;
  buildEdges(); applyHighlight(TR); if (TR && S.sel) drawTrace(TR = trace(S.sel));
  if (S.sel && S.sel.k === 'r') { const f = $('#ledger figure.tl'); if (f) { const t = document.createElement('div'); t.innerHTML = drugTimeline(S.sel.i); if (t.firstElementChild) f.replaceWith(t.firstElementChild); } }
  const big = $('#bigyear'); big.hidden = y >= 2026; big.textContent = y;
}
function playYears() {
  if (yTimer) { clearInterval(yTimer); yTimer = 0; $('#play').textContent = '▶ 年代演进'; return; }
  let y = S.year >= 2026 ? 1950 : S.year; $('#play').textContent = '暂停';
  yTimer = setInterval(() => { y += 1; setYear(y); if (y >= 2026) { clearInterval(yTimer); yTimer = 0; $('#play').textContent = '▶ 年代演进'; } }, 90);
}

/* ---------- 面板 ---------- */
const sec = (t, body, r = '') => (body ? `<section class="sec"><h3>${t}${r ? `<span class="r">${r}</span>` : ''}</h3>${body}</section>` : '');
const tag = (t, c, cls = '') => `<span class="tag ${cls}" style="--c:${c || '#93a3b4'}">${esc(t)}</span>`;
const ptop = tags => `<div class="p-top">${tags}</div>`;
const chips = arr => { const s = arr.filter(Boolean).join(''); return s ? `<div class="chips">${s}</div>` : ''; };
const chip = (k, i, label, c, extra = '') => `<button class="chip" data-k="${k}" data-i="${i}" style="--c:${c}"><i></i>${esc(label)}${extra}</button>`;
const chipD = i => chip('d', i, D[i].name, (GAP[D[i].gap] || {}).color);
const chipX = i => chip('x', i, X[i].name, AREAC[AREAI.get(X[i].area) || 0]);
const chipS = b => chip('s', b, SB[b].name, '#e9d2ff');
const chipG = g => chip('g', g, TG[g].sym || TG[g].name, TGC[TG[g].cls] || '#e9d2ff', `<span class="c">${esc((TCLS[TG[g].cls] || {}).name || '')}</span>`);
const chipR = q => chip('r', q, DR[q].name, (MOD[DR[q].mod] || {}).color, `<span class="c" style="color:${PHC[DR[q].phase]}">${esc((PHASE[DR[q].phase] || {}).name || '')}</span>`);
const chipT = t => chip('t', t, ND[t].name, baseColor('t', ND[t]), ND[t].research ? '<span class="c">证据</span>' : '');
const chipJ = j => `<button class="chip" data-j-start="${j}" style="--c:${(MOD[JR[j].mod] || {}).color}"><i></i>▶ ${esc(JR[j].name)} <span class="c">${JR[j].year || ''}</span></button>`;
/* 公司：网站版里能对上财务看板的公司，点了跳到看板（PYR.links.c：公司 id → 网址，由构建时按公司清单生成） */
const CO_LINK = ((PYR.links || {}).c) || {};
const coColor = c => (CO_LINK[CO[c].id] ? '#6fa8ff' : '#9fb3c8');
const chipC = (c, role) => chip('c', c, CO[c].name, coColor(c), role ? `<span class="c">${esc(role)}</span>` : '');
/* 全景页（网站版）：PYR.links.hub = {base, 类型字母: {id: 全景页键}}；对得上的实体在面板顶部多一个按钮 */
const HUB = ((PYR.links || {}).hub) || {};
const hubBtn = (k, i) => { const key = HUB.base && (HUB[k] || {})[keyOf(k, i)]; return key ? `<a class="btn hub" href="${esc(HUB.base + '#' + key)}" target="_top">在整个项目里看 ↗</a>` : ''; };
const dashLink = c => { const u = CO_LINK[CO[c].id]; return u ? `<a class="btn pri" href="${esc(u)}" target="_top">在财务看板里看 ${esc(CO[c].name)} ↗</a>` : ''; };
/* 分页：长面板拆成几页，记住每类实体上次看的那一页 */
function tabs(kind, list) {
  list = list.filter(t => t && t.html && String(t.html).trim());
  if (!list.length) return '';
  if (list.length === 1) return list[0].html;
  let cur = S.tab[kind]; if (!list.some(t => t.id === cur)) cur = list[0].id;
  return `<div class="tabs" role="tablist">${list.map(t => `<button role="tab" class="${t.id === cur ? 'on' : ''}" aria-selected="${t.id === cur}" data-tab="${kind}" data-tid="${t.id}">${esc(t.name)}${t.n ? `<small>${esc(t.n)}</small>` : ''}</button>`).join('')}</div>`
    + list.map(t => `<div class="tabp" data-tabp="${t.id}"${t.id === cur ? '' : ' hidden'}>${t.html}</div>`).join('');
}
const meter6 = c => `<span class="meter6" title="完整度 ${c.filter(Boolean).length} / 6：${CHECKS.map((n, k) => (c[k] ? '✓' : '·') + n).join('  ')}">${c.map(v => `<i class="${v ? 'ok' : ''}"></i>`).join('')}<b>${c.filter(Boolean).length}/6</b></span>`;
const kpis = items => `<div class="kpis">${items.map(([v, l, c]) => `<div class="kpi"${c ? ` style="--c:${c}"` : ''}><b>${esc(v)}</b><em>${esc(l)}</em></div>`).join('')}</div>`;
const byPhase = list => list.slice().sort((a, b) => phaseRank(DR[a]) - phaseRank(DR[b]) || (DR[a].year || 9999) - (DR[b].year || 9999));
const byLayer = ids => { const out = {}; ids.forEach(t => { const li = ND[t].li; (out[li] = out[li] || []).push(t); }); return Object.keys(out).sort((a, b) => a - b).map(li => `<div class="sub">${esc(LY[li].name)}</div>${chips(out[li].map(chipT))}`).join(''); };
const crumb = (on, counts) => `<div class="crumb">${['疾病', '分型', '靶点', '药物', '技术'].map((l, k) => `<span class="${k === on ? 'on' : ''}">${l}${counts && counts[k] != null ? ` <b>${counts[k]}</b>` : ''}</span>`).join('<i>→</i>')}</div>`;
/* 适应证面板：药物面板按疾病 / 分型列明细（一行一个场景，展开看试验、可信度、来源）；
   疾病、分型面板是“一病多药”：行 = 治疗线（按 settings 顺序，早期 → 晚期 → 其他），格子里是药物，点的颜色 = 该场景最高的状态 */
const rsName = st => String((RS[st] || {}).name || st || '').replace(/（.*）$/, '');
const rsLegend = list => { const used = new Set(list.flatMap(n => IXREG.map(g => (IXS[n][g.id] || {}).status))); return `<div class="rsl">${(TX.regstatus || []).filter(s => used.has(s.id) && s.id !== 'none').map(s => `<span><i style="background:${stBg(s.id)}"></i>${esc(rsName(s.id))}</span>`).join('')}</div>`; };
const regCell = (x, g) => { const v = x[g.id]; return v && v.status ? `<span class="ix-g st-${esc(v.status)}" style="--c:${RSC[v.status] || '#93a3b4'}">${esc(rsName(v.status))}${v.date ? `<small class="num">${esc(v.date)}</small>` : ''}</span>` : '<span class="ix-g none">—</span>'; };
const hostOf = u => { try { return new URL(u).hostname.replace(/^www\./, ''); } catch (e) { return '来源'; } };
const srcLink = s => (s && /^https?:\/\//i.test(s.url || '') ? `<a class="evl" href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title || hostOf(s.url))}${s.date ? ' · ' + esc(s.date) : ''}</a>` : '');
const ixPartners = x => x.partnersText || x.pq.map(q => DR[q].name).join(' + ');
const ixTip = x => [(SETG[x.setting] || {}).name, ixPartners(x) && '联用 ' + ixPartners(x), x.population, ...IXREG.map(g => { const v = x[g.id]; return v && v.status ? `${g.name} ${rsName(v.status)}${v.date ? ' ' + v.date : ''}` : ''; })].filter(Boolean).join(' · ');
function ixRow(n) {
  const x = IXS[n], pt = ixPartners(x), meta = [x.population, x.trialName].filter(Boolean).join(' · ');
  const kv = [];
  if (x.trialName || x.nct) kv.push(['关键试验', [esc(x.trialName || ''), x.nct ? `<a href="https://clinicaltrials.gov/study/${encodeURIComponent(x.nct)}" target="_blank" rel="noopener">${esc(x.nct)}</a>` : ''].filter(Boolean).join(' · ')]);
  if (x.pq.length) kv.push(['联用药物', chips(x.pq.map(chipR))]);
  IXREG.forEach(g => { const v = x[g.id]; if (v && v.note) kv.push([g.name, esc(v.note)]); });
  kv.push(['可信度', esc([`${x.conf} ${(CONF[x.conf] || {}).name || ''}`, x.checked && `${x.checked} 核对`, x.by && `调研：${x.by}`].filter(Boolean).join(' · '))]);
  if (x.note) kv.push(['备注', esc(x.note)]);
  const links = (x.sources || []).map(srcLink).join('');
  return `<details class="ix"><summary><span class="ix-s"><b>${esc((SETG[x.setting] || {}).name || x.setting)}</b>${pt ? `<em>联用 ${esc(pt)}</em>` : ''}<span class="cf cf-${esc(x.conf)}">${esc(x.conf)}</span>${meta ? `<small>${esc(meta)}</small>` : ''}</span>${IXREG.map(g => regCell(x, g)).join('')}</summary>`
    + `<div class="ix-d"><dl class="kv">${kv.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${v}</dd>`).join('')}</dl>${links ? `<div class="links">${links}</div>` : ''}</div></details>`;
}
function ixDrug(q) {
  const list = DR[q].ixs; if (!list.length) return '';
  const top = ns => Math.max(...ns.map(n => IXS[n].rk));
  const byDis = new Map();
  list.forEach(n => { const x = IXS[n], k = x.d >= 0 ? 'd' + x.d : 'x' + x.xi; if (!byDis.has(k)) byDis.set(k, []); byDis.get(k).push(n); });
  const body = [...byDis.values()].sort((a, b) => top(b) - top(a) || b.length - a.length).map(ns => {
    const x0 = IXS[ns[0]], sbo = x0.d >= 0 ? D[x0.d].sb : [], bySub = new Map();
    ns.forEach(n => { const b = IXS[n].b; if (!bySub.has(b)) bySub.set(b, []); bySub.get(b).push(n); });
    return [...bySub.entries()].sort(([a], [b]) => sbo.indexOf(a) - sbo.indexOf(b)).map(([b, rows]) => {
      const head = b >= 0 ? chip('s', b, `${D[SB[b].di] ? D[SB[b].di].name + ' › ' : ''}${SB[b].name}`, (GAP[(D[SB[b].di] || {}).gap] || {}).color)
        : x0.d >= 0 ? chipD(x0.d) : x0.xi >= 0 ? chipX(x0.xi) : `<span class="chip static">${esc(x0.dis)}</span>`;
      return `<div class="ixgrp">${chips([head])}${rows.sort((a, c) => IXS[a].so - IXS[c].so || IXS[c].rk - IXS[a].rk).map(ixRow).join('')}</div>`;
    }).join('');
  }).join('');
  return `<div class="ixt" style="--n:${IXREG.length}">${rsLegend(list)}<div class="ixh"><span>场景</span>${IXREG.map(g => `<span>${esc(g.name)}</span>`).join('')}</div>${body}</div>
    <p class="note">日期写首次批准；“—”表示没有记录，不代表没有开展。点一行看关键试验、可信度和来源。可信度：${esc((TX.conf || []).map(c => `${c.id} ${c.name}`).join(' / '))}。</p>`;
}
/* 联用方案挂在主药名下；联用药自己的面板里另列一节，免得只以联用获批的药显示“没有适应证” */
function ixPartner(q) {
  const list = DR[q].pixs; if (!list.length) return '';
  const where = x => (x.b >= 0 ? chipS(x.b) : x.d >= 0 ? chipD(x.d) : x.xi >= 0 ? chipX(x.xi) : '');
  const rows = list.slice().sort((a, b) => IXS[b].rk - IXS[a].rk || IXS[a].so - IXS[b].so).map(n => `<div class="ixgrp">${chips([chipR(IXS[n].q), where(IXS[n])])}${ixRow(n)}</div>`).join('');
  return `<div class="ixt" style="--n:${IXREG.length}"><div class="ixh"><span>主药 · 场景</span>${IXREG.map(g => `<span>${esc(g.name)}</span>`).join('')}</div>${rows}</div>`;
}
/* ---------- 一病多药：行 = 分型（或疾病本身），列 = 治疗线；格子里的数字 = 药物数，底下的色条 = 这些药走到哪一步 ----------
   格子越亮越拥挤；虚线空格 = 这个分型在这条治疗线上还没有任何药物（在收录范围内），是“空白地带”。点格子在下面列出药物。 */
const SET_AB = { neoadj: '新辅助', periop: '围术期', adj: '辅助', consol: '巩固', l1: '一线', maint: '维持', l2: '二线', l3: '三线+', any: '未限线', tx: '治疗', risk: '降风险', prev: '预防' };
const regBest = x => { if (S.ixReg === 'all') return x.best; const v = x[S.ixReg]; return v && v.status && v.status !== 'none' ? v.status : null; };
const GRIDS = {};
const regSwitch = () => IXREG.length > 1 ? `<div class="seg" role="group" aria-label="地区">${[['all', '任一地区'], ...IXREG.map(g => [g.id, g.name])].map(([k, n]) => `<button class="${S.ixReg === k ? 'on' : ''}" data-ixreg="${k}">${esc(n)}</button>`).join('')}</div>` : '';
function ixGrid(gid, list, rowDefs, rowOf) {
  if (!list.length) return '';
  const cols = uniq(list.map(n => IXS[n].setting)).sort((a, b) => (SETO.has(a) ? SETO.get(a) : 99) - (SETO.has(b) ? SETO.get(b) : 99));
  const cells = new Map();  // row|col -> Map(q -> [x])
  list.forEach(n => { const x = IXS[n]; if (!regBest(x)) return; const key = rowOf(x) + '|' + x.setting; if (!cells.has(key)) cells.set(key, new Map()); const m = cells.get(key); if (!m.has(x.q)) m.set(x.q, []); m.get(x.q).push(x); });
  const rows = rowDefs.filter(r => list.some(n => rowOf(IXS[n]) === r.key) || r.keep);
  let max = 1, top = null; cells.forEach((m, k) => { if (m.size > max) max = m.size; if (!top || m.size > cells.get(top).size) top = k; });
  GRIDS[gid] = { cells, rows, cols };
  const cellBest = xs => xs.map(regBest).filter(Boolean).sort((a, b) => rank(b) - rank(a))[0];
  let empty = 0;
  const th = cols.map(c => `<th title="${esc((SETG[c] || {}).name || c)}">${esc(SET_AB[c] || (SETG[c] || {}).name || c)}</th>`).join('');
  const body = rows.map(r => `<tr><th>${r.k ? `<button class="rh" data-k="${r.k}" data-i="${r.i}" title="${esc(r.label)}">${esc(short(r.label, 9))}</button>` : `<span class="rh" title="${esc(r.label)}">${esc(short(r.label, 9))}</span>`}</th>${cols.map(c => {
    const key = r.key + '|' + c, m = cells.get(key);
    if (!m || !m.size) { empty++; return '<td><span class="cell empty" title="这一格还没有药物"></span></td>'; }
    const cnt = {}; m.forEach(xs => { const b = cellBest(xs); cnt[b] = (cnt[b] || 0) + 1; });
    const h = 0.1 + 0.62 * Math.pow(m.size / max, 0.75);
    const on = (S.mx[gid] || top) === key;
    return `<td><button class="cell${on ? ' on' : ''}" data-cell="${gid}" data-key="${esc(key)}" style="--h:${h.toFixed(2)}" title="${esc(r.label)} · ${esc((SETG[c] || {}).name || c)}：${m.size} 个药物"><b>${m.size}</b><span class="bar">${STK.filter(st => cnt[st]).map(st => `<i style="flex:${cnt[st]};background:${stBg(st)}"></i>`).join('')}</span></button></td>`;
  }).join('')}</tr>`).join('');
  const topTxt = top ? (() => { const [rk, c] = top.split('|'); const r = rows.find(x => x.key === rk); return `最拥挤：<b>${esc(r ? r.label : '')} · ${esc((SETG[c] || {}).name || c)}</b>（${cells.get(top).size} 个药）`; })() : '';
  return `<div class="mxw">${regSwitch()}<p class="mxs">${topTxt}${empty ? ` · 空格 ${empty} 个` : ''}</p>
    <div class="scroll"><table class="mxt"><thead><tr><th></th>${th}</tr></thead><tbody>${body}</tbody></table></div>
    ${rsLegend(list)}<div class="mxd" id="mxd-${gid}">${top ? cellDetail(gid, S.mx[gid] || top) : ''}</div></div>`;
}
function cellDetail(gid, key) {
  const G = GRIDS[gid], m = G && G.cells.get(key); if (!m) return '';
  const [rk, c] = key.split('|'), r = G.rows.find(x => x.key === rk);
  const rg = g => (xs => { const v = xs.map(x => x[g.id]).filter(v => v && v.status && v.status !== 'none').sort((a, b) => rank(b.status) - rank(a.status))[0]; return v ? `<span class="rg st-${esc(v.status)}" title="${esc(g.name)} ${esc(rsName(v.status))}${v.date ? ' ' + esc(v.date) : ''}"><i style="background:${stBg(v.status)}"></i>${esc(g.name.slice(0, 1))}${v.date ? `<small class="num">${esc(String(v.date).slice(0, 4))}</small>` : ''}</span>` : `<span class="rg none"><i></i>${esc(g.name.slice(0, 1))}</span>`; });
  const list = [...m.entries()].map(([q, xs]) => ({ q, xs, rk: Math.max(...xs.map(x => rank(regBest(x)))) })).sort((a, b) => b.rk - a.rk || DR[a.q].name.localeCompare(DR[b.q].name, 'zh'));
  return `<div class="mxd-h">${esc(r ? r.label : '')} · ${esc((SETG[c] || {}).name || c)} <small>${list.length} 个药物</small></div>`
    + list.map(({ q, xs }) => `<div class="mxrow"><button class="chip" data-k="r" data-i="${q}" style="--c:${(MOD[DR[q].mod] || {}).color}"><i></i>${esc(DR[q].name)}</button>${IXREG.map(g => rg(g)(xs)).join('')}<small title="${esc(xs.map(ixTip).join('\n'))}">${esc(short(xs.map(x => [ixPartners(x) && '+' + ixPartners(x), x.population].filter(Boolean).join(' · ')).filter(Boolean).join('；'), 34))}</small></div>`).join('');
}
const gridDisease = (i) => { const d = D[i]; return ixGrid('d' + i, d.ixs, [...d.sb.map(b => ({ key: 'b' + b, label: SB[b].name, k: 's', i: b })), { key: '_', label: '未细分到分型' }], x => (x.b >= 0 && d.sb.includes(x.b) ? 'b' + x.b : '_')); };
const gridOne = (gid, list, label) => ixGrid(gid, list, [{ key: 'one', label }], () => 'one');

/* ---------- 一药多病：扩张时间线 + 疾病 × 治疗线小地图 ----------
   时间线：上面的台阶 = 累计获批的疾病数；下面两行是每次获批（美国 / 中国），实心 = 批准，斜纹 = 加速 / 附条件，× = 失败或撤回。
   小地图：每行一个疾病，每列一条治疗线；圆点左半是美国、右半是中国的状态。 */
function drugTimeline(q) {
  const r = DR[q], ev = [];
  r.ixs.forEach(n => { const x = IXS[n]; IXREG.forEach((g, gi) => { const v = x[g.id]; if (!v || !v.date || !v.status) return; const m = /^(\d{4})(?:-(\d{2}))?/.exec(v.date); if (!m) return; const t = +m[1] + ((+m[2] || 6) - 0.5) / 12; if (rank(v.status) >= 5 || ['failed', 'withdrawn', 'crl'].includes(v.status)) ev.push({ t, gi, st: v.status, x, dk: disKey(x.d, x.xi) || 'x' + x.dis }); }); });
  const ok = ev.filter(e => rank(e.st) >= 5); if (ok.length < 2) return '';
  const t0 = Math.floor(Math.min(...ev.map(e => e.t))), t1 = Math.max(2026.99, Math.ceil(Math.max(...ev.map(e => e.t)))), W = 360, H = 64 + 22 * IXREG.length, X0 = 16, X1 = W - 34;
  const xs = t => X0 + (X1 - X0) * (t - t0) / (t1 - t0);
  const first = new Map(); ok.slice().sort((a, b) => a.t - b.t).forEach(e => { if (!first.has(e.dk)) first.set(e.dk, e.t); });
  const steps = [...first.values()].sort((a, b) => a - b), N = steps.length, yS = k => 50 - 42 * k / N;
  let path = `M${X0},50`; steps.forEach((t, k) => { path += `H${xs(t).toFixed(1)}V${yS(k + 1).toFixed(1)}`; }); path += `H${X1}`;
  const ticks = []; for (let y = Math.ceil(t0 / 2) * 2; y <= t1; y += (t1 - t0 > 14 ? 4 : 2)) ticks.push(y);
  const marks = ev.map(e => { const x = xs(e.t), y = 66 + 22 * e.gi, tip = `<title>${esc(IXREG[e.gi].name)} ${esc(rsName(e.st))} ${esc(e.x[IXREG[e.gi].id].date)}：${esc(e.x.d >= 0 ? D[e.x.d].name : e.x.xi >= 0 ? X[e.x.xi].name : e.x.dis)} · ${esc((SETG[e.x.setting] || {}).name || '')}</title>`;
    if (rank(e.st) >= 5) return `<circle cx="${x.toFixed(1)}" cy="${y}" r="3.6" fill="${e.st === 'accel' ? 'url(#hatch)' : RSC[e.st]}" stroke="${RSC[e.st]}" stroke-width="1.2" fill-opacity=".9">${tip}</circle>`;
    return `<g stroke="${RSC[e.st]}" stroke-width="1.6"><line x1="${x - 3.5}" y1="${y - 3.5}" x2="${x + 3.5}" y2="${y + 3.5}"/><line x1="${x - 3.5}" y1="${y + 3.5}" x2="${x + 3.5}" y2="${y - 3.5}"/>${tip}</g>`; }).join('');
  const yr = S.year < 2026 ? `<line x1="${xs(S.year + 0.99).toFixed(1)}" x2="${xs(S.year + 0.99).toFixed(1)}" y1="4" y2="${H - 14}" stroke="#ffd98a" stroke-dasharray="3 3"/>` : '';
  return `<figure class="tl"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(r.name)}适应证扩张时间线">
    <defs><pattern id="hatch" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="2" height="4" fill="#41d98a"/></pattern></defs>
    <path d="${path}V50H${X0}Z" fill="rgba(240,180,90,.14)"/><path d="${path}" fill="none" stroke="#f0b45a" stroke-width="1.6"/>
    <text x="${X1 + 4}" y="${yS(N) + 4}" class="tl-n">${N}</text>
    ${IXREG.map((g, gi) => `<text x="${X1 + 4}" y="${70 + 22 * gi}" class="tl-r">${esc(g.name)}</text><line x1="${X0}" x2="${X1}" y1="${66 + 22 * gi}" y2="${66 + 22 * gi}" class="tl-g"/>`).join('')}
    ${marks}${yr}
    ${ticks.map(y => `<text x="${xs(y).toFixed(1)}" y="${H - 2}" class="tl-t">${y}</text>`).join('')}
  </svg><figcaption>台阶 = 累计获批的疾病数（${N} 种）；下面每个点是一次获批，× 是失败或撤回。</figcaption></figure>`;
}
function drugMap(q) {
  const r = DR[q]; if (!r.ixs.length) return '';
  const rows = new Map();  // 疾病 -> Map(setting -> [x])
  r.ixs.forEach(n => { const x = IXS[n], k = disKey(x.d, x.xi) || 'z' + x.dis; if (!rows.has(k)) rows.set(k, { x, m: new Map() }); const m = rows.get(k).m; if (!m.has(x.setting)) m.set(x.setting, []); m.get(x.setting).push(x); });
  const cols = uniq(r.ixs.map(n => IXS[n].setting)).sort((a, b) => (SETO.get(a) ?? 99) - (SETO.get(b) ?? 99));
  const first = v => Math.min(...[...v.m.values()].flat().map(ixYear));
  const best = xs => Math.max(...xs.map(x => x.rk));
  const order = [...rows.entries()].sort(([, a], [, b]) => first(a) - first(b) || best([...b.m.values()].flat()) - best([...a.m.values()].flat()));
  const half = (xs, g) => { const v = xs.map(x => x[g.id]).filter(v => v && v.status && v.status !== 'none').sort((a, b) => rank(b.status) - rank(a.status))[0]; return v ? v.status : null; };
  const dot = xs => { const a = IXREG.map(g => half(xs, g)); const tip = xs.map(ixTip).join('\n'); const bg = a.length === 2 ? `linear-gradient(90deg,${RSC[a[0]] || '#26303d'} 50%,${RSC[a[1]] || '#26303d'} 50%)` : (RSC[a[0]] || '#26303d'); return `<span class="sdot${a.some(s => s === 'accel') ? ' acc' : ''}" style="background:${bg}" title="${esc(tip)}"></span>`; };
  const nOk = new Set(), nP3 = new Set(), nBad = new Set();
  r.ixs.forEach(n => { const x = IXS[n], k = disKey(x.d, x.xi) || x.dis; if (x.rk >= 5) nOk.add(k); else if (x.rk >= 3) nP3.add(k); else if (x.rk >= 0 && x.best) nBad.add(k); });
  [...nOk].forEach(k => { nP3.delete(k); nBad.delete(k); }); [...nP3].forEach(k => nBad.delete(k));
  const regOk = IXREG.map(g => `${g.name} ${new Set(r.ixs.filter(n => rank((IXS[n][g.id] || {}).status) >= 5).map(n => disKey(IXS[n].d, IXS[n].xi) || IXS[n].dis)).size}`).join(' · ');
  const body = order.map(([k, v]) => { const x = v.x, lab = x.d >= 0 ? D[x.d].name : x.xi >= 0 ? X[x.xi].name : x.dis, kk = x.d >= 0 ? 'd' : x.xi >= 0 ? 'x' : null, ii = x.d >= 0 ? x.d : x.xi;
    return `<tr><th>${kk ? `<button class="rh" data-k="${kk}" data-i="${ii}" title="${esc(lab)}">${esc(short(lab, 8))}</button>` : esc(short(lab, 8))}</th>${cols.map(c => `<td>${v.m.has(c) ? dot(v.m.get(c)) : ''}</td>`).join('')}</tr>`; }).join('');
  return `<div class="dmap"><p class="mxs"><b>${nOk.size}</b> 种疾病已获批（${esc(regOk)}）${nP3.size ? ` · <b>${nP3.size}</b> 种还在 III 期或申报` : ''}${nBad.size ? ` · <b>${nBad.size}</b> 种只有失败或撤回` : ''}</p>
    ${drugTimeline(q)}
    <div class="scroll"><table class="mxt dm"><thead><tr><th></th>${cols.map(c => `<th title="${esc((SETG[c] || {}).name || c)}">${esc(SET_AB[c] || c)}</th>`).join('')}</tr></thead><tbody>${body}</tbody></table></div>
    <div class="rsl"><span><span class="sdot" style="background:linear-gradient(90deg,#41d98a 50%,#26303d 50%)"></span>左半 ${esc((IXREG[0] || {}).name || '')}</span>${IXREG[1] ? `<span><span class="sdot" style="background:linear-gradient(90deg,#26303d 50%,#41d98a 50%)"></span>右半 ${esc(IXREG[1].name)}</span>` : ''}</div>${rsLegend(r.ixs)}
    <p class="note">按首次获批时间从上往下排。悬停圆点看人群、联用和日期；逐条的试验与来源在“明细”页。</p></div>`;
}

const ixCount = list => (list.length ? `${list.length} 条 · ${uniq(list.map(n => IXS[n].q)).length} 个药物` : '');
function corpus(cp) {
  if (!cp || !cp.n) return '';
  return sec(`语料提及`, `<ul class="news">${(cp.top || []).map(([d, s, t, u]) => `<li><a href="${esc(u)}" target="_blank" rel="noopener"><time>${esc(d)}</time><span>${esc(t)}</span><small>${esc(s)}</small></a></li>`).join('')}</ul>`, `共 ${cp.n} 篇 · 近一年 ${cp.n1}`);
}
function researchBlock(r) {
  if (!r) return '';
  let h = '';
  if (r.summary) h += `<p class="desc">${esc(r.summary)}</p>`;
  const kv = [['关键问题', r.question], ['研究场景', (r.scenarios || []).join(' · ')], ['审批范围', r.regulatory || r.approvalScope], ['给药与平台', [r.route, r.platform].filter(Boolean).join(' · ')], ['临床分类', r.clinicalClassification]].filter(x => x[1]);
  if (kv.length) h += `<dl class="kv">${kv.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>`;
  if (r.gap) h += `<div class="box warn"><em>仍待解决</em>${esc(r.gap)}</div>`;
  if (r.feedback && r.feedback !== r.gap) h += `<p class="desc">反馈到研发：${esc(r.feedback)}</p>`;
  if (r.boundary) h += `<p class="note">${esc(r.boundary)}${r.sourceDate ? ' · 来源日期 ' + esc(r.sourceDate) : ''}</p>`;
  const a = r.assetReview;
  if (a) {
    if (a.headline) h += `<div class="box good"><em>${esc(a.asset || '')} · ${esc(a.asOf || '')}</em>${esc(a.headline)}</div>`;
    if (a.positioning) h += sec('定位', `<dl class="kv">${Object.entries(a.positioning).filter(([k, v]) => typeof v === 'string' && !/^http/.test(v)).map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>`);
    if ((a.interpretation || []).length) h += sec('已观察与待验证', a.interpretation.map(x => `<div class="evo" style="--c:${x.type === '事实' ? '#47e3ec' : '#f0b45a'}"><em>${esc(x.label)} · ${esc(x.type)}</em><p>${esc(x.text)}</p></div>`).join(''));
    if ((a.techRoles || []).length) h += sec('所用技术及其作用', `<dl class="kv">${a.techRoles.map(x => `<dt>${esc(x.k)}</dt><dd>${esc(x.v)}</dd>`).join('')}</dl>${a.techRolesNote ? `<p class="note">${esc(a.techRolesNote)}</p>` : ''}`);
    if ((a.notYetProven || []).length) h += sec('尚未证明', `<ul class="pts">${a.notYetProven.map(x => `<li>${esc(x)}</li>`).join('')}</ul>`);
    if ((a.nextReadouts || []).length) h += sec('下一步需要什么证据', a.nextReadouts.map(x => `<div class="subc"><b>${esc(x.when)} · ${esc(x.event)}</b><p>${esc(x.question)}</p></div>`).join(''));
    if ((a.comparators || []).length) h += sec('同类路线参照', a.comparators.map(x => `<div class="subc"><b>${esc(x.asset)}</b><p>${esc([x.modality, x.route, x.population].filter(Boolean).join(' · '))}</p><p>${esc(x.phase || '')}。${esc(x.evidence || '')}</p>${x.registry ? `<a class="evl" href="${esc(x.registry)}" target="_blank" rel="noopener">${esc(x.nct || '登记')}</a>` : ''}</div>`).join('') + (a.comparisonRule ? `<p class="note">${esc(a.comparisonRule)}</p>` : ''));
    if ((a.sources || []).length) h += sec('来源', `<div class="links">${a.sources.map(s => `<a class="evl" href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.label)}${s.date ? ' · ' + esc(s.date) : ''}</a>`).join('')}</div>`);
  }
  h += studies(r.studyIds);
  return h;
}
function studies(ids) {
  const list = (ids || []).map(STUDY).filter(Boolean);
  if (!list.length) return '';
  return sec('关联研究', list.map(s => `<details class="study"><summary><b>${esc(s.name)}</b> <span class="num">${esc(s.nct || '')}</span>${(s.results || [])[0] ? `<small>${esc(s.results[0].metric)}：${esc(short(s.results[0].value, 28))}</small>` : ''}</summary>
    <dl class="kv">${[['人群', s.population], ['设计', s.design], ['试验与对照', s.arms], ['主要终点', s.endpoint], ['定位', s.stance]].filter(x => x[1]).map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>
    ${(s.results || []).map(x => `<div class="res"><em>${esc(x.metric)}</em>${esc(x.value)}<small>来源日期 ${esc(x.date || s.date || '')}</small></div>`).join('')}
    ${(s.tables || []).map(t => `<div class="sub">${esc(t.title)}</div><div class="tbl-w"><table class="tbl"><thead><tr>${t.columns.map(c => `<th>${esc(c.label)}</th>`).join('')}</tr></thead><tbody>${t.rows.map(row => `<tr>${t.columns.map(c => `<td>${esc(row[c.key] == null ? '' : row[c.key])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>${t.note ? `<p class="note">${esc(t.note)}</p>` : ''}`).join('')}
    ${s.conclusion ? `<p class="desc">${esc(s.conclusion)}</p>` : ''}${s.safety ? `<p class="note">安全性：${esc(s.safety)}</p>` : ''}${s.gap ? `<p class="note">解读边界：${esc(s.gap)}</p>` : ''}
    <div class="links">${s.registry ? `<a class="evl" href="${esc(s.registry)}" target="_blank" rel="noopener">登记 · ${esc(s.nct)}</a>` : ''}${(s.sources || []).map(x => `<a class="evl" href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.label)}${x.date ? ' · ' + esc(x.date) : ''}</a>`).join('')}</div></details>`).join('') + '<p class="note">点开看设计、结果与出处。结果只适用于所列研究的人群、对照与分析时间；不同研究的数值不能直接拿来排名。</p>');
}
const trOfDis = i => TRL.map((t, n) => [t, n]).filter(([t]) => t.d === i || (t.b >= 0 && SB[t.b].di === i)).map(([, n]) => n);
const trOfSub = b => TRL.map((t, n) => [t, n]).filter(([t]) => t.b === b).map(([, n]) => n);
function panelDisease(i) {
  const d = D[i], g = GAP[d.gap] || {}, gs = STI.get(d.gapStage), grp = GRP_OF[d.id], c = checksOf(d);
  const tg = uniq(d.sb.flatMap(b => SB[b].tg)), inIx = new Set(d.ixs.map(n => IXS[n].q)), rest = byPhase(d.dr.filter(q => !inIx.has(q)));
  const pane1 = sec('一病多药', gridDisease(i), ixCount(d.ixs)) + sec(d.ixs.length ? '其它药物（还没有细到治疗线；标的是这个药最靠前的阶段，不一定是在本病）' : '药物', chips(rest.slice(0, 40).map(chipR)) + (rest.length > 40 ? `<p class="note">另有 ${rest.length - 40} 个，可用搜索找到。</p>` : ''), rest.length + ' 个');
  const pane2 = sec('分型', chips(d.sb.map(chipS)), d.sb.length + ' 个') + sec('涉及的靶点', chips(tg.map(chipG)), tg.length + ' 个')
    + sec('完整度', `<ul class="checks">${CHECKS.map((n, k) => `<li class="${c[k] ? 'ok' : ''}">${c[k] ? '✓' : '·'} ${esc(n)}</li>`).join('')}</ul>`, `${c.filter(Boolean).length} / 6`);
  const pane3 = researchBlock(d.research) + ((d.src || []).length ? sec('出处', `<ul class="pts">${d.src.map(s => `<li>${/^https?:/.test(s) ? `<a href="${esc(s)}" target="_blank" rel="noopener">${esc(s)}</a>` : esc(s)}</li>`).join('')}</ul>`) : '') + corpus(d.cp);
  const pane4 = sec('核心技术链', byLayer(d.ti), d.ti.length + ' 项') + sec('研发路线', chips(d.ji.map(chipJ)));
  return `${ptop(`${tag(g.name, g.color)}${tag((AREA[d.area] || {}).name + (grp ? ' › ' + grp.name : ''), '#9fb3c8', 'ghost')}`)}
  <h2>${esc(d.name)}</h2><p class="en">${esc(d.en || '')} ${meter6(c)}</p>${crumb(0, [1, d.sb.length, tg.length, d.dr.length, d.ti.length])}
  ${kpis([[d.sb.length, '分子分型', '#e9d2ff'], [uniq(d.ixs.map(n => IXS[n].q)).length || d.dr.length, d.ixs.length ? '有适应证的药物' : '药物', '#6fa8ff'], [d.ixs.length, '适应证记录', '#41d98a'], [`${stNum(gs)} ${STG[gs].name}`, '缺口卡在', g.color]])}
  <div class="box good"><em>现在能做到</em>${esc(d.status)}</div>
  <div class="box warn" style="--c:${g.color}"><em>缺口 · ${esc(g.name)}</em>${esc(d.gapText)}</div>
  ${tabs('d', [{ id: 'mx', name: '药物格局', n: d.ixs.length ? String(d.ixs.length) : String(d.dr.length), html: pane1 }, { id: 'sb', name: '分型与靶点', n: String(d.sb.length), html: pane2 }, { id: 'cl', name: '临床', n: trOfDis(i).length ? String(trOfDis(i).length) : '', html: trialsPane(trOfDis(i), null, { title: '同类比较' }) }, { id: 'ev', name: '证据', html: pane3 }, { id: 'tc', name: '技术', n: String(d.ti.length), html: pane4 }])}`;
}
function panelCatalog(i) {
  const x = X[i], grp = GRP_OF[x.id], inIx = new Set(x.ixs.map(n => IXS[n].q)), rest = byPhase(x.dr.filter(q => !inIx.has(q)));
  return `${ptop(`${tag('疾病目录', AREAC[AREAI.get(x.area) || 0])}${tag((AREA[x.area] || {}).name + (grp ? ' › ' + grp.name : ''), '#9fb3c8', 'ghost')}`)}
  <h2>${esc(x.name)}</h2><p class="desc">轻量条目：只记录名称与领域，药物通过适应证连到这里。要做分型、靶点和缺口，请把它升级为深度疾病（见维护手册）。</p>
  ${sec('一病多药', gridOne('x' + i, x.ixs, x.name), ixCount(x.ixs))}
  ${sec(x.ixs.length ? '其它药物（还没有细到治疗线；标的是这个药最靠前的阶段，不一定是在本病）' : '药物', chips(rest.map(chipR)), rest.length + ' 个')}${corpus(x.cp)}`;
}
function panelSub(b) {
  const s = SB[b], d = D[s.di], inIx = new Set(s.ixs.map(n => IXS[n].q)), rest = byPhase(s.dr.filter(q => !inIx.has(q)));
  const bars = s.w != null || s.a != null ? `<div class="bars"><em>西方</em><span><i style="width:${Math.min(100, s.w || 0)}%"></i></span><b>${s.w ?? '—'}%</b><em>东亚</em><span><i style="width:${Math.min(100, s.a || 0)}%"></i></span><b>${s.a ?? '—'}%</b></div>` : '';
  const pane1 = sec('一病多药', gridOne('s' + b, s.ixs, s.name), ixCount(s.ixs)) + sec(s.ixs.length ? '其它药物' : '药物', chips(rest.map(chipR)), rest.length + ' 个');
  return `${ptop(`${tag('分型', '#e9d2ff')}${d ? tag(d.name, (GAP[d.gap] || {}).color, 'ghost') : ''}`)}
  <h2>${esc(s.name)}</h2>${s.target ? `<p class="en">${esc(s.target)}</p>` : ''}${crumb(1, [1, 1, s.tg.length, s.dr.length, s.ti.length])}
  ${bars}${s.note ? `<p class="desc">${esc(s.note)}</p>` : ''}
  <dl class="kv"><dt>所属疾病</dt><dd>${d ? chips([chipD(s.di)]) : '—'}</dd><dt>靶点</dt><dd>${chips(s.tg.map(chipG)) || '—'}</dd></dl>
  ${tabs('s', [{ id: 'mx', name: '药物格局', n: String(s.ixs.length || s.dr.length), html: pane1 }, { id: 'cl', name: '临床', n: trOfSub(b).length ? String(trOfSub(b).length) : '', html: trialsPane(trOfSub(b), null, { title: '同类比较' }) }, { id: 'tc', name: '技术与证据', n: String(s.ti.length), html: sec('技术与证据', byLayer(s.ti), s.ti.length + ' 项') }])}`;
}
function panelTarget(g) {
  const t = TG[g], dz = uniq(t.sb.map(b => SB[b].di).filter(x => x != null));
  return `${ptop(`${tag('靶点', TGC[t.cls])}${tag((TCLS[t.cls] || {}).name || '', '#9fb3c8', 'ghost')}`)}
  <h2>${esc(t.sym)}</h2><p class="en">${esc(t.name)}</p>${crumb(2, [dz.length, t.sb.length, 1, t.dr.length, null])}
  ${t.desc ? `<p class="desc">${esc(t.desc)}</p>` : ''}
  ${sec('分型', chips(t.sb.map(chipS)))}${sec('疾病', chips(dz.map(chipD)))}${sec('作用于它的药物', chips(byPhase(t.dr).map(chipR)), t.dr.length + ' 个')}${corpus(t.cp)}`;
}
function panelDrug(q) {
  const r = DR[q], m = MOD[r.mod] || {};
  const ind = r.indU.map(x => (x.s >= 0 ? chipS(x.s) : x.d >= 0 ? chipD(x.d) : x.x >= 0 ? chipX(x.x) : ''));
  const indCell = r.ixs.length && r.disN > 6 ? `${r.disN} 种疾病，见下方“版图”` : (chips(ind) || esc(r.indText || '未关联'));
  const paneMap = drugMap(q);
  const paneRows = sec('适应证明细', ixDrug(q), r.ixs.length ? `${r.ixs.length} 条 · ${uniq(r.ixs.map(n => IXS[n].dis)).length} 种疾病` : '') + sec('作为联用药', ixPartner(q), r.pixs.length ? `${r.pixs.length} 条` : '');
  const paneEv = researchBlock(r.research) + (r.ev ? `<div class="links"><a class="evl" href="${esc(r.ev.url)}" target="_blank" rel="noopener">${esc(r.ev.source || '报道')} · ${esc(r.ev.date || '')}</a></div>` : '');
  const paneTc = sec(r.research ? '关联的研发与证据节点' : '依赖的技术与供应链', byLayer(r.ti), r.ti.length + ' 项');
  return `${ptop(`${tag(m.name, m.color)}${tag((r.research && r.research.phaseLabel) || (PHASE[r.phase] || {}).name, PHC[r.phase])}${PARKED.has(r.id) ? tag('待补适应证', '#ff9f43') : ''}`)}
  <h2>${esc(r.name)}</h2><p class="en">${esc(r.en || '')}</p>${crumb(3, [r.disN, null, r.tg.length, 1, r.ti.length])}
  ${kpis([[r.year || (PHASE[r.phase] || {}).name, r.year ? (r.phase === 'approved' ? '首次获批' : '证据年份') : '当前阶段', PHC[r.phase]], [r.disN, '涉及疾病', '#f0b45a'], [r.ixs.length, '适应证记录', '#41d98a'], [r.ti.length, '技术与证据节点', '#6fa8ff']])}
  <dl class="kv"><dt>靶点</dt><dd>${chips(r.tg.map(chipG)) || esc(r.target || '未披露')}</dd><dt>适应证</dt><dd>${indCell}</dd><dt>公司</dt><dd>${chips(r.co.map(x => chipC(x.c, x.role))) || '—'}</dd></dl>
  ${r.note ? `<p class="desc">${esc(r.note)}</p>` : ''}
  ${tabs('r', [{ id: 'map', name: '版图', html: paneMap }, { id: 'rows', name: '明细', n: r.ixs.length ? String(r.ixs.length) : '', html: paneRows }, { id: 'rt', name: '权益', n: r.dl.length ? String(r.dl.length) : '', html: r.dl.length ? sec('权益交易', dealsByDrug(r.dl, null), `${r.dl.length} 笔`) : '' }, { id: 'cl', name: '临床', n: r.tr.length ? String(r.tr.length) : '', html: trialsPane(r.tr, t => t.q === q || t.pq.includes(q)) }, { id: 'ev', name: '证据', html: paneEv }, { id: 'tc', name: '技术', n: String(r.ti.length), html: paneTc }])}
  ${PARKED.has(r.id) ? '<p class="note">这个药物没有填写适应证，接不到疾病层，暂时放在药物层后排的“待补”带。补上 inds 后重新构建即可归位。</p>' : ''}
  <p class="note">来源：${esc(r.src === 'track' ? '公司管线追踪' : r.src || '人工整理')}。公司是药物的属性：原研是开发方，合作是共同开发或商业化伙伴。</p>`;
}
function panelNode(t) {
  const n = ND[t], st = STG[n.si], m = MOD[n.mod] || {}, dzs = uniq([...n.dz, ...n.drugs.flatMap(q => DR[q].ind.map(x => x.d))]).filter(d => d >= 0);
  const dims = Array.isArray(n.dims) && n.dims.length === 5 ? `<div class="dims">${['工业成熟度', '靶点拓宽力', '平台复用度', '制造可扩展', '临床转化度'].map((nm, k) => `<div class="dim"><em>${nm}</em><span><i style="width:${n.dims[k]}%"></i></span><b>${n.dims[k]}</b></div>`).join('')}</div>` : '';
  return `${ptop(`${tag(n.research ? (n.research.kind || '证据') : n.kind, m.color)}${tag(`${stNum(n.si)} ${st.name}`, GROUPC[st.group], 'ghost')}${tag(((DOM[n.dom] || {}).name || '') + ' · ' + ((TX.subs || {})[n.sub] || ''), DOMC[n.dom], 'ghost')}`)}
  <h2>${esc(n.name)}</h2><p class="en">${esc(n.en || '')}${n.oldName && n.oldName !== n.name ? ` · 原名“${esc(n.oldName)}”` : ''}</p>
  <p class="desc">${esc(n.desc || '')}</p>
  ${kpis([[`${n.year}${n.approx ? '±' : ''}`, n.isFuture ? '预期年份' : '出现年份'], [n.imp, '重要度（1 最高）'], [n.drugs.length, '药物'], [dzs.length, '疾病']])}
  ${n.evo ? `<div class="evo" style="--c:#47e3ec"><em>${esc(n.evo.era || '')}</em><p>${esc(n.evo.solved || '')}</p></div><div class="evo" style="--c:#f0b45a"><em>局限</em><p>${esc(n.evo.limit || '')}</p></div>` : ''}
  ${tabs('t', [{ id: 'ov', name: '概览', html: `${dims ? sec('五维画像', dims) : ''}`
    + `${(n.micro || []).length ? sec('微观组件', n.micro.map(x => `<div class="subc"><b>${esc(x.name)}</b> <span class="c">${esc(x.cat || '')}</span><p>${esc(x.spec || '')}</p></div>`).join('')) : ''}`
    + `${n.sc && n.sc.note ? `<p class="note">供应链：${esc(n.sc.riskTag || '')} · ${esc(n.sc.note)}</p>` : ''}${sec('前置', chips(n.pi.map(chipT)))}${sec('后续', chips(n.ci.map(chipT)))}${sec('耦合', chips(n.syn.map(([o, lb]) => chip('t', o, ND[o].name, '#ff6ea7', `<span class="c">${esc(lb)}</span>`))))}` },
    { id: 'ev', name: '证据', html: researchBlock(n.research) },
    { id: 'dr', name: '药物与疾病', n: String(n.drugs.length), html: `${sec('用到它的药物', chips(byPhase(n.drugs).slice(0, 40).map(chipR)), n.drugs.length + ' 个')}${sec('疾病', chips(dzs.map(chipD)))}${sec('分型', chips(n.sbs.map(chipS)))}${corpus(n.cp)}` }])}
  ${''}
`;
}
function panelJourney(ji) {
  const j = JR[ji];
  return `${ptop(`${tag('研发路线', (MOD[j.mod] || {}).color)}${j.year ? tag(String(j.year), '#9fb3c8', 'ghost') : ''}`)}
  <h2>${esc(j.name)}</h2><p class="en">${esc(j.en || '')}</p>${j.tagline ? `<p class="desc">${esc(j.tagline)}</p>` : ''}
  <div class="btnrow"><button class="btn pri" data-j-start="${ji}">▶ 播放路线</button></div>
  <ol class="steps">${j.st.map((s, k) => `<li class="${S.journey && S.journey.k === k ? 'on' : ''}"><button data-j-step="${k}" data-j-of="${ji}"><b>${esc(s.k === 'g' ? '靶点 ' + (TG[s.i].sym || '') : ND[s.i].name)}</b><span>${esc(s.cap || '')}</span></button></li>`).join('')}</ol>`;
}

/* ---------- 权益交易与临床结果（公司、药物、疾病面板共用） ---------- */
const CUR = { USD: '美元', CNY: '元', RMB: '元', EUR: '欧元', JPY: '日元' };
const trimN = v => String(+(+v).toFixed(2));
const money = (v, cur) => (v == null ? '' : (v >= 100 ? trimN(v / 100) + ' 亿' : trimN(v * 100) + ' 万') + (CUR[cur || 'USD'] || cur || ''));
const fmtV = v => (v == null ? '—' : Math.abs(v) >= 1000 ? Math.round(v).toLocaleString('en-US') : trimN(v));
const unitOf = u => (u === 'mo' ? ' 个月' : u === '%' ? '%' : u === 'pp' ? ' 个百分点' : u ? ' ' + u : '');
const terrTags = d => (d.territory || []).map(t => tag((TERR[t] || {}).name || t, '#9fc4ff', 'ghost')).join('');
const rightBadges = d => `<span class="rts">${(TX.rightkinds || []).map(k => `<b class="${(d.rights || []).includes(k.id) ? 'on' : ''}">${esc(k.name)}</b>`).join('')}</span>`;
const srcLinks = list => { const h = (list || []).map(srcLink).join(''); return h ? `<div class="links">${h}</div>` : ''; };
/* 一笔交易；from = 站在哪家公司看（引进 / 授出），没有就只写出让方 → 受让方 */
function dealCard(n, from) {
  const d = DL[n], st = DSTAT[d.status] || {}, ty = DTYPE[d.type] || {};
  const dir = from == null ? '' : from === d.b ? '<span class="dir in">← 引进</span>' : '<span class="dir out">授出 →</span>';
  const other = from == null ? `${d.a >= 0 ? chipC(d.a, '出让') : esc(d.licensor)}<span class="arr">→</span>${d.b >= 0 ? chipC(d.b, '受让') : esc(d.licensee)}` : (from === d.b ? (d.a >= 0 ? chipC(d.a) : esc(d.licensor)) : (d.b >= 0 ? chipC(d.b) : esc(d.licensee)));
  const m = [d.upfront != null && `首付款 <b>${money(d.upfront, d.currency)}</b>`, d.milestones != null && `里程碑最高 <b>${money(d.milestones, d.currency)}</b>`, d.royalty && `分成 ${esc(d.royalty)}`, d.equity && esc(d.equity)].filter(Boolean);
  return `<div class="deal st-${esc(d.status)}"><div class="hd">${dir}${other}${tag(ty.name || d.type, '#c3a6ff')}${d.status !== 'active' ? tag(st.name || d.status, d.status === 'terminated' ? '#8b98a8' : '#ffcc4d') : ''}<span class="dt num">${esc(d.date || '')}</span></div>
    <div class="ln"><em>地区</em>${terrTags(d)}</div><div class="ln"><em>受让方拿到</em>${rightBadges(d)}</div>
    ${m.length ? `<div class="money">${m.join(' · ')}</div>` : ''}${d.note ? `<p class="note">${esc(d.note)}</p>` : ''}${srcLinks(d.sources)}
    <p class="conf">可信度 ${esc(d.conf || 'C')}${d.by ? ' · ' + esc(d.by) : ''}${d.checked ? ' · ' + esc(d.checked) : ''}</p></div>`;
}
/* 按药物分组列交易 */
function dealsByDrug(ns, from) {
  const g = {}; ns.forEach(n => { const k = DL[n].q; (g[k] = g[k] || []).push(n); });
  return Object.keys(g).map(Number).sort((a, b) => (a >= 0 ? phaseRank(DR[a]) : 9) - (b >= 0 ? phaseRank(DR[b]) : 9)).map(q => `<div class="dg">${q >= 0 ? `<div class="dg-h">${chipR(q)}${DR[q].co.filter(x => x.role === '原研').map(x => `<span class="c">原研 ${esc(CO[x.c].name)}</span>`).join('')}</div>` : ''}${g[q].sort((a, b) => String(DL[b].date || '').localeCompare(String(DL[a].date || ''))).map(n => dealCard(n, from)).join('')}</div>`).join('');
}
/* 公司参与但还没有交易明细的合作关系（来自药物的公司角色） */
function pendingPairs(c) {
  const out = [];
  CO[c].dr.forEach(q => {
    const mine = CO[c].role[q], others = DR[q].co.filter(x => x.c !== c);
    others.forEach(x => {
      if (mine === '原研' && x.role === '原研') return;
      if (mine !== '原研' && x.role !== '原研') return;
      const has = DR[q].dl.some(n => { const d = DL[n]; return (d.a === c && d.b === x.c) || (d.b === c && d.a === x.c); });
      if (!has) out.push([q, x.c, mine === '原研' ? x.role : mine]);
    });
  });
  return out;
}
const trialTitle = t => `${esc(t.name)}${t.nct ? ` <span class="num nct">${esc(t.nct)}</span>` : ''}`;
const trialWhere = t => [t.b >= 0 ? SB[t.b].name : t.d >= 0 ? D[t.d].name : t.xi >= 0 ? X[t.xi].name : t.dis, (SETG[t.setting] || {}).name].filter(Boolean).join(' · ');
const armsText = t => [t.q >= 0 ? DR[t.q].name : t.drug, ...t.pq.map(p => DR[p].name)].join(' + ');
const epLine = e => { const ab = e.arm != null ? `${fmtV(e.arm)}${e.control != null ? ' vs ' + fmtV(e.control) : ''}${unitOf(e.unit)}` : ''; const hr = e.hr != null ? `HR ${trimN(e.hr)}${e.ci_lo != null ? `（${trimN(e.ci_lo)}–${trimN(e.ci_hi)}）` : ''}` : ''; return [ab, hr, e.p ? 'p ' + esc(e.p) : ''].filter(Boolean).join(' · '); };
function trialCard(n, opt = {}) {
  const t = TRL[n], ts = TSTAT[t.status] || {};
  const eps = t.eps.length ? `<ul class="eps">${t.eps.map(e => `<li><b>${esc(e.name)}</b>${e.primary ? '<span class="pri">主要</span>' : ''} <span class="num">${epLine(e)}</span>${e.note ? `<small>${esc(e.note)}</small>` : ''}</li>`).join('')}</ul>` : '<p class="note">结果待补。</p>';
  return `<div class="trc"><div class="hd"><b>${trialTitle(t)}</b>${tag(ts.name || t.status, ts.color)}${tag((TPH[t.phase] || {}).name || t.phase, '#9fb3c8', 'ghost')}<span class="dt num">${esc(t.readout || '')}</span></div>
    <div class="ln"><em>试验药</em>${esc(armsText(t))}${t.comparator ? `<span class="vs">对照 ${esc(t.comparator)}</span>` : ''}</div>
    <div class="ln"><em>人群</em>${esc(trialWhere(t))}${t.n ? ` · <span class="num">n=${t.n}</span>` : ''}${t.design ? ' · ' + esc(t.design) : ''}</div>
    ${eps}${t.note && t.by !== 'seed' ? `<p class="note">${esc(t.note)}</p>` : ''}${opt.src === false ? '' : srcLinks(t.sources)}</div>`;
}
/* 同类比较：同一疾病、分型、治疗线、终点的试验排在一起；HR 用对数刻度的森林图，绝对值用条形（白线 = 对照组） */
function compareRows(grp, ep, focus) {
  const E = EPI[epKey(ep)] || { name: ep, better: 'high' }, low = E.better === 'low';
  const rows = (TGRP[grp] || []).map(n => ({ n, t: TRL[n], e: TRL[n].eps.find(e => epKey(e.name) === epKey(ep)) })).filter(x => x.e && (x.e.hr != null || x.e.arm != null));
  if (!rows.length) return '';
  const lab = x => `<span class="nm"><b>${esc(x.t.name)}</b><small>${esc(armsText(x.t))}${x.t.comparator ? ' vs ' + esc(x.t.comparator) : ''}</small></span>`;
  const isOn = x => focus && focus(x.t, x.n);
  let h = '';
  const hrs = rows.filter(x => x.e.hr != null).sort((a, b) => a.e.hr - b.e.hr);
  if (hrs.length) {
    const lo = Math.min(0.2, ...hrs.map(x => x.e.ci_lo ?? x.e.hr)), hi = Math.max(1.25, ...hrs.map(x => x.e.ci_hi ?? x.e.hr));
    const X0 = Math.log(lo * 0.92), X1 = Math.log(hi * 1.08), px = v => `${(100 * (Math.log(v) - X0) / (X1 - X0)).toFixed(2)}%`;
    const ticks = [0.25, 0.5, 0.75, 1, 1.5, 2].filter(v => v >= lo * 0.92 && v <= hi * 1.08);
    h += `<div class="cmp-h">风险比 HR（越靠左越好，竖线 = 1，横线 = 95% 置信区间）</div>` + hrs.map(x => `<div class="cmp-row${isOn(x) ? ' on' : ''}" style="--c:${isOn(x) ? '#f0b45a' : '#6fa8ff'}">${lab(x)}<span class="trk"><i class="ax"></i><i class="ref" style="left:${px(1)}"></i>${x.e.ci_lo != null ? `<i class="ci" style="left:${px(x.e.ci_lo)};width:calc(${px(x.e.ci_hi)} - ${px(x.e.ci_lo)})"></i>` : ''}<i class="pt" style="left:${px(x.e.hr)}"></i></span><span class="v">${trimN(x.e.hr)}</span></div>`).join('')
      + `<div class="cmp-ax"><span></span><span class="s">${ticks.map(v => `<em style="left:${px(v)}">${v}</em>`).join('')}</span><span></span></div>`;
  }
  const abs = rows.filter(x => x.e.arm != null).sort((a, b) => (low ? a.e.arm - b.e.arm : b.e.arm - a.e.arm));
  if (abs.length) {
    const mag = v => Math.abs(v), mx = Math.max(...abs.flatMap(x => [mag(x.e.arm), x.e.control != null ? mag(x.e.control) : 0])) || 1, w = v => `${(100 * mag(v) / mx).toFixed(2)}%`;
    const u = abs[0].e.unit;
    h += `<div class="cmp-h">${esc(E.name || ep)}${u ? `（${esc(unitOf(u).trim())}）` : ''}：条 = 试验组，白线 = 对照组${low ? '；数值越低越好' : ''}</div>` + abs.map(x => `<div class="cmp-row${isOn(x) ? ' on' : ''}" style="--c:${isOn(x) ? '#f0b45a' : '#6fa8ff'}">${lab(x)}<span class="trk"><i class="bar" style="left:0;width:${w(x.e.arm)}"></i>${x.e.control != null ? `<i class="ctl" style="left:${w(x.e.control)}"></i>` : ''}</span><span class="v">${fmtV(x.e.arm)}${x.e.control != null ? `<small>vs ${fmtV(x.e.control)}</small>` : ''}</span></div>`).join('');
  }
  /* 和同组最好的结果比：差多少（只描述，不排名） */
  const mine = rows.filter(isOn), notes = [];
  if (mine.length && rows.length > 1) {
    mine.forEach(x => {
      if (x.e.hr != null && hrs.length > 1) { const best = hrs[0]; notes.push(best.n === x.n ? `${esc(x.t.name)} 的 HR 是同组最低的。` : `${esc(x.t.name)} 的 HR ${trimN(x.e.hr)}，同组最低是 ${esc(best.t.name)}（${trimN(best.e.hr)}）。`); }
      if (x.e.arm != null && abs.length > 1) { const best = abs[0], d = Math.abs(best.e.arm - x.e.arm); notes.push(best.n === x.n ? `${esc(x.t.name)} 的${esc(E.name || ep)}是同组最好的。` : `${esc(x.t.name)} 与同组最好的 ${esc(best.t.name)} 相差 ${trimN(d)}${esc(unitOf(x.e.unit))}。`); }
    });
  }
  const comps = uniq(rows.map(x => x.t.comparator).filter(Boolean));
  if (comps.length > 1) notes.push(`对照组不同（${comps.map(esc).join(' / ')}），跨试验比较只作参考，不能直接排名。`);
  return h + (notes.length ? `<div class="cmp-n">${notes.map(x => `<p>${x}</p>`).join('')}</div>` : '');
}
const grpName = grp => { const [dis, sub, st] = grp.split('|'); const sb = sub && IDX.s.has(sub) ? SB[IDX.s.get(sub)].name : '', dn = IDX.d.has(dis) ? D[IDX.d.get(dis)].name : IDX.x.has(dis) ? X[IDX.x.get(dis)].name : dis; return [sb || dn, (SETG[st] || {}).name].filter(Boolean).join(' · '); };
/* 一组试验里所有有结果的终点；主要终点在前 */
function groupEps(grp) {
  const c = {}; (TGRP[grp] || []).forEach(n => TRL[n].eps.forEach(e => { if (e.hr == null && e.arm == null) return; const k = epKey(e.name); c[k] = c[k] || { name: e.name, n: 0, pri: 0 }; c[k].n++; if (e.primary) c[k].pri++; }));
  return Object.values(c).sort((a, b) => b.pri - a.pri || b.n - a.n);
}
function compareBlock(grps, focus, title) {
  const html = grps.map(g => { const eps = groupEps(g); if (!eps.length) return ''; const nT = (TGRP[g] || []).filter(n => TRL[n].eps.length).length;
    return `<details class="cmp"${focus && (TGRP[g] || []).some(n => focus(TRL[n], n)) ? ' open' : ''}><summary><b>${esc(grpName(g))}</b><small>${nT} 项有结果 · ${(TGRP[g] || []).length} 项试验</small></summary>${eps.map(e => `<div class="cmp-ep"><em>${esc(e.name)}</em>${compareRows(g, e.name, focus)}</div>`).join('')}</details>`; }).join('');
  return html ? sec(title || '同类比较', html + '<p class="note">同类 = 同一疾病、分型、治疗线、同一终点。金色是当前对象的试验。不同试验的人群、对照与分析时间不同，数值只能并排看，不能直接排名。</p>') : '';
}
function trialsPane(ns, focus, opt = {}) {
  if (!ns.length) return '';
  const sorted = ns.slice().sort((a, b) => (TRL[b].eps.length > 0) - (TRL[a].eps.length > 0) || String(TRL[b].readout || '').localeCompare(String(TRL[a].readout || '')));
  const withRes = sorted.filter(n => TRL[n].eps.length), pending = sorted.filter(n => !TRL[n].eps.length);
  const grps = uniq(withRes.map(n => TRL[n].grp));
  return compareBlock(grps, focus, opt.title)
    + sec('关键试验结果', (withRes.slice(0, 4).map(n => trialCard(n)).join('') || '<p class="note">还没有结构化的结果。</p>') + (withRes.length > 4 ? `<details class="more"><summary>再看 ${withRes.length - 4} 项</summary>${withRes.slice(4).map(n => trialCard(n)).join('')}</details>` : ''), `${withRes.length} 项`)
    + (pending.length ? sec('结果待补的试验', `<details class="more"><summary>展开 ${pending.length} 项</summary><div class="pend">${pending.map(n => { const t = TRL[n]; return `<span class="pt2"><b>${esc(t.name)}</b><small>${esc(armsText(t))} · ${esc(trialWhere(t))}</small></span>`; }).join('')}</div></details><p class="note">这些试验名来自适应证记录。结果用 python3 pyr.py brief-trials 生成调研任务书，再用 import-trials 导入。</p>`, `${pending.length} 项`) : '');
}

/* ---------- 公司面板 ---------- */
const PCOL = [['approved', '已上市'], ['late', '申报 / III 期'], ['p2', 'II 期'], ['early', 'I 期 / 临床前'], ['off', '授出 / 终止']];
const pcolOf = r => ({ approved: 'approved', filed: 'late', p3: 'late', p2: 'p2', p1: 'early', preclin: 'early', out: 'off', stopped: 'off' }[r.phase] || 'early');
const PCOLC = { approved: PHC.approved, late: PHC.p3, p2: PHC.p2, early: PHC.p1, off: PHC.stopped };
function coPipeline(c) {
  const o = CO[c], areas = uniq(o.dr.map(q => DR[q].area || '_'));
  const ord = a => (a === '_' ? 99 : AREAI.get(a) ?? 98);
  areas.sort((a, b) => ord(a) - ord(b));
  const cell = (a, k) => o.dr.filter(q => (DR[q].area || '_') === a && pcolOf(DR[q]) === k);
  const head = `<tr><th></th>${PCOL.map(([k, n]) => `<th style="color:${PCOLC[k]}">${esc(n)}</th>`).join('')}</tr>`;
  const body = areas.map(a => `<tr><th class="rh" style="--c:${a === '_' ? '#9fb3c8' : AREAC[AREAI.get(a) || 0]}">${esc(a === '_' ? '未归领域' : (AREA[a] || {}).name || a)}</th>${PCOL.map(([k]) => { const l = cell(a, k); return `<td>${l.length ? `<button class="cell" data-cpl="${c}|${a}|${k}" style="--h:${Math.min(0.55, 0.12 + l.length * 0.07)}"><b>${l.length}</b></button>` : '<span class="cell empty"></span>'}</td>`; }).join('')}</tr>`).join('');
  const k0 = S.cpl && S.cpl.c === c ? S.cpl : null;
  return `<div class="tbl-w"><table class="mx cpl">${head}${body}</table></div><div class="cpl-d" id="cpl-${c}">${k0 ? cplDetail(c, k0.a, k0.k) : '<p class="note">点格子看具体药物。</p>'}</div>`;
}
function cplDetail(c, a, k) {
  const o = CO[c], l = byPhase(o.dr.filter(q => (DR[q].area || '_') === a && pcolOf(DR[q]) === k));
  return `<div class="sub">${esc(a === '_' ? '未归领域' : (AREA[a] || {}).name || a)} · ${esc((PCOL.find(x => x[0] === k) || [])[1] || '')}</div>${chips(l.map(q => chipR(q) ))}${l.map(q => { const r = DR[q], role = o.role[q]; return role && role !== '原研' ? `<p class="note">${esc(r.name)}：${esc(role)}</p>` : ''; }).join('')}`;
}
/* ---------- 公司管线（来自公司自己的披露）：领域 × 阶段的格子、按资产的清单、每期变化、来源 ---------- */
const phName = ph => (PHASE[ph] || {}).name || ph;
const areaName = a => (a === '_' ? '未归领域' : (AREA[a] || {}).name || a);
const areaCol = a => (a === '_' ? '#9fb3c8' : AREAC[AREAI.get(a) || 0]);
const ppLive = c => CO[c].pp.filter(n => PP[n].on);
const ppAreas = list => uniq(list.map(n => PP[n].areaId || '_')).sort((a, b) => (a === '_' ? 99 : AREAI.get(a) ?? 98) - (b === '_' ? 99 : AREAI.get(b) ?? 98));
function ppAssets(list) {
  const m = new Map();
  list.forEach(n => { const p = PP[n]; if (!m.has(p.ak)) m.set(p.ak, { k: p.ak, name: PPN.get(p.co + '|' + p.ak) || p.asset, q: -1, items: [] }); const a = m.get(p.ak); a.items.push(n); if (p.q >= 0) a.q = p.q; });
  m.forEach(a => { a.best = Math.max(...a.items.map(n => PP[n].pi)); const ac = {}; a.items.forEach(n => { const x = PP[n].areaId || '_'; ac[x] = (ac[x] || 0) + 1; }); a.area = Object.keys(ac).sort((x, y) => ac[y] - ac[x])[0]; });
  return [...m.values()].sort((x, y) => y.best - x.best || x.name.localeCompare(y.name));
}
const ppHist = p => (p.hist || []).length > 1 ? p.hist.filter((h, i, a) => !i || h[1] !== a[i - 1][1]).map(h => `${esc(String(h[0]).slice(0, 7))} ${esc(phName(h[1]))}`).join(' → ') : '';
const ppItem = n => { const p = PP[n], hs = ppHist(p), extra = [...(p.regions || []), ...(p.trials || []).map(t => '试验 ' + t), ...(p.combos || []).map(c => '联用 ' + c)];
  return `<li class="ppi${p.on ? '' : ' off'}"><span class="ph" style="--c:${PHC[p.phase] || '#9fb3c8'}">${esc(phName(p.phase))}</span><span class="ind">${esc(p.ind)}${extra.length ? ` <em>${esc(extra.slice(0, 4).join(' · '))}</em>` : ''}</span>${hs && hs.includes('→') ? `<small>${hs}</small>` : ''}${p.on ? '' : `<small>${esc(STN[p.status] || p.status)}（${esc(p.since || '')}）</small>`}</li>`; };
const ppAlias = a => ((PA.get(a.k) || {}).names || []).map(x => x[0]).filter(x => x !== a.name);
const ppAssetCard = (a, open) => { const al = ppAlias(a);
  return `<details class="ppa"${open ? ' open' : ''} style="--c:${PHC[PP_PH[a.best]] || '#9fb3c8'}"><summary><b>${esc(a.name)}</b>${al.length ? `<i class="al">${esc(al.slice(0, 4).join(' / '))}</i>` : ''}${a.q >= 0 ? `<button class="chip mini" data-k="r" data-i="${a.q}" title="在金字塔里看这个药物" style="--c:${(MOD[DR[a.q].mod] || {}).color}"><i></i>金字塔</button>` : ''}<span class="r">${esc(phName(PP_PH[a.best]))}${a.items.length > 1 ? ` · ${a.items.length} 个适应证` : ''}</span></summary><ul>${a.items.slice().sort((x, y) => PP[y].pi - PP[x].pi).map(ppItem).join('')}</ul></details>`; };
function ppBoard(c, big) {
  const live = ppLive(c), areas = ppAreas(live), cols = PP_PH.filter(ph => live.some(n => PP[n].phase === ph));
  if (big && innerWidth < 720) {          /* 窄屏：按阶段分组列资产，不用横向滚动的大表 */
    return cols.slice().reverse().map(ph => { const as = ppAssets(live.filter(n => PP[n].phase === ph));
      return `<div class="sub" style="color:${PHC[ph]}">${esc(phName(ph))}<span class="r">${as.length} 个资产</span></div><div class="ppwrap">${as.map(x => `<button class="ppchip${S.cpa === x.k ? ' on' : ''}" data-cpa="${esc(x.k)}" style="--c:${areaCol(x.area)}">${esc(short(x.name, 30))}${x.items.length > 1 ? `<small>${x.items.length}</small>` : ''}</button>`).join('')}</div>`; }).join('');
  }
  const sel = S.ppc && S.ppc.c === c ? S.ppc : null;
  const head = `<tr><th></th>${cols.map(ph => `<th style="color:${PHC[ph]}">${esc(phName(ph))}</th>`).join('')}</tr>`;
  const body = areas.map(a => `<tr><th class="rh" style="--c:${areaCol(a)}">${esc(areaName(a))}</th>${cols.map(ph => {
    const l = live.filter(n => (PP[n].areaId || '_') === a && PP[n].phase === ph);
    if (!l.length) return '<td><span class="cell empty"></span></td>';
    if (big) { const as = ppAssets(l); return `<td class="ppcell"><div>${as.map(x => `<button class="ppchip${S.cpa === x.k ? ' on' : ''}" data-cpa="${esc(x.k)}" style="--c:${PHC[ph]}">${esc(short(x.name, 26))}${x.items.length > 1 ? `<small>${x.items.length}</small>` : ''}</button>`).join('')}</div></td>`; }
    const on = sel && sel.a === a && sel.ph === ph;
    return `<td><button class="cell${on ? ' on' : ''}" data-ppc="${c}|${a}|${ph}" style="--h:${Math.min(0.55, 0.12 + l.length * 0.05)}"><b>${l.length}</b></button></td>`; }).join('')}</tr>`).join('');
  return `<div class="tbl-w"><table class="mx cpl${big ? ' ppbig' : ''}">${head}${body}</table></div>`;
}
function ppCellDetail(c, a, ph) {
  const l = ppLive(c).filter(n => (PP[n].areaId || '_') === a && PP[n].phase === ph);
  return `<div class="sub">${esc(areaName(a))} · ${esc(phName(ph))}</div>${ppAssets(l).map(x => ppAssetCard(x, true)).join('')}`;
}
function ppPeriods(c) {
  const by = {}; CO[c].pc.forEach(n => { const x = PCH[n]; (by[x.as_of] = by[x.as_of] || []).push(n); });
  return Object.keys(by).sort().reverse().map(d => ({ d, l: by[d] }));
}
const ppSrc = u => (u ? `<a class="src" href="${esc(u)}" target="_blank" rel="noopener">原文 ↗</a>` : '');
function ppChangeRow(n) {
  const x = PCH[n];
  if (x.kind === 'event') return `<li class="pch"><span class="k" style="--c:${EVC[x.event] || '#9fb3c8'}">${esc(EVN[x.event] || x.event)}</span><b>${esc(x.asset)}</b>${x.ind ? ` · ${esc(short(x.ind, 70))}` : ''}${x.region ? ` <em>${esc(x.region)}</em>` : ''}${x.note ? `<small>${esc(x.note)}</small>` : ''}${ppSrc(x.src)}</li>`;
  const mv = x.from || x.to ? ` <span class="mv">${x.from ? esc(phName(x.from)) : ''}${x.from && x.to ? ' → ' : ''}${x.to ? esc(phName(x.to)) : ''}</span>` : '';
  return `<li class="pch"><span class="k" style="--c:${CHC[x.kind] || '#9fb3c8'}">${esc(CHN[x.kind] || x.kind)}</span><b>${esc(x.asset || '')}</b>${x.ind ? ` · ${esc(short(x.ind, 70))}` : ''}${mv}${ppSrc(x.src)}</li>`;
}
function ppChanges(c, nPeriods) {
  const ps = ppPeriods(c).slice(0, nPeriods);
  if (!ps.length) return '<p class="note">还没有记录到变化：第一次导入的那一期只建清单，之后每一期和上一期比。</p>';
  const ord = { approval: 0, filing: 1, 'readout+': 2, 'readout-': 3, stop: 4, start: 5, other: 6 };
  return ps.map(({ d, l }) => { const ev = l.filter(n => PCH[n].kind === 'event').sort((a, b) => (ord[PCH[a].event] ?? 9) - (ord[PCH[b].event] ?? 9)), ch = l.filter(n => PCH[n].kind !== 'event');
    return `<div class="sub">${esc(d)}<span class="r">${ch.length ? `清单变化 ${ch.length}` : ''}${ch.length && ev.length ? ' · ' : ''}${ev.length ? `研发事件 ${ev.length}` : ''}</span></div><ul class="pchs">${[...ch, ...ev].map(ppChangeRow).join('')}</ul>`; }).join('');
}
function ppSources(c) {
  const m = new Map();
  CO[c].pp.forEach(n => { const s = PP[n].src || {}; if (s.url && !m.has(s.url)) m.set(s.url, s); });
  CO[c].pc.forEach(n => { const x = PCH[n]; if (x.src && !m.has(x.src)) m.set(x.src, { url: x.src, date: x.as_of, title: '业绩公告' }); });
  const kind = { sec: '美国证监会申报', company: '公司管线文件', report: '定期报告', ctgov: '试验登记', manual: '对话告知' };
  return `<ul class="pts">${[...m.values()].sort((a, b) => String(b.date).localeCompare(String(a.date))).map(s => `<li><a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title || s.url)}</a> <span class="num">${esc(s.date || '')}</span>${s.kind ? ` <small>${esc(kind[s.kind] || s.kind)}</small>` : ''}</li>`).join('')}</ul>`;
}
function ppKpis(c) {
  const live = ppLive(c), as = ppAssets(live), late = live.filter(n => PP[n].pi >= 3).length, last = ppPeriods(c)[0];
  return kpis([[as.length, '在研与上市资产'], [live.length, '资产 × 适应证', '#f0b45a'], [late, 'III 期及以后', PHC.p3], [last ? last.l.length : 0, last ? `最近一期变化（${last.d}）` : '最近一期变化', '#6fe0a8']]);
}
function panePipe(c) {
  const o = CO[c], live = ppLive(c);
  const sel = S.ppc && S.ppc.c === c ? S.ppc : null;
  const upd = uniq(live.map(n => PP[n].last).filter(Boolean)).sort().pop();
  const nAs = ppAssets(live).length, late = live.filter(n => PP[n].pi >= 3).length;
  return `<p class="note">公司披露的管线：${nAs} 个资产、${live.length} 条（资产 × 适应证），III 期及以后 ${late} 条。</p><div class="btnrow"><a class="btn pri" href="#pl-${esc(o.id)}">打开公司管线页 ↗</a></div>`
    + sec('本期变化', ppChanges(c, 1), '公司披露')
    + sec('管线：领域 × 阶段', ppBoard(c, false) + `<div class="cpl-d" id="ppd-${c}">${sel ? ppCellDetail(c, sel.a, sel.ph) : '<p class="note">点格子看具体资产和适应证。</p>'}</div>`, upd ? `截至 ${upd}` : '')
    + sec('来源', ppSources(c))
    + `<p class="note">管线条目来自公司自己的披露（年报、季报、公司管线文件），每期整份导入，自动比出新进入、推进、移出；业绩公告里的获批、递交、读出、终止记为研发事件。标“金字塔”的资产在三维里有对应的药物。</p>`;
}

/* ---------- 公司管线页：#pl-<公司 id>，整页显示一家公司的管线，可单独分享 ---------- */
function renderCPage() {
  const el = $('#cpage'); if (!el) return;
  const c = S.cp; if (c == null) { el.hidden = true; document.body.classList.remove('cp-on'); return; }
  const o = CO[c], live = ppLive(c), q = (S.cpq || '').trim().toLowerCase();
  const as = ppAssets(live), pick = S.cpa ? as.find(a => a.k === S.cpa) : null;
  const hits = q ? as.filter(a => (a.name + ' ' + a.items.map(n => PP[n].ind + ' ' + (PP[n].mech || '') + ' ' + (PP[n].code || '')).join(' ')).toLowerCase().includes(q)) : null;
  const reg = (CREG[o.region] || {}).name;
  el.innerHTML = `<div class="cp-top"><button class="btn" data-act="cpage-close">← 回到金字塔</button><div class="cp-h"><h1>${esc(o.name)}</h1>${o.en && o.en !== o.name ? `<span class="en">${esc(o.en)}</span>` : ''}${reg ? tag(reg, '#9fb3c8', 'ghost') : ''}${tag('公司管线', '#6fe0a8', 'ghost')}</div>${dashLink(c)}</div>
  ${live.length ? ppKpis(c) : ''}
  <div class="cp-grid"><div class="cp-main">
    ${live.length ? sec('管线：领域 × 阶段', `<div class="cp-q"><input id="cpq" type="search" placeholder="在这家公司的管线里找药物、适应证、机制" value="${esc(S.cpq || '')}" autocomplete="off"></div>${hits ? (hits.length ? hits.map(a => ppAssetCard(a, true)).join('') : '<p class="note">没有找到。</p>') : ppBoard(c, true)}`, '点药物看适应证') : '<p class="note">这家公司还没有导入管线。</p>'}
    ${pick ? `<div class="cp-pick">${ppAssetCard(pick, true)}</div>` : ''}
    ${live.length && !hits ? sec('全部资产', `<div class="cp-list">${as.map(a => ppAssetCard(a, false)).join('')}</div>`, `${as.length} 个`) : ''}
  </div><aside class="cp-side">
    ${sec('每期变化', ppChanges(c, 4))}
    ${sec('来源', ppSources(c))}
    ${(() => { const gone = o.pp.filter(n => !PP[n].on); return gone.length ? sec('未再列出 / 已终止', `<ul class="pchs">${gone.map(n => `<li class="pch"><span class="k" style="--c:${CHC[PP[n].status] || '#9fb3c8'}">${esc(STN[PP[n].status] || PP[n].status)}</span><b>${esc(PPN.get(PP[n].co + '|' + PP[n].ak) || PP[n].asset)}</b> · ${esc(short(PP[n].ind, 60))} <small>${esc(PP[n].since || '')} · 原 ${esc(phName(PP[n].phase))}</small></li>`).join('')}</ul>`, `${gone.length} 条`) : ''; })()}
  </aside></div>`;
  el.hidden = false; document.body.classList.add('cp-on');
}
let cpW = innerWidth;
addEventListener('resize', () => { if (S.cp != null && (cpW < 720) !== (innerWidth < 720)) renderCPage(); cpW = innerWidth; });
function openCPage(c) { S.cp = c; S.cpa = null; S.cpq = ''; renderCPage(); try { history.replaceState(null, '', '#pl-' + CO[c].id); } catch (e) { } const el = $('#cpage'); if (el) el.scrollTop = 0; }
function closeCPage() { const c = S.cp; S.cp = null; renderCPage(); if (c != null) select('c', c); }

function panelCompany(c) {
  const o = CO[c], drs = byPhase(o.dr), pc = k => drs.filter(q => pcolOf(DR[q]) === k).length;
  const roles = {}; drs.forEach(q => { const r = o.role[q] || '—'; roles[r] = (roles[r] || 0) + 1; });
  const dIn = o.dl.filter(n => DL[n].b === c), dOut = o.dl.filter(n => DL[n].a === c);
  const trRes = o.tr.filter(n => TRL[n].eps.length);
  /* 概览：阶段条、治疗领域、涉及最多的疾病 */
  const tot = drs.length || 1;
  const pbar = `<div class="pbar">${PCOL.map(([k]) => pc(k) ? `<i style="width:${(100 * pc(k) / tot).toFixed(2)}%;background:${PCOLC[k]}" title="${esc(PCOL.find(x => x[0] === k)[1])} ${pc(k)}"></i>` : '').join('')}</div><div class="plg">${PCOL.map(([k, n]) => pc(k) ? `<span><i style="background:${PCOLC[k]}"></i>${esc(n)} <b class="num">${pc(k)}</b></span>` : '').join('')}</div>`;
  const ac = {}; drs.forEach(q => { const a = DR[q].area || '_'; ac[a] = (ac[a] || 0) + 1; });
  const amax = Math.max(1, ...Object.values(ac));
  const areaRows = Object.keys(ac).sort((a, b) => ac[b] - ac[a]).map(a => `<div class="arow2" style="--c:${a === '_' ? '#9fb3c8' : AREAC[AREAI.get(a) || 0]}"><span>${esc(a === '_' ? '未归领域' : (AREA[a] || {}).name || a)}</span><span class="t"><i style="width:${(100 * ac[a] / amax).toFixed(1)}%"></i></span><b class="num">${ac[a]}</b></div>`).join('');
  const dc = {}; drs.forEach(q => uniq(DR[q].indU.map(x => (x.s >= 0 ? (SB[x.s].di != null ? 'd' + SB[x.s].di : null) : x.d >= 0 ? 'd' + x.d : x.x >= 0 ? 'x' + x.x : null)).filter(Boolean)).forEach(k => { dc[k] = (dc[k] || 0) + 1; }));
  const topDis = Object.keys(dc).sort((a, b) => dc[b] - dc[a]).slice(0, 16).map(k => (k[0] === 'd' ? chip('d', +k.slice(1), D[+k.slice(1)].name, (GAP[D[+k.slice(1)].gap] || {}).color, `<span class="c">${dc[k]}</span>`) : chip('x', +k.slice(1), X[+k.slice(1)].name, AREAC[AREAI.get(X[+k.slice(1)].area) || 0], `<span class="c">${dc[k]}</span>`)));
  const paneOv = sec('研发阶段', pbar, `${drs.length} 个药物`) + sec('治疗领域', areaRows) + sec('涉及最多的疾病', chips(topDis), '数字 = 这家公司在该病上的药物数')
    + sec('药物角色', `<div class="plg">${Object.entries(roles).map(([r, n]) => `<span>${esc(r)} <b class="num">${n}</b></span>`).join('')}</div>`);
  const paneDr = sec('金字塔里的药物：领域 × 阶段', coPipeline(c)) + sec('全部药物', chips(drs.map(q => chipR(q))));
  const panePl = o.pp.length ? panePipe(c) : paneDr;
  const pend = pendingPairs(c);
  const paneRt = (o.dl.length ? `<div class="plg rt-sum"><span><i style="background:#9cc4ff"></i>引进 <b class="num">${dIn.length}</b></span><span><i style="background:var(--gold-2)"></i>授出 <b class="num">${dOut.length}</b></span><span>有效 <b class="num">${o.dl.filter(n => DL[n].status === 'active').length}</b></span><span>已终止 <b class="num">${o.dl.filter(n => DL[n].status === 'terminated').length}</b></span></div>` : '')
    + sec('权益交易', o.dl.length ? dealsByDrug(o.dl, c) : '<p class="note">还没有这家公司的交易记录。</p>', o.dl.length ? `${o.dl.length} 笔` : '')
    + (pend.length ? sec('已知合作、条款待补', `<ul class="pts">${pend.map(([q, x, role]) => `<li>${chipR(q)} 与 ${chipC(x)} · ${esc(role)}</li>`).join('')}</ul><p class="note">这些关系来自药物的公司角色，还没有地区、权益与金额。用 python3 pyr.py brief-deals ${esc(o.id)} 生成调研任务书。</p>`, `${pend.length} 项`) : '')
    + '<p class="note">“受让方拿到”是这笔交易里受让方获得的权益：研发（开发与注册）、生产、商业化（销售）。金额单位按公告原文的币种；里程碑是上限，不是已收到的钱。</p>';
  const paneCl = trialsPane(o.tr, t => o.dr.includes(t.q) || t.pq.some(p => o.dr.includes(p)), { title: '同类比较：这家公司的试验和同类放在一起' });
  const reg = (CREG[o.region] || {}).name, rt = (CROLE[o.roleType] || {}).name;
  return `${ptop(`${tag('公司', coColor(c))}${reg ? tag(reg, '#9fb3c8', 'ghost') : ''}${rt ? tag(rt, '#9fb3c8', 'ghost') : ''}${o.tracked ? tag('管线追踪', '#6fe0a8', 'ghost') : ''}`)}
  <h2>${esc(o.name)}</h2>${o.en && o.en !== o.name ? `<p class="en">${esc(o.en)}</p>` : ''}
  ${kpis([[drs.length, `药物 · 已上市 ${pc('approved')}`, '#f0b45a'], [pc('late') + pc('p2') + pc('early'), '在研', PHC.p3], [o.dl.length, '权益交易', '#c3a6ff'], [trRes.length, '有结果的试验', '#6fa8ff']])}
  ${dashLink(c) ? `<div class="btnrow">${dashLink(c)}</div>` : ''}
  <div class="btnrow solo"><button class="btn${S.solo ? ' on' : ''}" data-act="solo" aria-pressed="${S.solo}">${S.solo ? '✓ 只看这家公司' : '只看这家公司'}</button><span class="note">${S.solo ? '三维里其他点和背景线已隐去' : '其他点淡显'}</span></div>
  ${tabs('c', [{ id: 'ov', name: '概览', html: paneOv }, { id: 'pl', name: '管线', n: o.pp.length ? String(ppLive(c).length) : String(drs.length), html: panePl }, ...(o.pp.length ? [{ id: 'dr', name: '金字塔药物', n: String(drs.length), html: paneDr }] : []), { id: 'rt', name: '权益', n: o.dl.length ? String(o.dl.length) : '', html: paneRt }, { id: 'cl', name: '临床', n: o.tr.length ? String(o.tr.length) : '', html: paneCl || '<p class="note">还没有这家公司药物的试验记录。</p>' }])}
  <p class="note">点上方任何一个药物或疾病继续追踪；三维里亮着的是这家公司的全部药物，以及它们连到的靶点、疾病和技术。</p>`;
}
function panelHome() {
  const H = PYR.health || {};
  return `${ptop(tag('疾病金字塔', '#ffd98a'))}<h2>${esc(PYR.meta.title)}</h2><p class="desc">${esc(PYR.meta.subtitle)}：顶层是疾病，往下是分型、靶点、药物，再往下是发现、开发与临床、审评、制造，底座是流通、诊断与可及。点任何一个点，金线会一层层追到底。</p>
  ${kpis([[D.length + X.length, '疾病（含目录）'], [TG.length, '靶点'], [DR.length, '药物'], [ND.length, '技术与证据节点']])}
  ${sec('怎么读', `<ul class="pts"><li>同一层里，<b>横向</b>在上半部按治疗领域分列，在下半部按药物形态分区。</li><li>技术层里，<b>纵深</b>按阶段分带，同一带内越靠前越新。</li><li>菱形是证据节点（临床研究、研发问题），空心圆是还没填适应证的药物。</li>${IXS.length ? `<li>点药物看“适应证明细”：在哪些疾病、哪条治疗线、${esc(IXREG.map(g => g.name).join('和'))}各走到哪一步；点疾病看“一病多药”：每条治疗线上有哪些药。</li>` : ''}<li>底部时间轴可以回到任何一年，看当时已有哪些技术。</li></ul>`)}
  ${sec('研发路线', chips(JR.map((j, k) => chipJ(k))), JR.length + ' 条')}
  ${sec('数据健康度', `<ul class="health">${(H.items || []).map(x => `<li class="${x.level}"><b>${x.n}</b> ${esc(x.text)}</li>`).join('')}</ul><p class="note">构建于 ${esc(PYR.built)} · 数据版本 ${esc(PYR.meta.dataVersion || '')}。这些问题来自 python3 pyr.py check，维护时以它为准。</p>`)}`;
}
function renderPanel() {
  const el = $('#ledger'); let h = '';
  try {
    const s = S.sel;
    if (S.journey) h = panelJourney(S.journey.ji);
    else if (!s) h = panelHome();
    else h = { d: panelDisease, x: panelCatalog, s: panelSub, g: panelTarget, r: panelDrug, t: panelNode, c: panelCompany }[s.k](s.i);
  } catch (e) { console.error(e); h = `<h2>面板出错</h2><p class="desc">${esc(e.message)}</p>`; }
  const nav = S.sel || S.journey ? `<div class="lg-nav"><button class="btn" data-act="back">← 返回</button><button class="btn" data-act="home">总览</button>${S.sel && !S.journey ? hubBtn(S.sel.k, S.sel.i) : ''}</div>` : '';
  el.innerHTML = `<div class="lg">${nav}${h}</div>`; el.scrollTop = 0;
  syncLegend();
}
/* 图例：总览时展开；选中后自动收起成一个按钮，免得压住追踪线。用户手动点过就按用户的来 */
function syncLegend() {
  const open = S.legendUser != null ? S.legendUser : !(S.sel || S.journey);
  const lg = $('#legend'); if (!lg) return;
  lg.classList.toggle('mini', !open);
  const b = lg.querySelector('.lg-tg'); if (b) { b.textContent = open ? '收起图例' : '图例'; b.setAttribute('aria-expanded', String(open)); }
  if (typeof updateObstacles === 'function') requestAnimationFrame(updateObstacles);
}
function renderRail() {
  const el = $('#rail'), selK = S.sel ? S.sel.k + S.sel.i : '';
  const groups = (TX.gaps || []).map(g => {
    const ds = D.map((d, i) => [d, i]).filter(([d]) => d.gap === g.id);
    if (!ds.length) return '';
    return `<div class="gapgrp" style="--c:${g.color}"><span>${esc(g.name)}</span><small>${ds.length}</small></div>` + ds.map(([d, i]) => {
      const c = checksOf(d), si = STI.get(d.gapStage);
      return `<button class="row${selK === 'd' + i ? ' on' : ''}" data-k="d" data-i="${i}" style="--c:${g.color}"><span class="nm">${esc(d.name)}</span><span class="gs num">${stNum(si)} ${esc(STG[si].name)}</span><span class="meter" title="完整度 ${c.filter(Boolean).length} / 6">${c.map(v => `<i class="${v ? 'ok' : ''}"></i>`).join('')}</span></button>`;
    }).join('');
  }).join('');
  /* 按领域：深度疾病与疾病目录放在一起，右边数字 = 有适应证记录的药物数（没有记录时是关联药物数，灰色） */
  const areaHtml = TX.areas.map((a, ai) => {
    const items = [...D.map((d, i) => ({ k: 'd', i, o: d })), ...X.map((x, i) => ({ k: 'x', i, o: x }))].filter(it => it.o.area === a.id);
    if (!items.length) return '';
    const nIx = it => uniq(it.o.ixs.map(n => IXS[n].q)).length;
    items.sort((p, q) => (q.k === 'd') - (p.k === 'd') || nIx(q) - nIx(p) || q.o.dr.length - p.o.dr.length);
    const open = items.some(it => selK === it.k + it.i) || S.railArea === a.id;
    return `<details class="area-g" data-area="${a.id}"${open ? ' open' : ''} style="--c:${AREAC[ai]}"><summary><span>${esc(a.name)}</span><small>${items.length}</small></summary>${items.map(it => { const n = nIx(it); return `<button class="row arow${selK === it.k + it.i ? ' on' : ''}${it.k === 'd' ? ' deep' : ''}" data-k="${it.k}" data-i="${it.i}" style="--c:${AREAC[ai]}"><span class="nm">${esc(it.o.name)}</span><span class="gs num${n ? '' : ' dim'}">${n || it.o.dr.length || ''}</span></button>`; }).join('')}</details>`;
  }).join('');
  const jr = JR.map((j, k) => `<button class="row" data-j-start="${k}" style="--c:${(MOD[j.mod] || {}).color}"><span class="nm">▶ ${esc(j.name)}</span><span class="gs num">${j.year || ''}</span></button>`).join('');
  /* 按地区列公司：右边数字 = 药物数，紫点 = 有权益交易记录 */
  const coHtml = [...(TX.regions || []), { id: '', name: '其他' }].map(g => {
    const list = CO.map((o, i) => ({ o, i })).filter(x => (x.o.region || '') === g.id && x.o.dr.length).sort((a, b) => b.o.dr.length - a.o.dr.length);
    if (!list.length) return '';
    const open = list.some(x => selK === 'c' + x.i) || S.railCo === g.id || (S.railCo == null && g.id === (TX.regions || [{}])[0].id);
    return `<details class="area-g co-g" data-coreg="${g.id}"${open ? ' open' : ''} style="--c:#6fa8ff"><summary><span>${esc(g.name)}</span><small>${list.length}</small></summary>${list.map(x => `<button class="row arow${selK === 'c' + x.i ? ' on' : ''}${CO_LINK[x.o.id] ? ' deep' : ''}" data-k="c" data-i="${x.i}" style="--c:${coColor(x.i)}"><span class="nm">${esc(x.o.name)}${x.o.dl.length ? '<i class="dl-dot" title="有权益交易记录"></i>' : ''}</span><span class="gs num">${x.o.dr.length}</span></button>`).join('')}</details>`;
  }).join('');
  const nCo = CO.filter(o => o.dr.length).length;
  const T = [['gap', '按缺口', D.length], ['area', '按领域', D.length + X.length], ['co', '公司', nCo], ['jr', '路线', JR.length]];
  const body = { gap: `<p class="rail-note">${D.length} 种深度建模的疾病，按“缺口卡在哪”分组；右边 6 格是完整度。</p>${groups}`, area: `<p class="rail-note">全部 ${D.length + X.length} 种疾病。粗体是深度建模；数字 = 有适应证记录的药物数。</p>${areaHtml}`, jr: `<p class="rail-note">点一条路线，按时间一步步播放。</p>${jr}`, co: `<p class="rail-note">${nCo} 家公司，按地区分组；数字 = 药物数，粗体 = 已接入财务看板，紫点 = 有权益交易记录。</p>${coHtml}` }[S.railTab] || '';
  el.innerHTML = `<div class="rtabs" role="tablist">${T.map(([k, n, c]) => `<button role="tab" class="${S.railTab === k ? 'on' : ''}" aria-selected="${S.railTab === k}" data-rtab="${k}">${n}<small>${c}</small></button>`).join('')}</div>
    <div class="rbody">${body}</div>
    <div class="rfoot"><div class="rail-h"><b>显示</b></div>
    <div class="lens">${[['mod', '药物形态'], ['dom', '领域'], ['heat', '语料热度']].map(([k, n]) => `<button data-lens="${k}" class="${S.lens === k ? 'on' : ''}">${n}</button>`).join('')}</div>
    <div class="lens">${[['lite', '背景线精简'], ['full', '全部背景线']].map(([k, n]) => `<button data-bg="${k}" class="${S.bg === k ? 'on' : ''}">${n}</button>`).join('')}</div>
    <label class="tgl"><input type="checkbox" id="allLabels"${S.allLabels ? ' checked' : ''}> 显示全部标签</label></div>`;
}
function renderLegend() {
  const g = (TX.gaps || []).map(x => `<span class="k"><i style="background:${x.color}"></i>${esc(x.name)}</span>`).join('');
  const m = Object.values(MOD).map(x => `<span class="k"><i style="background:${x.color}"></i>${esc(x.name)}</span>`).join('');
  $('#legend').innerHTML = `<button class="lg-tg" data-legend type="button">图例</button><div class="row"><b>疾病</b>${g}</div><div class="row"><b>药物 · 技术</b>${m}</div><div class="row"><b>形状</b><span class="k"><i></i>点 = 实体</span><span class="k"><i class="hex"></i>六边形 = 分型</span><span class="k"><i class="dia"></i>菱形 = 靶点 / 证据节点</span><span class="k"><i class="ring"></i>空心 = 待补</span></div>`;
}

/* ---------- 搜索 ---------- */
let SIDX = null;
function bindSearch() {
  const q = $('#q'), box = $('#sres');
  const build = () => { SIDX = []; [['d', D, o => o.name + ' ' + (o.en || '')], ['x', X, o => o.name], ['s', SB, o => o.name + ' ' + (o.target || '')], ['g', TG, o => o.sym + ' ' + o.name], ['r', DR, o => o.name + ' ' + (o.en || '') + ' ' + (o.asset || '')], ['t', ND, o => o.name + ' ' + (o.en || '') + ' ' + (o.oldName || '')], ['j', JR, o => o.name + ' ' + (o.en || '')], ['c', CO, o => o.name + ' ' + (o.en || '') + ' ' + o.id]].forEach(([k, arr, f]) => arr.forEach((o, i) => SIDX.push({ k, i, n: o.name || o.sym, key: f(o).toLowerCase() }))); };
  const run = () => {
    if (!SIDX) build();
    const v = q.value.trim().toLowerCase(); if (!v) { box.hidden = true; return; }
    const hits = SIDX.filter(x => x.key.includes(v)).sort((a, b) => (a.n.toLowerCase().startsWith(v) ? 0 : 1) - (b.n.toLowerCase().startsWith(v) ? 0 : 1) || a.n.length - b.n.length).slice(0, 14);
    box.innerHTML = hits.length ? hits.map(h => `<button data-sk="${h.k}" data-si="${h.i}"><b>${esc(short(h.n, 26))}</b><small>${KN[h.k]}</small></button>`).join('') : '<div class="none">没有找到</div>';
    box.hidden = false;
  };
  q.addEventListener('input', run); q.addEventListener('focus', run);
  q.addEventListener('keydown', e => { if (e.key === 'Enter') { const b = $('button', box); if (b) b.click(); } if (e.key === 'Escape') { q.blur(); box.hidden = true; } });
  box.addEventListener('click', e => { const b = e.target.closest('button[data-sk]'); if (!b) return; box.hidden = true; q.value = ''; if (b.dataset.sk === 'j') { startJourney(+b.dataset.si); return; } select(b.dataset.sk, +b.dataset.si); });
  document.addEventListener('click', e => { if (!e.target.closest('.search')) box.hidden = true; });
}

/* ---------- 链接 #d-nsclc · #r-osimertinib · #s-nsclc~egfr · #j-imatinib ---------- */
const keyOf = (k, i) => ({ d: D, x: X, s: SB, g: TG, r: DR, t: ND, j: JR, c: CO }[k][i][k === 's' ? 'key' : 'id']);
function writeHash() { const s = S.sel; try { history.replaceState(null, '', s ? '#' + s.k + '-' + String(keyOf(s.k, s.i)).replace(/:/g, '~') : location.pathname + location.search); } catch (e) { } }
function readHash() {
  const pl = /^#pl-(.+)$/.exec(location.hash || '');
  if (pl) { const i = IDX.c.get(decodeURIComponent(pl[1])); if (i != null) { if (S.sel == null || S.sel.k !== 'c' || S.sel.i !== i) select('c', i, { noHist: true }); openCPage(i); } return; }
  if (S.cp != null) { S.cp = null; renderCPage(); }
  /* 兼容旧金字塔的 #v-pyramid--d-nsclc 写法 */
  const m = /^#(?:v-pyramid--)?([dxsgrtjc])-(.+)$/.exec(location.hash || ''); if (!m) return;
  const k = m[1]; let id = decodeURIComponent(m[2]).replace(/~/g, ':'), i = IDX[k] && IDX[k].get(id);
  /* 改过名的 id：按 data/aliases.json 跳到新 id，老链接不失效 */
  if (i == null) { const KK = { d: 'disease', x: 'catalog', s: 'subtype', g: 'target', r: 'drug', t: 'node', j: 'journey', c: 'company' }[k]; const nid = ((PYR.al || {})[KK] || {})[id]; if (nid) { id = nid; i = IDX[k].get(id); } }
  if (i == null) return;
  if (k === 'j') startJourney(i); else select(k, i);
}

/* ---------- 事件 ---------- */
function bindUI() {
  document.addEventListener('click', e => {
    const a = e.target.closest('[data-act]');
    if (a && a.dataset.act === 'solo') { S.solo = !S.solo; applyHighlight(TR); drawTrace(TR); const st = $('#ledger').scrollTop; renderPanel(); $('#ledger').scrollTop = st; return; }
    if (a && a.dataset.act === 'cpage-close') { closeCPage(); return; }
    if (a) { if (a.dataset.act === 'back') { const p = S.hist.pop(); if (S.journey) stopJourney(); else if (p) select(p.k, p.i, { noHist: true }); else select(null, null, { reset: true }); } else if (a.dataset.act === 'home') { S.hist = []; stopJourney(false); select(null, null, { reset: true }); } return; }
    const js = e.target.closest('[data-j-start]'); if (js) { startJourney(+js.dataset.jStart); return; }
    const jst = e.target.closest('[data-j-step]'); if (jst) { if (!S.journey) startJourney(+jst.dataset.jOf); S.journey.playing = false; goStep(+jst.dataset.jStep); return; }
    const jb = e.target.closest('[data-j]');
    if (jb && S.journey) { const v = jb.dataset.j; if (v === 'prev') { S.journey.playing = false; goStep(S.journey.k - 1); } else if (v === 'next') { S.journey.playing = false; goStep(S.journey.k + 1); } else if (v === 'play') { S.journey.playing = !S.journey.playing; goStep(S.journey.k); } else if (v === 'stop') stopJourney(); return; }
    const tb = e.target.closest('[data-tab]');
    if (tb) { const box = tb.closest('.lg') || document; S.tab[tb.dataset.tab] = tb.dataset.tid; saveView();
      box.querySelectorAll(`[data-tab="${tb.dataset.tab}"]`).forEach(b => { const on = b === tb; b.classList.toggle('on', on); b.setAttribute('aria-selected', String(on)); });
      box.querySelectorAll('[data-tabp]').forEach(p => { p.hidden = p.dataset.tabp !== tb.dataset.tid; }); return; }
    const rg = e.target.closest('[data-ixreg]'); if (rg) { S.ixReg = rg.dataset.ixreg; S.mx = {}; saveView(); const st = $('#ledger').scrollTop; renderPanel(); $('#ledger').scrollTop = st; return; }
    const cl = e.target.closest('[data-cell]');
    if (cl) { const gid = cl.dataset.cell; S.mx[gid] = cl.dataset.key; const box = $('#mxd-' + gid); if (box) box.innerHTML = cellDetail(gid, cl.dataset.key);
      cl.closest('table').querySelectorAll('.cell.on').forEach(c => c.classList.remove('on')); cl.classList.add('on'); return; }
    const cp = e.target.closest('[data-cpl]');
    if (cp) { const [c, a, k] = cp.dataset.cpl.split('|'); S.cpl = { c: +c, a, k }; const box = $('#cpl-' + c); if (box) box.innerHTML = cplDetail(+c, a, k);
      cp.closest('table').querySelectorAll('.cell.on').forEach(x => x.classList.remove('on')); cp.classList.add('on'); return; }
    const pc = e.target.closest('[data-ppc]');
    if (pc) { const [c, a, ph] = pc.dataset.ppc.split('|'); S.ppc = { c: +c, a, ph }; const box = $('#ppd-' + c); if (box) box.innerHTML = ppCellDetail(+c, a, ph);
      pc.closest('table').querySelectorAll('.cell.on').forEach(x => x.classList.remove('on')); pc.classList.add('on'); return; }
    const pa = e.target.closest('[data-cpa]'); if (pa) { S.cpa = S.cpa === pa.dataset.cpa ? null : pa.dataset.cpa; renderCPage(); const pk = $('.cp-pick'); if (pk) pk.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); return; }
    const rt = e.target.closest('[data-rtab]'); if (rt) { S.railTab = rt.dataset.rtab; saveView(); renderRail(); return; }
    const bgb = e.target.closest('[data-bg]'); if (bgb) { S.bg = bgb.dataset.bg; saveView(); buildEdges(); applyHighlight(TR); renderRail(); return; }
    if (e.target.closest('[data-legend]')) { S.legendUser = $('#legend').classList.contains('mini'); syncLegend(); return; }
    const ln = e.target.closest('[data-lens]'); if (ln) { S.lens = ln.dataset.lens; applyHighlight(TR); renderRail(); return; }
    const c = e.target.closest('[data-k][data-i]'); if (c && !e.target.closest('a')) { select(c.dataset.k, +c.dataset.i); return; }
    const era = e.target.closest('[data-era]'); if (era) { setYear(+era.dataset.era); return; }
  });
  document.addEventListener('input', e => { if (e.target.id === 'cpq') { S.cpq = e.target.value; const pos = e.target.selectionStart; renderCPage(); const i = $('#cpq'); if (i) { i.focus(); try { i.setSelectionRange(pos, pos); } catch (x) { } } } });
  document.addEventListener('change', e => { if (e.target.id === 'allLabels') { S.allLabels = e.target.checked; applyHighlight(TR); } });
  document.addEventListener('toggle', e => { const d = e.target; if (d.classList && d.classList.contains('area-g') && d.open) { if (d.dataset.coreg != null) S.railCo = d.dataset.coreg; else S.railArea = d.dataset.area; } }, true);
  $('#yr').addEventListener('input', e => setYear(+e.target.value));
  $('#play').addEventListener('click', playYears);
  $('#ledger').addEventListener('mouseover', e => { const c = e.target.closest('[data-k][data-i]'); if (c && G.ok) echo(c.dataset.k, +c.dataset.i); });
  $('#ledger').addEventListener('mouseleave', () => echo(null));
  $('#rail').addEventListener('mouseover', e => { const c = e.target.closest('[data-k][data-i]'); if (c && G.ok) echo(c.dataset.k, +c.dataset.i); });
  $('#rail').addEventListener('mouseleave', () => echo(null));
  window.addEventListener('keydown', e => {
    if (e.target.closest && e.target.closest('input')) return;
    if (e.key === 'Escape') { if (S.cp != null) closeCPage(); else if (S.journey) stopJourney(); else select(null, null, { reset: true }); }
    if (e.key === '/') { e.preventDefault(); $('#q').focus(); }
  });
  window.addEventListener('hashchange', readHash);
}
/* 在二维面板上悬停任一条目，三维里对应的点亮起光环 */
let echoOn = false;
function echo(k, i) {
  if (!G.ok) return;
  if (k == null || !POS[k]) { if (echoOn) { L.focus.setAlpha(() => 0); echoOn = false; G.animating--; } LBL.set(L.focusLbl, { on: false }); return; }
  const p = POS[k][i]; L.focus.setPos(0, p.x, p.y, p.z); L.focus.flushPos(); L.focus.setAlpha(() => 1.6);
  if (!echoOn) { echoOn = true; G.animating++; }
  const o = { d: D, x: X, s: SB, g: TG, r: DR, t: ND }[k][i];
  LBL.set(L.focusLbl, { pos: p.clone().add(V3(0, 5, 0)), html: esc(o.name || o.sym), on: true });
}
function updateObstacles() {
  const vp = $('#vp'); if (!vp) return; const vr = vp.getBoundingClientRect();
  G.obst = ['#legend', '#hud'].map(q => $(q)).filter(e => e && !e.hidden && e.offsetWidth).map(e => { const r = e.getBoundingClientRect(); return { x0: r.left - vr.left - 4, y0: r.top - vr.top - 3, x1: r.right - vr.left + 4, y1: r.bottom - vr.top + 3 }; });
  G.labelsDirty = true; invalidate();
}

/* ---------- 启动 ---------- */
function boot() {
  if (PYR.home) { const h = $('#homeLink'); if (h) { h.href = PYR.home; h.hidden = false; } }
  if (HUB.base) { const hb = $('#hubLink'); if (hb) { hb.href = HUB.base; hb.hidden = false; } }
  $('#hud-stat').textContent = `${D.length + X.length} 种疾病 · ${TG.length} 个靶点 · ${DR.length} 个药物 · ${CO.filter(o => o.dr.length).length} 家公司 · ${ND.length} 个技术与证据节点`;
  renderRail(); renderLegend(); bindSearch(); bindUI();
  const ok = initGL({ onHover, onClick, onResize: () => requestAnimationFrame(updateObstacles) });
  if (ok) {
    scene.add(starfield());
    buildFrame(); buildPoints(); buildEdges(); buildLabels();
    L.trace = null; L.flow = new FlowLayer(6); scene.add(L.flow.obj);
    L.focus = new PointLayer([{ x: 0, y: 0, z: 0, color: '#ffd98a', size: 12, alpha: 0, shape: 4 }], { order: 8 }); scene.add(L.focus.obj);
    L.focusLbl = LBL.add({ pos: V3(0, 0, 0), html: '', cls: 'echo', pri: 20, always: true, on: false });
    applyHighlight(null);
    const v = overviewView(); placeCam(V3(...v.target), v.yaw, v.pitch, v.dist);
  } else { $('#nogl').hidden = false; document.body.classList.add('no-gl'); }
  renderPanel();
  readHash();
  window.__ready = true;
}
boot();
