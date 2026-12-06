/* ===== ledger: the 2D page (L2) that echoes whatever is lit in the space (L1) ===== */
const RUB = [['val', '价值量'], ['bar', '技术门槛'], ['ela', '业绩弹性'], ['cap', '扩产难度'], ['exp', '出海认证']];
const ROLE_C = { 框架: '#6fa8ff', 锚点: '#ffd98a', 环节: '#5ce6a0', 映射: '#ff8f7a', 跟踪: '#b493ff', 事件: '#ffb347' };
const F_C = { fin: '#ffcf5a', mkt: '#ff6fd2', pipe: '#5ad1ff', org: '#b493ff', deal: '#4fe3a1', pol: '#ff5e4d' };
const F_N = { fin: '财务', mkt: '市场', pipe: '管线', org: '组织', deal: '交易', pol: '政策' };
const ST_ORDER = ['hot', 'lock', 'shift', 'ok', 'new'];
const CONF_C = { 高: '#5ce6a0', 中: '#f0c75a', 低: '#ff9f43' };
const DBTL_N = { D: '设计 Design', B: '构建 Build', T: '测试 Test', L: '学习 Learn' };
const KIND_N = { loop: '闭环', layers: '分层', chain: '链条', rank: '排序', ladder: '阶梯', grid: '评分表' };
const LV_N = { approval: '审评审批', trade: '贸易', pricing: '定价', reimbursement: '医保支付', other: '其他', manufacturing: '制造', data: '数据', procurement: '采购', antitrust: '反垄断', environment: '环境' };
const PST_N = { in_force: '已生效', pending: '待落地', proposed: '提议中' };
const REGION_N = { US: '美国', CN: '中国', EU: '欧盟', JP: '日本', UK: '英国', KR: '韩国', GL: '全球' };

/* ---------- small builders ---------- */
const H = (eb, h2, p) => `<div class="lg-h"><div class="eb">${eb || ''}</div><h2>${h2}</h2>${p ? `<p>${p}</p>` : ''}</div>`;
const sec = (t, body, r = '', id = '') => body ? `<section class="sec"${id ? ` id="sec-${id}"` : ''}><h3>${t}${r ? `<span class="r">${r}</span>` : ''}</h3>${body}</section>` : '';
const tag = (t, c, cls = '') => `<span class="tag ${cls}" style="--c:${c || '#93a3b4'}">${esc(t)}</span>`;
const stTag = st => tag(ST_NAME[st] || st, COLORS.st[st]);
const evTag = ev => ev ? `<span class="ev ev-${ev}" title="${esc(EV_NAME[ev])}">${esc(EV_NAME[ev])}</span>` : '';
function chip(k, id, label, c, extra = '') { return `<button class="chip" data-k="${k}" data-id="${esc(id)}" style="--c:${c}"><i></i>${esc(label)}${extra}</button>`; }
const chipCo = (id, extra = '') => { const c = CO[id]; if (!c) return ''; return chip('co', id, c.n, c.kind === 'box' ? boxColor(c) : (c.r === 'cn' ? COLORS.cn : COLORS.ov), extra); };
const chipMat = (id, extra = '') => { const m = MAT[id]; return m ? chip('mat', id, m.n, COLORS.st[m.st], extra) : ''; };
const chipTech = id => { const t = TECH[id]; return t ? chip('tech', id, t.n, laneColor(t.ln), t.dos ? '<span class="c">档案</span>' : '') : ''; };
const chipDrug = id => { const d = DRUG[id]; return d ? chip('drug', id, d.n, '#ffd98a') : ''; };
const chips = arr => { const s = arr.filter(Boolean).join(''); return s ? `<div class="chips">${s}</div>` : ''; };
const staticChips = arr => arr && arr.length ? `<div class="chips">${arr.map(x => `<span class="chip static">${esc(x)}</span>`).join('')}</div>` : '';
function srcRef(s) {
  if (!s) return '';
  if (s.startsWith('A:')) { const a = ART[s.slice(2)]; return a ? `<a class="src" href="${esc(a.url)}" target="_blank" rel="noopener" title="${esc(a.title)}">研究僧 ${esc(a.d.slice(2))}</a>` : '<span class="src">研究僧</span>'; }
  if (s.startsWith('P:')) return '<span class="src">药物金字塔数据包</span>';
  if (/^https?:/.test(s)) return `<a class="src" href="${esc(s)}" target="_blank" rel="noopener">来源</a>`;
  return `<span class="src">${esc(s)}</span>`;
}
const artItem = id => { const a = ART[id]; if (!a) return ''; return `<div class="it" data-k="art" data-id="${a.id}"><span class="d">${esc(a.d)}</span><div class="b"><div class="t">${esc(a.title)}</div><div class="m">${tag(a.t, ROLE_C[a.t])} ${esc(a.trig || '')}</div></div></div>`; };
const lst = rows => rows && rows.length ? `<div class="list">${rows.join('')}</div>` : '';
const stageOf = u => { for (const [k, [a, b]] of Object.entries(DATA.stg)) if (u >= a && u < b + 1e-6) return k; return u > 1 ? 'pt' : 'tgt'; };
const posLine = (lane, st) => `<span class="sw" style="color:${laneColor(lane)};background:${laneColor(lane)}"></span>${esc((LANE[lane] || {}).n || '')} · ${esc(STAGE_NAME[st] || '')}`;

