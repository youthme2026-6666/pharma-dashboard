/* ===== 2D charts for the ledger (inline SVG strings, theme colours via CSS variables) ===== */
const CW = 394; // ledger chart width in viewBox units

function niceMax(v) {
  if (!(v > 0)) return 1;
  const p = Math.pow(10, Math.floor(Math.log10(v)));
  const n = v / p;
  const m = n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10;
  return m * p;
}
function ticks(max, n = 4) { const out = []; for (let i = 0; i <= n; i++) out.push(max * i / n); return out; }

/* vertical bars, optional overlaid line (second measure on same unit) */
function svgBars(o) {
  const items = o.items, W = CW, H = o.h || 190, padL = 46, padR = 8, padT = 16, padB = 34;
  const vmax = niceMax(Math.max(...items.map(i => Math.max(i.v || 0, i.v2 || 0)), 1e-9));
  const iw = (W - padL - padR) / items.length, bw = Math.min(34, iw * 0.56);
  const y = v => padT + (H - padT - padB) * (1 - v / vmax);
  let s = `<svg class="ch" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.title || '')}">`;
  ticks(vmax).forEach(t => { s += `<line class="grid" x1="${padL}" x2="${W - padR}" y1="${y(t)}" y2="${y(t)}"/><text x="${padL - 6}" y="${y(t) + 3.5}" text-anchor="end">${esc(o.fmtAxis ? o.fmtAxis(t) : t)}</text>`; });
  items.forEach((it, i) => {
    const cx = padL + iw * (i + 0.5), v = it.v || 0;
    const on = it.hl;
    s += `<g data-ref="${esc(it.ref || '')}"><rect x="${cx - iw / 2}" y="${padT}" width="${iw}" height="${H - padT - padB}" style="fill:transparent"/>`;
    s += `<rect x="${cx - bw / 2}" y="${y(v)}" width="${bw}" height="${Math.max(0.5, y(0) - y(v))}" rx="2" style="fill:${on ? 'var(--gold-2)' : (o.color || 'var(--ink-3)')};opacity:${on ? 1 : (o.dimOthers ? 0.55 : 0.78)}"/>`;
    if (on || o.allValues) s += `<text class="val" x="${cx}" y="${y(v) - 5}" text-anchor="middle">${esc(o.fmt ? o.fmt(v) : v)}</text>`;
    s += `<text class="lab" x="${cx}" y="${H - padB + 15}" text-anchor="middle">${esc(it.label)}</text></g>`;
  });
  if (o.line) {
    const pts = items.map((it, i) => [padL + iw * (i + 0.5), y(it.v2 || 0)]);
    s += `<polyline points="${pts.map(p => p.join(',')).join(' ')}" style="fill:none;stroke:${o.lineColor || 'var(--accent)'};stroke-width:2"/>`;
    pts.forEach((p, i) => { s += `<circle cx="${p[0]}" cy="${p[1]}" r="3" style="fill:var(--surface);stroke:${o.lineColor || 'var(--accent)'};stroke-width:2"/>`; });
  }
  s += `<line class="axis" x1="${padL}" x2="${W - padR}" y1="${y(0)}" y2="${y(0)}"/></svg>`;
  return s;
}

/* horizontal bars with optional prior value tick */
function svgHBars(o) {
  const items = o.items, W = CW, rowH = o.rowH || 24, labW = o.labW || 118, padR = 70, H = items.length * rowH + 8;
  const vmax = Math.max(...items.map(i => Math.max(Math.abs(i.v || 0), Math.abs(i.pv || 0))), 1e-9);
  const x = v => labW + (W - labW - padR) * (v / vmax);
  let s = `<svg class="ch" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.title || '')}">`;
  items.forEach((it, i) => {
    const yy = 4 + i * rowH, v = it.v || 0;
    const c = it.color || o.color || 'var(--ink-3)';
    s += `<g data-ref="${esc(it.ref || '')}"><rect x="0" y="${yy}" width="${W}" height="${rowH}" style="fill:transparent"/>`;
    s += `<text class="lab" x="${labW - 8}" y="${yy + rowH / 2 + 4}" text-anchor="end">${esc(it.label)}</text>`;
    s += `<rect x="${labW}" y="${yy + 5}" width="${Math.max(1, x(v) - labW)}" height="${rowH - 10}" rx="2" style="fill:${it.hl ? 'var(--gold-2)' : c};opacity:${it.hl ? 1 : 0.8}"/>`;
    if (it.pv != null) s += `<line x1="${x(it.pv)}" x2="${x(it.pv)}" y1="${yy + 3}" y2="${yy + rowH - 3}" style="stroke:var(--ink-2);stroke-width:1.5;opacity:.7"/>`;
    s += `<text x="${x(v) + 6}" y="${yy + rowH / 2 + 4}" class="${it.hl ? 'val' : ''}">${esc(it.text != null ? it.text : (o.fmt ? o.fmt(v) : v))}</text></g>`;
  });
  s += '</svg>';
  return s;
}

