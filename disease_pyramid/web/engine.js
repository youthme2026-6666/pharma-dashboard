'use strict';
/* ===== engine：按需渲染、发光点层、流动粒子、标签、拾取、相机。与内容无关，改内容不需要碰这个文件。 ===== */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const lerp = (a, b, t) => a + (b - a) * t;
const ease = t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches;
const MOBILE = matchMedia('(max-width: 900px)').matches;
const G = { ok: false, dirty: true, anims: new Set(), labelsDirty: true, t0: performance.now(), animating: 0, padL: 0, padR: 0, padB: 0, padT: 0 };
let renderer, scene, camera, controls, LBL = null;
const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
const VP = p => new THREE.Vector3(p[0], p[1], p[2]);

function invalidate(labels = true) { G.dirty = true; if (labels) G.labelsDirty = true; }
function anim(dur, fn, done) {
  if (REDUCED || !G.ok) { fn(1); if (done) done(); invalidate(); return null; }
  const a = { t0: performance.now(), dur, fn, done }; G.anims.add(a); invalidate(); return a;
}
function cancelAnim(a) { if (a) G.anims.delete(a); }

function initGL(hooks) {
  G.hooks = hooks;
  const canvas = $('#gl');
  if (!window.THREE || !THREE.OrbitControls) return false;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, powerPreference: 'high-performance' }); }
  catch (e) { console.warn('WebGL unavailable', e); return false; }
  if (!renderer.getContext()) return false;
  G.pr = Math.min(window.devicePixelRatio || 1, MOBILE ? 1.5 : 1.75);
  renderer.setPixelRatio(G.pr);
  renderer.setClearColor(0x03070e, 1);
  scene = new THREE.Scene();
  camera = new THREE.PerspectiveCamera(30, 1, 2, 6000);
  controls = new THREE.OrbitControls(camera, canvas);
  controls.enableDamping = true; controls.dampingFactor = 0.085;
  controls.rotateSpeed = 0.55; controls.zoomSpeed = 0.9; controls.panSpeed = 0.7; controls.screenSpacePanning = true;
  controls.minDistance = 30; controls.maxDistance = 2600; controls.maxPolarAngle = Math.PI * 0.62;
  controls.addEventListener('change', () => invalidate());
  controls.addEventListener('start', () => { G.userMoving = true; if (hooks.onUserMove) hooks.onUserMove(); });
  controls.addEventListener('end', () => { G.userMoving = false; });
  G.ok = true;
  resize();
  new ResizeObserver(resize).observe($('#vp'));
  bindPointer(canvas);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) invalidate(); });
  requestAnimationFrame(loop);
  return true;
}
function floatingW(sel) { const e = $(sel); return e && !e.hidden && getComputedStyle(e).position === 'absolute' && getComputedStyle(e).display !== 'none' ? e.offsetWidth + 20 : 0; }
function resize() {
  if (!G.ok) return;
  const vp = $('#vp'); const w = vp.clientWidth, h = vp.clientHeight;
  if (!w || !h) return;
  renderer.setSize(w, h, false);
  G.padR = floatingW('#ledger'); G.padL = floatingW('#rail');
  const bb = $('#bbar'); G.padB = bb && bb.offsetHeight && getComputedStyle(bb).position === 'absolute' ? bb.offsetHeight + 16 : 0;
  G.padT = 54;
  camera.aspect = w / h;
  camera.setViewOffset(w, h, (G.padR - G.padL) / 2, (G.padB - G.padT) / 2, w, h);
  camera.updateProjectionMatrix();
  G.w = w; G.h = h;
  G.uScale = h * G.pr * 0.5 / Math.tan(camera.fov * Math.PI / 360);
  LAYERS.forEach(l => { if (l.mat && l.mat.uniforms.uScale) l.mat.uniforms.uScale.value = G.uScale; });
  if (G.hooks && G.hooks.onResize) G.hooks.onResize();
  invalidate();
}
const LAYERS = [];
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
  if (G.animating > 0 && t - lastFrame > 24) { changed = true; lastFrame = t; }
  if (changed || G.dirty) {
    const tt = (performance.now() - G.t0) / 1000;
    LAYERS.forEach(l => { if (l.mat && l.mat.uniforms.uTime) l.mat.uniforms.uTime.value = tt; });
    renderer.render(scene, camera);
    if (LBL && (G.labelsDirty || G.userMoving || G.anims.size)) { LBL.update(); G.labelsDirty = false; }
    G.dirty = false;
  }
}

