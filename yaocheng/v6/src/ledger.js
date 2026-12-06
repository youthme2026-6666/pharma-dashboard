/* ===== ledger: the 2D pages that echo the 3D model ===== */
const TONE = { pos: ['利好', 'pos'], neg: ['利空', 'neg'], neu: ['中性', ''] };
function swatch(fid) { const t = FACE[fid].tok; return `<span class="sw" style="background:var(--${t});color:var(--${t})"></span>`; }
function evItem(co, i, showCo = true) {
  const e = DATA.cos[co].ev[i]; const t = TONE[e.tone] || TONE.neu;
  return `<div class="it" data-ref="ev:${co}:${i}" data-act="openev" data-co="${co}" data-ev="${i}"><div class="d">${esc(fmtDate(e.d, e.p).slice(e.d.slice(0, 4) === ASOF.slice(0, 4) && e.p === 'day' ? 5 : 0))}</div><div class="b"><div class="t">${swatch(e.f)}${esc(e.t)}</div><div class="m">${showCo ? esc(coName(co)) + ' · ' : ''}${esc(FACE[e.f].n)}${e.fut ? ' · <span class="tag new">待发生</span>' : ''} <span class="tag ${t[1]}">${t[0]}</span>${e.cert === 'expected' ? ' <span class="tag inf">预期</span>' : e.cert === 'reported' ? ' <span class="tag inf">媒体</span>' : ''}</div></div></div>`;
}
function faceEvents(co, fid, opts = {}) {
  const C = DATA.cos[co];
  const idx = C.ev.map((e, i) => [e, i]).filter(([e]) => (!fid || e.f === fid));
  const past = idx.filter(([e]) => !e.fut && e.d <= ASOF && daysBetween(e.d, ASOF) <= (opts.days || 120)).reverse();
  const fut = idx.filter(([e]) => e.fut || e.d > ASOF).slice(0, opts.futN || 4);
  let h = '';
  if (fut.length) h += `<div class="sub">即将发生</div><div class="list">${fut.map(([, i]) => evItem(co, i, false)).join('')}</div>`;
  h += `<div class="sub">最近 ${opts.days || 120} 天</div>` + (past.length ? `<div class="list">${past.slice(0, opts.n || 8).map(([, i]) => evItem(co, i, false)).join('')}</div>` : '<div class="note">这段时间没有记录。</div>');
  return h;
}
function kpi(k, v, s, cls = '', c = '') { return `<div class="kpi"${c ? ` style="--c:${c}"` : ''}><div class="v">${v}</div><div class="k">${esc(k)}</div>${s ? `<div class="s ${cls}">${s}</div>` : ''}</div>`; }
function sec(title, body, right = '') { return `<div class="sec"><h3>${title}${right ? `<span class="r">${right}</span>` : ''}</h3>${body}</div>`; }

/* ---------- box: world ---------- */
function worldLedger() {
  const st = BOX.st, win = WINS.find(w => w.id === st.win);
  const rows = [];
  DATA.order.forEach(co => DATA.cos[co].ev.forEach((e, i) => { if (inWin(e, st.win)) rows.push([e.d, co, i]); }));
  rows.sort((a, b) => st.win === 'f90' ? a[0].localeCompare(b[0]) : b[0].localeCompare(a[0]));
  const byCo = DATA.order.map(co => [co, rows.filter(r => r[1] === co).length]).sort((a, b) => b[1] - a[1]);
  return `<div class="lg">
    <div class="lg-h"><div class="eb">空间盒子 · 产业空间</div><h2>22 家公司固定在同一张产业地图上</h2><p>位置不会变，变的是盒子上叠着的新消息。先记住位置，再看哪里在发生事情。</p></div>
    <div class="read"><em>怎么读</em><ol>
      <li>从左到右是产业链位置：外包与工具 → 创新生物科技 → 大型药企；分行是地区。</li>
      <li>盒子越大，市值越高。</li>
      <li>盒子上的小方块是 <b>${win.n}</b> 的消息，颜色就是它在盒子里所在的那一面。</li>
      <li>悬停盒子看关系光线：<b style="color:var(--bad)">红</b> 竞争、<b style="color:var(--good)">绿</b> 合作、<b style="color:var(--cool)">蓝</b> 人才流动。点击盒子打开。</li></ol></div>
    ${sec('六个面的颜色', `<div class="chips">${FACES.map(f => `<span class="chip static" style="--c:var(--${f.tok})"><i></i>${esc(f.n)}</span>`).join('')}</div>`)}
    ${sec(`${win.n} · ${rows.length} 条消息`, rows.length ? `<div class="list">${rows.slice(0, 40).map(r => evItem(r[1], r[2])).join('')}</div>${rows.length > 40 ? `<div class="note">还有 ${rows.length - 40} 条，打开对应公司的盒子查看。</div>` : ''}` : '<div class="note">这段时间没有记录。</div>', st.win === 'f90' ? '按时间先后' : '最新在前')}
    ${sec('直接打开', `<div class="chips">${byCo.map(([co, n]) => `<button class="chip" data-act="open" data-co="${co}" data-ref="co:${co}">${esc(DATA.cos[co].zh)}${n ? `<span class="c">${n}</span>` : ''}</button>`).join('')}</div>`)}
  </div>`;
}

