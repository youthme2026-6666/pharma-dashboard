'use strict';
/* ===== core: data, helpers, theme, 3D engine (renderer, camera, labels, picking, tweens) ===== */
const DATA = JSON.parse(document.getElementById('DATA').textContent);
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const lerp = (a, b, t) => a + (b - a) * t;
const ease = t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const easeOut = t => 1 - Math.pow(1 - t, 3);
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches;
const ASOF = DATA.asOf;

/* ---------- formatting ---------- */
const CUR = { USD: '美元', CHF: '瑞郎', JPY: '日元', CNY: '元', DKK: '丹麦克朗', EUR: '欧元', HKD: '港元' };
function fmtMoney(m, cur) { // m: millions
  if (m == null || isNaN(m)) return '—';
  const yi = m / 100, u = CUR[cur] || cur || '';
  const a = Math.abs(yi);
  if (a >= 10000) return (yi / 10000).toFixed(2) + ' 万亿' + u;
  if (a >= 100) return Math.round(yi).toLocaleString('en-US') + ' 亿' + u;
  if (a >= 10) return yi.toFixed(1) + ' 亿' + u;
  return yi.toFixed(2) + ' 亿' + u;
}
function fmtYi(m) { // short, no currency
  if (m == null || isNaN(m)) return '—';
  const yi = m / 100, a = Math.abs(yi);
  if (a >= 10000) return (yi / 10000).toFixed(2) + '万亿';
  if (a >= 100) return Math.round(yi).toLocaleString('en-US') + '亿';
  if (a >= 10) return yi.toFixed(1) + '亿';
  return yi.toFixed(2) + '亿';
}
function fmtBn(x) { // USD bn
  if (x == null || isNaN(x)) return '—';
  const yi = x * 10;
  if (yi >= 100) return Math.round(yi).toLocaleString('en-US') + ' 亿美元';
  if (yi >= 10) return yi.toFixed(1) + ' 亿美元';
  return yi.toFixed(2) + ' 亿美元';
}
const fmtPct = (g, d = 1) => (g == null || isNaN(g) ? '—' : (g > 0 ? '+' : '') + (g * 100).toFixed(d) + '%');
const pctCls = g => (g == null ? '' : g > 0.0005 ? 'up' : g < -0.0005 ? 'dn' : '');
function fmtDate(d, p) {
  if (!d) return '';
  if (p === 'year') return d.slice(0, 4);
  if (p === 'month') return d.slice(0, 7);
  if (p === 'quarter' || p === 'half') return d.slice(0, 7) + '前后';
  return d;
}
function daysBetween(a, b) { return Math.round((Date.parse(b) - Date.parse(a)) / 864e5); }

/* ---------- theme tokens ---------- */
const TK = {};
const TOKENS = ['bg', 'bg-2', 'surface', 'surface-2', 'ink', 'ink-2', 'ink-3', 'line', 'line-2', 'accent', 'new', 'good', 'bad', 'gold', 'gold-2', 'cool', 'title', 'g-pharma', 'g-biotech', 'g-china', 'g-cxo',
  'f-fin', 'f-mkt', 'f-pipe', 'f-org', 'f-deal', 'f-pol', 'model', 'model-edge', 'ground', 'ground-2', 'bark', 'soil',
  'p-ai_comp', 'p-omics_dx', 'p-pre_model', 'p-sm_pep', 'p-ab_conj', 'p-na_mrna', 'p-gene_cell', 'p-cmc_form'];
function readTokens() {
  const s = getComputedStyle(document.documentElement);
  TOKENS.forEach(k => { TK[k] = s.getPropertyValue('--' + k).trim() || '#888'; });
  TK.dark = isDark();
}
function isDark() { return true; } // one deliberate dark world, shared with the drug pyramid
const themeListeners = [];
function onTheme(fn) { themeListeners.push(fn); }
function themeChanged() { readTokens(); themeListeners.forEach(f => { try { f(); } catch (e) { console.error(e); } }); invalidate(); }
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', themeChanged);
new MutationObserver(themeChanged).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
readTokens();