/* ---------- camera ---------- */
function camSph() {
  const off = camera.position.clone().sub(controls.target); const d = off.length();
  return { yaw: Math.atan2(off.x, off.z), pitch: Math.asin(clamp(off.y / d, -1, 1)), d, target: controls.target.clone() };
}
function placeCam(T, yaw, pitch, d) {
  controls.target.copy(T);
  camera.position.set(T.x + d * Math.cos(pitch) * Math.sin(yaw), T.y + d * Math.sin(pitch), T.z + d * Math.cos(pitch) * Math.cos(yaw));
  camera.lookAt(T);
}
function camBasis(yaw, pitch) {
  return { r: V3(Math.cos(yaw), 0, -Math.sin(yaw)), u: V3(-Math.sin(pitch) * Math.sin(yaw), Math.cos(pitch), -Math.sin(pitch) * Math.cos(yaw)) };
}
/* 让一组点刚好装进可见区域（扣掉左右面板与底栏），返回 {target, yaw, pitch, dist} */
function fitPoints(pts, yaw, pitch, minW = 60, minH = 50) {
  const C = V3(0, 0, 0); pts.forEach(p => C.add(p)); C.multiplyScalar(1 / Math.max(1, pts.length));
  const v = { target: [C.x, C.y, C.z], yaw, pitch, dist: 400 };
  if (!G.ok || !pts.length) return v;
  const cam = camera.clone(), T = C.clone(), B = camBasis(yaw, pitch), p = new THREE.Vector3();
  const W = G.w, H = G.h;
  const ax0 = -1 + 2 * G.padL / W + 0.06, ax1 = 1 - 2 * G.padR / W - 0.06, ay0 = -1 + 2 * G.padB / H + 0.08, ay1 = 1 - 2 * G.padT / H - 0.08;
  const tf = Math.tan(cam.fov * Math.PI / 360);
  for (let it = 0; it < 5; it++) {
    cam.position.set(T.x + v.dist * Math.cos(pitch) * Math.sin(yaw), T.y + v.dist * Math.sin(pitch), T.z + v.dist * Math.cos(pitch) * Math.cos(yaw));
    cam.lookAt(T); cam.updateMatrixWorld(); cam.updateProjectionMatrix();
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    pts.forEach(q => { p.copy(q).project(cam); x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); y0 = Math.min(y0, p.y); y1 = Math.max(y1, p.y); });
    const minNx = minW / (v.dist * tf * cam.aspect), minNy = minH / (v.dist * tf);
    const sx = Math.max(x1 - x0, minNx) / (ax1 - ax0), sy = Math.max(y1 - y0, minNy) / (ay1 - ay0);
    const dx = (x0 + x1) / 2 - (ax0 + ax1) / 2, dy = (y0 + y1) / 2 - (ay0 + ay1) / 2;
    T.add(B.r.clone().multiplyScalar(dx * v.dist * tf * cam.aspect)).add(B.u.clone().multiplyScalar(dy * v.dist * tf));
    v.dist = clamp(v.dist * Math.max(sx, sy), 60, 2400);
  }
  v.target = [T.x, T.y, T.z];
  return v;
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