/* ---------- box: company (L1) ---------- */
function companyLedger(co) {
  const C = DATA.cos[co], A = C.fin.annual, a1 = A[A.length - 1], a0 = A[A.length - 2], cur = C.fin.cur;
  const g = a0 && a0.rev ? a1.rev / a0.rev - 1 : null;
  const rels = relationsOf(co);
  const comp = C.comp.slice(0, 6), part = C.part.slice(0, 6);
  const tl = {}; C.tin.forEach(t => { tl[t.co] = tl[t.co] || { in: 0, out: 0 }; tl[t.co].in++; }); C.tout.forEach(t => { tl[t.co] = tl[t.co] || { in: 0, out: 0 }; tl[t.co].out++; });
  const facets = FACES.map(f => {
    const fb = faceBars(co, f.id), n = C.ev.filter(e => e.f === f.id && inWin(e, BOX.st.win)).length;
    return `<button class="facet" style="--c:var(--${f.tok})" data-act="face" data-face="${f.id}"><span class="h">${esc(f.n)}${n ? `<span class="tag new nw">${BOX.st.win === 'f90' ? '将' : '新'} ${n}</span>` : ''}</span><span class="v">${esc(fb.kv || '—')}</span></button>`;
  }).join('');
  return `<div class="lg">
    ${xlBtn('co', co) ? `<div class="btnrow" style="margin:0 0 8px">${xlBtn('co', co)}</div>` : ''}
    <div class="lg-h"><div class="eb">${esc(COLS.find(c => c.id === C.col).n)} · ${esc(ROWS.find(r => r.id === C.row).n)} · ${esc(C.listing)}</div><h2>${esc(C.zh)} <span class="en">${esc(C.en)}</span></h2><p>${esc(C.one)}</p></div>
    <div class="kpis">
      ${kpi('市值', fmtBn(C.cap.mcap), C.cap.sym + ' · ' + esc(C.city), '', 'var(--gold-2)')}
      ${kpi(a1.p + ' 营收', fmtMoney(a1.rev, cur), g == null ? '' : '同比 ' + fmtPct(g), pctCls(g))}
      ${kpi('研发投入', a1.rd != null ? fmtMoney(a1.rd, cur) : '—', a1.rd != null ? '占营收 ' + Math.round(a1.rd / a1.rev * 100) + '%' : '')}
      ${kpi('员工', C.cap.emp ? C.cap.emp.toLocaleString('en-US') : '—', '')}
    </div>
    ${sec('盒子的六个面', `<div class="facets">${facets}</div><div class="note">点左边盒子上的任意一根柱子，或点这里的卡片，看那一面的完整数据。</div>`)}
    ${sec('它周围的公司', `
      <div class="sub">竞争 · 按重叠的人群与机制</div><div class="list">${comp.map(x => `<div class="it" ${DATA.cos[x.id] ? `data-act="open" data-co="${x.id}" data-ref="co:${x.id}"` : ''}><div class="d" style="color:var(--bad)">${x.w}</div><div class="b"><div class="t">${esc(x.n)}${x.in ? '' : ' <span class="tag inf">空间外</span>'}</div><div class="m">${esc(x.why)}</div></div></div>`).join('') || '<div class="note">无记录</div>'}</div>
      <div class="sub">合作</div><div class="list">${part.map(x => `<div class="it" ${DATA.cos[x.id] ? `data-act="open" data-co="${x.id}" data-ref="co:${x.id}"` : ''}><div class="d" style="color:var(--good)">${esc(x.d ? x.d.slice(0, 7) : '—')}</div><div class="b"><div class="t">${esc(x.n)}${DATA.cos[x.id] ? '' : ' <span class="tag inf">空间外</span>'}</div><div class="m">${esc(x.t)}</div></div></div>`).join('') || '<div class="note">无记录</div>'}</div>
      ${Object.keys(tl).length ? `<div class="sub">人才流动（来自 / 流向）</div><div class="chips">${Object.entries(tl).map(([id, v]) => `<span class="chip" style="cursor:default">${esc(coName(id))}<span class="c">${v.in ? '来 ' + v.in : ''}${v.in && v.out ? ' · ' : ''}${v.out ? '去 ' + v.out : ''}</span></span>`).join('')}</div>` : ''}
      <div class="note">左边的线只画出在这张地图里的公司（${rels.length} 条）；“空间外”的公司只在这里列出。</div>`)}
    ${sec('最近发生', faceEvents(co, null, { days: 60, n: 10 }))}
  </div>`;
}

