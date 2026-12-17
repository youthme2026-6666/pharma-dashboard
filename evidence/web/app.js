/* 临床证据页：数据在 #ev-data（evidence/build.py 写入），脚本只往 data-draw 元素里写内容。 */
(function () {
  "use strict";
  var DATA = JSON.parse(document.getElementById("ev-data").textContent);
  var DS = DATA.d, BY = {};
  DS.forEach(function (d) { BY[d.id] = d; });
  function draw(k) { return document.querySelector('[data-draw="' + k + '"]'); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function fx(v) { if (v == null || isNaN(v)) return "—"; var r = Math.round(v * 100) / 100; return Number.isInteger(r * 10) ? r.toFixed(1) : String(r); }
  function f2(v) { return v == null ? "—" : (Math.round(v * 100) / 100).toFixed(2); }
  function f1(v) { return v == null ? "—" : v.toFixed(1); }
  function nfmt(n) { return n == null ? "" : Number(n).toLocaleString("en-US"); }
  function ym(t) { var y = Math.floor(t), m = Math.min(12, Math.floor((t - y) * 12 + 1e-6) + 1); return y + " 年 " + m + " 月"; }
  function seg(id, items, cur) {
    return '<div class="ev-seg" data-seg="' + id + '">' + items.map(function (it) {
      return '<button type="button" data-v="' + esc(it[0]) + '" aria-pressed="' + (it[0] === cur) + '">' + esc(it[1]) + "</button>"; }).join("") + "</div>";
  }
  function srcs(d, keys) {
    return '<div class="ev-srcs">' + (keys || []).filter(function (k) { return d.src[k]; }).map(function (k) {
      var s = d.src[k]; return '<a href="' + esc(s[1]) + '" target="_blank" rel="noopener"><em>' + s[2] + "</em>" + esc(s[0]) + "</a>"; }).join("") + "</div>";
  }
  var GN = { ok: ["能比", "●●●"], disc: ["打折比", "●●○"], dir: ["只看方向", "●○○"] };
  function gchip(g) { return '<i class="ev-g ' + (g === "dir" ? "ev-gdir" : "") + '"><s>' + GN[g][1] + "</s>" + GN[g][0] + "</i>"; }
  function grade(rs) { return rs.some(function (x) { return x[0] === "no"; }) ? "dir" : rs.some(function (x) { return x[0] === "warn"; }) ? "disc" : "ok"; }
  function rulesHtml(rs) {
    return '<ul class="ev-rules">' + rs.map(function (x) { return '<li class="ev-' + x[0] + '"><i>' + (x[0] === "ok" ? "✓" : x[0] === "warn" ? "△" : "✗") + "</i><span>" + esc(x[1]) + "</span></li>"; }).join("") + "</ul>";
  }
  /* ---------- 提示框 ---------- */
  var tip = draw("tip");
  function showTip(h, x, y) {
    tip.innerHTML = h; tip.hidden = false;
    var r = tip.getBoundingClientRect(), L = x + 14, T = y + 14;
    if (L + r.width > innerWidth - 8) L = x - r.width - 14;
    if (T + r.height > innerHeight - 8) T = y - r.height - 14;
    tip.style.left = Math.max(8, L) + "px"; tip.style.top = Math.max(8, T) + "px";
  }
  function hideTip() { tip.hidden = true; }

  /* ---------- 状态与地址 ---------- */
  var st = { d: DS[0].id, cell: {}, ep: {}, sel: null, ref: {}, sort: "n", q: "", b: {} };
  function readHash() {
    var p = new URLSearchParams(location.hash.slice(1));
    if (p.get("d") && BY[p.get("d")]) st.d = p.get("d");
    var d = BY[st.d];
    if (p.get("c") && d.cells && d.cells.some(function (c) { return c.k === p.get("c"); })) st.cell[st.d] = p.get("c");
    st.sel = p.get("s") || null;
  }
  function writeHash() {
    var p = new URLSearchParams(); p.set("d", st.d);
    if (BY[st.d].view === "wall") p.set("c", curCell(BY[st.d]).k);
    if (st.sel) p.set("s", st.sel);
    history.replaceState(null, "", "#" + p.toString());
  }

  /* ---------- 疾病选择 ---------- */
  function renderDis() {
    var h = "";
    DATA.groups.forEach(function (g) {
      var ds = DS.filter(function (d) { return d.group === g[0]; });
      if (!ds.length) return;
      h += '<div class="ev-dg"><span>' + esc(g[1]) + "</span>" + ds.map(function (d) {
        var n = d.view === "wall" ? (d.trials || []).length + (d.clues || []).length : (d.rows || []).length + (d.h2h || []).length;
        return '<button type="button" class="ev-chip" data-d="' + d.id + '" aria-pressed="' + (d.id === st.d) + '">' + esc(d.n) + "<small>" + n + "</small></button>"; }).join("") + "</div>";
    });
    var el = draw("dis"); el.innerHTML = h;
    el.querySelectorAll("[data-d]").forEach(function (b) { b.onclick = function () { st.d = b.dataset.d; st.sel = null; renderAll(); }; });
  }

  /* ================================================================
     证据墙（wall）
     ================================================================ */
  function curCell(d) {
    var k = st.cell[d.id];
    var c = (d.cells || []).filter(function (x) { return x.k === k; })[0];
    return c || d.cells[0];
  }
  function cellsOf(t) { return t.cells || (t.cell ? [t.cell] : []); }
  function trialsIn(d, k) { return (d.trials || []).filter(function (t) { return cellsOf(t).indexOf(k) >= 0; }); }
  function pendIn(d, k) { return (d.pend || []).filter(function (t) { return cellsOf(t).indexOf(k) >= 0; }); }
  function readCells(t, r) { return r.cells || t.cells; }
  function cluesIn(d, k) {
    var out = [];
    (d.clues || []).forEach(function (t) {
      var rs = (t.reads || []).filter(function (r) { return readCells(t, r).indexOf(k) >= 0; }).sort(function (a, b) { return a.t - b.t; });
      if (rs.length) out.push({ t: t, r: rs[rs.length - 1], hist: rs.slice(0, -1) });
    });
    return out;
  }
  function epsIn(d, k) {
    var have = {};
    trialsIn(d, k).forEach(function (t) { Object.keys(t.ep || {}).forEach(function (e) { if (d.eps[e]) have[e] = 1; }); });
    return Object.keys(d.eps).filter(function (e) { return have[e]; });
  }
  function curEp(d, c) {
    var eps = epsIn(d, c.k), key = d.id + "/" + c.k;
    var e = st.ep[key] || c.ep;
    return eps.indexOf(e) >= 0 ? e : eps[0];
  }
  function rxn(d, k) { return (d.rx && d.rx[k]) || k; }
  var ALIAS = function (d, k) { var s = (d.same || []).filter(function (x) { return x[0] === k; })[0]; return s ? s[1] : k; };
  function aliasNote(d, k) { var s = (d.same || []).filter(function (x) { return x[0] === k; })[0]; return s ? s[2] : null; }
  function seOf(e) { return e && e.lo != null && e.hi != null && e.lo > 0 ? (Math.log(e.hi) - Math.log(e.lo)) / (2 * 1.96) : null; }
  function defaultRef(d, c, ep) {
    var ts = trialsIn(d, c.k).filter(function (t) { return t.ep[ep] && t.ep[ep].hr != null; });
    if (c.ref && ts.some(function (t) { return t.id === c.ref; })) return c.ref;
    ts.sort(function (a, b) { return (b.np || 0) - (a.np || 0); });
    return ts.length ? ts[0].id : null;
  }
  function refOf(d, c, ep) {
    var key = d.id + "/" + c.k + "/" + ep, r = st.ref[key];
    var ok = r && trialsIn(d, c.k).some(function (t) { return t.id === r && t.ep[ep] && t.ep[ep].hr != null; });
    return ok ? r : defaultRef(d, c, ep);
  }
  /* 锚定间接比较：在这一格、这个终点的“方案图”上找 T.a 到 R.a 的最短路径。
     每条边是一项试验：a 对 c 的 log HR。沿边从 c 走到 a 记 +logHR，从 a 走到 c 记 −logHR。 */
  function indirect(d, c, ep, T, R) {
    var edges = trialsIn(d, c.k).filter(function (t) { return t.ep[ep] && t.ep[ep].hr != null; }).map(function (t) {
      return { t: t, a: ALIAS(d, t.a), c: ALIAS(d, t.c), l: Math.log(t.ep[ep].hr), se: seOf(t.ep[ep]) }; });
    var start = ALIAS(d, T.a), goal = ALIAS(d, R.a);
    if (start === goal) return { same: 1 };
    var prio = function (e) { return e.t.id === T.id ? 0 : e.t.id === R.id ? 1 : 2; };
    var prev = {}, seen = {}, q = [start]; seen[start] = 1;
    while (q.length) {
      var u = q.shift(); if (u === goal) break;
      var cand = edges.filter(function (e) { return e.a === u || e.c === u; }).sort(function (x, y) { return prio(x) - prio(y) || (y.t.np || 0) - (x.t.np || 0); });
      cand.forEach(function (e) { var v = e.a === u ? e.c : e.a; if (!seen[v]) { seen[v] = 1; prev[v] = { u: u, e: e }; q.push(v); } });
    }
    if (!seen[goal]) return null;
    var path = [], node = goal;
    while (node !== start) { path.unshift({ from: prev[node].u, to: node, e: prev[node].e }); node = prev[node].u; }
    /* 要的是 log(T.a / R.a)：从 R.a 走到 T.a，与上面方向相反，所以逐段取反 */
    var sum = 0, v = 0, ciok = true;
    path.forEach(function (p) { var sgn = (p.from === p.e.c && p.to === p.e.a) ? 1 : -1; sum += -sgn * p.e.l; if (p.e.se == null) ciok = false; else v += p.e.se * p.e.se; });
    var hr = Math.exp(sum);
    return { k: path.length, hr: hr, lo: ciok ? Math.exp(sum - 1.96 * Math.sqrt(v)) : null, hi: ciok ? Math.exp(sum + 1.96 * Math.sqrt(v)) : null,
      path: path, via: path.slice(0, -1).map(function (p) { return p.to; }), trials: path.map(function (p) { return p.e.t; }) };
  }
  function popsOf(t) { return (t.pop || []).filter(function (x) { return x !== "中国"; }); }
  function rulesInd(d, c, ep, T, R, ind) {
    var out = [];
    if (!ind) return [["no", "没有共同对照：这一格里找不到能把两者连起来的随机试验"]];
    if (ind.same) out.push(["ok", "同一种方案（" + rxn(d, T.a) + "）的另一项试验"]);
    else if (ind.k === 1) {
      out.push(["ok", "同一试验内直接比较（" + ind.trials[0].n + "）：比的是 " + rxn(d, T.a) + " 对 " + rxn(d, R.a)]);
      if (seOf(ind.trials[0].ep[ep]) == null) out.push(["warn", "这项试验没有录到置信区间，只给点估计"]);
      return out;
    }
    else if (ind.k === 2) out.push(["ok", "共同对照：" + rxn(d, ind.via[0])]);
    else if (ind.k === 3) out.push(["warn", "两步锚定：经过 " + ind.via.map(function (x) { return rxn(d, x); }).join(" 和 ")]);
    else out.push(["no", "要经过 " + (ind.k - 1) + " 个中间方案，链太长"]);
    var al = [T.a, T.c, R.a, R.c].map(function (x) { return aliasNote(d, x); }).filter(Boolean);
    if (al.length) out.push(["warn", al[0]]);
    if (ind.trials && ind.trials.some(function (t) { return seOf(t.ep[ep]) == null; })) out.push(["warn", "有一段没有置信区间，只给点估计"]);
    var pa = popsOf(T), pb = popsOf(R);
    var diff = pa.filter(function (x) { return pb.indexOf(x) < 0; }).concat(pb.filter(function (x) { return pa.indexOf(x) < 0; }));
    if (diff.length) out.push(["warn", "人群不同：" + T.n + "（" + (pa.join("、") || "不限") + "）对 " + R.n + "（" + (pb.join("、") || "不限") + "）"]);
    else out.push(["ok", "入组人群的标注相同" + (pa.length ? "（" + pa.join("、") + "）" : "")]);
    var asia = function (t) { return /中国|亚洲/.test((t.region || "") + (t.pop || []).join("")); };
    if (asia(T) !== asia(R)) out.push(["warn", "一项只在中国或以亚洲为主，另一项是全球"]);
    if (!ind.same && ind.k === 2) {
      var cT = T.ep[ep] && T.ep[ep].c, cR = R.ep[ep] && R.ep[ep].c;
      if (cT && cR && Math.abs(cT - cR) / Math.min(cT, cR) > 0.25) out.push(["warn", "同一对照，成绩差 " + f1(Math.abs(cT - cR)) + " 个月（" + T.n + " " + fx(cT) + "，" + R.n + " " + fx(cR) + "）：人群或年代不同"]);
    }
    if (T.epdef && R.epdef && T.epdef !== R.epdef) out.push(["warn", "主要终点定义不同：" + T.epdef + " / " + R.epdef]);
    if (ep === "os" && [T, R].some(function (t) { return (t.flags || []).some(function (f) { return /交叉/.test(f); }); })) out.push(["warn", "有交叉用药，OS 差别会被稀释"]);
    if (T.year && R.year && Math.abs(T.year - R.year) >= 8) out.push(["warn", "两项试验相隔 " + Math.abs(T.year - R.year) + " 年，背景治疗不同"]);
    return out;
  }

  var HRMIN = 0.12, HRMAX = 2.0;
  function hx(v) { var x = (Math.log(v) - Math.log(HRMIN)) / (Math.log(HRMAX) - Math.log(HRMIN)) * 100; return Math.max(0, Math.min(100, x)); }
  function match(t) { if (!st.q) return true; return [t.n, t.s, t.drug, t.co, t.id, t.a, t.c].join(" ").toLowerCase().indexOf(st.q.toLowerCase()) >= 0; }

  function renderWallRail(d) {
    var c0 = curCell(d), h = '<h4 class="ev-small" style="margin:0">人群格子</h4>';
    d.cells.forEach(function (c) {
      if (c.inset) { h += '<button type="button" class="ev-cell ev-inset" data-c="' + c.k + '" aria-current="' + (c.k === c0.k) + '"><b>' + esc(c.n) + '</b><small>新人群 · 人数未录</small><div class="ev-cnt"><span class="ev-o">没有为这群人设计的试验</span></div></button>'; return; }
      var tr = trialsIn(d, c.k), pe = pendIn(d, c.k), cl = cluesIn(d, c.k);
      var orph = cl.filter(function (x) { return !(d.feeds || {})[x.t.id]; }).length;
      var pp = c.p && d.share ? Math.round(c.p * d.share.v) : null;
      h += '<button type="button" class="ev-cell" data-c="' + c.k + '" aria-current="' + (c.k === c0.k) + '"><b>' + esc(c.n) + "</b>" +
        (pp ? "<small>美国一年约 " + nfmt(pp) + " 人（估算）</small>" : "") +
        (c.water ? "<small>" + (c.water.clue ? "参照（线索级）" : "水位") + " 缓解率 " + fx(c.water.orr) + "%" + (c.water.os ? " · OS " + fx(c.water.os) + " 月" : "") + "</small>" : "") +
        '<div class="ev-cnt"><span class="ev-a">随机 ' + tr.length + "</span>" + (pe.length ? '<span class="ev-a">III 期在跑 ' + pe.length + "</span>" : "") +
        (cl.length ? '<span class="ev-b">线索 ' + cl.length + "</span>" : "") + (orph ? '<span class="ev-o">孤立 ' + orph + "</span>" : "") + "</div></button>";
    });
    h += '<div class="ev-card ev-legend"><div><span class="ev-sw" style="background:var(--cds-chart-categorical-1)"></span>随机对照：HR 与 95% 区间（方块大小 ∝ 例数）</div>' +
      (d.clues && d.clues.length ? '<div><span class="ev-sw ev-d"></span>单臂线索：缓解率</div><div><span class="ev-sw" style="background:color-mix(in srgb,var(--color-fg) 12%,transparent)"></span>漏斗：真实缓解率若等于水位，这个例数下 95% 会落在这里</div>' : "") +
      '<div><span class="ev-sw ev-g"></span>参照 / 水位</div></div>';
    if (d.pnote) h += '<div class="ev-card ev-small">' + esc(d.pnote) + " " + (d.psrc || []).filter(function (k) { return d.src[k]; }).map(function (k) { return '<a href="' + esc(d.src[k][1]) + '" target="_blank" rel="noopener">' + esc(d.src[k][0].split(/[：·]/)[0]) + "</a>"; }).join(" · ") + "</div>";
    if (d.import) h += '<div class="ev-card ev-small">试验读自疾病金字塔（只读）：改数据请用金字塔自己的工具。<a href="../pyramid/">打开金字塔</a></div>';
    var el = draw("rail"); el.innerHTML = h;
    el.querySelectorAll("[data-c]").forEach(function (b) { b.onclick = function () { st.cell[d.id] = b.dataset.c; st.sel = null; renderAll(); }; });
  }

  function renderWallCenter(d) {
    var c = curCell(d), el = draw("center"), h = "";
    if (c.inset) {
      el.innerHTML = '<section class="ev-card"><h2>' + esc(d.n) + " · " + esc(c.n) + '</h2><p class="ev-note">' + esc(c.note) + '</p></section><section class="ev-card"><h3>为什么单独画空格</h3><p class="ev-note">新标准出现，就会长出新的格子；空格本身就是竞争信息：谁先在这里登记试验，谁就占住下一个水位。</p></section>';
      return;
    }
    var ep = curEp(d, c), eps = epsIn(d, c.k);
    var pp = c.p && d.share ? Math.round(c.p * d.share.v) : null;
    h += '<section class="ev-card"><div class="ev-sech"><h2>' + esc(c.n) + '</h2><span class="ev-sub">' + esc(d.n) + (pp ? " · 美国一年约 " + nfmt(pp) + " 人（估算）" : "") + " · 证据截至 " + esc(d.asof) + "</span></div>";
    if (c.note) h += '<p class="ev-note">' + esc(c.note) + "</p>";
    var W = c.water;
    if (W && W.clue) h += '<div class="ev-water ev-none"><div class="ev-by"><b>没有随机证据确立的标准。</b>这一格用 ' + esc(W.by) + " 的缓解率 " + fx(W.orr) + "% 作参照（虚线），它本身也是线索，所以下面的比较最多“打折比”。</div></div>";
    else if (W) h += '<div class="ev-water"><div class="ev-wl">水位<b>' + esc(W.by.split("（")[0]) + '</b></div><div class="ev-m"><small>缓解率</small><b>' + fx(W.orr) + "%</b> <s>← " + fx(W.prev.orr) + '</s></div><div class="ev-m"><small>中位 PFS</small><b>' + fx(W.pfs) + "</b> <s>月 ← " + fx(W.prev.pfs) + '</s></div><div class="ev-m"><small>中位 OS</small><b>' + fx(W.os) + "</b> <s>月 ← " + fx(W.prev.os) + '</s></div><div class="ev-by">' + esc(W.by) + " · " + esc(W.when) + "；箭头后是上一代（" + esc(W.prev.by) + "）</div></div>";
    else if (ep) {
      var cs = trialsIn(d, c.k).filter(function (t) { return t.ep[ep] && t.ep[ep].c != null; });
      if (cs.length) h += '<div class="ev-ctrl"><span>对照组' + esc(d.eps[ep]) + "：</span>" + cs.map(function (t) { return "<span>" + esc(t.n) + " <b>" + fx(t.ep[ep].c) + "</b></span>"; }).join("") + "</div>";
    }
    h += "</section>";

    /* 森林图 */
    var ts = trialsIn(d, c.k).filter(match);
    if (trialsIn(d, c.k).length) {
      var refId = ep ? refOf(d, c, ep) : null, R = (d.trials || []).filter(function (t) { return t.id === refId; })[0];
      h += '<section class="ev-card"><div class="ev-sech"><h3>随机对照 <span class="ev-en">Randomized</span></h3><span class="ev-sub">每行是一项试验对它自己的对照；右列是对参照的锚定间接比较</span><div class="ev-rt">' +
        (eps.length > 1 ? "终点 " + seg("ep", eps.map(function (e) { return [e, d.eps[e]]; }), ep) : esc(d.eps[ep] || "")) +
        (R ? ' <span class="ev-refchip">参照：' + esc(R.n) + "</span>" : "") + "</div></div>";
      h += '<div class="ev-fax"><div></div><div class="ev-tk">' + [0.2, 0.33, 0.5, 0.75, 1, 1.5].map(function (v) { return '<span class="' + (v === 0.33 || v === 0.75 ? "ev-minor" : "") + '" style="left:' + hx(v) + '%">' + v + "</span>"; }).join("") +
        '</div><div style="text-align:right">中位 试验组 对 对照</div><div style="text-align:right;padding-right:6px">对参照（HR&lt;1 更好）</div></div>';
      var groups = {};
      ts.forEach(function (t) { var g = ALIAS(d, t.c); (groups[g] = groups[g] || []).push(t); });
      Object.keys(groups).sort(function (a, b) { return groups[b].length - groups[a].length; }).forEach(function (g) {
        h += '<div class="ev-grp">对照：' + esc(rxn(d, g)) + " · " + groups[g].length + "</div>";
        groups[g].sort(function (a, b) { var x = a.ep[ep] && a.ep[ep].hr, y = b.ep[ep] && b.ep[ep].hr; return (x == null) - (y == null) || (x || 9) - (y || 9); }).forEach(function (t) {
          h += forestRow(d, c, ep, t, R);
        });
      });
      var noEp = ts.filter(function (t) { return !t.ep[ep]; });
      if (noEp.length) h += '<div class="ev-miss"><h4>这个终点没有录到 · ' + noEp.length + "</h4><ul>" + noEp.map(function (t) { return '<li data-id="' + t.id + '"><b>' + esc(t.n) + "</b> 有 " + Object.keys(t.ep).map(function (e) { return d.eps[e] || e; }).join("、") + "</li>"; }).join("") + "</ul></div>";
      h += "</section>";
    }
    /* 在跑的 III 期 */
    var pe = pendIn(d, c.k).filter(match);
    if (pe.length) {
      h += '<section class="ev-card"><div class="ev-sech"><h3>III 期在跑 · ' + pe.length + '</h3><span class="ev-sub">写明对照是谁：对照不是水位方案的，读出后仍是间接比较</span></div><div class="ev-pend">';
      pe.forEach(function (t) {
        var fb = Object.keys(d.feeds || {}).filter(function (k) { return d.feeds[k][0] === t.id; });
        h += '<div class="ev-pc' + (st.sel === t.id ? " ev-sel" : "") + '" data-id="' + t.id + '" tabindex="0"><b>' + esc(t.n) + "</b><small>" + esc(t.drug) + " · " + esc(t.co) + " · " + esc(t.region) + (t.start ? " · " + (t.st === "plan" ? "宣布 " : "开始 ") + ym(t.start) : "") + "</small><p>" + esc(answerOf(t, W)) + "</p><p>" +
          (fb.length ? "喂进来的线索：" + fb.map(function (k) { var x = (d.clues || []).filter(function (y) { return y.id === k; })[0]; return esc(x ? x.s : k) + (d.feeds[k][1] ? "（跨线）" : ""); }).join("、") : "没有录到对应的早期线索") + "</p></div>";
      });
      h += "</div></section>";
    }
    /* 线索 */
    var cl = cluesIn(d, c.k).filter(function (x) { return match(x.t) && x.r.ep && x.r.ep.orr; });
    if (cl.length && W) {
      var wd = W.clue ? "参照" : "水位";
      var sorted = cl.slice().sort(st.sort === "n" ? function (a, b) { return (b.r.n || 0) - (a.r.n || 0); } : st.sort === "v" ? function (a, b) { return b.r.ep.orr.v - a.r.ep.orr.v; } : function (a, b) { return b.r.t - a.r.t; });
      h += '<section class="ev-card"><div class="ev-sech"><h3>线索 · 单臂缓解率 <span class="ev-en">Early signals</span></h3><span class="ev-sub">同一把尺；灰带是“真实缓解率若等于' + wd + '，这个例数下的 95% 范围”</span><div class="ev-rt">排序 ' +
        seg("sort", [["n", "例数"], ["v", "缓解率"], ["t", "时间"]], st.sort) + "</div></div>";
      h += '<div class="ev-cax"><div></div><div class="ev-tk">' + [0, 25, 50, 75, 100].map(function (v) { return '<span style="left:' + v + '%">' + v + "</span>"; }).join("") + '</div><div style="text-align:right;padding-right:6px">对' + wd + "</div></div>";
      sorted.forEach(function (x) { h += clueRow(d, c, x); });
      h += '<div class="ev-cap"><span>' + capOf(W, sorted) + "</span></div></section>";
      h += '<section class="ev-card"><div class="ev-sech"><h3>漏斗图 · 缓解率 × 例数</h3><span class="ev-sub">横轴按对数；两条弧线之间是“和' + wd + '分不开”的范围</span></div><div class="ev-fun" data-fun="1"></div></section>';
      h += '<section class="ev-card"><div class="ev-sech"><h3>这些线索喂给谁</h3><span class="ev-sub">线索要等对应的随机试验读出，才可能改写水位</span></div><div class="ev-feeds">' + cl.map(function (x) {
        var f = (d.feeds || {})[x.t.id], p = f && ((d.pend || []).concat(d.trials || [])).filter(function (y) { return y.id === f[0]; })[0];
        return "<div><b>" + esc(x.t.s) + "</b> → " + (p ? '<span class="ev-jump" data-id="' + p.id + '">' + esc(p.s || p.n) + "</span>（" + ((d.trials || []).indexOf(p) >= 0 ? "已读出" : "在跑") + (f[1] ? "；跨线" : "") + "）" : "孤立：没有录到对应的 III 期") + "</div>"; }).join("") + '</div><div class="ev-cap">对应关系按药物和治疗线人工判断。</div></section>';
    }
    el.innerHTML = h;
    bindWallCenter(d, c, ep, sorted || []);
  }
  function forestRow(d, c, ep, t, R) {
    var e = t.ep[ep], isRef = R && t.id === R.id, h = "";
    var sz = t.np ? Math.max(7, Math.min(16, Math.sqrt(t.np) / 2.2)) : 8;
    h += '<div class="ev-frow' + (st.sel === t.id ? " ev-sel" : "") + (isRef ? " ev-isref" : "") + '" data-id="' + t.id + '" tabindex="0">';
    h += '<div class="ev-lab"><b>' + esc(t.n) + popsOf(t).slice(0, 2).map(function (p) { return '<span class="ev-tg">' + esc(p) + "</span>"; }).join("") + ((t.pop || []).indexOf("中国") >= 0 ? '<span class="ev-tg">中国</span>' : "") + "</b><small>" + esc(rxn(d, t.a)) + " 对 " + esc(rxn(d, t.c)) + (t.np ? " · " + nfmt(t.np) + " 例" : "") + (t.year ? " · " + t.year : "") + "</small></div>";
    h += '<div class="ev-trk">' + [0.25, 0.5, 0.75].map(function (v) { return '<span class="ev-grid1" style="left:' + hx(v) + '%"></span>'; }).join("") + '<span class="ev-one" style="left:' + hx(1) + '%"></span>';
    if (e && e.hr != null) {
      if (e.lo != null && e.hi != null) h += '<span class="ev-ci" style="left:' + hx(e.lo) + "%;width:" + (hx(e.hi) - hx(e.lo)) + '%"></span>';
      h += '<span class="ev-pt" style="left:' + hx(e.hr) + "%;width:" + sz + "px;height:" + sz + 'px"></span>';
      h += '<span class="ev-hrl" style="left:calc(' + hx(e.hi != null ? e.hi : e.hr) + '% + 8px)">' + f2(e.hr) + (e.lo != null ? "（" + f2(e.lo) + "–" + f2(e.hi) + "）" : "") + "</span>";
    } else h += '<span class="ev-na">' + (e ? "HR 未录，只有中位数" : "这个终点没有录到") + "</span>";
    h += "</div>";
    h += '<div class="ev-med">' + (e && e.v != null ? "<b>" + fx(e.v) + "</b> 对 " + fx(e.c) + "<br>" + (e.c != null ? "+" + f1(e.v - e.c) + " 月" : "") : e && e.c != null ? "— 对 " + fx(e.c) + "<br>试验组未达到" : "—") + "</div>";
    var vs = "";
    if (isRef) vs = '<span class="ev-refchip">参照</span>';
    else if (!R) vs = '<i class="ev-g ev-gdir">这一格缺 HR，不比</i>';
    else if (!e || e.hr == null) vs = '<i class="ev-g ev-gdir">缺 HR，不比</i>';
    else {
      var ind = indirect(d, c, ep, t, R), rs = rulesInd(d, c, ep, t, R, ind), g = grade(rs);
      if (ind && ind.same) vs = '<b class="ev-dim">同一方案</b><small>' + esc(R.n) + "</small>";
      else if (!ind || g === "dir") vs = '<b class="ev-dir">' + (ind ? (ind.hr < 1 ? "↓ 风险更低" : "↑ 风险更高") : "没有共同对照") + "</b>" + gchip("dir");
      else vs = '<b class="' + (g === "disc" ? "ev-dim" : "") + '">HR ' + f2(ind.hr) + "</b><small>" + (ind.lo != null ? f2(ind.lo) + "–" + f2(ind.hi) : "区间未录") + " · " + (ind.k === 1 ? "直接" : ind.k === 2 ? "一步锚定" : "两步锚定") + "</small>" + gchip(g);
    }
    h += '<div class="ev-vs">' + vs + "</div></div>";
    return h;
  }
  function answerOf(t, W) {
    var c = t.ctrl || "未录";
    if (!W || W.clue) return "对照：" + c + "。";
    var same = /NALIRIFOX/.test(W.by) && /NALIRIFOX/.test(c);
    return "对照：" + c + "。" + (same ? "对照就是水位方案，读出后可以直接改写水位。" : "现在的水位是 " + W.by.split("（")[0] + "；对照不是它，读出后两者之间仍是间接比较。");
  }
  /* 线索：二项分布漏斗 */
  function wilson(p, n) { var z = 1.96, ph = p / 100, dd = 1 + z * z / n, cc = (ph + z * z / (2 * n)) / dd, hh = z * Math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / dd; return [Math.max(0, (cc - hh) * 100), Math.min(100, (cc + hh) * 100)]; }
  function band(p, n) {
    var lp = Math.log(p / 100), lq = Math.log(1 - p / 100), cdf = 0, lc = 0, lo = null, hi = null;
    for (var k = 0; k <= n; k++) { if (k) lc += Math.log(n - k + 1) - Math.log(k); cdf += Math.exp(lc + k * lp + (n - k) * lq); if (lo == null && cdf >= 0.025) lo = k; if (hi == null && cdf >= 0.975) { hi = k; break; } }
    if (hi == null) hi = n; return { lo: lo, hi: hi, plo: lo / n * 100, phi: hi / n * 100 };
  }
  function verdict(v, n, w, wd) {
    var b = band(w, n), k = Math.round(v * n / 100);
    if (k > b.hi) return { t: "up", s: "高于" + wd, d: k + "/" + n + " 例缓解，超出漏斗上沿（" + b.hi + "/" + n + "）", b: b };
    if (k < b.lo) return { t: "dn", s: "低于" + wd, d: k + "/" + n + " 例缓解，低于漏斗下沿（" + b.lo + "/" + n + "）", b: b };
    if (k === b.hi && v > w) return { t: "in", s: "在上边缘", d: k + "/" + n + " 例缓解，正好压在漏斗上沿：再少一例就分不开", b: b };
    return { t: "in", s: "和" + wd + "分不开", d: k + "/" + n + " 例缓解，在漏斗里（" + b.lo + "–" + b.hi + " 例都可能只是偶然）", b: b };
  }
  function orrOf(r) { var o = r.ep && r.ep.orr; if (!o) return null; var lo = o.lo, hi = o.hi, est = 0; if (lo == null && r.n) { var w = wilson(o.v, r.n); lo = w[0]; hi = w[1]; est = 1; } return { v: o.v, lo: lo, hi: hi, est: est }; }
  function rulesClue(d, c, t, r) {
    var W = c.water, out = [];
    if (W.refId === t.id) return [["warn", "它就是这一格的参照：没有随机试验，只能拿它当尺"]];
    var o = orrOf(r);
    out.push(["warn", "单臂对随机试验的成绩：没有共同对照，是非锚定比较"]);
    if (W.clue) out.push(["warn", "这一格没有随机试验，参照本身是单臂线索"]);
    if (t.cov !== W.cov) out.push(["warn", "人群不同：这条是“" + t.cov + "”，水位来自" + W.cov]);
    var gl = readCells(t, r); if (gl.length > 1) out.push(["warn", "线数混在一起：" + gl.map(function (x) { return d.cells.filter(function (cc) { return cc.k === x; })[0].n; }).join("、")]);
    if ((t.tags || []).some(function (x) { return /待核/.test(x); })) out.push(["no", "报道没写治疗线，放在这一格是待核的"]);
    if (r.n < 15) out.push(["no", "只有 " + r.n + " 例，区间太宽"]); else if (r.n < 30) out.push(["warn", r.n + " 例，例数少"]);
    if ((t.tags || []).some(function (x) { return /未确认/.test(x); }) || /未确认/.test(r.note || "")) out.push(["warn", "缓解率含未确认缓解"]);
    if (t.region === "中国") out.push(["warn", "只在中国入组"]);
    if (c.k === "g1" && /GnP|吉西他滨/.test((t.s || "") + t.n)) out.push(["warn", "背景化疗是吉西他滨 + 白蛋白紫杉醇：它自己在 NAPOLI 3 的缓解率是 36.2%，低于水位方案"]);
    out.push(["warn", "只比缓解率：替代终点，不等于生存获益"]);
    if (o) { var v = verdict(o.v, r.n, W.orr, W.clue ? "参照" : "水位"); out.push([v.t === "up" ? "ok" : "warn", "漏斗：" + v.d]); }
    return out;
  }
  function clueRow(d, c, x) {
    var t = x.t, r = x.r, W = c.water, o = orrOf(r), wd = W.clue ? "参照" : "水位", v = verdict(o.v, r.n, W.orr, wd), rs = rulesClue(d, c, t, r), g = grade(rs);
    var hs = x.hist.map(function (y) { return { r: y, o: orrOf(y) }; }).filter(function (y) { return y.o; }), last = hs[hs.length - 1], isRef = W.refId === t.id;
    return '<div class="ev-crow' + (st.sel === t.id ? " ev-sel" : "") + '" data-id="' + t.id + '" tabindex="0"><div class="ev-lab"><b>' + esc(t.s) + "</b><small>" + esc(t.co) + " · " + r.n + " 例 · " + ym(r.t) + (t.region === "中国" ? " · 中国" : "") + "</small></div>" +
      '<div class="ev-ctrk"><span class="ev-bd" style="left:' + v.b.plo + "%;width:" + (v.b.phi - v.b.plo) + '%"></span><span class="ev-wv' + (W.clue ? " ev-dash" : "") + '" style="left:' + W.orr + '%"></span>' +
      (o.lo != null ? '<span class="ev-cci' + (o.est ? " ev-est" : "") + '" style="left:' + o.lo + "%;width:" + (o.hi - o.lo) + '%"></span>' : "") +
      (last ? '<span class="ev-gl" style="left:' + Math.min(last.o.v, o.v) + "%;width:" + Math.abs(last.o.v - o.v) + '%"></span><span class="ev-gh" style="left:' + last.o.v + '%"></span>' : "") +
      '<span class="ev-dm" style="left:' + o.v + '%"></span><span class="ev-vl" style="left:' + o.v + '%">' + fx(o.v) + (last ? " ← " + fx(last.o.v) : "") + "</span></div>" +
      '<div class="ev-vd">' + (isRef ? '<b class="ev-in">它就是参照</b>' : '<b class="ev-' + v.t + '">' + v.s + "</b>" + gchip(g)) + "</div></div>";
  }
  function capOf(W, rows) {
    rows = rows.filter(function (x) { return x.t.id !== W.refId; });
    if (!rows.length) return "";
    var wd = W.clue ? "参照" : "水位";
    var vs = rows.map(function (x) { return verdict(orrOf(x.r).v, x.r.n, W.orr, wd); });
    var up = rows.filter(function (x, i) { return vs[i].t === "up"; }), edge = rows.filter(function (x, i) { return vs[i].s === "在上边缘"; });
    var s = rows.length + " 条线索里，" + (up.length ? "<b>" + up.length + " 条</b>在统计上高过" + wd + "（" + up.map(function (x) { return esc(x.t.s); }).join("、") + "）" : "<b>没有一条</b>在统计上高过" + wd);
    if (edge.length) s += "；" + edge.map(function (x) { return esc(x.t.s); }).join("、") + " 压在上边缘";
    return s + "。即使高过，也只是单臂对随机的“打折比”——要等随机试验读出。";
  }
  function bindWallCenter(d, c, ep, clueRows) {
    var el = draw("center");
    el.querySelectorAll("[data-id]").forEach(function (x) {
      var go = function () { st.sel = x.dataset.id; renderAll(); if (innerWidth < 1280) draw("ledger").scrollIntoView({ behavior: "smooth", block: "start" }); };
      x.onclick = go; x.onkeydown = function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } };
    });
    el.querySelectorAll(".ev-frow").forEach(function (x) {
      var t = d.trials.filter(function (y) { return y.id === x.dataset.id; })[0], e = t.ep[ep];
      x.onmousemove = function (ev) { showTip("<b>" + esc(t.n) + "</b><br>" + esc(rxn(d, t.a)) + " 对 " + esc(rxn(d, t.c)) + "<br>" + esc(d.eps[ep]) + "：" + (e ? (e.v != null ? fx(e.v) : "—") + " 对 " + fx(e.c) + (e.hr != null ? "，HR " + f2(e.hr) + (e.lo != null ? "（" + f2(e.lo) + "–" + f2(e.hi) + "）" : "") : "") : "未录") + (e && e.note ? "<br><small>" + esc(e.note) + "</small>" : ""), ev.clientX, ev.clientY); };
      x.onmouseleave = hideTip;
    });
    el.querySelectorAll(".ev-crow").forEach(function (x) {
      var cx = cluesIn(d, c.k).filter(function (y) { return y.t.id === x.dataset.id; })[0]; if (!cx) return;
      var o = orrOf(cx.r), v = verdict(o.v, cx.r.n, c.water.orr, c.water.clue ? "参照" : "水位");
      x.onmousemove = function (ev) { showTip("<b>" + esc(cx.t.n) + "</b><br>缓解率 " + fx(o.v) + "%（" + cx.r.n + " 例）" + (o.lo != null ? "，95% 区间 " + f1(o.lo) + "–" + f1(o.hi) + (o.est ? "（推算）" : "") : "") + "<br>" + esc(v.d) + "<br><small>" + esc(cx.r.note || "") + "</small>", ev.clientX, ev.clientY); };
      x.onmouseleave = hideTip;
    });
    el.querySelectorAll("[data-seg]").forEach(function (s) {
      s.onclick = function (e) { var b = e.target.closest("button"); if (!b) return; e.stopPropagation();
        if (s.dataset.seg === "ep") st.ep[d.id + "/" + c.k] = b.dataset.v; else if (s.dataset.seg === "sort") st.sort = b.dataset.v; renderAll(); };
    });
    var fun = el.querySelector("[data-fun]"); if (fun) renderFunnel(fun, d, c, clueRows);
  }
  var NS = "http://www.w3.org/2000/svg";
  function textW(t) { var w = 0; for (var i = 0; i < t.length; i++) w += t.charCodeAt(i) > 255 ? 12 : 6.6; return w; }
  function placeLabels(pts, W0, H0, mg, label, color) {
    var placed = [], h = "";
    pts.forEach(function (p) {
      var t = label(p), w = textW(t);
      var cand = [[p.cx + 10, p.cy + 4, "start"], [p.cx - 10, p.cy + 4, "end"], [p.cx - w / 2, p.cy - 11, "start"], [p.cx - w / 2, p.cy + 19, "start"]];
      for (var i = 0; i < cand.length; i++) {
        var lx = cand[i][0], ly = cand[i][1], an = cand[i][2], x0 = an === "end" ? lx - w : lx, bb = [x0 - 2, ly - 12, x0 + w + 2, ly + 3];
        if (bb[0] < mg.l || bb[2] > W0 - 2 || bb[1] < 0 || bb[3] > H0 - mg.b) continue;
        if (placed.some(function (q) { return !(bb[2] < q[0] || bb[0] > q[2] || bb[3] < q[1] || bb[1] > q[3]); })) continue;
        if (pts.some(function (o) { return o !== p && o.cx > bb[0] - 6 && o.cx < bb[2] + 6 && o.cy > bb[1] - 6 && o.cy < bb[3] + 6; })) continue;
        placed.push(bb); h += '<text x="' + lx + '" y="' + ly + '" text-anchor="' + an + '" style="fill:' + color(p) + '">' + esc(t) + "</text>"; break;
      }
    });
    return h;
  }
  function renderFunnel(box, d, c, rows) {
    var W = c.water, Wd = box.clientWidth, Hh = box.clientHeight; if (!Wd) return;
    var mg = { l: 44, r: 16, t: 22, b: 34 }, n0 = 5, n1 = 120;
    var X = function (n) { return mg.l + (Math.log(n) - Math.log(n0)) / (Math.log(n1) - Math.log(n0)) * (Wd - mg.l - mg.r); }, Y = function (v) { return mg.t + (100 - v) / 100 * (Hh - mg.t - mg.b); };
    var h = "";
    [0, 25, 50, 75, 100].forEach(function (t) { h += '<line x1="' + mg.l + '" x2="' + (Wd - mg.r) + '" y1="' + Y(t) + '" y2="' + Y(t) + '" stroke="var(--cds-chart-grid)"/><text class="ev-ax" x="' + (mg.l - 8) + '" y="' + (Y(t) + 4) + '" text-anchor="end">' + t + "</text>"; });
    [5, 10, 20, 30, 50, 100].forEach(function (n) { h += '<text class="ev-ax" x="' + X(n) + '" y="' + (Hh - mg.b + 18) + '" text-anchor="middle">' + n + "</text>"; });
    h += '<text class="ev-ax" x="' + (Wd - mg.r) + '" y="' + (Hh - 2) + '" text-anchor="end">例数</text><text class="ev-ax" x="' + (mg.l - 36) + '" y="12">缓解率 %</text>';
    var U = [], D = [];
    for (var n = n0; n <= n1; n++) { var b = band(W.orr, n); U.push([X(n), Y(b.phi)]); D.push([X(n), Y(b.plo)]); }
    var pth = function (a) { return a.map(function (p, i) { return (i ? "L" : "M") + p[0].toFixed(1) + "," + p[1].toFixed(1); }).join(""); };
    h += '<path d="' + pth(U) + "L" + pth(D.slice().reverse()).slice(1) + 'Z" fill="color-mix(in srgb, var(--color-fg) 7%, transparent)"/><path d="' + pth(U) + '" fill="none" stroke="var(--cds-chart-axis)"/><path d="' + pth(D) + '" fill="none" stroke="var(--cds-chart-axis)"/>';
    h += '<line x1="' + mg.l + '" x2="' + (Wd - mg.r) + '" y1="' + Y(W.orr) + '" y2="' + Y(W.orr) + '" stroke="var(--cds-chart-categorical-4)" stroke-width="2" ' + (W.clue ? 'stroke-dasharray="5 5"' : "") + '/><text x="' + (Wd - mg.r - 2) + '" y="' + (Y(W.orr) - 6) + '" text-anchor="end">' + (W.clue ? "参照 " : "水位 ") + fx(W.orr) + "%</text>";
    var pts = rows.map(function (x) { var o = orrOf(x.r); return { x: x, o: o, cx: X(Math.min(n1, Math.max(n0, x.r.n))), cy: Y(o.v) }; });
    for (var i = 0; i < pts.length; i++) for (var j = 0; j < i; j++) if (Math.hypot(pts[i].cx - pts[j].cx, pts[i].cy - pts[j].cy) < 9) { pts[i].cx += 5; pts[j].cx -= 5; }
    pts.forEach(function (p) { h += '<rect x="' + (p.cx - 5.5) + '" y="' + (p.cy - 5.5) + '" width="11" height="11" transform="rotate(45 ' + p.cx + " " + p.cy + ')" fill="var(--color-panel)" stroke="var(--cds-chart-categorical-2)" stroke-width="2.5"/>' + (st.sel === p.x.t.id ? '<circle cx="' + p.cx + '" cy="' + p.cy + '" r="11" fill="none" stroke="var(--color-fg)" stroke-width="1.5"/>' : ""); });
    h += placeLabels(pts.slice().sort(function (a, b) { return (st.sel === b.x.t.id) - (st.sel === a.x.t.id); }), Wd, Hh, mg, function (p) { return p.x.t.s; }, function (p) { return st.sel === p.x.t.id ? "var(--color-fg)" : "var(--cds-text-secondary)"; });
    box.innerHTML = '<svg role="img" aria-label="漏斗图">' + h + "</svg>";
    box.onmousemove = function (e) { var rc = box.getBoundingClientRect(), x = e.clientX - rc.left, y = e.clientY - rc.top, best = null, bd = 20;
      pts.forEach(function (p) { var dd = Math.hypot(p.cx - x, p.cy - y); if (dd < bd) { bd = dd; best = p; } });
      if (best) { var v = verdict(best.o.v, best.x.r.n, W.orr, W.clue ? "参照" : "水位"); showTip("<b>" + esc(best.x.t.n) + "</b><br>" + fx(best.o.v) + "%（" + best.x.r.n + " 例）<br>" + esc(v.d), e.clientX, e.clientY); box.style.cursor = "pointer"; box._h = best; }
      else { hideTip(); box.style.cursor = ""; box._h = null; } };
    box.onmouseleave = hideTip;
    box.onclick = function () { if (box._h) { st.sel = box._h.x.t.id; renderAll(); } };
  }

  function renderWallLedger(d) {
    var c = curCell(d), el = draw("ledger");
    var all = (d.trials || []).concat(d.pend || [], d.clues || []);
    var t = st.sel ? all.filter(function (x) { return x.id === st.sel; })[0] : null;
    var rb = '<div class="ev-rulebox"><b>随机试验之间</b>：同一试验内 → 直接比；有共同对照 → 一步锚定（能比）；要经过两个中间方案 → 两步锚定（打折比）；没有路径 → 只看方向，不给数字。人群标注不同、中国或亚洲为主对全球、同一对照成绩差 25% 以上、终点定义不同、有交叉、相隔 8 年以上，都降一档。<br>' +
      (d.clues && d.clues.length ? "<b>单臂线索</b>：只和水位比；单臂对随机最多“打折比”，例数 &lt;15 或治疗线待核 → 只看方向。漏斗用精确二项分布；原文没给区间的按 Wilson 法推算，虚线表示。" : "") + "</div>";
    if (!t || c.inset) {
      el.innerHTML = '<div class="ev-k">这一页怎么读</div><h3>' + esc(d.n) + '</h3><p class="ev-note">' + esc(d.intro || "") + '</p><div class="ev-blk"><ul class="ev-notes"><li>左边选人群格子，中间每行是一项随机试验对它自己的对照（HR 越靠左越好）。</li><li>点任意一行看全部终点、可比理由和来源；再点“设为参照”，右列就都换成对它的间接比较。</li><li>有共同对照才给数字，并写明经过了谁；没有共同对照的只给方向。</li></ul></div>' +
        (c.water ? '<div class="ev-blk"><h4>水位来源</h4>' + srcs(d, c.water.src) + "</div>" : "") + rb;
      return;
    }
    var h = "";
    var isTrial = (d.trials || []).indexOf(t) >= 0, isPend = (d.pend || []).indexOf(t) >= 0;
    if (isTrial) {
      var ep = curEp(d, c), refId = refOf(d, c, ep), R = d.trials.filter(function (x) { return x.id === refId; })[0], isRef = R && R.id === t.id;
      h += '<div class="ev-k">' + (isRef ? "参照 · " : "") + "随机对照 · " + esc(c.n) + "</div><h3>" + esc(t.n) + '</h3><div class="ev-meta">' + esc(rxn(d, t.a)) + " 对 " + esc(rxn(d, t.c)) + "<br>" + [t.np ? nfmt(t.np) + " 例" : null, t.year, t.region, t.design].filter(Boolean).map(esc).join(" · ") +
        (t.popnote ? "<br>人群：" + esc(t.popnote) : t.cov ? "<br>人群：" + esc(t.cov) : "") + "</div>";
      if ((t.pop || []).length) h += '<div style="margin-top:6px">' + t.pop.map(function (p) { return '<span class="ev-tg" style="margin:0 4px 0 0">' + esc(p) + "</span>"; }).join("") + "</div>";
      h += '<div class="ev-blk"><h4>终点</h4><table class="ev-tbl"><tr><th>终点</th><th>试验组</th><th>对照</th><th>HR（95% 区间）</th></tr>' + Object.keys(t.ep).map(function (k) { var e = t.ep[k];
        return '<tr class="' + (k === ep ? "ev-on" : "") + '"><td>' + esc(d.eps[k] || (k === "orr" ? "缓解率" : k)) + "</td><td>" + (e.v != null ? fx(e.v) : "—") + "</td><td>" + (e.c != null ? fx(e.c) : "—") + "</td><td>" + (e.hr != null ? f2(e.hr) + (e.lo != null ? "（" + f2(e.lo) + "–" + f2(e.hi) + "）" : "") : "—") + "</td></tr>" + (e.note ? '<tr><td class="ev-l" colspan="4" style="color:var(--color-fg-muted)">' + esc(e.note) + "</td></tr>" : ""); }).join("") + "</table></div>";
      if (t.note) h += '<div class="ev-blk"><div class="ev-meta">' + esc(t.note) + "</div></div>";
      if (R && !isRef && t.ep[ep] && t.ep[ep].hr != null) {
        var ind = indirect(d, c, ep, t, R), rs = rulesInd(d, c, ep, t, R, ind), g = grade(rs);
        h += '<div class="ev-blk"><h4>和参照比 · ' + esc(R.n) + "（" + esc(d.eps[ep]) + "）</h4>";
        if (ind && !ind.same) h += '<div class="ev-big"><b>' + (g === "dir" ? (ind.hr < 1 ? "↓" : "↑") : f2(ind.hr)) + "</b><span>" + (g === "dir" ? "只看方向" : "间接 HR" + (ind.lo != null ? "（" + f2(ind.lo) + "–" + f2(ind.hi) + "）" : "，区间未录")) + "</span></div>" +
          '<div class="ev-meta">路径：' + ind.path.map(function (p) { return esc(p.e.t.n); }).join(" → ") + (ind.k > 1 ? "；经过 " + ind.via.map(function (x) { return esc(rxn(d, x)); }).join("、") : "") + "</div>";
        h += '<div style="margin:6px 0">' + gchip(g) + "</div>" + rulesHtml(rs) + "</div>";
      }
      if ((t.flags || []).length) h += '<div class="ev-blk"><h4>要留意</h4><ul class="ev-notes">' + t.flags.map(function (f) { return "<li>" + esc(f) + "</li>"; }).join("") + "</ul></div>";
      if (t.saf) h += '<div class="ev-blk"><h4>安全性</h4><div class="ev-meta">' + esc(t.saf) + "</div></div>";
      var fb = Object.keys(d.feeds || {}).filter(function (k) { return d.feeds[k][0] === t.id; });
      if (fb.length) h += '<div class="ev-blk"><h4>喂进来的线索</h4>' + fb.map(function (k) { var x = d.clues.filter(function (y) { return y.id === k; })[0]; return x ? '<div class="ev-jump" data-id="' + x.id + '">' + esc(x.n) + (d.feeds[k][1] ? "（跨线）" : "") + " →</div>" : ""; }).join("") + "</div>";
      h += '<div class="ev-blk"><h4>来源' + (t.from === "pyramid" ? "（疾病金字塔" + (t.checked ? "，核对于 " + esc(t.checked) : "") + "）" : "") + "</h4>" + srcs(d, t.src) + "</div>";
      h += '<button type="button" class="ev-btn ev-gold ev-setref" data-setref="' + t.id + '" ' + (isRef || !t.ep[ep] || t.ep[ep].hr == null ? "disabled" : "") + ">" + (isRef ? "这是当前参照" : !t.ep[ep] || t.ep[ep].hr == null ? "这个终点缺 HR，不能当参照" : "设为参照") + "</button>";
    } else if (isPend) {
      h += '<div class="ev-k">III 期在跑 · ' + esc(c.n) + "</div><h3>" + esc(t.n) + '</h3><div class="ev-meta">' + esc(t.drug) + " · " + esc(t.co) + " · " + esc(t.region) + "<br>人群：" + esc(t.cov) + (t.ctrl ? " · 对照：" + esc(t.ctrl) : "") + "</div>";
      h += '<div class="ev-blk"><h4>读出后能回答什么</h4><div class="ev-meta">' + esc(answerOf(t, c.water)) + "</div></div>";
      if ((t.tags || []).length) h += '<div class="ev-blk"><ul class="ev-notes">' + t.tags.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul></div>";
      if ((t.ev || []).length) h += '<div class="ev-blk"><h4>时间线</h4><ul class="ev-notes">' + t.ev.map(function (e) { return "<li>" + ym(e[0]) + "：" + esc(e[2]) + "</li>"; }).join("") + "</ul></div>";
      h += '<div class="ev-blk"><h4>来源</h4>' + srcs(d, t.src) + "</div>";
    } else {
      var cx = cluesIn(d, c.k).filter(function (y) { return y.t.id === t.id; })[0];
      h += '<div class="ev-k">线索 · 单臂 · ' + esc(c.n) + "</div><h3>" + esc(t.n) + '</h3><div class="ev-meta">' + esc(t.drug) + " · " + esc(t.co) + " · " + esc(t.region) + "<br>人群：" + esc(t.cov) + "</div>";
      if ((t.tags || []).length) h += '<div style="margin-top:6px">' + t.tags.map(function (x) { return '<span class="ev-tg" style="margin:0 4px 4px 0">' + esc(x) + "</span>"; }).join("") + "</div>";
      h += '<div class="ev-blk"><h4>全部读出（按时间）</h4><table class="ev-tbl"><tr><th>时间</th><th>例数</th><th style="text-align:left">结果</th></tr>' + t.reads.slice().sort(function (a, b) { return a.t - b.t; }).map(function (r) {
        var p = [], ee = r.ep || {}; if (ee.orr) { var o = orrOf(r); p.push("缓解率 <b>" + fx(ee.orr.v) + "%</b>" + (o && o.lo != null ? "（" + f1(o.lo) + "–" + f1(o.hi) + (o.est ? "，推算" : "") + "）" : "")); }
        if (ee.pfs) p.push("PFS " + fx(ee.pfs.v) + " 月"); if (ee.os) p.push("OS " + fx(ee.os.v) + " 月");
        var inC = readCells(t, r).indexOf(c.k) >= 0;
        return '<tr style="' + (inC ? "" : "opacity:.55") + '"><td>' + ym(r.t) + "</td><td>" + (r.n || "—") + '</td><td class="ev-l">' + p.join("；") + '<br><span style="color:var(--color-fg-muted)">' + esc(r.note || "") + (inC ? "" : "（不在这一格）") + "</span></td></tr>"; }).join("") + "</table></div>";
      if (cx) { var rs2 = rulesClue(d, c, t, cx.r), g2 = grade(rs2); h += '<div class="ev-blk"><h4>和' + (c.water.clue ? "参照" : "水位") + "比（" + fx(c.water.orr) + "%）</h4>" + (c.water.refId === t.id ? "" : '<div style="margin-bottom:6px">' + gchip(g2) + "</div>") + rulesHtml(rs2) + "</div>"; }
      var f = (d.feeds || {})[t.id], p2 = f && (d.pend || []).concat(d.trials || []).filter(function (y) { return y.id === f[0]; })[0];
      h += '<div class="ev-blk"><h4>它喂给哪个 III 期</h4>' + (p2 ? '<div class="ev-jump" data-id="' + p2.id + '">' + esc(p2.n) + " →</div>" + (f[1] ? '<div class="ev-meta">跨线：III 期在别的治疗线或换了方案</div>' : "") : '<div class="ev-meta">孤立线索：没有录到对应的 III 期。</div>') + "</div>";
      if (t.saf) h += '<div class="ev-blk"><h4>安全性</h4><div class="ev-meta">' + esc(t.saf) + "</div></div>";
      h += '<div class="ev-blk"><h4>来源</h4>' + srcs(d, t.src) + "</div>";
    }
    h += '<div class="ev-blk"><span class="ev-jump" data-clear="1">← 回到这一格的说明</span></div>' + rb;
    el.innerHTML = h;
    el.querySelectorAll("[data-id]").forEach(function (j) { j.onclick = function () {
      var id = j.dataset.id, x = all.filter(function (y) { return y.id === id; })[0];
      if (x) { var cs = x.reads ? [].concat.apply([], x.reads.map(function (r) { return readCells(x, r); })) : cellsOf(x); if (cs.indexOf(curCell(d).k) < 0 && cs.length) st.cell[d.id] = cs[0]; }
      st.sel = id; renderAll(); }; });
    var sr = el.querySelector("[data-setref]");
    if (sr && !sr.disabled) sr.onclick = function () { var ep2 = curEp(d, c); st.ref[d.id + "/" + c.k + "/" + ep2] = sr.dataset.setref; renderAll(); };
    var cl = el.querySelector("[data-clear]"); if (cl) cl.onclick = function () { st.sel = null; renderAll(); };
  }

  /* ================================================================
     同口径比较台（board）
     ================================================================ */
  function bs(d) {
    if (!st.b[d.id]) st.b[d.id] = { est: Object.keys(d.ests)[0], rd: "adj", pop: Object.keys(d.pops)[0], ep: Object.keys(d.eps)[0], L: { reg: 1, clue: 1, h2h: 1 }, ref: JSON.parse(JSON.stringify(d.ref)), audit: false };
    return st.b[d.id];
  }
  function bval(d, r, est, rd, ep) {
    var b = bs(d); est = est || b.est; rd = rd || b.rd; ep = ep || b.ep;
    var E = d.ests[est];
    if (r.unk && r.unk[ep]) return { miss: "公告没写估计口径" };
    var a = r.v && r.v[ep] && r.v[ep][est], adj = r.adj && r.adj[ep] && r.adj[ep][est];
    if (rd === "raw") {
      if (a && a[0] != null) return { v: a[0], kind: "原文" };
      if (adj != null) return { miss: "只公布了扣安慰剂值，没有两组原值" };
      return { miss: E + "未公布" };
    }
    if (adj != null) return { v: adj, kind: "原文扣安慰剂" };
    if (a && a[0] != null && a[1] != null) { var v = Math.round((a[0] - a[1]) * 100) / 100; return { v: v, kind: "两组相减", calc: 1, f: fx(a[0]) + " − " + (a[1] < 0 ? "(" + fx(a[1]) + ")" : fx(a[1])) + " = " + fx(v) }; }
    if (a && a[0] != null) return { miss: "安慰剂组的" + E + "未公布，扣不了" };
    return { miss: E + "未公布" };
  }
  function PH(r) { return r.ph === "3" ? 3 : r.ph === "2" ? 2 : 1; }
  var LAYER = { reg: "注册性 III 期", clue: "线索（II 期及更早）" };
  function brules(d, r, f) {
    var b = bs(d), out = [], p = Math.min(PH(r), PH(f)), wk = d.wk || [8, 24];
    out.push(p === 3 ? ["ok", "两边都是 III 期"] : p === 2 ? ["warn", "有一方是 II 期：剂量组小、多为探索"] : ["no", "有一方是 I/II 期早期研究"]);
    var dw = Math.abs(r.wk - f.wk);
    out.push(dw <= wk[0] ? ["ok", "读数周相近（" + r.wk + " 对 " + f.wk + " 周）"] : dw <= wk[1] ? ["warn", "读数周差 " + dw + " 周（" + r.wk + " 对 " + f.wk + "）"] : ["no", "读数周差 " + dw + " 周（" + r.wk + " 对 " + f.wk + "）"]);
    var pd = [], pa = r.popdef || r.comorb || "", pf = f.popdef || f.comorb || "";
    if (r.reg !== f.reg) pd.push("一方是中国人群，基线 BMI 较低");
    if (pa !== pf) pd.push("入组人群不同：" + r.tn + "（" + (pa || "一般人群") + "）对 " + f.tn + "（" + (pf || "一般人群") + "）");
    out.push(pd.length ? ["warn", pd.join("；")] : ["ok", "人群定义相同"]);
    out.push(r.approx || f.approx ? ["warn", "估计口径是近似对应"] : ["ok", "估计口径相同（" + d.ests[b.est] + "）"]);
    if (d.base) {
      var k = d.base.k;
      if (r[k] != null && f[k] != null) { var db = Math.abs(r[k] - f[k]); out.push(db > d.base.tol ? ["warn", d.base.n + "差 " + f1(db) + "（" + fx(r[k]) + " 对 " + fx(f[k]) + "）：基线越高，降得越多"] : ["ok", d.base.n + "相近（" + fx(r[k]) + " 对 " + fx(f[k]) + "）"]); }
      else out.push(["warn", d.base.n + "未录全，看不出基线差多少"]);
    }
    if (b.rd === "raw") {
      var pb = function (x) { var a = x.v && x.v[b.ep] && x.v[b.ep][b.est]; return a && a[1] != null ? a[1] : null; }, qa = pb(r), qf = pb(f);
      if (qa == null || qf == null) out.push(["warn", "较基线没扣安慰剂，安慰剂组数据不全，看不出两边背景差多少"]);
      else { var dq = Math.abs(qa - qf); out.push(dq > 1.5 ? ["warn", "较基线没扣安慰剂，两边安慰剂组相差 " + f1(dq)] : ["ok", "较基线没扣安慰剂，但两边安慰剂组相近（差 " + f1(dq) + "）"]); }
    }
    var sh = function (x, y) { return x.plateau === false && x.wk < y.wk; };
    if (sh(r, f) || sh(f, r)) out.push(["warn", (sh(r, f) ? r.tn : f.tn) + " 读数时还没到平台、周数又更短，会低估"]);
    return out;
  }
  function renderBoardRail(d) {
    var b = bs(d), ep = d.eps[b.ep], h = '<div class="ev-card"><h3 style="margin-bottom:6px">' + esc(d.n) + '</h3><p class="ev-note" style="margin:0">' + esc(d.intro) + "</p></div>";
    h += '<div class="ev-card ev-legend"><div><span class="ev-sw" style="background:var(--cds-chart-categorical-1);border-radius:50%;width:10px"></span>III 期（注册性）</div><div><span class="ev-sw ev-d"></span>II 期及更早（线索）</div><div><span class="ev-sw" style="background:var(--cds-chart-categorical-3);border-radius:50%;width:10px"></span>头对头（同一试验两组）</div><div><span class="ev-sw ev-g"></span>参照</div><div>⋯ 圈 = 两组相减得到</div></div>';
    h += '<div class="ev-card ev-small">单位：' + esc(b.rd === "adj" ? ep.adj : ep.unit) + "。每行取该试验最高剂量组（另注的除外）。</div>";
    draw("rail").innerHTML = h;
  }
  function renderBoardCenter(d) {
    var b = bs(d), el = draw("center"), E = d.eps[b.ep], h = "";
    var popKeys = Object.keys(d.pops), estKeys = Object.keys(d.ests), epKeys = Object.keys(d.eps);
    h += '<section class="ev-card"><div class="ev-ctl">' +
      (epKeys.length > 1 ? "<div><span>终点</span>" + seg("ep", epKeys.map(function (k) { return [k, d.eps[k].n]; }), b.ep) + "</div>" : "") +
      "<div><span>估计口径</span>" + seg("est", estKeys.map(function (k) { return [k, d.ests[k]]; }), b.est) + "</div>" +
      "<div><span>读数</span>" + seg("rd", [["adj", "扣除安慰剂"], ["raw", "较基线"]], b.rd) + "</div>" +
      (popKeys.length > 1 ? "<div><span>人群</span>" + seg("pop", popKeys.map(function (k) { return [k, d.pops[k]]; }), b.pop) + "</div>" : "") +
      '<div><span>证据</span><div class="ev-seg" data-layers="1">' + [["reg", "III 期"], ["clue", "II 期"], ["h2h", "头对头"]].map(function (x) { return '<button type="button" data-v="' + x[0] + '" aria-pressed="' + !!b.L[x[0]] + '">' + x[1] + "</button>"; }).join("") + "</div></div>" +
      (d.audit ? '<button type="button" class="ev-btn" data-audit="1" aria-pressed="' + b.audit + '">' + esc(d.audit.t) + "</button>" : "") + "</div></section>";
    if (d.audit && b.audit) h += auditHtml(d);
    /* 排行 */
    var f = (d.rows || []).filter(function (r) { return r.id === b.ref[b.pop]; })[0], fv = f ? bval(d, f) : { miss: "没有参照" };
    var vis = (d.rows || []).filter(function (r) { return r.pop === b.pop && b.L[r.layer] && match({ n: r.tn, s: r.dn, drug: r.mech, id: r.id }); });
    var has = [], miss = [];
    vis.forEach(function (r) { var v = bval(d, r); (v.miss ? miss : has).push([r, v]); });
    var max = E.max, unit = b.rd === "adj" ? E.adj : E.unit;
    var px = function (v) { return Math.max(0, Math.min(100, v / max * 100)); };
    var ticks = []; for (var t = 0; t <= max + 1e-9; t += E.step) ticks.push(Math.round(t * 100) / 100);
    h += '<section class="ev-card"><div class="ev-sech"><h3>排行 · ' + esc(E.n) + " · " + esc(d.ests[b.est]) + " · " + (b.rd === "adj" ? "扣除安慰剂" : "较基线") + '</h3><span class="ev-sub">' + esc(d.pops[b.pop]) + " · 单位：" + esc(unit) + "</span>" + (f ? '<div class="ev-rt"><span class="ev-refchip">参照：' + esc(f.dn) + " · " + esc(f.tn) + "</span></div>" : "") + "</div>";
    h += '<div class="ev-bax"><div></div><div class="ev-tk">' + ticks.map(function (v) { return '<span style="left:' + px(v) + '%">' + v + "</span>"; }).join("") + '</div><div style="text-align:right;padding-right:6px">比参照</div></div>';
    ["reg", "clue"].forEach(function (L) {
      if (!b.L[L]) return;
      var g = has.filter(function (x) { return x[0].layer === L; }).sort(function (a, b2) { return b2[1].v - a[1].v; });
      h += '<div class="ev-grp">' + LAYER[L] + " · " + g.length + "</div>";
      if (!g.length) h += '<div class="ev-empty">这一层在当前口径下没有可画的数。</div>';
      g.forEach(function (x) { h += boardRow(d, x[0], x[1], f, fv, px); });
    });
    if (b.L.h2h) {
      var hs = (d.h2h || []).filter(function (x) { return x.pop === b.pop; });
      if (hs.length) h += '<div class="ev-grp">头对头 · 同一试验内两组（较基线，不扣安慰剂；组间差可以直接比）</div>';
      hs.forEach(function (x) {
        var a = x.v[b.ep] && x.v[b.ep][b.est];
        if (!a) { miss.push([{ id: "", tn: x.tn, dn: x.sa + " 对 " + x.sb }, { miss: "头对头的" + d.ests[b.est] + "未录" }]); return; }
        var dd = a[0] - a[1];
        h += '<div class="ev-brow" data-h="' + x.id + '"><div class="ev-lab"><b>' + esc(x.sa) + " 对 " + esc(x.sb) + "</b><small>" + esc(x.tn) + " · 第 " + x.wk + " 周" + (x.n ? " · " + nfmt(x.n) + " 例" : "") + '</small></div><div class="ev-btrk"><span class="ev-lnk" style="left:' + px(Math.min(a[0], a[1])) + "%;width:" + Math.abs(px(a[0]) - px(a[1])) + '%"></span><span class="ev-h2" style="left:' + px(a[0]) + '%"></span><span class="ev-h2 ev-b" style="left:' + px(a[1]) + '%"></span><span class="ev-vl" style="left:calc(' + px(Math.max(a[0], a[1])) + '% + 10px)">' + fx(a[0]) + " / " + fx(a[1]) + '</span></div><div class="ev-vs"><b>' + (dd >= 0 ? "+" : "−") + fx(Math.abs(dd)) + '</b><i class="ev-g ev-gh2h"><s>●●●●</s>直接比</i></div></div>';
      });
    }
    if (miss.length) h += '<div class="ev-miss"><h4>这把尺上没有画（缺数不补）· ' + miss.length + "</h4><ul>" + miss.map(function (x) { return '<li data-id="' + esc(x[0].id) + '"><b>' + esc(x[0].tn) + "</b> " + esc(x[0].dn) + "：" + esc(x[1].miss) + "</li>"; }).join("") + "</ul></div>";
    h += "</section>";
    h += '<section class="ev-card"><div class="ev-sech"><h3>周数 × ' + esc(E.n) + '：每个点的读数周都不一样</h3><span class="ev-sub">' + ((d.links || []).length ? "箭头 = 同一个药从 II 期线索到 III 期注册性读出" : "读数周不同的点，不能只按高度排") + '</span></div><div class="ev-scat" data-scat="1"></div><div class="ev-cap" data-cap="1"></div></section>';
    el.innerHTML = h;
    bindBoard(d);
  }
  function boardRow(d, r, v, f, fv, px) {
    var isRef = f && r.id === f.id, dd = "";
    if (isRef) dd = '<span class="ev-refchip">参照</span>';
    else if (!f || fv.miss) dd = '<i class="ev-g ev-gdir">参照在此口径缺数</i>';
    else { var rs = brules(d, r, f), g = grade(rs), dv = v.v - fv.v;
      dd = (g === "dir" ? '<b class="ev-dir">' + (dv > 0 ? "↑ 高于参照" : dv < 0 ? "↓ 低于参照" : "持平") + "</b>" : '<b class="' + (g === "disc" ? "ev-dim" : "") + '">' + (dv > 0 ? "+" : dv < 0 ? "−" : "±") + fx(Math.abs(dv)) + "</b>") + gchip(g); }
    var tags = []; if (r.reg === "cn") tags.push("中国"); if (r.popdef || r.comorb) tags.push(r.popdef || r.comorb); if (r.approx) tags.push("近似口径");
    return '<div class="ev-brow' + (isRef ? " ev-isref" : "") + (st.sel === r.id ? " ev-sel" : "") + '" data-id="' + r.id + '" tabindex="0"><div class="ev-lab"><b>' + esc(r.dn) + tags.map(function (t) { return '<span class="ev-tg">' + esc(t) + "</span>"; }).join("") + "</b><small>" + esc(r.tn) + " · 第 " + r.wk + " 周" + (r.n ? " · " + (r.nd ? "设计 " : "") + nfmt(r.n) + " 例" : "") + "</small></div>" +
      '<div class="ev-btrk"><span class="ev-bar" style="width:' + px(v.v) + '%"></span>' + (f && !fv.miss ? '<span class="ev-rl" style="left:' + px(fv.v) + '%"></span>' : "") + '<span class="ev-dot ev-p' + PH(r) + (v.calc ? " ev-calc" : "") + '" style="left:' + px(v.v) + '%"></span><span class="ev-vl" style="left:calc(' + px(v.v) + '% + 12px)">' + fx(v.v) + '</span></div><div class="ev-vs">' + dd + "</div></div>";
  }
  function auditHtml(d) {
    var A = d.audit, rows = A.pick.map(function (p) {
      var r = d.rows.filter(function (x) { return x.id === p[0]; })[0], e = bval(d, r, "ee", "adj", "wl"), t = bval(d, r, "tp", "adj", "wl"), ok = !e.miss && Math.abs(e.v - p[1]) < 0.05;
      return "<tr><td>" + esc(r.tn) + "<br><span class=\"ev-sub\">" + esc(p[2] === r.sn ? r.dn : p[2] + " · " + r.dn) + "</span></td><td>" + fx(p[1]) + '</td><td class="' + (ok ? "ev-ok" : "") + '">' + (ok ? "✓ " : "") + (e.miss ? esc(e.miss) : fx(e.v)) + "<br><span class=\"ev-sub\">" + (r.adj ? "原文直接给出（效力估计）" : esc(e.f || "")) + "</span></td><td>" + (t.miss ? "—" : fx(t.v)) + "<br><span class=\"ev-sub\">" + (t.calc ? esc(t.f) : "原文") + "</span></td><td>" + r.wk + "</td><td>" + (r.ph === "3" ? "III" : "II") + "</td><td>" + esc((r.notes || [])[0] || "—") + "</td></tr>";
    }).join("");
    var g = function (id) { var r = d.rows.filter(function (x) { return x.id === id; })[0]; return { r: r, e: bval(d, r, "ee", "adj", "wl").v, t: bval(d, r, "tp", "adj", "wl").v }; };
    var a = g(A.pick[0][0]), c = g(A.pick[1][0]), s = g(A.pick[2][0]);
    var gA = grade(brules(d, a.r, s.r)), gC = grade(brules(d, c.r, s.r));
    return '<section class="ev-card ev-audit"><div class="ev-sech"><h3>' + esc(A.t) + '</h3><span class="ev-sub"><a href="' + esc(d.src[A.src][1]) + '" target="_blank" rel="noopener">原图</a>，2026-12-16 查看</span></div><p class="ev-note">' + esc(A.lead) + '</p><div class="ev-scroll"><table><tr><th>试验</th><th>它写的</th><th>原文核对（效力估计）</th><th>换成治疗方案估计</th><th>周</th><th>期</th><th>要留意</th></tr>' + rows + "</table></div>" +
      '<p class="ev-verdict"><b>数字三个都对得上原文。</b>误差不在抄录，在口径的选法：都取最高剂量、都用效力估计、各用自己的终点周。换成治疗方案估计，' + esc(a.r.sn) + "领先" + esc(s.r.sn) + "从 " + f1(a.e - s.e) + " 缩到 " + f1(a.t - s.t) + " 个百分点，" + esc(c.r.sn) + "从 " + f1(c.e - s.e) + " 缩到 " + f1(c.t - s.t) + "。按本页规则，" + esc(a.r.sn) + "对" + esc(s.r.sn) + "是“" + GN[gA][0] + "”，" + esc(c.r.sn) + "对" + esc(s.r.sn) + "是“" + GN[gC][0] + "”。</p></section>";
  }
  function bindBoard(d) {
    var b = bs(d), el = draw("center");
    el.querySelectorAll("[data-seg]").forEach(function (s) { s.onclick = function (e) { var x = e.target.closest("button"); if (!x) return; b[s.dataset.seg] = x.dataset.v; if (s.dataset.seg === "pop") st.sel = null; renderAll(); }; });
    var ly = el.querySelector("[data-layers]"); if (ly) ly.onclick = function (e) { var x = e.target.closest("button"); if (!x) return; b.L[x.dataset.v] = b.L[x.dataset.v] ? 0 : 1; renderAll(); };
    var au = el.querySelector("[data-audit]"); if (au) au.onclick = function () { b.audit = !b.audit; if (b.audit) { b.est = "ee"; b.rd = "adj"; b.pop = Object.keys(d.pops)[0]; b.ref[b.pop] = d.audit.pick[2][0]; st.sel = d.audit.pick[0][0]; b.L = { reg: 1, clue: 1, h2h: 1 }; } renderAll(); };
    el.querySelectorAll(".ev-brow[data-id], .ev-miss li[data-id]").forEach(function (x) {
      var id = x.dataset.id; if (!id) return;
      var go = function () { st.sel = id; renderAll(); if (innerWidth < 1280) draw("ledger").scrollIntoView({ behavior: "smooth", block: "start" }); };
      x.onclick = go; x.onkeydown = function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } };
      var r = d.rows.filter(function (y) { return y.id === id; })[0];
      if (r) { x.onmousemove = function (e) { var v = bval(d, r); showTip("<b>" + esc(r.dn) + "</b> · " + esc(r.tn) + "<br>" + (v.miss ? esc(v.miss) : esc(d.ests[b.est]) + "：" + fx(v.v) + "（" + v.kind + "）") + "<br><small>点一下看口径卡和可比理由</small>", e.clientX, e.clientY); }; x.onmouseleave = hideTip; }
    });
    el.querySelectorAll(".ev-brow[data-h]").forEach(function (x) {
      var hh = d.h2h.filter(function (y) { return y.id === x.dataset.h; })[0], a = hh.v[b.ep][b.est];
      x.onmousemove = function (e) { showTip("<b>" + esc(hh.tn) + "</b> · 第 " + hh.wk + " 周<br>" + esc(hh.a) + "：" + fx(a[0]) + "<br>" + esc(hh.b) + "：" + fx(a[1]) + "<br>" + esc(hh.res) + "<br><small>" + esc(d.src[hh.src[0]][0]) + "</small>", e.clientX, e.clientY); };
      x.onmouseleave = hideTip; x.onclick = function () { window.open(d.src[hh.src[0]][1], "_blank", "noopener"); };
    });
    var sc = el.querySelector("[data-scat]"); if (sc) renderScatter(sc, d);
  }
  function renderScatter(box, d) {
    var b = bs(d), E = d.eps[b.ep], W0 = box.clientWidth, H0 = box.clientHeight; if (!W0) return;
    var f = d.rows.filter(function (r) { return r.id === b.ref[b.pop]; })[0], fv = f ? bval(d, f) : { miss: 1 };
    var pts = d.rows.filter(function (r) { return r.pop === b.pop && b.L[r.layer]; }).map(function (r) { return { r: r, v: bval(d, r) }; }).filter(function (p) { return !p.v.miss; });
    var wks = pts.map(function (p) { return p.r.wk; }).concat(f ? [f.wk] : []);
    var x0 = Math.max(0, Math.floor((Math.min.apply(null, wks.concat([40])) - 8) / 10) * 10), x1 = Math.ceil((Math.max.apply(null, wks.concat([60])) + 6) / 10) * 10;
    var mg = { l: 46, r: 16, t: 28, b: 36 };
    var X = function (v) { return mg.l + (v - x0) / (x1 - x0) * (W0 - mg.l - mg.r); }, Y = function (v) { return mg.t + (E.max - v) / E.max * (H0 - mg.t - mg.b); };
    var h = '<defs><marker id="ev-ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0L10,5L0,10z" fill="var(--cds-text-secondary)"/></marker></defs>';
    for (var t = 0; t <= E.max + 1e-9; t += E.step) h += '<line x1="' + mg.l + '" x2="' + (W0 - mg.r) + '" y1="' + Y(t) + '" y2="' + Y(t) + '" stroke="var(--cds-chart-grid)"/><text class="ev-ax" x="' + (mg.l - 8) + '" y="' + (Y(t) + 4) + '" text-anchor="end">' + (Math.round(t * 100) / 100) + "</text>";
    for (var w = x0; w <= x1; w += 10) h += '<text class="ev-ax" x="' + X(w) + '" y="' + (H0 - mg.b + 18) + '" text-anchor="middle">' + w + "</text>";
    h += '<text class="ev-ax" x="' + (W0 - mg.r) + '" y="' + (H0 - 3) + '" text-anchor="end">读数周</text><text class="ev-ax" x="' + (mg.l - 36) + '" y="13">' + esc(E.n) + "（" + esc(b.rd === "adj" ? E.adj : E.unit) + "）</text>";
    if (f && !fv.miss) h += '<line x1="' + mg.l + '" x2="' + (W0 - mg.r) + '" y1="' + Y(fv.v) + '" y2="' + Y(fv.v) + '" stroke="var(--cds-chart-categorical-4)" stroke-width="2" stroke-dasharray="5 5"/><text x="' + (W0 - mg.r - 2) + '" y="' + (Y(fv.v) - 6) + '" text-anchor="end">参照 ' + fx(fv.v) + " · " + esc(f.sn) + "</text>";
    var pos = pts.map(function (p) { return { r: p.r, v: p.v, cx: X(p.r.wk), cy: Y(p.v.v) }; });
    for (var i = 0; i < pos.length; i++) for (var j = 0; j < i; j++) if (Math.hypot(pos[i].cx - pos[j].cx, pos[i].cy - pos[j].cy) < 9) { pos[i].cx += 5; pos[j].cx -= 5; }
    var cap = [];
    (d.links || []).forEach(function (l) {
      var pa = pos.filter(function (p) { return p.r.id === l[0]; })[0], pb = pos.filter(function (p) { return p.r.id === l[1]; })[0];
      var ra = d.rows.filter(function (r) { return r.id === l[0]; })[0], rb = d.rows.filter(function (r) { return r.id === l[1]; })[0];
      if (ra.pop !== b.pop) return;
      if (pa && pb) { var L2 = Math.hypot(pb.cx - pa.cx, pb.cy - pa.cy) || 1, ux = (pb.cx - pa.cx) / L2, uy = (pb.cy - pa.cy) / L2;
        h += '<path d="M' + (pa.cx + ux * 9) + "," + (pa.cy + uy * 9) + "L" + (pb.cx - ux * 10) + "," + (pb.cy - uy * 10) + '" stroke="var(--cds-text-secondary)" stroke-width="1.5" stroke-dasharray="4 3" fill="none" marker-end="url(#ev-ah)"/>';
        var dv = pb.v.v - pa.v.v; cap.push("<span><b>" + esc(rb.sn) + "</b>：II 期第 " + ra.wk + " 周 " + fx(pa.v.v) + " → III 期第 " + rb.wk + " 周 " + fx(pb.v.v) + "（" + (dv >= 0 ? "+" : "−") + f1(Math.abs(dv)) + "）" + (ra.approx ? "；II 期口径为近似对应" : "") + "</span>"); }
      else cap.push('<span style="color:var(--color-fg-muted)"><b style="color:var(--cds-text-secondary)">' + esc(rb.sn) + "</b>：" + esc(!pa ? ra.tn : rb.tn) + "在当前口径缺数，画不出箭头</span>");
    });
    pos.forEach(function (p) {
      var isRef = f && p.r.id === f.id, isSel = p.r.id === st.sel;
      if (PH(p.r) === 3) h += '<circle cx="' + p.cx + '" cy="' + p.cy + '" r="6.5" fill="var(--cds-chart-categorical-1)" stroke="var(--color-panel)" stroke-width="2"/>';
      else h += '<rect x="' + (p.cx - 5.5) + '" y="' + (p.cy - 5.5) + '" width="11" height="11" transform="rotate(45 ' + p.cx + " " + p.cy + ')" fill="var(--color-panel)" stroke="var(--cds-chart-categorical-2)" stroke-width="2.5"' + (PH(p.r) === 1 ? ' stroke-dasharray="3 2"' : "") + "/>";
      if (isRef) h += '<circle cx="' + p.cx + '" cy="' + p.cy + '" r="11" fill="none" stroke="var(--cds-chart-categorical-4)" stroke-width="2"/>';
      if (isSel && !isRef) h += '<circle cx="' + p.cx + '" cy="' + p.cy + '" r="11" fill="none" stroke="var(--color-fg)" stroke-width="1.5"/>';
    });
    h += placeLabels(pos.slice().sort(function (a, c) { var pa2 = (f && a.r.id === f.id) || a.r.id === st.sel, pc = (f && c.r.id === f.id) || c.r.id === st.sel; return pc - pa2; }), W0, H0, mg, function (p) { return p.r.sn + " " + fx(p.v.v); },
      function (p) { return f && p.r.id === f.id ? "var(--color-fg)" : p.r.id === st.sel ? "var(--color-fg)" : "var(--cds-text-secondary)"; });
    box.innerHTML = '<svg role="img" aria-label="读数周与终点的散点图">' + h + "</svg>";
    var capEl = box.parentNode.querySelector("[data-cap]"); if (capEl) capEl.innerHTML = cap.join("");
    box.onmousemove = function (e) { var rc = box.getBoundingClientRect(), x = e.clientX - rc.left, y = e.clientY - rc.top, best = null, bd = 22;
      pos.forEach(function (p) { var dd = Math.hypot(p.cx - x, p.cy - y); if (dd < bd) { bd = dd; best = p; } });
      if (best) { showTip("<b>" + esc(best.r.dn) + "</b> · " + esc(best.r.tn) + "<br>" + (LAYER[best.r.layer] || "") + " · 第 " + best.r.wk + " 周<br>" + esc(d.ests[b.est]) + "：" + fx(best.v.v) + "（" + best.v.kind + "）", e.clientX, e.clientY); box.style.cursor = "pointer"; box._h = best; }
      else { hideTip(); box.style.cursor = ""; box._h = null; } };
    box.onmouseleave = hideTip;
    box.onclick = function () { if (box._h) { st.sel = box._h.r.id; renderAll(); } };
  }
  function renderBoardLedger(d) {
    var b = bs(d), el = draw("ledger"), f = d.rows.filter(function (r) { return r.id === b.ref[b.pop]; })[0];
    var r = d.rows.filter(function (x) { return x.id === st.sel && x.pop === b.pop; })[0] || f;
    if (!r) { el.innerHTML = '<p class="ev-note">没有可显示的试验。</p>'; return; }
    var v = bval(d, r), fv = f ? bval(d, f) : { miss: 1 }, isRef = f && r.id === f.id, E = d.eps[b.ep];
    var h = '<div class="ev-k">' + (isRef ? "参照" : "选中") + " · " + (LAYER[r.layer] || "") + "</div><h3>" + esc(r.dn) + '</h3><div class="ev-meta">' + esc(r.tn) + " · " + (r.ph === "3" ? "III 期" : r.ph === "2" ? "II 期" : "Ib/IIa 期") + " · " + esc(d.pops[r.pop]) + (r.reg === "cn" ? " · 中国" : "") + " · 第 " + r.wk + " 周" + (r.n ? " · " + (r.nd ? "设计 " : "") + nfmt(r.n) + " 例" : "") + "<br>机制：" + esc(r.mech) + (d.base && r[d.base.k] != null ? " · " + esc(d.base.n) + " " + fx(r[d.base.k]) + esc(d.base.unit) : "") + "</div>";
    if (v.miss) h += '<div class="ev-big"><b style="font-size:1.2rem;color:var(--color-fg-muted)">不上这把尺</b></div><div class="ev-meta">' + esc(v.miss) + "</div>";
    else h += '<div class="ev-big"><b>' + fx(v.v) + "</b><span>" + esc(b.rd === "adj" ? E.adj : E.unit) + " · " + esc(d.ests[b.est]) + " · " + (b.rd === "adj" ? "扣除安慰剂" : "较基线") + '</span></div><div class="ev-meta">' + esc(v.kind) + (v.calc ? "：" + esc(v.f) : "") + "</div>";
    var epKeys = Object.keys(d.eps);
    h += '<div class="ev-blk"><table class="ev-tbl"><tr><th>口径</th>' + (epKeys.length > 1 ? "<th>终点</th>" : "") + "<th>药物组</th><th>安慰剂</th><th>扣安慰剂</th></tr>";
    epKeys.forEach(function (ek) { Object.keys(d.ests).forEach(function (es) {
      var a = r.v && r.v[ek] && r.v[ek][es], ad = bval(d, r, es, "adj", ek), un = r.unk && r.unk[ek];
      if (un && es === Object.keys(d.ests)[0]) { h += "<tr><td>口径未写明</td>" + (epKeys.length > 1 ? "<td>" + esc(d.eps[ek].n) + "</td>" : "") + "<td>" + fx(un.v) + '</td><td class="' + (un.pbo == null ? "ev-na" : "") + '">' + (un.pbo != null ? fx(un.pbo) : "未公布") + "</td><td>" + (un.adj != null ? fx(un.adj) : "—") + "</td></tr>"; return; }
      if (un) return;
      h += '<tr class="' + (es === b.est && ek === b.ep ? "ev-on" : "") + '"><td>' + esc(d.ests[es]) + "</td>" + (epKeys.length > 1 ? "<td>" + esc(d.eps[ek].n) + "</td>" : "") + '<td class="' + (a && a[0] != null ? "" : "ev-na") + '">' + (a && a[0] != null ? fx(a[0]) : "未公布") + '</td><td class="' + (a && a[1] != null ? "" : "ev-na") + '">' + (a && a[1] != null ? fx(a[1]) : "未公布") + "</td><td>" + (ad.miss ? "—" : fx(ad.v) + (ad.calc ? ' <span style="color:var(--color-fg-muted)">算</span>' : "")) + "</td></tr>";
    }); });
    h += "</table></div>";
    if (!isRef && f) {
      h += '<div class="ev-blk"><h4>和参照比 · ' + esc(f.dn) + "（" + esc(f.tn) + "）</h4>";
      if (v.miss || fv.miss) h += '<div class="ev-meta">' + (v.miss ? "这个试验" : "参照") + "在当前口径下缺数，不比。</div>";
      else { var rs = brules(d, r, f), g = grade(rs), dv = v.v - fv.v; h += '<div class="ev-big"><b style="font-size:1.3rem">' + (g === "dir" ? (dv > 0 ? "↑" : "↓") : (dv > 0 ? "+" : "−") + fx(Math.abs(dv))) + "</b>" + gchip(g) + "</div>" + rulesHtml(rs); }
      h += "</div>";
    }
    var ln = (d.links || []).filter(function (l) { return l.indexOf(r.id) >= 0; })[0];
    if (ln) { var o = d.rows.filter(function (x) { return x.id === (ln[0] === r.id ? ln[1] : ln[0]); })[0]; h += '<div class="ev-blk"><h4>' + (r.layer === "clue" ? "这条线索后来的 III 期" : "这个药早先的 II 期线索") + '</h4><div class="ev-jump" data-id="' + o.id + '">' + esc(o.tn) + " · " + esc(o.dn) + " · 第 " + o.wk + " 周 →</div></div>"; }
    else if (r.layer === "clue") h += '<div class="ev-blk"><h4>后来的 III 期</h4><div class="ev-meta">还没有 III 期读出；在那之前只算线索。</div></div>';
    if ((r.notes || []).length) h += '<div class="ev-blk"><h4>要留意</h4><ul class="ev-notes">' + r.notes.map(function (n) { return "<li>" + esc(n) + "</li>"; }).join("") + "</ul></div>";
    h += '<div class="ev-blk"><h4>来源</h4>' + srcs(d, r.src) + "</div>";
    h += '<button type="button" class="ev-btn ev-gold ev-setref" data-setref="' + r.id + '" ' + (isRef || v.miss ? "disabled" : "") + ">" + (isRef ? "这是当前参照" : v.miss ? "当前口径缺数，不能当参照" : "设为参照") + "</button>";
    h += '<div class="ev-rulebox"><b>分档</b>（逐条比，取最差一条）：都是 III 期、读数周相差 ≤' + (d.wk || [8, 24])[0] + " 周、人群和估计口径相同" + (d.base ? "、" + esc(d.base.n) + "相差 ≤" + d.base.tol : "") + " → 能比；有一方 II 期、周数差 " + ((d.wk || [8, 24])[0] + 1) + "–" + (d.wk || [8, 24])[1] + " 周、人群定义不同、近似口径、未到平台且更短、较基线时安慰剂组差 >1.5 → 打折比；有一方是 I/II 期早期研究或周数差 >" + (d.wk || [8, 24])[1] + " 周 → 只看方向，不给差值。同一试验内的头对头 → 直接比。<br><b>不补数</b>：缺安慰剂组就不扣；口径没写明就不上尺。</div>";
    el.innerHTML = h;
    el.querySelectorAll("[data-id]").forEach(function (j) { j.onclick = function () { st.sel = j.dataset.id; renderAll(); }; });
    var sr = el.querySelector("[data-setref]"); if (sr && !sr.disabled) sr.onclick = function () { b.ref[b.pop] = r.id; st.sel = r.id; renderAll(); };
  }

  /* ---------- 总调度 ---------- */
  function renderAll() {
    var d = BY[st.d];
    renderDis();
    if (d.view === "wall") { renderWallRail(d); renderWallCenter(d); renderWallLedger(d); }
    else { renderBoardRail(d); renderBoardCenter(d); renderBoardLedger(d); }
    writeHash();
  }
  readHash();
  renderAll();
  var rt; addEventListener("resize", function () { clearTimeout(rt); rt = setTimeout(renderAll, 150); });
  addEventListener("hashchange", function () { readHash(); renderAll(); });
  window.__ev = { st: st, BY: BY, indirect: indirect, band: band, bval: bval, renderAll: renderAll };
})();