/* ---------- 发光点层：0 圆 · 1 六边形晶体 · 2 菱形 · 3 方框 · 4 圆环 ---------- */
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
  gl_PointSize = clamp(size * uScale / -mv.z * (1.0 + pulse * 0.35), 1.5, 120.0);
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
  if (vShape > 0.5 && vShape < 1.5) {
    float fill = smoothstep(0.62, 0.56, d) * 0.55; float rim = smoothstep(0.075, 0.0, abs(d - 0.6)); float glow = pow(max(0.0, 1.0 - d), 2.0) * 0.35;
    a = fill + rim + glow; c = vColor * (fill * 1.1 + rim * 1.35 + glow);
  } else if (vShape > 3.5) {
    float rim = smoothstep(0.09, 0.0, abs(d - 0.78)); float glow = smoothstep(1.0, 0.6, d) * 0.12;
    a = rim + glow; c = vColor * (rim * 1.3 + glow);
  } else if (vShape > 2.5) {
    float rim = smoothstep(0.12, 0.02, abs(d - 0.5)); float fill = smoothstep(0.5, 0.42, d) * 0.25; float glow = pow(max(0.0, 1.0 - d), 2.5) * 0.3;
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
    const c = new THREE.Color();
    items.forEach((it, i) => {
      this.pos.set([it.x, it.y, it.z], i * 3); c.set(it.color); this.col.set([c.r, c.g, c.b], i * 3);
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
  setPos(i, x, y, z) { this.pos[i * 3] = x; this.pos[i * 3 + 1] = y; this.pos[i * 3 + 2] = z; }
  flushPos() { this.g.attributes.position.needsUpdate = true; invalidate(); }
}

/* ---------- 沿三次贝塞尔流动的粒子（GPU） ---------- */
const FL_VS = `
attribute vec3 p0; attribute vec3 p1; attribute vec3 p2; attribute vec3 p3; attribute float phase; attribute float spd; attribute vec3 color; attribute float size;
uniform float uTime; uniform float uScale;
varying vec3 vColor; varying float vA;
void main(){
  float t = fract(uTime * spd + phase); float u = 1.0 - t;
  vec3 pos = u*u*u*p0 + 3.0*u*u*t*p1 + 3.0*u*t*t*p2 + t*t*t*p3;
  vec4 mv = modelViewMatrix * vec4(pos, 1.0);
  gl_PointSize = clamp(size * uScale / -mv.z, 1.5, 24.0);
  gl_Position = projectionMatrix * mv;
  vColor = color; vA = pow(sin(3.14159 * t), 0.6);
}`;
const FL_FS = `
varying vec3 vColor; varying float vA;
void main(){ vec2 p = gl_PointCoord * 2.0 - 1.0; float d = length(p); float a = (smoothstep(0.5, 0.15, d) + pow(max(0.0, 1.0 - d), 2.0) * 0.5) * vA; if (a < 0.01) discard; gl_FragColor = vec4(vColor, a); }`;
class FlowLayer {
  constructor(order = 6) {
    this.mat = new THREE.ShaderMaterial({ vertexShader: FL_VS, fragmentShader: FL_FS, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      uniforms: { uTime: { value: 0 }, uScale: { value: G.uScale || 1000 } } });
    this.obj = new THREE.Points(new THREE.BufferGeometry(), this.mat); this.obj.frustumCulled = false; this.obj.renderOrder = order; this.count = 0;
    LAYERS.push(this);
  }
  set(curves) { // [{c: [a,b,c,d] Vector3, color, n, size, spd}]
    const tot = REDUCED ? 0 : curves.reduce((s, c) => s + (c.n || 3), 0);
    const A = [0, 1, 2, 3].map(() => new Float32Array(tot * 3)), ph = new Float32Array(tot), sp = new Float32Array(tot), co = new Float32Array(tot * 3), sz = new Float32Array(tot);
    let i = 0; const cc = new THREE.Color();
    if (tot) curves.forEach(c => {
      cc.set(c.color); const n = c.n || 3, s = c.spd || 0.22, base = Math.random();
      for (let k = 0; k < n; k++, i++) {
        for (let j = 0; j < 4; j++) A[j].set([c.c[j].x, c.c[j].y, c.c[j].z], i * 3);
        ph[i] = (base + k / n) % 1; sp[i] = s * (0.85 + Math.random() * 0.3); co.set([cc.r, cc.g, cc.b], i * 3); sz[i] = c.size || 1.6;
      }
    });
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(A[1], 3));
    ['p0', 'p1', 'p2', 'p3'].forEach((k, j) => g.setAttribute(k, new THREE.BufferAttribute(A[j], 3)));
    g.setAttribute('phase', new THREE.BufferAttribute(ph, 1)); g.setAttribute('spd', new THREE.BufferAttribute(sp, 1));
    g.setAttribute('color', new THREE.BufferAttribute(co, 3)); g.setAttribute('size', new THREE.BufferAttribute(sz, 1));
    this.obj.geometry.dispose(); this.obj.geometry = g;
    const had = this.count > 0; this.count = tot;
    if (tot && !had) G.animating++; if (!tot && had) G.animating--;
    invalidate(false);
  }
  clear() { this.set([]); }
}

/* ---------- 线 ---------- */
function lineSegs(segs, opts = {}) { // segs: [{p:[x1,y1,z1,x2,y2,z2], c, k}]
  const pos = new Float32Array(segs.length * 6), col = new Float32Array(segs.length * 6);
  const c = new THREE.Color();
  segs.forEach((s, i) => { pos.set(s.p, i * 6); c.set(s.c || '#ffffff'); const k = s.k == null ? 1 : s.k; col.set([c.r * k, c.g * k, c.b * k, c.r * k, c.g * k, c.b * k], i * 6); });
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const m = new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: opts.opacity == null ? 1 : opts.opacity, depthWrite: false, blending: THREE.AdditiveBlending });
  const l = new THREE.LineSegments(g, m); l.frustumCulled = false; l.renderOrder = opts.order || 1; return l;
}
function dispose(o) { if (!o) return; if (o.parent) o.parent.remove(o); if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); }
function cubicPts(c, n) {
  const [a, b, d, e] = c, out = [];
  for (let i = 0; i <= n; i++) { const t = i / n, u = 1 - t; out.push(V3(u * u * u * a.x + 3 * u * u * t * b.x + 3 * u * t * t * d.x + t * t * t * e.x, u * u * u * a.y + 3 * u * u * t * b.y + 3 * u * t * t * d.y + t * t * t * e.y, u * u * u * a.z + 3 * u * u * t * b.z + 3 * u * t * t * d.z + t * t * t * e.z)); }
  return out;
}
function curveSegs(c, n, color, k, out) {
  const pts = cubicPts(c, n);
  for (let i = 0; i < n; i++) out.push({ p: [pts[i].x, pts[i].y, pts[i].z, pts[i + 1].x, pts[i + 1].y, pts[i + 1].z], c: color, k: k * (0.55 + 0.45 * Math.sin(Math.PI * (i + 0.5) / n)) });
  return out;
}

