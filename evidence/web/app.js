/* 临床证据页。数据在 #ev-data（evidence/build.py 写入）；脚本只往 data-draw 元素里写内容。
   地址：#d=<病>&c=<格子>（疾病页）、#d=<病>&t=<试验>（试验详情页）。 */
(function () {
  "use strict";
  var DATA = JSON.parse(document.getElementById("ev-data").textContent);
  var DS = DATA.d, BY = {};
  DS.forEach(function (d) { BY[d.id] = d; });
  var $ = function (k) { return document.querySelector('[data-draw="' + k + '"]'); };
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function fx(v) { if (v == null || isNaN(v)) return "—"; var r = Math.round(v * 100) / 100; return Number.isInteger(r * 10) ? r.toFixed(1) : String(r); }
  function f2(v) { return v == null ? "—" : (Math.round(v * 100) / 100).toFixed(2); }
  function f1(v) { return v == null ? "—" : (Math.round(v * 10) / 10).toFixed(1); }
  function sg(v, f) { return (v > 0 ? "+" : v < 0 ? "−" : "±") + (f || fx)(Math.abs(v)); }
  function nfmt(n) { return n == null ? "—" : Number(n).toLocaleString("en-US"); }
  function ym(t) { var y = Math.floor(t), m = Math.min(12, Math.floor((t - y) * 12 + 1e-6) + 1); return y + " 年 " + m + " 月"; }
  function find(a, f) { for (var i = 0; i < a.length; i++) if (f(a[i])) return a[i]; return null; }
  function seg(id, items, cur) {
    return '<div class="ev-seg" data-seg="' + id + '">' + items.map(function (it) {
      return '<button type="button" data-v="' + esc(it[0]) + '" aria-pressed="' + (it[0] === cur) + '">' + esc(it[1]) + (it[2] != null ? "<small>" + it[2] + "</small>" : "") + "</button>"; }).join("") + "</div>";
  }
  function srcs(d, keys) {
    return '<ul class="ev-srcs">' + (keys || []).filter(function (k) { return d.src[k]; }).map(function (k) {
      var s = d.src[k]; return '<li><a href="' + esc(s[1]) + '" target="_blank" rel="noopener"><em class="ev-g' + s[2] + '">' + s[2] + "</em>" + esc(s[0]) + "</a></li>"; }).join("") + "</ul>";
  }
  var GN = { ok: "能比", disc: "打折比", dir: "只看方向" };
  function gchip(g, label) { return '<span class="ev-grade ev-' + g + '"><i></i><i></i><i></i>' + (label || GN[g]) + "</span>"; }
  function grade(rs) { return rs.some(function (x) { return x[0] === "no"; }) ? "dir" : rs.some(function (x) { return x[0] === "warn"; }) ? "disc" : "ok"; }
  function worst(rs) { return find(rs, function (x) { return x[0] === "no"; }) || find(rs, function (x) { return x[0] === "warn"; }); }
  function rulesHtml(rs) {
    return '<ul class="ev-rules">' + rs.map(function (x) { return '<li class="ev-r' + x[0] + '"><i>' + (x[0] === "ok" ? "✓" : x[0] === "warn" ? "△" : "✗") + "</i>" + esc(x[1]) + "</li>"; }).join("") + "</ul>";
  }
  function kpi(label, num, unit, sub, cls, viz) {
    return '<div class="ev-kpi' + (cls ? " " + cls : "") + '"><p class="ev-kl">' + label + '</p><p class="ev-kv"><b>' + num + "</b>" + (unit ? "<span>" + unit + "</span>" : "") + "</p>" + (viz ? '<div class="ev-kviz">' + viz + "</div>" : "") + (sub ? '<p class="ev-ks">' + sub + "</p>" : "") + "</div>";
  }
  function linkChips(lk) {
    if (!lk) return "";
    var h = (lk.d || []).map(function (x) { return '<a class="ev-lchip ev-ldrug" href="' + esc(x[1]) + '">' + esc(x[0]) + "</a>"; }).join("");
    h += (lk.c || []).map(function (x) { return x[1] ? '<a class="ev-lchip ev-lco" href="' + esc(x[1]) + '">' + esc(x[0]) + "</a>" : '<span class="ev-lchip ev-lco ev-nolink">' + esc(x[0]) + "</span>"; }).join("");
    if (lk.cat) h += '<a class="ev-lchip ev-lcat" href="' + esc(lk.cat) + '">催化剂结果页</a>';
    return h;
  }

  /* ---------- 提示框 ---------- */
  var tip = $("tip");
  function showTip(h, x, y) {
    tip.innerHTML = h; tip.hidden = false;
    var r = tip.getBoundingClientRect(), L = x + 14, T = y + 14;
    if (L + r.width > innerWidth - 8) L = x - r.width - 14;
    if (T + r.height > innerHeight - 8) T = y - r.height - 14;
    tip.style.left = Math.max(8, L) + "px"; tip.style.top = Math.max(8, T) + "px";
  }
  function hideTip() { tip.hidden = true; }
  function hoverTip(el, fn) { el.onmousemove = function (e) { showTip(fn(), e.clientX, e.clientY); }; el.onmouseleave = hideTip; }

  /* ---------- 状态与地址 ---------- */
  var st = { d: DS[0].id, cell: {}, ep: {}, ref: {}, t: null, sort: "n", b: {} };
  function itemOf(d, id) {
    return find((d.trials || []).concat(d.pend || [], d.clues || [], d.rows || [], d.h2h || []), function (x) { return x.id === id; });
  }
  function readHash() {
    var p = new URLSearchParams(location.hash.slice(1));
    if (p.get("d") && BY[p.get("d")]) st.d = p.get("d");
    var d = BY[st.d];
    if (p.get("c") && d.cells && find(d.cells, function (c) { return c.k === p.get("c"); })) st.cell[st.d] = p.get("c");
    st.t = p.get("t") && itemOf(d, p.get("t")) ? p.get("t") : null;
  }
  function hashFor(did, t, c) {
    var p = new URLSearchParams(); p.set("d", did);
    if (c) p.set("c", c);
    if (t) p.set("t", t);
    return "#" + p.toString();
  }
  function go(did, t, push) {
    st.d = did; st.t = t || null;
    var d = BY[did], h = hashFor(did, st.t, d.view === "wall" && !st.t ? curCell(d).k : null);
    try { if (push) history.pushState(null, "", h); else history.replaceState(null, "", h); } catch (e) { }
    renderAll(); if (push) scrollTo(0, 0);
  }

  /* ---------- 疾病导航 ---------- */
  function renderNav() {
    var h = "";
    DATA.groups.forEach(function (g) {
      var ds = DS.filter(function (d) { return d.group === g[0]; });
      if (!ds.length) return;
      h += '<div class="ev-dg"><span>' + esc(g[1]) + "</span>" + ds.map(function (d) {
        return '<a href="' + hashFor(d.id) + '" class="ev-dbtn" data-d="' + d.id + '" aria-current="' + (d.id === st.d) + '">' + esc(d.n.replace(/（.*）/, "")) + "</a>"; }).join("") + "</div>";
    });
    var el = $("dis"); el.innerHTML = h;
    el.querySelectorAll("[data-d]").forEach(function (b) { b.onclick = function (e) { e.preventDefault(); go(b.dataset.d, null, true); }; });
  }

  /* ================================================================
     证据墙：计算
     ================================================================ */
  function curCell(d) { var k = st.cell[d.id]; return find(d.cells, function (x) { return x.k === k; }) || d.cells[0]; }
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
  function curEp(d, c) { var eps = epsIn(d, c.k), e = st.ep[d.id + "/" + c.k] || c.ep; return eps.indexOf(e) >= 0 ? e : eps[0]; }
  function rxn(d, k) { return (d.rx && d.rx[k]) || k; }
  function ALIAS(d, k) { var s = find(d.same || [], function (x) { return x[0] === k; }); return s ? s[1] : k; }
  function aliasNote(d, k) { var s = find(d.same || [], function (x) { return x[0] === k; }); return s ? s[2] : null; }
  function seOf(e) { return e && e.lo != null && e.hi != null && e.lo > 0 ? (Math.log(e.hi) - Math.log(e.lo)) / (2 * 1.96) : null; }
  function defaultRef(d, c, ep) {
    var ts = trialsIn(d, c.k).filter(function (t) { return t.ep[ep] && t.ep[ep].hr != null; });
    if (c.ref && find(ts, function (t) { return t.id === c.ref; })) return c.ref;
    ts.sort(function (a, b) { return (b.np || 0) - (a.np || 0); });
    return ts.length ? ts[0].id : null;
  }
  function refOf(d, c, ep) {
    var r = st.ref[d.id + "/" + c.k + "/" + ep];
    var ok = r && find(trialsIn(d, c.k), function (t) { return t.id === r && t.ep[ep] && t.ep[ep].hr != null; });
    return ok ? r : defaultRef(d, c, ep);
  }
  /* 锚定间接比较：在这一格、这个终点的方案图上找 T.a 到 R.a 的最短路径，逐段 log HR 相加、方差相加（Bucher）。 */
  function indirect(d, c, ep, T, R) {
    var edges = trialsIn(d, c.k).filter(function (t) { return t.ep[ep] && t.ep[ep].hr != null; }).map(function (t) {
      return { t: t, a: ALIAS(d, t.a), c: ALIAS(d, t.c), l: Math.log(t.ep[ep].hr), se: seOf(t.ep[ep]) }; });
    var start = ALIAS(d, T.a), goal = ALIAS(d, R.a);
    if (start === goal) return { same: 1 };
    var prio = function (e) { return e.t.id === T.id ? 0 : e.t.id === R.id ? 1 : 2; };
    var prev = {}, seen = {}, q = [start]; seen[start] = 1;
    while (q.length) {
      var u = q.shift(); if (u === goal) break;
      edges.filter(function (e) { return e.a === u || e.c === u; }).sort(function (x, y) { return prio(x) - prio(y) || (y.t.np || 0) - (x.t.np || 0); })
        .forEach(function (e) { var v = e.a === u ? e.c : e.a; if (!seen[v]) { seen[v] = 1; prev[v] = { u: u, e: e }; q.push(v); } });
    }
    if (!seen[goal]) return null;
    var path = [], node = goal;
    while (node !== start) { path.unshift({ from: prev[node].u, to: node, e: prev[node].e }); node = prev[node].u; }
    var sum = 0, v = 0, ciok = true;
    path.forEach(function (p) { var s = (p.from === p.e.c && p.to === p.e.a) ? 1 : -1; sum += -s * p.e.l; if (p.e.se == null) ciok = false; else v += p.e.se * p.e.se; });
    return { k: path.length, hr: Math.exp(sum), lo: ciok ? Math.exp(sum - 1.96 * Math.sqrt(v)) : null, hi: ciok ? Math.exp(sum + 1.96 * Math.sqrt(v)) : null,
      path: path, via: path.slice(0, -1).map(function (p) { return p.to; }), trials: path.map(function (p) { return p.e.t; }) };
  }
  function popsOf(t) { return (t.pop || []).filter(function (x) { return x !== "中国"; }); }
  function rulesInd(d, c, ep, T, R, ind) {
    var out = [];
    if (!ind) return [["no", "这一格里找不到把两者连起来的随机试验（没有共同对照）"]];
    if (ind.same) return [["ok", "同一种方案（" + rxn(d, T.a) + "）的另一项试验"]];
    if (ind.k === 1) {
      out.push(["ok", "同一试验内直接比较（" + ind.trials[0].n + "）"]);
      if (seOf(ind.trials[0].ep[ep]) == null) out.push(["warn", "这项试验没有录到置信区间，只给点估计"]);
      return out;
    }
    if (ind.k === 2) out.push(["ok", "共同对照：" + rxn(d, ind.via[0])]);
    else if (ind.k === 3) out.push(["warn", "两步锚定：经过 " + ind.via.map(function (x) { return rxn(d, x); }).join(" 和 ")]);
    else out.push(["no", "要经过 " + (ind.k - 1) + " 个中间方案，链太长"]);
    var al = [T.a, T.c, R.a, R.c].map(function (x) { return aliasNote(d, x); }).filter(Boolean);
    if (al.length) out.push(["warn", al[0]]);
    if (ind.trials.some(function (t) { return seOf(t.ep[ep]) == null; })) out.push(["warn", "有一段没有置信区间，只给点估计"]);
    var pa = popsOf(T), pb = popsOf(R);
    var diff = pa.filter(function (x) { return pb.indexOf(x) < 0; }).concat(pb.filter(function (x) { return pa.indexOf(x) < 0; }));
    out.push(diff.length ? ["warn", "人群不同：" + (pa.join("、") || "不限") + " 对 " + (pb.join("、") || "不限")] : ["ok", "入组人群标注相同"]);
    var asia = function (t) { return /中国|亚洲/.test((t.region || "") + (t.pop || []).join("")); };
    if (asia(T) !== asia(R)) out.push(["warn", "一项只在中国或以亚洲为主，另一项是全球"]);
    if (ind.k === 2) {
      var cT = T.ep[ep] && T.ep[ep].c, cR = R.ep[ep] && R.ep[ep].c;
      if (cT && cR && Math.abs(cT - cR) / Math.min(cT, cR) > 0.25) out.push(["warn", "同一对照成绩差 " + f1(Math.abs(cT - cR)) + " 个月（" + fx(cT) + " 对 " + fx(cR) + "）：人群或年代不同"]);
    }
    if (T.epdef && R.epdef && T.epdef !== R.epdef) out.push(["warn", "主要终点定义不同"]);
    if (ep === "os" && [T, R].some(function (t) { return (t.flags || []).some(function (f) { return /交叉/.test(f); }); })) out.push(["warn", "有交叉用药，OS 差别会被稀释"]);
    if (T.year && R.year && Math.abs(T.year - R.year) >= 8) out.push(["warn", "两项试验相隔 " + Math.abs(T.year - R.year) + " 年，背景治疗不同"]);
    return out;
  }
  function vsRef(d, c, ep, t, R) {
    var e = t.ep[ep];
    if (!R) return { k: "none" };
    if (t.id === R.id) return { k: "ref" };
    if (!e || e.hr == null) return { k: "nohr" };
    var ind = indirect(d, c, ep, t, R), rs = rulesInd(d, c, ep, t, R, ind);
    return { k: ind && ind.same ? "same" : "ind", ind: ind, rs: rs, g: grade(rs) };
  }

  /* ---------- 证据墙：疾病页 ---------- */
  var HRMIN = 0.12, HRMAX = 2.2;
  function hrRange(ts, ep) {
    var lo = 1, hi = 1;
    ts.forEach(function (t) { var e = t.ep[ep]; if (!e || e.hr == null) return; lo = Math.min(lo, e.lo != null ? e.lo : e.hr); hi = Math.max(hi, e.hi != null ? e.hi : e.hr); });
    HRMIN = Math.max(0.08, lo / 1.25); HRMAX = Math.min(4, Math.max(1.25, hi * 1.2));
  }
  function hrTicks() { return [0.1, 0.2, 0.3, 0.5, 0.7, 1, 1.5, 2, 3].filter(function (v) { return v >= HRMIN && v <= HRMAX; }); }
  function hx(v) { return Math.max(0, Math.min(100, (Math.log(v) - Math.log(HRMIN)) / (Math.log(HRMAX) - Math.log(HRMIN)) * 100)); }
  function diseaseHead(d) {
    return '<header class="ev-dhead"><div><p class="ev-meta">' + esc((find(DATA.groups, function (g) { return g[0] === d.group; }) || [])[1] || "") + " · 证据截至 " + esc(d.asof) + '</p><h2 class="ev-dt">' + esc(d.n) + ' <span class="ev-en">' + esc(d.en || "") + "</span></h2>" +
      (d.intro ? '<p class="ev-intro">' + esc(d.intro) + "</p>" : "") + '</div><div class="ev-dlinks">' + (d.lk_dis ? '<a class="ev-lchip" href="' + esc(d.lk_dis) + '">在全景里看这个病</a>' : "") +
      (d.import ? '<a class="ev-lchip" href="../pyramid/">疾病金字塔</a>' : "") + "</div></header>";
  }
  function rulesFooter(d) {
    var wall = d.view === "wall";
    return '<details class="ev-how"><summary>怎么判断能不能比</summary><div>' + (wall ?
      "<p><b>随机试验之间</b>：同一试验内直接比；有共同对照就做一步锚定间接比较（Bucher：沿路径把 log HR 相加、方差相加），能比；要经过两个中间方案是两步锚定，打折比；找不到路径只看方向，不给数字。人群标注不同、中国或亚洲为主对全球、同一对照成绩差 25% 以上、终点定义不同、有交叉、相隔 8 年以上，都降一档。</p>" +
      (d.clues && d.clues.length ? "<p><b>单臂线索</b>：只和水位比；单臂对随机最多打折比，例数少于 15 或治疗线待核只看方向。漏斗用精确二项分布，原文没给区间的按 Wilson 法推算。</p>" : "") :
      "<p>同一估计口径、同一读数方式的数才放在一把尺上，缺数不补。逐条比、取最差一条：都是 III 期、读数周相近、人群和口径相同 → 能比；有一方 II 期、周数差得多、人群或终点定义不同、对照不是安慰剂、基线差得多 → 打折比；有一方是早期研究或周数差得太多 → 只看方向。同一试验内的头对头直接比。</p>") +
      "</div></details>";
  }
  function wallKpis(d, c, ep) {
    var ts = trialsIn(d, c.k), h = "";
    var withHr = ts.filter(function (t) { return t.ep[ep] && t.ep[ep].hr != null; });
    var best = withHr.slice().sort(function (a, b) { return a.ep[ep].hr - b.ep[ep].hr; })[0];
    var ctr = ts.filter(function (t) { return t.ep[ep] && t.ep[ep].c != null; }).map(function (t) { return t.ep[ep].c; });
    var R = find(ts, function (t) { return t.id === refOf(d, c, ep); });
    var cnt = { ok: 0, disc: 0, dir: 0 };
    ts.forEach(function (t) { var v = vsRef(d, c, ep, t, R); if (v.k === "ind") cnt[!v.ind ? "dir" : v.g]++; });
    var W = c.water;
    if (W) h += kpi(W.clue ? "参照（线索级）" : "水位 · " + esc(W.by.split("（")[0]), fx(W.orr), "% 缓解率", W.prev && W.os ? "上一代 → 现在的中位 OS" : "", "ev-kgold", W.prev && W.os ? miniPair(W.os, W.prev.os).replace("ev-c-a", "ev-c-ok") : miniBar(W.orr / 100, "a"));
    var nPh = pendIn(d, c.k).length, nCl = cluesIn(d, c.k).length;
    h += kpi("这一格的试验", ts.length + nPh + nCl, "项", "", "", miniStack([[ts.length, "a", "已读出的随机试验"], [nPh, "g3", "在跑的 III 期"], [nCl, "p2", "单臂线索"]]) + kleg([[ts.length, "a", "随机"], [nPh, "g3", "在跑"], [nCl, "p2", "线索"]]));
    if (best) h += kpi("最好的 · " + esc(best.n), (best.ep[ep].hr < 1 ? "风险↓ " : "风险↑ ") + Math.round(Math.abs(1 - best.ep[ep].hr) * 100), "%", esc(riskName(d, ep)), "ev-kblue", riskMeter(best.ep[ep]));
    if (ctr.length > 1) h += kpi("对照组" + esc(d.eps[ep]), fx(Math.min.apply(null, ctr)) + "–" + fx(Math.max.apply(null, ctr)), "月", "同一类对照，各试验差这么多", "", miniStrip(ctr, -1));
    if (R && ts.length > 1) h += kpi("和参照 " + esc(R.n) + " 比", "", "", "", "", miniStack([[cnt.ok, "ok", "能比 " + cnt.ok + " 项"], [cnt.disc, "disc", "打折比 " + cnt.disc + " 项"], [cnt.dir, "dir", "只看方向 " + cnt.dir + " 项"]]) + kleg([[cnt.ok, "ok", "能比"], [cnt.disc, "disc", "打折比"], [cnt.dir, "dir", "只看方向"]]));
    return '<div class="ev-kpis">' + h + "</div>";
  }
  function renderWall(d) {
    var c = curCell(d), el = $("main"), h = diseaseHead(d);
    if (d.cells.length > 1) h += '<div class="ev-cells">' + seg("cell", d.cells.map(function (x) { return [x.k, x.n, x.inset ? "空白" : trialsIn(d, x.k).length + (cluesIn(d, x.k).length ? " + " + cluesIn(d, x.k).length : "")]; }), c.k) + "</div>";
    if (c.inset) {
      el.innerHTML = h + '<section class="ev-card ev-empty"><h3>' + esc(c.n) + "</h3><p>" + esc(c.note) + '</p><p class="ev-cap">新标准出现就会长出新的格子；还没有为这群人设计的试验，谁先在这里登记，谁就占住下一个水位。</p></section>' + rulesFooter(d);
      bindWall(d, c, null); return;
    }
    var ep = curEp(d, c), eps = epsIn(d, c.k), ts = trialsIn(d, c.k), R = find(ts, function (t) { return t.id === refOf(d, c, ep); });
    hrRange(ts, ep);
    h += wallKpis(d, c, ep);
    if (c.note) h += '<p class="ev-lead">' + esc(c.note) + "</p>";
    if (ts.length) {
      var mx = 0; ts.forEach(function (t) { var e = t.ep[ep]; if (e) mx = Math.max(mx, e.v || 0, e.c || 0); });
      var refOpts = ts.filter(function (t) { return t.ep[ep] && t.ep[ep].hr != null; });
      h += '<section class="ev-sect"><h2 class="ev-st">随机对照 <span class="ev-en">Randomized trials</span></h2><article class="ev-card"><div class="ev-ch"><h3>' + esc(d.eps[ep] || "") + " · 风险比与中位数</h3>" +
        '<div class="ev-ctl">' + (eps.length > 1 ? seg("ep", eps.map(function (e) { return [e, d.eps[e]]; }), ep) : "") +
        (R && refOpts.length > 1 ? '<label class="ev-refsel">参照 <select data-ref="1">' + refOpts.map(function (t) { return '<option value="' + t.id + '"' + (t.id === R.id ? " selected" : "") + ">" + esc(t.n) + "</option>"; }).join("") + "</select></label>" : "") + "</div></div>" +
        '<div class="ev-fhead"><span>试验 · 试验组方案</span><span class="ev-fax">' + hrTicks().map(function (v) { return '<i class="' + (v === 0.3 || v === 0.7 || v === 1.5 ? "ev-minor" : "") + '" style="left:' + hx(v) + '%">' + v + "</i>"; }).join("") + '</span><span class="ev-lg"><b class="ev-lgA">试验组</b><b class="ev-lgC">对照</b> 中位（月）</span><span>对参照</span></div>';
      var groups = {};
      ts.forEach(function (t) { var g = ALIAS(d, t.c); (groups[g] = groups[g] || []).push(t); });
      Object.keys(groups).sort(function (a, b) { return groups[b].length - groups[a].length; }).forEach(function (g) {
        h += '<div class="ev-grp">对照：' + esc(rxn(d, g)) + "</div>";
        groups[g].sort(function (a, b) { var x = a.ep[ep] && a.ep[ep].hr, y = b.ep[ep] && b.ep[ep].hr; return (x == null) - (y == null) || (x || 9) - (y || 9); })
          .forEach(function (t) { h += forestRow(d, c, ep, t, R, mx); });
      });
      h += "</article></section>";
    }
    var pe = pendIn(d, c.k);
    if (pe.length) {
      h += '<section class="ev-sect"><h2 class="ev-st">III 期在跑 <span class="ev-en">Ongoing phase 3</span></h2><div class="ev-pgrid">';
      pe.forEach(function (t) {
        var fb = Object.keys(d.feeds || {}).filter(function (k) { return d.feeds[k][0] === t.id; });
        h += '<a class="ev-pc" href="' + hashFor(d.id, t.id) + '" data-t="' + t.id + '"><b>' + esc(t.n) + "</b><span>" + esc(t.drug) + " · " + esc(t.co) + "</span><span>对照：" + esc(t.ctrl || "未录") + "</span>" +
          (t.start ? "<em>" + (t.st === "plan" ? "宣布 " : "开始 ") + ym(t.start) + "</em>" : "") + (fb.length ? '<em class="ev-feedn">' + fb.length + " 条线索喂进来</em>" : "") + "</a>";
      });
      h += "</div></section>";
    }
    var cl = cluesIn(d, c.k).filter(function (x) { return x.r.ep && x.r.ep.orr; });
    if (cl.length && c.water) h += cluesSection(d, c, cl);
    el.innerHTML = h + rulesFooter(d);
    bindWall(d, c, ep); bindTips(el);
  }
  function medBar(v, mx, k) {
    if (v == null) return '<span class="ev-mb ev-mb' + k + '"><i style="width:0"></i><em>未达到</em></span>';
    return '<span class="ev-mb ev-mb' + k + '"><i style="width:' + Math.max(2, v / (mx || 1) * 100) + '%"></i><em>' + fx(v) + "</em></span>";
  }
  /* 右栏：和参照差多少，画成以中线为 0 的小条（右 = 好于参照） */
  function vsBar(f, g, label) {
    f = Math.max(-1, Math.min(1, f || 0));
    return '<span class="ev-vsr"><span class="ev-vsb"><i class="ev-zero"></i><i class="ev-c-' + g + '" style="' + (f >= 0 ? "left:50%" : "right:50%") + ";width:" + Math.max(3, Math.abs(f) * 50) + '%"></i></span><b>' + label + "</b></span>";
  }
  function forestRow(d, c, ep, t, R, mx) {
    var e = t.ep[ep], v = vsRef(d, c, ep, t, R), sigp = e && e.hi != null && e.hi < 1, h = "";
    h += '<a class="ev-frow' + (v.k === "ref" ? " ev-isref" : "") + '" href="' + hashFor(d.id, t.id) + '" data-t="' + t.id + '">';
    h += '<span class="ev-lab"><b>' + esc(t.n) + "</b><small>" + esc(rxn(d, t.a)) + (t.np ? " · " + nfmt(t.np) + " 例" : "") + (t.year ? " · " + t.year : "") + "</small></span>";
    h += '<span class="ev-trk"><i class="ev-one" style="left:' + hx(1) + '%"></i>';
    if (e && e.hr != null) {
      if (e.lo != null && e.hi != null) h += '<i class="ev-ci' + (sigp ? "" : " ev-ns") + '" style="left:' + hx(e.lo) + "%;width:" + (hx(e.hi) - hx(e.lo)) + '%"></i>';
      var sz = t.np ? Math.max(9, Math.min(17, Math.sqrt(t.np) / 2)) : 10;
      h += '<i class="ev-pt' + (sigp ? "" : " ev-ns") + '" style="left:' + hx(e.hr) + "%;width:" + sz + "px;height:" + sz + 'px"></i>';
      h += '<em class="ev-hrl" style="left:calc(' + hx(e.hi != null ? e.hi : e.hr) + '% + 8px)">' + f2(e.hr) + "</em>";
    } else h += '<em class="ev-na">' + (e ? "只有中位数" : "这个终点没有录到") + "</em>";
    h += "</span>";
    h += '<span class="ev-med">' + (e && (e.v != null || e.c != null) ? medBar(e.v, mx, "A") + medBar(e.c, mx, "C") : '<em class="ev-na">—</em>') + "</span>";
    var vs = "";
    if (v.k === "ref") vs = '<span class="ev-refchip">参照</span>';
    else if (v.k === "same") vs = '<span class="ev-dim">同一方案</span>';
    else if (v.k === "nohr") vs = '<span class="ev-dim">缺 HR</span>';
    else if (v.k === "ind") vs = (!v.ind || v.g === "dir" ? '<b class="ev-vdir">' + (v.ind ? (v.ind.hr < 1 ? "↓ 风险更低" : "↑ 风险更高") : "无共同对照") + "</b>" : vsBar(-Math.log(v.ind.hr) / Math.log(2.5), v.g, (v.ind.hr < 1 ? "风险↓ " : "风险↑ ") + Math.round(Math.abs(1 - v.ind.hr) * 100) + "%")) + gchip(v.ind ? v.g : "dir");
    h += '<span class="ev-vs">' + vs + "</span></a>";
    return h;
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
    if (k === b.hi && v > w) return { t: "edge", s: "在上边缘", d: k + "/" + n + " 例缓解，正好压在漏斗上沿", b: b };
    return { t: "in", s: "和" + wd + "分不开", d: k + "/" + n + " 例缓解，在漏斗里（" + b.lo + "–" + b.hi + " 例都可能只是偶然）", b: b };
  }
  function orrOf(r) { var o = r.ep && r.ep.orr; if (!o) return null; var lo = o.lo, hi = o.hi, est = 0; if (lo == null && r.n) { var w = wilson(o.v, r.n); lo = w[0]; hi = w[1]; est = 1; } return { v: o.v, lo: lo, hi: hi, est: est }; }
  function rulesClue(d, c, t, r) {
    var W = c.water, out = [];
    if (W.refId === t.id) return [["warn", "它就是这一格的参照：没有随机试验，只能拿它当尺"]];
    out.push(["warn", "单臂对随机试验的成绩：没有共同对照，是非锚定比较"]);
    if (W.clue) out.push(["warn", "这一格没有随机试验，参照本身是单臂线索"]);
    if (t.cov !== W.cov) out.push(["warn", "人群不同：这条是“" + t.cov + "”，水位来自" + W.cov]);
    var gl = readCells(t, r); if (gl.length > 1) out.push(["warn", "线数混在一起：" + gl.map(function (x) { return find(d.cells, function (cc) { return cc.k === x; }).n; }).join("、")]);
    if ((t.tags || []).some(function (x) { return /待核/.test(x); })) out.push(["no", "报道没写治疗线，放在这一格是待核的"]);
    if (r.n < 15) out.push(["no", "只有 " + r.n + " 例，区间太宽"]); else if (r.n < 30) out.push(["warn", r.n + " 例，例数少"]);
    if ((t.tags || []).some(function (x) { return /未确认/.test(x); }) || /未确认/.test(r.note || "")) out.push(["warn", "缓解率含未确认缓解"]);
    if (t.region === "中国") out.push(["warn", "只在中国入组"]);
    if (c.k === "g1" && /GnP|吉西他滨/.test((t.s || "") + t.n)) out.push(["warn", "背景化疗是吉西他滨 + 白蛋白紫杉醇：它自己在 NAPOLI 3 的缓解率是 36.2%，低于水位方案"]);
    out.push(["warn", "只比缓解率：替代终点，不等于生存获益"]);
    var o = orrOf(r); if (o) { var v = verdict(o.v, r.n, W.orr, W.clue ? "参照" : "水位"); out.push([v.t === "up" ? "ok" : "warn", "漏斗：" + v.d]); }
    return out;
  }
  function cluesSection(d, c, cl) {
    var W = c.water, wd = W.clue ? "参照" : "水位";
    var rows = cl.slice().sort(st.sort === "n" ? function (a, b) { return (b.r.n || 0) - (a.r.n || 0); } : st.sort === "v" ? function (a, b) { return b.r.ep.orr.v - a.r.ep.orr.v; } : function (a, b) { return b.r.t - a.r.t; });
    var h = '<section class="ev-sect"><h2 class="ev-st">早期线索 <span class="ev-en">Single-arm signals</span></h2><div class="ev-two"><article class="ev-card"><div class="ev-ch"><h3>缓解率 · 对' + wd + " " + fx(W.orr) + '%</h3><div class="ev-ctl">' + seg("sort", [["n", "按例数"], ["v", "按缓解率"], ["t", "按时间"]], st.sort) + "</div></div>";
    h += '<div class="ev-chead"><span></span><span class="ev-cax">' + [0, 25, 50, 75, 100].map(function (v) { return '<i style="left:' + v + '%">' + v + "</i>"; }).join("") + "</span><span></span></div>";
    rows.forEach(function (x) {
      var t = x.t, r = x.r, o = orrOf(r), v = verdict(o.v, r.n, W.orr, wd), g = grade(rulesClue(d, c, t, r)), last = x.hist.length ? orrOf(x.hist[x.hist.length - 1]) : null, isRef = W.refId === t.id;
      h += '<a class="ev-crow" href="' + hashFor(d.id, t.id) + '" data-t="' + t.id + '"><span class="ev-lab"><b>' + esc(t.s) + "</b><small>" + esc(t.co) + " · " + r.n + " 例" + (t.region === "中国" ? " · 中国" : "") + "</small></span>" +
        '<span class="ev-ctrk"><i class="ev-bd" style="left:' + v.b.plo + "%;width:" + (v.b.phi - v.b.plo) + '%"></i><i class="ev-wv' + (W.clue ? " ev-dash" : "") + '" style="left:' + W.orr + '%"></i>' +
        (o.lo != null ? '<i class="ev-cci' + (o.est ? " ev-est" : "") + '" style="left:' + o.lo + "%;width:" + (o.hi - o.lo) + '%"></i>' : "") +
        (last ? '<i class="ev-gh" style="left:' + last.v + '%"></i>' : "") + '<i class="ev-dm ev-' + v.t + '" style="left:' + o.v + '%"></i><em style="left:calc(' + o.v + '% + 10px)">' + fx(o.v) + "</em></span>" +
        '<span class="ev-vs">' + (isRef ? '<span class="ev-refchip">参照</span>' : '<b class="ev-v' + v.t + '">' + v.s + "</b>" + gchip(g)) + "</span></a>";
    });
    var up = rows.filter(function (x) { return x.t.id !== W.refId && verdict(orrOf(x.r).v, x.r.n, W.orr, wd).t === "up"; });
    h += '<p class="ev-cap">' + (up.length ? up.length + " 条在统计上高过" + wd + "：" + up.map(function (x) { return esc(x.t.s); }).join("、") : "没有一条在统计上高过" + wd) + "。单臂对随机最多打折比。</p></article>";
    h += '<article class="ev-card"><div class="ev-ch"><h3>漏斗 · 缓解率 × 例数</h3></div><div class="ev-fun" data-fun="1"></div><p class="ev-cap">灰带：真实缓解率若等于' + wd + "，这个例数下 95% 会落在里面。</p></article></div></section>";
    return h;
  }
  function bindLinks(el, d) {
    el.querySelectorAll("[data-t]").forEach(function (a) { a.onclick = function (e) { if (e.metaKey || e.ctrlKey || e.shiftKey) return; e.preventDefault(); hideTip(); go(d.id, a.dataset.t, true); }; });
  }
  function bindWall(d, c, ep) {
    var el = $("main");
    el.querySelectorAll("[data-seg]").forEach(function (s) {
      s.onclick = function (e) { var b = e.target.closest("button"); if (!b) return;
        if (s.dataset.seg === "cell") { st.cell[d.id] = b.dataset.v; go(d.id, null, false); return; }
        if (s.dataset.seg === "ep") st.ep[d.id + "/" + c.k] = b.dataset.v; else if (s.dataset.seg === "sort") st.sort = b.dataset.v;
        renderAll(); };
    });
    var rs = el.querySelector("[data-ref]"); if (rs) rs.onchange = function () { st.ref[d.id + "/" + c.k + "/" + ep] = rs.value; renderAll(); };
    bindLinks(el, d);
    el.querySelectorAll(".ev-frow").forEach(function (x) {
      var t = itemOf(d, x.dataset.t), e = t.ep[ep];
      hoverTip(x, function () { return "<b>" + esc(t.n) + "</b><br>" + esc(rxn(d, t.a)) + " 对 " + esc(rxn(d, t.c)) + "<br>" + esc(d.eps[ep]) + "：" + (e ? (e.v != null ? fx(e.v) : "未达到") + " 对 " + fx(e.c) + " 月" + (e.hr != null ? "，HR " + f2(e.hr) + (e.lo != null ? "（" + f2(e.lo) + "–" + f2(e.hi) + "）" : "") : "") : "未录") + "<br><small>点开看完整数据</small>"; });
    });
    var fun = el.querySelector("[data-fun]");
    if (fun) renderFunnel(fun, d, c, cluesIn(d, c.k).filter(function (x) { return x.r.ep && x.r.ep.orr; }));
  }
  function textW(t) { var w = 0; for (var i = 0; i < t.length; i++) w += t.charCodeAt(i) > 255 ? 12 : 6.6; return w; }
  function placeLabels(pts, W0, H0, mg, label, color) {
    var placed = [], h = "";
    pts.forEach(function (p) {
      var t = label(p), w = textW(t);
      var cand = [[p.cx + 11, p.cy + 4, "start"], [p.cx - 11, p.cy + 4, "end"], [p.cx - w / 2, p.cy - 12, "start"], [p.cx - w / 2, p.cy + 20, "start"]];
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
    var mg = { l: 40, r: 14, t: 16, b: 30 }, n0 = 5, n1 = 120;
    var X = function (n) { return mg.l + (Math.log(n) - Math.log(n0)) / (Math.log(n1) - Math.log(n0)) * (Wd - mg.l - mg.r); }, Y = function (v) { return mg.t + (100 - v) / 100 * (Hh - mg.t - mg.b); };
    var h = "";
    [0, 25, 50, 75, 100].forEach(function (t) { h += '<line x1="' + mg.l + '" x2="' + (Wd - mg.r) + '" y1="' + Y(t) + '" y2="' + Y(t) + '" class="ev-grid"/><text class="ev-ax" x="' + (mg.l - 8) + '" y="' + (Y(t) + 4) + '" text-anchor="end">' + t + "</text>"; });
    [5, 10, 20, 50, 100].forEach(function (n) { h += '<text class="ev-ax" x="' + X(n) + '" y="' + (Hh - mg.b + 18) + '" text-anchor="middle">' + n + " 例</text>"; });
    var U = [], D = [];
    for (var n = n0; n <= n1; n++) { var b = band(W.orr, n); U.push([X(n), Y(b.phi)]); D.push([X(n), Y(b.plo)]); }
    var pth = function (a) { return a.map(function (p, i) { return (i ? "L" : "M") + p[0].toFixed(1) + "," + p[1].toFixed(1); }).join(""); };
    h += '<path d="' + pth(U) + "L" + pth(D.slice().reverse()).slice(1) + 'Z" class="ev-funband"/>';
    h += '<line x1="' + mg.l + '" x2="' + (Wd - mg.r) + '" y1="' + Y(W.orr) + '" y2="' + Y(W.orr) + '" class="ev-wline' + (W.clue ? " ev-dash" : "") + '"/><text x="' + (Wd - mg.r - 2) + '" y="' + (Y(W.orr) - 6) + '" text-anchor="end" class="ev-wlab">' + (W.clue ? "参照 " : "水位 ") + fx(W.orr) + "%</text>";
    var pts = rows.map(function (x) { var o = orrOf(x.r); return { x: x, o: o, v: verdict(o.v, x.r.n, W.orr, "水位"), cx: X(Math.min(n1, Math.max(n0, x.r.n))), cy: Y(o.v) }; });
    for (var i = 0; i < pts.length; i++) for (var j = 0; j < i; j++) if (Math.hypot(pts[i].cx - pts[j].cx, pts[i].cy - pts[j].cy) < 10) { pts[i].cx += 5; pts[j].cx -= 5; }
    pts.forEach(function (p) { h += '<circle cx="' + p.cx + '" cy="' + p.cy + '" r="6.5" class="ev-fdot ev-' + p.v.t + '"/>'; });
    h += placeLabels(pts, Wd, Hh, mg, function (p) { return p.x.t.s; }, function () { return "var(--cds-text-secondary)"; });
    box.innerHTML = '<svg role="img" aria-label="漏斗图">' + h + "</svg>";
    box.onmousemove = function (e) { var rc = box.getBoundingClientRect(), x = e.clientX - rc.left, y = e.clientY - rc.top, best = null, bd = 20;
      pts.forEach(function (p) { var dd = Math.hypot(p.cx - x, p.cy - y); if (dd < bd) { bd = dd; best = p; } });
      if (best) { showTip("<b>" + esc(best.x.t.n) + "</b><br>" + fx(best.o.v) + "%（" + best.x.r.n + " 例）<br>" + esc(best.v.d), e.clientX, e.clientY); box.style.cursor = "pointer"; box._h = best; }
      else { hideTip(); box.style.cursor = ""; box._h = null; } };
    box.onmouseleave = hideTip;
    box.onclick = function () { if (box._h) go(d.id, box._h.x.t.id, true); };
  }

  /* ================================================================
     同口径比较台
     ================================================================ */
  function epsFor(d, pop) {
    var have = {};
    (d.rows || []).forEach(function (r) { if (r.pop !== pop) return; Object.keys(r.v || {}).concat(Object.keys(r.adj || {}), Object.keys(r.unk || {})).forEach(function (e) { have[e] = 1; }); });
    var e = Object.keys(d.eps).filter(function (k) { return have[k]; });
    return e.length ? e : Object.keys(d.eps);
  }
  function bs(d) {
    if (!st.b[d.id]) st.b[d.id] = { est: Object.keys(d.ests)[0], rd: "adj", pop: Object.keys(d.pops)[0], ep: null, L: { reg: 1, clue: 1, h2h: 1 }, ref: JSON.parse(JSON.stringify(d.ref)), audit: false };
    var b = st.b[d.id], eps = epsFor(d, b.pop);
    if (!b.ep || eps.indexOf(b.ep) < 0) b.ep = eps[0];
    return b;
  }
  function bval(d, r, est, rd, ep) {
    var b = bs(d); est = est || b.est; rd = rd || b.rd; ep = ep || b.ep;
    var E = d.eps[ep] || {}, EN = d.ests[est] || "";
    if (r.unk && r.unk[ep]) return { miss: "公告没写估计口径" };
    var a = r.v && r.v[ep] && r.v[ep][est], adj = r.adj && r.adj[ep] && r.adj[ep][est], ci = r.ci && r.ci[ep] && r.ci[ep][est];
    if (rd === "raw") {
      if (a && a[0] != null) return { v: a[0], kind: "原文" };
      if (adj != null) return { miss: "只公布了差值，没有两组原值" };
      return { miss: EN + "未公布" };
    }
    if (adj != null) return { v: adj, kind: "原文差值", ci: ci };
    if (a && a[0] != null && a[1] != null) {
      var v = Math.round((E.low ? a[1] - a[0] : a[0] - a[1]) * 100) / 100;
      return { v: v, kind: "两组相减", calc: 1, ci: ci, f: E.low ? fx(a[1]) + " − " + fx(a[0]) + " = " + fx(v) : fx(a[0]) + " − " + (a[1] < 0 ? "(" + fx(a[1]) + ")" : fx(a[1])) + " = " + fx(v) };
    }
    if (a && a[0] != null) return { miss: "对照组未公布，扣不了" };
    return { miss: EN + "未公布" };
  }
  function PH(r) { return r.ph === "3" ? 3 : r.ph === "2" ? 2 : 1; }
  var LAYER = { reg: "注册性 III 期", clue: "线索 · II 期及更早" };
  function brules(d, r, f) {
    var b = bs(d), out = [], p = Math.min(PH(r), PH(f)), wk = d.wk || [8, 24];
    out.push(p === 3 ? ["ok", "两边都是 III 期"] : p === 2 ? ["warn", "有一方是 II 期：剂量组小、多为探索"] : ["no", "有一方是 I/II 期早期研究"]);
    var dw = Math.abs(r.wk - f.wk);
    out.push(dw <= wk[0] ? ["ok", "读数周相近（" + r.wk + " 对 " + f.wk + " 周）"] : dw <= wk[1] ? ["warn", "读数周差 " + dw + " 周（" + r.wk + " 对 " + f.wk + "）"] : ["no", "读数周差 " + dw + " 周（" + r.wk + " 对 " + f.wk + "）"]);
    var pd = [], pa = r.popdef || r.comorb || "", pf = f.popdef || f.comorb || "";
    if (r.reg !== f.reg) pd.push("一方只在中国入组");
    if (pa !== pf) pd.push("入组人群不同（" + (pa || "一般人群") + " 对 " + (pf || "一般人群") + "）");
    out.push(pd.length ? ["warn", pd.join("；")] : ["ok", "人群定义相同"]);
    if ((r.ctrl || "") !== (f.ctrl || "")) out.push(["warn", "对照不同：" + (r.ctrl || "安慰剂") + " 对 " + (f.ctrl || "安慰剂")]);
    if ((r.epdef || "") !== (f.epdef || "")) out.push(["warn", "终点口径不同：" + (r.epdef || "标准定义") + " 对 " + (f.epdef || "标准定义")]);
    out.push(r.approx || f.approx ? ["warn", "估计口径是近似对应"] : ["ok", "估计口径相同（" + d.ests[b.est] + "）"]);
    if (d.base) {
      var k = d.base.k;
      if (r[k] != null && f[k] != null) { var db = Math.abs(r[k] - f[k]); out.push(db > d.base.tol ? ["warn", d.base.n + "差 " + f1(db) + "（" + fx(r[k]) + " 对 " + fx(f[k]) + "）"] : ["ok", d.base.n + "相近（" + fx(r[k]) + " 对 " + fx(f[k]) + "）"]); }
    }
    if (b.rd === "raw") {
      var pb = function (x) { var a = x.v && x.v[b.ep] && x.v[b.ep][b.est]; return a && a[1] != null ? a[1] : null; }, qa = pb(r), qf = pb(f);
      if (qa == null || qf == null) out.push(["warn", "较基线没扣对照，对照组数据不全"]);
      else { var dq = Math.abs(qa - qf); out.push(dq > 1.5 ? ["warn", "较基线没扣对照，两边对照组相差 " + f1(dq)] : ["ok", "两边对照组相近（差 " + f1(dq) + "）"]); }
    }
    var sh = function (x, y) { return x.plateau === false && x.wk < y.wk; };
    if (sh(r, f) || sh(f, r)) out.push(["warn", (sh(r, f) ? r.tn : f.tn) + " 读数时还没到平台、周数又更短，会低估"]);
    return out;
  }
  function boardState(d) {
    var b = bs(d), E = d.eps[b.ep], f = find(d.rows, function (r) { return r.id === b.ref[b.pop]; });
    if (f && (f.pop !== b.pop || bval(d, f).miss)) {
      f = (d.rows || []).filter(function (r) { return r.pop === b.pop && !bval(d, r).miss; }).sort(function (x, y) { return PH(y) - PH(x) || (y.n || 0) - (x.n || 0); })[0] || null;
    }
    var vis = (d.rows || []).filter(function (r) { return r.pop === b.pop && b.L[r.layer]; }), has = [], miss = [];
    vis.forEach(function (r) { var v = bval(d, r); (v.miss ? miss : has).push([r, v]); });
    return { b: b, E: E, f: f, fv: f ? bval(d, f) : { miss: 1 }, has: has, miss: miss };
  }
  function boardKpis(d, S) {
    var h = "", top = S.has.slice().sort(function (a, b) { return S.b.rd === "raw" && S.E.low ? a[1].v - b[1].v : b[1].v - a[1].v; })[0], unit = S.b.rd === "adj" ? S.E.adj : S.E.unit;
    var n3 = S.has.filter(function (x) { return PH(x[0]) === 3; }).length;
    var neg = S.has.filter(function (x) { return x[0].met === false; });
    h += kpi("这把尺上", S.has.length, "项", "", "", miniStack([[n3 - neg.filter(function (x) { return PH(x[0]) === 3; }).length, "a", "III 期"], [S.has.length - n3 - neg.filter(function (x) { return PH(x[0]) !== 3; }).length, "p2", "早期"], [neg.length, "fail", "未达主要终点"], [S.miss.length, "dir", "缺数没画"]]) + kleg([[1, "a", "III 期"], [S.has.length - n3, "p2", "早期"], [neg.length, "fail", "未达终点"], [S.miss.length, "dir", "缺数"]]));
    var vmax = top ? Math.max(Math.abs(top[1].v), S.fv.miss ? 0 : Math.abs(S.fv.v)) || 1 : 1;
    if (top) h += kpi((S.b.rd === "raw" && S.E.low ? "最少 · " : "最高 · ") + esc(top[0].tn), fx(top[1].v), esc(unit), esc(top[0].dn), "ev-kblue", miniBar(Math.abs(top[1].v) / vmax, PH(top[0]) === 3 ? "a" : "p2"));
    if (S.f && !S.fv.miss) h += kpi("参照 · " + esc(S.f.tn), fx(S.fv.v), esc(unit), esc(S.f.dn), "ev-kgold", miniBar(Math.abs(S.fv.v) / vmax, "ref"));
    return '<div class="ev-kpis">' + h + "</div>";
  }
  function renderBoard(d) {
    var S = boardState(d), b = S.b, E = S.E, el = $("main"), h = diseaseHead(d);
    var popKeys = Object.keys(d.pops), estKeys = Object.keys(d.ests), epKeys = epsFor(d, b.pop);
    if (popKeys.length > 1) h += '<div class="ev-cells">' + seg("pop", popKeys.map(function (k) { return [k, d.pops[k], d.rows.filter(function (r) { return r.pop === k; }).length]; }), b.pop) + "</div>";
    h += boardKpis(d, S);
    var raw = b.rd === "raw", unit = raw ? E.unit : E.adj, max = raw && E.rmax ? E.rmax : E.max, step = raw && E.rmax ? (E.rmax > 10 ? Math.round(E.rmax / 4) : E.rmax / 4) : E.step;
    var lo = 0;
    S.has.forEach(function (x) { var v = x[1]; lo = Math.min(lo, v.v, v.ci ? v.ci[0] : 0); max = Math.max(max, v.ci ? v.ci[1] : v.v); });
    if (lo < 0) lo = -Math.ceil(-lo / step) * step;
    max = Math.ceil(max / step - 1e-9) * step;
    var px = function (v) { return Math.max(0, Math.min(100, (v - lo) / (max - lo) * 100)); };
    var ticks = []; for (var t = lo; t <= max + 1e-9; t += step) ticks.push(Math.round(t * 100) / 100);
    h += '<section class="ev-sect"><h2 class="ev-st">' + esc(E.n) + ' <span class="ev-en">' + (raw ? "较基线" : E.low ? "比对照少恶化" : "扣除对照") + "</span></h2><article class=\"ev-card\"><div class=\"ev-ch\"><h3>" + esc(d.pops[b.pop]) + '</h3><div class="ev-ctl">' +
      (epKeys.length > 1 ? seg("ep", epKeys.map(function (k) { return [k, d.eps[k].n]; }), b.ep) : "") +
      (estKeys.length > 1 ? seg("est", estKeys.map(function (k) { return [k, d.ests[k]]; }), b.est) : "") +
      seg("rd", [["adj", E.low ? "比对照少恶化" : "扣除对照"], ["raw", "较基线"]], b.rd) +
      '<div class="ev-seg" data-layers="1">' + [["reg", "III 期"], ["clue", "早期"], ["h2h", "头对头"]].filter(function (x) { return x[0] !== "h2h" || (d.h2h || []).length; }).map(function (x) { return '<button type="button" data-v="' + x[0] + '" aria-pressed="' + !!b.L[x[0]] + '">' + x[1] + "</button>"; }).join("") + "</div>" +
      (d.audit ? '<button type="button" class="ev-btn" data-audit="1" aria-pressed="' + b.audit + '">' + esc(d.audit.t) + "</button>" : "") + "</div></div>";
    if (d.audit && b.audit) h += auditHtml(d);
    h += '<div class="ev-bhead"><span>' + esc(unit) + (E.low && raw ? "（越低越好）" : "") + '</span><span class="ev-bax">' + ticks.map(function (v) { return '<i style="left:' + px(v) + '%">' + v + "</i>"; }).join("") + "</span><span>比参照</span></div>";
    ["reg", "clue"].forEach(function (L) {
      if (!b.L[L]) return;
      var g = S.has.filter(function (x) { return x[0].layer === L; }).sort(function (a, c) { return raw && E.low ? a[1].v - c[1].v : c[1].v - a[1].v; });
      if (!g.length) return;
      h += '<div class="ev-grp">' + LAYER[L] + "</div>";
      g.forEach(function (x) { h += boardRow(d, x[0], x[1], S, px, lo); });
    });
    if (b.L.h2h && (d.h2h || []).length) {
      var hh = "";
      d.h2h.filter(function (x) { return x.pop === b.pop; }).forEach(function (x) {
        var a = x.v[b.ep] && x.v[b.ep][b.est];
        if (!a) { S.miss.push([{ id: x.id, tn: x.tn, dn: x.sa + " 对 " + x.sb }, { miss: "头对头的" + d.ests[b.est] + "未录" }]); return; }
        hh += '<a class="ev-brow ev-h2h" href="' + hashFor(d.id, x.id) + '" data-t="' + x.id + '"><span class="ev-lab"><b>' + esc(x.sa) + " 对 " + esc(x.sb) + "</b><small>" + esc(x.tn) + " · 第 " + x.wk + " 周</small></span>" +
          '<span class="ev-btrk"><i class="ev-lnk" style="left:' + Math.min(px(a[0]), px(a[1])) + "%;width:" + Math.abs(px(a[0]) - px(a[1])) + '%"></i><i class="ev-h2" style="left:' + px(a[0]) + '%"></i><i class="ev-h2 ev-b" style="left:' + px(a[1]) + '%"></i><em style="left:calc(' + px(Math.max(a[0], a[1])) + '% + 10px)">' + fx(a[0]) + " / " + fx(a[1]) + "</em></span>" +
          '<span class="ev-vs"><b>' + sg(a[0] - a[1]) + "</b>" + gchip("ok", "直接比") + "</span></a>";
      });
      if (hh) h += '<div class="ev-grp">头对头 · 同一试验内两组（较基线）</div>' + hh;
    }
    if (S.miss.length) h += '<details class="ev-miss"><summary>这把尺上没有画的 ' + S.miss.length + " 项（缺数不补）</summary><ul>" + S.miss.map(function (x) { return '<li><a href="' + hashFor(d.id, x[0].id) + '" data-t="' + esc(x[0].id) + '"><b>' + esc(x[0].tn) + "</b> " + esc(x[0].dn) + "</a>：" + esc(x[1].miss) + "</li>"; }).join("") + "</ul></details>";
    h += "</article></section>";
    h += '<section class="ev-sect"><h2 class="ev-st">读数周 × ' + esc(E.n) + ' <span class="ev-en">Readout week</span></h2><article class="ev-card"><div class="ev-scat" data-scat="1"></div><div class="ev-scap" data-cap="1"></div></article></section>';
    el.innerHTML = h + rulesFooter(d);
    bindBoard(d, S); bindTips(el);
  }
  function boardRow(d, r, v, S, px, lo) {
    var f = S.f, isRef = f && r.id === f.id, vs = "";
    if (isRef) vs = '<span class="ev-refchip">参照</span>';
    else if (!f || S.fv.miss) vs = '<span class="ev-dim">参照缺数</span>';
    else { var rs = brules(d, r, f), g = grade(rs), dv = S.b.rd === "raw" && S.E.low ? S.fv.v - v.v : v.v - S.fv.v;
      if (S._vm == null) { S._vm = 0; S.has.forEach(function (x) { S._vm = Math.max(S._vm, Math.abs(x[1].v - S.fv.v)); }); }
      vs = (g === "dir" ? '<b class="ev-vdir">' + (dv > 0 ? "↑ 好于参照" : dv < 0 ? "↓ 不如参照" : "持平") + "</b>" : vsBar(dv / (S._vm || 1), g, sg(dv))) + gchip(g); }
    var x0 = px(Math.min(0, v.v)), x1 = px(Math.max(0, v.v));
    var tags = []; if (r.reg === "cn") tags.push("中国"); if (r.popdef || r.comorb) tags.push(r.popdef || r.comorb); if (r.ctrl) tags.push("对照非安慰剂"); if (r.met === false) tags.push("未达主要终点");
    return '<a class="ev-brow' + (isRef ? " ev-isref" : "") + '" href="' + hashFor(d.id, r.id) + '" data-t="' + r.id + '"><span class="ev-lab"><b>' + esc(r.dn) + "</b><small>" + esc(r.tn) + " · 第 " + r.wk + " 周" + (r.n ? " · " + nfmt(r.n) + " 例" : "") + "</small>" +
      (tags.length ? '<span class="ev-tags">' + tags.map(function (t) { return '<i class="' + (t === "未达主要终点" ? "ev-tbad" : "") + '">' + esc(t) + "</i>"; }).join("") + "</span>" : "") + "</span>" +
      '<span class="ev-btrk">' + (lo < 0 ? '<i class="ev-zero" style="left:' + px(0) + '%"></i>' : "") + '<i class="ev-bar ev-p' + PH(r) + (r.met === false ? " ev-fail" : "") + '" style="left:' + x0 + "%;width:" + Math.max(0.6, x1 - x0) + '%"></i>' +
      (v.ci ? '<i class="ev-bci" style="left:' + px(v.ci[0]) + "%;width:" + (px(v.ci[1]) - px(v.ci[0])) + '%"></i>' : "") +
      (f && !S.fv.miss ? '<i class="ev-rl" style="left:' + px(S.fv.v) + '%"></i>' : "") +
      '<em style="left:calc(' + px(Math.max(v.v, v.ci ? v.ci[1] : v.v)) + '% + 8px)">' + fx(v.v) + "</em></span>" +
      '<span class="ev-vs">' + vs + "</span></a>";
  }
  function auditHtml(d) {
    var A = d.audit, rows = A.pick.map(function (p) {
      var r = find(d.rows, function (x) { return x.id === p[0]; }), e = bval(d, r, "ee", "adj", "wl"), t = bval(d, r, "tp", "adj", "wl"), ok = !e.miss && Math.abs(e.v - p[1]) < 0.05;
      return "<tr><td><b>" + esc(r.tn) + "</b><small class=\"ev-tn\">" + esc(p[2] === r.sn ? r.dn : p[2] + " · " + r.dn) + "</small></td><td>" + fx(p[1]) + '</td><td class="' + (ok ? "ev-okc" : "") + '">' + (ok ? "✓ " : "") + (e.miss ? esc(e.miss) : fx(e.v)) + "</td><td>" + (t.miss ? "—" : fx(t.v)) + "</td><td>" + r.wk + "</td><td>" + (r.ph === "3" ? "III" : "II") + "</td></tr>";
    }).join("");
    var g = function (id) { var r = find(d.rows, function (x) { return x.id === id; }); return { r: r, e: bval(d, r, "ee", "adj", "wl").v, t: bval(d, r, "tp", "adj", "wl").v }; };
    var a = g(A.pick[0][0]), c = g(A.pick[1][0]), s = g(A.pick[2][0]);
    return '<div class="ev-audit"><p><b>三个数字都对得上原文。</b>差别在口径：都取最高剂量、都用效力估计、各用自己的终点周。换成治疗方案估计，' + esc(a.r.sn) + "领先" + esc(s.r.sn) + "从 " + f1(a.e - s.e) + " 缩到 " + f1(a.t - s.t) + " 个百分点，" + esc(c.r.sn) + "从 " + f1(c.e - s.e) + " 缩到 " + f1(c.t - s.t) + '。<a href="' + esc(d.src[A.src][1]) + '" target="_blank" rel="noopener">原图</a></p><div class="ev-scroll"><table class="ev-tbl"><tr><th>试验</th><th>它写的</th><th>原文（效力估计）</th><th>治疗方案估计</th><th>周</th><th>期</th></tr>' + rows + "</table></div></div>";
  }
  function bindBoard(d, S) {
    var b = S.b, el = $("main");
    el.querySelectorAll("[data-seg]").forEach(function (s) { s.onclick = function (e) { var x = e.target.closest("button"); if (!x) return; b[s.dataset.seg] = x.dataset.v; renderAll(); }; });
    var ly = el.querySelector("[data-layers]"); if (ly) ly.onclick = function (e) { var x = e.target.closest("button"); if (!x) return; b.L[x.dataset.v] = b.L[x.dataset.v] ? 0 : 1; renderAll(); };
    var au = el.querySelector("[data-audit]"); if (au) au.onclick = function () { b.audit = !b.audit; if (b.audit) { b.est = "ee"; b.rd = "adj"; b.pop = Object.keys(d.pops)[0]; b.ep = "wl"; b.ref[b.pop] = d.audit.pick[2][0]; b.L = { reg: 1, clue: 1, h2h: 1 }; } renderAll(); };
    bindLinks(el, d);
    el.querySelectorAll(".ev-brow[data-t]").forEach(function (x) {
      var r = find(d.rows, function (y) { return y.id === x.dataset.t; }); if (!r) return;
      hoverTip(x, function () { var v = bval(d, r); return "<b>" + esc(r.dn) + "</b> · " + esc(r.tn) + "<br>" + (v.miss ? esc(v.miss) : fx(v.v) + " " + esc(b.rd === "adj" ? S.E.adj : S.E.unit) + "（" + v.kind + (v.ci ? "，95% 区间 " + fx(v.ci[0]) + " 至 " + fx(v.ci[1]) : "") + "）") + "<br><small>点开看完整数据</small>"; });
    });
    var sc = el.querySelector("[data-scat]"); if (sc) renderScatter(sc, d, S);
  }
  function renderScatter(box, d, S) {
    var b = S.b, E = S.E, W0 = box.clientWidth, H0 = box.clientHeight; if (!W0) return;
    var pts0 = S.has.map(function (x) { return { r: x[0], v: x[1] }; });
    if (!pts0.length) { box.innerHTML = ""; return; }
    var wks = pts0.map(function (p) { return p.r.wk; });
    var span = Math.max.apply(null, wks) - Math.min.apply(null, wks), stp = span > 40 ? 10 : span > 12 ? 4 : 1;
    var x0 = Math.max(0, Math.floor((Math.min.apply(null, wks) - stp) / stp) * stp), x1 = Math.ceil((Math.max.apply(null, wks) + stp) / stp) * stp;
    var raw = b.rd === "raw", vals = pts0.map(function (p) { return p.v.v; }), ystep = raw && E.rmax ? (E.rmax > 10 ? Math.round(E.rmax / 4) : E.rmax / 4) : E.step;
    var ymax = Math.ceil(Math.max(raw && E.rmax ? E.rmax : E.max, Math.max.apply(null, vals)) / ystep - 1e-9) * ystep, ymin = Math.min(0, Math.min.apply(null, vals));
    ymin = ymin < 0 ? -Math.ceil(-ymin / ystep) * ystep : 0;
    var mg = { l: 44, r: 16, t: 16, b: 34 };
    var X = function (v) { return mg.l + (v - x0) / (x1 - x0 || 1) * (W0 - mg.l - mg.r); }, Y = function (v) { return mg.t + (ymax - v) / (ymax - ymin || 1) * (H0 - mg.t - mg.b); };
    var h = '<defs><marker id="ev-ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0L10,5L0,10z" fill="var(--cds-text-secondary)"/></marker></defs>';
    for (var t = ymin; t <= ymax + 1e-9; t += ystep) h += '<line x1="' + mg.l + '" x2="' + (W0 - mg.r) + '" y1="' + Y(t) + '" y2="' + Y(t) + '" class="ev-grid"/><text class="ev-ax" x="' + (mg.l - 8) + '" y="' + (Y(t) + 4) + '" text-anchor="end">' + (Math.round(t * 100) / 100) + "</text>";
    for (var w = x0; w <= x1; w += stp) h += '<text class="ev-ax" x="' + X(w) + '" y="' + (H0 - mg.b + 18) + '" text-anchor="middle">' + w + "</text>";
    h += '<text class="ev-ax" x="' + (W0 - mg.r) + '" y="' + (H0 - 2) + '" text-anchor="end">读数周</text>';
    if (S.f && !S.fv.miss) h += '<line x1="' + mg.l + '" x2="' + (W0 - mg.r) + '" y1="' + Y(S.fv.v) + '" y2="' + Y(S.fv.v) + '" class="ev-wline ev-dash"/>';
    var pos = pts0.map(function (p) { return { r: p.r, v: p.v, cx: X(p.r.wk), cy: Y(p.v.v) }; });
    for (var i = 0; i < pos.length; i++) for (var j = 0; j < i; j++) if (Math.hypot(pos[i].cx - pos[j].cx, pos[i].cy - pos[j].cy) < 10) { pos[i].cx += 5; pos[j].cx -= 5; }
    var cap = [];
    (d.links || []).forEach(function (l) {
      var pa = find(pos, function (p) { return p.r.id === l[0]; }), pb = find(pos, function (p) { return p.r.id === l[1]; });
      if (!pa || !pb) return;
      var L2 = Math.hypot(pb.cx - pa.cx, pb.cy - pa.cy) || 1, ux = (pb.cx - pa.cx) / L2, uy = (pb.cy - pa.cy) / L2;
      h += '<path d="M' + (pa.cx + ux * 10) + "," + (pa.cy + uy * 10) + "L" + (pb.cx - ux * 11) + "," + (pb.cy - uy * 11) + '" class="ev-arrow" marker-end="url(#ev-ah)"/>';
      cap.push("<span><b>" + esc(pb.r.sn) + "</b> II 期 " + fx(pa.v.v) + " → III 期 " + fx(pb.v.v) + "</span>");
    });
    pos.forEach(function (p) {
      h += '<circle cx="' + p.cx + '" cy="' + p.cy + '" r="' + (PH(p.r) === 3 ? 7 : 6) + '" class="ev-sdot ev-p' + PH(p.r) + (p.r.met === false ? " ev-fail" : "") + '"/>';
      if (S.f && p.r.id === S.f.id) h += '<circle cx="' + p.cx + '" cy="' + p.cy + '" r="11.5" class="ev-sref"/>';
    });
    h += placeLabels(pos.slice().sort(function (a, c) { return (S.f && c.r.id === S.f.id) - (S.f && a.r.id === S.f.id); }), W0, H0, mg, function (p) { return p.r.sn + " " + fx(p.v.v); }, function (p) { return S.f && p.r.id === S.f.id ? "var(--color-fg)" : "var(--cds-text-secondary)"; });
    box.innerHTML = '<svg role="img" aria-label="读数周与终点">' + h + "</svg>";
    var capEl = box.parentNode.querySelector("[data-cap]"); if (capEl) capEl.innerHTML = cap.join("");
    box.onmousemove = function (e) { var rc = box.getBoundingClientRect(), x = e.clientX - rc.left, y = e.clientY - rc.top, best = null, bd = 22;
      pos.forEach(function (p) { var dd = Math.hypot(p.cx - x, p.cy - y); if (dd < bd) { bd = dd; best = p; } });
      if (best) { showTip("<b>" + esc(best.r.dn) + "</b> · " + esc(best.r.tn) + "<br>第 " + best.r.wk + " 周 · " + fx(best.v.v) + " " + esc(raw ? E.unit : E.adj), e.clientX, e.clientY); box.style.cursor = "pointer"; box._h = best; }
      else { hideTip(); box.style.cursor = ""; box._h = null; } };
    box.onmouseleave = hideTip;
    box.onclick = function () { if (box._h) go(d.id, box._h.r.id, true); };
  }

  /* ================================================================
     试验详情页：图在前，数字只作图上的标注；原始表格收进“看数字”
     ================================================================ */
  var REG = {};
  function loadReg(nct, cb) {
    if (REG[nct]) { if (REG[nct].data || REG[nct].err) cb(); else REG[nct].cbs.push(cb); return; }
    REG[nct] = { cbs: [cb] };
    fetch("reg/" + nct + ".json").then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) { REG[nct].data = j; }).catch(function (e) { REG[nct].err = String(e); })
      .then(function () { var cs = REG[nct].cbs; REG[nct].cbs = []; cs.forEach(function (f) { f(); }); });
  }
  function kindOf(d, t) {
    if ((d.trials || []).indexOf(t) >= 0) return "trial";
    if ((d.pend || []).indexOf(t) >= 0) return "pend";
    if ((d.clues || []).indexOf(t) >= 0) return "clue";
    if ((d.h2h || []).indexOf(t) >= 0) return "h2h";
    return "row";
  }
  function curCellFor(d, t) {
    var c = curCell(d), cs = t.reads ? [].concat.apply([], t.reads.map(function (r) { return readCells(t, r); })) : cellsOf(t);
    if (cs.indexOf(c.k) >= 0) return c;
    return find(d.cells, function (x) { return x.k === cs[0]; }) || c;
  }
  function section(title, en, body, sub) { return '<section class="ev-sect"><h2 class="ev-st">' + title + ' <span class="ev-en">' + en + "</span></h2>" + (sub ? '<p class="ev-ssub">' + sub + "</p>" : "") + body + "</section>"; }
  function tipAttr(html) { return html ? ' data-tip="' + esc(html) + '"' : ""; }
  function bindTips(el) { el.querySelectorAll("[data-tip]").forEach(function (x) { hoverTip(x, function () { return x.getAttribute("data-tip"); }); }); }
  function nums(summary, body) { return '<details class="ev-nums"><summary>' + (summary || "看数字") + "</summary>" + body + "</details>"; }

  /* ---- 通用条形图：一行一条，数值标在右边一栏；可带区间须线和参照线 ---- */
  function hbars(rows, o) {
    o = o || {};
    var vals = [];
    rows.forEach(function (r) { [r.v, r.lo, r.hi].forEach(function (x) { if (x != null && !isNaN(x)) vals.push(x); }); });
    if (o.ref != null) vals.push(o.ref);
    var lo = Math.min.apply(null, [0].concat(vals)), hi = Math.max.apply(null, [0].concat(vals));
    if (o.max != null) hi = Math.max(hi, o.max);
    if (o.min != null) lo = Math.min(lo, o.min);
    if (hi === lo) hi = lo + 1;
    var X = function (v) { return (v - lo) / (hi - lo) * 100; };
    return '<div class="ev-hb' + (o.cls ? " " + o.cls : "") + '">' + rows.map(function (r) {
      if (r.head) return '<div class="ev-hbh">' + r.head + "</div>";
      var has = r.v != null && !isNaN(r.v), x0 = X(Math.min(0, has ? r.v : 0)), x1 = X(Math.max(0, has ? r.v : 0));
      var open = r.href ? '<a class="ev-hbr' + (r.me ? " ev-me" : "") + '" href="' + r.href + '"' + (r.id ? ' data-t="' + r.id + '"' : "") : '<div class="ev-hbr' + (r.me ? " ev-me" : "") + '"';
      return open + tipAttr(r.t) + '><span class="ev-hbl">' + r.l + '</span><span class="ev-hbt">' + (lo < 0 ? '<i class="ev-zero" style="left:' + X(0) + '%"></i>' : "") +
        (has ? '<i class="ev-hbb ev-c-' + (r.cls || "a") + '" style="left:' + x0 + "%;width:" + Math.max(0.6, x1 - x0) + '%"></i>' : "") +
        (r.lo != null && r.hi != null ? '<i class="ev-bci" style="left:' + X(r.lo) + "%;width:" + Math.max(0.3, X(r.hi) - X(r.lo)) + '%"></i>' : "") +
        (o.ref != null ? '<i class="ev-rl" style="left:' + X(o.ref) + '%"></i>' : "") +
        '</span><span class="ev-hbv">' + (r.val != null ? r.val : has ? fx(r.v) : "—") + "</span>" + (r.href ? "</a>" : "</div>");
    }).join("") + (o.legend ? '<div class="ev-hbleg">' + o.legend + "</div>" : "") + "</div>";
  }
  /* ---- 风险表：把 HR 画成“风险降低多少”的条（0–100%），区间画成须线 ---- */
  function riskMeter(e, big) {
    if (!e || e.hr == null) return '<span class="ev-risk ev-rnone">没有 HR</span>';
    var red = (1 - e.hr) * 100, up = red < 0, w = Math.min(100, Math.abs(red));
    var sig = e.hi != null && e.hi < 1, worse = e.lo != null && e.lo > 1;
    var ci = "";
    if (e.lo != null && e.hi != null) {
      var a = (1 - e.hi) * 100, b = (1 - e.lo) * 100;
      if (!up) ci = '<i class="ev-rci" style="left:' + Math.max(0, Math.min(100, a)) + "%;width:" + Math.max(0.5, Math.min(100, b) - Math.max(0, Math.min(100, a))) + '%"></i>';
    }
    var cls = up ? (worse ? "ev-rbad" : "ev-rns") : (sig ? "ev-rok" : "ev-rns");
    return '<span class="ev-risk ' + cls + (big ? " ev-rbig" : "") + '"' + tipAttr("HR " + f2(e.hr) + (e.lo != null ? "（95% 区间 " + f2(e.lo) + "–" + f2(e.hi) + "）" : "") + "<br>" + (up ? "风险升高 " : "风险降低 ") + Math.round(Math.abs(red)) + "%" + (e.lo != null ? (sig ? "，区间不跨 1：差别站得住" : worse ? "，区间在 1 以上：确实更差" : "，区间跨过 1：差别可能是偶然") : "")) +
      '><b>' + (up ? "风险↑ " : "风险↓ ") + Math.round(Math.abs(red)) + '%</b><span class="ev-rbar"><i class="ev-rfill" style="width:' + w + '%"></i>' + ci + "</span></span>";
  }
  /* ---- 森林图列表（对数轴）：用于“和其他试验比” ---- */
  function forestList(rows, o) {
    o = o || {};
    var lo = 1, hi = 1;
    rows.forEach(function (r) { if (r.hr == null) return; lo = Math.min(lo, r.lo != null && r.g !== "dir" ? r.lo : r.hr); hi = Math.max(hi, r.hi != null && r.g !== "dir" ? r.hi : r.hr); });
    var A = Math.log(Math.max(0.05, lo / 1.2)), B = Math.log(Math.min(8, Math.max(1.25, hi * 1.15)));
    var X = function (v) { return Math.max(0, Math.min(100, (Math.log(v) - A) / (B - A) * 100)); };
    var ticks = [0.1, 0.2, 0.3, 0.5, 0.7, 1, 1.5, 2, 3, 5].filter(function (v) { var l = Math.log(v); return l >= A && l <= B; });
    var h = '<div class="ev-fl"><div class="ev-flh"><span></span><span class="ev-fax">' + ticks.map(function (v) { return '<i style="left:' + X(v) + '%">' + v + "</i>"; }).join("") +
      '</span><span></span></div><div class="ev-fldir"><span></span><span><b>← ' + esc(o.left || "本试验更好") + "</b><b>" + esc(o.right || "对方更好") + " →</b></span><span></span></div>";
    rows.forEach(function (r) {
      var open = r.href ? '<a class="ev-flr" href="' + r.href + '" data-t="' + r.id + '"' : '<div class="ev-flr"';
      h += open + tipAttr(r.t) + '><span class="ev-hbl">' + r.l + '</span><span class="ev-trk"><i class="ev-one" style="left:' + X(1) + '%"></i>';
      if (r.hr == null) h += '<em class="ev-na">' + esc(r.na || "没有可比的数") + "</em>";
      else if (r.g === "dir") h += '<i class="ev-arr ' + (r.hr < 1 ? "ev-arrl" : "ev-arrr") + '" style="' + (r.hr < 1 ? "right:" + (100 - X(1)) : "left:" + X(1)) + '%"></i>';
      else {
        if (r.lo != null) h += '<i class="ev-ci ev-g-' + r.g + '" style="left:' + X(r.lo) + "%;width:" + Math.max(0.4, X(r.hi) - X(r.lo)) + '%"></i>';
        h += '<i class="ev-fdt ev-g-' + r.g + '" style="left:' + X(r.hr) + '%"></i>';
      }
      h += '</span><span class="ev-flg">' + (r.chip || "") + "</span>" + (r.href ? "</a>" : "</div>");
    });
    return h + "</div>";
  }
  /* ---- 发散条：差值以 0 为中线，正 = 本试验更好 ---- */
  function divBars(rows) {
    var m = 0; rows.forEach(function (r) { m = Math.max(m, Math.abs(r.v || 0), Math.abs(r.lo || 0), Math.abs(r.hi || 0)); });
    m = m || 1;
    var X = function (v) { return 50 + v / m * 48; };
    var h = '<div class="ev-dv"><div class="ev-fldir"><span></span><span><b>← 对方更好</b><b>本试验更好 →</b></span><span></span></div>';
    rows.forEach(function (r) {
      var open = r.href ? '<a class="ev-flr" href="' + r.href + '" data-t="' + r.id + '"' : '<div class="ev-flr"';
      h += open + tipAttr(r.t) + '><span class="ev-hbl">' + r.l + '</span><span class="ev-trk"><i class="ev-zero" style="left:50%"></i>';
      if (r.g === "dir") h += '<i class="ev-arr ' + (r.v < 0 ? "ev-arrl" : "ev-arrr") + '" style="' + (r.v < 0 ? "right:50" : "left:50") + '%"></i>';
      else h += '<i class="ev-hbb ev-c-' + r.g + '" style="left:' + Math.min(X(0), X(r.v)) + "%;width:" + Math.max(0.6, Math.abs(X(r.v) - X(0))) + '%"></i><em class="ev-dvv" style="' + (r.v >= 0 ? "left:calc(" + X(r.v) + "% + 6px)" : "right:calc(" + (100 - X(r.v)) + "% + 6px)") + '">' + (r.val || "") + "</em>";
      h += '</span><span class="ev-flg">' + (r.chip || "") + "</span>" + (r.href ? "</a>" : "</div>");
    });
    return h + "</div>";
  }
  /* ---- 迷你图（指标卡里用） ---- */
  function miniBar(frac, cls) { return '<span class="ev-mini1"><i class="ev-c-' + (cls || "a") + '" style="width:' + Math.max(2, Math.min(100, frac * 100)) + '%"></i></span>'; }
  function miniPair(a, c) {
    var m = Math.max(a || 0, c || 0) || 1;
    return '<span class="ev-mini2"><i class="ev-c-a" style="width:' + ((a || 0) / m * 100) + '%"></i><i class="ev-c-c" style="width:' + ((c || 0) / m * 100) + '%"></i></span>';
  }
  function miniStack(segs) {
    var tot = 0; segs.forEach(function (s) { tot += s[0]; });
    return '<span class="ev-mini3">' + segs.filter(function (s) { return s[0] > 0; }).map(function (s) { return '<i class="ev-c-' + s[1] + '" style="flex:' + s[0] + '"' + tipAttr(s[2]) + ">" + s[0] + "</i>"; }).join("") + "</span>";
  }
  function miniRef(v, ref) { return '<span class="ev-mini5"><i class="ev-c-p2" style="width:' + Math.min(100, v) + '%"></i>' + (ref != null ? '<b style="left:' + ref + '%"></b>' : "") + "</span>"; }
  function miniCI(lo, hi, v, ref) { return '<span class="ev-mini6">' + (lo != null ? '<i class="ev-band" style="left:' + lo + "%;width:" + Math.max(1, hi - lo) + '%"></i>' : "") + '<i class="ev-dot" style="left:' + v + '%"></i><b style="left:' + ref + '%"></b></span>'; }
  function kleg(items) { return '<span class="ev-kleg">' + items.filter(function (x) { return x[0] > 0; }).map(function (x) { return '<span><b class="ev-c-' + x[1] + '"></b>' + x[2] + "</span>"; }).join("") + "</span>"; }
  function miniStrip(vals, hl) {
    var lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals), sp = hi - lo || 1;
    return '<span class="ev-mini4">' + vals.map(function (v, i) { return '<i class="' + (i === hl ? "ev-on" : "") + '" style="left:' + ((v - lo) / sp * 100) + '%"></i>'; }).join("") + "</span>";
  }

  function renderDetail(d, t) {
    var k = kindOf(d, t), el = $("main"), h = "";
    var back = d.view === "wall" ? curCellFor(d, t) : null;
    if (back) st.cell[d.id] = back.k;
    h += '<nav class="ev-crumb"><a href="' + hashFor(d.id, null, back ? back.k : null) + '" data-back="1">← ' + esc(d.n) + (back ? " · " + esc(back.n) : "") + "</a></nav>";
    var title = k === "row" || k === "h2h" ? t.tn : (t.n || t.tn), sub = "";
    if (k === "trial") sub = esc(rxn(d, t.a)) + " <span>对</span> " + esc(rxn(d, t.c));
    else if (k === "row") sub = esc(t.dn) + " <span>对</span> " + esc(t.ctrl || "安慰剂");
    else if (k === "h2h") sub = esc(t.a) + " <span>对</span> " + esc(t.b);
    else sub = esc(t.drug) + (t.ctrl ? " <span>对</span> " + esc(t.ctrl) : " · 单臂");
    var neg = k === "row" ? t.met === false : (t.flags || []).some(function (f) { return /未达到/.test(f); });
    var phase = k === "row" ? (t.ph === "3" ? "III 期" : t.ph === "2" ? "II 期" : "早期") + " · " + esc(d.pops[t.pop] || "") : k === "trial" ? "III 期随机 · " + esc(back.n) : k === "pend" ? "III 期在跑" : k === "clue" ? "早期 · 单臂" : "头对头";
    h += '<header class="ev-thead"><p class="ev-meta">' + esc(d.n) + " · " + phase + (t.nct ? ' · <a href="https://clinicaltrials.gov/study/' + esc(t.nct) + '" target="_blank" rel="noopener">' + esc(t.nct) + "</a>" : "") + "</p>" +
      '<h1 class="ev-tt">' + esc(title) + (neg ? ' <i class="ev-tbad">未达主要终点</i>' : "") + '</h1><p class="ev-tsub">' + sub + '</p><div class="ev-links">' + linkChips(t.lk) + (d.lk_dis ? '<a class="ev-lchip" href="' + esc(d.lk_dis) + '">全景 · ' + esc(d.n.replace(/（.*）/, "")) + "</a>" : "") + "</div></header>";
    if (k === "trial") h += detailTrial(d, t, back);
    else if (k === "row") h += detailRow(d, t);
    else if (k === "h2h") h += detailH2h(d, t);
    else if (k === "pend") h += detailPend(d, t, back);
    else h += detailClue(d, t, back);
    h += '<div data-draw="reg"></div>';
    h += section("来源", "Sources", '<article class="ev-card">' + srcs(d, t.src) + (t.from === "pyramid" ? '<p class="ev-cap">这项试验的数字读自疾病金字塔' + (t.checked ? "（核对于 " + esc(t.checked) + "）" : "") + "。</p>" : "") + "</article>");
    el.innerHTML = h;
    el.querySelector("[data-back]").onclick = function (e) { e.preventDefault(); go(d.id, null, true); };
    bindLinks(el, d); bindTips(el);
    el.querySelectorAll("[data-seg]").forEach(function (s) { s.onclick = function (e) { var b = e.target.closest("button"); if (!b) return;
      if (s.dataset.seg === "dep") st.ep[d.id + "/" + back.k] = b.dataset.v; renderAll(); }; });
    var sr = el.querySelector("[data-setref]"); if (sr) sr.onclick = function () {
      if (k === "trial") st.ref[d.id + "/" + back.k + "/" + curEp(d, back)] = t.id; else bs(d).ref[t.pop] = t.id;
      go(d.id, null, true); };
    var tl = el.querySelector("[data-cluechart]"); if (tl) clueChart(tl, d, t, back);
    var regEl = el.querySelector('[data-draw="reg"]');
    if (t.reg && t.nct) {
      regEl.innerHTML = '<p class="ev-loading">正在读 ClinicalTrials.gov 登记快照…</p>';
      loadReg(t.nct, function () { if (st.t !== t.id) return; regEl.innerHTML = regHtml(REG[t.nct]); bindTips(regEl); var tln = regEl.querySelector("[data-timeline]"); if (tln) timeline(tln, REG[t.nct].data); });
    }
  }

  /* ---------- 随机试验（证据墙） ---------- */
  var MONTHLY = /OS|PFS|生存|无进展|缓解持续|EFS|DFS|rPFS/;
  function epUnit(d, k) { return k === "orr" ? "%" : MONTHLY.test(d.eps[k] || k) ? "月" : ""; }
  function riskName(d, k) { var n = (d.eps[k] || k).replace(/^中位\s*/, ""); return n + " 风险"; }
  function detailTrial(d, t, c) {
    var ep = curEp(d, c), e = t.ep[ep] || {}, ts = trialsIn(d, c.k), R = find(ts, function (x) { return x.id === refOf(d, c, ep); }), v = vsRef(d, c, ep, t, R), h = "";
    hrRange(ts, ep);
    var maxNp = Math.max.apply(null, [1].concat(ts.map(function (x) { return x.np || 0; })));
    h += '<div class="ev-kpis">';
    if (e.hr != null) h += kpi(esc(riskName(d, ep)), (e.hr < 1 ? "降低 " : "升高 ") + Math.round(Math.abs(1 - e.hr) * 100), "%", e.lo != null ? (e.hi < 1 ? "区间不跨 1：差别站得住" : e.lo > 1 ? "区间在 1 以上" : "区间跨过 1：可能是偶然") : "区间未录", e.hi != null && e.hi < 1 ? "ev-kblue" : "", riskMeter(e));
    if (e.v != null && e.c != null) h += kpi(esc(d.eps[ep]) + " 多出", sg(e.v - e.c, f1), "月", "试验组 " + fx(e.v) + " · 对照 " + fx(e.c), "", miniPair(e.v, e.c));
    h += kpi("入组", nfmt(t.np), t.np ? "例" : "", (t.year ? t.year + " 年读出" : "") + (ts.length > 1 ? " · 这一格最大 " + nfmt(maxNp) : ""), "", t.np ? miniBar(t.np / maxNp, "c") : "");
    if (v.k === "ind" && v.ind) h += kpi("和参照 " + esc(R.n) + " 比", GN[v.g], "", v.g === "dir" ? (v.ind.hr < 1 ? "方向：本试验更好" : "方向：参照更好") : (v.ind.hr < 1 ? "本试验风险低 " : "本试验风险高 ") + Math.round(Math.abs(1 - v.ind.hr) * 100) + "%", "ev-k" + v.g, gchip(v.g));
    else if (v.k === "ref") h += kpi("参照", "本试验", "", "同一格其他试验都和它比", "ev-kgold");
    h += "</div>";
    /* 结果一眼看：每个终点两条（试验组、对照），右边是风险降低条 */
    var keys = Object.keys(t.ep), mxT = 0, mxP = 0;
    keys.forEach(function (k) { var x = t.ep[k]; (epUnit(d, k) === "%" ? function (m) { mxP = Math.max(mxP, m); } : function (m) { mxT = Math.max(mxT, m); })(Math.max(x.v || 0, x.c || 0)); });
    var ebody = '<div class="ev-eps">' + keys.map(function (k) {
      var x = t.ep[k], u = epUnit(d, k), mx = u === "%" ? (mxP || 100) : (mxT || 1);
      var bars = x.v != null || x.c != null ? '<span class="ev-pair"><span class="ev-mb ev-mbA"><i style="width:' + ((x.v || 0) / mx * 100) + '%"></i><em>' + (x.v != null ? fx(x.v) + (u ? " " + u : "") : "未达到") + '</em></span><span class="ev-mb ev-mbC"><i style="width:' + ((x.c || 0) / mx * 100) + '%"></i><em>' + (x.c != null ? fx(x.c) + (u ? " " + u : "") : "—") + "</em></span></span>" : '<span class="ev-dim">只有 HR</span>';
      return '<div class="ev-epr' + (k === ep ? " ev-on" : "") + '"><span class="ev-epl"' + tipAttr(x.note ? esc(x.note) : "") + ">" + esc(d.eps[k] || (k === "orr" ? "缓解率" : k)) + (x.note ? ' <i class="ev-info">i</i>' : "") + "</span>" + bars + (k === "orr" ? '<span class="ev-dim"></span>' : riskMeter(x)) + "</div>";
    }).join("") + '</div><div class="ev-hbleg"><b class="ev-lgA">试验组</b><b class="ev-lgC">对照</b><span>风险条：越长越好，须线是 95% 区间</span></div>';
    var mini = ts.filter(function (x) { return x.ep[ep] && x.ep[ep].hr != null; }).sort(function (a, b) { return a.ep[ep].hr - b.ep[ep].hr; }).map(function (x) {
      var ee = x.ep[ep], me = x.id === t.id, s2 = ee.hi != null && ee.hi < 1;
      return '<a class="ev-mrow' + (me ? " ev-me" : "") + '" href="' + hashFor(d.id, x.id) + '" data-t="' + x.id + '"' + tipAttr("<b>" + esc(x.n) + "</b><br>HR " + f2(ee.hr) + (ee.lo != null ? "（" + f2(ee.lo) + "–" + f2(ee.hi) + "）" : "")) + '><span>' + esc(x.n) + '</span><span class="ev-trk"><i class="ev-one" style="left:' + hx(1) + '%"></i>' + (ee.lo != null ? '<i class="ev-ci' + (s2 ? "" : " ev-ns") + '" style="left:' + hx(ee.lo) + "%;width:" + (hx(ee.hi) - hx(ee.lo)) + '%"></i>' : "") + '<i class="ev-pt' + (s2 ? "" : " ev-ns") + '" style="left:' + hx(ee.hr) + '%"></i></span></a>'; }).join("");
    var eps = epsIn(d, c.k).filter(function (k) { return t.ep[k]; });
    h += section("结果一眼看", "Results at a glance", '<div class="ev-two"><article class="ev-card"><div class="ev-ch"><h3>各终点</h3></div>' + ebody + nums("看数字", epTable(d, t)) + "</article>" +
      '<article class="ev-card"><div class="ev-ch"><h3>在「' + esc(c.n) + "」里的位置</h3>" + (eps.length > 1 ? '<div class="ev-ctl">' + seg("dep", eps.map(function (k) { return [k, d.eps[k]]; }), ep) + "</div>" : "") + '</div><div class="ev-mini">' + mini + '</div><p class="ev-cap">越靠左越好；蓝色是区间不跨 1 的。</p></article></div>');
    /* 和其他试验比：对数轴森林图，颜色就是能不能比 */
    var others = ts.filter(function (x) { return x.id !== t.id; });
    if (others.length && e.hr != null) {
      var rows = others.map(function (o) {
        if (!o.ep[ep] || o.ep[ep].hr == null) return { l: esc(o.n), href: hashFor(d.id, o.id), id: o.id, hr: null, na: "对方缺 HR" };
        var ind = indirect(d, c, ep, t, o), rs = rulesInd(d, c, ep, t, o, ind), g = grade(rs);
        if (ind && ind.same) return { l: esc(o.n), href: hashFor(d.id, o.id), id: o.id, hr: null, na: "同一方案" };
        return { l: esc(o.n), href: hashFor(d.id, o.id), id: o.id, hr: ind ? ind.hr : null, lo: ind && ind.lo, hi: ind && ind.hi, g: ind ? g : "dir", na: "没有共同对照", chip: gchip(ind ? g : "dir"),
          t: "<b>" + esc(rxn(d, t.a)) + " 对 " + esc(rxn(d, o.a)) + "</b><br>" + (ind ? (g === "dir" ? "只看方向：" + (ind.hr < 1 ? "本试验更好" : "对方更好") : "HR " + f2(ind.hr) + (ind.lo != null ? "（" + f2(ind.lo) + "–" + f2(ind.hi) + "）" : "")) : "没有共同对照") + "<br>" + rs.map(function (x) { return (x[0] === "ok" ? "✓ " : x[0] === "warn" ? "△ " : "✗ ") + esc(x[1]); }).join("<br>") };
      }).sort(function (a, b) { return (a.hr == null) - (b.hr == null) || (a.hr || 9) - (b.hr || 9); });
      h += section("和同一格其他试验比", "vs other trials · " + esc(d.eps[ep]), '<article class="ev-card">' + forestList(rows) + '<div class="ev-hbleg"><span class="ev-key ev-g-ok"></span>能比<span class="ev-key ev-g-disc"></span>打折比<span class="ev-key ev-g-dir"></span>只看方向（不给大小）<span>鼠标移上去看理由</span></div></article>');
    }
    h += notesSection(t.flags, t.saf ? [["安全性", t.saf]] : null);
    if (R && R.id !== t.id && e.hr != null) h += '<p class="ev-actions"><button type="button" class="ev-btn" data-setref="1">把它设为「' + esc(c.n) + "」的参照</button></p>";
    return h;
  }
  function epTable(d, t) {
    return '<table class="ev-tbl"><tr><th>终点</th><th>试验组</th><th>对照</th><th>差</th><th>HR（95% 区间）</th></tr>' + Object.keys(t.ep).map(function (k) { var e = t.ep[k];
      return "<tr><td>" + esc(d.eps[k] || (k === "orr" ? "缓解率" : k)) + (e.note ? '<small class="ev-tn">' + esc(e.note) + "</small>" : "") + "</td><td><b>" + (e.v != null ? fx(e.v) : "未达到") + "</b></td><td>" + (e.c != null ? fx(e.c) : "—") + "</td><td>" + (e.v != null && e.c != null ? sg(e.v - e.c, f1) : "—") + "</td><td>" + (e.hr != null ? "<b>" + f2(e.hr) + "</b>" + (e.lo != null ? "（" + f2(e.lo) + "–" + f2(e.hi) + "）" : "") : "—") + "</td></tr>"; }).join("") + "</table>";
  }
  function notesSection(flags, extra) {
    var items = (flags || []).map(function (f) { return esc(f); });
    (extra || []).forEach(function (x) { items.push("<b>" + esc(x[0]) + "</b>：" + esc(x[1])); });
    if (!items.length) return "";
    return section("要留意", "Notes", '<article class="ev-card"><ul class="ev-notes">' + items.map(function (x) { return "<li>" + x + "</li>"; }).join("") + "</ul></article>");
  }
  function pctOf(s) { var m = /(-?[\d.]+)\s*%/.exec(s || ""); return m ? parseFloat(m[1]) : null; }
  function safeChart(list) {
    var rows = [];
    list.forEach(function (x) {
      var a = pctOf(x[1]), c = pctOf(x[2]);
      rows.push({ head: esc(x[0]) });
      rows.push({ l: "试验组", v: a, val: esc(x[1]), cls: "a" });
      rows.push({ l: "对照", v: c, val: x[2] == null ? "未公布" : esc(x[2]), cls: "c" });
    });
    return hbars(rows, { cls: "ev-hbsafe" });
  }

  /* ---------- 同口径比较台 ---------- */
  function detailRow(d, r) {
    var b = bs(d);
    if (b.pop !== r.pop) { b.pop = r.pop; b.ep = null; bs(d); }
    var S = boardState(d), E = S.E, v = bval(d, r), h = "", unit = b.rd === "adj" ? E.adj : E.unit;
    var maxV = Math.max.apply(null, [0.0001].concat(S.has.map(function (x) { return x[1].v; }))), maxN = Math.max.apply(null, [1].concat(S.has.map(function (x) { return x[0].n || 0; })));
    h += '<div class="ev-kpis">';
    h += kpi(esc(E.n) + (b.rd === "adj" ? " · 对" + (r.ctrl ? "照" : "安慰剂") : " · 较基线"), v.miss ? "—" : sg(v.v).replace("+", ""), v.miss ? "" : esc(unit), v.miss ? esc(v.miss) : v.ci ? (v.ci[0] > 0 ? "区间不跨 0：差别站得住" : "区间跨过 0：可能是偶然") : "这一组里最高 " + fx(maxV), r.met === false ? "ev-kbad" : "ev-kblue", v.miss ? "" : miniBar(Math.max(0, v.v) / maxV, r.met === false ? "fail" : PH(r) === 3 ? "a" : "p2"));
    var a = r.v && r.v[b.ep] && r.v[b.ep][b.est];
    if (a && a[1] != null) h += kpi("药物组 对 " + (r.ctrl ? "对照" : "安慰剂"), fx(a[0]) + " · " + fx(a[1]), esc(E.unit), E.low ? "恶化越少越好" : "越多越好", "", miniPair(Math.abs(a[0]), Math.abs(a[1])));
    h += kpi("入组", nfmt(r.n), r.n ? "例" : "", "第 " + r.wk + " 周读数", "", r.n ? miniBar(r.n / maxN, "c") : "");
    if (S.f && S.f.id !== r.id && !v.miss && !S.fv.miss) { var rs = brules(d, r, S.f), g = grade(rs), dv = v.v - S.fv.v; h += kpi("和参照 " + esc(S.f.tn) + " 比", GN[g], "", g === "dir" ? (dv > 0 ? "方向：本试验更好" : "方向：参照更好") : (dv >= 0 ? "多 " : "少 ") + fx(Math.abs(dv)) + " " + esc(unit), "ev-k" + g, gchip(g)); }
    else if (S.f && S.f.id === r.id) h += kpi("参照", "本试验", "", "同一人群其他试验都和它比", "ev-kgold");
    h += "</div>";
    /* 结果一眼看：每个终点一组条 —— 药物组、对照（较基线），和差值（带区间） */
    var blocks = "", tableRows = "";
    Object.keys(d.eps).forEach(function (ek) {
      var Ek = d.eps[ek];
      Object.keys(d.ests).forEach(function (es) {
        var aa = r.v && r.v[ek] && r.v[ek][es], ad = bval(d, r, es, "adj", ek), un = r.unk && r.unk[ek];
        if (!aa && ad.miss && !un) return;
        var rows = [];
        if (aa && aa[0] != null) rows.push({ l: "药物组", v: aa[0], cls: PH(r) === 3 ? "a" : "p2", val: fx(aa[0]) });
        if (aa && aa[1] != null) rows.push({ l: r.ctrl ? "对照" : "安慰剂", v: aa[1], cls: "c", val: fx(aa[1]) });
        if (un) rows.push({ l: "药物组（口径未写明）", v: un.v, cls: "c", val: fx(un.v) });
        var diff = !ad.miss ? [{ l: Ek.low ? "少恶化" : "差值", v: ad.v, lo: ad.ci && ad.ci[0], hi: ad.ci && ad.ci[1], cls: r.met === false ? "fail" : PH(r) === 3 ? "a" : "p2", val: sg(ad.v), t: ad.ci ? "95% 区间 " + fx(ad.ci[0]) + " 至 " + fx(ad.ci[1]) : ad.kind + (ad.f ? "：" + ad.f : "") }] : [];
        var dom = [0]; rows.concat(diff).forEach(function (q) { [q.v, q.lo, q.hi].forEach(function (z) { if (z != null && !isNaN(z)) dom.push(z); }); });
        var sc = { max: Math.max.apply(null, dom), min: Math.min.apply(null, dom) };
        blocks += '<div class="ev-eblk' + (ek === b.ep && es === b.est ? " ev-on" : "") + '"><p class="ev-ebt">' + esc(Ek.n) + (Object.keys(d.ests).length > 1 ? " · " + esc(d.ests[es]) : "") + "</p>" +
          (rows.length ? '<p class="ev-ebs">较基线（' + esc(Ek.unit) + (Ek.low ? "，越短越好" : "") + "）</p>" + hbars(rows, sc) : "") +
          (diff.length ? '<p class="ev-ebs">' + (Ek.low ? "比对照少恶化" : "比对照多") + "（" + esc(Ek.adj) + "，须线是 95% 区间；和上面同一把尺）</p>" + hbars(diff, { cls: "ev-hbdiff", max: sc.max, min: sc.min }) : "") + "</div>";
        tableRows += "<tr><td>" + esc(Ek.n) + "</td><td>" + esc(d.ests[es]) + "</td><td>" + (aa && aa[0] != null ? fx(aa[0]) : un ? fx(un.v) : "—") + "</td><td>" + (aa && aa[1] != null ? fx(aa[1]) : "—") + "</td><td>" + (ad.miss ? "—" : fx(ad.v)) + "</td><td>" + (ad.ci ? fx(ad.ci[0]) + " 至 " + fx(ad.ci[1]) : "—") + "</td></tr>";
      });
    });
    var list = S.has.slice().sort(function (x, y) { return y[1].v - x[1].v; });
    var dupe = {}; list.forEach(function (x) { dupe[x[0].tn] = (dupe[x[0].tn] || 0) + 1; });
    var posRows = list.map(function (x) { return { l: esc(x[0].tn) + (dupe[x[0].tn] > 1 ? "<small>" + esc(x[0].sn || x[0].dn) + "</small>" : ""), v: x[1].v, lo: x[1].ci && x[1].ci[0], hi: x[1].ci && x[1].ci[1], cls: x[0].met === false ? "fail" : PH(x[0]) === 3 ? "a" : "p2", me: x[0].id === r.id, href: hashFor(d.id, x[0].id), id: x[0].id, val: fx(x[1].v), t: "<b>" + esc(x[0].dn) + "</b><br>" + esc(x[0].tn) + " · 第 " + x[0].wk + " 周" }; });
    var facts = [r.mech ? "机制：" + esc(r.mech) : "", r.ctrl ? "对照：" + esc(r.ctrl) : "", r.epdef ? "终点口径：" + esc(r.epdef) : "", r.popdef ? "人群：" + esc(r.popdef) : ""].filter(Boolean).join(" · ");
    h += section("结果一眼看", "Results at a glance", '<div class="ev-two"><article class="ev-card"><div class="ev-ch"><h3>两组怎么变的</h3><span class="ev-lg"><b class="ev-lgA">药物组</b><b class="ev-lgC">对照</b></span></div>' + blocks +
      (facts ? '<p class="ev-cap">' + facts + "</p>" : "") + nums("看数字", '<table class="ev-tbl"><tr><th>终点</th><th>口径</th><th>药物组</th><th>对照</th><th>差值</th><th>95% 区间</th></tr>' + tableRows + "</table>" + ((r.more || []).length ? '<table class="ev-tbl ev-more">' + r.more.map(function (m) { return "<tr><td>" + esc(m[0]) + "</td><td>" + esc(m[1]) + "</td></tr>"; }).join("") + "</table>" : "")) + "</article>" +
      '<article class="ev-card"><div class="ev-ch"><h3>在「' + esc(d.pops[r.pop]) + "」里排第 " + (list.findIndex(function (x) { return x[0].id === r.id; }) + 1 || "—") + " · " + esc(E.n) + "</h3></div>" + hbars(posRows, { cls: "ev-hbpos" }) + '<p class="ev-cap">蓝色 III 期，橙色 II 期及更早，斜纹是未达主要终点。</p></article></div>');
    var others = S.has.filter(function (x) { return x[0].id !== r.id; });
    if (others.length && !v.miss) {
      var rows2 = others.map(function (x) {
        var rs = brules(d, r, x[0]), g = grade(rs), dv = v.v - x[1].v;
        return { l: esc(x[0].tn) + '<small>' + esc(x[0].sn || "") + "</small>", v: dv, g: g, val: sg(dv), href: hashFor(d.id, x[0].id), id: x[0].id, chip: gchip(g),
          t: "<b>本试验 " + (g === "dir" ? (dv > 0 ? "方向上更好" : "方向上更差") : (dv >= 0 ? "多 " : "少 ") + fx(Math.abs(dv)) + " " + esc(unit)) + "</b><br>" + rs.map(function (z) { return (z[0] === "ok" ? "✓ " : z[0] === "warn" ? "△ " : "✗ ") + esc(z[1]); }).join("<br>") };
      }).sort(function (a2, b2) { return b2.v - a2.v; });
      h += section("和同一人群其他试验比", "vs other trials", '<article class="ev-card">' + divBars(rows2) + '<div class="ev-hbleg"><span class="ev-key ev-g-ok"></span>能比<span class="ev-key ev-g-disc"></span>打折比<span class="ev-key ev-g-dir"></span>只看方向<span>条越长差得越多；鼠标移上去看理由</span></div></article>');
    }
    if ((r.safe || []).length) h += section("安全性", "Safety", '<article class="ev-card"><div class="ev-ch"><h3>论文或公告里的不良事件</h3><span class="ev-lg"><b class="ev-lgA">试验组</b><b class="ev-lgC">对照</b></span></div>' + safeChart(r.safe) + "</article>");
    var ln = find(d.links || [], function (l) { return l.indexOf(r.id) >= 0; }), extra = [];
    if (ln) { var o2 = find(d.rows, function (x) { return x.id === (ln[0] === r.id ? ln[1] : ln[0]); }); extra.push([r.layer === "clue" ? "后来的 III 期" : "早先的 II 期", o2.tn + " · " + o2.dn]); }
    h += notesSection(r.notes, extra);
    if (S.f && S.f.id !== r.id && !v.miss) h += '<p class="ev-actions"><button type="button" class="ev-btn" data-setref="1">把它设为「' + esc(d.pops[r.pop]) + "」的参照</button></p>";
    return h;
  }
  function detailH2h(d, x) {
    var h = "", blocks = "";
    Object.keys(x.v).forEach(function (k) { Object.keys(x.v[k]).forEach(function (s) {
      var p = x.v[k][s];
      blocks += '<div class="ev-eblk"><p class="ev-ebt">' + esc(d.eps[k].n) + " · " + esc(d.ests[s]) + "（" + esc(d.eps[k].unit) + "）</p>" + hbars([{ l: esc(x.sa), v: p[0], cls: "h2", val: fx(p[0]) }, { l: esc(x.sb), v: p[1], cls: "c", val: fx(p[1]) }]) + "</div>";
    }); });
    var ek = Object.keys(x.v)[0], es = Object.keys(x.v[ek])[0], a = x.v[ek][es];
    h += '<div class="ev-kpis">' + kpi("组间差 · " + esc(d.eps[ek].n), sg(a[0] - a[1]).replace("+", ""), esc(d.eps[ek].unit), esc(x.sa) + " 多", "ev-kok", miniPair(a[0], a[1])) + kpi("入组", nfmt(x.n), x.n ? "例" : "", "第 " + x.wk + " 周 · 同一试验内直接比") + "</div>";
    return h + section("结果一眼看", "Results at a glance", '<article class="ev-card">' + blocks + (x.res ? '<p class="ev-cap">' + esc(x.res) + "</p>" : "") + "</article>");
  }

  /* ---------- 在跑的 III 期、单臂线索 ---------- */
  function detailPend(d, t, c) {
    var fb = Object.keys(d.feeds || {}).filter(function (k) { return d.feeds[k][0] === t.id; }), W = c && c.water, h = '<div class="ev-kpis">';
    h += kpi("状态", t.st === "plan" ? "已宣布" : "在跑", "", t.start ? (t.st === "plan" ? "宣布 " : "开始 ") + ym(t.start) : "");
    h += kpi("对照", esc(t.ctrl || "未录"), "", W && !W.clue && /NALIRIFOX/.test(W.by) && /NALIRIFOX/.test(t.ctrl || "") ? "就是水位方案：读出后可以直接改写水位" : W ? "不是水位方案：读出后仍是间接比较" : "");
    h += kpi("喂进来的线索", fb.length, "条", fb.length ? "" : "没有录到对应的早期线索");
    h += "</div>";
    if (fb.length && W) {
      var rows = fb.map(function (k) { var x = find(d.clues, function (y) { return y.id === k; }); if (!x) return null; var cx = find(cluesIn(d, c.k), function (y) { return y.t.id === k; }) || { r: x.reads[x.reads.length - 1] }; var o = orrOf(cx.r);
        return { l: esc(x.s || x.n), v: o ? o.v : null, lo: o && o.lo, hi: o && o.hi, cls: "p2", href: hashFor(d.id, x.id), id: x.id, val: o ? fx(o.v) + "%" : "—", t: esc(x.n) + "<br>" + (cx.r.n || "—") + " 例" }; }).filter(Boolean);
      h += section("喂进来的线索", "Feeding signals", '<article class="ev-card"><div class="ev-ch"><h3>缓解率 · 竖线是水位 ' + fx(W.orr) + "%</h3></div>" + hbars(rows, { ref: W.orr, max: 100 }) + "</article>");
    }
    h += notesSection(t.tags, (t.ev || []).map(function (e) { return [ym(e[0]), e[2]]; }));
    return h;
  }
  function detailClue(d, t, c) {
    var cx = c ? find(cluesIn(d, c.k), function (y) { return y.t.id === t.id; }) : null, h = '<div class="ev-kpis">';
    var last = cx ? cx.r : t.reads[t.reads.length - 1], o = orrOf(last), W = c && c.water;
    if (o) h += kpi("缓解率（最新读出）", fx(o.v), "%", (last.n || "—") + " 例" + (W ? " · 竖线是" + (W.clue ? "参照" : "水位") : ""), "ev-kblue", miniRef(o.v, W && W.orr));
    if (W && o) { var v = verdict(o.v, last.n, W.orr, W.clue ? "参照" : "水位"); h += kpi("和" + (W.clue ? "参照" : "水位") + "比", v.s, "", o.lo != null ? "须线是 95% 区间，" + (o.lo > W.orr ? "整段在竖线右边" : o.hi < W.orr ? "整段在竖线左边" : "跨过了竖线") : "", v.t === "up" ? "ev-kok" : "", miniCI(o.lo, o.hi, o.v, W.orr)); }
    h += kpi("读出次数", t.reads.length, "次", esc(t.region || ""));
    h += "</div>";
    h += section("缓解率怎么变的", "Readouts over time", '<article class="ev-card"><div class="ev-cluechart" data-cluechart="1"></div><div class="ev-hbleg"><span>点的大小是例数，须线是 95% 区间' + (W ? "，虚线是" + (W.clue ? "参照 " : "水位 ") + fx(W.orr) + "%" : "") + "</span></div>" +
      nums("看数字", '<table class="ev-tbl"><tr><th>时间</th><th>例数</th><th>结果</th><th>说明</th></tr>' + t.reads.slice().sort(function (a, b) { return a.t - b.t; }).map(function (r) {
        var p = [], ee = r.ep || {}; if (ee.orr) { var oo = orrOf(r); p.push("缓解率 <b>" + fx(ee.orr.v) + "%</b>" + (oo && oo.lo != null ? "（" + f1(oo.lo) + "–" + f1(oo.hi) + "）" : "")); }
        if (ee.pfs) p.push("PFS " + fx(ee.pfs.v) + " 月"); if (ee.os) p.push("OS " + fx(ee.os.v) + " 月");
        return "<tr><td>" + ym(r.t) + "</td><td>" + (r.n || "—") + "</td><td>" + p.join("；") + "</td><td>" + esc(r.note || "") + "</td></tr>"; }).join("") + "</table>") + "</article>");
    if (cx && W) { var rs = rulesClue(d, c, t, cx.r); h += section("能不能和" + (W.clue ? "参照" : "水位") + "比", "Comparability", '<article class="ev-card">' + (W.refId === t.id ? "" : "<p>" + gchip(grade(rs)) + "</p>") + rulesHtml(rs) + "</article>"); }
    var f = (d.feeds || {})[t.id], p2 = f && find((d.pend || []).concat(d.trials || []), function (y) { return y.id === f[0]; });
    var extra = [["它喂给哪个 III 期", p2 ? p2.n + (f[1] ? "（跨线）" : "") : "孤立线索：没有录到对应的 III 期"]];
    if (t.saf) extra.push(["安全性", t.saf]);
    h += notesSection(t.tags, extra);
    return h;
  }
  function clueChart(box, d, t, c) {
    var W = c && c.water, Wd = box.clientWidth, Hh = box.clientHeight; if (!Wd) return;
    var reads = t.reads.filter(function (r) { return r.ep && r.ep.orr; }).slice().sort(function (a, b) { return a.t - b.t; });
    if (!reads.length) { box.innerHTML = '<p class="ev-cap">没有缓解率读出。</p>'; return; }
    var t0 = reads[0].t - 0.25, t1 = reads[reads.length - 1].t + 0.25;
    var ymax = 100, mg = { l: 40, r: 16, t: 14, b: 30 };
    var X = function (v) { return mg.l + (v - t0) / (t1 - t0) * (Wd - mg.l - mg.r); }, Y = function (v) { return mg.t + (ymax - v) / ymax * (Hh - mg.t - mg.b); };
    var h = "";
    [0, 25, 50, 75, 100].forEach(function (v) { h += '<line x1="' + mg.l + '" x2="' + (Wd - mg.r) + '" y1="' + Y(v) + '" y2="' + Y(v) + '" class="ev-grid"/><text class="ev-ax" x="' + (mg.l - 8) + '" y="' + (Y(v) + 4) + '" text-anchor="end">' + v + "%</text>"; });
    reads.forEach(function (r) { h += '<text class="ev-ax" x="' + X(r.t) + '" y="' + (Hh - 8) + '" text-anchor="middle">' + ym(r.t) + "</text>"; });
    if (W) h += '<line x1="' + mg.l + '" x2="' + (Wd - mg.r) + '" y1="' + Y(W.orr) + '" y2="' + Y(W.orr) + '" class="ev-wline ev-dash"/><text x="' + (Wd - mg.r - 2) + '" y="' + (Y(W.orr) - 6) + '" text-anchor="end" class="ev-wlab">' + (W.clue ? "参照 " : "水位 ") + fx(W.orr) + "%</text>";
    var pts = reads.map(function (r) { var o = orrOf(r); return { r: r, o: o, cx: X(r.t), cy: Y(o.v), rad: Math.max(5, Math.min(14, Math.sqrt(r.n || 9) * 1.3)) }; });
    h += '<path d="' + pts.map(function (p, i) { return (i ? "L" : "M") + p.cx + "," + p.cy; }).join("") + '" class="ev-arrow" />';
    pts.forEach(function (p) {
      if (p.o.lo != null) h += '<line x1="' + p.cx + '" x2="' + p.cx + '" y1="' + Y(p.o.lo) + '" y2="' + Y(p.o.hi) + '" class="ev-cline' + (p.o.est ? " ev-dash" : "") + '"/>';
      h += '<circle cx="' + p.cx + '" cy="' + p.cy + '" r="' + p.rad + '" class="ev-fdot"/><text x="' + p.cx + '" y="' + (Math.min(p.cy - p.rad, p.o.hi != null ? Y(p.o.hi) : p.cy) - 8) + '" text-anchor="middle" class="ev-clab">' + fx(p.o.v) + "% · " + (p.r.n || "?") + " 例</text>";
    });
    box.innerHTML = '<svg role="img" aria-label="缓解率随时间">' + h + "</svg>";
  }

  /* ---------- 登记快照（ClinicalTrials.gov）：设计画成时间轴和分组条，结果画成条形图 ---------- */
  var MASK = { NONE: "开放标签", SINGLE: "单盲", DOUBLE: "双盲", TRIPLE: "三盲", QUADRUPLE: "四盲" };
  var STATUS = { COMPLETED: "已完成", ACTIVE_NOT_RECRUITING: "在随访，不再入组", RECRUITING: "正在入组", NOT_YET_RECRUITING: "尚未入组", TERMINATED: "提前终止", WITHDRAWN: "撤回", SUSPENDED: "暂停", ENROLLING_BY_INVITATION: "邀请入组", UNKNOWN: "状态不明" };
  var PHASE = { PHASE1: "I 期", PHASE2: "II 期", PHASE3: "III 期", PHASE4: "IV 期", EARLY_PHASE1: "早期 I 期", NA: "不适用" };
  var ARM = { EXPERIMENTAL: "试验组", ACTIVE_COMPARATOR: "阳性对照", PLACEBO_COMPARATOR: "安慰剂对照", NO_INTERVENTION: "不干预", OTHER: "其他", SHAM_COMPARATOR: "假手术对照" };
  function gShort(s) { s = String(s || "").replace(/\s*\b(Arm|Group|Cohort)\b\s*$/i, "").replace(/\s+/g, " ").trim(); return s.length > 30 ? s.slice(0, 29) + "…" : s; }
  var CTRL = { PLACEBO_COMPARATOR: 1, ACTIVE_COMPARATOR: 1, SHAM_COMPARATOR: 1, NO_INTERVENTION: 1 }, ARMS = [];
  function normT(x) { return String(x || "").toLowerCase().replace(/[^a-z0-9]+/g, ""); }
  function isCtrl(title) {
    if (/placebo|sham|vehicle/i.test(title)) return true;
    var n = normT(String(title).replace(/\b(arm|group|cohort)\b/ig, "")), best = null, bs = 0;
    ARMS.forEach(function (x) {
      [x.label, x.desc].concat((x.iv || []).map(function (v) { return String(v).replace(/^[A-Za-z ]+:\s*/, ""); })).forEach(function (c) {
        var m = normT(c), sc = 0; if (!m || !n) return;
        if (m === n) sc = 100 + m.length; else if (m.length > 5 && n.indexOf(m) >= 0) sc = m.length; else if (n.length > 5 && m.indexOf(n) >= 0) sc = n.length;
        if (sc > bs) { bs = sc; best = x; }
      });
    });
    return !!(best && CTRL[best.type]);
  }
  function gCls(title, i, groups) {
    if (isCtrl(title)) return "c";
    var k = groups ? groups.slice(0, i).filter(function (g) { return !isCtrl(g.t) && !/total/i.test(g.t); }).length : i;
    return k === 0 ? "a" : ["g3", "g4", "g5", "g6"][(k - 1) % 4];
  }
  function num(v) { var x = parseFloat(String(v == null ? "" : v).replace(/,/g, "")); return isNaN(x) ? null : x; }
  function ymd(s) { if (!s) return null; var m = /^(\d{4})-(\d{2})(?:-(\d{2}))?/.exec(s); return m ? +m[1] + (+m[2] - 1) / 12 + ((m[3] ? +m[3] : 15) - 1) / 365 : null; }
  function regOutcome(o) {
    var groups = o.groups || [], rows = [], allNum = true;
    (o.classes || []).forEach(function (cl) { (cl.cats || []).forEach(function (ct) {
      var label = [cl.t, ct.t].filter(Boolean).join(" · ");
      if (label || (o.classes.length > 1 || (cl.cats || []).length > 1)) rows.push({ head: esc(label || "") });
      groups.forEach(function (g, i) {
        var m = find(ct.v, function (x) { return x.g === g.id; }); if (!m) return;
        var v = num(m.v), lo = num(m.lo), hi = num(m.hi);
        if (v == null) allNum = false;
        rows.push({ l: esc(gShort(g.t)), v: v, lo: lo, hi: hi, cls: gCls(g.t, i, groups), val: esc(m.v) + (m.sp != null && m.sp !== "" ? "<small> ±" + esc(m.sp) + "</small>" : ""), t: esc(g.t) + (lo != null ? "<br>95% 区间 " + esc(m.lo) + "–" + esc(m.hi) : "") });
      });
    }); });
    var an = (o.an || []).filter(function (a) { return a.v != null || a.p != null; }).slice(0, 2).map(function (a) {
      var isHr = /hazard|odds|risk ratio/i.test(a.param || ""), hv = num(a.v), name = esc((a.param || "").replace(/\s*\(.*\)/, ""));
      if (!isHr && hv != null) return '<div class="ev-an2"><p class="ev-ebs">' + name + (a.p ? " · p " + esc(a.p) : "") + "（须线是 95% 区间）</p>" + hbars([{ l: "组间差", v: hv, lo: num(a.lo), hi: num(a.hi), cls: "a", val: esc(a.v) }], { cls: "ev-hbdiff" }) + "</div>";
      return '<p class="ev-an">' + (isHr && hv != null ? riskMeter({ hr: hv, lo: num(a.lo), hi: num(a.hi) }) + " " : "") + name + " <b>" + esc(a.v == null ? "" : a.v) + "</b>" + (a.lo != null ? "（" + esc(a.lo) + "–" + esc(a.hi) + "）" : "") + (a.p ? " · p " + esc(a.p) : "") + "</p>";
    }).join("");
    var head = '<p class="ev-rot"><i class="' + (o.type === "PRIMARY" ? "ev-tpri" : "ev-tsec") + '">' + (o.type === "PRIMARY" ? "主要" : "次要") + '</i><span class="ev-en">' + esc(o.t) + "</span>" + (o.unit ? ' <small class="ev-en">· ' + esc(o.unit) + "</small>" : "") + "</p>";
    var chart = allNum && rows.some(function (r) { return r.v != null; }) ? hbars(rows.slice(0, 28), { cls: "ev-hbreg" }) : "";
    var tbl = '<div class="ev-scroll"><table class="ev-tbl"><tr><th></th>' + groups.map(function (g) { return '<th class="ev-en">' + esc(g.t) + "</th>"; }).join("") + "</tr>" +
      (o.classes || []).map(function (cl) { return (cl.cats || []).map(function (ct) { return '<tr><td class="ev-en">' + esc([cl.t, ct.t].filter(Boolean).join(" · ")) + "</td>" + groups.map(function (g) { var m = find(ct.v, function (x) { return x.g === g.id; }); return "<td>" + (m ? esc(m.v) + (m.lo != null ? "<small>（" + esc(m.lo) + "–" + esc(m.hi) + "）</small>" : "") : "") + "</td>"; }).join("") + "</tr>"; }).join(""); }).join("") + "</table></div>";
    return '<div class="ev-rout">' + head + (chart || tbl) + an + (chart ? nums("看数字", tbl) : "") + "</div>";
  }
  function regHtml(R) {
    if (!R || R.err || !R.data) return '<p class="ev-cap">登记快照读不到。</p>';
    var s = R.data, h = "", res = s.results;
    ARMS = s.arms || [];
    /* 设计：时间轴 + 每组人数 + 地区 */
    var groupsN = [];
    if (res && res.baseline && res.baseline.n && res.baseline.n.length) {
      res.baseline.groups.forEach(function (g, i) { var c = find(res.baseline.n, function (x) { return x.g === g.id; }); if (c && !/total/i.test(g.t)) groupsN.push([num(c.v) || 0, gCls(g.t, i, res.baseline.groups), esc(g.t) + "：" + esc(c.v) + " 例", gShort(g.t)]); });
    }
    var facts = '<div class="ev-dchips"><span>' + esc((s.phases || []).map(function (p) { return PHASE[p] || p; }).join(" / ")) + "</span><span>" + (s.allocation === "RANDOMIZED" ? "随机" : s.allocation === "NON_RANDOMIZED" ? "非随机" : "单组") + "</span><span>" + esc(MASK[s.masking] || "") + "</span><span>" + esc(STATUS[s.status] || s.status) + "</span><span>" + nfmt(s.enroll) + " 例" + (s.enroll_type === "ESTIMATED" ? "（计划）" : "") + "</span><span>申办方 " + esc(s.sponsor) + "</span></div>";
    var alloc = groupsN.length > 1 ? '<p class="ev-ebs">每组入组人数</p><div class="ev-alloc">' + groupsN.map(function (g) { return '<i class="ev-c-' + g[1] + '" style="flex:' + g[0] + '"' + tipAttr(g[2]) + "><b>" + esc(g[3]) + "</b><em>" + nfmt(g[0]) + "</em></i>"; }).join("") + "</div>" : "";
    var ctry = (s.countries || []).slice(0, 8).map(function (c) { return { l: esc(c[0]), v: c[1], cls: "c", val: c[1] + " 个" }; });
    h += '<div class="ev-two"><article class="ev-card"><div class="ev-ch"><h3>设计与进度</h3><a class="ev-lchip" href="https://clinicaltrials.gov/study/' + esc(s.nct) + '" target="_blank" rel="noopener">' + esc(s.nct) + "</a></div>" + facts +
      '<div class="ev-tline" data-timeline="1"></div>' + alloc + "</article>" +
      '<article class="ev-card"><div class="ev-ch"><h3>在哪些地方做 · ' + (s.sites || 0) + " 个中心</h3></div>" + (ctry.length ? hbars(ctry) : '<p class="ev-cap">登记没写中心。</p>') + (s.countries && s.countries.length > 8 ? '<p class="ev-cap">另有 ' + (s.countries.length - 8) + " 个国家或地区。</p>" : "") + "</article></div>";
    /* 登记库里的结果 */
    if (res && res.outcomes && res.outcomes.length) {
      var outs = res.outcomes.filter(function (o) { return o.type === "PRIMARY"; }).concat(res.outcomes.filter(function (o) { return o.type !== "PRIMARY"; }).slice(0, 3));
      h += '<article class="ev-card ev-regres"><div class="ev-ch"><h3>登记库里的结果</h3><span class="ev-cap">申办方上传到 ClinicalTrials.gov 的数，截止日可能和论文不同</span></div>' + outs.map(regOutcome).join("") + "</article>";
    }
    if (res && res.ae && res.ae.groups && res.ae.groups.length) {
      var pct = function (x) { return x && x[1] ? Math.round(x[0] / x[1] * 1000) / 10 : null; }, rows = [];
      [["严重不良事件", "serious"], ["死亡", "death"], ["其他不良事件（≥" + (res.ae.threshold || 5) + "%）", "other"]].forEach(function (ra) {
        rows.push({ head: ra[0] });
        res.ae.groups.forEach(function (g, i) { var x = g[ra[1]]; if (!x || x[0] == null) return; rows.push({ l: esc(gShort(g.t)), v: pct(x), cls: gCls(g.t, i, res.ae.groups), val: pct(x) + "%", t: esc(g.t) + "：" + x[0] + "/" + x[1] }); });
      });
      var top = (res.ae.serious || []).slice(0, 6), trows = [];
      top.forEach(function (e) { trows.push({ head: esc(e.term) }); res.ae.groups.forEach(function (g, i) { var x = find(e.s, function (y) { return y.g === g.id; }); if (!x) return; trows.push({ l: esc(gShort(g.t)), v: x.at ? Math.round(x.n / x.at * 1000) / 10 : 0, cls: gCls(g.t, i, res.ae.groups), val: x.n + "/" + x.at }); }); });
      h += '<div class="ev-two"><article class="ev-card"><div class="ev-ch"><h3>不良事件（登记库）</h3></div>' + hbars(rows, { cls: "ev-hbsafe" }) + "</article>" +
        (trows.length ? '<article class="ev-card"><div class="ev-ch"><h3>最常见的严重不良事件</h3><span class="ev-cap">占各组人数 %</span></div>' + hbars(trows, { cls: "ev-hbsafe" }) + "</article>" : "") + "</div>";
    }
    if (!res) h += '<p class="ev-cap">登记库里还没有上传结果。</p>';
    /* 文字材料收起来 */
    var txt = '<div class="ev-txt"><details><summary>分组与给药</summary><ul class="ev-arms">' + (s.arms || []).map(function (a) { return "<li><b>" + esc(a.label) + "</b>" + (a.type ? '<small class="ev-tn">' + esc(ARM[a.type] || a.type) + "</small>" : "") + (a.desc ? '<p class="ev-en">' + esc(a.desc) + "</p>" : "") + "</li>"; }).join("") + "</ul></details>" +
      '<details><summary>登记的终点（主要 ' + (s.primary || []).length + "，次要 " + (s.secondary || []).length + '）</summary><ul class="ev-notes ev-en">' + (s.primary || []).map(function (o) { return "<li><b>主要</b> " + esc(o.m) + (o.t ? " <small>· " + esc(o.t) + "</small>" : "") + "</li>"; }).join("") + (s.secondary || []).map(function (o) { return "<li>" + esc(o.m) + "</li>"; }).join("") + "</ul></details>" +
      (s.criteria ? '<details><summary>入排标准（原文）</summary><pre class="ev-crit">' + esc(s.criteria) + "</pre></details>" : "") +
      (res && res.baseline && res.baseline.measures && res.baseline.measures.length ? '<details><summary>基线特征（登记库）</summary><div class="ev-scroll"><table class="ev-tbl ev-en"><tr><th></th>' + res.baseline.groups.map(function (g) { return "<th>" + esc(g.t) + "</th>"; }).join("") + "</tr>" +
        res.baseline.measures.slice(0, 8).map(function (m) { return (m.classes || []).map(function (cl) { return (cl.cats || []).slice(0, 6).map(function (ct) { return "<tr><td>" + esc([m.t, cl.t, ct.t].filter(Boolean).join(" · ")) + "</td>" + res.baseline.groups.map(function (g) { var x = find(ct.v, function (y) { return y.g === g.id; }); return "<td>" + (x ? esc(x.v) + (x.sp ? " ±" + esc(x.sp) : "") : "") + "</td>"; }).join("") + "</tr>"; }).join(""); }).join(""); }).join("") + "</table></div></details>" : "") + "</div>";
    h += '<article class="ev-card">' + txt + "</article>";
    return section("登记信息", "ClinicalTrials.gov", h);
  }
  function timeline(box, s) {
    var W0 = box.clientWidth; if (!W0) return;
    var now = new Date(), today = now.getFullYear() + now.getMonth() / 12 + (now.getDate() - 1) / 365;
    var ev = [["开始入组", ymd(s.start)], ["主要终点完成", ymd(s.pc)], ["全部完成", ymd(s.done)], ["结果上传", ymd(s.results_posted)]].filter(function (e) { return e[1] != null; });
    if (!ev.length) { box.innerHTML = ""; return; }
    var t0 = Math.min.apply(null, ev.map(function (e) { return e[1]; }).concat([today])) - 0.3, t1 = Math.max.apply(null, ev.map(function (e) { return e[1]; }).concat([today])) + 0.3;
    var mg = 14, AX = 46, H = 112, X = function (v) { return mg + (v - t0) / (t1 - t0) * (W0 - 2 * mg); }, h = "";
    h += '<line x1="' + mg + '" x2="' + (W0 - mg) + '" y1="' + AX + '" y2="' + AX + '" class="ev-tlaxis"/>';
    var dS = ymd(s.start), dP = ymd(s.pc);
    if (dS != null && dP != null) h += '<line x1="' + X(dS) + '" x2="' + X(Math.min(dP, Math.max(dS, today))) + '" y1="' + AX + '" y2="' + AX + '" class="ev-tlrun"/>' + (dP > today ? '<line x1="' + X(Math.max(dS, today)) + '" x2="' + X(dP) + '" y1="' + AX + '" y2="' + AX + '" class="ev-tlplan"/>' : "");
    var step = t1 - t0 > 9 ? 2 : 1;
    for (var y = Math.ceil(t0); y <= t1; y += step) h += '<line x1="' + X(y) + '" x2="' + X(y) + '" y1="' + (AX - 3) + '" y2="' + (AX + 3) + '" class="ev-tlaxis"/><text x="' + X(y) + '" y="' + (H - 4) + '" text-anchor="middle" class="ev-ax">' + y + "</text>";
    /* 标签排位：上一、下一、上二、下二，挨得近就换一行 */
    var rows = [AX - 14, AX + 22, AX - 30, AX + 38], used = [[], [], [], []];
    function place(x, txt) {
      var w = txt.length * 12 + 10, cx = Math.max(w / 2, Math.min(W0 - w / 2, x));
      for (var k = 0; k < rows.length; k++) if (used[k].every(function (u) { return cx + w / 2 < u[0] || cx - w / 2 > u[1]; })) { used[k].push([cx - w / 2, cx + w / 2]); return [cx, rows[k]]; }
      return [cx, rows[0]];
    }
    var tp = place(X(today), "今天");
    h += '<line x1="' + X(today) + '" x2="' + X(today) + '" y1="' + (tp[1] + 4) + '" y2="' + (AX + 8) + '" class="ev-today"/><text x="' + tp[0] + '" y="' + tp[1] + '" text-anchor="middle" class="ev-tltoday">今天</text>';
    ev.forEach(function (e) { var p = place(X(e[1]), e[0]); h += '<line x1="' + X(e[1]) + '" x2="' + X(e[1]) + '" y1="' + AX + '" y2="' + (p[1] < AX ? p[1] + 4 : p[1] - 11) + '" class="ev-tltick"/><circle cx="' + X(e[1]) + '" cy="' + AX + '" r="5" class="ev-tldot' + (e[1] > today ? " ev-future" : "") + '"/><text x="' + p[0] + '" y="' + p[1] + '" text-anchor="middle" class="ev-tllab">' + e[0] + "</text>"; });
    box.innerHTML = '<svg viewBox="0 0 ' + W0 + " " + H + '" width="100%" height="' + H + '" role="img" aria-label="试验进度">' + h + "</svg>";
  }


  /* ---------- 总调度 ---------- */
  function renderAll() {
    var d = BY[st.d];
    renderNav();
    document.body.classList.toggle("ev-isdetail", !!st.t);
    if (st.t) { var t = itemOf(d, st.t); if (t) { renderDetail(d, t); document.title = (d.view === "board" ? t.tn : t.n || t.tn) + " · 临床证据"; return; } st.t = null; }
    document.title = d.n + " · 临床证据";
    if (d.view === "wall") renderWall(d); else renderBoard(d);
  }
  readHash();
  renderAll();
  var rt, lastW = innerWidth;
  addEventListener("resize", function () { if (Math.abs(innerWidth - lastW) < 40) return; lastW = innerWidth; clearTimeout(rt); rt = setTimeout(renderAll, 150); });
  addEventListener("popstate", function () { readHash(); renderAll(); });
  window.__ev = { st: st, BY: BY, indirect: indirect, band: band, bval: bval, renderAll: renderAll, go: go };
})();
