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
  const jump = (id, name) => {
    const button = el('button', 'ly-btn', name);
    button.type = 'button';
    button.setAttribute('aria-controls', id);
    button.onclick = () => {
      find(id).scrollIntoView({block:'start'});
      find(id).tabIndex = -1;
      find(id).focus({preventScroll:true});
    };
    return button;
  };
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
  if (dash.params().view === 'filings') requestAnimationFrame(()=>find('filings').scrollIntoView());
  if (dash.params().view === 'products') requestAnimationFrame(()=>find('heat').scrollIntoView());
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
      if (axis !== 'income') return here.map(r=>({...r, id:JSON.stringify([r.member,r.group])})).sort((a,b)=>b.v-a.v);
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
      const selected = rows.find(r=>r.id===params.revenueItem) || rows[0];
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
      const source = jump('filings','查看 '+current+' 财报明细与出处');
      const navigate = source.onclick;
      source.onclick = () => {
        dash.setParams({report:axis,detail:current,detailFor:header});
        requestAnimationFrame(navigate);
      };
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
