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
  if (dash.params().view === 'products') requestAnimationFrame(()=>find('heat').scrollIntoView());
  if (!options.length) return;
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
