/* ===== main: modes, overlays, routing ===== */
const MODES = { box: BoxMode, tree: TreeMode };
const camMem = {};
function setMode(id, first) {
  if (G.modeId === id && !first) return;
  if (G.ok && G.modeId) { const s = camSph(); camMem[G.modeId] = { target: [s.target.x, s.target.y, s.target.z], yaw: s.yaw, pitch: s.pitch, dist: s.d }; }
  if (typeof stopTour === 'function') stopTour();
  G.modeId = id; G.mode = MODES[id];
  $('#tab-box').setAttribute('aria-selected', id === 'box'); $('#tab-tree').setAttribute('aria-selected', id === 'tree');
  $('#lb-box').hidden = id !== 'box'; $('#lb-tree').hidden = id !== 'tree';
  hideTip();
  if (G.ok) {
    controls.autoRotate = false;
    if (camMem[id]) { const v = camMem[id]; placeCam(new THREE.Vector3(...v.target), v.yaw, v.pitch, v.dist); }
    else if (id === 'box') { const v = worldCam(); placeCam(new THREE.Vector3(...v.target), v.yaw, v.pitch, v.dist); }
    else { const v = treeCam('free'); placeCam(new THREE.Vector3(...v.target), v.yaw, v.pitch, v.dist); TREE.view = 'free'; }
    controls.minDistance = 30; controls.maxDistance = 900;
  }
  setHint(G.ok ? (id === 'box' ? '拖动旋转 · 滚轮缩放 · 点击盒子打开' : '拖动旋转 · 点一项技术看来龙去脉 · 点果实看它站在哪些技术上') : '');
  try { history.replaceState(null, '', '#' + id); } catch (e) { }
  renderLedger(); renderCrumbs(); renderTools(); invalidate();
  const by = $('#bigyear'); if (by) by.hidden = true;
}
function crumbBtn(txt, act) { return `<button data-c="${act}">${esc(txt)}</button>`; }
function renderCrumbs() {
  const el = $('#crumbs'); const sep = '<span class="sep">›</span>';
  let h = '';
  if (G.modeId === 'box') {
    const st = BOX.st;
    h = crumbBtn('产业空间', 'world');
    if (st.co) h += sep + crumbBtn(DATA.cos[st.co].zh, 'co');
    if (st.face) h += sep + crumbBtn(FACE[st.face].n, 'face');
  } else {
    const st = TREE.st;
    h = crumbBtn('技术树 · 全行业', 'all');
    if (st.co) h += sep + crumbBtn(DATA.cos[st.co].zh + ' 的路径', 'tco');
    if (st.sel) {
      const s = st.sel; let t = '';
      if (s.k === 'node') t = NODE[s.id].n;
      else if (s.k === 'pillar') t = PILLAR[s.id].n;
      else { const f = TREE.fp && [...TREE.fp.exact, ...TREE.fp.inf].find(x => x.id === s.id); t = f ? (f.kind === 'inf' ? TR.mods[f.mod] + ' · 推断' : f.d.n) : '果实'; }
      h += sep + crumbBtn(shortName(t, 14), 'sel');
    }
  }
  el.innerHTML = h;
}
$('#crumbs').addEventListener('click', e => {
  const b = e.target.closest('[data-c]'); if (!b) return;
  const c = b.dataset.c;
  if (G.modeId === 'box') { if (c === 'world') closeCompany(); else if (c === 'co' && BOX.st.face) unfocusFace(); }
  else { if (c === 'all') { TREE.st.sel = null; setFootprint(null); treeView('free'); } else if (c === 'tco') treeSelect(null); }
});
function renderTools() {
  renderLegend();
  const t = $('#tools'), b = $('#bbar');
  if (!G.ok) { t.innerHTML = ''; b.innerHTML = ''; return; }
  if (G.modeId === 'box') {
    t.innerHTML = BOX.st.co ? `<button data-t="net">盒子全貌</button><button data-t="close">合上盒子</button>` : `<button data-t="world">斜视</button><button data-t="top">俯视</button>`;
    b.innerHTML = `<span class="lbl">盒子上的消息</span>${WINS.map(w => `<button data-w="${w.id}" class="${BOX.st.win === w.id ? 'on' : ''}">${w.n}</button>`).join('')}<span class="sp"></span><span class="note">${BOX.st.co ? '点柱子看完整数据 · Esc 返回' : '点击盒子打开 · 悬停看关系 · 拖动旋转'}</span>`;
  } else {
    const v = TREE.view || 'side';
    t.innerHTML = `<button data-t="free" class="${v === 'free' ? 'on' : ''}">斜视 · 全貌</button><button data-t="side" class="${v === 'side' ? 'on' : ''}">侧视 · 生长</button><button data-t="tree-top" class="${v === 'top' ? 'on' : ''}">俯视 · 年轮</button>`;
    const yr = TREE.st.year;
    const MS = [[1953, 'DNA 双螺旋'], [1975, '杂交瘤'], [1998, 'RNA 干扰'], [2012, 'CRISPR'], [2020, 'AI 结构预测'], [2030, '现在与未来']];
    b.innerHTML = `<button data-t="play" class="play ${TREE.st.playing ? 'on' : ''}" aria-label="播放生长演进">${TREE.st.playing ? '❚❚ 暂停' : '▶ 生长演进'}</button><span class="ms">${MS.map(m => `<button data-y="${m[0]}" title="${m[1]}">${m[0] === 2030 ? '2026+' : m[0]}</button>`).join('')}</span><div class="yr"><input id="yr" type="range" min="1950" max="2030" step="0.5" value="${yr}" aria-label="年份"><b id="yrv">${yr >= 2026.5 ? '2026+' : Math.floor(yr)}</b></div>${TREE.st.co ? `<button data-t="tour" class="${TREE.touring ? 'on' : ''}">${TREE.touring ? '停止' : '沿 ' + esc(DATA.cos[TREE.st.co].zh) + ' 的路径走一遍'}</button>` : ''}`;
  }
  syncPads();
}
function syncPads() { if (G.ok) { const bb = $('#bbar'); const nb = bb.offsetHeight + 24; if (Math.abs(nb - (G.padB || 0)) > 4) resize(); } }
$('#tools').addEventListener('click', e => {
  const b = e.target.closest('[data-t]'); if (!b) return;
  const t = b.dataset.t;
  if (t === 'world') boxView('world'); else if (t === 'top') boxView('top');
  else if (t === 'net') { if (BOX.st.face) unfocusFace(); else boxView('net'); }
  else if (t === 'close') closeCompany();
  else if (t === 'side') treeView('side'); else if (t === 'tree-top') treeView('top'); else if (t === 'free') treeView('free');
});
$('#bbar').addEventListener('click', e => {
  const w = e.target.closest('[data-w]'); if (w) { setWin(w.dataset.w); return; }
  const p = e.target.closest('[data-t="play"]'); if (p) playGrowth();
  const tb = e.target.closest('[data-t="tour"]'); if (tb) tourPath();
  const ms = e.target.closest('[data-y]'); if (ms) { if (TREE.st.playing) { TREE.st.playing = false; cancelAnim(playA); controls.autoRotate = false; renderTools(); } applyYear(+ms.dataset.y); syncYearUI(); fitYearView(); }
});
$('#bbar').addEventListener('input', e => {
  if (e.target.id !== 'yr') return;
  if (TREE.st.playing) { TREE.st.playing = false; cancelAnim(playA); controls.autoRotate = false; }
  applyYear(+e.target.value); syncYearUI();
});
$('#bbar').addEventListener('change', e => { if (e.target.id === 'yr') { renderTools(); fitYearView(); } });
function renderLegend() {
  const el = $('#legend');
  if (!G.ok || (G.modeId === 'box' && BOX.st.co)) { el.innerHTML = ''; return; }
  if (G.modeId === 'box') {
    el.innerHTML = `<div class="row"><b>盒子</b>公司，越大市值越高 · <span class="k"><i style="background:var(--g-pharma)"></i>跨国药企</span><span class="k"><i style="background:var(--g-biotech)"></i>生物科技</span><span class="k"><i style="background:var(--g-china)"></i>中国创新药</span><span class="k"><i style="background:var(--g-cxo)"></i>外包与工具</span></div>
      <div class="row"><b>小方块</b>新消息，颜色 = 它在盒子里的那一面 · ${FACES.map(f => `<span class="k"><i style="background:var(--${f.tok})"></i>${esc(f.n)}</span>`).join('')}</div>
      <div class="row"><b>光线</b><span class="k" style="color:var(--bad)"><span class="ln" style="background:var(--bad)"></span>竞争</span><span class="k" style="color:var(--good)"><span class="ln" style="background:var(--good)"></span>合作</span><span class="k" style="color:var(--cool)"><span class="ln" style="background:var(--cool)"></span>人才流动</span></div>`;
  } else {
    el.innerHTML = `<div class="row"><b>光点</b>一项技术，越大越关键，颜色 = 八个方向</div>
      <div class="row"><b>金色果实</b>公司的药物 · 实心 已上市 · 环 III 期 / 申报 · 锥 早中期 · 虚框 按形态推断</div>
      <div class="row"><b>金线</b>公司的技术路径；选中技术时，是它一路通往树根的来龙去脉</div>`;
  }
}
$('#tab-box').addEventListener('click', () => setMode('box'));
$('#tab-tree').addEventListener('click', () => setMode('tree'));
window.addEventListener('keydown', e => {
  if (e.key === 'Escape' && G.mode && G.mode.back) { G.mode.back(); renderCrumbs(); }
  if ((e.key === 'ArrowLeft' || e.key === 'ArrowRight') && document.activeElement && document.activeElement.getAttribute('role') === 'tab') { setMode(G.modeId === 'box' ? 'tree' : 'box'); $(G.modeId === 'box' ? '#tab-box' : '#tab-tree').focus(); }
});

