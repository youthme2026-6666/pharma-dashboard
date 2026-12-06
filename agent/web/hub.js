/* 全景页（/hub/）：搜索整个项目里的公司、药物、技术、疾病、关键物料、靶点，看一个实体在各模块里的概况，再跳过去。
   数据在 #hb-data（agent/core/hub.py 生成）：e = {键: 实体}，t = {试验 id: 试验}，terms = 中英术语。
   网址 #co/az 打开一个实体；脚本只在 data-draw 元素里写内容。 */
(function () {
  'use strict';
  const D = JSON.parse(document.getElementById('hb-data').textContent);
  const E = D.e, TR = D.t, TM = D.terms;
  const $ = s => document.querySelector(s);
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const T = k => { const t = TM[k] || { zh: k, en: '' }; return `${esc(t.zh)}<span class="hb-en">${esc(t.en)}</span>`; };
  const TZ = k => (TM[k] || { zh: k }).zh;
  const KINDS = ['co', 'drug', 'tech', 'dis', 'mat', 'tgt'];
  const MOD_C = { hub_m_dash: 1, hub_m_pyr: 4, hub_m_clin: 3, hub_m_space: 7, hub_m_box: 2, hub_m_tree: 5, hub_m_compare: 1 };
  const mc = m => `var(--cds-chart-categorical-${MOD_C[m] || 1})`;
  const ST_C = { positive: 'var(--color-ok)', mixed: 'var(--cds-chart-categorical-4)', negative: 'var(--color-bad)', ongoing: 'var(--cds-chart-categorical-1)', terminated: 'var(--color-fg-muted)' };
  const draw = n => document.querySelector(`[data-draw="${n}"]`);

  /* ---------- 搜索 ---------- */
  const LIST = Object.keys(E).map(k => {
    const e = E[k];
    return { k, e, hay: [e.n, e.en, e.id].concat(e.al || []).filter(Boolean).join(' ').toLowerCase(), cov: e.mods.length };
  });
  const S = { q: '', kind: '', key: null };
  function results() {
    const q = S.q.trim().toLowerCase();
    let r = LIST.filter(x => (!S.kind || x.e.k === S.kind) && (!q || x.hay.includes(q)));
    const score = x => {
      if (!q) return 0;
      const n = (x.e.n || '').toLowerCase(), en = (x.e.en || '').toLowerCase();
      return n === q || en === q || x.e.id === q ? 0 : n.startsWith(q) || en.startsWith(q) ? 1 : 2;
    };
    r.sort((a, b) => score(a) - score(b) || b.cov - a.cov || KINDS.indexOf(a.e.k) - KINDS.indexOf(b.e.k) || String(a.e.n).localeCompare(String(b.e.n), 'zh'));
    return r;
  }
  const dots = e => `<span class="hb-dots" aria-label="出现在 ${e.mods.length} 个模块">${e.mods.map(m => `<i class="hb-dot" style="--c:${mc(m.m)}" title="${esc(TZ(m.m))}"></i>`).join('')}</span>`;
  function renderList() {
    const r = results(), LIM = 120;
    const el = draw('hb-list');
    if (!r.length) { el.innerHTML = '<div class="hb-more">没有找到。换个写法，或者用英文名、代码试试。</div>'; return; }
    el.innerHTML = r.slice(0, LIM).map(x => `<a href="#${esc(x.k)}" class="${x.k === S.key ? 'on' : ''}"><span class="hb-nm">${esc(x.e.n)}</span>${dots(x.e)}<span class="hb-k">${esc(TZ('hub_' + x.e.k))}${x.e.en ? ' · ' + esc(x.e.en) : ''}</span></a>`).join('')
      + (r.length > LIM ? `<div class="hb-more">另有 ${r.length - LIM} 项，输入更多字缩小范围</div>` : '');
  }

  /* ---------- 数字格式（数字都来自数据） ---------- */
  const pct = (v, signed) => v == null || !isFinite(v) ? '—' : (signed && v > 0 ? '+' : '') + (v * 100).toFixed(1) + '%';
  function val(r) {
    const [, v, type, cur] = r;
    if (type === 'money') { const yi = v / 100; return `${yi >= 100 ? yi.toFixed(0) : yi >= 10 ? yi.toFixed(1) : yi.toFixed(2)} ${esc(D.cur[cur] || '亿 ' + (cur || ''))}`; }
    if (type === 'pct') return `<span class="${r[0] === 'yoy' ? (v > 0 ? 'hb-up' : v < 0 ? 'hb-down' : '') : ''}">${pct(v, r[0] === 'yoy')}</span>`;
    if (type === 'status') { const s = D.status[v] || { zh: v, en: '' }; return `${esc(s.zh)}<span class="hb-en">${esc(s.en)}</span>`; }
    if (type === 'int') return String(v);
    return esc(v);
  }

  /* ---------- 实体页 ---------- */
  const name = k => (E[k] || {}).n || k;
  const link = k => E[k] ? `<a href="#${esc(k)}">${esc(name(k))}</a>` : '';
  function card(x) {
    const head = x.href ? `<a href="${esc(x.href)}">${T(x.m)}</a><span class="hb-open">打开 ↗</span>` : T(x.m);
    let h = `<section class="hb-card" style="--c:${mc(x.m)}"><h3>${head}</h3>`;
    if (x.rows) h += `<dl>${x.rows.map(r => `<dt>${T(r[0])}</dt><dd class="${r[2] === 'text' ? '' : 'hb-num'}">${val(r)}</dd>`).join('')}</dl>`;
    const links = (x.links || []).map(l => `<a href="${esc(l[1])}">${T(l[0])} ↗</a>`).concat((x.arenas || []).map(a => `<a href="${esc(a[1])}">${esc(a[0])} ↗</a>`));
    if (x.arenas && x.arenas.length) h += `<p class="hb-cnote">${T('hub_arenas')}</p>`;
    if (links.length) h += `<div class="hb-clinks">${links.join('')}</div>`;
    if (x.note) h += `<p class="hb-cnote">${esc(x.note)}</p>`;
    return h + '</section>';
  }
  function trialTable(ids, e, all) {
    const LIM = 12, list = all ? ids : ids.slice(0, LIM);
    const showDrug = e.k !== 'drug', showDis = e.k !== 'dis';
    const rows = list.map(id => TR[id]).filter(Boolean).map(t => `<tr><td>${t.a ? `<a href="${esc(t.a)}">${esc(t.n)}</a>` : esc(t.n)}</td>${showDrug ? `<td>${link(t.drug)}</td>` : ''}${showDis ? `<td>${link(t.dis)}</td>` : ''}<td>${esc(t.set || '')}</td><td>${esc(t.ph || '')}</td><td><span class="hb-st" style="--c:${ST_C[t.st] || 'var(--color-fg-muted)'}"><i></i>${esc(t.stn || '')}</span></td><td class="hb-num">${esc(t.d || '—')}</td></tr>`).join('');
    return `<div class="hb-scroll"><table class="hb-tbl"><thead><tr><th>${T('hub_trial')}</th>${showDrug ? `<th>${T('hub_drug')}</th>` : ''}${showDis ? `<th>${T('hub_dis')}</th>` : ''}<th>${T('hub_setting')}</th><th>${T('hub_trial_phase')}</th><th>${T('hub_result')}</th><th>${T('hub_readout')}</th></tr></thead><tbody>${rows}</tbody></table></div>`
      + (!all && ids.length > LIM ? `<div class="hb-chips" style="margin-top:6px"><button type="button" data-more="trials">展开全部 ${ids.length} 项</button></div>` : '');
  }
  function related(e, open) {
    const R = e.rel || {}, LIM = 30;
    const groups = KINDS.filter(k => (R[k] || []).length).map(k => {
      const l = R[k], all = open[k], shown = all ? l : l.slice(0, LIM);
      return `<h4>${T('hub_' + k)} · ${l.length}</h4><div class="hb-chips">${shown.map(x => `<a href="#${esc(x)}">${esc(name(x))}</a>`).join('')}${!all && l.length > LIM ? `<button type="button" data-more="${k}">另外 ${l.length - LIM} 个</button>` : ''}</div>`;
    });
    return groups.length ? `<section class="hb-sec hb-rel"><h3>${T('hub_related')}</h3>${groups.join('')}</section>` : '';
  }
  const OPEN = {};
  function renderEntity() {
    const el = draw('hb-ent'), k = S.key, e = k && E[k];
    if (!e) { el.innerHTML = home(); return; }
    const open = OPEN[k] || (OPEN[k] = {});
    const go = e.mods.filter(x => x.href).map(x => `<a href="${esc(x.href)}" style="--c:${mc(x.m)}"><i class="hb-dot" style="--c:${mc(x.m)}"></i>在${esc(TZ(x.m))}里看 ↗</a>`).join('');
    const clin = e.mods.find(x => x.m === 'hub_m_clin');
    el.innerHTML = `<div class="hb-tag">${T('hub_' + e.k)} · ${T('hub_modules')} ${e.mods.length}</div>
      <h2>${esc(e.n)}${e.en ? ` <span class="hb-en">${esc(e.en)}</span>` : ''}</h2>
      ${(e.al || []).length ? `<p class="hb-al">也叫 ${e.al.map(esc).join(' · ')}</p>` : ''}
      ${go ? `<div class="hb-go">${go}</div>` : ''}
      <div class="hb-cards">${e.mods.map(card).join('')}</div>
      ${clin && clin.trials.length ? `<section class="hb-sec"><h3>${T('hub_n_trials')} · ${clin.trials.length}</h3>${trialTable(clin.trials, e, open.trials)}</section>` : ''}
      ${related(e, open)}`;
  }
  function home() {
    const c = D.meta.counts;
    const top = kind => LIST.filter(x => x.e.k === kind).sort((a, b) => b.cov - a.cov || (b.e.rel ? Object.values(b.e.rel).flat().length : 0) - (a.e.rel ? Object.values(a.e.rel).flat().length : 0)).slice(0, 16);
    return `<div class="hb-stats">${KINDS.filter(k => c[k]).map(k => `<div><b>${c[k]}</b><span>${T('hub_' + k)}</span></div>`).join('')}</div>
      <p class="hb-empty">左边搜索或点一个名字。下面是在最多模块里出现的：</p>
      ${['co', 'drug', 'tech'].map(k => `<section class="hb-sec hb-rel"><h4>${T('hub_' + k)}</h4><div class="hb-chips">${top(k).map(x => `<a href="#${esc(x.k)}">${esc(x.e.n)}</a>`).join('')}</div></section>`).join('')}`;
  }

  /* ---------- 事件 ---------- */
  function readHash() {
    const h = decodeURIComponent((location.hash || '').replace(/^#/, ''));
    S.key = E[h] ? h : null;
    renderEntity(); renderList();
    if (S.key) { const a = draw('hb-list').querySelector('a.on'); if (a && a.scrollIntoView) a.scrollIntoView({ block: 'nearest' }); }
  }
  const q = document.querySelector('[data-hb="q"]');
  let tm = 0;
  q.addEventListener('input', () => { clearTimeout(tm); tm = setTimeout(() => { S.q = q.value; renderList(); }, 80); });
  q.addEventListener('keydown', ev => { if (ev.key === 'Enter') { const r = results(); if (r.length) location.hash = r[0].k; } });
  document.querySelector('.hb-kinds').addEventListener('click', ev => {
    const b = ev.target.closest('[data-kind]'); if (!b) return;
    S.kind = b.dataset.kind;
    document.querySelectorAll('.hb-kinds [data-kind]').forEach(x => x.classList.toggle('on', x === b));
    renderList();
  });
  draw('hb-ent').addEventListener('click', ev => {
    const b = ev.target.closest('[data-more]'); if (!b || !S.key) return;
    (OPEN[S.key] || (OPEN[S.key] = {}))[b.dataset.more] = true; renderEntity();
  });
  window.addEventListener('hashchange', () => { readHash(); window.scrollTo(0, 0); });
  readHash();
})();