/* ---------- 3D engine ---------- */
const G = { ok: false, dirty: true, anims: new Set(), mode: null };
let renderer, camera, controls;
function invalidate() { G.dirty = true; }
function anim(dur, fn, done) {
  if (REDUCED || !G.ok) { fn(1); if (done) done(); invalidate(); return null; }
  const a = { t0: performance.now(), dur, fn, done };
  G.anims.add(a); invalidate();
  return a;
}
function cancelAnim(a) { if (a) G.anims.delete(a); }

function initGL() {
  const canvas = $('#gl');
  if (!window.THREE || !THREE.OrbitControls) return false;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, powerPreference: 'high-performance' });
  } catch (e) { console.warn('WebGL unavailable', e); return false; }
  if (!renderer.getContext()) return false;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.shadowMap.enabled = false;
  camera = new THREE.PerspectiveCamera(30, 1, 1, 4000);
  camera.position.set(0, 200, 300);
  controls = new THREE.OrbitControls(camera, canvas);
  controls.enableDamping = true; controls.dampingFactor = 0.09;
  controls.rotateSpeed = 0.6; controls.zoomSpeed = 0.9; controls.panSpeed = 0.7;
  controls.screenSpacePanning = true;
  controls.addEventListener('start', () => { hideHint(); });
  G.ok = true;
  resize();
  new ResizeObserver(resize).observe($('#vp'));
  bindPointer(canvas);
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
  const bb = $('#bbar'); G.padB = bb && bb.offsetHeight ? bb.offsetHeight + 24 : 58;
  camera.aspect = w / h;
  if (G.padR || G.padB) camera.setViewOffset(w, h, G.padR / 2, G.padB / 2, w, h); else camera.clearViewOffset();
  camera.updateProjectionMatrix();
  G.w = w; G.h = h; invalidate();
}
function loop(t) {
  requestAnimationFrame(loop);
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
  const M = G.mode;
  if (M && M.tick && M.tick(t)) changed = true;
  if ((changed || G.dirty) && M && M.scene) {
    renderer.render(M.scene, camera);
    if (M.labels) M.labels.update();
    G.dirty = false;
  }
}

/* camera spherical helpers */
function camSph() {
  const off = camera.position.clone().sub(controls.target);
  const d = off.length();
  return { yaw: Math.atan2(off.x, off.z), pitch: Math.asin(clamp(off.y / d, -1, 1)), d, target: controls.target.clone() };
}
function placeCam(T, yaw, pitch, d) {
  controls.target.copy(T);
  camera.position.set(T.x + d * Math.cos(pitch) * Math.sin(yaw), T.y + d * Math.sin(pitch), T.z + d * Math.cos(pitch) * Math.cos(yaw));
  camera.lookAt(T);
}
function fitDist(w, h, margin = 1.08) {
  const vf = camera.fov * Math.PI / 180, t = Math.tan(vf / 2);
  const W = G.w || 1000, H = G.h || 700, We = Math.max(200, W - (G.padR || 0)), He = Math.max(200, H - (G.padB || 0));
  return Math.max((w / 2) / (t * We / H), (h / 2) / (t * He / H)) * margin;
}
let flyA = null;
function flyTo(v, dur = 950, done) {
  if (!G.ok) { if (done) done(); return; }
  cancelAnim(flyA);
  const s0 = camSph();
  const T1 = v.target ? new THREE.Vector3(v.target[0], v.target[1], v.target[2]) : s0.target.clone();
  let dy = (v.yaw == null ? s0.yaw : v.yaw) - s0.yaw;
  while (dy > Math.PI) dy -= 2 * Math.PI;
  while (dy < -Math.PI) dy += 2 * Math.PI;
  const y1 = s0.yaw + dy, p1 = v.pitch == null ? s0.pitch : v.pitch, d1 = v.dist == null ? s0.d : v.dist;
  const T0 = s0.target.clone(), TT = new THREE.Vector3();
  controls.enabled = false;
  flyA = anim(dur, k => {
    const e = ease(k);
    TT.copy(T0).lerp(T1, e);
    placeCam(TT, lerp(s0.yaw, y1, e), lerp(s0.pitch, p1, e), lerp(s0.d, d1, e));
  }, () => { controls.enabled = true; flyA = null; if (done) done(); });
}

