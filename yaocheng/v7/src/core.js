'use strict';
/* ===== core: data, indexes, helpers, render engine (on-demand), shader point layers, labels, picking ===== */
const DATA = JSON.parse(document.getElementById('DATA').textContent);
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const lerp = (a, b, t) => a + (b - a) * t;
const ease = t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches;
const MOBILE = matchMedia('(max-width: 900px)').matches;

/* ---------- indexes ---------- */
const by = (arr, k = 'id') => Object.fromEntries(arr.map(x => [x[k], x]));
const LANES = DATA.lanes, LANE = by(LANES);
const BANDS = DATA.bands, BAND_OF = {}; BANDS.forEach(b => b.st.forEach(s => BAND_OF[s] = b.id));
const TECHS = DATA.techs, TECH = by(TECHS);
const MATS = DATA.mats, MAT = by(MATS);
const COS = DATA.cos, CO = by(COS);
const DRUGS = DATA.drugs, DRUG = by(DRUGS);
const DOS = DATA.dossiers;
const PEOPLE = by(DATA.people);
const REGS = DATA.regs, REG = by(REGS);
const ARTS = DATA.articles, ART = by(ARTS);
const FRAMES = DATA.frames, FRAME = by(FRAMES);
const FAM = by(DATA.fam);
const DET = DATA.detail;
const TIER = DATA.tier;
const STAGE_NAME = DATA.stageName;
// reverse: material -> companies, company -> relations, drug -> techs, tech -> companies (owners)
const REL_OF = {}; DATA.rels.forEach((r, i) => { r.i = i; (REL_OF[r.a] = REL_OF[r.a] || []).push(r); (REL_OF[r.b] = REL_OF[r.b] || []).push(r); });
const TECH_COS = {}; COS.forEach(c => (c.dr || []).forEach(d => (DRUG[d].techs || []).forEach(t => { (TECH_COS[t] = TECH_COS[t] || new Set()).add(c.id); })));
const PEOPLE_OF = {}; DATA.people.forEach(p => (PEOPLE_OF[p.co] = PEOPLE_OF[p.co] || []).push(p));
const ART_REL = {}; DATA.rels.forEach(r => (ART_REL[r.src] = ART_REL[r.src] || []).push(r));
const TODAY = DATA.built;
// the policy map is stretched north–south so the world fills the viewport instead of a thin strip
const GZ = 1.85;
DATA.geo.dots.forEach(d => { d[1] *= GZ; });
for (let i = 1; i < DATA.geo.coast.length; i += 2) DATA.geo.coast[i] *= GZ;
COS.forEach(c => { if (c.g) c.g[1] *= GZ; });
REGS.forEach(r => { if (r.g) r.g[1] *= GZ; });

/* ---------- formatting ---------- */
const CUR = { USD: '美元', CHF: '瑞郎', JPY: '日元', CNY: '元', DKK: '丹麦克朗', EUR: '欧元', HKD: '港元' };
function fmtMoney(m, cur) {
  if (m == null || isNaN(m)) return '—';
  const yi = m / 100, u = CUR[cur] || cur || '', a = Math.abs(yi);
  if (a >= 10000) return (yi / 10000).toFixed(2) + ' 万亿' + u;
  if (a >= 100) return Math.round(yi).toLocaleString('en-US') + ' 亿' + u;
  if (a >= 10) return yi.toFixed(1) + ' 亿' + u;
  return yi.toFixed(2) + ' 亿' + u;
}
function fmtBn(x) { if (x == null || isNaN(x)) return '—'; const yi = x * 10; return (yi >= 100 ? Math.round(yi).toLocaleString('en-US') : yi >= 10 ? yi.toFixed(1) : yi.toFixed(2)) + ' 亿美元'; }
const fmtPct = (g, d = 0) => (g == null || isNaN(g) ? '—' : (g > 0 ? '+' : '') + (g * 100).toFixed(d) + '%');
const pctCls = g => (g == null ? '' : g > 0.0005 ? 'up' : g < -0.0005 ? 'dn' : '');
const short = (s, n) => { s = String(s || ''); return s.length > n ? s.slice(0, n - 1) + '…' : s; };
function artLink(id) { const a = ART[id]; return a ? a.url : ''; }