/* ---------- 深链接：#box.<公司>、#tree.<技术>、#tree.co.<公司>（全景页和其他模块从这里跳进来） ---------- */
function openHash(h) {
  const p = h.split('.').filter(Boolean); if (p.length < 2) return;
  try {
    if (p[0] === 'tree') {
      if (p[1] === 'co' && DATA.cos[p[2]]) { TREE.st.sel = null; setFootprint(p[2]); }
      else if (NODE[p[1]]) treeSelect({ k: 'node', id: p[1] });
    } else if (DATA.cos[p[1]]) openCompany(p[1]);
    history.replaceState(null, '', '#' + p.join('.'));
  } catch (e) { console.error('深链接', h, e); }
}

/* ---------- boot ---------- */
(function boot() {
  $('#asof').textContent = ASOF;
  const lb = $('#labels'); lb.innerHTML = '<div id="lb-box"></div><div id="lb-tree" hidden></div>';
  wireLedger();
  const ok = initGL();
  if (ok) {
    try { buildBoxScene(); } catch (e) { console.error('box scene', e); }
    try { buildTreeScene(); } catch (e) { console.error('tree scene', e); }
  } else {
    $('#nogl').hidden = false;
  }
  xlHome();
  const h = (location.hash || '').replace('#', '');
  setMode(h.split('.')[0] === 'tree' ? 'tree' : 'box', true);
  openHash(h);
  window.addEventListener('hashchange', () => { const h2 = (location.hash || '').replace('#', ''); const m = h2.split('.')[0] === 'tree' ? 'tree' : 'box'; if (m !== G.modeId) setMode(m); openHash(h2); });
  if (window.claude && window.claude.hot && window.claude.hot.snapshot) {
    try { window.claude.hot.snapshot(() => ({ mode: G.modeId })); } catch (e) { }
  }
})();