/* ---------- labels overlay ---------- */
class Labels {
  constructor(root) { this.root = root; this.items = []; this.v = new THREE.Vector3(); }
  add(o) {
    const el = document.createElement('div');
    el.className = 'lb ' + (o.cls || '');
    el.innerHTML = o.html || '';
    if (o.color) el.style.color = o.color;
    if (o.cvar) el.style.setProperty('--c', o.cvar);
    el.style.display = 'none';
    if (o.onClick) { el.addEventListener('click', e => { e.stopPropagation(); o.onClick(o); }); el.addEventListener('pointerdown', e => e.stopPropagation()); }
    if (o.onEnter) el.addEventListener('pointerenter', () => o.onEnter(o));
    if (o.onLeave) el.addEventListener('pointerleave', () => o.onLeave(o));
    this.root.appendChild(el);
    const it = Object.assign({ on: true, pri: 1, anchor: 'b', dx: 0, dy: 0, w: 0, h: 0, shown: false }, o, { el });
    this.items.push(it);
    return it;
  }
  set(it, patch) {
    if (patch.html != null && patch.html !== it.html) { it.html = patch.html; it.el.innerHTML = patch.html; it.w = 0; }
    if (patch.cls != null && patch.cls !== it.cls) { it.cls = patch.cls; it.el.className = 'lb ' + patch.cls; it.w = 0; }
    ['on', 'pri', 'always', 'dx', 'dy'].forEach(k => { if (patch[k] != null) it[k] = patch[k]; });
    invalidate();
  }
  remove(filter) {
    this.items = this.items.filter(it => { if (filter(it)) { it.el.remove(); return false; } return true; });
  }
  clear() { this.items.forEach(it => it.el.remove()); this.items = []; }
  update() {
    const W = G.w, H = G.h, v = this.v;
    const vis = [];
    for (const it of this.items) {
      if (!it.on) { if (it.shown) { it.el.style.display = 'none'; it.shown = false; } continue; }
      const p = typeof it.pos === 'function' ? it.pos() : it.pos;
      if (!p) { if (it.shown) { it.el.style.display = 'none'; it.shown = false; } continue; }
      v.copy(p).project(camera);
      if (v.z > 1 || v.z < -1 || v.x < -1.15 || v.x > 1.15 || v.y < -1.15 || v.y > 1.15) {
        if (it.shown) { it.el.style.display = 'none'; it.shown = false; } continue;
      }
      it.sx = (v.x * 0.5 + 0.5) * W + it.dx; it.sy = (-v.y * 0.5 + 0.5) * H + it.dy; it.sz = v.z;
      vis.push(it);
    }
    vis.sort((a, b) => (b.pri - a.pri) || (a.sz - b.sz));
    const placed = [];
    for (const it of vis) {
      if (!it.shown) { it.el.style.display = ''; }
      if (!it.w) { it.w = it.el.offsetWidth; it.h = it.el.offsetHeight; }
      let x0, y0;
      if (it.anchor === 'c') { x0 = it.sx - it.w / 2; y0 = it.sy - it.h / 2; }
      else if (it.anchor === 'l') { x0 = it.sx; y0 = it.sy - it.h / 2; }
      else if (it.anchor === 'r') { x0 = it.sx - it.w; y0 = it.sy - it.h / 2; }
      else if (it.anchor === 't') { x0 = it.sx - it.w / 2; y0 = it.sy; }
      else { x0 = it.sx - it.w / 2; y0 = it.sy - it.h; }
      const r = { x0: x0 - 2, y0: y0 - 1, x1: x0 + it.w + 2, y1: y0 + it.h + 1 };
      const off = r.x1 < 0 || r.x0 > W || r.y1 < 0 || r.y0 > H;
      let hit = off;
      if (!hit && !it.always) { for (const q of placed) { if (r.x0 < q.x1 && r.x1 > q.x0 && r.y0 < q.y1 && r.y1 > q.y0) { hit = true; break; } } }
      if (hit) { it.el.style.display = 'none'; it.shown = false; continue; }
      if (!it.ghost) placed.push(r);
      it.el.style.display = ''; it.shown = true;
      it.el.style.transform = `translate3d(${Math.round(x0)}px,${Math.round(y0)}px,0)`;
    }
  }
}