/* ---------- tokens ---------- */
const COLORS = {
  gold: '#f0b45a', gold2: '#ffd98a', cool: '#6fa8ff', good: '#5ce6a0', bad: '#ff6b8a', warn: '#ffb347', ink3: '#687d94',
  ov: '#9cc2ff', cn: '#ff8f7a', box: { pharma: '#5ad1ff', biotech: '#b493ff', china: '#ff7a7a', cxo: '#4fe3a1' },
  st: { hot: '#ff5e6c', lock: '#ff9f43', shift: '#f0c75a', ok: '#5ce6a0', new: '#b493ff' },
  ev: { cap: '#7fb6ff', rel: '#f3e6c8', rev: '#ffc861' }
};
const ST_NAME = { hot: '紧缺 · 涨价', lock: '进口或专利卡口', shift: '国产替代推进中', ok: '国产可控 · 出海', new: '新兴 · 待验证' };
const EV_NAME = { cap: '能力对标', rel: '关系证据', rev: '收入兑现' };
const REL_K = { bench: '对标', supply: '供应 / 服务', deal: '交易 / 授权', own: '资源持有', cert: '认证' };
const GRP_NAME = { pharma: '大型药企', biotech: '生物科技', china: '中国创新药', cxo: '外包与工具' };

/* ---------- engine ---------- */
const G = { ok: false, dirty: true, anims: new Set(), labelsDirty: true, t0: performance.now(), animating: 0 };
let renderer, scene, camera, controls;
function invalidate(labels = true) { G.dirty = true; if (labels) G.labelsDirty = true; }
function anim(dur, fn, done) {
  if (REDUCED || !G.ok) { fn(1); if (done) done(); invalidate(); return null; }
  const a = { t0: performance.now(), dur, fn, done }; G.anims.add(a); invalidate(); return a;
}
function cancelAnim(a) { if (a) G.anims.delete(a); }
function initGL() {
  const canvas = $('#gl');
  if (!window.THREE || !THREE.OrbitControls) return false;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, powerPreference: 'high-performance' }); }
  catch (e) { console.warn('WebGL unavailable', e); return false; }
  if (!renderer.getContext()) return false;
  G.pr = Math.min(window.devicePixelRatio || 1, MOBILE ? 1.5 : 1.75);
  renderer.setPixelRatio(G.pr);
  renderer.setClearColor(0x03070e, 1);
  scene = new THREE.Scene();
  camera = new THREE.PerspectiveCamera(32, 1, 2, 5000);
  controls = new THREE.OrbitControls(camera, canvas);
  controls.enableDamping = true; controls.dampingFactor = 0.085;
  controls.rotateSpeed = 0.55; controls.zoomSpeed = 0.9; controls.panSpeed = 0.7; controls.screenSpacePanning = true;
  controls.minDistance = 40; controls.maxDistance = 1600; controls.maxPolarAngle = Math.PI * 0.495;
  controls.addEventListener('change', () => invalidate());
  controls.addEventListener('start', () => { hideHint(); G.userMoving = true; });
  controls.addEventListener('end', () => { G.userMoving = false; });
  G.ok = true;
  resize();
  new ResizeObserver(resize).observe($('#vp'));
  bindPointer(canvas);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) invalidate(); });
  requestAnimationFrame(loop);
  return true;
}
function resize() {
  if (!G.ok) return;
  const vp = $('#vp'); const w = vp.clientWidth, h = vp.clientHeight;
  if (!w || !h) return;
  renderer.setSize(w, h, false);
  const led = $('#ledger'), floating = led && getComputedStyle(led).position === 'absolute';
  G.padR = floating ? led.offsetWidth + 24 : 0;
  const bb = $('#bbar'); G.padB = bb && bb.offsetHeight && !bb.hidden ? bb.offsetHeight + 18 : 0;
  G.padT = 46;
  camera.aspect = w / h;
  camera.setViewOffset(w, h, G.padR / 2, (G.padB - G.padT) / 2, w, h);
  camera.updateProjectionMatrix();
  G.w = w; G.h = h;
  G.uScale = h * G.pr * 0.5 / Math.tan(camera.fov * Math.PI / 360);
  if (G.onResize) G.onResize();
  LAYERS.forEach(l => { if (l.mat && l.mat.uniforms.uScale) l.mat.uniforms.uScale.value = G.uScale; });
  invalidate();
}
const LAYERS = []; // shader layers needing uScale / uTime
let lastFrame = 0;
function loop(t) {
  requestAnimationFrame(loop);
  if (document.hidden) return;
  let changed = false;
  if (G.anims.size) {
    const now = performance.now();
    for (const a of [...G.anims]) {
      const k = clamp((now - a.t0) / a.dur, 0, 1);
      try { a.fn(k); } catch (e) { console.error(e); G.anims.delete(a); continue; }
      if (k >= 1) { G.anims.delete(a); if (a.done) a.done(); }
    }
    changed = true;
  }
  if (controls && controls.update()) changed = true;
  // continuous effects (flows, pulses) run throttled to ~40fps, only when present
  if (G.animating > 0) {
    if (t - lastFrame > 24) { changed = true; lastFrame = t; }
  }
  if (changed || G.dirty) {
    const tt = (performance.now() - G.t0) / 1000;
    LAYERS.forEach(l => { if (l.mat && l.mat.uniforms.uTime) l.mat.uniforms.uTime.value = tt; });
    if (G.preRender) G.preRender(tt);
    renderer.render(scene, camera);
    if (G.labelsDirty || G.userMoving || G.anims.size) { LBL.update(); G.labelsDirty = false; }
    G.dirty = false;
  }
}
function camSph() {
  const off = camera.position.clone().sub(controls.target); const d = off.length();
  return { yaw: Math.atan2(off.x, off.z), pitch: Math.asin(clamp(off.y / d, -1, 1)), d, target: controls.target.clone() };
}
function placeCam(T, yaw, pitch, d) {
  controls.target.copy(T);
  camera.position.set(T.x + d * Math.cos(pitch) * Math.sin(yaw), T.y + d * Math.sin(pitch), T.z + d * Math.cos(pitch) * Math.cos(yaw));
  camera.lookAt(T);
}
function fitDist(w, h, margin = 1.06) {
  const t = Math.tan(camera.fov * Math.PI / 360);
  const W = G.w || 1000, H = G.h || 700, We = Math.max(220, W - (G.padR || 0)), He = Math.max(220, H - (G.padB || 0) - (G.padT || 0));
  return Math.max((w / 2) / (t * We / H), (h / 2) / (t * He / H)) * margin;
}
let flyA = null;
function flyTo(v, dur = 900, done) {
  if (!G.ok) { if (done) done(); return; }
  cancelAnim(flyA);
  const s0 = camSph();
  const T1 = v.target ? new THREE.Vector3(...v.target) : s0.target.clone();
  let dy = (v.yaw == null ? s0.yaw : v.yaw) - s0.yaw;
  while (dy > Math.PI) dy -= 2 * Math.PI; while (dy < -Math.PI) dy += 2 * Math.PI;
  const y1 = s0.yaw + dy, p1 = v.pitch == null ? s0.pitch : v.pitch, d1 = v.dist == null ? s0.d : v.dist;
  const T0 = s0.target.clone(), TT = new THREE.Vector3();
  controls.enabled = false;
  flyA = anim(dur, k => { const e = ease(k); TT.copy(T0).lerp(T1, e); placeCam(TT, lerp(s0.yaw, y1, e), lerp(s0.pitch, p1, e), lerp(s0.d, d1, e)); },
    () => { controls.enabled = true; flyA = null; if (done) done(); });
}

