/* ===== plane: the archive's decomposition laid flat — 海外锚点 | 环节 · 物料 | 国内映射, lines styled by evidence ===== */
const PLANE = { frame: null };
const EV_RANK = { rev: 3, rel: 2, cap: 1, '': 0 };
function frameModel(f) {
  const arts = new Set(f.src);
  const rows = f.segs.map((s, i) => ({ i, s, mats: s.mat.slice(), dom: [] }));
  const domAt = {};
  const addDom = (row, id, ev, why) => {
    const c = CO[id]; if (!c || c.r !== 'cn') return;
    if (domAt[id] != null) { const r0 = rows[domAt[id]]; const e = r0.dom.find(x => x.id === id); if (EV_RANK[ev] > EV_RANK[e.ev]) e.ev = ev; if (domAt[id] !== row.i) (e.also = e.also || new Set()).add(row.i); return; }
    domAt[id] = row.i; row.dom.push({ id, ev: ev || '', why: why || '' });
  };
  rows.forEach(r => (r.s.dm || []).forEach(x => addDom(r, x[0], x[1], '框架中点名')));
  rows.forEach(r => r.mats.forEach(m => MAT[m].sup.filter(x => x[1] === 'cn' && x[3]).sort((a, b) => EV_RANK[b[3]] - EV_RANK[a[3]]).slice(0, 4).forEach(x => addDom(r, x[0], x[3], x[2]))));
  rows.forEach(r => r.dom.sort((a, b) => EV_RANK[b.ev] - EV_RANK[a.ev]).splice(7));
  // anchors: overseas companies the frame's own articles map from; fall back to overseas suppliers of the segment materials
  const anc = {}, edges = [];
  DATA.rels.forEach(r => {
    if (!arts.has(r.src)) return;
    const A = CO[r.a], B = CO[r.b];
    const ovId = A && A.r === 'ov' ? r.a : B && B.r === 'ov' ? r.b : null; if (!ovId) return;
    const other = ovId === r.a ? r.b : r.a;
    if (CO[other] && CO[other].r === 'cn' && domAt[other] == null) { const row = rows.find(rw => rw.mats.some(m => (CO[other].mt || []).includes(m))) || rows[rows.length - 1]; addDom(row, other, r.ev, ''); }
    (anc[ovId] = anc[ovId] || { id: ovId, rows: new Set() });
    if (domAt[other] != null) { anc[ovId].rows.add(domAt[other]); edges.push({ a: ovId, b: other, kind: 'co', ev: r.ev, t: r.t }); }
    else if (MAT[other]) { const row = rows.find(rw => rw.mats.includes(other)); if (row) { anc[ovId].rows.add(row.i); edges.push({ a: ovId, b: other, kind: 'mat', ev: r.ev, t: r.t }); } }
  });
  if (Object.keys(anc).length < 3) rows.forEach(r => r.mats.forEach(m => MAT[m].sup.filter(x => x[1] === 'ov').slice(0, 2).forEach(x => {
    if (!CO[x[0]]) return; (anc[x[0]] = anc[x[0]] || { id: x[0], rows: new Set(), sup: true }).rows.add(r.i); edges.push({ a: x[0], b: m, kind: 'mat', ev: x[3] || '', t: x[2], sup: true });
  })));
  return { rows, anc: Object.values(anc).slice(0, 14), edges };
}
function planeSVG(f, W) {
  const M = frameModel(f);
  const cL = Math.round(W * 0.2), cM0 = Math.round(W * 0.27), cM1 = Math.round(W * 0.62), cR = Math.round(W * 0.69), T0 = 38, RH = 21;
  let y = T0 + 6; const pos = {};
  M.rows.forEach(r => {
    const mh = 44 + Math.ceil(r.mats.length / 2) * 22, dh = Math.max(1, r.dom.length) * RH + 10;
    r.y0 = y; r.h = Math.max(mh, dh, 56); r.y1 = y + r.h;
    r.dom.forEach((d, k) => { pos['co:' + d.id] = { x: cR, y: y + 12 + k * RH + (r.h - Math.max(1, r.dom.length) * RH) / 2 }; });
    r.mats.forEach((m, k) => { pos['mat:' + m] = { x: cM0 + 14 + (k % 2) * ((cM1 - cM0) / 2), y: y + 40 + Math.floor(k / 2) * 22 }; });
    y += r.h + 10;
  });
  const Ht = Math.max(y + 8, 220);
  // anchors at the mean row of what they touch, then de-overlapped
  const aList = M.anc.map(a => { const rs = [...a.rows]; const yy = rs.length ? rs.reduce((s, i) => s + (M.rows[i].y0 + M.rows[i].h / 2), 0) / rs.length : T0 + 20; return { a, y: yy }; }).sort((p, q) => p.y - q.y);
  for (let i = 1; i < aList.length; i++) if (aList[i].y - aList[i - 1].y < 26) aList[i].y = aList[i - 1].y + 26;
  const over = aList.length ? aList[aList.length - 1].y - (Ht - 16) : 0; if (over > 0) aList.forEach(p => { p.y -= over; });
  aList.forEach(p => { pos['ov:' + p.a.id] = { x: cL, y: Math.max(T0 + 12, p.y) }; });
  const evStyle = ev => ev === 'rev' ? `stroke="${COLORS.ev.rev}" stroke-width="2.6"` : ev === 'rel' ? `stroke="${COLORS.ev.rel}" stroke-width="1.5"` : ev === 'cap' ? `stroke="${COLORS.ev.cap}" stroke-width="1.2" stroke-dasharray="4 4"` : 'stroke="#6c7f96" stroke-width="1" stroke-dasharray="2 4"';
  let g = `<text class="colh" x="${cL}" y="20" text-anchor="end">海外锚点 · 异动来源</text><text class="colh" x="${cM0}" y="20">环节 · 投入品</text><text class="colh" x="${cR + 12}" y="20">国内映射 · 同一角色</text>`;
  // segment boxes
  M.rows.forEach(r => {
    g += `<g class="seg"><rect x="${cM0}" y="${r.y0}" width="${cM1 - cM0}" height="${r.h}" rx="8"/><text class="sn" x="${cM0 + 12}" y="${r.y0 + 18}"><tspan class="num">${String(r.i + 1).padStart(2, '0')}</tspan> ${esc(short(r.s.n, 16))}</text>${r.s.one ? `<text class="so" x="${cM1 - 10}" y="${r.y0 + 18}" text-anchor="end">${esc(short(r.s.one, 18))}</text>` : ''}</g>`;
    if (r.dom.length) g += `<path class="brk" d="M${cM1} ${r.y0 + r.h / 2} H${cM1 + 10} M${cM1 + 10} ${pos['co:' + r.dom[0].id].y} V${pos['co:' + r.dom[r.dom.length - 1].id].y}" />`;
  });
  // edges: segment → domestic (evidence), anchor → domestic / material
  let e = '';
  M.rows.forEach(r => r.dom.forEach(d => { const p = pos['co:' + d.id]; e += `<path class="e" data-a="seg${r.i}" data-b="co:${d.id}" d="M${cM1 + 10} ${p.y} H${cR}" ${evStyle(d.ev)}/>`; }));
  M.edges.forEach(x => {
    const A = pos['ov:' + x.a], B = pos[(x.kind === 'co' ? 'co:' : 'mat:') + x.b]; if (!A || !B) return;
    const bx = x.kind === 'co' ? B.x - 4 : B.x - 8, mx = (A.x + bx) / 2;
    e += `<path class="e x" data-a="ov:${x.a}" data-b="${x.kind}:${x.b}" d="M${A.x + 8} ${A.y} C${mx} ${A.y} ${mx} ${B.y} ${bx} ${B.y}" fill="none" ${evStyle(x.ev)} opacity="${x.sup ? 0.45 : 0.9}"><title>${esc((CO[x.a] || {}).n + ' → ' + ((CO[x.b] || MAT[x.b]) || {}).n + '：' + (x.t || ''))}</title></path>`;
  });
  // nodes
  let n = '';
  M.rows.forEach(r => r.mats.forEach(m => { const p = pos['mat:' + m], mm = MAT[m]; n += `<g class="nd" data-k="mat" data-id="${m}" data-n="mat:${m}"><polygon points="${hexPts(p.x, p.y, 6)}" fill="${COLORS.st[mm.st]}" fill-opacity=".35" stroke="${COLORS.st[mm.st]}"/><text x="${p.x + 11}" y="${p.y + 4}">${esc(short(mm.n, 9))}</text></g>`; }));
  M.rows.forEach(r => r.dom.forEach(d => { const p = pos['co:' + d.id], c = CO[d.id]; n += `<g class="nd" data-k="co" data-id="${d.id}" data-n="co:${d.id}"><rect x="${p.x}" y="${p.y - 6}" width="12" height="12" rx="2" fill="none" stroke="${COLORS.cn}" stroke-width="1.6"/><text x="${p.x + 18}" y="${p.y + 4}">${esc(short(c.n, 10))}</text>${d.also ? `<text class="also" x="${p.x + 18 + Math.min(10, c.n.length) * 12 + 6}" y="${p.y + 4}">+${d.also.size}</text>` : ''}<title>${esc(c.n + (d.why ? '：' + d.why : ''))}</title></g>`; }));
  aList.forEach(p => { const c = CO[p.a.id], q = pos['ov:' + p.a.id]; n += `<g class="nd" data-k="co" data-id="${p.a.id}" data-n="ov:${p.a.id}"><rect x="${q.x - 4}" y="${q.y - 6}" width="12" height="12" rx="2" fill="none" stroke="${COLORS.ov}" stroke-width="1.6"/><text x="${q.x - 10}" y="${q.y + 4}" text-anchor="end">${esc(short(c.n, 12))}</text></g>`; });
  return `<svg class="plane-svg" viewBox="0 0 ${W} ${Ht}" width="${W}" height="${Ht}">${g}${e}${n}</svg>`;
}
function hexPts(x, y, r) { const o = []; for (let i = 0; i < 6; i++) { const a = Math.PI / 6 + i * Math.PI / 3; o.push((x + r * Math.cos(a)).toFixed(1) + ',' + (y + r * Math.sin(a)).toFixed(1)); } return o.join(' '); }
function methodView() {
  const ev = { cap: 0, rel: 0, rev: 0 }; DATA.rels.forEach(r => { ev[r.ev]++; });
  const steps = [['锚点', '海外异动', '美股或海外公司出现异常涨幅、放量或事件：收购、临床、财报、合作、论文、券商覆盖。'], ['环节', '沿工作流拆', '把锚点公司放回它所在的工作流：数据 → 合成 → 表达 → 表征 → 临床反馈 → 制造。'], ['投入品', '必需物料', '每个环节离不开哪些投入：试剂、耗材、设备、动物、数据、服务。'], ['供应商能力', '找同一角色', '不按名字像不像，而按角色找国内公司：NAUT 是“数据生产者”，所以对标嘉华药锐、景杰。'], ['证据', '分三档', `能力对标 ${ev.cap} · 关系证据 ${ev.rel} · 收入兑现 ${ev.rev}：越往后越硬。`], ['后验', '等兑现', '订单、复购、产能、份额、利润是否跟上；关联不会自动变成增量收入。']];
  const entries = [['市场入口', '涨幅、放量、多日延续、同链条共振'], ['事件入口', '财报、临床、审批、并购、合作、论文、券商覆盖'], ['产业入口', '投入品价格、招标询价、供应紧缺、截图、政策']];
  return `<div class="pm">
    <div class="pm-flow">${steps.map(([a, b, c], i) => `<div class="pm-s"><span class="num">${String(i + 1).padStart(2, '0')}</span><b>${a}</b><em>${b}</em><p>${esc(c)}</p></div>${i < steps.length - 1 ? '<i class="pm-ar"></i>' : ''}`).join('')}</div>
    <div class="pm-cols">
      <div><h4>三类线索入口</h4>${entries.map(([a, b]) => `<div class="pm-e"><b>${a}</b><span>${b}</span></div>`).join('')}</div>
      <div><h4>证据怎么画</h4><div class="pm-e"><svg width="54" height="10"><line x1="0" y1="5" x2="54" y2="5" stroke="${COLORS.ev.cap}" stroke-width="1.2" stroke-dasharray="4 4"/></svg><span><b>能力对标</b> 能做同样的事</span></div><div class="pm-e"><svg width="54" height="10"><line x1="0" y1="5" x2="54" y2="5" stroke="${COLORS.ev.rel}" stroke-width="1.5"/></svg><span><b>关系证据</b> 有公开合作、供货、授权或持股</span></div><div class="pm-e"><svg width="54" height="10"><line x1="0" y1="5" x2="54" y2="5" stroke="${COLORS.ev.rev}" stroke-width="2.8"/></svg><span><b>收入兑现</b> 已体现在收入、订单或自给率</span></div></div>
      <div><h4>平面怎么排</h4><div class="pm-e"><b>左</b><span>海外锚点：异动或事件的来源</span></div><div class="pm-e"><b>中</b><span>环节与投入品：按工作流从上到下，晶体颜色是供应状态</span></div><div class="pm-e"><b>右</b><span>国内映射：与环节同一行，线型就是证据强弱</span></div></div>
    </div>
    <h4>持续挖掘的八步</h4>
    <div class="pm-w">${DATA.workflow.map(w => `<div class="pm-wi"><span class="num">${esc(w.id.toUpperCase())}</span><b>${esc(w.n)}</b> ${tag('可信度 ' + w.conf, CONF_C[w.conf])}<p>${esc(w.one)}</p></div>`).join('')}</div>
    <div class="note">以上是分析报告对研究僧公开文章的归纳；作者没有公开完整的监控工具、参数和股票池。</div>
  </div>`;
}
function openPlane(fid) {
  const el = $('#plane'); if (!el) return;
  PLANE.frame = fid && FRAME[fid] ? fid : PLANE.frame || '';
  el.hidden = false; document.body.classList.add('plane-on');
  renderPlane();
  if (S.mode !== 'map') setMode('map', { fly: false });
}
function closePlane() { const el = $('#plane'); if (el) el.hidden = true; document.body.classList.remove('plane-on'); }
function renderPlane() {
  const el = $('#plane'); if (!el || el.hidden) return;
  const f = PLANE.frame ? FRAME[PLANE.frame] : null;
  const tabs = `<button class="ptab${!f ? ' on' : ''}" data-pf="">方法</button>` + FRAMES.map(x => `<button class="ptab${f && f.id === x.id ? ' on' : ''}" data-pf="${x.id}"><small>${esc(KIND_N[x.kind] || '')}</small>${esc(short(x.n, 14))}</button>`).join('');
  const W = Math.max(640, Math.min(1100, el.clientWidth - 48));
  let body = '';
  if (!f) body = methodView();
  else {
    body = `<div class="pf-h"><b>${esc(f.n)}</b><q>${esc(f.q)}</q><span class="src-l">来源：${f.src.map(a => srcRef('A:' + a)).join(' ')}</span></div>`;
    if (f.kind === 'rank' && f.axes) body += `<div class="pf-peek">${bumpChart(f, Math.min(W, 760), 250)}${f.note ? `<div class="note">${esc(f.note)}</div>` : ''}</div>`;
    if (f.kind === 'grid' && f.dims) body += `<div class="pf-peek">${framePeek(f)}</div>`;
    body += `<div class="pf-svg">${planeSVG(f, W)}</div>`;
  }
  el.innerHTML = `<div class="pl-top"><div><span class="pill" style="--c:#c3a6ff">拆解平面</span><b>研究僧随笔怎么拆一条供应链</b><span class="m">据研究僧（未外核）· 点任意公司或物料，回到三维空间追踪</span></div><button class="btn" data-act="close">回到空间 ✕</button></div><div class="ptabs">${tabs}</div><div class="pl-body">${body}</div>`;
}
function bindPlane() {
  const el = $('#plane'); if (!el) return;
  el.addEventListener('click', e => {
    if (e.target.closest('a')) return;
    if (e.target.closest('[data-act="close"]')) { closePlane(); return; }
    const t = e.target.closest('[data-pf]'); if (t) { PLANE.frame = t.dataset.pf; renderPlane(); return; }
    const k = e.target.closest('[data-k]'); if (k) { closePlane(); select(k.dataset.k, k.dataset.id); }
  });
  el.addEventListener('mouseover', e => {
    const nd = e.target.closest('.nd'); $$('.plane-svg .e.hl', el).forEach(x => x.classList.remove('hl'));
    el.classList.toggle('hov', !!nd);
    if (!nd) return; const key = nd.dataset.n;
    $$('.plane-svg .e', el).forEach(x => { if (x.dataset.a === key || x.dataset.b === key) x.classList.add('hl'); });
  });
  window.addEventListener('keydown', e => { if (e.key === 'Escape' && !el.hidden) closePlane(); });
  window.addEventListener('resize', () => { clearTimeout(bindPlane.t); bindPlane.t = setTimeout(renderPlane, 200); });
}