/* ---------- picking & pointer ---------- */
const ray = typeof THREE !== 'undefined' ? new THREE.Raycaster() : null;
const mouse = typeof THREE !== 'undefined' ? new THREE.Vector2() : null;
function visibleDeep(o) { while (o) { if (!o.visible) return false; o = o.parent; } return true; }
function pickAt(cx, cy) {
  const M = G.mode; if (!M || !M.pickables) return null;
  const rect = renderer.domElement.getBoundingClientRect();
  mouse.set(((cx - rect.left) / rect.width) * 2 - 1, -((cy - rect.top) / rect.height) * 2 + 1);
  ray.setFromCamera(mouse, camera);
  const hits = ray.intersectObjects(M.pickables, false);
  for (const h of hits) {
    const o = h.object;
    if (!visibleDeep(o)) continue;
    if (o.userData.pickIf && !o.userData.pickIf()) continue;
    return { obj: o, data: o.userData, point: h.point };
  }
  return null;
}
let hoverRAF = 0, lastPtr = null, downAt = null;
function bindPointer(canvas) {
  canvas.addEventListener('pointerdown', e => { downAt = { x: e.clientX, y: e.clientY, t: performance.now() }; });
  canvas.addEventListener('pointermove', e => {
    lastPtr = { x: e.clientX, y: e.clientY };
    if (e.buttons) return;
    if (!hoverRAF) hoverRAF = requestAnimationFrame(() => {
      hoverRAF = 0;
      if (!lastPtr || !G.mode) return;
      const h = pickAt(lastPtr.x, lastPtr.y);
      if (G.mode.hover) G.mode.hover(h, lastPtr);
      canvas.style.cursor = h ? 'pointer' : 'grab';
    });
  });
  canvas.addEventListener('pointerleave', () => { lastPtr = null; if (G.mode && G.mode.hover) G.mode.hover(null); hideTip(); });
  canvas.addEventListener('pointerup', e => {
    if (!downAt) return;
    const moved = Math.hypot(e.clientX - downAt.x, e.clientY - downAt.y);
    downAt = null;
    if (moved > 6) return;
    const h = pickAt(e.clientX, e.clientY);
    if (G.mode && G.mode.click) G.mode.click(h, e);
  });
}

/* ---------- tooltip, hint ---------- */
function showTip(html, ptr) {
  const tip = $('#tip'); if (!ptr) return;
  tip.innerHTML = html; tip.hidden = false;
  const vp = $('#vp').getBoundingClientRect();
  let x = ptr.x - vp.left + 14, y = ptr.y - vp.top + 14;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  if (x + w > vp.width - 8) x = ptr.x - vp.left - w - 14;
  if (y + h > vp.height - 8) y = ptr.y - vp.top - h - 14;
  tip.style.left = Math.max(6, x) + 'px'; tip.style.top = Math.max(6, y) + 'px';
}
function hideTip() { const t = $('#tip'); if (t) t.hidden = true; }
let hintTimer = 0;
function setHint(txt) { const h = $('#hint'); h.textContent = txt; h.style.opacity = txt ? 1 : 0; h.hidden = !txt; clearTimeout(hintTimer); if (txt) hintTimer = setTimeout(hideHint, 9000); }
function hideHint() { const h = $('#hint'); if (h) h.style.opacity = 0; }