/* ---------- shader point layer: circle / hexagon / diamond / square-ring glyphs with glow ---------- */
const PT_VS = `
attribute float size; attribute float alpha; attribute vec3 color; attribute float shape;
uniform float uScale; uniform float uDim; uniform float uTime;
varying vec3 vColor; varying float vAlpha; varying float vShape; varying float vPulse;
void main(){
  vColor = color; vAlpha = alpha * uDim; vShape = shape;
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  float pulse = 0.0;
  if (alpha > 1.05) { pulse = 0.5 + 0.5 * sin(uTime * 3.0 + position.x * 0.3); vAlpha = uDim; }
  vPulse = pulse;
  gl_PointSize = clamp(size * uScale / -mv.z * (1.0 + pulse * 0.35), 2.0, 110.0);
  gl_Position = projectionMatrix * mv;
}`;
const PT_FS = `
varying vec3 vColor; varying float vAlpha; varying float vShape; varying float vPulse;
void main(){
  vec2 p = gl_PointCoord * 2.0 - 1.0; float d;
  if (vShape < 0.5) d = length(p);
  else if (vShape < 1.5) { vec2 q = abs(p); d = max(q.x * 0.866 + q.y * 0.5, q.y) / 0.866; }
  else if (vShape < 2.5) d = (abs(p.x) + abs(p.y)) * 0.78;
  else if (vShape < 3.5) { vec2 q = abs(p); d = max(q.x, q.y); }
  else d = length(p);
  float a; vec3 c;
  if (vShape > 0.5 && vShape < 1.5) {           // crystal: filled hexagon with bright rim
    float fill = smoothstep(0.62, 0.56, d) * 0.55;
    float rim = smoothstep(0.075, 0.0, abs(d - 0.6));
    float glow = pow(max(0.0, 1.0 - d), 2.0) * 0.35;
    a = fill + rim + glow; c = vColor * (fill * 1.1 + rim * 1.35 + glow);
  } else if (vShape > 3.5) {                     // thin circular ring (echo marker)
    float rim = smoothstep(0.09, 0.0, abs(d - 0.78)); float glow = smoothstep(1.0, 0.6, d) * 0.12;
    a = rim + glow; c = vColor * (rim * 1.3 + glow);
  } else if (vShape > 2.5) {                     // square ring (company chip)
    float rim = smoothstep(0.12, 0.02, abs(d - 0.5)); float fill = smoothstep(0.5, 0.42, d) * 0.35; float glow = pow(max(0.0, 1.0 - d), 2.5) * 0.3;
    a = rim + fill + glow; c = vColor * (rim * 1.2 + fill + glow);
  } else {
    float core = smoothstep(0.40, 0.28, d); float glow = pow(max(0.0, 1.0 - d), 2.4) * 0.6;
    a = core + glow; c = vColor * (core * 1.15 + glow * 0.95);
  }
  a *= vAlpha * (1.0 + vPulse * 0.6);
  if (a < 0.012) discard;
  gl_FragColor = vec4(c * (1.0 + vPulse * 0.5), a);
}`;
class PointLayer {
  constructor(items, opts = {}) {
    const n = items.length; this.items = items; this.n = n;
    const g = new THREE.BufferGeometry();
    this.pos = new Float32Array(n * 3); this.col = new Float32Array(n * 3); this.size = new Float32Array(n); this.alpha = new Float32Array(n); this.shape = new Float32Array(n);
    items.forEach((it, i) => {
      this.pos.set([it.x, it.y, it.z], i * 3); const c = new THREE.Color(it.color); this.col.set([c.r, c.g, c.b], i * 3);
      this.size[i] = it.size; this.alpha[i] = it.alpha == null ? 1 : it.alpha; this.shape[i] = it.shape || 0;
    });
    g.setAttribute('position', new THREE.BufferAttribute(this.pos, 3));
    g.setAttribute('color', new THREE.BufferAttribute(this.col, 3));
    g.setAttribute('size', new THREE.BufferAttribute(this.size, 1));
    g.setAttribute('alpha', new THREE.BufferAttribute(this.alpha, 1));
    g.setAttribute('shape', new THREE.BufferAttribute(this.shape, 1));
    this.mat = new THREE.ShaderMaterial({ vertexShader: PT_VS, fragmentShader: PT_FS, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      uniforms: { uScale: { value: G.uScale || 1000 }, uDim: { value: opts.dim == null ? 1 : opts.dim }, uTime: { value: 0 } } });
    this.obj = new THREE.Points(g, this.mat); this.obj.frustumCulled = false; this.obj.renderOrder = opts.order || 2;
    this.g = g; LAYERS.push(this);
  }
  setAlpha(fn) { for (let i = 0; i < this.n; i++) this.alpha[i] = fn(this.items[i], i); this.g.attributes.alpha.needsUpdate = true; invalidate(false); }
  setColor(fn) { const c = new THREE.Color(); for (let i = 0; i < this.n; i++) { c.set(fn(this.items[i], i)); this.col.set([c.r, c.g, c.b], i * 3); } this.g.attributes.color.needsUpdate = true; invalidate(false); }
  setSize(fn) { for (let i = 0; i < this.n; i++) this.size[i] = fn(this.items[i], i); this.g.attributes.size.needsUpdate = true; invalidate(false); }
  setPos(i, x, y, z) { this.pos[i * 3] = x; this.pos[i * 3 + 1] = y; this.pos[i * 3 + 2] = z; }
  flushPos() { this.g.attributes.position.needsUpdate = true; invalidate(); }
  dim(v, dur = 380) { const v0 = this.mat.uniforms.uDim.value; if (Math.abs(v0 - v) < 1e-3) return; anim(dur, k => { this.mat.uniforms.uDim.value = lerp(v0, v, ease(k)); }); }
}