/* ---------- 标签（只在相机或内容变化时更新，按优先级避让） ---------- */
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
    ['on', 'pri', 'always', 'dx', 'dy', 'pos', 'clamp'].forEach(k => { if (patch[k] !== undefined) it[k] = patch[k]; });
    G.labelsDirty = true; invalidate();
  }
  update() {
    const W = G.w, H = G.h, v = this.v, vis = [];
    for (const it of this.items) {
      if (!it.on) { if (it.shown) { it.el.style.display = 'none'; it.shown = false; } continue; }
      const p = typeof it.pos === 'function' ? it.pos() : it.pos;
      v.copy(p).project(camera);
      if (v.z > 1 || v.x < -1.2 || v.x > 1.2 || v.y < -1.2 || v.y > 1.2) { if (it.shown) { it.el.style.display = 'none'; it.shown = false; } continue; }
      it.sx = (v.x * 0.5 + 0.5) * W + it.dx; it.sy = (-v.y * 0.5 + 0.5) * H + it.dy; it.sz = v.z; vis.push(it);
    }
    vis.sort((a, b) => (b.pri - a.pri) || (a.sz - b.sz));
    const obst = G.obst || [], placed = obst.slice(), limL = (G.padL || 0), limR = W - (G.padR || 0), limB = H - (G.padB || 0) + 6;
    let count = 0; const cap = MOBILE ? 40 : 110;
    for (const it of vis) {
      if (!it.shown) it.el.style.display = '';
      if (!it.w) { it.w = it.el.offsetWidth; it.h = it.el.offsetHeight; }
      let x0, y0;
      if (it.anchor === 'c') { x0 = it.sx - it.w / 2; y0 = it.sy - it.h / 2; }
      else if (it.anchor === 'l') { x0 = it.sx; y0 = it.sy - it.h / 2; }
      else if (it.anchor === 'r') { x0 = it.sx - it.w; y0 = it.sy - it.h / 2; }
      else { x0 = it.sx - it.w / 2; y0 = it.sy - it.h; }
      if (it.clamp) { if (x0 < limL + 12) x0 = limL + 12; if (x0 + it.w > limR - 12) x0 = limR - 12 - it.w; }
      const r = { x0: x0 - 2, y0: y0 - 1, x1: x0 + it.w + 2, y1: y0 + it.h + 1 };
      /* 标签只要有一部分落在左右浮动面板下面就隐藏（clamp 的标签改为推回可见区） */
      let hit = r.x0 < limL + 4 || r.x1 > limR - 4 || r.y0 < 0 || r.y1 > limB || (count >= cap && !it.always);
      if (!hit) { const n0 = it.always ? obst.length : placed.length; for (let qi = 0; qi < n0; qi++) { const q = placed[qi]; if (r.x0 < q.x1 && r.x1 > q.x0 && r.y0 < q.y1 && r.y1 > q.y0) { hit = true; break; } } }
      if (hit) { it.el.style.display = 'none'; it.shown = false; continue; }
      placed.push(r); count++;
      it.el.style.display = ''; it.shown = true;
      it.el.style.transform = `translate3d(${Math.round(x0)}px,${Math.round(y0)}px,0)`;
    }
  }
}