/* ---------- box: faces (L2) ---------- */
function faceHeader(co, fid, sub) {
  const f = FACE[fid];
  return `<div class="lg-h"><div class="eb"><span class="sw" style="background:var(--${f.tok})"></span>${esc(DATA.cos[co].zh)} · 第 ${FACES.indexOf(f) + 1} 面</div><h2>${esc(f.n)}</h2><p>${sub}</p></div>`;
}
function finLedger(co, item) {
  const C = DATA.cos[co], F = C.fin, cur = F.cur, A = F.annual, a1 = A[A.length - 1], a0 = A[A.length - 2];
  const q = F.q, selP = item && item.startsWith('q:') ? item.slice(2) : q[q.length - 1].p, sq = q.find(x => x.p === selP) || q[q.length - 1];
  const g = a0 && a0.rev ? a1.rev / a0.rev - 1 : null;
  const bars = svgBars({ items: q.map(x => ({ label: shortPeriod(x.p), v: x.rev, v2: x.ni, ref: 'bar:fin:q:' + x.p, hl: x.p === sq.p })), fmt: fmtYi, fmtAxis: fmtYi, color: 'var(--f-fin)', line: true, lineColor: 'var(--ink-2)', title: '季度营收与净利润' });
  const prod = (sq.prod || []).filter(p => !/^其他/.test(p[0])).sort((a, b) => b[1] - a[1]).slice(0, 8);
  const reg = (sq.reg || []).slice().sort((a, b) => b[1] - a[1]);
  const seg = (sq.seg || []).length > 1 ? sq.seg : [];
  const row = (k, f0, f1) => { const gg = f0 && f1 != null && f0 !== 0 ? f1 / f0 - 1 : null; return `<tr><td>${k}</td><td>${fmtYi(f0)}</td><td>${fmtYi(f1)}</td><td class="${pctCls(gg)}">${fmtPct(gg)}</td></tr>`; };
  const cap = C.cap;
  const n = Math.min(cap.series.length, DATA.bench.series.length);
  const t0 = new Date(DATA.t0 * 1000), t1 = new Date(DATA.t1 * 1000);
  const lines = svgLines({ series: [{ pts: DATA.bench.series.slice(0, n), color: 'var(--ink-3)', name: 'XLV', w: 1.5, dash: true }, { pts: cap.series.slice(0, n), color: 'var(--f-fin)', name: cap.sym }], xLabels: [{ i: 0, t: t0.toISOString().slice(0, 7) }, { i: n - 1, t: t1.toISOString().slice(0, 7) }], title: '股价相对医疗保健 ETF' });
  return `<div class="lg">${faceHeader(co, 'fin', `口径：${esc(CUR[cur] || cur)} · 百万单位换算为亿 · 财年截至 ${esc(F.fyEnd)}`)}
    <div class="kpis">
      ${kpi(a1.p + ' 营收', fmtMoney(a1.rev, cur), g == null ? '' : '同比 ' + fmtPct(g), pctCls(g))}
      ${kpi('净利润', fmtMoney(a1.ni, cur), a1.ni != null ? '净利率 ' + Math.round(a1.ni / a1.rev * 100) + '%' : '', a1.ni < 0 ? 'dn' : '')}
      ${kpi('研发投入', a1.rd != null ? fmtMoney(a1.rd, cur) : '—', a1.rd != null ? '占营收 ' + Math.round(a1.rd / a1.rev * 100) + '%' : '未披露')}
      ${kpi('营业利润', a1.op != null ? fmtMoney(a1.op, cur) : '—', a1.op != null ? '营业利润率 ' + Math.round(a1.op / a1.rev * 100) + '%' : '')}
    </div>
    ${sec('季度营收（柱）与净利润（线）', bars, '点柱子切换下方拆分')}
    ${sec(`${esc(sq.p)} 拆分`, `${prod.length ? '<div class="sub">按产品</div>' + svgHBars({ items: prod.map(p => ({ label: shortName(p[0], 12), v: p[1], ref: 'bar:mkt:p:' + p[0] })), fmt: fmtYi, color: 'var(--f-mkt)' }) : ''}
      ${seg.length ? '<div class="sub">按业务</div>' + svgHBars({ items: seg.map(p => ({ label: shortName(p[0], 12), v: p[1] })), fmt: fmtYi, color: 'var(--f-fin)' }) : ''}
      ${reg.length ? '<div class="sub">按地区</div>' + svgHBars({ items: reg.map(p => ({ label: shortName(p[0], 12), v: p[1] })), fmt: fmtYi, color: 'var(--ink-3)' }) : ''}
      ${!prod.length && !reg.length && !seg.length ? '<div class="note">这一期没有披露拆分。</div>' : ''}`)}
    ${sec('年度对比', `<div class="tbl-w"><table class="tbl"><thead><tr><th>项目</th><th>${esc(a0 ? a0.p : '')}</th><th>${esc(a1.p)}</th><th>同比</th></tr></thead><tbody>
      ${row('营收', a0 && a0.rev, a1.rev)}${row('营业利润', a0 && a0.op, a1.op)}${row('净利润', a0 && a0.ni, a1.ni)}${row('研发投入', a0 && a0.rd, a1.rd)}</tbody></table></div>`)}
    ${sec('市场与资本', `<div class="kpis">${kpi('企业价值', fmtBn(cap.ev), 'EV/营收 ' + (cap.ev && cap.rev ? (cap.ev / cap.rev).toFixed(1) : '—'))}${kpi('自由现金流', fmtBn(cap.fcf), cap.fcf < 0 ? '为负' : '', cap.fcf < 0 ? 'dn' : '')}${kpi('现金 / 债务', fmtBn(cap.cash).replace(' 亿美元', '') + ' / ' + fmtBn(cap.debt), '亿美元')}${kpi('市盈率', cap.pe != null ? cap.pe.toFixed(1) : '—', cap.fpe != null ? '预期 ' + cap.fpe.toFixed(1) : '')}</div>
      <div class="sub">近两年股价，起点 = 100（虚线为医疗保健 ETF）</div>${lines}`)}
    ${sec('这一面的消息', faceEvents(co, 'fin'))}
    <div class="note">${esc(F.note)}</div>${F.gaps.map(x => `<div class="note">缺口：${esc(x.replace(/^fin[^：]*：/, ''))}</div>`).join('')}
  </div>`;
}
function mktLedger(co, item) {
  const C = DATA.cos[co], cur = C.fin.cur;
  const m = C.mkt.filter(x => !/^其他/.test(x.n) && x.v != null).sort((a, b) => b.v - a.v);
  const A = C.fin.annual, a1 = A[A.length - 1];
  const sel = item && item.startsWith('p:') ? item.slice(2) : null;
  const other = C.mkt.find(x => /^其他/.test(x.n));
  return `<div class="lg">${faceHeader(co, 'mkt', `${esc(C.mktPeriod || '')} 单品销售 · ${esc(CUR[cur] || cur)} · 竖线是上一年`)}
    ${m.length ? sec('单品销售', svgHBars({ items: m.map(x => ({ label: shortName(x.n, 12), v: x.v, pv: x.pv, ref: 'bar:mkt:p:' + x.n, hl: x.n === sel, text: fmtYi(x.v) + (x.g != null ? ' ' + fmtPct(x.g, 0) : '') })), color: 'var(--f-mkt)' }),
      `前 ${m.length} 项占营收 ${Math.round(m.reduce((s, x) => s + x.v, 0) / a1.rev * 100)}%`) : sec('单品销售', '<div class="note">这家公司没有披露单品收入。</div>')}
    ${other ? `<div class="note">另有“${esc(other.n)}” ${fmtYi(other.v)}，未画出。</div>` : ''}
    ${C.loe.length ? sec('专利到期', `<div class="tbl-w"><table class="tbl"><thead><tr><th>产品</th><th>美国</th><th>欧洲</th></tr></thead><tbody>${C.loe.map(x => `<tr><td>${esc(x.p)}</td><td style="white-space:normal">${esc(x.us)}</td><td style="white-space:normal">${esc(x.eu)}</td></tr>`).join('')}</tbody></table></div>`) : ''}
    ${sec('这一面的消息', faceEvents(co, 'mkt'))}
  </div>`;
}
function pipeLedger(co, item) {
  const C = DATA.cos[co], as = C.pipe.assets;
  if (!as.length) {
    const seg = (C.segments || []).filter(s => s[1] != null);
    return `<div class="lg">${faceHeader(co, 'pipe', '服务型公司，没有自有管线；这一面换成业务结构')}
      ${seg.length ? sec('业务结构', svgHBars({ items: seg.map(s => ({ label: shortName(s[0], 12), v: s[1], ref: 'bar:pipe:seg:' + s[0], text: Math.round(s[1] * 100) + '%' })), color: 'var(--f-pipe)' })) : ''}
      ${C.serv ? sec('服务能力', `<p style="margin:0">${esc(C.serv)}</p>`) : ''}
      ${C.prodSummary ? sec('产能', `<p style="margin:0">${esc(C.prodSummary)}</p>`) : ''}
      ${sec('这一面的消息', faceEvents(co, 'pipe'))}</div>`;
  }
  const selPh = item && item.startsWith('ph:') ? item.slice(3) : null;
  const cnt = PH_ORDER.map(p => [p, as.filter(a => a.ph === p).length]);
  const order = [...PH_ORDER].reverse();
  const groups = order.map(p => [p, as.filter(a => a.ph === p)]).filter(g => g[1].length);
  if (selPh) groups.sort((a, b) => (b[0] === selPh) - (a[0] === selPh));
  const asset = a => `<div class="it"><div class="d">${esc(TR.mods[a.mod] ? TR.mods[a.mod].replace('与蛋白', '').replace(' 偶联药', '') : a.mod)}</div><div class="b"><div class="t">${esc(a.n)}${a.c && a.c !== a.n ? ` <span class="m" style="color:var(--ink-3)">${esc(a.c)}</span>` : ''}</div><div class="m">${esc(a.tgt || '')}${a.tgt ? ' · ' : ''}${esc(a.ind || '')}${a.partner ? ' · 伙伴 ' + esc(a.partner) : ''}${a.nx ? ' · 下一步 ' + esc(a.nx.d) + ' ' + esc(a.nx.w) : ''}</div></div></div>`;
  return `<div class="lg">${faceHeader(co, 'pipe', `代表资产 ${as.length} 项 · 截至 ${esc(C.pipe.asOf || '')}`)}
    ${sec('按阶段', svgHBars({ items: cnt.map(([p, n]) => ({ label: PH_SHORT[p], v: n, ref: 'bar:pipe:ph:' + p, hl: p === selPh, text: String(n) })), color: 'var(--f-pipe)', labW: 70 }))}
    ${groups.map(([p, g]) => sec(`${PH_SHORT[p]} · ${g.length}`, `<div class="list">${g.map(asset).join('')}</div>`)).join('')}
    ${C.ai.length ? sec('AI 与数字化伙伴', `<div class="list">${C.ai.map(x => `<div class="it"><div class="d">${esc((x.since || '').slice(0, 7))}</div><div class="b"><div class="t">${esc(x.n)}</div><div class="m">${esc(x.scope)}${x.value ? ' · ' + esc(x.value) : ''}</div></div></div>`).join('')}</div>`) : ''}
    <div class="btnrow"><button class="btn pri" data-act="totree" data-co="${co}">在技术树里看 ${esc(C.zh)} 的技术路径 →</button></div>
    ${sec('这一面的消息', faceEvents(co, 'pipe'))}
    <div class="note">${esc(C.pipe.note)}</div>
  </div>`;
}
function orgLedger(co) {
  const C = DATA.cos[co];
  const ppl = C.people.slice().sort((a, b) => a.tier - b.tier);
  return `<div class="lg">${faceHeader(co, 'org', `高管 ${ppl.length} 人 · 来自同行 ${C.tin.length} · 流向同行 ${C.tout.length}`)}
    ${sec('高管团队', `<div class="list">${ppl.map(p => `<div class="it"><div class="d">${esc(p.since ? p.since.slice(0, 7) : '—')}</div><div class="b"><div class="t">${esc(p.n)}</div><div class="m">${esc(p.t)}${p.prev.length ? ' · 曾在 ' + p.prev.map(esc).join('、') : ''}</div></div></div>`).join('')}</div>`)}
    ${sec('来自同行', C.tin.length ? `<div class="list">${C.tin.map(t => `<div class="it" ${DATA.cos[t.co] ? `data-ref="co:${t.co}"` : ''}><div class="d">${esc(coName(t.co))}</div><div class="b"><div class="t">${esc(t.who)}</div><div class="m">原 ${esc(t.org)} ${esc(t.role)} → 现 ${esc(t.now)}</div></div></div>`).join('')}</div>` : '<div class="note">无记录</div>')}
    ${sec('流向同行', C.tout.length ? `<div class="list">${C.tout.map(t => `<div class="it"><div class="d">${esc(coName(t.co))}</div><div class="b"><div class="t">${esc(t.who)}</div><div class="m">原 ${esc(t.role)} → 现 ${esc(coName(t.co))} ${esc(t.now)}</div></div></div>`).join('')}</div>` : '<div class="note">无记录</div>')}
    ${sec('这一面的消息', faceEvents(co, 'org', { days: 365 }))}
  </div>`;
}
const DEAL_K = { license: '授权合作', ma: '并购', finance: '融资', return: '股东回报', divest: '出售资产' };
const PART_K = { co_dev: '共同开发', license: '授权', m_and_a: '并购', research: '研究合作', commercial: '商业化', supply: '供应', ip_settlement: '专利和解', compete: '竞争' };
function dealLedger(co, item) {
  const C = DATA.cos[co];
  const ds = C.deals.slice().reverse();
  return `<div class="lg">${faceHeader(co, 'deal', '交易、融资、合作与历史节点 · 金额按披露口径')}
    ${sec('交易与融资', ds.length ? `<div class="list">${ds.map(d => `<div class="it ${item === 'd:' + d.d + ':' + d.w ? 'hot' : ''}" data-ref="bar:deal:d:${esc(d.d + ':' + d.w)}"><div class="d">${esc(d.d)}</div><div class="b"><div class="t">${esc(d.w)} <span class="tag">${DEAL_K[d.k]}</span></div><div class="m">${esc(d.t)} · ${esc(d.v)}${d.usd != null && d.approx ? ` · 约 ${fmtBn(d.usd)}` : ''}</div></div></div>`).join('')}</div>` : '<div class="note">无记录</div>')}
    ${sec('合作网络', `<div class="list">${C.part.map(p => `<div class="it" ${DATA.cos[p.id] ? `data-act="open" data-co="${p.id}" data-ref="co:${p.id}"` : ''}><div class="d">${esc(p.d ? p.d.slice(0, 7) : '—')}</div><div class="b"><div class="t">${esc(p.n)} <span class="tag">${esc(PART_K[p.k] || p.k)}</span></div><div class="m">${esc(p.t)}</div></div></div>`).join('') || '<div class="note">无记录</div>'}</div>`)}
    ${C.hist.length ? sec('历史节点', `<div class="list">${C.hist.map(h => `<div class="it"><div class="d">${esc(h.y)}</div><div class="b"><div class="t">${esc(h.t)}</div></div></div>`).join('')}</div>`) : ''}
    ${sec('这一面的消息', faceEvents(co, 'deal', { days: 180 }))}
    <div class="note">柱高用披露的总额（含里程碑上限）；非美元金额按近似汇率折成美元，只用于比较高低。</div>
  </div>`;
}
function polLedger(co, item) {
  const C = DATA.cos[co];
  const sel = item && item.startsWith('pol:') ? item.slice(4) : null;
  return `<div class="lg">${faceHeader(co, 'pol', '政策敞口按影响打分：−3 不利 到 +3 有利（定性）')}
    ${sec('政策敞口', svgDiverge({ items: C.pol.map(x => ({ label: shortName(x.n, 13), v: x.imp, ref: 'bar:pol:pol:' + x.n, hl: x.n === sel })) }))}
    <div class="list">${C.pol.map(x => `<div class="it ${x.n === sel ? 'hot' : ''}" data-ref="bar:pol:pol:${esc(x.n)}"><div class="d ${x.imp < 0 ? 'dn' : 'up'}">${x.imp > 0 ? '+' : ''}${x.imp}</div><div class="b"><div class="t">${esc(x.n)} <span class="tag">${esc(x.reg)}</span></div><div class="m">${esc(x.since)} 起 · ${esc(x.t)}${x.prods.length ? ' · 涉及 ' + x.prods.map(esc).join('、') : ''}</div></div></div>`).join('')}</div>
    ${sec('这一面的消息', faceEvents(co, 'pol'))}
  </div>`;
}
function boxLedger() {
  const st = BOX.st;
  if (!st.co) return worldLedger();
  if (!st.face) return companyLedger(st.co);
  return ({ fin: finLedger, mkt: mktLedger, pipe: pipeLedger, org: orgLedger, deal: dealLedger, pol: polLedger }[st.face])(st.co, st.item);
}