/* ---------- flowing particles along quadratic Béziers (GPU) ---------- */
const FL_VS = `
attribute vec3 p0; attribute vec3 p1; attribute vec3 p2; attribute float phase; attribute float spd; attribute vec3 color; attribute float size;
uniform float uTime; uniform float uScale; uniform float uOn;
varying vec3 vColor; varying float vA;
void main(){
  float t = fract(uTime * spd + phase);
  vec3 a = mix(p0, p1, t); vec3 b = mix(p1, p2, t); vec3 pos = mix(a, b, t);
  vec4 mv = modelViewMatrix * vec4(pos, 1.0);
  gl_PointSize = clamp(size * uScale / -mv.z, 1.5, 26.0);
  gl_Position = projectionMatrix * mv;
  vColor = color; vA = pow(sin(3.14159 * t), 0.6) * uOn;
}`;
const FL_FS = `
varying vec3 vColor; varying float vA;
void main(){ vec2 p = gl_PointCoord * 2.0 - 1.0; float d = length(p); float a = (smoothstep(0.5, 0.15, d) + pow(max(0.0, 1.0 - d), 2.0) * 0.5) * vA; if (a < 0.01) discard; gl_FragColor = vec4(vColor, a); }`;
class FlowLayer {
  constructor(order = 6) {
    this.mat = new THREE.ShaderMaterial({ vertexShader: FL_VS, fragmentShader: FL_FS, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      uniforms: { uTime: { value: 0 }, uScale: { value: G.uScale || 1000 }, uOn: { value: 1 } } });
    this.obj = new THREE.Points(new THREE.BufferGeometry(), this.mat); this.obj.frustumCulled = false; this.obj.renderOrder = order; this.count = 0;
    LAYERS.push(this);
  }
  set(curves) { // curves: [{a:Vector3, c:Vector3, b:Vector3, color, n, size, spd}]
    const tot = curves.reduce((s, c) => s + (c.n || 4), 0);
    const p0 = new Float32Array(tot * 3), p1 = new Float32Array(tot * 3), p2 = new Float32Array(tot * 3), ph = new Float32Array(tot), sp = new Float32Array(tot), co = new Float32Array(tot * 3), sz = new Float32Array(tot);
    let i = 0; const cc = new THREE.Color();
    curves.forEach(c => {
      cc.set(c.color); const n = c.n || 4, s = c.spd || 0.22, base = Math.random();
      for (let k = 0; k < n; k++, i++) {
        p0.set([c.a.x, c.a.y, c.a.z], i * 3); p1.set([c.c.x, c.c.y, c.c.z], i * 3); p2.set([c.b.x, c.b.y, c.b.z], i * 3);
        ph[i] = (base + k / n) % 1; sp[i] = s * (0.85 + Math.random() * 0.3); co.set([cc.r, cc.g, cc.b], i * 3); sz[i] = c.size || 1.6;
      }
    });
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(p1, 3)); g.setAttribute('p0', new THREE.BufferAttribute(p0, 3)); g.setAttribute('p1', new THREE.BufferAttribute(p1, 3));
    g.setAttribute('p2', new THREE.BufferAttribute(p2, 3)); g.setAttribute('phase', new THREE.BufferAttribute(ph, 1)); g.setAttribute('spd', new THREE.BufferAttribute(sp, 1));
    g.setAttribute('color', new THREE.BufferAttribute(co, 3)); g.setAttribute('size', new THREE.BufferAttribute(sz, 1));
    this.obj.geometry.dispose(); this.obj.geometry = g;
    const had = this.count > 0; this.count = tot;
    if (tot && !had) G.animating++; if (!tot && had) G.animating--;
    invalidate(false);
  }
  clear() { this.set([]); }
}