let CO_NAME = null;
function coByName(n) {
  if (!CO_NAME) { CO_NAME = {}; COS.forEach(c => { [c.n, c.en, String(c.n).split(/[ （(]/)[0], String(c.en || '').split(/[（(]/)[0].trim()].forEach(k => { if (k && !CO_NAME[k.toLowerCase()]) CO_NAME[k.toLowerCase()] = c.id; }); }); }
  const k = String(n || '').trim(), a = k.toLowerCase(), b = k.split(/[（(]/)[0].trim().toLowerCase();
  return CO_NAME[a] || CO_NAME[b] || null;
}
/* ---------- charts ---------- */
function ymOf(s) { const m = /^(\d{4})(?:-(\d{2}))?/.exec(s || ''); return m ? +m[1] + ((+m[2] || 6) - 0.5) / 12 : null; }
function seriesChart(sr, ext) {
  if (!sr || !sr.pts || !sr.pts.length) return '';
  const pts = sr.pts.map(p => ({ x: ymOf(p[0]), lab: p[0], y: p[1], n: p[2] || '' }));
  const W = 360, Hh = 150, L0 = 36, R0 = 12, T0 = 14, B0 = 26;
  if (pts.every(p => p.x != null) && pts.length > 1) {
    const ex = (ext && ext.pts || []).map(p => ({ x: ymOf(p[0]), lab: p[0], y: p[1], n: p[2] || '' })).filter(p => p.x != null);
    const all = pts.concat(ex), x0 = Math.min(...all.map(p => p.x)) - 0.04, x1 = Math.max(...all.map(p => p.x)) + 0.04;
    const y1 = Math.max(...all.map(p => p.y)) * 1.12, y0 = Math.min(0, Math.min(...all.map(p => p.y)) * 0.8);
    const X = x => L0 + (x - x0) / (x1 - x0) * (W - L0 - R0), Yv = y => T0 + (1 - (y - y0) / (y1 - y0)) * (Hh - T0 - B0);
    let g = '';
    for (let i = 0; i <= 3; i++) { const v = y0 + (y1 - y0) * i / 3, yy = Yv(v); g += `<line class="grid" x1="${L0}" x2="${W - R0}" y1="${yy}" y2="${yy}"/><text x="${L0 - 5}" y="${yy + 3}" text-anchor="end">${+v.toFixed(v < 10 ? 1 : 0)}</text>`; }
    const yrs = []; for (let y = Math.ceil(x0 * 4) / 4; y <= x1; y += 0.25) yrs.push(y);
    yrs.forEach(y => { const f = Math.round((y % 1) * 4); g += `<text x="${X(y)}" y="${Hh - 8}" text-anchor="middle">${f === 0 ? Math.round(y) : (Math.round((y % 1) * 12) + 1) + '月'}</text>`; });
    const path = (arr, cls, col) => arr.length > 1 ? `<polyline points="${arr.slice().sort((a, b) => a.x - b.x).map(p => X(p.x).toFixed(1) + ',' + Yv(p.y).toFixed(1)).join(' ')}" fill="none" stroke="${col}" stroke-width="1.4" stroke-dasharray="${cls}" opacity=".75"/>` : '';
    const dots = (arr, col, r) => arr.map(p => `<circle cx="${X(p.x).toFixed(1)}" cy="${Yv(p.y).toFixed(1)}" r="${r}" fill="${col}"><title>${esc(p.lab + ' · ' + p.y + (sr.u || '') + ' · ' + p.n)}</title></circle>`).join('');
    const lastP = pts.slice().sort((a, b) => a.x - b.x).slice(-1)[0];
    g += path(ex, '2 3', '#8fb3d9') + path(pts, '4 3', COLORS.gold) + dots(ex, '#8fb3d9', 3) + dots(pts, COLORS.gold2, 3.6);
    g += `<text class="val" x="${X(lastP.x) - 4}" y="${Yv(lastP.y) - 8}" text-anchor="end">${lastP.y}${esc(sr.u || '')}</text>`;
    return `<svg class="ch" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="${esc(sr.k)}">${g}</svg><div class="legend-in"><span><i style="background:${COLORS.gold2}"></i>${esc(sr.k)}（研究僧）</span>${ex.length ? `<span><i style="background:#8fb3d9"></i>${esc(ext.src || '外部报道')}</span>` : ''}</div>${sr.note ? `<div class="note">${esc(sr.note)}</div>` : ''}`;
  }
  // categorical bars
  const mx = Math.max(...pts.map(p => p.y)) * 1.15, bw = Math.min(56, (W - L0 - R0) / pts.length - 16);
  let g = '';
  pts.forEach((p, i) => { const cx = L0 + (i + 0.5) * (W - L0 - R0) / pts.length, h = (p.y / mx) * (Hh - T0 - B0), y = Hh - B0 - h;
    g += `<rect x="${cx - bw / 2}" y="${y}" width="${bw}" height="${h}" rx="3" fill="${COLORS.gold}" opacity="${0.45 + 0.55 * (i + 1) / pts.length}"><title>${esc(p.n)}</title></rect><text class="val" x="${cx}" y="${y - 5}" text-anchor="middle">${p.y}${esc(sr.u || '')}</text><text x="${cx}" y="${Hh - 9}" text-anchor="middle">${esc(p.lab)}</text>`; });
  return `<svg class="ch" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="${esc(sr.k)}"><line class="axis" x1="${L0 - 10}" x2="${W - R0}" y1="${Hh - B0}" y2="${Hh - B0}"/>${g}</svg><div class="note">${esc(sr.k)} · ${pts.map(p => esc(p.lab + '：' + p.n)).join('；')}</div>`;
}
function spark(vals, w = 360, h = 64, col = COLORS.cool) {
  if (!vals || vals.length < 2) return '';
  const mn = Math.min(...vals), mx = Math.max(...vals), X = i => i / (vals.length - 1) * w, Yv = v => 4 + (1 - (v - mn) / (mx - mn || 1)) * (h - 8);
  const pts = vals.map((v, i) => X(i).toFixed(1) + ',' + Yv(v).toFixed(1)).join(' ');
  return `<svg class="ch spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none"><polygon points="0,${h} ${pts} ${w},${h}" fill="${col}" opacity=".10"/><polyline points="${pts}" fill="none" stroke="${col}" stroke-width="1.5"/></svg>`;
}
function bars(rows, fmt, col = COLORS.gold) { // rows [{l, v, s}]
  if (!rows.length) return '';
  const mx = Math.max(...rows.map(r => Math.abs(r.v || 0)), 1e-9);
  return `<div class="hbars">${rows.map(r => `<div class="hb"${r.k ? ` data-k="${r.k}" data-id="${esc(r.id)}"` : ''}><span class="l">${esc(r.l)}</span><span class="bar"><i style="width:${(Math.abs(r.v || 0) / mx * 100).toFixed(1)}%;background:${r.c || col}"></i></span><span class="v num">${fmt(r.v)}${r.s ? ` <small class="${r.sc || ''}">${r.s}</small>` : ''}</span></div>`).join('')}</div>`;
}
function rubric(rub) {
  if (!rub) return '';
  const rows = RUB.filter(([k]) => rub[k] && rub[k][0] != null);
  if (!rows.length) return '';
  return `<div class="rub">${rows.map(([k, n]) => { const [v, t] = rub[k]; return `<div class="rr"><span class="l">${n}</span><span class="pips">${[1, 2, 3, 4, 5].map(i => `<i class="${i <= v ? 'on' : ''}"></i>`).join('')}</span><span class="t">${esc(t || '')}</span></div>`; }).join('')}</div>`;
}

/* ---------- home pages per mode ---------- */
function schematic() {
  const W = 360, Hh = 170, cx = 180;
  const ell = (y, rx, ry, c, n, sub) => `<ellipse cx="${cx}" cy="${y}" rx="${rx}" ry="${ry}" fill="${c}" fill-opacity=".05" stroke="${c}" stroke-opacity=".55"/><text class="lab" x="${cx - rx - 8}" y="${y + 4}" text-anchor="end" style="fill:${c}">${n}</text><text x="${cx + rx + 8}" y="${y + 4}">${sub}</text>`;
  let wedges = '';
  LANES.forEach(l => { const a = (l.a0 + l.a1) / 2; wedges += `<line x1="${cx}" y1="146" x2="${cx + 112 * Math.sin(a)}" y2="${146 + 22 * Math.cos(a)}" stroke="${l.color}" stroke-opacity=".5"/>`; });
  return `<svg class="ch schem" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="三层同构示意">
    ${wedges}
    ${ell(30, 64, 13, '#5ad1ff', '技术', TECHS.length + ' 项')}${ell(86, 88, 17, '#f0b45a', '关键物料', MATS.length + ' 类')}${ell(146, 112, 22, '#9cc2ff', '公司', COS.length + ' 家')}
    <line x1="${cx}" y1="30" x2="${cx}" y2="146" stroke="#ffd98a" stroke-dasharray="3 3"/><circle cx="${cx}" cy="30" r="3" fill="#ffd98a"/><circle cx="${cx}" cy="86" r="3" fill="#ffd98a"/><circle cx="${cx}" cy="146" r="3" fill="#ffd98a"/>
    <text x="${cx + 6}" y="60" style="fill:#ffd98a">同一角度、同一半径</text>
  </svg>`;
}
function homeOverview() {
  const st = {}; MATS.forEach(m => { st[m.st] = (st[m.st] || 0) + 1; });
  const hot = MATS.filter(m => m.st === 'hot' || m.st === 'lock').slice(0, 8);
  const feed = DATA.feed.slice(0, 10).map(e => feedItem(e));
  const up = DATA.upcoming.slice(0, 6).map(e => feedItem(e, true));
  const modes = MODES.filter(m => m.id !== 'overview').map(m => `<button class="facet" data-mode="${m.id}" style="--c:${MODE_C[m.id]}"><span class="h">${m.n}</span><span class="v">${esc(MODE_D[m.id])}</span></button>`).join('');
  return H(`<span class="pill">药城 · 统一空间</span> 数据截至 <span class="num">${esc(DATA.asOf)}</span>`, '技术、物料、公司<br>同在一座金字塔', `${TECHS.length} 项技术 · ${MATS.length} 类关键物料 · ${COS.length} 家公司 · ${DATA.rels.length} 条公开映射`)
    + sec('怎么读', schematic() + `<div class="read"><ol><li><b>角度 = 技术方向</b>：8 条赛道围成一圈，小分子与抗体在正前方。</li><li><b>半径 = 研发链条</b>：中心是靶点发现，向外依次是临床前、临床、生产，最外圈是流通与患者。</li><li><b>三层同构</b>：同一角度和半径上，上层是这一环节用的技术，中层是它消耗的物料，下层是供应它的公司。</li><li>点任何一个点，金线会穿过三层，一路追到相关的技术、物料和公司。</li></ol></div>`)
    + sec('换一种读法', `<div class="facets">${modes}</div>`, '位置不变，只换亮起的内容')
    + sec('赛道', `<div class="lanes">${LANES.map(l => `<button class="lane" data-lane="${l.id}" style="--c:${l.color}"><b>${esc(l.n)}</b><span>${esc(short(l.desc, 54))}</span></button>`).join('')}</div>`, '点击转到该方向')
    + sec('物料警报', stBar(st) + lst(hot.map(matItem)), `<button class="lnk" data-mode="mat">全部 ${MATS.length} 类 →</button>`)
    + sec('最近发生', lst(feed), `截至 ${esc(DATA.asOf)}`)
    + sec('接下来', lst(up));
}
const MODE_C = { tech: '#5ad1ff', mat: '#f0b45a', prod: '#5ce6a0', cap: '#ffd98a', talent: '#7fd4ff', policy: '#ff8f7a', map: '#c3a6ff' };
const MODE_D = { tech: '技术树生长、深度档案', mat: '48 类关键物料的状态与供应商', prod: '主力产品、管线、专利悬崖', cap: '营收、增速、交易流向', talent: '人才流动、组织与履历', policy: '世界地图上的政策与监管', map: '研究僧的公开映射与拆解法' };
function stBar(st) {
  const tot = MATS.length;
  return `<div class="stbar">${ST_ORDER.map(k => st[k] ? `<button class="seg" data-st="${k}" style="flex:${st[k]};--c:${COLORS.st[k]}" title="${esc(ST_NAME[k])}"><b>${st[k]}</b></button>` : '').join('')}</div><div class="stleg">${ST_ORDER.map(k => `<span><i style="background:${COLORS.st[k]}"></i>${esc(ST_NAME[k])}</span>`).join('')}</div>`;
}
const matItem = m => `<div class="it" data-k="mat" data-id="${m.id}"><span class="sw" style="color:${COLORS.st[m.st]};background:${COLORS.st[m.st]}"></span><div class="b"><div class="t">${esc(m.n)} <span class="c">${esc(m.cat)}</span></div><div class="m">${esc(m.stt)}</div></div></div>`;
function feedItem(e, fut) {
  const c = CO[e.co];
  return `<div class="it"${c ? ` data-k="co" data-id="${c.id}"` : ''}><span class="d">${esc((e.d || '').slice(5))}</span><div class="b"><div class="t">${esc(e.t)}</div><div class="m">${c ? esc(c.n) + ' · ' : ''}<span style="color:${F_C[e.f] || '#9fb3c8'}">${esc(F_N[e.f] || e.f)}</span>${fut && e.cert ? ' · ' + esc(e.cert === 'expected' ? '预期' : e.cert === 'confirmed' ? '已确认' : e.cert) : ''}</div></div></div>`;
}
function homeTech() {
  const dos = Object.values(DOS).map(d => { const t = TECH[d.id] || TECHS.find(x => x.dos === d.id); return t ? `<div class="it" data-k="tech" data-id="${t.id}"><span class="sw" style="color:${laneColor(t.ln)};background:${laneColor(t.ln)}"></span><div class="b"><div class="t">${esc(d.n)}</div><div class="m">${esc(short(d.one, 64))}</div></div></div>` : ''; });
  const bySub = {}; TECHS.forEach(t => { (bySub[t.ln] = bySub[t.ln] || {}); (bySub[t.ln][t.sub] = bySub[t.ln][t.sub] || []).push(t); });
  const lanes = LANES.map(l => `<div class="lanegrp" style="--c:${l.color}"><button class="lane" data-lane="${l.id}"><b>${esc(l.n)}</b><span class="num">${TECHS.filter(t => t.ln === l.id).length} 项</span></button><div class="subs">${Object.entries(bySub[l.id] || {}).map(([s, arr]) => `<span>${esc(DATA.subdirs[s] || s)} <small class="num">${arr.length}</small></span>`).join('')}</div></div>`).join('');
  const heat = TECHS.slice().sort((a, b) => (b.cp.n1 || 0) - (a.cp.n1 || 0)).slice(0, 10);
  return H(`<span class="pill" style="--c:#5ad1ff">技术</span> 上层 · ${TECHS.length} 项`, '技术怎么一路长成今天', '每项技术按赛道和研发阶段落位，连线是“前置 → 后续”。14 项有深度档案：现状、难点、演化趋势、前沿进展与二级板块。')
    + sec('深度档案', lst(dos), Object.keys(DOS).length + ' 项')
    + sec('最近新闻最多', bars(heat.map(t => ({ l: t.n, v: t.cp.n1 || 0, k: 'tech', id: t.id, c: laneColor(t.ln) })), v => v + ' 条'), '近 90 天')
    + sec('赛道与二级方向', `<div class="lanegrps">${lanes}</div>`);
}
function homeMat() {
  const st = {}; MATS.forEach(m => { st[m.st] = (st[m.st] || 0) + 1; });
  const groups = ST_ORDER.map(k => { const arr = MATS.filter(m => m.st === k && (!S.matFilter || S.matFilter === k)); return arr.length ? `<div class="sub" style="color:${COLORS.st[k]}">${esc(ST_NAME[k])} · ${arr.length}</div>` + lst(arr.map(matItem)) : ''; }).join('');
  const ser = MATS.filter(m => m.series).map(m => `<div class="mini" data-k="mat" data-id="${m.id}"><div class="t">${esc(m.n)} <span class="c">${esc(m.series.k)}</span></div>${seriesChart(m.series, m.ext)}</div>`).join('');
  return H(`<span class="pill" style="--c:#f0b45a">物料监控</span> 中层 · ${MATS.length} 类`, '研发与生产的关键物料', '从训练数据、血清、高通量筛选板，到实验猴、修饰核苷、LNP 脂质、层析填料：每一类都标出状态、该盯的信号、海外与国内供应商，以及证据强弱。')
    + sec('状态分布', stBar(st), S.matFilter ? `<button class="lnk" data-st="">清除筛选</button>` : '点色块筛选')
    + sec('监控清单', groups)
    + sec('价格与国产化信号', ser)
    + sec('说明', `<div class="note">物料状态、数字与供应商关系主要来自研究僧随笔（作者公开文章，未逐条外核）与药物金字塔数据包；供应商证据分三档：<b>能力对标</b>（能做同样的事）· <b>关系证据</b>（公开合作或供货）· <b>收入兑现</b>（已体现在收入里）。</div>`);
}
function cliffRows() {
  const out = [];
  Object.entries(DET).forEach(([cid, d]) => (d.loe || []).forEach(l => {
    if (!l.yr || l.yr > 2032) return;
    const key = normName(l.p), m = (d.mkt || []).find(x => { const k2 = normName(x.n); return k2 && (k2.includes(key) || key.includes(k2)); });
    out.push({ cid, p: l.p, yr: l.yr, us: l.us, eu: l.eu, v: m ? m.v : null, cur: d.fin && d.fin.cur });
  }));
  return out.sort((a, b) => a.yr - b.yr || (b.v || 0) - (a.v || 0));
}
function homeProd() {
  const rows = cliffRows().slice(0, 24).map(r => `<tr data-k="co" data-id="${r.cid}"><td>${esc(r.p)}<div class="m">${esc(CO[r.cid].n)} · 美国 ${esc(r.us || '—')}</div></td><td style="color:${loeColor(r.yr)}">${r.yr}</td><td>${r.v != null ? fmtMoney(r.v, r.cur) : '—'}</td></tr>`).join('');
  const phases = {}; const per = [];
  BOX.list.forEach(c => { const d = DET[c.id]; if (!d || !d.pipe) return; const cnt = {}; (d.pipe.assets || []).forEach(a => { cnt[a.ph] = (cnt[a.ph] || 0) + 1; phases[a.ph] = (phases[a.ph] || 0) + 1; }); per.push({ c, cnt, n: (d.pipe.assets || []).length }); });
  const pr = per.filter(x => x.n).sort((a, b) => b.n - a.n).map(x => `<div class="hb" data-k="co" data-id="${x.c.id}"><span class="l">${esc(x.c.n)}</span><span class="bar stk">${PH_ORDER.map(ph => x.cnt[ph] ? `<i style="flex:${x.cnt[ph]};background:${PH_C[ph]}" title="${esc(DATA.phases[ph])} ${x.cnt[ph]}"></i>` : '').join('')}</span><span class="v num">${x.n}</span></div>`).join('');
  const up = DATA.upcoming.filter(e => e.f === 'pipe').slice(0, 8).map(e => feedItem(e, true));
  return H(`<span class="pill" style="--c:#5ce6a0">产品管线</span> 底层 · 公司`, '主力产品与专利悬崖', '每家核心公司上方环绕它的主力产品（大小 = 收入），颜色是核心专利到期时间：红 ≤2028 · 橙 2029–2031 · 绿 更晚。点公司，会在它上方立起管线金字塔。')
    + sec('专利悬崖', `<div class="tbl-w"><table class="tbl"><thead><tr><th>产品</th><th>到期</th><th>最近财年收入</th></tr></thead><tbody>${rows}</tbody></table></div>`, '2026–2032')
    + sec('管线阶段（各公司代表性资产）', `<div class="hbars">${pr}</div><div class="stleg">${PH_ORDER.map(ph => `<span><i style="background:${PH_C[ph]}"></i>${esc(DATA.phases[ph])}</span>`).join('')}</div>`)
    + sec('接下来的管线节点', lst(up));
}
function allDeals() {
  const out = DATA.deals.map(d => ({ d: d.d || '', a: d.a, b: d.b, w: d.w, t: d.t, v: d.v, usd: d.usd, k: d.k, pay: d.pay, src: '' }));
  DATA.rels.forEach(r => { if (r.k === 'deal') out.push({ d: (ART[r.src] || {}).d || '', a: r.a, b: r.b, w: (CO[r.b] || {}).n, t: r.t, v: '', usd: null, k: 'license', pay: r.pay, src: r.src }); });
  return out.sort((x, y) => (y.d || '').localeCompare(x.d || ''));
}
const DK_N = { license: '授权', ma: '并购', return: '股东回报', finance: '融资', divest: '剥离' };
function dealItem(x) {
  const A = CO[x.a], B = x.b && CO[x.b];
  const dir = x.pay === 'a' ? `${esc(A ? A.n : '')} → ${esc(B ? B.n : x.w)}` : x.pay === 'b' ? `${esc(B ? B.n : x.w)} → ${esc(A ? A.n : '')}` : `${esc(A ? A.n : '')} · ${esc(B ? B.n : x.w || '')}`;
  return `<div class="it" data-k="co" data-id="${x.a}"><span class="d">${esc((x.d || '').slice(0, 7))}</span><div class="b"><div class="t">${esc(x.t)}</div><div class="m">${tag(DK_N[x.k] || x.k, '#ffd98a')} ${dir}${x.pay ? ' <span class="c">付款方向</span>' : ''}${x.v ? ' · ' + esc(x.v) : ''}${x.src ? ' · ' + srcRef('A:' + x.src) : ''}</div></div></div>`;
}
function homeCap() {
  const cols = BOX.list.filter(c => DET[c.id] && DET[c.id].cap && DET[c.id].cap.rev).map(c => ({ c, rev: DET[c.id].cap.rev, g: growthOf(c.id), mcap: DET[c.id].cap.mcap })).sort((a, b) => b.rev - a.rev);
  const rows = cols.map(x => `<tr data-k="co" data-id="${x.c.id}"><td>${esc(x.c.n)}</td><td>${fmtBn(x.rev).replace(' 亿美元', '')}</td><td class="${pctCls(x.g)}">${fmtPct(x.g)}</td><td>${fmtBn(x.mcap).replace(' 亿美元', '')}</td></tr>`).join('');
  const ds = allDeals().filter(x => x.k === 'license' || x.k === 'ma').slice(0, 26).map(dealItem);
  return H(`<span class="pill" style="--c:#ffd98a">资金</span> 底层 · 公司`, '钱从哪里来，流向哪里', '光柱高度是近 12 个月营收（亿美元），颜色是上一财年增速；金色粒子沿交易从付款方流向收款方，虚线表示付款方向没有在资料里写明。')
    + sec('营收与增速', `<div class="tbl-w"><table class="tbl"><thead><tr><th>公司</th><th>营收 TTM</th><th>上年增速</th><th>市值</th></tr></thead><tbody>${rows}</tbody></table></div><div class="note">单位：亿美元；增速按公司报告币种计算。</div>`)
    + sec('授权与并购', lst(ds), '按时间倒序');
}
function homeTalent() {
  const top = DATA.talent.slice().sort((a, b) => b.n - a.n).slice(0, 14).map(f => {
    const A = CO[f.a], B = CO[f.b];
    return `<div class="it" data-k="co" data-id="${f.b}"><span class="d num">${f.n} 人</span><div class="b"><div class="t">${esc(A ? A.n : f.a)} → ${esc(B ? B.n : f.b)}</div><div class="m">${f.ppl.map(p => esc((PEOPLE[p.p] || {}).n || '') + (p.role ? '（曾任' + esc(short(p.role, 16)) + '）' : '')).join('、')}</div></div></div>`;
  });
  const outC = {}, inC = {}; DATA.talent.forEach(f => { outC[f.a] = (outC[f.a] || 0) + f.n; inC[f.b] = (inC[f.b] || 0) + f.n; });
  const rank = (o, k) => bars(Object.entries(o).sort((a, b) => b[1] - a[1]).slice(0, 8).map(([id, n]) => ({ l: (CO[id] || {}).n || (REG[id] || {}).n || id, v: n, k: CO[id] ? 'co' : null, id, c: k })), v => v + ' 人');
  const ceos = DATA.people.filter(p => p.role === 'ceo').map(p => `<div class="it" data-k="person" data-id="${esc(p.id)}"><span class="d">${esc((p.since || '').slice(0, 4))}</span><div class="b"><div class="t">${esc(p.n)} <span class="c">${esc((CO[p.co] || {}).n || '')}</span></div><div class="m">${p.prev.length ? '曾任 ' + p.prev.slice(0, 3).map(x => esc(x.o)).join(' · ') : esc(p.t)}</div></div></div>`);
  const gov = DATA.talent.filter(f => !CO[f.a]).map(f => `<div class="it" data-k="co" data-id="${f.b}"><span class="d">${esc(f.a)}</span><div class="b"><div class="t">→ ${esc((CO[f.b] || {}).n || f.b)}</div><div class="m">${f.ppl.map(p => esc((PEOPLE[p.p] || {}).n || '') + ' · ' + esc(p.role || '')).join('；')}</div></div></div>`);
  return H(`<span class="pill" style="--c:#7fd4ff">人才</span> 底层 · 公司`, '人从哪里来，去了哪里', `${DATA.people.length} 位董事、高管与研发负责人，${DATA.talent.length} 条前东家 → 现雇主的流向。点公司看组织架构，点人看履历。`)
    + sec('流向最多', lst(top))
    + sec('人才输出', rank(outC, '#7fd4ff'), '前东家') + sec('人才吸收', rank(inC, '#bfe8ff'), '现雇主')
    + sec('旋转门：来自监管与政府', lst(gov))
    + sec('掌门人', lst(ceos));
}
function polItem(p) {
  const c = p.stance < 0 ? '#ff6b8a' : p.stance > 0 ? '#5ce6a0' : '#b8c4d9';
  return `<div class="it" data-k="pol" data-id="${esc(p.key)}"><span class="sw" style="color:${c};background:${c}"></span><div class="b"><div class="t">${esc(p.name)}</div><div class="m">${esc(p.reg)} · ${esc(LV_N[p.level] || p.level)} · ${esc(PST_N[p.status] || p.status)}${p.next ? ' · 下一步 ' + esc(p.next.d) : ''}</div></div></div>`;
}
function homePolicy() {
  const by = {}; DATA.policies.forEach(p => (by[p.region] = by[p.region] || []).push(p));
  const regions = Object.entries(by).sort((a, b) => b[1].length - a[1].length).map(([r, arr]) => `<div class="sub">${esc(REGION_N[r] || r)} · ${arr.length}</div>` + lst(arr.map(polItem))).join('');
  const nx = DATA.policies.filter(p => p.next && p.next.d >= TODAY).sort((a, b) => a.next.d.localeCompare(b.next.d)).slice(0, 8).map(p => `<div class="it" data-k="pol" data-id="${esc(p.key)}"><span class="d">${esc(p.next.d)}</span><div class="b"><div class="t">${esc(p.next.w)}</div><div class="m">${esc(p.name)}</div></div></div>`);
  const regs = REGS.filter(r => r.g).map(r => chip('reg', r.id, r.n, r.color)).join('');
  return H(`<span class="pill" style="--c:#ff8f7a">政策</span> 公司落回总部所在地`, '政策落在哪里，打到谁', `${DATA.policies.length} 项政策、${REGS.length} 个监管与决策机构。光束从监管机构射向受影响的公司：红色不利、绿色利好。`)
    + sec('接下来的节点', lst(nx))
    + sec('按辖区', regions)
    + sec('监管机构', `<div class="chips">${regs}</div>`);
}
function homeMap() {
  const ev = { cap: 0, rel: 0, rev: 0 }; DATA.rels.forEach(r => { ev[r.ev]++; });
  const ov = new Set(), cn = new Set(); DATA.rels.forEach(r => [r.a, r.b].forEach(x => { const c = CO[x]; if (c) (c.r === 'cn' ? cn : ov).add(x); }));
  const segN = FRAMES.reduce((s, f) => s + f.segs.length, 0);
  const gram = [['锚点', '海外异动', ov.size + ' 家海外公司'], ['环节', '沿工作流拆', segN + ' 个环节'], ['投入品', '必需物料', MATS.length + ' 类'], ['供应商', '同一角色的国内公司', cn.size + ' 家'], ['证据', '对标 · 关系 · 兑现', DATA.rels.length + ' 条'], ['后验', '收入与订单验证', '持续跟踪']];
  const W = DATA.workflow.map(w => `<div class="it"><span class="d">${esc(w.id.toUpperCase())}</span><div class="b"><div class="t">${esc(w.n)} ${tag('可信度 ' + w.conf, CONF_C[w.conf])}</div><div class="m">${esc(w.one)}</div><div class="m g">证据：${esc(w.ev)}</div></div></div>`);
  const frames = FRAMES.map(f => `<div class="it" data-k="frame" data-id="${f.id}"><span class="d">${esc(KIND_N[f.kind] || f.kind)}</span><div class="b"><div class="t">${esc(f.n)}</div><div class="m">${esc(short(f.q, 60))}</div></div></div>`);
  const arts = ARTS.slice().reverse().map(a => artItem(a.id));
  return H(`<span class="pill" style="--c:#c3a6ff">映射</span> 来自研究僧随笔 · ${ARTS.length} 篇 · ${esc(ARTS[0].d.slice(0, 7))} → ${esc(ARTS[ARTS.length - 1].d.slice(0, 7))}`, '它怎么拆一条供应链', '据研究僧（作者公开文章，未逐条外核）。这里只呈现它已经公开的关系和方法，不是交易记录，也不代表收入已经兑现。')
    + sec('拆解语法', `<div class="gram">${gram.map(([a, b, c], i) => `<div class="gs"><b>${a}</b><span>${b}</span><small class="num">${c}</small></div>${i < gram.length - 1 ? '<i>→</i>' : ''}`).join('')}</div><div class="btnrow"><button class="btn pri" data-act="plane">打开拆解平面</button><button class="btn" data-act="replay">回放挖掘路径</button></div>`)
    + sec('证据阶梯', `<div class="ladder"><div><span class="lnk-cap"></span><b>能力对标</b> <span class="num">${ev.cap}</span><p>能做同样的事，但没有公开的合作或订单</p></div><div><span class="lnk-rel"></span><b>关系证据</b> <span class="num">${ev.rel}</span><p>有公开合作、供货、授权或持股关系</p></div><div><span class="lnk-rev"></span><b>收入兑现</b> <span class="num">${ev.rev}</span><p>已经体现在收入、订单或自给率里</p></div></div>`)
    + sec('持续挖掘的布局', lst(W), '分析报告对作者方法的归纳')
    + sec('拆解框架', lst(frames), FRAMES.length + ' 个')
    + sec('文章', lst(arts), '按时间倒序')
    + sec('注意', `<ol class="cav">${DATA.caveats.map(c => `<li>${esc(c)}</li>`).join('')}</ol>`);
}

/* ---------- item pages ---------- */
function pageTech(t) {
  const d = t.dos ? DOS[t.dos] : null, ln = LANE[t.ln];
  const anc = new Set(); ancestors(t.id, 4, anc);
  const line = [...anc].map(x => TECH[x]).sort((a, b) => (a.y || 0) - (b.y || 0));
  const lin = `<div class="lineage">${line.map(x => `<div class="it" data-k="tech" data-id="${x.id}"><span class="dot" style="color:${laneColor(x.ln)};background:${laneColor(x.ln)}"></span><span class="d">${x.y || '—'}</span><div class="b"><div class="t">${esc(x.n)}</div></div></div>`).join('')}<div class="it cur"><span class="dot" style="color:${COLORS.gold2};background:${COLORS.gold2}"></span><span class="d">${t.y || '—'}</span><div class="b"><div class="t">${esc(t.n)}</div></div></div>${(t.nx || []).map(x => TECH[x]).filter(Boolean).map(x => `<div class="it" data-k="tech" data-id="${x.id}"><span class="dot" style="color:#5ad1ff;background:#5ad1ff"></span><span class="d">${x.y || '—'}</span><div class="b"><div class="t">${esc(x.n)}</div><div class="m">后续</div></div></div>`).join('')}</div>`;
  const cos = [...(TECH_COS[t.id] || [])].map(id => chipCo(id));
  const news = (t.cp.top || []).map(n => `<div class="it"><span class="d">${esc((n[0] || '').slice(5))}</span><div class="b"><a class="t" href="${esc(n[3])}" target="_blank" rel="noopener">${esc(n[2])}</a><div class="m">${esc(n[1])}</div></div></div>`);
  let h = H(`<span class="sw" style="color:${ln.color};background:${ln.color}"></span>${esc(ln.n)} · ${esc(STAGE_NAME[t.st] || '')}${t.y ? ` · <span class="num">${t.y}</span>${t.ap ? ' 前后' : ''}` : ''} · ${esc(t.kind)}${d ? ' ' + tag('深度档案', COLORS.gold) : ''}`, esc(d ? d.n : t.n) + (t.en ? ` <span class="en">${esc(t.en)}</span>` : ''), esc(t.d));
  if (d) {
    h += sec('一句话', `<div class="read">${esc(d.one)}</div>`)
      + sec('关键数字', `<div class="kpis">${d.kpi.map(k => `<div class="kpi"><div class="k">${esc(k[0])}</div><div class="s">${esc(k[1])}</div></div>`).join('')}</div>`)
      + sec('现状', `<ol class="pts">${d.status.map(x => `<li>${esc(x)}</li>`).join('')}</ol>`)
      + sec('二级板块', `<div class="subcards">${d.subs.map((s, i) => `<div class="subcard"><b><span class="num">${String(i + 1).padStart(2, '0')}</span> ${esc(s[0])}</b><p>${esc(s[1])}</p>${s[2] ? `<small>${esc(s[2])}</small>` : ''}</div>`).join('')}</div>`, d.subs.length + ' 个')
      + sec('难点与问题', `<ol class="pts bad">${d.problems.map(x => `<li>${esc(x)}</li>`).join('')}</ol>`)
      + sec('演化趋势', d.trends.map((x, i) => `<div class="evo" style="--c:${ln.color}"><em>趋势 ${i + 1}</em><p>${esc(x)}</p></div>`).join(''))
      + sec('前沿进展', lst(d.fr.map(f => `<div class="it"${f.a && ART[f.s] ? ` data-k="art" data-id="${esc(f.s)}"` : ''}><span class="d">${esc(f.d)}</span><div class="b"><div class="t">${esc(f.t)}</div><div class="m">${f.a ? srcRef('A:' + f.s) + ' · 据研究僧（未外核）' : f.u ? `<a href="${esc(f.u)}" target="_blank" rel="noopener">${esc(f.s)}</a>` : esc(f.s)}</div></div></div>`)), '按时间倒序')
      + sec('关键物料', chips(d.mats.map(m => chipMat(m))), '点击追到供应商')
      + sec('代表药物', chips(d.drugs.map(chipDrug)) + (d.drugsNote ? `<div class="note">${esc(d.drugsNote)}</div>` : ''))
      + sec('公司与机构', `<div class="chips">${d.cos.map(n => { const id = coByName(n); return id ? chipCo(id) : `<span class="chip static">${esc(n)}</span>`; }).join('')}</div>`) + sec('课题组 · 队列 · 平台', staticChips(d.labs));
  } else {
    const alias = Object.values(DOS).find(x => (x.alias || []).includes(t.id));
    if (alias) h += `<div class="btnrow"><button class="btn pri" data-k="tech" data-id="${TECH[alias.id] ? alias.id : t.id}">查看所属深度档案：${esc(alias.n)}</button></div>`;
  }
  h += sec('技术谱系', lin, '前置 → 本项 → 后续')
    + (t.mt.length ? sec('消耗的物料', chips(t.mt.map(m => chipMat(m)))) : '')
    + sec('用到它的药物', chips(t.dr.slice(0, 24).map(chipDrug)), t.dr.length ? t.dr.length + ' 个' : '')
    + sec('持有这项技术的公司', chips(cos.slice(0, 30)))
    + sec('新闻', lst(news), `近 90 天 ${t.cp.n1 || 0} 条 · 累计 ${t.cp.n || 0} 条`);
  return h;
}
function supRow(x) {
  const c = CO[x[0]]; if (!c) return '';
  return `<div class="it" data-k="co" data-id="${c.id}"><span class="sw" style="color:${x[1] === 'cn' ? COLORS.cn : COLORS.ov};background:${x[1] === 'cn' ? COLORS.cn : COLORS.ov}"></span><div class="b"><div class="t">${esc(c.n)} ${evTag(x[3])}</div><div class="m">${esc(x[2] || '')}</div></div></div>`;
}
function pageMat(m) {
  const ov = m.sup.filter(x => x[1] === 'ov'), cn = m.sup.filter(x => x[1] === 'cn');
  const rels = (REL_OF[m.id] || []).map(r => { const o = r.a === m.id ? r.b : r.a; return `<div class="it" data-k="co" data-id="${o}"><div class="b" style="grid-column:1/-1"><div class="t">${esc((CO[o] || {}).n || o)} ${evTag(r.ev)} <span class="c">${esc(REL_K[r.k] || r.k)}</span></div><div class="m">${esc(r.t)} · ${srcRef('A:' + r.src)}</div></div></div>`; });
  return H(`${stTag(m.st)} ${posLine(m.lane, m.stg)} · ${esc(m.cat)}${m.dbtl ? ' · ' + esc(DBTL_N[m.dbtl]) : ''}`, esc(m.n), esc(m.one))
    + sec('现在的状态', `<div class="read" style="border-color:${COLORS.st[m.st]};background:color-mix(in srgb,${COLORS.st[m.st]} 8%,transparent)">${esc(m.stt)}</div>`)
    + sec('关键数字', lst(m.kpi.map(k => `<div class="it"><div class="b" style="grid-column:1/-1"><div class="m">${esc(k[0])}</div><div class="t">${esc(k[1])}</div><div class="m">${srcRef(k[2])}</div></div></div>`)))
    + (m.series ? sec('信号曲线', seriesChart(m.series, m.ext)) : '')
    + sec('五维评分', rubric(m.rub), '1–5 分，据研究僧')
    + sec('海外供应', lst(ov.map(supRow)), ov.length + ' 家') + sec('国内供应 · 映射', lst(cn.map(supRow)), cn.length + ' 家')
    + sec('该盯的信号', `<ol class="pts">${m.sig.map(x => `<li>${esc(x)}</li>`).join('')}</ol>`)
    + sec('用在哪些技术', chips(m.tx.map(chipTech)))
    + sec('资源与关系', lst(rels))
    + sec('来源文章', lst((m.arts || []).map(artItem)) + (m.src.some(s => s.startsWith('P:')) ? '<div class="note">部分条目来自药物金字塔数据包。</div>' : ''));
}
function orgChart(id) {
  const ppl = (PEOPLE_OF[id] || []).slice().sort((a, b) => a.tier - b.tier);
  if (!ppl.length) return '';
  const TN = ['董事会', '最高管理层', '核心高管', '业务与研发负责人'];
  const tiers = [0, 1, 2, 3].map(t => { const arr = ppl.filter(p => p.tier === t); return arr.length ? `<div class="org-t"><div class="org-l">${TN[t]}</div><div class="org-r">${arr.map(p => `<button class="person" data-k="person" data-id="${esc(p.id)}"><b>${esc(p.n)}</b><span>${esc(short(p.t, 22))}</span>${p.prev.length ? `<small>曾在 ${p.prev.slice(0, 2).map(x => esc(x.o)).join(' · ')}</small>` : ''}</button>`).join('')}</div></div>` : ''; }).join('');
  const units = DATA.units.filter(u => u.co === id);
  return `<div class="org">${tiers}</div>${units.length ? `<div class="sub">业务与组织单元</div><div class="chips">${units.map(u => `<span class="chip static">${esc(u.n)}${u.head && PEOPLE[u.head] ? ` <span class="c">${esc(PEOPLE[u.head].n)}</span>` : ''}</span>`).join('')}</div>` : ''}`;
}
function pageCo(c) {
  const d = DET[c.id], m = S.mode;
  const fam = c.fam && FAM[c.fam];
  const where = c.u > 1 ? `<span class="sw" style="color:${laneColor(c.ln)};background:${laneColor(c.ln)}"></span>${esc((LANE[c.ln] || {}).n || '')} · 产品方（外圈）` : posLine(c.ln, stageOf(c.u));
  const eb = `${c.kind === 'box' ? tag(GRP_NAME[c.grp] || '', boxColor(c)) : tag(c.r === 'cn' ? '国内' : '海外', c.r === 'cn' ? COLORS.cn : COLORS.ov)} ${where}${c.city ? ' · ' + esc(c.city) : ''}`;
  let h = H(eb, esc(c.n) + (c.en ? ` <span class="en">${esc(c.en)}</span>` : ''), esc((d && d.one) || c.one || ''));
  const S_ = {};
  if (fam) S_.fam = sec(esc(fam.n), `<div class="note" style="margin-top:0">${esc(fam.note || '')}</div>` + chips(fam.m.filter(x => x !== c.id).map(x => chipCo(x))), '空间里相邻，白色细线相连');
  if ((c.mt || []).length) S_.mat = sec('供应的物料', lst(c.mt.map(mid => { const mm = MAT[mid], x = mm.sup.find(s => s[0] === c.id) || []; return `<div class="it" data-k="mat" data-id="${mid}"><span class="sw" style="color:${COLORS.st[mm.st]};background:${COLORS.st[mm.st]}"></span><div class="b"><div class="t">${esc(mm.n)} ${evTag(x[3])}</div><div class="m">${esc(x[2] || '')}</div></div></div>`; })));
  const rels = REL_OF[c.id] || [];
  if (rels.length) S_.rel = sec('公开映射与关系', lst(rels.map(r => { const o = r.a === c.id ? r.b : r.a, oc = CO[o], om = MAT[o]; return `<div class="it" data-k="${oc ? 'co' : 'mat'}" data-id="${o}"><div class="b" style="grid-column:1/-1"><div class="t">${esc(oc ? oc.n : om ? om.n : o)} ${evTag(r.ev)} <span class="c">${esc(REL_K[r.k] || r.k)}</span></div><div class="m">${esc(r.t)} · ${srcRef('A:' + r.src)}</div></div></div>`; })), '据研究僧');
  if ((c.tx || []).length) S_.tech = sec('技术栈', chips(c.tx.slice(0, 28).map(chipTech)), c.tx.length + ' 项');
  if ((c.dr || []).length) S_.drug = sec('药物', chips(c.dr.slice(0, 24).map(chipDrug)), c.dr.length + ' 个');
  if ((c.arts || []).length) S_.art = sec('提到它的文章', lst(c.arts.map(artItem)));
  if (d) {
    const cap = d.cap || {}, g = growthOf(c.id);
    S_.kpi = sec('规模', `<div class="kpis"><div class="kpi"><div class="v">${fmtBn(cap.mcap)}</div><div class="k">市值</div></div><div class="kpi"><div class="v">${fmtBn(cap.rev)}</div><div class="k">营收 TTM</div></div><div class="kpi"><div class="v ${pctCls(g)}">${fmtPct(g, 1)}</div><div class="k">上一财年增速</div></div><div class="kpi"><div class="v">${cap.om != null ? (cap.om * 100).toFixed(0) + '%' : '—'}</div><div class="k">营业利润率</div></div></div>${spark(cap.series)}<div class="note">股价走势（相对起点 = 100）${cap.sym ? ' · ' + esc(cap.sym) : ''}</div>`);
    const an = (d.fin && d.fin.annual) || [];
    if (an.length) S_.fin = sec('年度营收', bars(an.slice(-5).map(a => ({ l: a.p, v: a.rev })), v => fmtMoney(v, d.fin.cur)), esc(d.fin.cur));
    if ((d.mkt || []).length) S_.prod = sec('主力产品', `<div class="tbl-w"><table class="tbl"><thead><tr><th>产品</th><th>收入</th><th>增速</th><th>专利</th></tr></thead><tbody>${d.mkt.slice(0, 11).map(x => { const lo = loeOf(d, x.n); return `<tr><td>${esc(x.n)}</td><td>${fmtMoney(x.v, d.fin && d.fin.cur)}</td><td class="${pctCls(x.g)}">${fmtPct(x.g)}</td><td style="color:${loeColor(lo)}">${lo || '—'}</td></tr>`; }).join('')}</tbody></table></div><div class="note">${esc(d.mktPeriod || '')}</div>`);
    if (d.pipe && (d.pipe.assets || []).length) S_.pipe = sec('管线', PH_ORDER.concat(['out', 'stopped']).map(ph => { const arr = d.pipe.assets.filter(a => a.ph === ph); return arr.length ? `<div class="sub" style="color:${PH_C[ph]}">${esc(DATA.phases[ph] || ph)} · ${arr.length}</div>` + lst(arr.map(a => `<div class="it"${a.pyr && DRUG[a.pyr] ? ` data-k="drug" data-id="${a.pyr}"` : ''}><span class="d">${esc(DATA.mods[a.mod] || a.mod || '')}</span><div class="b"><div class="t">${esc(a.n)}${a.c && a.c !== a.n ? ` <span class="c">${esc(a.c)}</span>` : ''}</div><div class="m">${esc(a.tgt || '')}${a.ind ? ' · ' + esc(a.ind) : ''}${a.partner ? ' · 合作 ' + esc(a.partner) : ''}</div></div></div>`)) : ''; }).join(''), esc(d.pipe.asOf || ''));
    if ((d.loe || []).length) S_.loe = sec('专利到期', lst(d.loe.map(l => `<div class="it"><span class="d" style="color:${loeColor(l.yr)}">${l.yr || '—'}</span><div class="b"><div class="t">${esc(l.p)}</div><div class="m">美国 ${esc(l.us || '—')} · 欧洲 ${esc(l.eu || '—')}</div></div></div>`)));
    const deals = allDeals().filter(x => x.a === c.id || x.b === c.id);
    if (deals.length) S_.deal = sec('交易', lst(deals.map(dealItem)));
    if ((PEOPLE_OF[c.id] || []).length) S_.org = sec('组织架构', orgChart(c.id), (PEOPLE_OF[c.id] || []).length + ' 人');
    const tin = d.tin || [], tout = d.tout || [];
    if (tin.length || tout.length) S_.tal = sec('人才进出', (tin.length ? '<div class="sub">从别处来</div>' + lst(tin.slice(0, 10).map(x => `<div class="it"${CO[x.co] ? ` data-k="co" data-id="${x.co}"` : ''}><span class="d">来自</span><div class="b"><div class="t">${esc(x.who)} · ${esc(x.now)}</div><div class="m">曾任 ${esc(x.org)} ${esc(x.role)}</div></div></div>`)) : '') + (tout.length ? '<div class="sub">去了别处</div>' + lst(tout.slice(0, 10).map(x => `<div class="it"${CO[x.co] ? ` data-k="co" data-id="${x.co}"` : ''}><span class="d">去往</span><div class="b"><div class="t">${esc(x.who)} → ${esc((CO[x.co] || {}).n || x.co)}</div><div class="m">现任 ${esc(x.now)}；曾任本公司 ${esc(x.role)}</div></div></div>`)) : ''));
    if ((d.pol || []).length) S_.pol = sec('政策影响', lst(d.pol.map(p => `<div class="it"${REG[p.reg] ? ` data-k="reg" data-id="${p.reg}"` : ''}><span class="d" style="color:${p.imp < 0 ? '#ff6b8a' : p.imp > 0 ? '#5ce6a0' : '#b8c4d9'}">${p.imp > 0 ? '+' : ''}${p.imp}</span><div class="b"><div class="t">${esc(p.n)} <span class="c">${esc(p.reg)}</span></div><div class="m">${esc(p.t)}</div></div></div>`)));
    const ev = (d.ev || []).slice().sort((a, b) => (b.d || '').localeCompare(a.d || '')).slice(0, 10);
    if (ev.length) S_.ev = sec('最近发生', lst(ev.map(e => feedItem(Object.assign({}, e, { co: '' })))));
    const up = DATA.upcoming.filter(e => e.co === c.id).slice(0, 6);
    if (up.length) S_.up = sec('接下来', lst(up.map(e => feedItem(Object.assign({}, e, { co: '' }), true))));
    if ((d.hist || []).length) S_.hist = sec('沿革', lst(d.hist.map(x => `<div class="it"><span class="d">${esc(x.y)}</span><div class="b"><div class="t">${esc(x.t)}</div></div></div>`)));
    if ((d.comp || []).length) S_.comp = sec('同场竞争', chips(d.comp.slice(0, 8).map(x => chipCo(x.id, `<span class="c">${esc(x.dn || '')}</span>`))));
  }
  const ORDER = {
    prod: ['prod', 'pipe', 'loe', 'up', 'kpi', 'drug', 'tech', 'fam', 'mat', 'rel', 'ev', 'deal', 'org', 'tal', 'pol', 'fin', 'hist', 'comp', 'art'],
    cap: ['kpi', 'fin', 'deal', 'prod', 'ev', 'up', 'fam', 'rel', 'mat', 'pipe', 'loe', 'org', 'tal', 'pol', 'drug', 'tech', 'hist', 'comp', 'art'],
    talent: ['org', 'tal', 'fam', 'ev', 'kpi', 'deal', 'prod', 'pipe', 'rel', 'mat', 'pol', 'drug', 'tech', 'fin', 'loe', 'up', 'hist', 'comp', 'art'],
    policy: ['pol', 'ev', 'up', 'kpi', 'prod', 'fam', 'rel', 'mat', 'deal', 'org', 'pipe', 'loe', 'tal', 'fin', 'drug', 'tech', 'hist', 'comp', 'art'],
    def: ['fam', 'mat', 'rel', 'kpi', 'ev', 'up', 'prod', 'pipe', 'drug', 'tech', 'deal', 'org', 'tal', 'pol', 'fin', 'loe', 'hist', 'comp', 'art'],
  };
  (ORDER[m] || ORDER.def).forEach(k => { if (S_[k]) h += S_[k]; });
  return h;
}
function pageDrug(d) {
  return H(`${tag(DATA.mods[d.mod] || d.mod, '#ffd98a')} ${esc(DATA.phases[d.ph] || d.ph)}${d.y ? ' · <span class="num">' + d.y + '</span>' : ''}`, esc(d.n) + (d.en && d.en !== d.n ? ` <span class="en">${esc(d.en)}</span>` : ''), esc([d.tgt, d.ind].filter(Boolean).join(' · ')))
    + sec('用到的技术', chips(d.techs.map(chipTech)), '金线连到技术层')
    + sec('公司', chips(d.cos.map(id => chipCo(id, d.role && d.role.length ? '' : ''))) + (d.role && d.role.length ? `<div class="note">${esc(d.role.join(' · '))}</div>` : ''))
    + sec('适应症', staticChips((d.inds || []).map(x => DATA.areas[x] || x)));
}
function pageArt(a) {
  const rs = ART_REL[a.id] || [];
  return H(`${tag(a.t, ROLE_C[a.t])} <span class="num">${esc(a.dt || a.d)}</span> · ${esc(a.kind || '')}`, esc(a.title), a.trig ? '触发：' + esc(a.trig) : '')
    + `<div class="btnrow"><a class="btn pri" href="${esc(a.url)}" target="_blank" rel="noopener">阅读原文</a>${(a.fw || []).length ? `<button class="btn" data-act="plane" data-frame="${a.fw[0]}">在拆解平面中看</button>` : ''}</div>`
    + sec('覆盖的物料', chips(a.cov.map(m => chipMat(m))))
    + sec('用到的框架', chips((a.fw || []).map(f => FRAME[f] ? chip('frame', f, FRAME[f].n, '#c3a6ff') : '')))
    + sec('这篇建立的映射', lst(rs.map(r => { const A = CO[r.a] || MAT[r.a], B = CO[r.b] || MAT[r.b]; return `<div class="it" data-k="${CO[r.b] ? 'co' : 'mat'}" data-id="${r.b}"><div class="b" style="grid-column:1/-1"><div class="t">${esc(A ? A.n : r.a)} → ${esc(B ? B.n : r.b)} ${evTag(r.ev)}</div><div class="m">${esc(r.t)}</div></div></div>`; })), rs.length + ' 条')
    + `<div class="note">据研究僧（未外核）。作者公开文章的观点与归纳，不是交易记录。</div>`;
}
function framePeek(f) {
  if (f.kind === 'rank' && f.axes) return bumpChart(f, 360, 200);
  if (f.kind === 'grid' && f.dims) return `<div class="tbl-w"><table class="tbl grid"><thead><tr><th></th>${f.segs.map(s => `<th>${esc(s.n)}</th>`).join('')}</tr></thead><tbody>${f.dims.map((dm, i) => `<tr><td>${esc(dm)}</td>${f.segs.map(s => `<td>${esc((s.v || [])[i] || '')}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  return '';
}
function bumpChart(f, W = 520, Hh = 240) {
  const n = f.segs.length, ax = f.axes, L0 = 104, R0 = 104, T0 = 30, B0 = 12;
  const X = i => L0 + i * (W - L0 - R0) / (ax.length - 1), Yv = r => T0 + (r - 1) * (Hh - T0 - B0) / (n - 1);
  const cols = ['#ffd98a', '#ff8f7a', '#5ad1ff', '#5ce6a0', '#b493ff', '#9cc2ff', '#ff6ea7'];
  let g = ax.map((a, i) => `<line class="grid" x1="${X(i)}" x2="${X(i)}" y1="${T0 - 6}" y2="${Hh - B0 + 4}"/><text x="${X(i)}" y="${T0 - 12}" text-anchor="middle" class="lab">${esc(a)}</text>`).join('');
  f.segs.forEach((s, k) => {
    const c = cols[k % cols.length], pts = s.rk.map((r, i) => `${X(i)},${Yv(r)}`).join(' ');
    g += `<polyline points="${pts}" fill="none" stroke="${c}" stroke-width="2" opacity=".85"/>${s.rk.map((r, i) => `<circle cx="${X(i)}" cy="${Yv(r)}" r="4" fill="${c}"/>`).join('')}`;
    g += `<text x="${L0 - 10}" y="${Yv(s.rk[0]) + 4}" text-anchor="end" class="lab" style="fill:${c}">${esc(short(s.n, 9))}</text><text x="${W - R0 + 10}" y="${Yv(s.rk[s.rk.length - 1]) + 4}" class="lab" style="fill:${c}">${esc(short(s.n, 9))}</text>`;
  });
  return `<svg class="ch" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="${esc(f.n)}">${g}</svg>`;
}
function pageFrame(f) {
  const segs = f.segs.map((s, i) => `<div class="fseg"><div class="fh"><span class="num">${String(i + 1).padStart(2, '0')}</span><b>${esc(s.n)}</b></div>${s.one ? `<p>${esc(s.one)}</p>` : ''}${chips(s.mat.map(m => chipMat(m)))}${(s.dm || []).length ? `<div class="chips">${s.dm.map(x => chipCo(x[0], evTag(x[1]))).join('')}</div>` : ''}</div>`).join('');
  return H(`${tag(KIND_N[f.kind] || f.kind, '#c3a6ff')} 拆解框架 · 据研究僧`, esc(f.n), '')
    + `<div class="read" style="border-color:#c3a6ff;background:rgba(195,166,255,.06)">“${esc(f.q)}”</div>`
    + `<div class="btnrow"><button class="btn pri" data-act="plane" data-frame="${f.id}">在拆解平面中打开</button></div>`
    + (framePeek(f) ? sec(f.kind === 'rank' ? '四种排序' : '评分表', framePeek(f)) : '')
    + sec('环节', `<div class="fsegs">${segs}</div>`, f.segs.length + ' 个')
    + (f.note ? `<div class="note">${esc(f.note)}</div>` : '')
    + sec('来源文章', lst(f.src.map(artItem)));
}
function pageReg(r) {
  const pols = DATA.policies.filter(p => p.reg === r.id || (p.also || []).includes(r.id));
  const cos = new Set(); pols.forEach(p => (p.aff || []).forEach(a => cos.add(a.c)));
  return H(`${tag(r.region || r.jur, r.color)}${r.ha ? ' ' + tag('药品监管机构', '#9fb3c8') : ''}`, esc(r.n) + ` <span class="en">${esc(r.en || '')}</span>`, esc(r.full))
    + sec('职能', `<div class="read" style="border-color:${r.color}">${esc(r.mandate)}</div>`)
    + sec('当前取向', lst((r.stance || []).map(x => `<div class="it"><span class="d" style="color:${x.d < 0 ? '#ff6b8a' : x.d > 0 ? '#5ce6a0' : '#b8c4d9'}">${x.d > 0 ? '+' : ''}${x.d}</span><div class="b"><div class="t">${esc(x.f)}</div><div class="m">${esc(x.t)}</div></div></div>`)))
    + sec('相关政策', lst(pols.map(polItem)), pols.length + ' 项')
    + sec('受影响的公司', chips([...cos].map(id => chipCo(id))));
}
function pagePol(p) {
  const r = REG[p.reg];
  return H(`${tag(REGION_N[p.region] || p.region, r ? r.color : '#9fb3c8')} ${esc(LV_N[p.level] || p.level)} · ${esc(PST_N[p.status] || p.status)} · ${p.stance < 0 ? '<span class="dn">偏紧</span>' : p.stance > 0 ? '<span class="up">偏松</span>' : '中性'}`, esc(p.name), esc(p.sum))
    + sec('主管机构', chips([r ? chip('reg', r.id, r.n, r.color) : ''].concat((p.also || []).map(x => REG[x] ? chip('reg', x, REG[x].n, REG[x].color) : ''))))
    + sec('时间线', lst((p.tl || []).map(t => `<div class="it"><span class="d">${esc(t.d)}</span><div class="b"><div class="t">${esc(t.w)}</div></div></div>`).concat(p.next ? [`<div class="it hot"><span class="d">${esc(p.next.d)}</span><div class="b"><div class="t">${esc(p.next.w)}</div><div class="m">下一步 · ${esc(p.next.cert === 'confirmed' ? '已确认' : p.next.cert || '')}</div></div></div>`] : [])))
    + sec('影响到谁', lst((p.aff || []).map(a => `<div class="it" data-k="co" data-id="${a.c}"><span class="d" style="color:${a.i < 0 ? '#ff6b8a' : a.i > 0 ? '#5ce6a0' : '#b8c4d9'}">${a.i > 0 ? '+' : ''}${a.i}</span><div class="b"><div class="t">${esc((CO[a.c] || {}).n || a.c)}${(a.prods || []).length ? ` <span class="c">${esc(a.prods.join('、'))}</span>` : ''}</div><div class="m">${esc(a.why)}</div></div></div>`)))
    + sec('涉及范围', staticChips([].concat((p.fields.areas || []).map(x => DATA.areas[x] || x), (p.fields.mods || []).map(x => DATA.mods[x] || x))));
}
function pagePerson(p) {
  const c = CO[p.co], reps = DATA.people.filter(x => x.rep === p.id), boss = PEOPLE[p.rep];
  const flows = DATA.talent.filter(f => f.ppl.some(x => x.p === p.id));
  return H(`${c ? chipCo(c.id) : ''} ${p.since ? '自 <span class="num">' + esc(p.since) + '</span>' : ''}`, esc(p.n), esc(p.t) + (p.unit ? ' · ' + esc(p.unit) : ''))
    + ((p.tags || []).length ? staticChips(p.tags) : '')
    + sec('履历', `<div class="lineage">${p.prev.map(x => `<div class="it"${x.oid && CO[x.oid] ? ` data-k="co" data-id="${x.oid}"` : ''}><span class="dot" style="color:#7fd4ff;background:#7fd4ff"></span><span class="d">${esc(x.y || '')}</span><div class="b"><div class="t">${esc(x.o)}</div><div class="m">${esc(x.r || '')}</div></div></div>`).join('')}<div class="it cur"><span class="dot" style="color:${COLORS.gold2};background:${COLORS.gold2}"></span><span class="d">现在</span><div class="b"><div class="t">${esc(c ? c.n : p.co)}</div><div class="m">${esc(p.t)}</div></div></div></div>`)
    + (boss ? sec('汇报给', `<div class="chips"><button class="chip" data-k="person" data-id="${esc(boss.id)}">${esc(boss.n)} <span class="c">${esc(short(boss.t, 14))}</span></button></div>`) : '')
    + (reps.length ? sec('直接下属', `<div class="chips">${reps.map(x => `<button class="chip" data-k="person" data-id="${esc(x.id)}">${esc(x.n)} <span class="c">${esc(short(x.t, 14))}</span></button>`).join('')}</div>`) : '')
    + (flows.length ? sec('在流向图上', lst(flows.map(f => `<div class="it" data-k="co" data-id="${f.a}"><span class="d">${f.n} 人</span><div class="b"><div class="t">${esc((CO[f.a] || {}).n || f.a)} → ${esc((CO[f.b] || {}).n || f.b)}</div></div></div>`))) : '');
}

/* ---------- render & delegation ---------- */
const HOME = { overview: homeOverview, tech: homeTech, mat: homeMat, prod: homeProd, cap: homeCap, talent: homeTalent, policy: homePolicy, map: homeMap };
function renderLedger(section) {
  const el = $('#ledger'); if (!el) return;
  const s = S.sel; let html = '';
  try {
    if (!s) html = HOME[S.mode]();
    else if (s.k === 'tech') html = pageTech(TECH[s.id]);
    else if (s.k === 'mat') html = pageMat(MAT[s.id]);
    else if (s.k === 'co') html = pageCo(CO[s.id]);
    else if (s.k === 'drug') html = pageDrug(DRUG[s.id]);
    else if (s.k === 'art') html = pageArt(ART[s.id]);
    else if (s.k === 'frame') html = pageFrame(FRAME[s.id]);
    else if (s.k === 'reg') html = pageReg(REG[s.id]);
    else if (s.k === 'pol') html = pagePol(POL[s.id]);
    else if (s.k === 'person') html = pagePerson(PEOPLE[s.id]);
  } catch (e) { console.error(e); html = H('', '页面出错', esc(e.message)); }
  const top = s ? `<div class="lg-nav"><button class="btn" data-act="back">← ${HIST.length ? '返回' : MODE[S.mode].n}</button><button class="btn" data-act="home">${esc(MODE[S.mode].n)}首页</button>${xlBtn(s.k, s.id)}</div>` : '';
  el.innerHTML = `<div class="lg">${top}${html}</div>`;
  el.scrollTop = 0;
  if (section) { const t = $('#sec-' + section, el); if (t) t.scrollIntoView({ block: 'start' }); }
}
function bindLedger() {
  const el = $('#ledger');
  el.addEventListener('click', e => {
    const a = e.target.closest('a'); if (a) return;
    const act = e.target.closest('[data-act]');
    if (act) {
      const v = act.dataset.act;
      if (v === 'back') { const p = HIST.pop(); if (p) select(p.k, p.id, { noHist: true }); else select(null, null, { reset: true }); }
      else if (v === 'home') { HIST.length = 0; select(null, null, { reset: true }); }
      else if (v === 'plane') openPlane(act.dataset.frame || (S.sel && S.sel.k === 'frame' ? S.sel.id : null));
      else if (v === 'replay') { if (S.mode !== 'map') setMode('map'); startReplay(); }
      return;
    }
    const md = e.target.closest('[data-mode]'); if (md) { setMode(md.dataset.mode); return; }
    const ln = e.target.closest('[data-lane]'); if (ln) { faceLane(ln.dataset.lane); return; }
    const st = e.target.closest('[data-st]'); if (st) { S.matFilter = st.dataset.st && S.matFilter !== st.dataset.st ? st.dataset.st : null; if (S.mode !== 'mat') setMode('mat'); applyHighlight(); renderLedger(); return; }
    const k = e.target.closest('[data-k]');
    if (k && k.dataset.id) {
      if (k.dataset.k === 'reg' || k.dataset.k === 'pol') { if (S.mode !== 'policy') setMode('policy', { fly: false }); }
      select(k.dataset.k, k.dataset.id);
    }
  });
  el.addEventListener('mouseover', e => { const k = e.target.closest('[data-k]'); if (k && k.dataset.id) echo(k.dataset.k, k.dataset.id); });
  el.addEventListener('mouseleave', () => echo(null));
}
