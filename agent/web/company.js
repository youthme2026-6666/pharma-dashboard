/* Module links do not overwrite the selected quarter, product or report in the hash. */
(() => {
  'use strict';
  /*NORMALIZE*/
  const data = /*COMPANY_DATA*/null;
  const find = id => document.getElementById(id);
  const el = (tag, name, text) => {
    const node = document.createElement(tag);
    if (name) node.className = name;
    if (text) node.textContent = text;
    return node;
  };
  const reportSections = new Map([
    ['income','statement'], ['balance','balance-statement'], ['cashflow','cashflow']
  ]);
  const focusSection = id => {
    const node = find(id);
    if (!node) return;
    if (id === 'filings' && ['product','segment','geography'].includes(dash.params().report)) {
      const breakdown = node.querySelector('details.ly-breakdown');
      if (breakdown) breakdown.open = true;
    }
    node.tabIndex = -1;
    node.focus({preventScroll:true});
    node.scrollIntoView({block:'start'});
  };
  const openSection = (view, params = {}) => {
    dash.setParams({...params,view});
    // The dashboard schedules a redraw before the selected table can be measured.
    setTimeout(()=>focusSection(view),0);
  };
  const jump = (id, name) => {
    const button = el('button', 'ly-btn', name);
    button.type = 'button';
    button.setAttribute('aria-controls', id);
    button.onclick = () => focusSection(id);
    return button;
  };
  for (const button of document.querySelectorAll('[data-report-link]')) {
    const target = reportSections.get(button.dataset.reportLink);
    if (target) button.onclick = () => openSection(target);
  }
  const nav = el('nav', 'ly-module-nav');
  nav.setAttribute('aria-label', '公司模块');
  const list = el('details', 'ly-module-more');
  list.append(el('summary', '', '全部模块'));
  const grid = el('div', 'ly-module-grid');
  for (const [id, name] of Object.entries(data.sections)) {
    const button = jump(id, name);
    if (data.inactive[id]) {
      button.classList.add('ly-module-missing');
      button.title = data.inactive[id];
      button.append(el('small', '', '暂缺'));
    }
    grid.append(button);
  }
  list.append(grid);
  const links = el('div', 'ly-module-links');
  for (const id of ['mix','heat','tree','product','filings','cashflow','events']) links.append(jump(id, data.sections[id]));
  nav.append(links, list);
  find('overview').after(nav);

  const profile = window.__COMPANY__ || {};
  const rows = window.__DASH_DATA__.product_revenue;
  const active = new Set(rows.map(r => r.product));
  const options = [];
  for (const [member, item] of Object.entries(data.items)) {
    const name = profile.product_names?.[member] || member;
    if (active.has(name)) options.push({...item, name, member});
  }
  const followView = () => {
    const {view, report} = dash.params();
    if (view === 'products') return find('heat').scrollIntoView();
    // Old disclosures URLs used one shared card and a report tab.
    if (view === 'filings') focusSection(reportSections.get(report) || 'filings');
    else if ([...reportSections.values()].includes(view)) focusSection(view);
  };
  requestAnimationFrame(followView);
  window.addEventListener('hashchange',()=>setTimeout(followView,0));
  // Only use fiscal periods and currencies reconciled to the income statement at build time.
  if (profile.revenue_pairs?.length && find('growth')?.querySelector('.ly-growth-revenue')) {
    const key = r => r.fy + r.fp;
    const previous = p => String(Number(p.slice(0,4)) - 1) + p.slice(4);
    const income = new Map(profile.filings.income.map(r => [key(r),r]));
    const pairs = profile.revenue_pairs.slice().sort((a,b) =>
      income.get(b).pe.localeCompare(income.get(a).pe) || income.get(a).m - income.get(b).m);
    const labels = {product:'产品',segment:'业务分部',geography:'地区',income:'总营收'};
    const format = n => n.toLocaleString('zh-CN',{maximumFractionDigits:6});
    const signed = n => (n > 0 ? '+' : '') + format(n);
    const unit = '百万' + profile.currency_zh;
    const members = (axis,p) => new Map(profile.filings.segments
      .filter(r => r.axis === axis && key(r) === p).map(r => [r.member,r]));
    const contributions = (axis,p,prior) => {
      const totals = profile.revenue_axes[axis];
      if (!totals?.[p] || !totals[prior]) return [];
      const current = members(axis,p), before = members(axis,prior);
      const list = [];
      for (const [member,r] of current) {
        const old = before.get(member);
        if (!old) continue;
        list.push({name:r.zh || r.en || member, id:member, value:r.v - old.v, old:old.v, now:r.v});
      }
      return list.sort((a,b) => Math.abs(b.value) - Math.abs(a.value));
    };
    dash.draw('growthRevenue',host => {
      const state = dash.params(), kpis = dash.data('kpi').data;
      const latest = kind => kpis.filter(r=>r.kind===kind).map(r=>r.period).sort().pop();
      const header = kpis.some(r=>r.period===state.q) ? state.q : latest('q') || latest('y');
      const target = /^\d{4}$/.test(header) ? header + 'FY' : header;
      const p = state.growthFor===header && pairs.includes(state.growthPeriod) ? state.growthPeriod :
        pairs.includes(target) ? target : pairs.find(k=>income.get(k).pe<=income.get(target)?.pe) || pairs[0];
      const prior = previous(p), now = income.get(p).revenue, old = income.get(prior).revenue;
      const delta = now - old;
      const series = new Map();
      for (const a of ['product','segment','geography']) {
        const parts = contributions(a,p,prior);
        if (parts.length) series.set(a,parts);
      }
      series.set('income',[{name:prior,value:old,id:'revenue'}, {name:p,value:now,id:'revenue'}]);
      const axis = series.has(state.growthAxis) ? state.growthAxis : series.keys().next().value;
      const totalOnly = axis==='income', rows = series.get(axis);
      const focus = host.contains(document.activeElement) ? document.activeElement : null;
      const toolbar = el('div','ly-card-head'), tabs = el('div','ly-chips');
      tabs.setAttribute('role','group');
      tabs.setAttribute('aria-label','营收同比变化的拆分方式');
      for (const a of series.keys()) {
        const b = el('button','',labels[a]);
        b.type = 'button';
        b.dataset.growthAxis = a;
        b.setAttribute('aria-pressed',String(a===axis));
        b.onclick = () => dash.setParams({growthAxis:a});
        tabs.append(b);
      }
      const select = el('select','dash-select');
      select.setAttribute('aria-label','选择收入同比期间');
      select.replaceChildren(...pairs.map(k=>new Option(k+' 与 '+previous(k),k)));
      select.value = p;
      select.onchange = () => dash.setParams({growthPeriod:select.value,growthFor:header});
      toolbar.append(tabs,select);
      const summary = el('div','ly-growth-summary');
      summary.append(el('span','ly-num',prior+'  '+format(old)+' → '+p+'  '+format(now)+' '+unit),
        el('b','ly-num '+(delta>0?'ly-up':delta<0?'ly-down':''),'同比 '+signed(delta)+(old>0?'（'+(delta>0?'+':'')+(delta/old*100).toFixed(1)+'%）':'')));
      const chart = el('div','ly-growth-chart');
      const max = Math.max(...rows.map(r=>Math.abs(r.value))) || 1;
      const diverging = !totalOnly || rows.some(r=>r.value<0);
      for (const r of rows) {
        const row = el('div','ly-growth-row');
        const name = el('span','',r.name);
        if (!totalOnly) name.append(el('small','ly-en',format(r.old)+' → '+format(r.now)));
        const svg = d3.create('svg').attr('viewBox','0 0 200 18').attr('preserveAspectRatio','none').attr('aria-hidden','true');
        const mid = diverging ? 100 : 0, end = mid + (diverging ? 100 : 200)*r.value/max;
        svg.append('line').attr('x1',mid).attr('x2',mid).attr('y2',18).attr('stroke','var(--color-fg-muted)');
        svg.append('rect').attr('x',Math.min(mid,end)).attr('y',2).attr('width',Math.abs(end-mid)).attr('height',14).attr('rx',2)
          .attr('fill',totalOnly ? dash.colors[0] : r.value<0 ? 'var(--color-bad)' : 'var(--color-ok)');
        row.append(name,svg.node(),el('span','ly-num',totalOnly ? format(r.value) : signed(r.value)));
        chart.append(row);
      }
      const residual = delta - rows.reduce((s,r)=>s+r.value,0);
      const note = el('p','ly-card-note', (target!==p ? '与页头期间不同。' : '') +
        (totalOnly ? '按利润表比较同一财务期间的营收。' :
          '按'+labels[axis]+'列示两期均披露的同一项目对营收变动的贡献，单位为'+unit+'。'+
          (Math.abs(residual)>0.000001 ? '总变化与已列项目变化之差为 '+signed(residual)+'，含未同列项目或舍入差。' : ''))+
        '以上金额不代表销量、价格或汇率贡献。');
      const source = el('button','ly-btn','查看'+labels[axis]+'明细与出处');
      source.type = 'button';
      source.dataset.growthSource = axis;
      source.onclick = () => openSection(totalOnly?'statement':'filings',
        {report:axis,detail:p,detailFor:header,metric:rows[0].id});
      host.dataset.period = p;
      host.replaceChildren(toolbar,summary,chart,note,source);
      if (focus?.tagName==='SELECT') select.focus({preventScroll:true});
      else if (focus?.dataset.growthAxis) tabs.querySelector('[aria-pressed="true"]').focus({preventScroll:true});
    });
  }
  if (!options.length) {
    // Keep the three product anchors. Only offer classifications actually present
    // in the filings, with their own periods and a link back to the same table.
    const filings = profile.filings;
    if (!filings?.income?.length) return;
    const terms = window.__GLOSSARY__.terms;
    const labels = {segment:'segment', geography:'geography', income:'income_statement'};
    const records = {income:filings.income};
    for (const axis of ['segment','geography']) {
      records[axis] = filings.segments.filter(r=>r.axis===axis && r.v!=null);
    }
    const axes = Object.keys(labels).filter(a=>records[a].length);
    const period = r => r.fy + r.fp;
    const amount = v => v == null ? '未列金额' : v.toLocaleString('zh-CN',{maximumFractionDigits:6});
    const unit = '百万' + profile.currency_zh;
    const native = axis => [...new Map(records[axis].map(r=>[period(r),r])).values()]
      .sort((a,b)=>b.pe.localeCompare(a.pe) || Number(b.fp==='FY')-Number(a.fp==='FY'));
    const sheetRows = (axis, p) => {
      const here = records[axis].filter(r=>period(r)===p);
      if (axis !== 'income') return here.map(r=>({...r, id:r.member, legacyId:JSON.stringify([r.member,r.group])})).sort((a,b)=>b.v-a.v);
      if (!here.length) return [];
      const r = here[0];
      return ['revenue','rnd','net_income'].filter(k=>k==='revenue'||r[k]!=null)
        .map(k=>({...r, id:k, zh:terms[k].zh, en:terms[k].en, v:r[k]}));
    };
    const panel = id => {
      const box = el('div','ly-reported');
      find(id).append(box);
      return box;
    };
    const tools = panel('heat'), choices = panel('tree'), detail = panel('product');
    tools.dataset.draw = 'reportedExplorer';
    detail.setAttribute('aria-live','polite');
    const tabs = el('div','ly-chips'), select = el('select','dash-select');
    tabs.setAttribute('role','group');
    tabs.setAttribute('aria-label','查看已披露的报表口径');
    select.setAttribute('aria-label','选择已披露的报表期间');
    const line = el('div','ly-card-head');
    line.append(tabs,select);
    const note = el('p','ly-card-note');
    tools.append(line,note);
    const buttons = axes.map(axis=>{
      const term = terms[labels[axis]];
      const b = el('button','',term.zh);
      b.type = 'button';
      b.dataset.axis = axis;
      b.append(el('span','ly-en',term.en));
      b.onclick = () => dash.setParams({revenueAxis:axis,revenuePeriod:null,revenueItem:null});
      tabs.append(b);
      return b;
    });
    // An older segment table can be years behind the current income statement.
    const recent = native('income')[0];
    const initial = axes.find(a=>Number(native(a)[0].fy)>=Number(recent.fy)-1) || 'income';
    dash.draw('reportedExplorer', () => {
      const params = dash.params(), kpis = dash.data('kpi').data;
      const latest = kind => kpis.filter(r=>r.kind===kind).map(r=>r.period).sort().pop();
      const header = kpis.some(r=>r.period===params.q) ? params.q : latest('q') || latest('y');
      const axis = axes.includes(params.revenueAxis) ? params.revenueAxis : initial;
      buttons.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.axis===axis)));
      const periods = native(axis), target = /^\d{4}$/.test(header) ? header+'FY' : header;
      const end = records.income.find(r=>period(r)===target)?.pe;
      const picked = periods.find(r=>params.revenueFor===header && period(r)===params.revenuePeriod)
        || periods.find(r=>period(r)===target) || periods.find(r=>r.pe<=end) || periods[0];
      const current = period(picked);
      select.replaceChildren(...periods.map(r=>new Option(r.fy+' '+r.fp+' · '+r.pe, period(r))));
      select.value = current;
      select.onchange = () => dash.setParams({revenuePeriod:select.value, revenueFor:header});
      const rows = sheetRows(axis,current);
      const selected = rows.find(r=>r.id===params.revenueItem || (r.legacyId && r.legacyId===params.revenueItem)) || rows[0];
      const label = terms[labels[axis]].zh;
      note.textContent = label+' · '+current+' · '+unit+(target!==current ? ' · 与页头 '+header+' 期间不同' : '');
      if (axis==='income' && rows[0].v==null) note.append(' · 当期营收未列金额，不能按零计算。');
      if (axis==='income' && rows[0].v===0) note.append(' · 当期营收为零。');
      const heading = el('h3','ly-sub',label+' · '+current+'（'+unit+'）');
      const list = el('div','ly-reported-list');
      const focused = choices.contains(document.activeElement);
      const max = Math.max(...rows.map(r=>Math.abs(r.v||0)));
      for (const r of rows) {
        const b = el('button','ly-btn');
        b.type = 'button';
        b.setAttribute('aria-pressed',String(r===selected));
        b.setAttribute('aria-controls','product');
        const name = el('span','',r.zh||r.en||r.member);
        if (r.zh && r.en && r.zh!==r.en) name.append(el('small','ly-en',r.en));
        b.append(name,el('b','ly-num',amount(r.v)));
        if (max && r.v>0) b.style.setProperty('--ly-width',(100*r.v/max)+'%');
        b.onclick = () => dash.setParams({revenueItem:r.id});
        list.append(b);
      }
      choices.replaceChildren(heading,list);
      if (focused) list.querySelector('[aria-pressed="true"]').focus({preventScroll:true});
      const prev = String(Number(selected.fy)-1)+selected.fp;
      const base = sheetRows(axis,prev).find(r=>r.id===selected.id && r.currency===selected.currency);
      const name = selected.zh || selected.en || selected.member;
      detail.replaceChildren(el('h3','ly-sub',label+' · '+name));
      const value = el('p','ly-kpi-value',amount(selected.v));
      if (selected.v!=null) value.append(el('span','ly-kpi-unit',unit));
      detail.append(el('p','ly-card-note',current+' · '+selected.pe+' · '+(terms[selected.basis]?.zh||selected.basis)),value);
      if (base?.v!=null) {
        const cmp = el('p','ly-card-note',prev+' 同期 · '+amount(base.v)+' '+unit);
        if (base.v>0 && selected.v!=null) {
          const change = (selected.v/base.v-1)*100;
          cmp.append(el('span',change>0?'ly-up':change<0?'ly-down':'',' · 同比 '+(change>0?'+':'')+change.toFixed(1)+'%'));
        }
        detail.append(cmp);
      }
      const view = reportSections.get(axis) || 'filings';
      const source = jump(view,'查看 '+current+' '+label+'明细与出处');
      source.onclick = () => openSection(view,{report:axis,detail:current,detailFor:header,metric:selected.id});
      detail.append(source);
    });
    return;
  }
  const search = el('div', 'ly-drug');
  const field = el('input', 'ly-drug-search');
  field.type = 'search';
  field.placeholder = '查产品、通用名、中文名或研发代号';
  field.setAttribute('aria-label', '在本公司查产品或药名');
  field.setAttribute('autocomplete', 'off');
  const result = el('div', 'ly-drug-results');
  result.setAttribute('aria-live','polite');
  const hint = el('div','ly-card-note');
  const total = new Set(options.map(r=>r.name)).size;
  const count = new Set(options.filter(r=>r.product).map(r=>r.name)).size;
  hint.textContent = total + ' 个披露项目 · ' + count + ' 项已核对药名';
  const line = el('div', 'ly-drug-line');
  line.append(field, hint);
  search.append(line, result);
  find('heat').querySelector('.ly-card-head').after(search);
  const detail = el('div', 'ly-drug-names');
  find('product').querySelector('.ly-card-head').after(detail);
  const nameOf = item => (item.aliases || []).filter(([s]) => key(s) !== key(item.name)).map(([s]) => s);
  const pick = name => {
    dash.setParams({hs:'all'});
    document.dispatchEvent(new CustomEvent('ly-select-product', {detail:name}));
    field.value = '';
    result.replaceChildren();
    find('product').scrollIntoView({block:'nearest'});
  };
  const fromSearch = options.find(o=>o.member === dash.params().member);
  if (fromSearch && !dash.params().p) {
    dash.setParams({member:null,hs:'all'});
    document.dispatchEvent(new CustomEvent('ly-select-product', {detail:fromSearch.name}));
  }
  const matches = () => {
    result.replaceChildren();
    const k = key(field.value);
    if (!k) return;
    const seen = new Set();
    for (const item of options) {
      const names = [item.name, ...item.names, ...nameOf(item)];
      const certain = names.some(s=>key(s).includes(k));
      const candidate = (item.pending || []).find(s=>key(s).includes(k));
      if ((!certain && !candidate) || seen.has(item.name)) continue;
      seen.add(item.name);
      const button = el('button','ly-btn',item.name);
      button.type = 'button';
      const parts = nameOf(item);
      if (parts.length) button.append(el('span','', ' · ' + parts.join(' / ')));
      if (!certain) button.append(el('small','',candidate + ' 待核，仅供检索'));
      button.onclick = () => pick(item.name);
      result.append(button);
    }
    if (!seen.size) {
      const other = el('a', '', '到全站检索 ↗');
      other.href = '../../search/?q=' + encodeURIComponent(field.value);
      result.append('本公司暂无匹配的披露项目。', other);
    }
  };
  field.oninput = matches;
  field.onkeydown = event => {
    if (event.key === 'Enter' && result.querySelectorAll('button').length === 1) result.querySelector('button').click();
    if (event.key === 'Escape') { field.value = ''; matches(); }
  };
  detail.dataset.draw = 'drugNames';
  dash.draw('drugNames', () => {
    detail.replaceChildren();
    const selected = find('product').dataset.selected || dash.params().p;
    const item = options.find(o=>o.name===selected);
    if (!item) return;
    if (!item.product) {
      detail.textContent = '按财报原名列示，尚未关联到唯一药品。';
      return;
    }
    for (const [s,type,source] of item.aliases) {
      if (key(s)===key(selected)) continue;
      const a = el('a','',s);
      a.href = source;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      a.title = ({code:'研发代号',brand:'商品名',inn:'通用名',name_zh:'中文名'})[type] || '别名';
      a.title += ' · 查看出处 ↗';
      detail.append(a);
    }
    const all = el('a', '', '全站检索 ↗');
    all.href = '../../search/?q=' + encodeURIComponent(item.aliases.find(a=>a[1]==='inn')?.[0] || item.name);
    detail.append(all);
  });
})();