/* ---------- line helpers ---------- */
function lineSegs(segs, opts = {}) { // segs: [[x,y,z,x,y,z, r,g,b]] or {a,b,color}
  const pos = new Float32Array(segs.length * 6), col = new Float32Array(segs.length * 6);
  const c = new THREE.Color();
  segs.forEach((s, i) => { pos.set(s.p, i * 6); c.set(s.c || '#ffffff'); const k = s.k == null ? 1 : s.k; col.set([c.r * k, c.g * k, c.b * k, c.r * k, c.g * k, c.b * k], i * 6); });
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const m = new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: opts.opacity == null ? 1 : opts.opacity, depthWrite: false, blending: opts.normal ? THREE.NormalBlending : THREE.AdditiveBlending });
  const l = new THREE.LineSegments(g, m); l.frustumCulled = false; l.renderOrder = opts.order || 1; return l;
}
function bezPts(a, c, b, n) { const out = []; for (let i = 0; i <= n; i++) { const t = i / n, u = 1 - t; out.push(new THREE.Vector3(u * u * a.x + 2 * u * t * c.x + t * t * b.x, u * u * a.y + 2 * u * t * c.y + t * t * b.y, u * u * a.z + 2 * u * t * c.z + t * t * b.z)); } return out; }
function curveSegs(a, c, b, n, color, k = 1, out = []) { const pts = bezPts(a, c, b, n); for (let i = 0; i < n; i++) out.push({ p: [pts[i].x, pts[i].y, pts[i].z, pts[i + 1].x, pts[i + 1].y, pts[i + 1].z], c: color, k: k * (0.55 + 0.45 * Math.sin(Math.PI * (i + 0.5) / n)) }); return out; }
function circleSegs(R, y, n, color, k = 1, out = [], a0 = 0, a1 = Math.PI * 2) { for (let i = 0; i < n; i++) { const t0 = a0 + (a1 - a0) * i / n, t1 = a0 + (a1 - a0) * (i + 1) / n; out.push({ p: [R * Math.sin(t0), y, R * Math.cos(t0), R * Math.sin(t1), y, R * Math.cos(t1)], c: color, k }); } return out; }

