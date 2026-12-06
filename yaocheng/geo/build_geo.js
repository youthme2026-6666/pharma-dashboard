// Build a compact "three-continent" world map for the policy mode.
// Compressed equirectangular: oceans squeezed so North America, Europe and East Asia sit side by side.
const fs = require('fs');
const topo = require('topojson-client');
const land = JSON.parse(fs.readFileSync(__dirname + '/node_modules/world-atlas/land-50m.json'));
const countries = JSON.parse(fs.readFileSync(__dirname + '/node_modules/world-atlas/countries-110m.json'));
const landGeo = topo.feature(land, land.objects.land);
const cGeo = topo.feature(countries, countries.objects.countries);

// lon breakpoints -> x (units); lat -> z
const LB = [[-128, -205], [-62, -62], [-10, -22], [32, 62], [100, 92], [146, 190]];
function px(lon) {
  if (lon <= LB[0][0]) return LB[0][1] + (lon - LB[0][0]) * 2;
  for (let i = 0; i < LB.length - 1; i++) {
    const [a, xa] = LB[i], [b, xb] = LB[i + 1];
    if (lon <= b) return xa + (lon - a) / (b - a) * (xb - xa);
  }
  const [a, xa] = LB[LB.length - 1]; return xa + (lon - a) * 2;
}
const LAT0 = 40, KZ = 2.3;
const pz = lat => -(lat - LAT0) * KZ;
const BB = { lon0: -128, lon1: 146, lat0: 17, lat1: 64 };

function pip(pt, ring) { // ray casting, ring = [[lon,lat],...]
  let inside = false; const [x, y] = pt;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i], [xj, yj] = ring[j];
    if (((yi > y) !== (yj > y)) && (x < (xj - xi) * (y - yi) / (yj - yi) + xi)) inside = !inside;
  }
  return inside;
}
function inPoly(pt, geom) {
  const polys = geom.type === 'Polygon' ? [geom.coordinates] : geom.type === 'MultiPolygon' ? geom.coordinates : [];
  for (const p of polys) { if (pip(pt, p[0])) { let hole = false; for (let k = 1; k < p.length; k++) if (pip(pt, p[k])) { hole = true; break; } if (!hole) return true; } }
  return false;
}
// jurisdiction codes by ISO numeric id
const EU = ['040','056','100','191','196','203','208','233','246','250','276','300','348','372','380','428','440','442','470','528','616','620','642','703','705','724','752'];
function jur(id) {
  if (id === '840') return 'us'; if (id === '124') return 'ca'; if (id === '484') return 'mx';
  if (id === '156' || id === '158' || id === '344') return 'cn';
  if (id === '392') return 'jp'; if (id === '410') return 'kr'; if (id === '826') return 'uk'; if (id === '756') return 'ch';
  if (EU.includes(id)) return 'eu';
  return 'xx';
}
const cfeat = cGeo.features.map(f => ({ j: jur(String(f.id).padStart(3, '0')), g: f.geometry, bb: bbox(f.geometry) }));
function bbox(g) {
  let a = 1e9, b = -1e9, c = 1e9, d = -1e9;
  const polys = g.type === 'Polygon' ? [g.coordinates] : g.type === 'MultiPolygon' ? g.coordinates : [];
  polys.forEach(p => p[0].forEach(([x, y]) => { a = Math.min(a, x); b = Math.max(b, x); c = Math.min(c, y); d = Math.max(d, y); }));
  return [a, b, c, d];
}
function jurAt(lon, lat) {
  for (const f of cfeat) { const [a, b, c, d] = f.bb; if (lon < a || lon > b || lat < c || lat > d) continue; if (inPoly([lon, lat], f.g)) return f.j; }
  return 'xx';
}
const landGeoms = landGeo.features ? landGeo.features.map(f => f.geometry) : [landGeo.geometry];
function keep(lon, lat) { return !((lon > -20 && lon < 100 && lat < 30) || (lon >= 38 && lon <= 96 && lat < 43)); }
function onLand(lon, lat) { for (const g of landGeoms) if (inPoly([lon, lat], g)) return true; return false; }

// dots: denser where x-scale is large
const dots = [];
const J = { us: 1, ca: 2, mx: 3, eu: 4, uk: 5, ch: 6, cn: 7, jp: 8, kr: 9, xx: 0 };
for (let lat = BB.lat0; lat <= BB.lat1; lat += 1.05) {
  for (let lon = BB.lon0; lon <= BB.lon1; lon += 0.5) {
    // keep roughly uniform spacing in projected x (~1.7 units)
    const x = px(lon);
    const key = Math.round(x / 1.75);
    if (dots.length && dots._last === key + ':' + lat) continue;
    dots._last = key + ':' + lat;
    if (!onLand(lon, lat)) continue;
    const jj = jurAt(lon, lat);
    if (jj === 'xx' && !keep(lon, lat)) continue;
    dots.push([+x.toFixed(1), +pz(lat).toFixed(1), J[jj] || 0]);
  }
}
// coastlines (simplified), clipped to bbox
function simplify(pts, eps) {
  if (pts.length < 3) return pts;
  let dmax = 0, idx = 0; const [ax, ay] = pts[0], [bx, by] = pts[pts.length - 1];
  const L = Math.hypot(bx - ax, by - ay) || 1e-9;
  for (let i = 1; i < pts.length - 1; i++) { const [x, y] = pts[i]; const d = Math.abs((by - ay) * x - (bx - ax) * y + bx * ay - by * ax) / L; if (d > dmax) { dmax = d; idx = i; } }
  if (dmax > eps) { const l = simplify(pts.slice(0, idx + 1), eps), r = simplify(pts.slice(idx), eps); return l.slice(0, -1).concat(r); }
  return [pts[0], pts[pts.length - 1]];
}
const segs = [];
landGeoms.forEach(g => {
  const polys = g.type === 'Polygon' ? [g.coordinates] : g.coordinates;
  polys.forEach(p => p.forEach(ring => {
    let run = [];
    const flush = () => { if (run.length > 1) { const s = simplify(run, 0.55); for (let i = 0; i < s.length - 1; i++) segs.push(+s[i][0].toFixed(1), +s[i][1].toFixed(1), +s[i + 1][0].toFixed(1), +s[i + 1][1].toFixed(1)); } run = []; };
    ring.forEach(([lon, lat]) => {
      if (lon < BB.lon0 - 2 || lon > BB.lon1 + 2 || lat < BB.lat0 - 2 || lat > BB.lat1 + 2 || (!keep(lon, lat) && jurAt(lon, lat) === 'xx')) { flush(); return; }
      run.push([px(lon), pz(lat)]);
    });
    flush();
  }));
});
const out = { LB, LAT0, KZ, J, dots, coast: segs };
fs.writeFileSync(__dirname + '/geo.json', JSON.stringify(out));
console.log('dots', dots.length, 'coast segs', segs.length / 4, 'bytes', JSON.stringify(out).length);