/* ---------- tree ledgers ---------- */
function plChip(p) { return `<span class="tag" style="--c:var(--p-${p})">${esc(PILLAR[p].n)}</span>`; }
function coFootCounts(co) {
  const fp = footprint(co), c = Object.fromEntries(PILLAR_ORDER.map(p => [p, 0]));
  fp.exact.forEach(f => { if (c[f.pl] != null) c[f.pl]++; });
  fp.inf.forEach(f => { if (c[f.pl] != null) c[f.pl] += f.assets.length; });
  return { c, fp };
}
const TREE_COS = () => DATA.order.filter(co => DATA.cos[co].col !== 'cxo');
function industryLedger() {
  const rows = PILLAR_ORDER.map(p => ({ label: PILLAR[p].n.replace(/与.*$/, ''), color: `var(--p-${p})`, ref: 'tp:' + p, dots: TR.nodes.filter(n => n.pl === p).map(n => ({ x: n.y, r: { 1: 4, 2: 3.2, 3: 2.5, 4: 2 }[n.imp] || 2.4, hollow: n.fut, ref: 'tn:' + n.id, title: n.y + ' ' + n.n })) }));
  const mx = TREE_COS().map(co => [co, coFootCounts(co).c]);
  const vmax = Math.max(...mx.flatMap(([, c]) => Object.values(c)), 1);
  return `<div class="lg">
    <div class="lg-h"><div class="eb">技术树 · 全行业</div><h2>${TR.nodes.length} 项技术长在同一棵树上</h2><p>高度是年代，八根主枝是八个技术方向。拖动下方的年份可以回看它怎么长出来。</p></div>
    <div class="read"><em>怎么读</em><ol>
      <li><b>越高越新</b>：树根是 1950 年前的奠基技术，虚线圈是 2026 年，圈外的线框是未来趋势。</li>
      <li><b>方向固定</b>：每种颜色一根主枝，换公司也不会动。从上往下看，一圈圈就是年轮。</li>
      <li><b>点一项技术</b>：金线把它的前置技术一路连到树根，蓝线是它催生的技术。</li>
      <li><b>选一家公司</b>：它的药物挂成金色果实，按年份串成一条流动的金线。</li></ol></div>
    ${sec('八个方向的生长', svgStrip({ rows, title: '八个方向的技术年代分布' }), '点越大越重要 · 空心 = 未来')}
    ${sec('谁在用哪些方向', `<div class="tbl-w"><table class="mx"><thead><tr><th></th>${PILLAR_ORDER.map(p => `<th title="${esc(PILLAR[p].n)}"><i style="display:inline-block;width:9px;height:9px;border-radius:2px;background:var(--p-${p})"></i></th>`).join('')}</tr></thead><tbody>
      ${mx.map(([co, c]) => `<tr data-act="tco" data-co="${co}" data-ref="tc:${co}"><td class="n">${esc(DATA.cos[co].zh)}</td>${PILLAR_ORDER.map(p => `<td class="${c[p] ? '' : 'c0'}" style="background:${c[p] ? `color-mix(in srgb, var(--p-${p}) ${Math.round(18 + 62 * c[p] / vmax)}%, transparent)` : 'var(--surface-2)'}">${c[p] || ''}</td>`).join('')}</tr>`).join('')}
      </tbody></table></div><div class="note">数字 = 落在这个方向上的药物与管线数，含按药物形态推断的部分。点一行看这家公司的路径。</div>`)}
    ${sec('下一步：把课题组放进同一棵树', `<p style="margin:0;color:var(--ink-2)">树的坐标已经固定：高度 = 年代，方位 = 技术方向。以后接入全球课题组时，每个课题组就是挂在它所做技术上的一簇小光点，按论文与专利的时间往上长；课题组之间的合作与师承是连线，公司从哪个课题组引进技术也能直接连过去。读法不变，只是树上多了一层。</p>`)}
  </div>`;
}
function companyTreeLedger(co) {
  const C = DATA.cos[co];
  const { fp } = coFootCounts(co);
  const used = TREE.used || new Set();
  const pls = new Set([...fp.exact.map(f => f.pl), ...fp.inf.map(f => f.pl)]);
  const newest = [...used].map(id => NODE[id]).filter(Boolean).sort((a, b) => b.y - a.y)[0];
  const appr = fp.exact.filter(f => f.shape === 'fruit').length;
  const rowsP = PILLAR_ORDER.map(p => ({ id: p, label: PILLAR[p].n.replace(/与.*$/, ''), color: `var(--p-${p})` }));
  const pts = [...fp.exact.map(f => ({ year: f.year, row: f.pl, solid: !f.est, hollow: f.est, ref: 'tf:' + f.id, title: (f.est ? '' : Math.floor(f.year) + ' ') + f.d.n })), ...fp.inf.map(f => ({ year: 2026.5, row: f.pl, hollow: true, count: f.assets.length, ref: 'tf:' + f.id, title: TR.mods[f.mod] + ' ×' + f.assets.length }))];
  const x0 = Math.max(1960, Math.floor(Math.min(...fp.exact.map(f => f.year), 2010) / 10) * 10 - 5);
  return `<div class="lg">
    ${xlBtn('co', co) ? `<div class="btnrow" style="margin:0 0 8px">${xlBtn('co', co)}</div>` : ''}
    <div class="lg-h"><div class="eb">技术树 · 公司路径</div><h2>${esc(C ? C.zh : co)}的技术路径</h2><p>实心果实是数据里有技术明细的药物，按年份串成一条线；虚线框是只知道药物形态、按形态推断挂上的管线。</p></div>
    <div class="kpis">${kpi('有技术明细的药物', String(fp.exact.length), `其中已上市 ${appr}`)}${kpi('用到的技术', String(used.size), `覆盖 ${pls.size} / 8 个方向`)}${kpi('推断的管线', String(fp.inf.reduce((s, f) => s + f.assets.length, 0)), fp.inf.map(f => TR.mods[f.mod].replace('与蛋白', '').replace(' 偶联药', '')).join('、') || '—')}${kpi('最新用到的技术', newest ? String(newest.y) : '—', newest ? esc(newest.n) : '')}</div>
    ${sec('路径', pts.length ? svgPath({ rows: rowsP, pts, x0, title: '公司技术路径' }) : '<div class="note">这家公司在技术数据里还没有药物。</div>', '左右是年份 · 行是方向')}
    ${sec('药物（按年份）', fp.exact.length ? `<div class="list">${fp.exact.map(f => `<div class="it" data-ref="tf:${f.id}" data-act="tsel" data-k="fruit" data-id="${f.id}"><div class="d">${f.est ? '待补' : Math.floor(f.year)}</div><div class="b"><div class="t"><span class="sw" style="background:var(--p-${f.pl})"></span>${esc(f.d.n)} <span class="m" style="color:var(--ink-3)">${esc(f.d.en)}</span></div><div class="m">${esc(FRUIT_N[f.shape])} · ${esc(f.role)} · ${f.d.techs.map(t => NODE[t] ? esc(NODE[t].n) : '').filter(Boolean).slice(0, 4).join(' / ')}</div></div></div>`).join('')}</div>` : '<div class="note">无</div>')}
    ${fp.inf.length ? sec('推断的管线', `<div class="list">${fp.inf.map(f => `<div class="it" data-ref="tf:${f.id}" data-act="tsel" data-k="fruit" data-id="${f.id}"><div class="d">×${f.assets.length}</div><div class="b"><div class="t"><span class="sw" style="background:var(--p-${f.pl})"></span>${esc(TR.mods[f.mod])}</div><div class="m">${f.assets.slice(0, 5).map(a => esc(a.n) + '（' + esc(PH_SHORT[a.ph] || a.ph) + '）').join('、')}${f.assets.length > 5 ? ' 等' : ''}</div></div></div>`).join('')}</div>`) : ''}
    ${sec('换一家公司', `<div class="chips">${TREE_COS().map(c => `<button class="chip ${c === co ? 'on' : ''}" data-act="tco" data-co="${c}">${esc(DATA.cos[c].zh)}</button>`).join('')}<button class="chip" data-act="tco" data-co="">不选（看全行业）</button></div>`)}
  </div>`;
}
function nodeLedger(id) {
  const n = NODE[id], L = lineage(id, 12, 2);
  const up = [...L.up].map(x => NODE[x]).sort((a, b) => a.y - b.y);
  const dn = [...L.down].map(x => NODE[x]).sort((a, b) => a.y - b.y);
  const li = (x, cur) => `<div class="it ${cur ? 'cur' : ''}" data-ref="tn:${x.id}" ${cur ? '' : `data-act="tsel" data-k="node" data-id="${x.id}"`} style="position:relative"><span class="dot" style="background:var(--p-${x.pl});color:var(--p-${x.pl})"></span><div class="d">${x.y}</div><div class="b"><div class="t">${esc(x.n)}</div><div class="m">${esc(PILLAR[x.pl].n)} · ${esc(STAGE[x.st] || '')}</div></div></div>`;
  const drugs = (USED_BY[id] || []).map(d => DRUG[d]);
  return `<div class="lg">
    ${xlBtn('tech', id) ? `<div class="btnrow" style="margin:0 0 8px">${xlBtn('tech', id)}</div>` : ''}
    <div class="lg-h"><div class="eb">${plChip(n.pl)}<span>${esc(SUBDIR[n.sd] ? SUBDIR[n.sd].n : '')}</span></div><h2>${esc(n.n)}</h2><p>${esc(n.en)} · ${n.fut ? '预计 ' : n.ax ? '约 ' : ''}${n.y} 年 · ${esc(STAGE[n.st] || '')} · ${esc(n.kind)}</p></div>
    <p style="margin:0 0 6px">${esc(n.desc)}</p>
    ${n.solved || n.limit ? sec('它解决了什么，又留下了什么', `${n.solved ? `<div class="evo" style="--c:var(--p-${n.pl})"><em>解决了</em><p>${esc(n.solved)}</p></div>` : ''}${n.limit ? `<div class="evo" style="--c:var(--warn,#ffb347)"><em>留下的局限 → 催生下一代</em><p>${esc(n.limit)}</p></div>` : ''}${n.era ? `<div class="note">${esc(n.era)}</div>` : ''}`) : ''}
    ${sec('来龙去脉', `<div class="lineage">${up.map(x => li(x)).join('')}${li(n, true)}${dn.map(x => li(x)).join('')}</div>`, `前置 ${up.length} · 催生 ${dn.length}`)}
    ${sec('用到它的药物', drugs.length ? `<div class="chips">${drugs.map(d => `<button class="chip" data-act="drug" data-id="${d.id}">${esc(d.n)}<span class="c">${esc(d.cos.map(c => coName(c[0])).slice(0, 2).join('/'))}</span></button>`).join('')}</div>` : '<div class="note">技术数据里还没有药物直接引用它。</div>')}
  </div>`;
}
function fruitLedger(fid) {
  const fp = TREE.fp || (TREE.st.co ? footprint(TREE.st.co) : { exact: [], inf: [] });
  const f = [...fp.exact, ...fp.inf].find(x => x.id === fid); if (!f) return TREE.st.co ? companyTreeLedger(TREE.st.co) : industryLedger();
  if (f.kind === 'inf') {
    return `<div class="lg"><div class="lg-h"><div class="eb">推断 · ${esc(DATA.cos[TREE.st.co].zh)}</div><h2>${esc(TR.mods[f.mod])} · ${f.assets.length} 项管线</h2><p>这些资产在数据里没有技术明细，按药物形态挂在「${esc(SUBDIR[f.sd].n)}」这根枝上。补上技术明细后会变成实心果实。</p></div>
      <div class="list">${f.assets.map(a => `<div class="it"><div class="d">${esc(PH_SHORT[a.ph] || a.ph)}</div><div class="b"><div class="t">${esc(a.n)}</div><div class="m">${esc(a.tgt || '')} · ${esc(a.ind || '')}</div></div></div>`).join('')}</div></div>`;
  }
  const d = f.d;
  const st = STAGE_GROUPS.map(g => [g.n, d.techs.filter(t => NODE[t] && g.ids.includes(NODE[t].st))]).filter(x => x[1].length);
  return `<div class="lg">
    <div class="lg-h"><div class="eb">药物 · ${esc(FRUIT_N[f.shape])}</div><h2>${esc(d.n)} <span class="en">${esc(d.en)}</span></h2><p>${f.est ? '上市年份待补 · 最近动态 ' + esc(d.evd) : Math.floor(f.year) + ' 年'} · ${esc(TR.mods[d.mod] || d.mod)} · ${d.cos.map(c => esc(coName(c[0])) + '（' + esc(c[1]) + '）').join('、')}</p></div>
    ${sec('它站在哪些技术上（按研发链条）', `<div class="stk">${st.map(([g, ts]) => `<div class="row"><div class="s">${esc(g)}</div><div class="chips">${ts.map(t => `<button class="chip" data-act="tsel" data-k="node" data-id="${t}" data-ref="tn:${t}"><i style="background:var(--p-${NODE[t].pl})"></i>${esc(NODE[t].n)}<span class="c">${NODE[t].y}</span></button>`).join('')}</div></div>`).join('')}</div><div class="note">树上的金线从果实连到这些技术，淡金线再往下连到它们的前置技术。</div>`)}
    ${d.ind || d.tgt ? sec('适应症与靶点', `<p style="margin:0">${esc(d.ind || '')}${d.tgt ? ' · 靶点 ' + esc(d.tgt) : ''}</p>${d.note ? `<div class="note">${esc(d.note)}</div>` : ''}`) : ''}
    ${f.est ? '<div class="note">这条药物在技术数据里没有上市年份，暂时按最近一条动态的时间挂在树上。</div>' : ''}
  </div>`;
}
function pillarLedger(p) {
  const P = PILLAR[p];
  const sds = TR.subdirs.filter(s => s.pl === p);
  const rows = sds.map(s => ({ label: shortName(s.n, 8), color: `var(--p-${p})`, ref: 'tsd:' + s.id, dots: TR.nodes.filter(n => n.sd === s.id).map(n => ({ x: n.y, r: { 1: 4, 2: 3.2, 3: 2.5, 4: 2 }[n.imp] || 2.4, hollow: n.fut, ref: 'tn:' + n.id, title: n.y + ' ' + n.n })) }));
  const front = TR.nodes.filter(n => n.pl === p && (n.y >= 2018 || n.fut)).sort((a, b) => a.y - b.y);
  const cos = TREE_COS().map(co => [co, coFootCounts(co).c[p]]).filter(x => x[1]).sort((a, b) => b[1] - a[1]);
  return `<div class="lg">
    <div class="lg-h"><div class="eb"><span class="tag" style="--c:var(--p-${p})">技术方向</span></div><h2>${esc(P.n)}</h2><p>${esc(P.desc)}</p></div>
    ${sec('子方向（每行是树上的一根枝）', svgStrip({ rows, labW: 110, title: P.n }))}
    ${sec('前沿与未来', `<div class="list">${front.map(n => `<div class="it" data-ref="tn:${n.id}" data-act="tsel" data-k="node" data-id="${n.id}"><div class="d">${n.y}</div><div class="b"><div class="t">${esc(n.n)}${n.fut ? ' <span class="tag new">未来趋势</span>' : ''}</div><div class="m">${esc(SUBDIR[n.sd].n)}</div></div></div>`).join('')}</div>`)}
    ${sec('哪些公司在这个方向上', cos.length ? `<div class="chips">${cos.map(([co, n]) => `<button class="chip" data-act="tco" data-co="${co}">${esc(DATA.cos[co].zh)}<span class="c">${n}</span></button>`).join('')}</div>` : '<div class="note">暂无</div>')}
  </div>`;
}
function treeLedger() {
  const st = TREE.st, sel = st.sel;
  if (sel && sel.k === 'node') return nodeLedger(sel.id);
  if (sel && sel.k === 'fruit') return fruitLedger(sel.id);
  if (sel && sel.k === 'pillar') return pillarLedger(sel.id);
  if (st.co) return companyTreeLedger(st.co);
  return industryLedger();
}