/* ---------- labels overlay (updates only when camera or content changes) ---------- */
class Labels {
  constructor(root) { this.root = root; this.items = []; this.v = new THREE.Vector3(); }
  add(o) {
    const el = document.createElement('div');
    el.className = 'lb ' + (o.cls || ''); el.innerHTML = o.html || '';
    if (o.cvar) el.style.setProperty('--c', o.cvar);
    el.style.display = 'none';
    if (o.onClick) { el.classList.add('hit'); el.addEventListener('click', e => { e.stopPropagation(); o.onClick(o); }); el.addEventListener('pointerdown', e => e.stopPropagation()); }
    this.root.appendChild(el);
    const it = Object.assign({ on: true, pri: 1, anchor: 'b', dx: 0, dy: 0, w: 0, h: 0, shown: false }, o, { el });
    this.items.push(it); invalidate(); return it;
  }
  set(it, patch) {
    if (patch.html != null && patch.html !== it.html) { it.html = patch.html; it.el.innerHTML = patch.html; it.w = 0; }
    if (patch.cls != null && patch.cls !== it.cls) { it.cls = patch.cls; it.el.className = 'lb ' + patch.cls + (it.onClick ? ' hit' : ''); it.w = 0; }
    ['on', 'pri', 'always', 'dx', 'dy', 'pos'].forEach(k => { if (patch[k] !== undefined) it[k] = patch[k]; });
    G.labelsDirty = true; invalidate();
  }
  update() {
    const W = G.w, H = G.h, v = this.v, vis = [];
    for (const it of this.items) {
      if (!it.on) { if (it.shown) { it.el.style.display = 'none'; it.shown = false; } continue; }
      const p = typeof it.pos === 'function' ? it.pos() : it.pos;
      if (!p) { if (it.shown) { it.el.style.display = 'none'; it.shown = false; } continue; }
      v.copy(p).project(camera);
      if (v.z > 1 || v.x < -1.2 || v.x > 1.2 || v.y < -1.2 || v.y > 1.2) { if (it.shown) { it.el.style.display = 'none'; it.shown = false; } continue; }
      it.sx = (v.x * 0.5 + 0.5) * W + it.dx; it.sy = (-v.y * 0.5 + 0.5) * H + it.dy; it.sz = v.z; vis.push(it);
    }
    vis.sort((a, b) => (b.pri - a.pri) || (a.sz - b.sz));
    const placed = (G.obst || []).slice(), limR = W - (G.padR || 0) + 8, limB = H - (G.padB || 0) + 6;
    let count = 0; const cap = MOBILE ? 46 : 92;
    for (const it of vis) {
      if (!it.shown) it.el.style.display = '';
      if (!it.w) { it.w = it.el.offsetWidth; it.h = it.el.offsetHeight; }
      let x0, y0;
      if (it.anchor === 'c') { x0 = it.sx - it.w / 2; y0 = it.sy - it.h / 2; }
      else if (it.anchor === 'l') { x0 = it.sx; y0 = it.sy - it.h / 2; }
      else if (it.anchor === 'r') { x0 = it.sx - it.w; y0 = it.sy - it.h / 2; }
      else if (it.anchor === 't') { x0 = it.sx - it.w / 2; y0 = it.sy; }
      else { x0 = it.sx - it.w / 2; y0 = it.sy - it.h; }
      const r = { x0: x0 - 2, y0: y0 - 1, x1: x0 + it.w + 2, y1: y0 + it.h + 1 };
      let hit = r.x1 < 0 || r.x0 > limR || r.y1 < 0 || r.y1 > limB || (count >= cap && !it.always);
      if (!hit) { const n0 = it.always ? (G.obst || []).length : placed.length; for (let qi = 0; qi < n0; qi++) { const q = placed[qi]; if (r.x0 < q.x1 && r.x1 > q.x0 && r.y0 < q.y1 && r.y1 > q.y0) { hit = true; break; } } }
      if (hit) { it.el.style.display = 'none'; it.shown = false; continue; }
      placed.push(r); count++;
      it.el.style.display = ''; it.shown = true;
      it.el.style.transform = `translate3d(${Math.round(x0)}px,${Math.round(y0)}px,0)`;
    }
  }
}
let LBL = null;