/* ---------- glow, stars, particle flows (the pyramid's luminous language) ---------- */
let _glowTex = null;
function glowTex() {
  if (_glowTex) return _glowTex;
  const c = document.createElement('canvas'); c.width = c.height = 64;
  const g = c.getContext('2d'), r = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  r.addColorStop(0, 'rgba(255,255,255,1)'); r.addColorStop(0.22, 'rgba(255,255,255,.55)'); r.addColorStop(0.55, 'rgba(255,255,255,.12)'); r.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = r; g.fillRect(0, 0, 64, 64);
  _glowTex = new THREE.CanvasTexture(c);
  return _glowTex;
}
function glowSprite(color, size, opacity = 0.5) {
  const m = new THREE.SpriteMaterial({ map: glowTex(), color: col(color), transparent: true, opacity, depthWrite: false, blending: THREE.AdditiveBlending });
  const s = new THREE.Sprite(m); s.scale.setScalar(size); return s;
}
function starfield(n = 1400, r0 = 700, r1 = 1600) {
  const pos = [], colr = [], c1 = col('#8fa3c7'), c2 = col('#f0b45a'), c3 = col('#5ad1ff');
  for (let i = 0; i < n; i++) {
    const u = Math.random() * 2 - 1, th = Math.random() * Math.PI * 2, r = r0 + Math.random() * (r1 - r0), q = Math.sqrt(1 - u * u);
    pos.push(r * q * Math.cos(th), r * u * 0.7, r * q * Math.sin(th));
    const c = Math.random() < 0.08 ? c2 : Math.random() < 0.12 ? c3 : c1; colr.push(c.r, c.g, c.b);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(colr, 3));
  return new THREE.Points(g, new THREE.PointsMaterial({ size: 1.4, sizeAttenuation: false, vertexColors: true, transparent: true, opacity: 0.55, depthWrite: false, fog: false }));
}
function dust(n, rx, y0, y1, rz) {
  const pos = [];
  for (let i = 0; i < n; i++) pos.push((Math.random() * 2 - 1) * rx, y0 + Math.random() * (y1 - y0), (Math.random() * 2 - 1) * rz);
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  return new THREE.Points(g, new THREE.PointsMaterial({ size: 1.6, sizeAttenuation: false, color: col('#6f87a8'), transparent: true, opacity: 0.35, depthWrite: false }));
}
function makeFlow(curve, n, color, size, speed, opacity = 0.9) {
  const g = new THREE.Group(), sprites = [];
  for (let i = 0; i < n; i++) { const s = glowSprite(color, size, opacity); g.add(s); sprites.push(s); }
  return { g, curve, sprites, speed, phase: Math.random(), fade: 0 };
}
function tickFlows(flows, t) {
  flows.forEach(f => {
    const n = f.sprites.length;
    f.sprites.forEach((s, i) => { const u = ((t * f.speed / 1000 + f.phase + i / n) % 1 + 1) % 1; f.curve.getPointAt(u, s.position); s.material.opacity = (f.op != null ? f.op : 0.9) * Math.sin(Math.PI * Math.min(1, u * 1.0001)) ** 0.35; });
  });
}
function edgesOf(mesh, color, opacity = 0.9) {
  const l = new THREE.LineSegments(new THREE.EdgesGeometry(mesh.geometry), new THREE.LineBasicMaterial({ color: col(color), transparent: true, opacity, depthWrite: false }));
  mesh.add(l); return l;
}
function basicMat(c, o = {}) { return new THREE.MeshBasicMaterial(Object.assign({ color: col(c), transparent: true, depthWrite: false }, o)); }

/* ---------- small three helpers ---------- */
function col(hex) { return new THREE.Color(hex); }
function stdMat(c, o = {}) { return new THREE.MeshStandardMaterial(Object.assign({ color: col(c), roughness: 0.82, metalness: 0.02 }, o)); }
function lineMat(c, o = {}) { return new THREE.LineBasicMaterial(Object.assign({ color: col(c) }, o)); }
function disposeTree(o) {
  o.traverse(n => { if (n.geometry) n.geometry.dispose(); if (n.material) { (Array.isArray(n.material) ? n.material : [n.material]).forEach(m => m.dispose()); } });
}
function arcCurve(a, b, h) {
  const m = a.clone().add(b).multiplyScalar(0.5); m.y += h;
  return new THREE.QuadraticBezierCurve3(a, m, b);
}

/* ---------- 和整个项目的链接 ----------
   网站版由 yaocheng/site.py 写入 id 为 XL 的 JSON 数据块：{home: 看板首页, hub: 全景页, ids: {co|drug|tech|mat: {本页 id: 全景页里的键}}}。
   单独打开（artifact 版）时没有 XL，这些按钮都不出现。 */
const XL = (() => { try { const el = document.getElementById('XL'); return el ? JSON.parse(el.textContent) : {}; } catch (e) { return {}; } })();
function xlHref(k, id) { const key = ((XL.ids || {})[k] || {})[id]; return key && XL.hub ? XL.hub + '#' + key : ''; }
function xlBtn(k, id) { const u = xlHref(k, id); return u ? `<a class="btn xl" href="${esc(u)}" target="_top">在整个项目里看 ↗</a>` : ''; }
function xlHome() { const a = document.getElementById('homeLink'); if (a && XL.home) { a.href = XL.home; a.hidden = false; } const b = document.getElementById('hubLink'); if (b && XL.hub) { b.href = XL.hub; b.hidden = false; } }