/* ---------- 屏幕空间拾取 ---------- */
const PICK = []; // {pos: Vector3, r, kind, i, on()}
function pickAt(cx, cy) {
  const rect = renderer.domElement.getBoundingClientRect();
  const x = cx - rect.left, y = cy - rect.top, v = new THREE.Vector3();
  let best = null, bd = 1e9; const ppu = G.uScale / G.pr;
  for (const p of PICK) {
    if (p.on && !p.on()) continue;
    v.copy(p.pos).project(camera); if (v.z > 1) continue;
    const sx = (v.x * 0.5 + 0.5) * rect.width, sy = (-v.y * 0.5 + 0.5) * rect.height;
    const rr = Math.max(6, p.r * ppu / camera.position.distanceTo(p.pos)) + 3;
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
      G.hooks.onHover(h, lastPtr); canvas.style.cursor = h ? 'pointer' : 'grab';
    });
  });
  canvas.addEventListener('pointerleave', () => { lastPtr = null; G.hooks.onHover(null); });
  canvas.addEventListener('pointerup', e => {
    if (!downAt) return; const moved = Math.hypot(e.clientX - downAt.x, e.clientY - downAt.y); downAt = null;
    if (moved > 6) return;
    G.hooks.onClick(pickAt(e.clientX, e.clientY), e);
  });
}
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
function starfield(n = 1400) {
  const pos = [], col = [], c1 = new THREE.Color('#8fa3c7'), c2 = new THREE.Color('#f0b45a'), c3 = new THREE.Color('#5ad1ff');
  for (let i = 0; i < n; i++) {
    const u = Math.random() * 2 - 1, th = Math.random() * Math.PI * 2, r = 1300 + Math.random() * 1500, q = Math.sqrt(1 - u * u);
    pos.push(r * q * Math.cos(th), r * u * 0.75, r * q * Math.sin(th));
    const c = Math.random() < 0.07 ? c2 : Math.random() < 0.12 ? c3 : c1; col.push(c.r, c.g, c.b);
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  const p = new THREE.Points(g, new THREE.PointsMaterial({ size: 1.3, sizeAttenuation: false, vertexColors: true, transparent: true, opacity: 0.5, depthWrite: false }));
  p.renderOrder = 0; return p;
}