/* ---------- screen-space picking ---------- */
const PICK = []; // {get pos(), r (world radius), kind, id, on()}
function pickAt(cx, cy) {
  const rect = renderer.domElement.getBoundingClientRect();
  const x = cx - rect.left, y = cy - rect.top, v = new THREE.Vector3();
  let best = null, bd = 1e9;
  const pxPerUnit = G.uScale / G.pr;
  for (const p of PICK) {
    if (p.on && !p.on()) continue;
    const pp = typeof p.pos === 'function' ? p.pos() : p.pos; if (!pp) continue;
    v.copy(pp).project(camera); if (v.z > 1) continue;
    const sx = (v.x * 0.5 + 0.5) * rect.width, sy = (-v.y * 0.5 + 0.5) * rect.height;
    const depth = camera.position.distanceTo(pp);
    const rr = Math.max(7, p.r * pxPerUnit / depth) + 3;
    const d = Math.hypot(sx - x, sy - y);
    if (d < rr) { const score = d / rr - (p.w || 0); if (score < bd) { bd = score; best = p; } }
  }
  return best;
}
let hoverRAF = 0, lastPtr = null, downAt = null;
function bindPointer(canvas) {
  canvas.addEventListener('pointerdown', e => { downAt = { x: e.clientX, y: e.clientY }; });
  canvas.addEventListener('pointermove', e => {
    lastPtr = { x: e.clientX, y: e.clientY };
    if (e.buttons) return;
    if (!hoverRAF) hoverRAF = requestAnimationFrame(() => {
      hoverRAF = 0; if (!lastPtr) return;
      const h = pickAt(lastPtr.x, lastPtr.y);
      onHover(h, lastPtr); canvas.style.cursor = h ? 'pointer' : 'grab';
    });
  });
  canvas.addEventListener('pointerleave', () => { lastPtr = null; onHover(null); hideTip(); });
  canvas.addEventListener('pointerup', e => {
    if (!downAt) return; const moved = Math.hypot(e.clientX - downAt.x, e.clientY - downAt.y); downAt = null;
    if (moved > 6) return;
    onClick(pickAt(e.clientX, e.clientY), e);
  });
}