/* diverging bars (policy impact −3..+3) */
function svgDiverge(o) {
  const items = o.items, W = CW, rowH = 26, labW = 150, H = items.length * rowH + 22, mid = labW + (W - labW) / 2, half = (W - labW) / 2 - 22;
  let s = `<svg class="ch" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.title || '')}">`;
  s += `<line class="axis" x1="${mid}" x2="${mid}" y1="2" y2="${H - 18}"/>`;
  s += `<text x="${mid - half}" y="${H - 4}">不利 −3</text><text x="${mid + half}" y="${H - 4}" text-anchor="end">有利 +3</text>`;
  items.forEach((it, i) => {
    const yy = 2 + i * rowH, v = it.v || 0, w = half * Math.abs(v) / 3;
    const c = v < 0 ? 'var(--bad)' : 'var(--good)';
    s += `<g data-ref="${esc(it.ref || '')}"><rect x="0" y="${yy}" width="${W}" height="${rowH}" style="fill:transparent"/>`;
    s += `<text class="lab" x="${labW - 8}" y="${yy + rowH / 2 + 4}" text-anchor="end">${esc(it.label)}</text>`;
    s += `<rect x="${v < 0 ? mid - w : mid}" y="${yy + 6}" width="${Math.max(1, w)}" height="${rowH - 12}" rx="2" style="fill:${c};opacity:${it.hl ? 1 : 0.85}"/>`;
    s += `<text x="${v < 0 ? mid - w - 5 : mid + w + 5}" y="${yy + rowH / 2 + 4}" text-anchor="${v < 0 ? 'end' : 'start'}" class="${it.hl ? 'val' : ''}">${v > 0 ? '+' : ''}${v}</text></g>`;
  });
  s += '</svg>';
  return s;
}

/* line chart (normalised series) */
function svgLines(o) {
  const W = CW, H = o.h || 150, padL = 34, padR = 52, padT = 10, padB = 22;
  const all = o.series.flatMap(s => s.pts.filter(v => v != null));
  let lo = Math.min(...all), hi = Math.max(...all);
  const span = hi - lo || 1; lo -= span * 0.08; hi += span * 0.08;
  const n = Math.max(...o.series.map(s => s.pts.length));
  const x = i => padL + (W - padL - padR) * i / (n - 1), y = v => padT + (H - padT - padB) * (1 - (v - lo) / (hi - lo));
  let s = `<svg class="ch" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.title || '')}">`;
  [lo + (hi - lo) * 0.1, (lo + hi) / 2, hi - (hi - lo) * 0.1].forEach(t => { s += `<line class="grid" x1="${padL}" x2="${W - padR}" y1="${y(t)}" y2="${y(t)}"/><text x="${padL - 5}" y="${y(t) + 3.5}" text-anchor="end">${Math.round(t)}</text>`; });
  (o.xLabels || []).forEach(l => { s += `<text x="${x(l.i)}" y="${H - 5}" text-anchor="middle">${esc(l.t)}</text>`; });
  o.series.forEach(se => {
    const pts = se.pts.map((v, i) => v == null ? null : [x(i), y(v)]).filter(Boolean);
    s += `<polyline points="${pts.map(p => p[0].toFixed(1) + ',' + p[1].toFixed(1)).join(' ')}" style="fill:none;stroke:${se.color};stroke-width:${se.w || 2};${se.dash ? 'stroke-dasharray:4 3;' : ''}"/>`;
    const last = pts[pts.length - 1];
    s += `<circle cx="${last[0]}" cy="${last[1]}" r="3" style="fill:${se.color}"/><text x="${last[0] + 6}" y="${last[1] + 3.5}" style="fill:${se.color}">${esc(se.name)} ${Math.round(se.pts[se.pts.length - 1])}</text>`;
  });
  s += '</svg>';
  return s;
}

