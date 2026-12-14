/* 注入到公司页末尾：页面画完后把要核对的内容写进 <script id="__audit">，供 --dump-dom 取出 */
(function () {
  function T(s) { return (s || '').replace(/\s+/g, ' ').trim(); }
  function num(s) { if (s == null) return null; var m = String(s).replace(/,/g, '').match(/-?\d+(?:\.\d+)?/); return m ? parseFloat(m[0]) : null; }
  function run() {
    var o = {};
    var eb = document.getElementById('dash-errors'); o.err = eb && !eb.hidden ? T(eb.textContent) : null;
    o.take = Array.prototype.map.call(document.querySelectorAll('.ly-take'), function (e) { return T(e.innerText); });
    o.kpis = Array.prototype.map.call(document.querySelectorAll('.ly-kpi'), function (e) { return [e.id, T((e.querySelector('.ly-kpi-num') || {}).innerText), T(e.innerText).slice(0, 120)]; });
    o.nav = Array.prototype.map.call(document.querySelectorAll('.ly-module-nav button'), function (b) { return [b.getAttribute('aria-controls'), T(b.textContent), b.className]; });
    o.cards = Array.prototype.map.call(document.querySelectorAll('article.ly-card'), function (e) {
      var h = e.querySelector('.ly-card-title, h2'); var txt = T(e.innerText);
      return { id: e.id, title: T(h ? h.innerText : ''), len: txt.length, absent: /暂未收录|暂无分产品|当前未收录|暂无这一期间|本期没有可用的正营收|无法绘制|无法按收入/.test(txt), stmtFrag: /利润表 · \d{4}|未列金额/.test(txt) && /heat|tree|product/.test(e.id), text: txt.slice(0, 400) };
    });
    var nca = document.querySelector('section.ly-nca'); o.nca = nca ? T(nca.innerText).slice(0, 300) : null;
    var stmt = document.querySelector('[data-co="stmt-note"]'); o.stmtNote = stmt ? T(stmt.innerText) : null;
    function card(id) { var e = document.getElementById(id); return e ? T(e.innerText) : ''; }
    o.balance = card('balance').slice(0, 900);
    o.funds = card('funds').slice(0, 1600);
    o.cashflow = card('cashflow').slice(0, 700);
    o.market = card('market').slice(0, 600);
    var ev = document.getElementById('events'); o.events = ev ? Array.prototype.map.call(ev.querySelectorAll('tbody tr'), function (r) { return T(r.innerText).slice(0, 140); }) : [];
    o.mixTop = (function () { var r = document.querySelector('#mix [data-draw="mixlist"] .ly-mixrow:not(.ly-mixhead)'); return r ? T(r.innerText) : null; })();
    o.productTitle = card('product').slice(0, 160);
    var tn = document.querySelector('#tree [data-draw="tree"] .ly-card-note'); o.treeNote = tn ? T(tn.innerText) : null;
    o.order = Array.prototype.map.call(document.querySelectorAll('main article.ly-card[id]'), function (e) { return e.id; });
    o.docH = document.documentElement.scrollHeight;
    var s = document.createElement('script'); s.type = 'application/json'; s.id = '__audit'; s.textContent = JSON.stringify(o); document.body.appendChild(s);
  }
  if (document.readyState === 'complete') setTimeout(run, 2500); else window.addEventListener('load', function () { setTimeout(run, 2500); });
})();