/* ---------- render + echo ---------- */
let lastLedgerKey = '';
function renderLedger() {
  const L = $('#ledger');
  const key = G.modeId === 'box' ? ['box', BOX.st.co, BOX.st.face].join('|') : ['tree', TREE.st.co, TREE.st.sel && TREE.st.sel.k + TREE.st.sel.id].join('|');
  const keep = key === lastLedgerKey ? L.scrollTop : 0;
  try { L.innerHTML = G.modeId === 'box' ? boxLedger() : treeLedger(); } catch (e) { console.error(e); L.innerHTML = '<div class="lg"><p>这一页的数据没有渲染出来。</p></div>'; }
  L.scrollTop = keep; lastLedgerKey = key;
  if (G.modeId === 'box' && BOX.pendingEv != null && BOX.st.co) { const el = L.querySelector(`[data-ref="ev:${BOX.st.co}:${BOX.pendingEv}"]`); if (el) { el.classList.add('hot'); el.scrollIntoView({ block: 'center' }); } BOX.pendingEv = null; }
}
let echoed = [];
function echoLedger(ref) {
  echoed.forEach(el => el.classList.remove('hot')); echoed = [];
  if (!ref) return;
  $$(`#ledger [data-ref="${CSS.escape(ref)}"]`).forEach(el => { el.classList.add('hot'); echoed.push(el); });
}
function wireLedger() {
  const L = $('#ledger');
  L.addEventListener('click', e => {
    const a = e.target.closest('[data-act]'); if (!a) return;
    const act = a.dataset.act, co = a.dataset.co;
    if (act === 'open') { if (G.modeId !== 'box') setMode('box'); openCompany(co); }
    else if (act === 'openev') { const ev = +a.dataset.ev; const e2 = DATA.cos[co].ev[ev]; BOX.pendingEv = ev; openCompany(co, e2.f); if (BOX.st.co === co && BOX.st.face === e2.f) renderLedger(); }
    else if (act === 'face') focusFace(a.dataset.face);
    else if (act === 'totree') { setMode('tree'); setFootprint(co); }
    else if (act === 'tco') { if (TREE.st.sel) TREE.st.sel = null; setFootprint(co || null); }
    else if (act === 'tsel') treeSelect({ k: a.dataset.k, id: a.dataset.id });
    else if (act === 'drug') {
      const d = DRUG[a.dataset.id]; const mine = d.cos.find(c => TREE_COS().includes(c[0]));
      if (mine && TREE.st.co !== mine[0]) setFootprint(mine[0], false);
      const fp = TREE.fp; if (fp && fp.exact.find(f => f.id === d.id)) treeSelect({ k: 'fruit', id: d.id });
    }
  });
  L.addEventListener('click', e => { // chart clicks (bars in the 2D page choose the item)
    const g = e.target.closest('[data-ref^="bar:"]'); if (!g || G.modeId !== 'box' || !BOX.st.co) return;
    const parts = g.dataset.ref.split(':'); const face = parts[1], key = parts.slice(2).join(':');
    if (face === BOX.st.face) { BOX.st.item = key; updateBarLabels(); renderLedger(); }
  });
  L.addEventListener('mouseover', e => { const r = e.target.closest('[data-ref]'); if (r && G.mode && G.mode.refHover) G.mode.refHover(r.dataset.ref); });
  L.addEventListener('mouseout', e => { const r = e.target.closest('[data-ref]'); if (r && (!e.relatedTarget || !r.contains(e.relatedTarget)) && G.mode && G.mode.refHover) G.mode.refHover(null); });
}