/* year strip: rows of dots on a shared year axis */
function svgStrip(o) {
  const W = CW, labW = o.labW || 96, rowH = o.rowH || 22, x0 = o.x0 || 1950, x1 = o.x1 || 2030, padR = 10, H = o.rows.length * rowH + 22;
  const x = yr => labW + (W - labW - padR) * (clamp(yr, x0, x1) - x0) / (x1 - x0);
  let s = `<svg class="ch" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.title || '')}">`;
  (o.ticks || [1950, 1970, 1990, 2010, 2026]).forEach(t => { s += `<line class="grid" x1="${x(t)}" x2="${x(t)}" y1="2" y2="${H - 18}" ${t === 2026 ? 'style="stroke:var(--ink-3);stroke-dasharray:3 3"' : ''}/><text x="${x(t)}" y="${H - 5}" text-anchor="middle">${t}</text>`; });
  o.rows.forEach((r, i) => {
    const yy = 2 + i * rowH + rowH / 2;
    s += `<g data-ref="${esc(r.ref || '')}"><rect x="0" y="${yy - rowH / 2}" width="${W}" height="${rowH}" style="fill:${r.hl ? 'var(--surface-2)' : 'transparent'}"/>`;
    s += `<text class="lab" x="${labW - 8}" y="${yy + 4}" text-anchor="end" style="${r.hl ? 'fill:var(--gold-2);font-weight:600' : ''}">${esc(r.label)}</text>`;
    s += `<line x1="${labW}" x2="${W - padR}" y1="${yy}" y2="${yy}" style="stroke:rgba(148,188,226,.12);stroke-width:1"/>`;
    s += '</g>';
    r.dots.forEach(d => {
      const rr = d.r || 3;
      s += `<circle data-ref="${esc(d.ref || '')}" cx="${x(d.x).toFixed(1)}" cy="${yy}" r="${rr}" style="fill:${d.hollow ? 'var(--surface)' : r.color};stroke:${r.color};stroke-width:${d.hollow ? 1.5 : 0.8};opacity:${d.dim ? 0.3 : 1}"><title>${esc(d.title || '')}</title></circle>`;
    });
  });
  s += '</svg>';
  return s;
}

/* company path: pillar rows × year, dots connected in time order */
function svgPath(o) {
  const W = CW, labW = 92, rowH = 21, x0 = o.x0 || 1970, x1 = 2030, padR = 12, H = o.rows.length * rowH + 24;
  const x = yr => labW + (W - labW - padR) * (clamp(yr, x0, x1) - x0) / (x1 - x0);
  const rowY = id => { const i = o.rows.findIndex(r => r.id === id); return 4 + i * rowH + rowH / 2; };
  let s = `<svg class="ch" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.title || '')}">`;
  [1970, 1990, 2010, 2026].forEach(t => { if (t >= x0) s += `<line class="grid" x1="${x(t)}" x2="${x(t)}" y1="2" y2="${H - 18}" ${t === 2026 ? 'style="stroke:var(--ink-3);stroke-dasharray:3 3"' : ''}/><text x="${x(t)}" y="${H - 5}" text-anchor="middle">${t}</text>`; });
  o.rows.forEach(r => { const yy = rowY(r.id); s += `<text class="lab" x="${labW - 8}" y="${yy + 4}" text-anchor="end" style="fill:${r.color}">${esc(r.label)}</text><line x1="${labW}" x2="${W - padR}" y1="${yy}" y2="${yy}" style="stroke:rgba(148,188,226,.12)"/>`; });
  const pts = o.pts.filter(p => p.solid);
  if (pts.length > 1) s += `<polyline points="${pts.map(p => x(p.year).toFixed(1) + ',' + rowY(p.row)).join(' ')}" style="fill:none;stroke:var(--gold);stroke-width:1.6;opacity:.9"/>`;
  o.pts.forEach(p => {
    const cx = x(p.year), cy = rowY(p.row);
    const c = o.rows.find(r => r.id === p.row).color;
    s += `<g data-ref="${esc(p.ref || '')}"><circle cx="${cx.toFixed(1)}" cy="${cy}" r="${p.r || 4.5}" style="fill:${p.hollow ? 'var(--surface)' : 'var(--gold-2)'};stroke:${p.hollow ? 'var(--ink-2)' : c};stroke-width:${p.hollow ? 1.3 : 2};${p.hollow ? 'stroke-dasharray:2 2;' : ''}${p.hl ? '' : ''}"/>`;
    if (p.count) s += `<text x="${cx + 7}" y="${cy + 3.5}" style="fill:var(--ink-2)">×${p.count}</text>`;
    s += `<title>${esc(p.title || '')}</title></g>`;
  });
  s += '</svg>';
  return s;
}
