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
  // 原始拆分表：分部、地区在「收入构成」卡片底部，产品在「产品热力图」卡片底部
  const rawCard = {segment: 'mix', geography: 'mix', product: 'heat'};
  const focusSection = id => {
    const node = find(id);
    if (!node) return;
    if (rawCard[dash.params().report] === id) {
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
  // 模块导航：只列这一页上实际有的模块，按页面上的先后排一行（没有数据的模块整块不生成，也不列在这里）
  const nav = el('nav', 'ly-module-nav');
  nav.setAttribute('aria-label', '公司模块');
  const links = el('div', 'ly-module-links');
  for (const card of document.querySelectorAll('main article.ly-card[id]')) {
    if (data.sections[card.id]) links.append(jump(card.id, data.sections[card.id]));
  }
  nav.append(links);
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
    if (view === 'filings') focusSection(reportSections.get(report) || rawCard[report] || 'mix');
    else if ([...reportSections.values()].includes(view)) focusSection(view);
  };
  requestAnimationFrame(followView);
  window.addEventListener('hashchange',()=>setTimeout(followView,0));
  // 没有产品明细时，产品三块在生成时整块删掉（以前在这里塞利润表片段，与利润表重复）
  if (!options.length || !find('heat') || !find('product')) return;
  const search = el('div', 'ly-drug');
  const field = el('input', 'ly-drug-search');
  field.type = 'search';
  // 器械、工具、CRO 没有通用名和研发代号
  const drugs = data.noun !== '产品';
  field.placeholder = drugs ? '查产品、通用名、中文名或研发代号' : '查产品线或中文名';
  field.setAttribute('aria-label', drugs ? '在本公司查产品或药名' : '在本公司查产品线');
  field.setAttribute('autocomplete', 'off');
  const result = el('div', 'ly-drug-results');
  result.setAttribute('aria-live','polite');
  const hint = el('div','ly-card-note');
  const total = new Set(options.map(r=>r.name)).size;
  const count = new Set(options.filter(r=>r.product).map(r=>r.name)).size;
  // 一项都没核对上时不写后半句（器械公司的产品线、只披露合计的公司）
  hint.textContent = total + ' 个披露项目' + (count ? ' · ' + count + ' 项已核对' + (data.noun || '药名') : '');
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
      // 器械、CRO与工具、计算公司的产品线本来就不是药品
      detail.textContent = data.noun === '产品' ? '按财报原名列示。' : '按财报原名列示，尚未关联到唯一药品。';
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