/* ---------- tooltip & hint ---------- */
function showTip(html, ptr) {
  const tip = $('#tip'); if (!ptr) return;
  tip.innerHTML = html; tip.hidden = false;
  const vp = $('#vp').getBoundingClientRect();
  let x = ptr.x - vp.left + 14, y = ptr.y - vp.top + 14; const w = tip.offsetWidth, h = tip.offsetHeight;
  if (x + w > vp.width - 8 - (G.padR || 0)) x = ptr.x - vp.left - w - 14;
  if (y + h > vp.height - 8) y = ptr.y - vp.top - h - 14;
  tip.style.left = Math.max(6, x) + 'px'; tip.style.top = Math.max(6, y) + 'px';
}
function hideTip() { const t = $('#tip'); if (t) t.hidden = true; }
let hintTimer = 0;
function setHint(txt) { const h = $('#hint'); if (!h) return; h.textContent = txt; h.hidden = !txt; h.style.opacity = txt ? 1 : 0; clearTimeout(hintTimer); if (txt) hintTimer = setTimeout(hideHint, 9000); }
function hideHint() { const h = $('#hint'); if (h) h.style.opacity = 0; }

/* ---------- starfield ---------- */
function starfield(n = 1500) {
  const pos = [], col = [], c1 = new THREE.Color('#8fa3c7'), c2 = new THREE.Color('#f0b45a'), c3 = new THREE.Color('#5ad1ff');
  for (let i = 0; i < n; i++) {
    const u = Math.random() * 2 - 1, th = Math.random() * Math.PI * 2, r = 900 + Math.random() * 1300, q = Math.sqrt(1 - u * u);
    pos.push(r * q * Math.cos(th), r * u * 0.75, r * q * Math.sin(th));
    const c = Math.random() < 0.07 ? c2 : Math.random() < 0.12 ? c3 : c1; col.push(c.r, c.g, c.b);
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  const p = new THREE.Points(g, new THREE.PointsMaterial({ size: 1.3, sizeAttenuation: false, vertexColors: true, transparent: true, opacity: 0.5, depthWrite: false }));
  p.renderOrder = 0; return p;
}

/* ---------- 和整个项目的链接 ----------
   网站版由 yaocheng/site.py 写入 id 为 XL 的 JSON 数据块：{home: 看板首页, hub: 全景页, ids: {co|drug|tech|mat: {本页 id: 全景页里的键}}}。
   单独打开（artifact 版）时没有 XL，这些按钮都不出现。 */
const XL = (() => { try { const el = document.getElementById('XL'); return el ? JSON.parse(el.textContent) : {}; } catch (e) { return {}; } })();
function xlHref(k, id) { const key = ((XL.ids || {})[k] || {})[id]; return key && XL.hub ? XL.hub + '#' + key : ''; }
function xlBtn(k, id) { const u = xlHref(k, id); return u ? `<a class="btn xl" href="${esc(u)}" target="_top">在整个项目里看 ↗</a>` : ''; }
function xlHome() { const a = document.getElementById('homeLink'); if (a && XL.home) { a.href = XL.home; a.hidden = false; } const b = document.getElementById('hubLink'); if (b && XL.hub) { b.href = XL.hub; b.hidden = false; } }
