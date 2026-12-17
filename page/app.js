// 公司财务看板：页面绘制。页面上的数字都来自附带的数据文件或 calcs.js 里的计算。
// 礼来是标准页面；其他公司用同一份页面，公司自己的分组、地区名、财年等由 window.__COMPANY__ 给出（agent/core/pagedata.py 生成），没有时按礼来。
// 期间：季度（2026Q3）或年度（2025；当年未满四个季度时为年初至今），整页共用一个所选期间，参数名 q。
// 页面状态：更新页面时旧对象会被保留，所以逐项补齐，不能只在第一次创建时给默认值。
const L = (window.__lly = window.__lly || {});
if (L.hoverQ === undefined) L.hoverQ = null;
if (typeof L.openRev !== 'boolean') L.openRev = false;
if (!L.openArea || typeof L.openArea !== 'object') L.openArea = {};
if (!L.openBs || typeof L.openBs !== 'object') L.openBs = {};

const CO = window.__COMPANY__ || {};
const AREAS = CO.areas || ['Cardiometabolic Health', 'Oncology', 'Immunology', 'Neuroscience', 'Other'];
const AREA_ZH = CO.area_zh || { 'Cardiometabolic Health': '心血管代谢', Oncology: '肿瘤', Immunology: '免疫', Neuroscience: '神经科学', Other: '其他' };
const REGION_ZH = Object.assign({ 'U.S.': '美国', 'Outside U.S.': '美国以外', Europe: '欧洲', Japan: '日本', China: '中国', ROW: '其他地区', 'Total Revenue': '全球' }, CO.region_zh || {});
// 财年不按自然年的公司（如美敦力）期间写成“2027 财年”；LBL 覆盖个别报表行的中文名，TERM 指向术语表里更合适的英文。
const FY = CO.fiscal ? ' 财年' : ' 年';
const LBL = CO.labels || {};
const TERM = CO.terms || {};
const lbl = (k, zh) => LBL[k] || zh;
// 币种：金额单位写成“亿美元”“亿元”“亿港元”；只有半年报的公司（港股）一年两期，期间写成 2026H1。
const CUR = CO.currency_zh || '美元';
const PPY = CO.half ? 2 : 4;
const PER_ZH = CO.half ? '半年' : '季度';
const termEn = (k) => enOf('terms', TERM[k] || k);
// 关键事件的七类和每类包含的细类来自 event_counts（page/calcs.js 的 EVENT_CATS）
const TYPE_ORDER = ['获批与申报', '临床', '管线', '并购与合作', '融资', '公司事项', '财报'];
const TYPE_SYMBOL = { 获批与申报: d3.symbolCircle, 临床: d3.symbolStar, 管线: d3.symbolWye, 并购与合作: d3.symbolDiamond, 融资: d3.symbolCross,
  公司事项: d3.symbolSquare, 财报: d3.symbolTriangle };
const evCats = () => rowsOf('event_counts') || [];
const catOf = (t) => (evCats().find((c) => c.type !== '全部' && c.members.includes(t)) || { type: t }).type;
const mainCat = (c) => !!evCats().find((r) => r.type === c && r.main && r.type !== '全部');
const annualOnly = CO.product_mode === 'y';
const mixedProducts = CO.product_mode === 'q' && CO.product_periods.some((p) => p[4] === 'H');
const halfTrend = mixedProducts || (CO.product_mode === 'h' && !CO.half);
const productKind = (period) => isYear(period) ? 'y' : mixedProducts && period?.[4] === 'H' ? 'h' : 'q';
// 产品分组和分部是同一套拆分时（pagedata.same_split），公司营收板块不出分组视图，默认看分部。
// 公司营收板块的默认视图：分组和分部是同一套时看分部；产品只有一个分组（就是营收合计）时，先看分部，其次地区
const singleGroup = CO.product_mode != null && AREAS.length <= 1 && !CO.area_is_segment;
// 期间键（2025Q3、2025H1、2025FY、2025）的期末，按月数比先后
const keyEndMonth = (k) => { const s = String(k), y = Number(s.slice(0, 4)), t = s.slice(4); return y * 12 + (t[0] === 'Q' ? 3 * Number(t[1]) : t === 'H1' ? 6 : 12); };
const lastEnd = (keys) => (keys.length ? Math.max(...keys.map(keyEndMonth)) : null);
// 产品轴的拆分比分部、地区旧一年以上（微创医疗产品拆分只到 2023 年上半年，分部到 2025 年），默认看分部、地区
const productStale = (() => {
  const p = lastEnd(CO.product_periods || []);
  const o = lastEnd([...Object.keys(CO.revenue_axes?.segment || {}), ...Object.keys(CO.revenue_axes?.geography || {})]);
  return p != null && o != null && o - p >= 12;
})();
// 没有产品拆分的公司（碧迪、器械和工具公司）同样先看分部，其次地区；以前趋势默认只画营收合计，和收入构成默认的分部对不上
const areaView = CO.area_is_segment ? 'segment' : !singleGroup && CO.product_mode !== null && !productStale ? 'area' :
  CO.revenue_axes?.segment ? 'segment' : CO.revenue_axes?.geography ? 'region' : 'area';
// 公司营收板块只按公司自己的口径拆（分部、领域、地区），不按产品；营业利润率的走势只在核心指标的小折线里（docs/page-design.md C）
const DEFAULTS = { tv: areaView, tm: 'total', tg: annualOnly ? 'y' : halfTrend && !mixedProducts ? 'h' : 'q', ol: 'none',
  cv: CO.product_mode === null ? 'region' : areaView, rg: 'Total Revenue', hm: 'rev', hg: annualOnly ? 'y' : 'q', hs: CO.id ? 'all' : 'top', cmp: 'yoy', et: '全部', bsv: 'assets', bg: 'q' };
const flowName = (k) => (FLOW[k] ? FLOW[k][0] : GLOSS?.terms?.[k]?.zh || k);
const flowColor = (k) => (FLOW[k] ? FLOW[k][1] : 7);
// 流入项的名字：成本费用为负（冲回）时按流入列，名字后面注明
const inName = (k) => (['cost_of_sales', 'rnd', 'msa', 'acquired_iprd'].includes(k) ? flowName(k) + '（冲回）' : flowName(k));
const FLOW = { cost_of_sales: ['营业成本', 4], rnd: ['研发', 1], msa: [lbl('flow_msa', '销售及管理'), 2], acquired_iprd: ['外购在研项目', 3], impairment_restructuring: ['减值与重组', 6], other_opex: ['其他营业费用', 6], other_expense: ['其他净支出', 7], income_tax: ['所得税', 5], net_income: ['净利润', 0], after_tax_loss: ['税后单列损失', 7] };
const PRV_KEYS = [['volume', '销量', 0], ['price', '价格', 3], ['rate', '汇率', 6]];
// 主要产品门槛按最近四季、两个半年或一个全年计算；全部视图保留历史产品和小额项目。
const HEAT_WINDOW = annualOnly ? 1 : CO.product_mode === 'h' ? 2 : 4;
const HEAT_MIN = 100;
const YTD_ZH = { 3: '第一季度', 6: '上半年', 9: '前三季度', 12: '全年' };
// 资产负债表分组：键、中文名、颜色序号（null 为弱化色）、不透明度
const BS_ASSETS = [
  ['cash_and_sti', '现金及短期投资', 0, 1], ['accounts_receivable', '应收账款', 1, 1], ['inventories', '存货', 2, 1], ['other_current_assets', '其他流动资产', null, 1],
  ['investments', '长期投资', 4, 1], ['goodwill_intangibles', '商誉及无形资产', 5, 1], ['ppe', '固定资产', 6, 1], ['other_noncurrent_assets', '其他非流动资产', null, 0.55],
];
const BS_CLAIMS = [
  ['short_term_debt', '短期借款', 3, 0.55], ['accounts_payable', '应付账款', 7, 1], ['sales_rebates', '应付销售返利', 1, 1], ['other_current_liabilities', '其他流动负债', null, 1],
  ['long_term_debt', '长期债务', 3, 1], ['other_noncurrent_liabilities', '其他非流动负债', null, 0.55], ['temporary_equity', '夹层权益', 5, 1], ['total_equity', '股东权益', 0, 1],
];
const BS_TREE = [
  { key: 'total_current_assets', label: '流动资产', kids: ['cash_and_sti', 'accounts_receivable', 'inventories', 'other_current_assets'] },
  { key: 'noncurrent_assets', label: '非流动资产', kids: ['investments', 'goodwill_intangibles', 'ppe', 'other_noncurrent_assets'] },
  { key: 'total_assets', label: '资产合计', sum: true },
  { key: 'total_current_liabilities', label: '流动负债', kids: ['short_term_debt', 'accounts_payable', 'sales_rebates', 'other_current_liabilities'] },
  { key: 'noncurrent_liabilities', label: '非流动负债', kids: ['long_term_debt', 'other_noncurrent_liabilities'] },
  { key: 'total_liabilities', label: '负债合计', sum: true },
  { key: 'temporary_equity', label: '夹层权益', sum: true },
  { key: 'total_equity', label: '股东权益', sum: true },
  { key: 'total_liabilities_equity', label: '负债和股东权益合计', sum: true },
];
const BS_LABEL = Object.assign({
  cash_and_sti: '现金及短期投资', accounts_receivable: '应收账款', inventories: '存货', other_current_assets: '其他流动资产（含其他应收款、预付款）',
  investments: '长期投资', goodwill_intangibles: '商誉及其他无形资产', ppe: '固定资产（净额）', other_noncurrent_assets: '其他非流动资产（含递延所得税资产）',
  short_term_debt: '短期借款及一年内到期的长期债务', accounts_payable: '应付账款', sales_rebates: '应付销售返利及折扣', other_current_liabilities: '其他流动负债',
  long_term_debt: '长期债务', other_noncurrent_liabilities: '其他非流动负债（含退休福利、长期应交税费）',
}, CO.bs_labels || {});
// 结构条和图例共用公司的资产负债科目短名。
[BS_ASSETS, BS_CLAIMS].forEach((defs) => defs.forEach((d) => {
  if (CO.bs_short && CO.bs_short[d[0]]) d[1] = CO.bs_short[d[0]];
}));

// 数字格式：用 ASCII 负号，千分位用逗号。
const LOC = d3.formatLocale({ decimal: '.', thousands: ',', grouping: [3], currency: ['$', ''], minus: '-' });
// 金额（亿）全页一个取位规则：不到 10 亿两位小数，其余一位（核心指标、利润表、营收去向、资产负债表、现金流量、资金卡都用它）
const fYi1 = LOC.format(',.1f'), fYi2 = LOC.format(',.2f');
// 不是 0 但两位小数会显示成 0.00 的（Beam 一季营收 31 万美元）写“<0.01”，不让人以为没有收入
const fYi = (v) => (v !== 0 && Math.abs(v) < 0.005 ? (v > 0 ? '<0.01' : '>-0.01') : Math.abs(v) < 10 ? fYi2(v) : fYi1(v));
const fNum = LOC.format(',');
const fPct = LOC.format('.1%');
const fPct0 = LOC.format('.0%');
const fSPct = LOC.format('+.1%');
const fSPct0 = LOC.format('+.0%');
const fEps = LOC.format('.2f');
const fRatio = LOC.format('.2f');
const fSRatio = LOC.format('+.2f');
const fInt = LOC.format(',.0f');
// 百分点变化在计算里已经换算成百分点（保留一位小数），这里只加正负号。
const fPP = (v) => LOC.format('+.1f')(v);
const yiText = (m) => fYi(m / 100);
const signYi = (m) => (m >= 0 ? '+' : '') + fYi(m / 100);

const color = (i) => dash.colors[((i % dash.colors.length) + dash.colors.length) % dash.colors.length];
// 礼来的五个治疗领域在所有公司固定用同一组颜色，其他分组按剩余色序分配。
const areaIndex = new Map([['Cardiometabolic Health', 0], ['Oncology', 1], ['Immunology', 2], ['Neuroscience', 3], ['Other', 4]]);
const used = new Set(AREAS.map((a) => areaIndex.get(a)));
const remaining = dash.colors.map((_, i) => i).filter((i) => !used.has(i));
for (const a of AREAS) if (!areaIndex.has(a)) areaIndex.set(a, remaining.shift() ?? AREAS.indexOf(a));
const areaColor = (a) => (areaIndex.has(a) ? color(areaIndex.get(a)) : 'var(--cds-chart-muted)');
const seriesColor = (name, rank) => (name === '其他产品' ? 'var(--cds-chart-muted)' : color(Number(rank) || 0));
const bsColor = (ci) => (ci == null ? 'var(--cds-chart-muted)' : color(ci));

const rowsOf = (id) => {
  const d = dash.data(id);
  return d.status === 'ok' && Array.isArray(d.data) ? d.data : null;
};
// 使用原表的期间和成员编号，不按中文名拼接。只有两年分项完全对应时才堆叠同比变化。
const NOT_COMPARABLE = new Set(['residual', 'brand_group']);
const splitAxis = (view) => view === 'region' ? 'geography' : view === 'segment' ? 'segment' : null;
const availableSplit = (view) => CO.revenue_axes?.[splitAxis(view)];
const splitSource = (view) => availableSplit(view) ? splitAxis(view) + '_native' : null;
// 礼来的地区按公司原生量价汇表列示，保留已披露的全年和年初至今以及原始同比。
const trendSplit = (view) => view === 'region' && CO.product_mode === undefined ? 'region_p' : splitSource(view);
const splitKind = (key) => key[4] === 'F' ? 'y' : key[4].toLowerCase();
// 用解析后的视图：默认就是分部时（碧迪、微创医疗）链接里没有 tv，原来取不到分部的期间粒度，趋势图画成空的
const splitKinds = () => {
  const records = availableSplit(param('tv'));
  return records ? new Set(Object.keys(records).map(splitKind)) : null;
};
for (const view of ['region','segment']) {
  const totals = availableSplit(view);
  if (!totals) continue;
  dash.calc(splitSource(view), {
    inputs: [],
    fn: () => {
      const groups = new Map(), ranks = new Map();
      // 余额项（其他、未单列）不管公司各年怎么叫，并成一条“其他”，图例里不出现两个“其他”（雅培 2021 年的 Other 和后来的未单列）
      const OTHER = '_other';
      let otherName = null;
      // 中文名或英文名相同就是同一项：康方 MainlandChina / ChineseMainland 都是“中国内地”；微创医疗 2023 年中报的
      // “心血管介入业务”和以后的“心血管器械业务”英文都是 Cardiovascular devices business（上下半年加起来正好是全年）。
      // 同一期里一个英文名对应两个中文名的不按英文接
      const parent = new Map();
      const find = (x) => { while (parent.has(x) && parent.get(x) !== x) x = parent.get(x); return x; };
      const join = (a, b) => { const ra = find(a), rb = find(b); if (ra !== rb) parent.set(rb, ra); };
      const enZh = new Map();
      for (const r of CO.filings.segments) {
        if (r.axis !== splitAxis(view) || r.kind === 'residual' || !r.zh || !r.en) continue;
        const k = r.fy + r.fp + '|' + r.en;
        if (!enZh.has(k)) enZh.set(k, new Set());
        enZh.get(k).add(r.zh);
      }
      const twoZh = new Set([...enZh].filter(([, s]) => s.size > 1).map(([k]) => k.split('|')[1]));
      for (const r of CO.filings.segments) {
        if (r.axis !== splitAxis(view) || r.kind === 'residual' || !r.zh || !r.en || twoZh.has(r.en)) continue;
        join('zh:' + r.zh, 'en:' + r.en);
      }
      const own = (r) => (r.zh ? 'zh:' + r.zh : r.en ? 'en:' + r.en : 'm:' + r.member);
      // 接完以后同一期里一条线有两个不同的中文名，说明接错了（薛定谔某期 APAC、EMEA 的中文名对调），这条线退回只按中文名
      const zhAt = new Map(), bad = new Set();
      for (const r of CO.filings.segments) {
        if (r.axis !== splitAxis(view) || r.kind === 'residual') continue;
        const k = r.fy + r.fp + '|' + find(own(r));
        if (!zhAt.has(k)) zhAt.set(k, own(r));
        else if (zhAt.get(k) !== own(r)) bad.add(find(own(r)));
      }
      const seriesOf = (r) => (bad.has(find(own(r))) ? own(r) : find(own(r)));
      const latest = new Map();
      for (const r of CO.filings.segments) {
        const key = r.fy + r.fp;
        if (r.axis !== splitAxis(view) || totals[key] == null) continue;
        if (!groups.has(key)) groups.set(key, new Map());
        // 同一个公开名称算同一项：公司换了成员写法（康方 MainlandChina / ChineseMainland 都是“中国内地”）也接成一条
        const g = groups.get(key), m = r.kind === 'residual' ? OTHER : seriesOf(r);
        if (m !== OTHER) { const end = r.pe || key; if (!latest.has(m) || end >= latest.get(m).end) latest.set(m, { end, zh: r.zh, en: r.en, member: r.member }); }
        if (m === OTHER) {
          const had = g.get(OTHER);
          g.set(OTHER, had ? { ...had, v: had.v + r.v, scheme: had.scheme === r.scheme ? had.scheme : null } : { ...r, member: OTHER });
          if (!otherName || key > otherName.key) otherName = { key, zh: r.zh, en: r.en };
        } else {
          const had = g.get(m);
          g.set(m, had ? { ...had, v: had.v + r.v, scheme: had.scheme === r.scheme ? had.scheme : null } : { ...r, member: m });
        }
        if (!ranks.has(m)) ranks.set(m, ranks.size);
      }
      if (otherName) {
        for (const g of groups.values()) if (g.has(OTHER)) g.set(OTHER, { ...g.get(OTHER), zh: otherName.zh, en: otherName.en });
        // “其他”排在图例和配色的最后
        const order = [...ranks.keys()].filter((k) => k !== OTHER).concat(OTHER);
        ranks.clear();
        order.forEach((k, i) => ranks.set(k, i));
      }
      const out = [];
      // 同比只在同一口径（scheme）里比：公司换了拆分方法或重述了某一项，那一项留空；余额、多品牌合计的范围每年在变，不算同比。
      const same = (a, b) => a && b && (a.scheme || '') === (b.scheme || '');
      for (const [key, parts] of groups) {
        const prior = groups.get(String(+key.slice(0, 4) - 1) + key.slice(4));
        const comparable = prior?.size === parts.size && [...parts.keys()].every(k => same(parts.get(k), prior.get(k)));
        const kind = splitKind(key), period = kind === 'y' ? key.slice(0, 4) : key;
        for (const r of parts.values()) {
          const p = prior?.get(r.member);
          const base = same(r, p) && !NOT_COMPARABLE.has(r.kind) ? p.v : undefined;
          // 接成一条的项用最近一期的名字
          const nm = r.member === OTHER ? r : latest.get(r.member) || r;
          out.push({period, kind, months: {y:12, h:6, q:3}[kind], series: r.member,
            // 港股英文名有全小写的（复星“pharmaceuticals”），首字母大写
            label: nm.zh || nm.en || r.member, en: nm.zh && nm.en !== nm.zh ? (nm.en && nm.en === nm.en.toLowerCase() ? nm.en[0].toUpperCase() + nm.en.slice(1) : nm.en) : '', rank: ranks.get(r.member),
            total: r.v, denominator: totals[key], share: r.v / totals[key],
            delta: comparable ? r.v - base : null, yoy: base > 0 ? (r.v - base) / base : null});
        }
      }
      return out;
    }
  });
}
const param = (k) => {
  if (k === 'hg' && annualOnly) return 'y';
  if (k === 'hg' && !mixedProducts && dash.params().hg === 'h') return 'q';
  const v = dash.params()[k];
  if (k === 'tg') {
    const kinds = splitKinds();
    if (kinds) return kinds.has(v) ? v : ['q', 'h', 'y'].find(t => kinds.has(t));
    if (!halfTrend && v === 'h') return 'q';
  }
  if (k === 'cv' || k === 'tv') {
    if (v === 'series' || v === 'product') return DEFAULTS[k];       // 旧链接里的“按产品”：产品只在产品板块
    if (v === 'area' && (CO.area_is_segment || (singleGroup && k === 'cv'))) return DEFAULTS[k];
    if (trendSplit(v)) return v;
    if (CO.product_mode === null) return k === 'tv' ? DEFAULTS.tv : availableSplit('segment') ? 'segment' : 'region';
    if (splitAxis(v)) return DEFAULTS[k];
  }
  return v == null || v === '' ? DEFAULTS[k] : v;
};

// ---------- 期间 ----------
const kpiRows = () => rowsOf('kpi') || [];
const allQ = () => kpiRows().filter((r) => r.kind === 'q').map((r) => r.period).sort();
const allY = () => kpiRows().filter((r) => r.kind === 'y').map((r) => r.period).sort();
const monthsOf = (y) => {
  const r = kpiRows().find((x) => x.kind === 'y' && x.period === y);
  return r ? Number(r.months) : 12;
};
const isYear = (p) => /^\d{4}$/.test(String(p || ''));
const latestQ = () => {
  const q = allQ();
  return q.length ? q[q.length - 1] : allY().slice(-1)[0] || null;
};
const selPer = () => {
  const p = dash.params().q;
  return p && (allQ().includes(p) || allY().includes(p)) ? p : latestQ();
};
const viewPer = () => (L.hoverQ && allQ().includes(L.hoverQ) ? L.hoverQ : selPer());
const pickPer = (p) => {
  L.hoverQ = null;
  const state = { q: p === latestQ() ? null : p, pp: null, detail: null, detailFor: null };
  if (productPeriods().includes(p)) state.hg = productKind(p);
  else if (!state.q) state.hg = null;
  dash.setParams(state);
};
const quartersIn = (p) => (isYear(p) ? allQ().filter((q) => q.startsWith(p)) : p ? [p] : []);
const inPer = (q, p) => (isYear(p) ? String(q).startsWith(p) : q === p);
const perName = (p) => {
  if (!p) return '—';
  if (isYear(p)) return `${p}${FY}${YTD_ZH[monthsOf(p)] || '全年'}`;
  if (p[4] === 'H') return `${p.slice(0, 4)}${FY}${p[5] === '1' ? '上半年' : '下半年'}`;
  return `${p.slice(0, 4)}${FY}第 ${p.slice(5)} 季度`;
};
// 全页一个期间（docs/page-design.md B）：模块没有页头期间的数据时，显示最近一期，并用同一句话写明
// 期间名以数字开头、以汉字结尾（“2026 年第 3 季度”）：前面留空格，后面直接接“的数据”
const fallbackText = (shown) => `这一模块没有 ${perName(selPer())}的数据，显示 ${shown}。`;
// 产品期间和页头期间不同的三种情况：产品披露得比报表新（阿斯利康报表到上半年、产品到第 3 季度），
// 同一期末但频率不同（上半年 / 第 2 季度），或者真的没有这一期
const productPeriodNote = (p, short) => {
  const s = selPer();
  if (!p || p === s) return '';
  const freq = p[4] === 'Q' ? '季度' : p[4] === 'H' ? '半年' : '全年';
  if (periodEnd(p) > periodEnd(s)) return short ? '（产品收入比报表新一期）' : `产品收入已披露到 ${perName(p)}，比页头期间新，显示这一期。`;
  if (periodEnd(p) === periodEnd(s)) return short ? `（产品按${freq}披露）` : `产品按${freq}披露，显示 ${perName(p)}。`;
  return short ? `（这一模块没有 ${perName(s)}的数据）` : fallbackText(perName(p));
};
// 期间对应的页头期间：同一期末的季度或年份；没有的话取期末更早的最近一期
const pageFor = (period) => {
  const all = [...allQ(), ...allY()];
  if (all.includes(period)) return period;
  const end = +periodEnd(period);
  const same = all.filter((p) => +periodEnd(p) === end);
  if (same.length) return same.find((p) => !isYear(p)) || same[0];
  return all.filter((p) => +periodEnd(p) <= end).sort((a, b) => periodEnd(b) - periodEnd(a))[0] || latestQ();
};
const perTick = (p) => (isYear(p) ? (monthsOf(p) < 12 ? `${p} ${YTD_ZH[monthsOf(p)]}` : `${p} 全年`) : `${p.slice(2, 4)}${p.slice(4)}`);
const qTick = (q) => `${q.slice(2, 4)}${q.slice(4)}`;
const effCmp = () => (isYear(selPer()) ? 'yoy' : param('cmp'));

const enc = (v) => String(v).replace(/%/g, '%25').replace(/&/g, '%26').replace(/=/g, '%3D');
const whereOf = (o) => Object.entries(o).map(([k, v]) => `${enc(k)}=${enc(v)}`).join('&');
const markEl = (tag, source, field, where, text) => {
  const s = document.createElement(tag);
  s.dataset.source = source;
  s.dataset.field = field;
  s.dataset.where = where;
  s.textContent = text;
  return s;
};
const make = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
};
// 中英对照：独立网页会带上术语表（window.__GLOSSARY__，来自 agent/glossary.json）；没有术语表时（例如 Claude 看板快照）只显示中文。
const GLOSS = window.__GLOSSARY__ || null;
const enOf = (group, key) => (GLOSS && GLOSS[group] && GLOSS[group][key] && GLOSS[group][key].en) || '';
// 中文后面接一个灰色小号的英文术语（表格行名、图例、按钮这些 HTML 里用）
const withEn = (node, en) => {
  if (en) node.append(' ', make('span', 'ly-en', en));
  return node;
};
// 纯文字的场合（提示框标题和行名）用“中文 English”
const zhEn = (zh, en) => (en ? `${zh} ${en}` : zh);
// 分组、地区的英文：术语表里有就用术语表；没有时（其他公司自己的分组名）用数据里的英文原名。
const areaEn = (a) => a === '营收合计' ? termEn('revenue') : enOf('areas', a) || (AREA_ZH[a] && AREA_ZH[a] !== a ? a : '');
const regionEn = (r) => enOf('regions', r) || (REGION_ZH[r] && REGION_ZH[r] !== r ? r : '');

// 加载与失败状态：图表留空并显示骨架，文字放回“—”，失败时显示一行提示。
const BAD = ['error', 'connect', 'declined', 'missing'];
const guard = (el, ids, mode) => {
  const st = ids.map((id) => dash.data(id).status);
  if (st.every((s) => s === 'ok')) {
    el.classList.remove('dash-skeleton');
    return true;
  }
  const loading = st.some((s) => s === 'loading');
  el.classList.toggle('dash-skeleton', loading && mode !== 'table');
  if (mode === 'chart' && !loading && st.some((s) => BAD.includes(s))) {
    const box = make('div', 'ly-failed');
    box.append(make('span', 'ly-failed-dot'), document.createTextNode('加载失败'));
    el.replaceChildren(box);
  } else if (mode === 'chart' || mode === 'table') el.replaceChildren();
  else el.replaceChildren(document.createTextNode('—'));
  return false;
};

// 图表小工具
const svgIn = (el, w, h) => d3.select(el).append('svg').attr('class', 'ly-svg').attr('width', '100%').attr('height', h).attr('viewBox', `0 0 ${w} ${h}`);
const textWidth = (svg, texts, cls) => {
  const g = svg.append('g').attr('class', cls).style('visibility', 'hidden');
  let m = 0;
  texts.forEach((t) => {
    const n = g.append('text').text(t).node();
    m = Math.max(m, n.getComputedTextLength());
  });
  g.remove();
  return m;
};
const canvasCtx = document.createElement('canvas').getContext('2d');
const textPx = (text, el) => {
  const cs = getComputedStyle(el);
  canvasCtx.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
  return canvasCtx.measureText(text).width;
};
const makeTip = (host) => {
  const t = make('div', 'ly-tip');
  t.hidden = true;
  host.append(t);
  return t;
};
const showTip = (tip, host, x, y, build) => {
  tip.replaceChildren();
  build(tip);
  tip.hidden = false;
  const hw = host.clientWidth, tw = tip.offsetWidth, th = tip.offsetHeight;
  let left = x + 14;
  if (left + tw > hw) left = Math.max(0, x - tw - 14);
  let top = y - th - 10;
  if (top < 0) top = Math.min(y + 16, Math.max(0, host.clientHeight - th));
  tip.style.left = `${left + host.scrollLeft}px`;
  tip.style.top = `${top}px`;
};
const tipHead = (tip, text) => tip.append(make('div', 'ly-tip-head', text));
const tipLine = (tip, sw, name, value) => {
  const r = make('div', 'ly-tip-row');
  if (sw) {
    const s = make('span', 'ly-sw');
    s.style.background = sw;
    r.append(s);
  } else r.append(make('span', 'ly-sw ly-sw-none'));
  r.append(make('span', 'ly-tip-name', name), make('span', 'ly-tip-val', value));
  tip.append(r);
};
const hasProductEvent = (e, p) => p && e.product && e.product.split('、').includes(p);
// Project the event into the actual chart grain. Never put later disclosures in a YTD column.
const eventGroups = (events, periods) => {
  const groups = new Map(), labels = new Set(periods);
  const ends = new Map((rowsOf('income_annual') || []).map((r) => [String(r.year), r.period_end]));
  for (const e of events) {
    if (!e.quarter || !mainCat(catOf(e.type))) continue;           // 图上只标前五类
    const q = e.product_period || e.quarter, year = q.slice(0, 4);
    const half = q[4] === 'Q' ? year + 'H' + Math.ceil(Number(q[5]) / 2) : q;
    const period = labels.has(q) ? q : labels.has(half) ? half : year;
    if (!labels.has(period) || (isYear(period) && ends.get(year) && e.date > ends.get(year))) continue;
    if (!groups.has(period)) groups.set(period, []);
    groups.get(period).push(e);
  }
  return groups;
};
const tipEvents = (tip, list = []) => {
  if (!list.length) return;
  tip.append(make('div', 'ly-tip-sub', '当期事件'));
  list.slice(0, 6).forEach((e) => tip.append(make('div', 'ly-tip-ev', `${e.date.slice(5)} · ${catOf(e.type)}${e.basis === '管线披露' ? '披露' : ''} · ${e.title}`)));
  if (list.length > 6) tip.append(make('div', 'ly-tip-ev', `另有 ${list.length - 6} 条，见关键事件`));
};
const yearLabels = (g, periods, x, y) => {
  periods.forEach((p) => {
    if (p !== periods.find((q) => q.slice(0, 4) === p.slice(0, 4))) return;
    g.append('text').attr('x', x(p)).attr('y', y).attr('text-anchor', 'start').text(p.slice(0, 4));
  });
};
// 在按季度排列的横轴上标出所选期间（季度一格，年度多格）
const markPeriod = (g, x, per, y0, y1) => {
  const qs = x.domain().filter((q) => inPer(q, per));
  if (!qs.length) return;
  const off = (x.step() - x.bandwidth()) / 2;
  const x0 = x(qs[0]) - off, x1 = x(qs[qs.length - 1]) + x.bandwidth() + off;
  g.append('rect').attr('x', x0).attr('width', x1 - x0).attr('y', y0).attr('height', y1 - y0).style('fill', 'var(--color-fg)').attr('fill-opacity', 0.07).attr('rx', 3);
};
// 年度视图：一年里已公布的期间数（不满一年的年份在横轴上标 *）；标出所选期间所在的那一年
const periodsInYear = (y) => allQ().filter((q) => q.startsWith(y)).length;
const yearTick = (y) => (periodsInYear(y) < PPY ? `${y}*` : y);
const yearTip = (y) => {
  const n = periodsInYear(y);
  return `${y}${FY}${n < PPY ? (CO.half ? '（上半年）' : `（前 ${n} 个季度）`) : ''}`;
};
const markYear = (g, x, per, y0, y1) => {
  const yp = String(per || '').slice(0, 4);
  if (x(yp) == null) return;
  const off = (x.step() - x.bandwidth()) / 2;
  g.append('rect').attr('x', x(yp) - off).attr('width', x.step()).attr('y', y0).attr('height', y1 - y0).style('fill', 'var(--color-fg)').attr('fill-opacity', 0.07).attr('rx', 3);
};
// 营收太小时（各项是营收的 10 倍以上）占营收的比例没有意义，写“—”
const flowShare = (v) => (v == null || Math.abs(Number(v)) > 10 ? '—' : fPct(Number(v)));
const refreshHover = () => {
  dash.draw('mixdonut');
  dash.draw('mixlist');
  dash.draw('mixperiod');
  dash.draw('flow');
  dash.draw('qtext');
};
const setHover = (q) => {
  if (L.hoverQ === q) return;
  L.hoverQ = q;
  refreshHover();
};

// ---------- 控件：只监听和设置按下状态 ----------
document.querySelectorAll('[data-param]').forEach((b) => {
  b.addEventListener('click', () => {
    const { param: key, value } = b.dataset;
    if (key === 'hg') {
      const candidates = [...new Set(productRows().filter((r) => r.kind === value).map((r) => r.period))];
      if (!candidates.length) return;
      const target = productPeriod(), year = target?.slice(0, 4);
      const sameYear = candidates.filter((p) => p.startsWith(year));
      pickProductPeriod(closest(sameYear.length ? sameYear : candidates, target));
    } else if (key === 'tv' && trendSplit(value)) {
      dash.setParams({ tv: value, cv: value, tm: 'total' });
    } else dash.setParams({ [key]: value });
  });
});
document.querySelectorAll('[data-param-check]').forEach((c) => {
  c.addEventListener('change', () => dash.setParams({ [c.dataset.paramCheck]: c.checked ? 'margin' : 'none' }));
});
document.querySelectorAll('.ly-latest').forEach((b) => b.addEventListener('click', () => pickPer(latestQ())));
// 板块里只有一个模块、模块标题就是板块名（股价与估值、关键事件）时，板块标题不再重复写一遍
document.querySelectorAll('.ly-section').forEach((sec) => {
  const title = sec.querySelector('.ly-section-title'), cards = sec.querySelectorAll('.ly-card');
  const head = (el) => el?.firstChild?.textContent.trim();
  if (title && cards.length === 1) title.hidden = head(title) === head(cards[0].querySelector('.ly-card-title'));
});

// 产品和主报表的披露频率可能不同。pp 仅在产品期间无法用页头 q 表示时单独记录。
const productRows = () => rowsOf('product_p') || [];
const productPeriods = () => [...new Set(productRows().map((r) => r.period))];
const periodEnd = (p) => Number(String(p).slice(0, 4)) * 12 + (isYear(p) ? monthsOf(p) : Number(p[5]) * (p[4] === 'H' ? 6 : 3));
const closest = (periods, target) => {
  if (periods.includes(target)) return target;
  const list = [...periods].sort((a, b) => periodEnd(b) - periodEnd(a) || a.length - b.length);
  return list.find((p) => !target || periodEnd(p) <= periodEnd(target)) || list[list.length - 1];
};
const productPeriod = () => {
  const periods = productPeriods();
  // 没有真产品的公司（产品板块不生成）：跟页头期间
  if (!periods.length) return selPer();
  const target = dash.params().q;
  if (periods.includes(target)) return target;
  const sameKind = periods.filter((p) => productKind(p) === param('hg'));
  return closest(sameKind.length ? sameKind : periods, target || null);
};
// 点产品图表里的期间：切换整页期间（产品只有半年或年度数据时，切到同一期末的页头期间，产品模块按频率显示那一期）
const pickProductPeriod = (period, extra = {}) => {
  L.hoverQ = null;
  const q = pageFor(period);
  dash.setParams({ q: q === latestQ() ? null : q, pp: null, detail: null, detailFor: null, hg: productKind(period), ...extra });
};
const selectProduct = (product) => {
  const periods = productRows().filter((r) => r.product === product).map((r) => r.period);
  const current = productPeriod();
  if (periods.includes(current)) dash.setParams({ p: product, hg: productKind(current) });
  else if (periods.length) pickProductPeriod(closest(periods, current), { p: product });
};
document.addEventListener('ly-select-product', (e) => selectProduct(e.detail));
const shareText = (v) => v == null ? '—' : fPct(Number(v));
// 倒算的余额、合计、“其他”（与 calcs.js 里 mix_p 用的同一条规则；两个文件各在自己的作用域里运行）
const RESIDUAL = /^(Other|All other|Others)\b|^其他|^其它|\bless\b|减去|^营收减|^收入减|差额|余额|合计|^Total\b|\(total\)|residual|未细分|Remaining/i;
const selP = () => {
  const rows = rowsOf('product_p');
  if (!rows) return null;
  const p = dash.params().p;
  if (p && rows.some((r) => r.product === p)) return p;
  const per = productPeriod();
  // 默认打开页头期间收入最高的已核对产品；没有已核对的，取收入最高的。倒算的余额、合计、“其他”不是产品，排在最后
  const verified = new Set(CO.verified_products || []);
  const rank = (r) => (RESIDUAL.test(r.product) ? 2 : verified.size && !verified.has(r.product) ? 1 : 0);
  const top = rows.filter((r) => r.period === per).sort((a, b) => rank(a) - rank(b) || b.total - a.total)[0];
  return top ? top.product : null;
};

dash.onData(() => {
  const yearSel = isYear(selPer());
  const hasYear = productRows().some((r) => r.kind === 'y');
  document.querySelectorAll('[data-param="hg"][data-value="y"]').forEach((b) => { b.disabled = !hasYear; });
  document.querySelectorAll('[data-param]').forEach((b) => {
    const val = b.dataset.param === 'cmp' ? effCmp() : param(b.dataset.param);
    if (b.dataset.value === 'h') b.hidden = b.dataset.param === 'tg' ? !halfTrend : !mixedProducts;
    if (['tv','cv'].includes(b.dataset.param) && trendSplit(b.dataset.value)) b.hidden = false;
    if (b.dataset.param === 'tg') {
      const kinds = splitKinds();
      if (kinds) b.hidden = !kinds.has(b.dataset.value);
      else if (b.dataset.value !== 'h') b.hidden = false;
      if (b.dataset.value === 'q') b.textContent = kinds || CO.product_mode === 'q' ? '季度' : PER_ZH;
    }
    b.setAttribute('aria-pressed', String(val === b.dataset.value));
    if (b.dataset.param === 'cmp' && b.dataset.value === 'qoq') b.disabled = yearSel;
  });
  document.querySelectorAll('[data-param-check]').forEach((c) => {
    c.checked = param(c.dataset.paramCheck) === 'margin';
  });
  const q = dash.params().q;
  document.querySelectorAll('.ly-latest').forEach((b) => {
    b.hidden = !q || q === latestQ();
  });
  const ev = rowsOf('events'), p = selP();
  const has = !!(ev && p && ev.some((e) => hasProductEvent(e, p)));
  document.querySelectorAll('.ly-pempty').forEach((n) => {
    n.hidden = !ev || !p || has;
  });
});

// ---------- 期间选择与文字 ----------
dash.draw('ysel', (sel) => {
  const ys = [...new Set([...allY(), ...allQ().map((q) => q.slice(0, 4))])].sort(), p = selPer();
  if (!ys.length || !p) {
    sel.replaceChildren();
    return;
  }
  sel.replaceChildren(...ys.slice().reverse().map((y) => new Option(`${y}${FY}`, y)));
  sel.value = p.slice(0, 4);
  sel.onchange = () => {
    const y = sel.value, cur = selPer();
    if (allY().includes(y) && (isYear(cur) || !allQ().some((q) => q.startsWith(y)))) return pickPer(y);
    const qs = allQ().filter((q) => q.startsWith(y)), same = `${y}${cur.slice(4)}`;
    pickPer(qs.includes(same) ? same : qs[qs.length - 1]);
  };
});

dash.draw('psel', (sel) => {
  const p = selPer();
  if (!p) {
    sel.replaceChildren();
    return;
  }
  const y = p.slice(0, 4);
  sel.replaceChildren(new Option(CO.half && monthsOf(y) === 6 ? '年初至今' : YTD_ZH[monthsOf(y)] || '全年', y), ...allQ().filter((q) => q.startsWith(y)).map((q) => new Option(q[4] === 'H' ? (q[5] === '1' ? '上半年' : '下半年') : `第 ${q.slice(5)} 季度`, q)));
  if (!allY().includes(y)) sel.remove(0);
  sel.value = p;
  sel.onchange = () => pickPer(sel.value);
});

dash.draw('qtext', (el) => {
  if (!guard(el, ['kpi'])) return;
  const k = el.dataset.k, q = allQ();
  const periods = q.length ? q : allY();
  el.textContent = k === 'range' ? `${periods[0]} 至 ${periods[periods.length - 1]}` : perName(k === 'view' ? viewPer() : selPer());
});

// ---------- 核心指标 ----------
const KFMT = { revenue_yi: fYi, net_income_yi: fYi, rnd_yi: fYi, acquired_iprd_yi: fYi, gross_margin: fPct, rnd_ratio: fPct, op_margin: fPct, pretax_margin: fPct, eps: fEps, eps_ng: fEps };
const KGOOD = { revenue_yoy: 1, gross_margin_pp: 1, op_margin_pp: 1, pretax_margin_pp: 1, net_income_yoy: 1, eps_yoy: 1 };
const kpiRow = (p) => kpiRows().find((r) => r.period === p);

dash.draw('kpinum', (el) => {
  if (!guard(el, ['kpi'])) return;
  const k = el.dataset.k, p = selPer(), row = kpiRow(p), v = row ? row[k] : null;
  // 卡片的主数这一期取不到（不是“不适用”）时，这一期不显示这张卡，其余的卡铺满一行（docs/page-design.md D）
  if (el.parentElement?.classList.contains('ly-kpi-value')) el.closest('.ly-kpi').hidden = v == null && !(row && row[`${k}_nm`]);
  // 营业利润率卡里的“外购在研”副行：这一期没有金额时不写
  if (k === 'acquired_iprd_yi' && el.closest('[data-co="kpi-iprd"]')) el.closest('[data-co="kpi-iprd"]').hidden = !(Number(v) > 0);
  if (v == null) {
    el.replaceChildren(document.createTextNode(row && row[`${k}_nm`] ? '不适用' : '—'));
    return;
  }
  el.replaceChildren(markEl('span', 'kpi', k, whereOf({ period: p }), (KFMT[k] || fYi)(Number(v))));
});

// 百分点的变化取不到时（营业利润率不适用、去年同期没有资产负债表），后面的“个百分点”也不写，只留“同比 —”
const ppUnit = (el, k, v) => {
  const unit = el.nextSibling;
  if (!k.endsWith('_pp') || !unit || unit.nodeType !== 3) return;
  if (unit.ppText == null) unit.ppText = unit.textContent;
  unit.textContent = v == null ? unit.ppText.replace(/^\s*个百分点/, '') : unit.ppText;
};
dash.draw('kpidelta', (el) => {
  el.classList.remove('ly-up', 'ly-down');
  if (!guard(el, ['kpi'])) return;
  const k = el.dataset.k, p = selPer(), row = kpiRow(p), v = row ? row[k] : null;
  ppUnit(el, k, v);
  if (v == null) {
    el.replaceChildren(document.createTextNode('—'));
    return;
  }
  const n = Number(v);
  if (KGOOD[k] && n !== 0) el.classList.add(n > 0 ? 'ly-up' : 'ly-down');
  el.replaceChildren(markEl('span', 'kpi', k, whereOf({ period: p }), k.endsWith('_pp') ? fPP(n) : fSPct(n)));
});

dash.draw('mixnum', (el) => {
  if (!guard(el, ['mix_p'])) return;
  const k = el.dataset.k, p = selPer(), row = rowsOf('mix_p').find((r) => r.period === p), v = row ? row[k] : null;
  if (v == null) {
    el.replaceChildren(document.createTextNode('—'));
    return;
  }
  el.replaceChildren(markEl('span', 'mix_p', k, whereOf({ period: p }), k.endsWith('_share') ? fPct(Number(v)) : fYi(Number(v))));
});

let gradSeq = 0;
const sparkline = (el, rows, k, endIndex, colorValue) => {
  const win = rows.slice(Math.max(0, endIndex - 11), endIndex + 1).filter((r) => r[k] != null);
  el.replaceChildren();
  if (win.length < 2) return;
  const w = Math.max(80, el.clientWidth || 160), h = 36, pad = 3;
  const x = d3.scaleLinear([0, win.length - 1], [pad, w - pad]);
  const ext = d3.extent(win, (r) => Number(r[k]));
  const y = d3.scaleLinear(ext[0] === ext[1] ? [ext[0] - 1, ext[1] + 1] : ext, [h - pad, pad]);
  const svg = svgIn(el, w, h).attr('aria-hidden', 'true');
  const gid = `ly-grad-${(gradSeq += 1)}`;
  const grad = svg.append('defs').append('linearGradient').attr('id', gid).attr('x1', 0).attr('x2', 0).attr('y1', 0).attr('y2', 1);
  [[0, 0.26], [0.25, 0.16], [0.5, 0.08], [0.75, 0.03], [1, 0]].forEach(([o, a]) => grad.append('stop').attr('offset', o).attr('style', `stop-color: ${colorValue}; stop-opacity: ${a}`));
  svg.append('path').attr('d', d3.area().x((d, j) => x(j)).y0(h).y1((d) => y(Number(d[k])))(win)).style('fill', `url(#${gid})`);
  svg.append('path').attr('d', d3.line().x((d, j) => x(j)).y((d) => y(Number(d[k])))(win)).style('fill', 'none').style('stroke', colorValue).attr('stroke-width', 1.75).attr('stroke-linejoin', 'round').attr('stroke-linecap', 'round');
  svg.append('circle').attr('cx', x(win.length - 1)).attr('cy', y(Number(win[win.length - 1][k]))).attr('r', 2.75).style('fill', colorValue);
};
dash.draw('spark', (el) => {
  if (!guard(el, ['kpi'], 'chart')) return;
  const p = selPer(), kind = isYear(p) ? 'y' : 'q';
  const rows = kpiRows().filter((r) => r.kind === kind).sort((a, b) => (a.period < b.period ? -1 : 1));
  sparkline(el, rows, el.dataset.k, rows.findIndex((r) => r.period === p), color(0));
});

// ---------- 收入趋势 ----------
const trendSetup = () => {
  const yearly = param('tg') === 'y', src = trendSplit(param('tv')) || 'area_p', byArea = src === 'area_p';
  return { byArea, yearly, src, sk: byArea ? 'area' : 'series', kind: param('tg') };
};
// 仅有全年产品拆分时，季度趋势仍展示利润表总营收。该列不会进入产品列表。
const trendRows = (src, kind) => {
  if (src.endsWith('_native')) return rowsOf(src).filter(r => r.kind === kind);
  if (src === 'region_p') {
    const rows = rowsOf(src).filter(r => r.kind === kind);
    const ranks = [...new Set(rows.map(r => r.region))];
    return rows.map(r => {
      const py = String(Number(r.period.slice(0, 4)) - 1) + r.period.slice(4);
      const base = rows.find(b => b.period === py && b.region === r.region);
      const comparable = base && (kind === 'q' || monthsOf(py) === monthsOf(r.period));
      return { period: r.period, kind, series: r.region, label: REGION_ZH[r.region] || r.region,
        months: kind === 'q' ? 3 : monthsOf(r.period), rank: ranks.indexOf(r.region),
        total: r.revenue, delta: comparable ? r.revenue - base.revenue : null };
    });
  }
  // 产品只有一个分组时，“按分组”就是营收合计：直接画利润表的总营收，不另起一个“其他”系列
  const total = singleGroup && src === 'area_p';
  const raw = total ? [] : rowsOf(src).filter((r) => halfTrend && r.period[4] === 'H' ? kind === 'h' : r.kind === kind);
  if (!total && (kind === 'h' || (kind === 'q' && CO.half && CO.product_mode === 'q'))) return raw;
  const periods = new Set(raw.map((r) => r.period));
  const totals = new Map();
  for (const r of rowsOf(kind === 'y' ? 'income_annual' : 'income_statement') || []) {
    const p = kind === 'y' ? String(r.year) : r.quarter;
    if (r.revenue == null || r.revenue === '' || (kind === 'y' && monthsOf(p) !== Number(r.months))) continue;
    totals.set(p, Number(r.revenue));
  }
  for (const [period, total] of totals) {
    if (periods.has(period)) continue;
    const py = String(Number(period.slice(0, 4)) - 1) + period.slice(4);
    const base = kind === 'q' || monthsOf(py) === monthsOf(period) ? totals.get(py) : null;
    raw.push({ period, kind, months: kind === 'y' ? monthsOf(period) : 12 / PPY, area: '营收合计', series: '营收合计', rank: 10, total, delta: base == null ? null : total - base });
  }
  return raw;
};
const trendKeys = (raw, byArea) => {
  if (byArea) return [...new Set([...AREAS, '营收合计'])].filter((a) => raw.some((r) => r.area === a));
  const rank = new Map(raw.map((r) => [r.series, Number(r.rank)]));
  return [...rank.entries()].sort((a, b) => a[1] - b[1]).map((e) => e[0]);
};

dash.draw('trendlegend', (el) => {
  const { byArea, yearly, src, kind } = trendSetup();
  if (!guard(el, [src], 'chart')) return;
  const raw = trendRows(src, kind), keys = trendKeys(raw, byArea);
  const rank = new Map(raw.map((r) => [r.series, r.rank]));
  const labels = new Map(raw.map(r => [r.series, r.label]));
  const items = keys.map((k) => {
    const it = make('span', 'ly-leg');
    const sw = make('span', 'ly-sw');
    sw.style.background = byArea ? areaColor(k) : seriesColor(k, rank.get(k));
    it.append(sw, document.createTextNode(byArea ? AREA_ZH[k] || k : labels.get(k) || k));
    if (byArea) withEn(it, areaEn(k));
    return it;
  });
  if (yearly && raw.some((r) => Number(r.months) < 12)) items.push(make('span', 'ly-leg ly-leg-note', CO.half ? '* 当年只有上半年' : '* 当年未满四个季度'));
  el.replaceChildren(...items);
});

dash.draw('trend', (el) => {
  el.dataset.axis = param('tv');
  const { byArea, yearly, src, sk, kind } = trendSetup();
  const tm = param('tm'), withLine = false;
  if (!guard(el, [src, 'kpi', 'events'], 'chart')) return;
  const raw = trendRows(src, kind), kpi = kpiRows(), events = rowsOf('events');
  const vk = tm === 'delta' ? 'delta' : 'total';
  const keys = trendKeys(raw, byArea);
  const rank = new Map(raw.map((r) => [r.series, r.rank]));
  const colorOf = (k) => (byArea ? areaColor(k) : seriesColor(k, rank.get(k)));
  const labels = new Map(raw.map(r => [r.series, r.label]));
  const nameOf = (k) => (byArea ? AREA_ZH[k] || k : labels.get(k) || k);
  const periods = [...new Set(raw.map((r) => r.period))].sort();
  let table = periods.map((p) => {
    const o = { period: p, n: 1 };
    keys.forEach((k) => {
      o[k] = null;
    });
    raw.filter((r) => r.period === p).forEach((r) => {
      o[r[sk]] = r[vk] == null ? null : Number(r[vk]);
      o.n = Number(r.months) * PPY / 12;
    });
    return o;
  });
  if (tm === 'delta') table = table.filter((o) => keys.some((k) => o[k] != null));
  el.replaceChildren();
  if (!table.length) { el.append(make('p', 'ly-card-note', tm === 'delta' ? '暂无可与上年同期比较的收入。' : '暂无这一期间的收入。')); return; }

  const W = Math.max(320, el.clientWidth || 640), H = 300, bottom = H - 26, topY = 28;
  const diverging = tm === 'delta' || raw.some(r => r.total < 0);
  const layers = d3.stack().keys(keys).value((d, k) => (d[k] == null ? 0 : d[k] / 100)).offset(diverging ? d3.stackOffsetDiverging : d3.stackOffsetNone)(table);
  let lo = d3.min(layers, (s) => d3.min(s, (d) => Math.min(d[0], d[1])));
  let hi = d3.max(layers, (s) => d3.max(s, (d) => Math.max(d[0], d[1])));
  lo = Math.min(0, lo || 0);
  hi = Math.max(0, hi || 0);
  // 负值不到最高值的 1%（阿斯利康 2023Q2 感染病 -1 百万）画出来也看不见，纵轴从 0 起，不为它留出一整格负区间
  if (lo < 0 && -lo < hi * 0.01) lo = 0;
  if (hi === lo) hi = lo + 1;
  const svg = svgIn(el, W, H);
  const y = d3.scaleLinear([lo, hi], [bottom, topY]).nice(5);
  const ticks = y.ticks(5);
  // 刻度不到 10 时带一位小数（Beam 营收不到 4 亿，整数刻度会出现 1、1、2、2）
  const tf = tickFmt(ticks);
  const leftW = Math.ceil(textWidth(svg, ticks.map((t) => tf(t)), 'ly-tick')) + 12;
  // 营业利润率超出 ±100% 的季度（收入很小的公司）不画进折线，否则右轴会被拉得看不清；悬停提示里照常显示。
  const marginAll = new Map(kpi.filter((r) => r.kind === 'q').map((r) => [r.period, r.op_margin == null ? null : Number(r.op_margin)]));
  const margin = new Map([...marginAll].map(([p, v]) => [p, v != null && Math.abs(v) <= 1 ? v : null]));
  const mVals = table.map((o) => margin.get(o.period)).filter((v) => v != null);
  const yM = d3.scaleLinear([Math.min(0, d3.min(mVals) ?? 0), Math.max(0.1, d3.max(mVals) ?? 0.1)], [bottom, topY]).nice(4);
  const rightW = withLine ? Math.ceil(textWidth(svg, yM.ticks(4).map((t) => fPct0(t)), 'ly-tick')) + 12 : 8;
  const x = d3.scaleBand(table.map((o) => o.period), [leftW, W - rightW]).paddingInner(0.22).paddingOuter(0.12);
  const step = x.step(), off = (step - x.bandwidth()) / 2;

  const g = svg.append('g');
  g.append('g').selectAll('line').data(ticks).join('line').attr('x1', leftW).attr('x2', W - rightW).attr('y1', (t) => y(t)).attr('y2', (t) => y(t)).style('stroke', 'var(--cds-chart-grid)').attr('stroke-width', 1);
  g.append('g').attr('class', 'ly-tick').selectAll('text').data(ticks).join('text').attr('x', leftW - 8).attr('y', (t) => y(t)).attr('dy', '0.32em').attr('text-anchor', 'end').text((t) => tf(t));
  g.append('text').attr('class', 'ly-tick').attr('x', 0).attr('y', 10).attr('text-anchor', 'start').text(`亿${CUR}`);

  const per = CO.product_mode && (!annualOnly || yearly) ? productPeriod() : selPer();
  if (yearly) {
    const yp = per.slice(0, 4);
    if (x(yp) != null) g.append('rect').attr('x', x(yp) - off).attr('width', step).attr('y', topY - 6).attr('height', bottom - topY + 6).style('fill', 'var(--color-fg)').attr('fill-opacity', 0.07).attr('rx', 3);
  } else markPeriod(g, x, per, topY - 6, bottom);
  const hoverBand = g.append('rect').attr('y', topY - 6).attr('height', bottom - topY + 6).attr('width', step).style('fill', 'var(--color-fg)').attr('fill-opacity', 0).attr('rx', 3).attr('pointer-events', 'none');

  layers.forEach((layer) => {
    g.append('g').style('fill', colorOf(layer.key)).selectAll('rect').data(layer).join('rect')
      .attr('x', (d) => x(d.data.period)).attr('width', x.bandwidth())
      .attr('y', (d) => y(Math.max(d[0], d[1]))).attr('height', (d) => Math.abs(y(d[0]) - y(d[1])));
  });
  if (tm === 'delta') {
    g.append('line').attr('x1', leftW).attr('x2', W - rightW).attr('y1', y(0)).attr('y2', y(0)).style('stroke', 'var(--cds-chart-axis)').attr('stroke-width', 1);
    g.append('g').selectAll('line').data(table).join('line')
      .attr('x1', (o) => x(o.period) - 2).attr('x2', (o) => x(o.period) + x.bandwidth() + 2)
      .attr('y1', (o) => y(d3.sum(keys, (k) => o[k] || 0) / 100)).attr('y2', (o) => y(d3.sum(keys, (k) => o[k] || 0) / 100))
      .style('stroke', 'var(--color-fg)').attr('stroke-width', 2).attr('stroke-linecap', 'round');
  }
  if (withLine && mVals.length) {
    const pts = table.map((o) => ({ p: o.period, v: margin.get(o.period) })).filter((d) => d.v != null);
    const cx = (d) => x(d.p) + x.bandwidth() / 2;
    g.append('path').attr('d', d3.line().x(cx).y((d) => yM(d.v))(pts)).style('fill', 'none').style('stroke', 'var(--color-fg)').attr('stroke-opacity', 0.75).attr('stroke-width', 2).attr('stroke-linejoin', 'round').attr('stroke-linecap', 'round');
    g.append('g').selectAll('circle').data(pts).join('circle').attr('cx', cx).attr('cy', (d) => yM(d.v)).attr('r', 2.4).style('fill', 'var(--color-fg)').attr('fill-opacity', 0.8);
    g.append('g').attr('class', 'ly-tick').selectAll('text').data(yM.ticks(4)).join('text').attr('x', W - rightW + 8).attr('y', (t) => yM(t)).attr('dy', '0.32em').text((t) => fPct0(t));
  }

  // 横轴：放得下就逐季标注，否则只在每年第一季度标年份
  const xl = g.append('g').attr('class', 'ly-tick');
  if (yearly) table.forEach((o) => xl.append('text').attr('x', x(o.period) + x.bandwidth() / 2).attr('y', H - 8).attr('text-anchor', 'middle').text(o.n < PPY ? `${o.period}*` : o.period));
  else {
    const lw = textWidth(svg, table.map((o) => qTick(o.period)), 'ly-tick');
    if (lw + 6 <= step) table.forEach((o) => xl.append('text').attr('x', x(o.period) + x.bandwidth() / 2).attr('y', H - 8).attr('text-anchor', 'middle').text(qTick(o.period)));
    else yearLabels(xl, table.map((o) => o.period), x, H - 8);
  }

  // 事件标记：每季最多三种类型
  const evBy = eventGroups(events, x.domain());
  const lane = g.append('g').style('fill', 'var(--color-fg)').attr('fill-opacity', 0.72);
  for (const [q, list] of evBy) {
    const types = [...new Set(list.map((e) => catOf(e.type)))].sort((a, b) => TYPE_ORDER.indexOf(a) - TYPE_ORDER.indexOf(b)).slice(0, 3);
    types.forEach((t, i) => lane.append('path').attr('d', d3.symbol(TYPE_SYMBOL[t] || d3.symbolCircle, 26)()).attr('transform', `translate(${x(q) + x.bandwidth() / 2},${topY - 12 - i * 7})`));
  }

  const tip = makeTip(el);
  g.append('g').selectAll('rect').data(table).join('rect')
    .attr('x', (o) => x(o.period) - off).attr('width', step).attr('y', 0).attr('height', bottom)
    .attr('fill', 'transparent').style('cursor', 'pointer')
    .on('pointerenter pointermove', (event, o) => {
      hoverBand.attr('x', x(o.period) - off).attr('fill-opacity', 0.05);
      const [px, py] = d3.pointer(event, el);
      showTip(tip, el, px, py, (t) => {
        tipHead(t, yearly ? `${o.period}${FY}${o.n < PPY ? (CO.half ? '（上半年）' : `（前 ${o.n} 个季度）`) : ''}` : perName(o.period));
        keys.slice().reverse().forEach((k) => {
          if (o[k] == null || o[k] === 0) return;
          tipLine(t, colorOf(k), nameOf(k), tm === 'delta' ? `${signYi(o[k])} 亿` : `${yiText(o[k])} 亿`);
        });
        const sum = d3.sum(keys, (k) => o[k] || 0);
        tipLine(t, null, tm === 'delta' ? '合计变化' : '合计', tm === 'delta' ? `${signYi(sum)} 亿${CUR}` : `${yiText(sum)} 亿${CUR}`);
        if (withLine && marginAll.get(o.period) != null) tipLine(t, null, '营业利润率', fPct(marginAll.get(o.period)));
        tipEvents(t, evBy.get(o.period));
      });
      setHover(o.period);
    })
    .on('click', (event, o) => {
      // 点哪一期，整页就切到哪一期（拆分只有半年或财年数据时，切到同一期末的页头期间）
      if (productPeriods().includes(o.period)) pickProductPeriod(o.period);
      else pickPer(pageFor(o.period));
    });
  svg.on('pointerleave', () => {
    tip.hidden = true;
    hoverBand.attr('fill-opacity', 0);
    setHover(null);
  });
});

// ---------- 收入构成 ----------
const mixSource = () => splitSource(param('cv')) || (param('cv') === 'region' ? 'region_p' : 'area_p');
// 收入构成跟页头期间走（分组、分部、地区都一样）；没有这一期时显示最近一期并写明。
// 以前分组视图借用产品模块的期间：没有真产品的公司产品期间是空的，会退到年度数
const mixPeriod = () => {
  const periods = [...new Set((rowsOf(mixSource()) || []).map((r) => r.period))];
  return closest(periods, L.hoverQ || selPer());
};
dash.draw('mixperiod', (el) => {
  const p = mixPeriod();
  el.textContent = p ? (!L.hoverQ && p !== selPer() ? fallbackText(perName(p)).replace(/。$/, '') : perName(p)) : '暂无可比期间';
});
const mixItems = () => {
  const cv = param('cv'), rows = rowsOf(mixSource());
  if (!rows) return null;
  // 金额是 0 的项（Summit 2021 年美国收入 0）不列：环形图里没有，明细写“0.00”只是噪音
  const p = mixPeriod(), here = rows.filter((r) => r.period === p && Number(r.total ?? r.revenue) !== 0);
  if (splitSource(cv)) return here.sort((a,b) => b.total - a.total).map(r => ({
    key: r.series, name: r.label, en: r.en, value: r.total, share: r.share, change: r.yoy, color: color(r.rank), denominator: r.denominator
  }));
  if (cv === 'area') return AREAS.map((a) => here.find((r) => r.area === a)).filter(Boolean).map((r) => ({ key: r.area, name: AREA_ZH[r.area] || r.area, en: areaEn(r.area), value: Number(r.total), share: r.share, change: r.yoy, color: areaColor(r.area) }));
  if (cv === 'product') return here.sort((a, b) => b.total - a.total).map((r, i) => ({
    key: r.product, name: r.product, value: Number(r.total), share: r.share, change: r.yoy, color: color(i), product: true
  }));
  return here.map((r, i) => ({ key: r.region, name: REGION_ZH[r.region] || r.region, en: regionEn(r.region), value: Number(r.revenue), share: r.share, change: r.total_change != null ? Number(r.total_change) : r.yoy, color: color(i) }));
};
const highlightMix = (key) => {
  document.querySelectorAll('.ly-donut path[data-key]').forEach((p) => p.classList.toggle('ly-dim', key != null && p.dataset.key !== key));
  document.querySelectorAll('.ly-mixrow[data-key]').forEach((r) => r.classList.toggle('ly-dim', key != null && r.dataset.key !== key));
};

dash.draw('mixdonut', (el) => {
  if (!guard(el, [mixSource(), 'kpi'], 'chart')) return;
  const items = mixItems(), p = mixPeriod(), k = kpiRow(p);
  // 分组视图的合计取分组数据自己的同期营收（没有真产品的公司，产品数据是空的）
  const revenue = splitSource(param('cv')) ? items?.[0]?.denominator : param('cv') === 'region' ? k?.revenue_yi : (rowsOf(mixSource()) || []).find((r) => r.period === p)?.revenue;
  el.replaceChildren();
  if (!items || !items.length || !items.some((d) => d.value > 0)) return;
  const size = 200, R = size / 2;
  const svg = svgIn(el, size, size).attr('height', null).attr('aria-label', `${perName(p)}收入构成`);
  const arc = d3.arc().innerRadius(R * 0.64).outerRadius(R - 2).padAngle(0.012).cornerRadius(2);
  const pie = d3.pie().value((d) => Math.max(0, d.value)).sort(null);
  const gd = svg.append('g').attr('transform', `translate(${R},${R})`);
  gd.selectAll('path').data(pie(items)).join('path').attr('d', arc).attr('data-key', (d) => d.data.key).style('fill', (d) => d.data.color)
    .style('cursor', (d) => d.data.product ? 'pointer' : 'default')
    .on('click', (event, d) => { if (d.data.product) selectProduct(d.data.key); })
    .on('pointerenter', (event, d) => highlightMix(d.data.key)).on('pointerleave', () => highlightMix(null));
  gd.append('text').attr('class', 'ly-donut-num').attr('text-anchor', 'middle').attr('y', -4).text(revenue == null ? '—' : mixSource() === 'region_p' ? fYi(revenue) : yiText(revenue));
  gd.append('text').attr('class', 'ly-donut-cap').attr('text-anchor', 'middle').attr('y', 16).text(`亿${CUR}`);
  gd.append('text').attr('class', 'ly-donut-cap').attr('text-anchor', 'middle').attr('y', 32).text(perTick(p));
});

dash.draw('mixlist', (el) => {
  if (!guard(el, [mixSource()], 'chart')) return;
  const items = mixItems();
  el.replaceChildren();
  if (!items) return;
  if (!items.length) {
    el.append(make('p', 'ly-card-note', '这个期间没有这一维度的数据。'));
    return;
  }
  items.forEach((it) => {
    const row = make(it.product ? 'button' : 'div', 'ly-mixrow');
    row.dataset.key = it.key;
    if (it.product) {
      row.type = 'button';
      row.addEventListener('click', () => selectProduct(it.key));
    }
    const sw = make('span', 'ly-sw');
    sw.style.background = it.color;
    const chg = make('span', `ly-num${it.change == null ? '' : it.change >= 0 ? ' ly-up' : ' ly-down'}`, it.change == null ? '—' : fSPct(it.change));
    row.append(sw, withEn(make('span', 'ly-mixname', it.name), it.en), make('span', 'ly-num', yiText(it.value)), make('span', 'ly-num', shareText(it.share)), chg);
    row.addEventListener('pointerenter', () => highlightMix(it.key));
    row.addEventListener('pointerleave', () => highlightMix(null));
    el.append(row);
  });
});

// ---------- 营收去向 ----------
dash.draw('flow', (el) => {
  if (!guard(el, ['cost_flow'], 'chart')) return;
  const p = viewPer();
  const rows = rowsOf('cost_flow').filter((r) => r.period === p).sort((a, b) => a.order - b.order);
  el.replaceChildren();
  const rev = rows.find((r) => r.item === 'revenue');
  if (!rev || !(rev.amount > 0)) { el.textContent = '本期没有可用的正营收，无法计算占比。'; return; }
  const revenue = Number(rev.amount);
  const outs = rows.filter((r) => r.dir === 'out' && Number(r.amount) > 0);
  const ins = rows.filter((r) => r.dir === 'in' && r.item !== 'revenue' && Number(r.amount) > 0);
  // 说明里讲外购在研的那句，只在这一期图里有这一项时出现
  const iprdNote = el.closest('.ly-card')?.querySelector('[data-co="flow-iprd"]');
  if (iprdNote) iprdNote.hidden = !outs.some((r) => r.item === 'acquired_iprd');
  const totalOut = d3.sum(outs, (r) => Number(r.amount));
  const scale = Math.max(revenue, totalOut);
  const bar = make('div', 'ly-flowbar');
  el.append(bar);
  const barW = bar.clientWidth || el.clientWidth || 600;
  const tip = makeTip(el);
  const segs = new Map(), legRows = new Map();
  const highlightFlow = (item) => {
    segs.forEach((s, k) => s.classList.toggle('ly-dim', item != null && k !== item));
    legRows.forEach((s, k) => s.classList.toggle('ly-dim', item != null && k !== item));
  };
  outs.forEach((r) => {
    const seg = make('div', 'ly-flowseg');
    const frac = Number(r.amount) / scale, label = flowName(r.item);
    seg.style.width = `${frac * 100}%`;
    seg.style.background = color(flowColor(r.item));
    if (barW * frac >= textPx(label, bar) + 12) seg.textContent = label;
    seg.addEventListener('pointermove', (event) => {
      const [px, py] = d3.pointer(event, el);
      showTip(tip, el, px, py, (t) => {
        tipHead(t, `${label} · ${perName(p)}`);
        tipLine(t, null, '金额', `${yiText(Number(r.amount))} 亿${CUR}`);
        tipLine(t, null, '占营收', flowShare(r.share));
      });
      highlightFlow(r.item);
    });
    seg.addEventListener('pointerleave', () => {
      tip.hidden = true;
      highlightFlow(null);
    });
    segs.set(r.item, seg);
    bar.append(seg);
  });
  if (totalOut > revenue + 0.5) {
    const over = make('div', 'ly-flowover');
    over.style.left = `${(revenue / scale) * 100}%`;
    over.style.width = `${((totalOut - revenue) / scale) * 100}%`;
    const tick = make('div', 'ly-flowtick');
    tick.style.left = `${(revenue / scale) * 100}%`;
    bar.append(over, tick);
  }
  const legend = make('div', 'ly-flowlegend');
  outs.forEach((r) => {
    const row = make('div', 'ly-flowrow');
    const sw = make('span', 'ly-sw');
    sw.style.background = color(flowColor(r.item));
    row.append(sw, withEn(make('span', 'ly-flowname', flowName(r.item)), termEn(r.item)), make('span', 'ly-num', `${yiText(Number(r.amount))} 亿`), make('span', 'ly-num ly-flowper', flowShare(r.share)));
    row.addEventListener('pointerenter', () => highlightFlow(r.item));
    row.addEventListener('pointerleave', () => highlightFlow(null));
    legRows.set(r.item, row);
    legend.append(row);
  });
  // 流入：营收以外的来源（其他净收益、税项收益、税后单列收益）和净亏损；各项去向合计 = 营收 + 这些
  ins.forEach((r) => {
    const row = make('div', 'ly-flowrow');
    const sw = make('span', 'ly-sw ly-sw-in');
    row.append(sw, withEn(make('span', 'ly-flowname', '＋ ' + inName(r.item)), termEn(r.item)), make('span', 'ly-num', `${yiText(Number(r.amount))} 亿`), make('span', 'ly-num ly-flowper', flowShare(r.share)));
    legend.append(row);
  });
  el.append(legend);
  const notes = [];
  if (!rows.some((r) => r.item === 'income_tax' || r.item === 'tax_benefit')) notes.push('本期所得税尚无数据，图中仅列已有项目。');
  if (ins.length) notes.push(`各项去向合计 = 营收 + ${ins.map((r) => inName(r.item) + ' ' + yiText(Number(r.amount)) + ' 亿' + CUR).join(' + ')}，所以超出营收（竖线右侧的斜纹部分）。`);
  if (rows.some((r) => r.item === 'other_expense' || r.item === 'other_income')) notes.push('其他净支出 / 其他净收益是营收减去图中已列各项、所得税和净利润后的差额，即利润表里没有单列的其余收支。');
  if (notes.length) el.append(make('p', 'ly-flownote', notes.join(' ')));
});

// ---------- 资产负债表 ----------
const BS_KFMT = { total_assets_yi: fYi, cash_yi: fYi, debt_yi: fYi, net_debt_yi: fYi, equity_yi: fYi, liab_ratio: fPct, current_ratio: fRatio };
const bsKpiRow = (p) => (rowsOf('bs_kpi') || []).find((r) => r.period === p);
const bsAsOf = (p) => { const r = bsKpiRow(p); return r ? r.as_of || null : null; };
const bsPer = () => {
  const p = selPer();
  if (bsKpiRow(p)) return p;
  return closest((rowsOf('bs_kpi') || []).filter((r) => r.total_assets_yi != null).map((r) => r.period), p) || p;
};
// 资产负债表没有单列有息负债时，取资金层同一报表日的有息负债（SEC 申报的 XBRL 债务科目）
const fundDebt = (p) => {
  const f = typeof fund === 'function' ? fund() : null, d = bsAsOf(p);
  return f && f.debt != null && d && f.asof === d ? f : null;
};
// 资产负债表、现金流量、现金与资金、估值卡里的小数字：这一期取不到时整格不显示（和核心指标卡同一条规则，docs/page-design.md D）
const hideEmpty = (el, empty) => {
  const box = el.closest('.ly-kpi-value') && el.closest('.ly-bskpi');
  if (box) box.hidden = empty;
};
dash.draw('bsnum', (el) => {
  if (!guard(el, ['bs_kpi'])) return;
  const k = el.dataset.k, p = bsPer(), row = bsKpiRow(p), v = row ? row[k] : null;
  hideEmpty(el, v == null && !(k === 'debt_yi' && fundDebt(p)));
  if (v == null && k === 'debt_yi' && fundDebt(p)) {
    el.replaceChildren(markEl('span', 'funding', 'debt', whereOf({ id: fundDebt(p).id }), fYi(fundDebt(p).debt / 100)));
    return;
  }
  if (v == null) {
    el.replaceChildren(document.createTextNode('—'));
    return;
  }
  el.replaceChildren(markEl('span', 'bs_kpi', k, whereOf({ period: p }), (BS_KFMT[k] || fYi)(Number(v))));
});
dash.draw('bsdelta', (el) => {
  if (!guard(el, ['bs_kpi'])) return;
  const k = el.dataset.k, p = bsPer(), row = bsKpiRow(p), v = row ? row[k] : null;
  ppUnit(el, k, v);
  if (v == null) {
    el.replaceChildren(document.createTextNode('—'));
    return;
  }
  const n = Number(v);
  el.replaceChildren(markEl('span', 'bs_kpi', k, whereOf({ period: p }), k.endsWith('_pp') ? fPP(n) : k.endsWith('_chg') ? fSRatio(n) : fSPct(n)));
});
dash.draw('bsdebtsrc', (el) => {
  const p = bsPer(), row = bsKpiRow(p), f = row && row.debt_yi == null ? fundDebt(p) : null;
  el.textContent = f ? '· 报表未单列，取自资金层' + (f.debt_note ? '（' + f.debt_note + '）' : '') : '';
});
dash.draw('bsasof', (el) => {
  if (!guard(el, ['bs_kpi'])) return;
  const p = bsPer(), row = bsKpiRow(p);
  el.replaceChildren(row ? markEl('span', 'bs_kpi', 'as_of', whereOf({ period: p }), row.as_of) : document.createTextNode('—'));
  if (row && p !== selPer()) el.append(' · ' + fallbackText(`${row.as_of} 期末`));
});

const bsValues = (p) => new Map((rowsOf('bs_lines') || []).filter((r) => r.period === p).map((r) => [r.line, r]));
const missingBalance = (el) => {
  const periods = allQ().filter((p) => bsValues(p).has('total_assets'));
  const per = selPer(), near = closest(periods, per);
  const note = make('div', 'ly-qrow');
  note.append(make('span', 'ly-card-note', `${perName(per)}末暂未收录资产负债表。`));
  if (near) {
    const button = make('button', 'ly-btn', '查看 ' + bsValues(near).get('total_assets').as_of + ' 期末数据');
    button.type = 'button';
    button.onclick = () => pickPer(near);
    note.append(button);
  }
  if (CO.filings?.balance?.length) {
    const link = make('button', 'ly-btn', '查看资产负债表科目');
    link.type = 'button';
    link.onclick = () => {
      chooseReport('balance',null,'total_assets');
      goToSection('balance-statement');
    };
    note.append(link);
  }
  el.replaceChildren(note);
};
// 报表原文中的行号随列报顺序变化。无标准键的项目只按原始标签连续追踪。
function assetKey(i) {
  return JSON.stringify([/^line_\d+$/.test(i.key) ? 'line' : i.key, i.zh]);
}
// 同一期末的附注逐项展示，不能用其他期间的数字补足差额。

dash.draw('bsbars', (el) => {
  if (!guard(el, ['bs_lines'], 'chart')) return;
  const p = bsPer(), vals = bsValues(p);
  el.replaceChildren();
  const ta = vals.get('total_assets');
  if (!ta) return missingBalance(el);
  const total = Number(ta.value);
  const tip = makeTip(el);
  const segMap = new Map(), legMap = new Map();
  const hl = (key) => {
    segMap.forEach((s, k) => s.classList.toggle('ly-dim', key != null && k !== key));
    legMap.forEach((s, k) => s.classList.toggle('ly-dim', key != null && k !== key));
  };
  const drawBar = (title, defs) => {
    const row = make('div', 'ly-bsrow');
    row.append(make('span', 'ly-bslabel', title));
    const bar = make('div', 'ly-flowbar ly-bsbar');
    row.append(bar);
    el.append(row);
    const barW = bar.clientWidth || el.clientWidth || 600;
    defs.forEach(([key, label, ci, alpha]) => {
      const r = vals.get(key);
      if (!r || Number(r.value) <= 0) return;
      const frac = Number(r.value) / total;
      const seg = make('div', 'ly-flowseg');
      seg.style.width = `${frac * 100}%`;
      const fill = bsColor(ci);
      seg.style.background = alpha===1 ? fill : 'color-mix(in srgb, '+fill+' '+(100*alpha)+'%, var(--color-bg))';
      if(ci==null || alpha<1) seg.style.color='var(--color-fg)';
      if (barW * frac >= textPx(label, bar) + 12) seg.textContent = label;
      seg.addEventListener('pointermove', (event) => {
        const [px, py] = d3.pointer(event, el);
        showTip(tip, el, px, py, (t) => {
          tipHead(t, `${zhEn(BS_LABEL[key] || label, termEn(key))} · ${r.as_of}`);
          tipLine(t, null, '金额', `${yiText(Number(r.value))} 亿${CUR}`);
          tipLine(t, null, '占总资产', fPct(Number(r.pct_assets)));
          tipLine(t, null, '比去年同期', r.yoy == null ? '—' : fSPct(Number(r.yoy)));
        });
        hl(key);
      });
      seg.addEventListener('pointerleave', () => {
        tip.hidden = true;
        hl(null);
      });
      segMap.set(key, seg);
      bar.append(seg);
    });
  };
  drawBar('资产', BS_ASSETS);
  drawBar('负债与权益', BS_CLAIMS);
  const legend = make('div', 'ly-bslegend');
  [['资产', BS_ASSETS], ['负债与权益', BS_CLAIMS]].forEach(([title, defs]) => {
    const col = make('div', 'ly-bscol');
    col.append(withEn(make('p', 'ly-bscol-title', title), title === '资产' ? 'Assets' : 'Liabilities and equity'));
    defs.forEach(([key, label, ci, alpha]) => {
      const r = vals.get(key);
      if (!r || Number(r.value) === 0) return;     // 是 0 的科目（报表里列了但没有余额）图里没有，图例也不列
      const line = make('div', 'ly-flowrow');
      const sw = make('span', 'ly-sw');
      sw.style.background = bsColor(ci);
      sw.style.opacity = String(alpha);
      line.append(sw, withEn(make('span', 'ly-flowname', label), termEn(key)), make('span', 'ly-num', `${yiText(Number(r.value))} 亿`), make('span', 'ly-num ly-flowper', fPct(Number(r.pct_assets))));
      line.addEventListener('pointerenter', () => hl(key));
      line.addEventListener('pointerleave', () => hl(null));
      legMap.set(key, line);
      col.append(line);
    });
    legend.append(col);
  });
  el.append(legend);
  if(CO.id && CO.filings?.balance) {
    const at=CO.filings.balance.find(r=>r.pe===ta.as_of);
    const lines=CO.asset_detail?.[ta.as_of]?.liabilities?.lines;
    const keys=['short_term_debt','accounts_payable','long_term_debt'].filter(k=>vals.has(k));
    const note=make('div','ly-nca-head');
    note.append(make('span','ly-card-note',keys.length?'负债余额已扣除图中单列的负债。查看趋势':
      '该期负债只核对到合计。查看趋势'));
    if(at) {
      const menu=make('select','dash-select ly-claim-menu');
      menu.setAttribute('aria-label','查看负债分项趋势');
      menu.add(new Option('选择负债科目',''));
      const add=(key,code=key)=>menu.add(new Option(reportTerm(TERM[key]||key).zh,code));
      for(const k of ['total_current_liabilities','noncurrent_liabilities','total_debt',...keys]) {
        if(k==='total_debt'?at[k]!=null:vals.has(k)) add(k);
      }
      for(const k of Object.keys(lines||{})) if(k!=='trade_other_payables') add(k,'claim-'+k);
      menu.onchange=()=>{
        if(!menu.value) return;
        chooseReport('balance',filingKey(at),menu.value);
        goToSection('balance-statement');
      };
      if(menu.length>1) note.append(menu);
    }
    if(note.childElementCount>1) el.append(note);
  }
});

dash.draw('bstrend', (el) => {
  if (!guard(el, ['bs_lines', 'bs_kpi'], 'chart')) return;
  const defs = param('bsv') === 'claims' ? BS_CLAIMS : BS_ASSETS;
  const yearly = param('bg') === 'y', kind = yearly ? 'y' : 'q';
  const rows = rowsOf('bs_lines').filter((r) => r.kind === kind);
  const quarters = [...new Set(rows.map((r) => r.period))].sort();
  const by = new Map(rows.map((r) => [`${r.period}|${r.line}`, Number(r.value)]));
  const asOf = new Map(rows.map((r) => [r.period, r.as_of]));
  const ratio = new Map(rowsOf('bs_kpi').filter((r) => r.kind === kind && r.liab_ratio != null && r.liab_ratio !== '').map((r) => [r.period, Number(r.liab_ratio)]));
  el.replaceChildren();
  if (!quarters.length) return missingBalance(el);
  const table = quarters.map((q) => {
    const o = { period: q };
    defs.forEach(([key]) => {
      o[key] = Math.max(0, by.get(`${q}|${key}`) || 0) / 100;
    });
    return o;
  });
  const W = Math.max(320, el.clientWidth || 600), H = 260, bottom = H - 24, topY = 14;
  const layers = d3.stack().keys(defs.map((d) => d[0]))(table);
  const svg = svgIn(el, W, H);
  const y = d3.scaleLinear([0, d3.max(layers, (s) => d3.max(s, (d) => d[1])) || 1], [bottom, topY]).nice(5);
  const ticks = y.ticks(5);
  const leftW = Math.ceil(textWidth(svg, ticks.map((t) => fInt(t)), 'ly-tick')) + 12;
  // 资不抵债的期间资产负债率超过 100%（Alnylam 2022–2024），右轴放大到最高的一期，折线不出图
  const rMax = Math.max(1, d3.max([...ratio.values()]) || 0);
  const yR = d3.scaleLinear([0, rMax > 1 ? Math.ceil(rMax * 4) / 4 : 1], [bottom, topY]);
  const rTicks = rMax > 1 ? [0, 0.5, 1, yR.domain()[1]] : [0, 0.5, 1];
  const rightW = Math.ceil(textWidth(svg, rTicks.map((t) => fPct0(t)), 'ly-tick')) + 12;
  const x = d3.scaleBand(quarters, [leftW, W - rightW]).paddingInner(0.22).paddingOuter(0.1);
  const step = x.step(), off = (step - x.bandwidth()) / 2;
  const g = svg.append('g');
  g.append('g').selectAll('line').data(ticks).join('line').attr('x1', leftW).attr('x2', W - rightW).attr('y1', (t) => y(t)).attr('y2', (t) => y(t)).style('stroke', 'var(--cds-chart-grid)');
  g.append('g').attr('class', 'ly-tick').selectAll('text').data(ticks).join('text').attr('x', leftW - 8).attr('y', (t) => y(t)).attr('dy', '0.32em').attr('text-anchor', 'end').text((t) => fInt(t));
  (yearly ? markYear : markPeriod)(g, x, selPer(), topY - 4, bottom);
  layers.forEach((layer) => {
    const def = defs.find((d) => d[0] === layer.key);
    g.append('g').style('fill', bsColor(def[2])).attr('fill-opacity', def[3]).selectAll('rect').data(layer).join('rect')
      .attr('x', (d) => x(d.data.period)).attr('width', x.bandwidth()).attr('y', (d) => y(d[1])).attr('height', (d) => Math.max(0, y(d[0]) - y(d[1])));
  });
  const pts = quarters.map((q) => ({ q, v: ratio.get(q) })).filter((d) => d.v != null);
  const cx = (d) => x(d.q) + x.bandwidth() / 2;
  g.append('path').attr('d', d3.line().x(cx).y((d) => yR(d.v))(pts)).style('fill', 'none').style('stroke', 'var(--color-fg)').attr('stroke-opacity', 0.75).attr('stroke-width', 2).attr('stroke-linejoin', 'round').attr('stroke-linecap', 'round');
  g.append('g').attr('class', 'ly-tick').selectAll('text').data(rTicks).join('text').attr('x', W - rightW + 8).attr('y', (t) => yR(t)).attr('dy', '0.32em').text((t) => fPct0(t));
  if (yearly) g.append('g').attr('class', 'ly-tick').selectAll('text').data(quarters).join('text').attr('x', (p) => x(p) + x.bandwidth() / 2).attr('y', H - 6).attr('text-anchor', 'middle').text(yearTick);
  else yearLabels(g.append('g').attr('class', 'ly-tick'), quarters, x, H - 6);
  const tip = makeTip(el);
  const hoverBand = g.append('rect').attr('y', topY - 4).attr('height', bottom - topY + 4).attr('width', step).style('fill', 'var(--color-fg)').attr('fill-opacity', 0).attr('rx', 3).attr('pointer-events', 'none');
  g.append('g').selectAll('rect').data(table).join('rect').attr('x', (o) => x(o.period) - off).attr('width', step).attr('y', 0).attr('height', bottom).attr('fill', 'transparent').style('cursor', 'pointer')
    .on('pointerenter pointermove', (event, o) => {
      hoverBand.attr('x', x(o.period) - off).attr('fill-opacity', 0.05);
      const [px, py] = d3.pointer(event, el);
      showTip(tip, el, px, py, (t) => {
        tipHead(t, yearly ? (periodsInYear(o.period) < PPY ? `${o.period}${FY}（截至 ${asOf.get(o.period)}）` : `${o.period}${FY}末`) : `${perName(o.period)}末`);
        defs.slice().reverse().forEach(([key, label, ci]) => {
          if (!o[key]) return;
          tipLine(t, bsColor(ci), label, `${fYi(o[key])} 亿`);
        });
        if (ratio.get(o.period) != null) tipLine(t, null, '资产负债率', fPct(ratio.get(o.period)));
      });
    })
    .on('click', (event, o) => pickPer(o.period));
  svg.on('pointerleave', () => {
    tip.hidden = true;
    hoverBand.attr('fill-opacity', 0);
  });
});

dash.draw('bslegend', (el) => {
  if (!guard(el, ['bs_lines'], 'chart')) return;
  // 只列出这家公司披露过的项目（礼来全部都有）
  const have = new Set(rowsOf('bs_lines').filter((r) => r.kind === 'q').map((r) => r.line));
  const defs = (param('bsv') === 'claims' ? BS_CLAIMS : BS_ASSETS).filter((d) => have.has(d[0]));
  const items = defs.map(([, label, ci, alpha]) => {
    const it = make('span', 'ly-leg');
    const sw = make('span', 'ly-sw');
    sw.style.background = bsColor(ci);
    sw.style.opacity = String(alpha);
    it.append(sw, document.createTextNode(label));
    return it;
  });
  const line = make('span', 'ly-leg');
  line.append(make('span', 'ly-sw ly-sw-line'), document.createTextNode('资产负债率（右轴）'));
  el.replaceChildren(...items, line);
});

// ---------- 增长拆解 ----------
const pvRegions = () => {
  const rows = rowsOf('prv_p') || [];
  const regs = [...new Set(rows.map((r) => r.region))];
  return [...regs.filter((r) => !/total/i.test(r)), ...regs.filter((r) => /total/i.test(r))];
};
const selRegion = () => {
  const regs = pvRegions(), rg = param('rg');
  return regs.includes(rg) ? rg : regs.find((r) => /total/i.test(r)) || regs[0];
};
dash.draw('rgsel', (el) => {
  if (!guard(el, ['prv_p'], 'chart')) return;
  const cur = selRegion(), regs = pvRegions();
  const ordered = [...regs.filter((r) => /total/i.test(r)), ...regs.filter((r) => !/total/i.test(r))];
  el.replaceChildren(...ordered.map((r) => {
    const b = withEn(make('button', null, REGION_ZH[r] || r), regionEn(r));
    b.type = 'button';
    b.setAttribute('aria-pressed', String(r === cur));
    b.addEventListener('click', () => dash.setParams({ rg: r }));
    return b;
  }));
});
dash.draw('prv', (el) => {
  if (!guard(el, ['prv_p'], 'chart')) return;
  const rg = selRegion();
  const data = rowsOf('prv_p').filter((r) => r.kind === 'q' && r.region === rg).sort((a, b) => (a.period < b.period ? -1 : 1))
    .map((r) => ({ quarter: r.period, volume: r.volume, price: r.price, rate: r.rate, total: r.total_change }));
  el.replaceChildren();
  if (!data.length) return;
  const W = Math.max(300, el.clientWidth || 560), H = 240, bottom = H - 24, topY = 12;
  const layers = d3.stack().keys(PRV_KEYS.map((k) => k[0])).value((d, k) => d[k] || 0).offset(d3.stackOffsetDiverging)(data);
  const lo = Math.min(0, d3.min(layers, (s) => d3.min(s, (d) => d[0])), d3.min(data, (d) => (d.total == null ? 0 : d.total)));
  const hi = Math.max(0, d3.max(layers, (s) => d3.max(s, (d) => d[1])), d3.max(data, (d) => (d.total == null ? 0 : d.total)));
  const svg = svgIn(el, W, H);
  const y = d3.scaleLinear([lo, hi === lo ? lo + 0.1 : hi], [bottom, topY]).nice(5);
  const ticks = y.ticks(5);
  const leftW = Math.ceil(textWidth(svg, ticks.map((t) => fPct0(t)), 'ly-tick')) + 12;
  const x = d3.scaleBand(data.map((d) => d.quarter), [leftW, W - 8]).paddingInner(0.25).paddingOuter(0.1);
  const step = x.step(), off = (step - x.bandwidth()) / 2;
  const g = svg.append('g');
  g.append('g').selectAll('line').data(ticks).join('line').attr('x1', leftW).attr('x2', W - 8).attr('y1', (t) => y(t)).attr('y2', (t) => y(t)).style('stroke', 'var(--cds-chart-grid)');
  g.append('g').attr('class', 'ly-tick').selectAll('text').data(ticks).join('text').attr('x', leftW - 8).attr('y', (t) => y(t)).attr('dy', '0.32em').attr('text-anchor', 'end').text((t) => fPct0(t));
  markPeriod(g, x, selPer(), topY, bottom);
  layers.forEach((layer) => {
    const def = PRV_KEYS.find((k) => k[0] === layer.key);
    g.append('g').style('fill', color(def[2])).selectAll('rect').data(layer).join('rect')
      .attr('x', (d) => x(d.data.quarter)).attr('width', x.bandwidth()).attr('y', (d) => y(Math.max(d[0], d[1]))).attr('height', (d) => Math.abs(y(d[0]) - y(d[1])));
  });
  g.append('line').attr('x1', leftW).attr('x2', W - 8).attr('y1', y(0)).attr('y2', y(0)).style('stroke', 'var(--cds-chart-axis)');
  const cx = (d) => x(d.quarter) + x.bandwidth() / 2;
  const pts = data.filter((d) => d.total != null);
  g.append('path').attr('d', d3.line().x(cx).y((d) => y(d.total))(pts)).style('fill', 'none').style('stroke', 'var(--color-fg)').attr('stroke-width', 2).attr('stroke-linejoin', 'round').attr('stroke-linecap', 'round');
  g.append('g').selectAll('circle').data(pts).join('circle').attr('cx', cx).attr('cy', (d) => y(d.total)).attr('r', 2.4).style('fill', 'var(--color-fg)');
  yearLabels(g.append('g').attr('class', 'ly-tick'), data.map((d) => d.quarter), x, H - 6);
  const tip = makeTip(el);
  const hoverBand = g.append('rect').attr('y', topY).attr('height', bottom - topY).attr('width', step).style('fill', 'var(--color-fg)').attr('fill-opacity', 0).attr('rx', 3).attr('pointer-events', 'none');
  g.append('g').selectAll('rect').data(data).join('rect').attr('x', (d) => x(d.quarter) - off).attr('width', step).attr('y', 0).attr('height', bottom).attr('fill', 'transparent').style('cursor', 'pointer')
    .on('pointerenter pointermove', (event, d) => {
      hoverBand.attr('x', x(d.quarter) - off).attr('fill-opacity', 0.05);
      const [px, py] = d3.pointer(event, el);
      showTip(tip, el, px, py, (t) => {
        tipHead(t, `${perName(d.quarter)} · ${zhEn(REGION_ZH[rg] || rg, regionEn(rg))}`);
        PRV_KEYS.forEach(([k, name, ci]) => tipLine(t, color(ci), zhEn(name, enOf('terms', k)), d[k] == null ? 'NM' : fSPct0(d[k])));
        tipLine(t, null, '合计增速', d.total == null ? 'NM' : fSPct0(d.total));
      });
    })
    .on('click', (event, d) => pickPer(d.quarter));
  svg.on('pointerleave', () => {
    tip.hidden = true;
    hoverBand.attr('fill-opacity', 0);
  });
});

dash.draw('prvreg', (el) => {
  if (!guard(el, ['prv_p'], 'chart')) return;
  const p = selPer(), regs = pvRegions();
  const here = rowsOf('prv_p').filter((r) => r.period === p);
  const data = regs.map((g) => here.find((r) => r.region === g)).filter(Boolean)
    .map((r) => ({ region: r.region, revenue: r.revenue, volume: r.volume, price: r.price, rate: r.rate, total: r.total_change }));
  el.replaceChildren();
  if (!data.length) return;
  const W = Math.max(300, el.clientWidth || 560), rowH = 26, H = data.length * rowH + 8;
  const svg = svgIn(el, W, H);
  const labW = Math.ceil(textWidth(svg, data.map((d) => REGION_ZH[d.region] || d.region), 'ly-tick')) + 10;
  const revW = 0;      // 各地区营收额在「收入构成 · 地区」，这里只画变动拆分（docs/page-design.md C 第 3 条）
  const totW = Math.ceil(textWidth(svg, data.map((d) => (d.total == null ? 'NM' : fSPct0(d.total))), 'ly-tick')) + 12;
  const ext = d3.max(data, (d) => Math.max(Math.abs(d.total || 0), PRV_KEYS.reduce((s, [k]) => s + Math.max(0, d[k] || 0), 0), PRV_KEYS.reduce((s, [k]) => s + Math.max(0, -(d[k] || 0)), 0))) || 0.1;
  const x = d3.scaleLinear([-ext, ext], [labW + revW, W - totW]).nice();
  const g = svg.append('g');
  g.append('line').attr('x1', x(0)).attr('x2', x(0)).attr('y1', 2).attr('y2', H - 4).style('stroke', 'var(--cds-chart-axis)');
  data.forEach((d, i) => {
    const mid = 4 + i * rowH + rowH / 2 - 2;
    const lab = g.append('text').attr('class', 'ly-tick').attr('x', 0).attr('y', mid).attr('dy', '0.32em').text(REGION_ZH[d.region] || d.region);
    if (/total/i.test(d.region)) lab.style('font-weight', 600);
    let pos = 0, neg = 0;
    PRV_KEYS.forEach(([k, , ci]) => {
      const v = d[k];
      if (v == null || v === 0) return;
      const a = v > 0 ? pos : neg, b = a + v;
      if (v > 0) pos = b;
      else neg = b;
      g.append('rect').attr('x', x(Math.min(a, b))).attr('width', Math.abs(x(b) - x(a))).attr('y', mid - 7).attr('height', 14).style('fill', color(ci));
    });
    if (d.total != null) g.append('line').attr('x1', x(d.total)).attr('x2', x(d.total)).attr('y1', mid - 10).attr('y2', mid + 10).style('stroke', 'var(--color-fg)').attr('stroke-width', 2);
    g.append('text').attr('class', 'ly-tick').attr('x', W - 2).attr('y', mid).attr('dy', '0.32em').attr('text-anchor', 'end').text(d.total == null ? 'NM' : fSPct0(d.total));
  });
});

// ---------- 图例色块与阈值文字 ----------
dash.draw('swatch', (el) => {
  el.style.background = color(Number(el.dataset.k) || 0);
});
dash.draw('productnote', (el) => {
  const p = productPeriod();
  const note = annualOnly ? '仅收录年度产品收入，未拆分到季度。' : CO.product_mode === 'h' ? '产品以半年或全年列示。' : '';
  const native = CO.product_periods || productPeriods().filter((x) => !isYear(x));
  const frequency = annualOnly ? '年度' : CO.product_mode === 'h' ? '半年' : '季度';
  let periods = native.filter((x) => annualOnly || x[4] === (CO.product_mode === 'h' ? 'H' : 'Q')).sort();
  // 只数热力图里真有产品的期间（Moderna 2021–2022 只有收入类型，热力图从 2023 年开始，原来写“2021Q1 至 2026Q3”）
  const hs = heatSetup(), have = new Set((hs.rows || []).filter((r) => r.total != null && hs.prods.includes(r.product)).map((r) => r.period));
  if (have.size && periods.some((x) => have.has(x))) periods = periods.filter((x) => have.has(x));
  el.textContent = note + (periods.length ? `${frequency}记录 ${periods.length} 期 · ${periods[0]} 至 ${periods[periods.length - 1]}。` : '')
    + productPeriodNote(p);
  if (CO.cadence_note) el.append(' ' + CO.cadence_note);
  if (CO.product_sources?.[p]?.startsWith('https://')) {
    const urls = CO.product_sources[p].split(' − ');
    urls.forEach((url, index) => {
      const source = make('a', 'ly-p-source', urls.length === 1 ? ' 季报原表 ↗' : index ? ' 前三季原表 ↗' : ' 年报原表 ↗');
      source.href = url;
      source.target = '_blank';
      source.rel = 'noopener noreferrer';
      el.append(source);
    });
    if (urls.length > 1) el.append('（全年减前三季）');
    if (CO.product_basis) el.append(' ' + CO.product_basis);
  }
});
dash.draw('pperiod', (el) => {
  const p = productPeriod();
  el.textContent = perName(p) + productPeriodNote(p, true);
});

// ---------- 产品热力图 ----------
const heatSetup = () => {
  const kind = param('hg');
  const rows = productRows().filter((r) => r.kind === kind);
  const periods = [...new Set(rows.map((r) => r.period))].sort();
  const native = productRows().filter((r) => r.kind === (annualOnly ? 'y' : kind === 'h' ? 'h' : 'q'));
  const recent = new Set([...new Set(native.map((r) => r.period))].sort().slice(kind === 'h' ? -2 : -HEAT_WINDOW));
  const ttm = d3.rollup(native.filter((r) => recent.has(r.period)), (v) => d3.sum(v, (r) => Number(r.total)), (r) => r.product);
  const areaOf = new Map(rows.map((r) => [r.product, r.area]));
  const all = [...areaOf.keys()].sort((a, b) => AREAS.indexOf(areaOf.get(a)) - AREAS.indexOf(areaOf.get(b)) || (ttm.get(b) || 0) - (ttm.get(a) || 0));
  const top = all.filter((p) => ttm.get(p) >= HEAT_MIN && !/^Other\b/i.test(p));
  const selected = selP();
  const prods = param('hs') === 'top' && top.length ? all.filter((p) => top.includes(p) || p === selected) : all;
  return { rows, periods, areaOf, prods, count: all.length, top: top.length };
};
dash.draw('heatinfo', (el) => {
  const { prods, count, top } = heatSetup();
  const term = CO.product_mode === 'h' || param('hg') === 'h' ? '半年' : '季度';
  const label = annualOnly ? '最近一个全年' : term === '半年' ? '最近两个半年' : '最近四个季度';
  const desc = param('hs') === 'all' ? '全部项目' : top ? `主要产品为${label}收入合计不少于 ${HEAT_MIN / 100} 亿${CUR}的单列产品，保留当前选项` : '无项目达到主要产品门槛，显示全部';
  el.textContent = `${param('hg') === 'y' ? '年度' : term} · ${prods.length} / ${count} 项 · ${desc}`;
});
dash.draw('heat', (el) => {
  if (!guard(el, ['product_p'], 'chart')) return;
  const hm = param('hm'), yearly = param('hg') === 'y';
  const { rows, periods, areaOf, prods } = heatSetup();
  el.replaceChildren();
  if (!prods.length) {
    el.append(make('p', 'ly-card-note', '尚无此频率的产品明细，请切换到已收录的期间。'));
    return;
  }
  if (hm === 'yoy' && !rows.some((r) => r.yoy != null)) {
    el.append(make('p', 'ly-card-note', '缺少同一产品的上年同期可比收入，暂无同比增速。'));
    return;
  }
  const cell = new Map(rows.map((r) => [`${r.period}|${r.product}`, r]));
  const rowMax = new Map(prods.map((p) => [p, d3.max(periods, (q) => Math.max(0, Number((cell.get(`${q}|${p}`) || {}).total || 0))) || 1]));
  const rowH = 20, top = 20, H = top + prods.length * rowH + 4;
  const W = Math.max(320, el.clientWidth || 720, periods.length * 16 + 186);
  const svg = svgIn(el, W, H);
  svg.style('min-width', W + 'px');
  const labW = Math.min(Math.floor(W * 0.43), 284, Math.ceil(textWidth(svg, prods, 'ly-tick')) + 20);
  const x = d3.scaleBand(periods, [labW, W - 2]).paddingInner(0.08);
  const y = d3.scaleBand(prods, [top, top + prods.length * rowH]).paddingInner(0.14);
  const g = svg.append('g');
  if (yearly || (CO.product_mode === 'h' && x.bandwidth() >= 40)) g.append('g').attr('class', 'ly-tick').selectAll('text').data(periods).join('text').attr('x', (p) => x(p) + x.bandwidth() / 2).attr('y', 12).attr('text-anchor', 'middle').text((p) => yearly ? p + (monthsOf(p) < 12 ? '*' : '') : qTick(p));
  else yearLabels(g.append('g').attr('class', 'ly-tick'), periods, x, 12);
  const p0 = selP(), pp = productPeriod(), yp0 = pp.slice(0, 4);
  const qs0 = yearly ? (x(yp0) != null ? [yp0] : []) : periods.filter((q) => inPer(q, pp));
  prods.forEach((p) => {
    g.append('circle').attr('cx', 5).attr('cy', y(p) + y.bandwidth() / 2).attr('r', 3.5).style('fill', areaColor(areaOf.get(p)));
    const t = g.append('text').attr('class', 'ly-tick ly-heat-label').attr('x', 14).attr('y', y(p) + y.bandwidth() / 2).attr('dy', '0.32em').text(p).style('cursor', 'pointer').attr('role', 'button').attr('tabindex', 0).attr('aria-label', p)
      .on('click', () => selectProduct(p)).on('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); selectProduct(p); }
      });
    if (t.node().getComputedTextLength() > labW - 20) {
      let n = p.length;
      while (n > 1 && t.node().getComputedTextLength() > labW - 20) t.text(p.slice(0, --n) + '…');
      t.append('title').text(p);
    }
    if (p === p0) t.style('fill', 'var(--color-fg)').style('font-weight', 600);
  });
  if (qs0.length) {
    const x0 = x(qs0[0]) - 1, x1 = x(qs0[qs0.length - 1]) + x.bandwidth() + 1;
    g.append('rect').attr('x', x0).attr('width', x1 - x0).attr('y', top - 2).attr('height', prods.length * rowH + 2).style('fill', 'none').style('stroke', 'var(--color-fg)').attr('stroke-opacity', 0.5).attr('rx', 2);
  }
  const cells = [];
  prods.forEach((p) => periods.forEach((q) => {
    const c = cell.get(`${q}|${p}`);
    if (c) cells.push(c);
  }));
  const tip = makeTip(el);
  g.append('g').selectAll('rect').data(cells).join('rect')
    .attr('data-period', (c) => c.period).attr('data-product', (c) => c.product)
    .attr('x', (c) => x(c.period)).attr('width', x.bandwidth()).attr('y', (c) => y(c.product)).attr('height', y.bandwidth()).attr('rx', 2)
    .style('fill', (c) => {
      if (hm === 'yoy') return c.yoy == null ? 'none' : Number(c.yoy) >= 0 ? 'var(--color-ok)' : 'var(--color-bad)';
      return Number(c.total) < 0 ? 'var(--color-bad)' : areaColor(c.area);
    })
    .attr('fill-opacity', (c) => {
      if (hm === 'yoy') {
        const v = c.yoy == null ? 0 : Number(c.yoy);
        return 0.08 + 0.8 * Math.min(1, Math.abs(v) / (v >= 0 ? 1 : 0.5));
      }
      return 0.1 + 0.9 * Math.pow(Math.max(0, Number(c.total)) / rowMax.get(c.product), 0.75);
    })
    .attr('pointer-events', 'all').style('stroke', (c) => (c.product === p0 ? 'var(--color-fg)' : 'none')).attr('stroke-opacity', 0.35)
    .style('cursor', 'pointer')
    .on('pointerenter pointermove', (event, c) => {
      const [px, py] = d3.pointer(event, el);
      showTip(tip, el, px, py, (t) => {
        tipHead(t, `${c.product} · ${perName(c.period)}${c.partial ? '（仅含单列期间）' : ''}`);
        tipLine(t, areaColor(c.area), '收入', `${fNum(Number(c.total))} 百万${CUR}`);
        tipLine(t, null, yearly && c.months < 12 ? '同比（相同期间）' : '同比', c.yoy == null ? '—' : fSPct(Number(c.yoy)));
        tipLine(t, null, '占总营收', shareText(c.share));
      });
    })
    .on('pointerleave', () => {
      tip.hidden = true;
    })
    .on('click', (event, c) => pickProductPeriod(c.period, { p: c.product }));
});

// ---------- 产品版图 ----------
const mapRows = () => productRows().filter((r) => r.period === productPeriod()).sort((a, b) => b.total - a.total);
const mapArea = (rows) => rows.some((r) => r.area === dash.params().ma) ? dash.params().ma : '';
dash.draw('maparea', (el) => {
  const rows = mapRows(), groups = new Set(rows.map((r) => r.area));
  el.replaceChildren(new Option('全部分组 · ' + rows.length + ' 项', ''),
    // 只写名字：各领域的合计在「收入构成 · 领域」（docs/page-design.md C 第 4 条）
    ...AREAS.filter((a) => groups.has(a)).map((a) => new Option(AREA_ZH[a] || a, a)));
  el.value = mapArea(rows);
  el.onchange = () => dash.setParams({ ma: el.value || null });
});

// 版图只画能容纳标签和金额的正收入项。缩小窗口或更换分组后重新布局，完整清单始终可选。
dash.draw('tree', (el) => {
  if (!guard(el, ['product_p'], 'chart')) return;
  const per = productPeriod(), p0 = selP(), all = mapRows(), area = mapArea(all);
  const rows = all.filter((r) => !area || r.area === area);
  const W = Math.max(220, el.clientWidth || 520), H = rows.length < 3 ? 148 : W < 420 ? 300 : 340;
  el.replaceChildren();
  const positives = rows.filter((r) => r.total > 0);
  // 按面积取舍：按全部正收入的比例算，小于约 30×30 像素的项不画（金额在热力图里）。
  // 以前要求每块都放得下名字和金额（78×42），第二名被挤成窄条时整张图退回到只画第一名（Alnylam 4 个产品只画 1 块）
  const sumAll = d3.sum(positives, (r) => Number(r.total));
  const MIN_AREA = 900;
  let count = positives.filter((r) => Number(r.total) / sumAll * W * H >= MIN_AREA).length, leaves = [];
  if (count) {
    const groups = d3.groups(positives.slice(0, count), (r) => r.area);
    const root = d3.hierarchy({ children: groups.map(([a, rr]) => ({ area: a, children: rr })) })
      .sum((d) => Number(d.total) || 0).sort((a, b) => b.value - a.value);
    d3.treemap().size([W, H]).paddingInner((d) => d.depth ? 2 : 5).round(true)(root);
    leaves = root.leaves();
  }
  if (leaves.length) {
    const svg = svgIn(el, W, H), tip = makeTip(el);
    const nodes = svg.selectAll('g').data(leaves).join('g')
      .attr('transform', (d) => `translate(${d.x0},${d.y0})`).attr('role', 'button').attr('tabindex', 0)
      .attr('aria-pressed', (d) => String(d.data.product === p0)).style('cursor', 'pointer')
      .attr('aria-label', (d) => `${d.data.product} · ${AREA_ZH[d.data.area] || d.data.area} · ${fNum(d.value)} 百万${CUR}`);
    nodes.append('rect').attr('width', (d) => d.x1 - d.x0).attr('height', (d) => d.y1 - d.y0).attr('rx', 3)
      .style('fill', (d) => areaColor(d.data.area)).attr('fill-opacity', 0.9)
      .style('stroke', (d) => d.data.product === p0 ? 'var(--color-fg)' : 'none').attr('stroke-width', 2);
    nodes.each(function (d) {
      const w = d.x1 - d.x0 - 10, h = d.y1 - d.y0, node = d3.select(this);
      // 块太小时不写字（悬停和点选照常）；放得下一行时只写名字
      if (w < 30 || h < 20) return;
      const line = (cls, y, s) => node.append('text').attr('class', cls).attr('x', 5).attr('y', y).text(s);
      const title = line('ly-tree-label', 16, d.data.product);
      const chars = Array.from(d.data.product);
      while (chars.length > 1 && title.node().getComputedTextLength() > w) {
        chars.pop();
        title.text(chars.join('') + '…');
      }
      if (h < 38) return;
      // 同一张图里统一用“亿”（以前不到 10 百万的写“9.329 百万”，和旁边的“0.37 亿”混在一起）
      const amount = yiText(d.value) + ' 亿';
      const value = line('ly-tree-value', 32, amount + (d.data.share == null ? '' : ' · ' + shareText(d.data.share)));
      if (value.node().getComputedTextLength() > w) value.text(amount);
      if (value.node().getComputedTextLength() > w) value.attr('textLength', w).attr('lengthAdjust', 'spacingAndGlyphs');
      if (d.y1 - d.y0 >= 65) {
        const name = AREA_ZH[d.data.area] || d.data.area;
        if (textPx(name, el) < w) line('ly-tree-value', d.y1 - d.y0 - 8, name);
      }
    });
    nodes.on('pointerenter pointermove', (event, d) => {
      const [px, py] = d3.pointer(event, el);
      showTip(tip, el, px, py, (t) => {
        tipHead(t, `${d.data.product} · ${perName(per)}`);
        tipLine(t, areaColor(d.data.area), zhEn(AREA_ZH[d.data.area] || d.data.area, areaEn(d.data.area)), `${fNum(d.value)} 百万${CUR}`);
        tipLine(t, null, '占总营收', shareText(d.data.share));
        tipLine(t, null, '同比', d.data.yoy == null ? '—' : fSPct(Number(d.data.yoy)));
      });
    }).on('pointerleave', () => { tip.hidden = true; })
      .on('click', (_, d) => selectProduct(d.data.product))
      .on('keydown', (e, d) => {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); selectProduct(d.data.product); }
      });
  }
  // 版图只画图；每个产品逐期的金额、同比在「产品热力图」，点方块在「产品详情」看这一项
  const note = leaves.length ? `图中列出收入前 ${count} 项，合计 ${fYi(d3.sum(leaves, (d) => d.value) / 100)} 亿${CUR}；本组共 ${rows.length} 项，逐项金额见「产品热力图」。` : '本期没有正收入项目。';
  el.append(make('p', 'ly-card-note', note));
});

// ---------- 产品详情 ----------
const productRow = () => {
  const rows = rowsOf('product_p'), p = selP(), per = productPeriod();
  return rows && p ? rows.find((r) => r.product === p && r.period === per) : null;
};
dash.draw('pcoverage', (el) => {
  const row = productRow();
  if (!row) {
    el.textContent = ' · 该产品本期没有单列金额。';
    const found = productRows().filter((r) => r.product === selP());
    const period = closest(found.map((r) => r.period), productPeriod());
    if (period) {
      const button = make('button', 'ly-btn', '查看' + perName(period));
      button.type = 'button';
      button.onclick = () => pickProductPeriod(period, { p: selP() });
      el.append(button);
    }
    return;
  }
  el.textContent = (row.partial ? ' · 仅合计单列收入的期间' : '') + (row.share == null ? ' · 同期总营收无法核对，占比留空' : '') +
    (Math.abs(row.total) < 5 && row.total !== 0 ? ` · 收入 ${fNum(row.total)} 百万${CUR}` : '');
});
dash.draw('pname', (el) => {
  if (!guard(el, ['product_p'])) return;
  const p = selP(), row = productRow();
  document.getElementById('product').dataset.selected = p || '';
  if (!p) {
    el.replaceChildren(document.createTextNode('—'));
    return;
  }
  el.replaceChildren(row ? markEl('span', 'product_p', 'product', whereOf({ period: row.period, product: p }), p) : document.createTextNode(p));
});
dash.draw('parea', (el) => {
  if (!guard(el, ['product_p'])) return;
  const p = selP(), row = (rowsOf('product_p') || []).find((r) => r.product === p);
  el.style.setProperty('--ly-pill', row ? areaColor(row.area) : 'var(--cds-chart-muted)');
  el.textContent = row ? AREA_ZH[row.area] || row.area : '—';
});
const PFMT = { total_yi: fYi, yoy: fSPct, share: fPct, us: fNum, intl: fNum };
dash.draw('pnum', (el) => {
  el.classList.remove('ly-up', 'ly-down');
  if (!guard(el, ['product_p'])) return;
  const k = el.dataset.k, row = productRow(), v = row ? row[k] : null;
  if (v == null) {
    el.replaceChildren(document.createTextNode('—'));
    return;
  }
  if (k === 'yoy' && Number(v) !== 0) el.classList.add(Number(v) > 0 ? 'ly-up' : 'ly-down');
  el.replaceChildren(markEl('span', 'product_p', k, whereOf({ period: row.period, product: row.product }), PFMT[k](Number(v))));
});
dash.draw('pchart', (el) => {
  if (!guard(el, ['product_p', 'events'], 'chart')) return;
  const period = productPeriod(), p = selP(), events = rowsOf('events');
  const all = productRows().filter((r) => r.kind === productKind(period));
  const quarters = [...new Set(all.map((r) => r.period))].sort();
  const by = new Map(all.filter((r) => r.product === p).map((r) => [r.period, r]));
  el.replaceChildren();
  if (!p || !by.size) { el.append(make('p', 'ly-card-note', '这一频率下没有这一产品的收入。')); return; }
  // 只有合计、没有美国 / 国际拆分的产品不画走势：那就是热力图里这一行（docs/page-design.md C 第 10 条）
  if (![...by.values()].some((r) => r.us != null && r.intl != null)) {
    el.append(make('p', 'ly-card-note', '这一产品只披露合计，逐期收入见「产品热力图」里这一行。'));
    return;
  }
  // 只披露合计、没有美国/国际拆分的季度，画一根中性色的整柱。
  const data = quarters.map((q) => {
    const r = by.get(q), split = !!r && r.us != null && r.intl != null;
    return { quarter: q, us: split ? Number(r.us) : 0, intl: split ? Number(r.intl) : 0, whole: r && !split ? Number(r.total) : 0, total: r ? Number(r.total) : null, split };
  });
  const W = Math.max(300, el.clientWidth || 520), H = 196, bottom = H - 22, topY = 30;
  const layers = d3.stack().keys(['us', 'intl', 'whole']).offset(d3.stackOffsetDiverging)(data);
  const lo = Math.min(0, d3.min(layers, (s) => d3.min(s, (d) => d[0])));
  const hi = Math.max(1, d3.max(layers, (s) => d3.max(s, (d) => d[1])));
  const svg = svgIn(el, W, H);
  const y = d3.scaleLinear([lo / 100, hi / 100], [bottom, topY]).nice(4);
  const ticks = y.ticks(4);
  const leftW = Math.ceil(textWidth(svg, ticks.map((t) => fYi1(t)), 'ly-tick')) + 12;
  const x = d3.scaleBand(quarters, [leftW, W - 4]).paddingInner(0.2).paddingOuter(0.1);
  const g = svg.append('g');
  g.append('g').selectAll('line').data(ticks).join('line').attr('x1', leftW).attr('x2', W - 4).attr('y1', (t) => y(t)).attr('y2', (t) => y(t)).style('stroke', 'var(--cds-chart-grid)');
  g.append('g').attr('class', 'ly-tick').selectAll('text').data(ticks).join('text').attr('x', leftW - 8).attr('y', (t) => y(t)).attr('dy', '0.32em').attr('text-anchor', 'end').text((t) => fYi1(t));
  g.append('text').attr('class', 'ly-tick').attr('x', 0).attr('y', 10).attr('text-anchor', 'start').text(`亿${CUR}`);
  const step = x.step(), off = (step - x.bandwidth()) / 2;
  markPeriod(g, x, period, topY - 4, bottom);
  const cols = { us: color(0), intl: color(2), whole: areaColor(by.values().next().value.area) };
  layers.forEach((layer) => {
    g.append('g').style('fill', cols[layer.key]).selectAll('rect').data(layer).join('rect')
      .attr('x', (d) => x(d.data.quarter)).attr('width', x.bandwidth()).attr('y', (d) => y(Math.max(d[0], d[1]) / 100)).attr('height', (d) => Math.abs(y(d[0] / 100) - y(d[1] / 100)));
  });
  const mine = eventGroups(events.filter((e) => hasProductEvent(e, p)), quarters);
  const lane = g.append('g').style('fill', 'var(--color-fg)').attr('fill-opacity', 0.72);
  mine.forEach((list, q) => {
    [...new Set(list.map((e) => catOf(e.type)))].slice(0, 2).forEach((t, i) => lane.append('path').attr('d', d3.symbol(TYPE_SYMBOL[t] || d3.symbolCircle, 26)()).attr('transform', `translate(${x(q) + x.bandwidth() / 2},${topY - 10 - i * 7})`));
  });
  const axis = g.append('g').attr('class', 'ly-tick');
  if (isYear(period)) axis.selectAll('text').data(quarters).join('text').attr('x', (q) => x(q) + x.bandwidth() / 2).attr('y', H - 6).attr('text-anchor', 'middle').text((q) => q + (monthsOf(q) < 12 ? '*' : ''));
  else yearLabels(axis, quarters, x, H - 6);
  const tip = makeTip(el);
  g.append('g').selectAll('rect').data(data).join('rect').attr('x', (d) => x(d.quarter) - off).attr('width', step).attr('y', 0).attr('height', bottom).attr('fill', 'transparent').style('cursor', 'pointer')
    .on('pointerenter pointermove', (event, d) => {
      const [px, py] = d3.pointer(event, el);
      showTip(tip, el, px, py, (t) => {
        tipHead(t, `${p} · ${perName(d.quarter)}`);
        if (d.total == null) tipLine(t, null, '收入', '当期无数据');
        else if (!d.split) {
          tipLine(t, cols.whole, '合计', `${fNum(d.total)} 百万${CUR}`);
          tipLine(t, null, '美国 / 国际', '未收录拆分');
        } else {
          tipLine(t, cols.us, '美国', `${fNum(d.us)} 百万${CUR}`);
          tipLine(t, cols.intl, '国际', `${fNum(d.intl)} 百万${CUR}`);
          tipLine(t, null, '合计', `${fNum(d.total)} 百万${CUR}`);
        }
        tipEvents(t, mine.get(d.quarter));
      });
    })
    .on('pointerleave', () => {
      tip.hidden = true;
    })
    .on('click', (event, d) => pickProductPeriod(d.quarter, { p }));
});
dash.draw('secfrom', (el) => {
  // 数据说明里的“从哪个季度起改用 SEC 口径”：第一个出现“(combined)”产品的季度；还没有时写“下一个新季度”。
  const rows = rowsOf('product_p');
  if (!rows) {
    el.textContent = '—';
    return;
  }
  const qs = rows.filter((r) => r.kind === 'q' && /\(combined\)$/.test(r.product)).map((r) => r.period).sort();
  el.textContent = qs.length ? perName(qs[0]) : '下一个新季度';
});
dash.draw('pwhole', (el) => {
  // 图例里的“只有合计”：所选产品有只披露合计的季度时才显示。
  const rows = rowsOf('product_p'), p = selP();
  const mine = rows ? rows.filter((r) => r.kind === productKind(productPeriod()) && r.product === p) : [];
  const whole = mine.find((r) => r.us == null || r.intl == null);
  const has = !!whole && mine.some((r) => r.us != null && r.intl != null);      // 没有拆分的产品不画走势，也就不要这个图例
  el.hidden = !has;
  if (!has) {
    el.replaceChildren();
    return;
  }
  const sw = make('span', 'ly-sw');
  sw.style.background = areaColor(whole.area);
  el.replaceChildren(sw, document.createTextNode('合计 Total（未收录美国 / 国际拆分）'));
});
dash.draw('pevents', (el) => {
  if (!guard(el, ['events', 'product_p'], 'table')) return;
  const p = selP();
  const list = rowsOf('events').filter((e) => hasProductEvent(e, p)).sort((a, b) => b.date.localeCompare(a.date));
  // Keep the detail panel compact even for products with years of disclosures.
  el.replaceChildren(...list.slice(0, 5).map((e) => {
    const li = make('li', 'ly-pev');
    const date = markEl('span', 'events', 'date', whereOf({ id: e.id }), e.date_text || e.date);
    date.className = 'ly-pev-date';
    const a = make('a', 'ly-pev-link');
    a.href = e.url;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    if (e.basis) a.append(make('span', 'ly-muted', e.basis + ' · '));
    a.append(markEl('span', 'events', 'title', whereOf({ id: e.id }), e.title));
    li.append(date, a);
    return li;
  }));
  if (list.length) {
    const li = make('li'), button = make('button', 'ly-btn', '查看全部相关事件（' + list.length + '）');
    button.type = 'button';
    button.onclick = () => {
      const card = document.getElementById('events');
      card.querySelector('.ly-ev-find').value = '';
      dash.setParams({ et: '全部', ep: '1', eq: null, ey: '1' });
      card.scrollIntoView({ block: 'start' });
    };
    li.append(button);
    el.append(li);
  }
});

// ---------- 关键事件 ----------
dash.draw('ecount', (el) => {
  if (!guard(el, ['event_counts'])) return;
  const k = el.dataset.k, r = rowsOf('event_counts').find((x) => x.type === k), older = dash.params().ey === '1';
  el.closest('button').hidden = !r && k !== '全部';
  if (r) el.replaceChildren(markEl('span', 'event_counts', older ? 'all' : 'n', whereOf({ type: k }), String(older ? r.all : r.n)));
});
dash.draw('glyph', (el) => {
  el.replaceChildren();
  const svg = d3.select(el).append('svg').attr('width', 10).attr('height', 10).attr('viewBox', '-5 -5 10 10').attr('aria-hidden', 'true');
  svg.append('path').attr('d', d3.symbol(TYPE_SYMBOL[el.dataset.k] || d3.symbolCircle, 26)()).style('fill', 'currentColor');
});
const eventKey = (s) => s.normalize('NFKC').toLowerCase().replace(/[\s‐‑–—-]+/g, '');
dash.draw('erows', (tb) => {
  if (!guard(tb, ['events'], 'table')) return;
  const card = tb.closest('#events'), query = card.querySelector('.ly-ev-find');
  const product = card.querySelector('[data-ev-product]'), period = card.querySelector('[data-ev-period]');
  const et = param('et'), p = selP(), all = rowsOf('events'), qs = new Set(allQ());
  const per = CO.product_mode === null ? selPer() : productPeriod() || selPer();
  const salesPeriods = new Set(productPeriods());
  const inPeriod = (e) => {
    if (per && per[4] === 'H' && e.quarter?.[4] === 'Q') return e.quarter.slice(0, 4) + 'H' + Math.ceil(Number(e.quarter[5]) / 2) === per;
    return inPer(e.quarter, per) || (e.product_period && inPer(e.product_period, per));
  };
  const products = new Set(productRows().filter((r) => !r.placeholder).map((r) => r.product));
  product.parentElement.hidden = !p || !all.some((e) => hasProductEvent(e, p));
  product.nextElementSibling.textContent = '仅看 ' + (p || '所选产品');
  product.checked = !product.parentElement.hidden && dash.params().ep === '1';
  product.onchange = () => dash.setParams({ ep: product.checked ? '1' : null });
  period.nextElementSibling.textContent = '仅看 ' + (per || '所选期');
  period.checked = dash.params().eq === '1';
  period.onchange = () => dash.setParams({ eq: period.checked ? '1' : null });
  // 默认“全部”= 前五类、页面生成日往前两年；勾“含两年以前”列全部年份。只有后两类事件的公司，“全部”含后两类
  const counts = rowsOf('event_counts'), head = counts.find((r) => r.type === '全部') || {};
  const cat = TYPE_ORDER.includes(et) || et === '全部' ? et : catOf(et), older = card.querySelector('[data-ev-older]');
  older.checked = dash.params().ey === '1';
  older.onchange = () => dash.setParams({ ey: older.checked ? '1' : null });
  const inCat = (e) => (cat === '全部' ? head.only || mainCat(catOf(e.type)) : catOf(e.type) === cat);
  const hidden = all.filter((e) => inCat(e) && e.date < head.cutoff).length;
  older.parentElement.hidden = !hidden && !older.checked;
  older.nextElementSibling.textContent = '含两年以前' + (hidden ? '（' + hidden + ' 条）' : '');
  const entries = all.filter((e) => inCat(e) && (older.checked || e.date >= head.cutoff) && (!product.checked || hasProductEvent(e, p))
    && (!period.checked || inPeriod(e))).sort((a, b) => b.date.localeCompare(a.date));
  const row = (e) => {
    const tr = document.createElement('tr'), td = (text) => make('td', null, text);
    tr.dataset.key = e.id;
    if (inPeriod(e)) tr.className = 'ly-hl';
    const ref = make('a', null, e.title);
    ref.href = e.url;
    ref.target = '_blank';
    ref.rel = 'noopener noreferrer';
    const date = td(e.date_text || e.date), title = td(), mobile = make('div', 'ly-ev-mobile');      // 只到月的写成 2016-10
    if (e.basis) date.append(make('small', null, e.basis));
    const periodCell = td(), productCell = td();
    const sales = e.product_period && salesPeriods.has(e.product_period) ? e.product_period : null;
    const report = qs.has(e.quarter) ? e.quarter : null;
    if (sales || report) {
      tr.dataset.linked = '1';
      const activate = () => {
        if (sales) pickProductPeriod(sales, report ? { q: report } : {});
        else if (salesPeriods.has(report)) pickProductPeriod(report);
        else pickPer(report);
      };
      const jump = make('button', 'ly-slink', sales || report);
      jump.type = 'button';
      jump.title = sales ? '切换产品期间至 ' + sales : '切换至' + perName(report);
      jump.onclick = activate;
      tr.onclick = (ev) => { if (!ev.target.closest('a,button')) activate(); };
      periodCell.append(jump);
      if (sales) periodCell.append(make('small', null, report ? '主表 ' + report : '仅产品'));
    } else {
      periodCell.append(e.product_period || e.quarter || '—', make('small', null, '暂无同期报表'));
    }
    const compactPeriod = make('small', 'ly-ev-mobile', sales || report || e.product_period || e.quarter || '—');
    date.append(compactPeriod);
    const addProducts = (cell) => {
      // 获批、申报、临床、管线说的总是某个药：公告标题没写药名时写“见原文”，不写“公司层面”
      if (!e.product) return cell.append(['获批与申报', '临床', '管线'].includes(catOf(e.type)) ? '见原文' : '公司层面');
      e.product.split('、').forEach((name, i) => {
        if (i) cell.append('、');
        if (!products.has(name)) return cell.append(name);
        const button = make('button', 'ly-slink', name);
        button.type = 'button';
        button.title = '查看产品详情';
        button.onclick = () => {
          const target = sales || report;
          if (target && productRows().some((r) => r.product === name && r.period === target)) {
            pickProductPeriod(target, sales && report ? { p: name, q: report } : { p: name });
          } else selectProduct(name);
          document.getElementById('product')?.scrollIntoView({ block: 'start' });
        };
        cell.append(button);
      });
    };
    addProducts(productCell);
    if (e.product) addProducts(mobile);
    title.append(mobile, ref);
    const typeCell = td(catOf(e.type));
    if (catOf(e.type) !== e.type) typeCell.append(make('small', null, e.type));
    tr.append(date, periodCell, typeCell, productCell, title);
    return tr;
  };
  const render = () => {
    const term = eventKey(query.value);
    const rows = !term ? entries : entries.filter((e) => {
      const aliases = (e.product || '').split('、').map((name) => CO.event_aliases?.[name]);
      return eventKey([e.product, e.asset, e.aliases, ...aliases, e.title, e.title_en, e.type, catOf(e.type), e.date, e.quarter, e.product_period].join(' ')).includes(term);
    });
    card.querySelector('[data-ev-count]').textContent = '符合 ' + rows.length + ' 条';
    tb.replaceChildren();
    if (!rows.length) {
      const what = cat === '全部' && !head.only ? '获批与申报、临床、管线、并购与合作、融资事件' : '这一类事件';
      const tr = make('tr'), msg = make('td', 'ly-muted', !all.length ? '尚未收录可核实的事件。' : hidden && !older.checked && !term
        ? '近两年没有' + what + '，勾选“含两年以前”可查看更早的记录' + (cat === '全部' && !head.only ? '；公司事项和财报点上面的类型查看。' : '。')
        : '当前筛选没有匹配事件，可清除筛选查看全部记录。');
      msg.colSpan = 5;
      tr.append(msg);
      tb.append(tr);
      return;
    }
    const append = (start) => {
      const next = start + 60;
      tb.append(...rows.slice(start, next).map(row));
      if (next >= rows.length) return;
      const tr = make('tr'), td = make('td'), more = make('button', 'ly-btn', '加载更多（剩余 ' + (rows.length - next) + ' 条）');
      more.type = 'button';
      more.onclick = () => { tr.remove(); append(next); };
      td.colSpan = 5;
      td.append(more);
      tr.append(td);
      tb.append(tr);
    };
    append(0);
  };
  query.oninput = render;
  card.querySelector('[data-ev-clear]').onclick = () => {
    query.value = '';
    render();
    dash.setParams({ et: '全部', ep: null, eq: null, ey: null });
  };
  render();
});

// ---------- 现金流量 ----------
// 这几块的数据集只在独立网页里有（agent/core/funds.py）；没有时只显示“—”，不触发计算。
const hasRaw = (id) => dash.data(id).status === 'ok';
// 小公司的金额常常不到 10 亿：少于 10 亿时多留一位小数，免得都显示成 0.x
const fYs = fYi;
const yiOrDash = (m) => (m == null ? '—' : fYs(m / 100));
const tickFmt = (ticks) => (d3.max(ticks.map(Math.abs)) < 10 ? LOC.format(',.1f') : fInt);
// 一张原表、一套期间键。FY 是全年，H2 不能让同日的 Q4 或 FY 代替。
const filingKey = (r) => r.fy + r.fp;
const filingKind = (period) => period.slice(4, 5);
const filingName = (k) => /FY$/.test(k) ? `${k.slice(0, 4)}${FY}全年` : /9M$/.test(k) ? `${k.slice(0, 4)}${FY}前三季度` : perName(k);
const filingLabel = (period) => period.endsWith('FY') ? period.slice(0, 4) : period;
const filingNum = (value) => value == null ? '—' : value.toLocaleString('en-US', { maximumFractionDigits: 6 });
const filingYoY = (value, prior) => value == null || !(prior > 0) ? null : value / prior - 1;
const fiscalPrior = (period) => String(Number(period.slice(0, 4)) - 1) + period.slice(4);
const reportTarget = (p) => isYear(p) ? p + ({3:'Q1', 6:'H1', 9:'9M', 12:'FY'}[monthsOf(p)]) : p;
// 一家公司有多种披露频率。选期与指标按图独立保存，旧的 report/detail 链接仍可打开。
const sheetViews = {income:'statement',balance:'balance-statement',cashflow:'cashflow'};
function reportSelection(tab) {
  const state = dash.params(), legacy = state.report===tab;
  const selected = legacy && state.detail ? state.detail : state[tab+'At'];
  const parent = legacy && state.detail ? state.detailFor : state[tab+'For'];
  return {
    period: !parent || parent===selPer() ? selected : null,
    metric: (legacy && state.metric) || state[tab+'Item'],
    compare: state[tab+'Cmp'] || state.cmp || 'yoy'
  };
}
function chooseReport(tab, period, metric, more={}) {
  dash.setParams({view:sheetViews[tab] || 'filings', report:tab,
    [tab+'At']:period, [tab+'For']:period ? selPer() : null, [tab+'Item']:metric,
    detail:null,detailFor:null,metric:null, ...(!sheetViews[tab]?{breakdown:tab}:{}), ...more});
}
const sourceNumbers = value => value==null || value==='' ? null : Number(value);
const reportTerm = key => GLOSS?.terms[key] || {zh:key,en:''};
const finite = x=>Number.isFinite(x);
function reportPrevious(period, stock) {
  const y=Number(period.slice(0,4)), fp=period.slice(4);
  if (stock && fp==='FY') return y+'H1';
  if (stock && fp==='H1') return (y-1)+'FY';
  if (!/^[QH][1-4]$/.test(fp)) return null;
  return fp[1]==='1' ? (y-1)+(fp[0]==='Q'?'Q4':'H2') : y+fp[0]+(Number(fp[1])-1);
}
function statementData(tab) {
  const raw=CO.filings[tab], stock=tab==='balance';
  // 原始金额优先，保留小数位。补充浏览器独有科目时按期末及累计月数精确匹配。
  if (stock) {
    const detail = new Map((rowsOf('balance_sheet') || []).map(r=>[r.period_end,r]));
    return raw.map(r=>{
      const fine=detail.get(r.pe) || {};
      const entry={...r};
      for (const k of [...BS_TREE.flatMap(g=>g.kids||[]),'total_liabilities_equity','total_liabilities']) {
        if (entry[k]==null && fine[k]!=null) entry[k]=sourceNumbers(fine[k]);
      }
      const diff=(a,b)=>finite(a)&&finite(b) ? +(a-b).toFixed(6) : null;
      entry.noncurrent_assets=diff(r.total_assets,r.total_current_assets);
      entry.noncurrent_liabilities=diff(entry.total_liabilities,r.total_current_liabilities);
      return entry;
    });
  }
  const fine = new Map((rowsOf('income_statement')||[]).map(r=>[r.quarter+'|'+r.period_end,r]));
  const annual=rowsOf('income_annual')||[];
  const combined=raw.slice();
  for (const a of annual) {
    const fp=({3:'Q1',6:'H1',9:'9M',12:'FY'})[a.months], fy=String(a.year);
    if (!fp) continue;
    fine.set(fy+fp+'|'+a.period_end,a);
    if (raw.some(r=>r.fy===fy && r.fp===fp)) continue;
    // 仅纳入看板已有、可以逐季追溯的累计数，股数及 EPS 不能相加。
    const parts=Array.from({length:Number(a.months)/3},(_,i)=>raw.find(r=>r.fy===fy && r.fp==='Q'+(i+1)));
    if (parts.some(r=>!r) || parts.at(-1).pe!==a.period_end) continue;
    const row={fy,fp,pe:a.period_end,m:Number(a.months),basis:'derived',sources:parts.map(r=>r.src)};
    for (const k of ['revenue','cost_of_sales','gross_profit','rnd','sga','acquired_iprd','operating_income','pretax_income','income_tax','after_tax_items','net_income','net_income_parent']) {
      row[k]=parts.every(r=>finite(r[k])) ? +d3.sum(parts,r=>r[k]).toFixed(6) : null;
    }
    row.eps_diluted=sourceNumbers(a.eps_diluted);
    row.shares_diluted=a.diluted_shares_k==null ? null : Number(a.diluted_shares_k)/1000;
    combined.push(row);
  }
  return combined.map(r=>{
    const extra=fine.get(filingKey(r)+'|'+r.pe)||{};
    const entry={...r,originalScope:extra.original_scope};
    for (const k of ['impairment_restructuring','other_opex','other_net','ng_gross_margin','ng_operating_income','ng_net_income','ng_eps_diluted']) {
      entry[k]=sourceNumbers(extra[k]);
    }
    if (entry.other_net==null && finite(r.pretax_income) && finite(r.operating_income)) {
      entry.other_net=+(r.pretax_income-r.operating_income).toFixed(6);
    }
    return entry;
  });
}
function statementMetrics(tab,rows) {
  const list=[];
  function group(name, keys) {
    keys.forEach(k=>{
      if (!rows.some(r=>finite(r[k]))) return;
      const label = reportTerm(TERM[k]||k);
      list.push({id:k,name:label.zh,en:label.en,group:name,unit:k.includes('eps')?CUR:k==='shares_diluted'?'百万股':null,
        color:color(list.length),value:r=>r[k]});
    });
  }
  if (tab==='income') {
    group('收入与利润',['revenue','gross_profit','operating_income','pretax_income','net_income','net_income_parent','eps_diluted','shares_diluted']);
    group('成本与费用',['cost_of_sales','rnd','sga','acquired_iprd','impairment_restructuring','other_opex','other_net','income_tax','after_tax_items']);
    group('非 GAAP',['ng_gross_margin','ng_operating_income','ng_net_income','ng_eps_diluted']);
    // 营收分组和产品不在这里列：分别在「公司营收」和「产品」板块（docs/page-design.md C 第 6 条）
  } else {
    group('资产总览',['total_assets','total_current_assets','noncurrent_assets']);
    group('流动资产',['cash_and_sti','cash','short_term_investments','receivables','inventories','other_current_assets']);
    if (!CO.asset_detail) group('非流动资产',BS_TREE[1].kids);
    else {
      // 同一聚合键可能含多个分项，按来源标签继续区分，不能用大类合计填补缺期。
      const details=r=>CO.asset_detail[r.pe];
      const tags=new Map(rows.flatMap(r=>(details(r)?.items||[]).map(i=>[assetKey(i),i])));
      for (const [tag,item] of tags) {
        list.push({id:'asset-'+tag,name:item.zh,en:item.en,group:'非流动资产',color:color(list.length),
          value:r=>details(r)?.items.find(i=>assetKey(i)===tag)?.value, asset:true});
      }
      if(rows.some(r=>details(r)?.remainder>0)) list.push({id:'residual',name:'非流动资产余额（合计减已列项）',group:'非流动资产',
        en:termEn('other_noncurrent_assets'),color:color(7),value:r=>details(r)?.remainder,asset:true});
    }
    group('负债与权益',['total_liabilities','total_current_liabilities','noncurrent_liabilities','total_debt',
      'short_term_debt','accounts_payable','sales_rebates','long_term_debt','temporary_equity','total_equity','equity_parent','total_liabilities_equity']);
    const lines=r=>CO.asset_detail?.[r.pe]?.liabilities?.lines||{};
    for(const k of new Set(rows.flatMap(r=>Object.keys(lines(r))))) {
      if(k==='trade_other_payables') continue;
      const label=reportTerm(k);
      list.push({id:'claim-'+k,name:label.zh,en:label.en,group:'负债分项',color:color(list.length),
        value:r=>lines(r)[k]});
    }
    // 统一报表未给负债子目时，浏览器中的占位余额与整个分组合计相同，避免重复显示。
    if(!CO.id) group('其他负债',['other_current_liabilities','other_noncurrent_liabilities']);
  }
  return list;
}

function goToSection(id) {
  // 先让受期间切换影响的图表完成重绘，再定位新高度。
  setTimeout(() => {
    const target = document.getElementById(id);
    if (!target) return;
    target.tabIndex = -1;
    target.focus({preventScroll:true});
    target.scrollIntoView({block:'start'});
  }, 0);
}

// 金额图共用零基线、负值、缺数与键盘操作。values 的单位是百万，除非是每股或股数。
function periodBars(host, rows, series, current, unit, scale, choose) {
  host.replaceChildren();
  const amounts = rows.flatMap(r => series.map(s => r[s.id]).filter(Number.isFinite));
  if (!amounts.length) {
    host.append(make('p', 'ly-card-note', '这些期间尚无该项金额。'));
    return;
  }
  const W = Math.max(260, host.clientWidth || 500), H = 224, bottom = H - 28, top = 18;
  const lo = Math.min(0, ...amounts) / scale, hi = Math.max(0, ...amounts) / scale;
  const y = d3.scaleLinear([lo, hi || (lo ? 0 : 1)], [bottom, top]).nice(4);
  const ticks = y.ticks(4), fmt = d3.format(',.6~g');
  const svg = svgIn(host, W, H);
  const left = Math.ceil(textWidth(svg, ticks.map(fmt), 'ly-tick')) + 10;
  const x = d3.scaleBand(rows.map(r => r.period), [left, W - 5]);
  const slot = x.step(), mid = r => x(r.period) + slot / 2;
  const bw = Math.min(48, slot * 0.72 / series.length);
  const band = svg.append('g');
  band.selectAll('rect').data(rows.filter(r => r.period === current)).join('rect')
    .attr('x', r => x(r.period)).attr('width', slot).attr('y', top-6).attr('height',bottom-top+6)
    .attr('fill', color(0)).attr('opacity',0.09).attr('rx',3);
  const grid = svg.append('g').attr('class','ly-tick');
  for (const tick of ticks) {
    grid.append('line').attr('x1',left).attr('x2',W-5).attr('y1',y(tick)).attr('y2',y(tick))
      .style('stroke',tick ? 'var(--cds-chart-grid)' : 'var(--color-fg-muted)');
    grid.append('text').attr('x',left-7).attr('y',y(tick)).attr('dy','0.32em').attr('text-anchor','end').text(fmt(tick));
  }
  const selected = rows.findIndex(r => r.period === current), stride = Math.max(1,Math.ceil(54 / slot));
  const tip = makeTip(host);
  rows.forEach((r,i) => {
    const center = mid(r), active = current === r.period;
    const label = r.label || filingLabel(r.period);
    const values = series.filter(s => Number.isFinite(r[s.id]));
    const display = s => r.exact || ((scale === 100 ? fYi : filingNum)(r[s.id] / scale) + ' ' + unit);
    if ((i - Math.max(0,selected)) % stride === 0) {
      const tx = Math.max(left + 12,Math.min(W-28,center));
      grid.append('text').attr('x',tx).attr('y',H-8).attr('text-anchor','middle')
        .style('fill',active ? 'var(--color-fg)' : null).text(label);
    }
    series.forEach((s,j) => {
      if (!Number.isFinite(r[s.id])) return;
      const v = r[s.id]/scale;
      svg.append('rect').attr('x',center + (j-series.length/2)*bw + bw*0.04)
        .attr('width',bw*0.92).attr('y',y(Math.max(0,v))-(v===0 ? 1 : 0))
        .attr('height',Math.max(1.5, Math.abs(y(v)-y(0)))).attr('rx',Math.min(2,bw/4))
        .attr('fill',s.color).attr('opacity',active ? 1 : 0.65);
    });
    if (!values.length) {
      grid.append('text').attr('x',center).attr('y',y(0)-5).attr('text-anchor','middle').text('—');
    }
    if (!values.length) return;
    const describe = (px,py) => showTip(tip,host,px,py,t => {
      tipHead(t, label + (r.pe ? ' · ' + r.pe : ''));
      if (!values.length) t.append(make('div','ly-tip-sub','未列金额'));
      for (const s of values) tipLine(t,s.color,s.name,display(s));
      if (r.delta!=null) tipLine(t,null,r.comparison,fSPct(r.delta));
      if (r.cfo_yoy != null && series[0].id==='cfo') tipLine(t,null,'经营现金流同比',fSPct(r.cfo_yoy));
    });
    svg.append('rect').attr('class','ly-period-hit').attr('x',x(r.period)).attr('width',slot)
      .attr('y',0).attr('height',bottom+4).attr('fill','transparent').attr('role','button').attr('tabindex',0)
      .attr('data-period',r.period).attr('data-amount',r[series[0].id] ?? null).attr('aria-pressed',active)
      .attr('aria-label',label + ' ' + (values.map(s=>s.name + ' ' + display(s)).join('，') || '未列金额'))
      .on('pointerenter pointermove',e=>describe(...d3.pointer(e,host)))
      .on('pointerleave blur',()=>{tip.hidden=true;}).on('focus',()=>describe(center,top))
      .on('click',()=>choose(r.period)).on('keydown',e=>{
        if (e.key==='Enter'||e.key===' ') { e.preventDefault(); choose(r.period); }
      });
  });
}

const cfGroups = [
  {name:'经营与自由现金流', keys:[['cfo',0],['fcf',2]]},
  {name:CO.id==='azn'?'开支、分红与信托购股':'开支与股东回报', keys:[['capex',1],['dividends_paid',3],['buybacks',6]]},
  {name:'股权与债务融资', keys:[['equity_in',5],['debt_in',4]]}
];
const cfTerm = k => ({equity_in:'equity_raised', debt_in:'debt_raised',
  buybacks:CO.id==='azn'?'ebt_purchases':'buybacks'}[k] || k);
dash.draw('buyLabel', el=>{
  if(CO.id!=='azn') return;
  const term=reportTerm(cfTerm('buybacks'));
  el.replaceChildren(withEn(make('span',null,term.zh),term.en));
});
function cashView() {
  const p = selPer(), raw = CO.filings?.cashflow || [], calc = rowsOf('cf') || [];
  const target = reportTarget(p);
  const pageRow = calc.find(r=>r.period===p);
  // 年度视图保留年初至今的可核对累计金额。仅在缺少该跨度时，标出最近一期实际披露。
  const cumulative = isYear(p) && pageRow && pageRow.cfo != null && monthsOf(p)<12 && !raw.some(r=>filingKey(r)===target);
  const end = pageRow?.period_end || CO.filings?.income.find(r=>filingKey(r)===target)?.pe ||
    CO.filings?.income.filter(r=>r.fy===p && r.m===3).map(r=>r.pe).sort().pop();
  const prior = raw.filter(r=>end && r.pe<=end).sort((a,b)=>b.pe.localeCompare(a.pe)||a.m-b.m)[0];
  // 全页一个期间：现金流量不再单独选期间，取页头期间对应的申报，没有就取期末更早的最近一期
  const selected = raw.find(r=>filingKey(r)===target) || prior;
  const annual = r => ({...r, period:r.period + (r.months===12 ? 'FY' : 'YTD'),
    label:r.period+(r.months===12 ? '' : '*'), pe:r.period_end});
  let current, rows;
  if (cumulative || !raw.length) {
    rows = calc.filter(r=>r.kind===(isYear(p)?'y':'q')).map(r=>isYear(p)?annual(r):r);
    current = isYear(p) && pageRow ? annual(pageRow).period : p;
  } else {
    current = selected ? filingKey(selected) : target;
    const kind = filingKind(current);
    const by = new Map(calc.map(r=>[r.kind==='y'?r.period+'FY':r.period,r]));
    const rawBy = new Map(raw.map(r=>[filingKey(r),r]));
    rows = raw.filter(r=>r.fp[0]===kind).map(r=>{
      const period = filingKey(r), extra = by.get(period);
      const before = rawBy.get(fiscalPrior(period));
      const inc = CO.filings.income.find(s=>filingKey(s)===period && s.pe===r.pe);
      const other = extra && extra.period_end===r.pe && (kind!=='F'||extra.months===12) ? extra : {};
      return {...other,...r,period, cfo_yoy:filingYoY(r.cfo,before?.cfo), capex_yoy:filingYoY(r.capex,before?.capex),
        fcf_margin:r.fcf!=null && inc?.revenue ? r.fcf/inc.revenue : null};
    }).sort((a,b)=>a.period.localeCompare(b.period));
  }
  const active = rows.find(r=>r.period===current);
  const groups = cfGroups.map(g=>({...g, keys:g.keys.filter(([k])=>rows.some(r=>r[k]!=null))})).filter(g=>g.keys.length);
  const group = groups.find(g=>g.keys.some(([k])=>k===param('cfmetric'))) || groups[0];
  return {rows,current,active,groups,group,cumulative,target};
}
// 原表期间（2026Q3、2026H1、2026FY、2026 9M、年初至今）→ 切换整页期间
function pickFiling(k) {
  const y = k.slice(0, 4), fp = k.slice(4);
  pickPer(pageFor(['FY', '9M', 'YTD'].includes(fp) ? y : k));
}
const pickCash = pickFiling;

dash.draw('cfperiod', el=>{
  if (!hasRaw('cash_flow')) return;
  const {current,active,cumulative,target} = cashView();
  el.dataset.period = current;
  el.replaceChildren(make('span','ly-card-note', !active ? '所选期间尚无现金流量表' :
    (cumulative ? perName(selPer()) : current) + ' · ' + (active.pe || active.period_end) +
    (!cumulative && current!==target ? ' · ' + fallbackText(filingName(current)) : '')));
  if (CO.filings?.cashflow?.length) sheetDownload(el,'cashflow');
});
dash.draw('cfdetails',el=>{
  const raw=CO.filings?.cashflow;
  if(!raw?.length) return;
  const restore=sheetFocus(el), opened=!!el.querySelector('details[open]');
  const {active,current,cumulative,group}=cashView();
  el.replaceChildren();
  const selected=raw.find(r=>filingKey(r)===current);
  const controls=sheetPicker(el,raw,selected,false,pickCash,false);
  if (cumulative) controls.querySelector('select').options[0].textContent=perName(selPer())+' · 累计';
  if (!active) return;
  const parts=cumulative ? raw.filter(r=>r.fy===current.slice(0,4) && r.fp[0]==='Q' && r.pe<=active.pe) : [selected];
  const sources=parts.map(r=>r?.src);
  if(CO.id==='azn') {
    el.append(make('p','ly-card-note','阿斯利康自 2024 年 6 月 10 日合并员工福利信托后，将信托购股列入融资现金流。CSV 的 buybacks 在此指信托购股，不能按普通股回购解读。'));
    sources.push('https://www.sec.gov/Archives/edgar/data/901832/000110465926019130/R37.htm');
  }
  if(CO.id==='sny' && /^202[45]/.test(current) && active.capex==null) {
    el.append(make('p','ly-card-note','2024–2025 年的合并经营现金流包含 Opella，固定资产购置支出按持续经营披露。两者范围不同，未据此计算自由现金流。'));
    sources.push('https://www.sec.gov/Archives/edgar/data/1121404/000162828026008403/sny-20251231.htm',
      'https://www.sec.gov/Archives/edgar/data/1121404/000162828026008403/R84.htm');
  }
  if(CO.id==='mlys' && current==='2026Q3' && active.capex==null) {
    el.append(make('p','ly-card-note','前三季度投资现金流没有单列设备购置。许可协议首付款不计作固定资产支出。'));
    sources.push('https://www.sec.gov/Archives/edgar/data/1933414/000193341426000144/mlys-20260930.htm');
  }
  if(CO.id==='cgem' && ['2025Q2','2025Q3'].includes(current) && active.capex==null) {
    el.append(make('p','ly-card-note','半年报未单列购置支付额，前三季度累计数无法可靠地分配到第二、三季度。'));
  }
  const finance=group?.keys.some(([k])=>k==='equity_in'||k==='debt_in');
  const note=finance?'融资额按资金模块的 SEC 申报口径单列。':cumulative?'年初至今累计，按本年同跨度的连续季度合计。':
    selected?.basis==='derived'?'当期现金流按同一财年累计数相减。':'自由现金流为经营现金流减资本开支。';
  showSources(el,cumulative ? perName(selPer()) : current,sources,note,opened);
  restore();
});
// 当期现金去向：经营现金流 → 减资本开支 = 自由现金流 → 减分红、回购 = 扣除股东回报后。每一步就是现金流量表这一期的数（cashView），不另算；
// 同期的股权融资、借款所得（美股，资金层按申报认出的）写在下面一行，不并进桥里（还款、收购等没有单列，并进去会以为算全了）
dash.draw('cfbridge', (el) => {
  el.replaceChildren();
  if (!hasRaw('cash_flow')) return;
  const view = cashView(), a = view.active;
  if (!a || a.cfo == null) { el.append(make('p', 'ly-card-note', '所选期间尚无现金流量表')); return; }
  const p = view.current.replace(/(YTD|FY)$/, ''), multi = p[4] === 'H' && !CO.half;
  const mark = (k, v) => markEl('span', multi ? 'cash_flow' : 'cf', k, whereOf(multi ? { quarter: p } : { period: p }), fYs(v / 100));
  const n = (k) => (a[k] == null || a[k] === '' ? null : Number(a[k]));
  const cfo = n('cfo'), capex = n('capex'), fcf = n('fcf');
  const steps = [{ k: 'cfo', v: cfo, from: 0, to: cfo, ci: 0, yoy: a.cfo_yoy }];
  if (capex != null && fcf != null) {
    steps.push({ k: 'capex', v: -capex, from: cfo, to: cfo - capex, ci: 1, yoy: a.capex_yoy });
    steps.push({ k: 'fcf', v: fcf, from: 0, to: fcf, ci: 2, total: true, sub: a.fcf_margin != null ? `占营收 ${flowShare(a.fcf_margin)}` : null });
    let run = fcf, paid = false;
    [['dividends_paid', 3], ['buybacks', 6]].forEach(([k, ci]) => {
      const v = n(k);
      if (!v) return;
      steps.push({ k, v: -v, from: run, to: run - v, ci });
      run -= v;
      paid = true;
    });
    if (paid) steps.push({ k: 'after_returns', v: run, from: 0, to: run, total: true, ci: null, calc: true });
  }
  const pts = steps.flatMap((s) => [s.from, s.to]).concat(0);
  const lo = Math.min(...pts), hi = Math.max(...pts), span = hi - lo || 1;
  const pct = (v) => `${((v - lo) / span) * 100}%`;
  steps.forEach((s) => {
    const term = s.k === 'after_returns' ? 'after_returns' : cfTerm(s.k);
    const row = make('div', 'ly-cfstep' + (s.total ? ' is-total' : ''));
    const name = withEn(make('span', 'ly-cfstep-name', GLOSS?.terms[term]?.zh || term), enOf('terms', term));
    const track = make('span', 'ly-cfstep-track'), bar = make('i'), zero = make('b');
    bar.style.left = pct(Math.min(s.from, s.to));
    bar.style.width = `max(2px, ${(Math.abs(s.to - s.from) / span) * 100}%)`;
    bar.style.background = s.ci == null ? 'var(--color-fg-muted)' : color(s.ci);
    zero.style.left = pct(0);
    track.append(zero, bar);
    const val = make('span', 'ly-cfstep-val');
    // 扣除股东回报后 = 自由现金流 − 分红 − 回购，是页面算的，不带出处链接
    // 负号和全页一样用 '-'（fYs 的写法），不用 '−'
    val.append(s.calc ? document.createTextNode(fYs(s.v / 100)) : (s.v < 0 ? '-' : ''), s.calc ? '' : mark(s.k, Math.abs(s.v)));
    const sub = s.sub || (s.yoy != null ? `同比 ${fSPct(s.yoy)}` : null);
    if (sub) val.append(make('small', null, sub));
    row.append(name, track, val);
    el.append(row);
  });
  const eq = n('equity_in'), debt = n('debt_in');
  if (raisedUnknown()) el.append(make('p', 'ly-card-note', '同期有融资流入没认出科目，金额不全，见「现金与资金」的提示'));
  else if (eq || debt) el.append(make('p', 'ly-card-note', `同期外部融资流入：${[eq ? `股权融资 ${fYs(eq / 100)}` : '', debt ? `借款所得 ${fYs(debt / 100)}` : ''].filter(Boolean).join(' · ')} 亿${CUR}（没有并进上面的桥：还款、收购等没有单列）`));
  if (capex == null || fcf == null) el.append(make('p', 'ly-card-note', '这一期资本开支没有单列，不算自由现金流。'));
  el.append(make('p', 'ly-card-note', `单位：亿${CUR}${view.cumulative ? ' · 年初至今累计' : ''}`));
});
const raisedUnknown = () => { const f = typeof fund === 'function' ? fund() : null; return !!(f && f.flags && /没认出/.test(f.flags)); };
dash.draw('cflegend', (el) => {
  if (!hasRaw('cash_flow')) return;
  const {groups,group,current,active} = cashView();
  el.replaceChildren();
  if (!group) return;
  if (groups.length>1) {
    const switches = make('div','ly-seg');
    groups.forEach(g=>{
      const button = make('button',null,g.name);
      button.type = 'button';
      button.setAttribute('aria-pressed', String(g===group));
      button.onclick = ()=>dash.setParams({cfmetric:g.keys[0][0]});
      switches.append(button);
    });
    el.append(switches);
  }
  el.append(make('span','ly-card-note','亿'+CUR));
  group.keys.forEach(([k,ci])=>{
    const it = make('span','ly-leg'), sw = make('span','ly-sw'), term = cfTerm(k);
    sw.style.background = color(ci);
    it.append(sw, withEn(make('span',null,GLOSS?.terms[term]?.zh || k),enOf('terms',term)));
    if (active?.[k]!=null) it.append(make('span','ly-num',fYi(active[k]/100)));
    el.append(it);
  });
  if (current.endsWith('YTD')) el.append(make('span','ly-card-note','* 年初至今'));
});
dash.draw('cfchart', (el) => {
  if (!hasRaw('cash_flow') || !guard(el,['cf'],'chart')) return;
  const {rows,group,current} = cashView();
  const series = (group?.keys || []).map(([k,ci])=>({id:k,color:color(ci),name:GLOSS?.terms[cfTerm(k)]?.zh||k}));
  periodBars(el, rows, series, current, '亿'+CUR, 100, pickCash);
});

// ---------- 现金与资金 ----------
const FUND_TIER = { 紧: 'var(--color-bad)', 留意: 'var(--cds-chart-categorical-4)', 宽: 'var(--color-ok)', 自给: 'var(--cds-chart-muted)' };
const fund = () => (hasRaw('funding') ? (rowsOf('funding') || [])[0] || null : null);
const fNum1 = LOC.format(',.1f');
const monthsTxt = (m) => (m == null ? '—' : m > 120 ? '120+' : fInt(m));
const link = (href, text) => {
  const a = make('a', null, text);
  a.href = href;
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
  return a;
};
const fundEff = (f) => {
  // 跑道终点：近四季（没有就近一季）；公司指引更长时取指引（“申报后至少 12 个月”这类会计下限不算，kind = 12m）
  const base = f.runway_4q_end || f.runway_q_end;
  let end = base, how = f.runway_4q_end ? (f.half ? '按近两个半年平均' : '按近四季平均') : (f.half ? '按近半年' : '按近一季');
  if (f.guide_end && f.guide_kind !== '12m' && (!end || f.guide_end > end)) { end = f.guide_end; how = '按公司指引'; }
  return { end, how };
};
dash.draw('fdasof', (el) => {
  const f = fund();
  el.replaceChildren(document.createTextNode(f ? `报表截至 ${f.asof} · ${f.source_kind || ''} · 资金层 ${f.funding_asof}` +
    (selPer() !== latestQ() ? ' · 按最新一期计算，不随页头期间变' : '') : '—'));
});
dash.draw('fdrules', (el) => {
  const f = fund();
  if (!f || f.tier_tight == null) return el.replaceChildren();
  el.replaceChildren(document.createTextNode(`分级按从今天起还能撑多久：紧 不到 ${f.tier_tight} 个月或有“持续经营存疑”的原话，留意 ${f.tier_tight}–${f.tier_watch} 个月，宽 ${f.tier_watch} 个月以上，自给 = 经营现金流为正。`));
});
dash.draw('fdnum', (el) => {
  const f = fund(), k = el.dataset.k;
  if (!f) return el.replaceChildren(document.createTextNode('—'));
  let t = '—';
  if (k === 'liquidity' || k === 'net_cash') t = yiOrDash(f[k]);
  // 近四季经营现金流为正时没有“消耗”，不写 0
  else if (k === 'burn_4q') t = f.burn_4q == null ? '—' : f.burn_4q > 0 ? fNum1(f.burn_4q) : '无';
  else if (k === 'runway') t = f.self_funded ? '自给' : monthsTxt(fundEff(f).end ? days(f.funding_asof, fundEff(f).end) / 30.4375 : null);
  else if (k === 'dilution_1y') t = f.dilution_1y == null ? '—' : `${f.dilution_1y > 0 ? '+' : ''}${fNum1(f.dilution_1y)}%`;
  else if (k === 'lev') t = fundLev(f) == null ? '—' : fRatio(fundLev(f));
  // 可用资金少于有息负债时这张卡叫“净负债”，写正数（fdlabel）
  if (k === 'net_cash' && f.net_cash != null && f.net_cash < 0) t = yiOrDash(-f.net_cash);
  // 这一期有息负债没单列（诺华半年报）：净现金写“—”，副行说明原因，不整张卡藏掉
  hideEmpty(el, t === '—' && !(k === 'net_cash' && f.debt_note));
  const unit = el.parentElement && el.parentElement.querySelector('.ly-kpi-unit');
  if (unit && !unit.dataset.draw) unit.hidden = t === '—';     // “—”后面不带单位
  el.replaceChildren(markEl('span', 'funding', k, whereOf({ id: f.id }), t));
});
const days = (a, b) => Math.round((new Date(`${b}T00:00:00`) - new Date(`${a}T00:00:00`)) / 864e5);
// 净负债 ÷ 近四季经营现金流（年）：有净负债、经营现金流为正时才有（funds.has_net_debt）
const fundLev = (f) => (f && f.net_cash != null && f.net_cash < 0 && f.cfo_4q > 0 ? -f.net_cash / f.cfo_4q : null);
dash.draw('fdlabel', (el) => {
  const f = fund(), debt = f && f.net_cash != null && f.net_cash < 0, term = debt ? 'net_debt' : 'net_cash';
  el.replaceChildren(withEn(make('span', null, GLOSS?.terms[term]?.zh || (debt ? '净负债' : '净现金')), enOf('terms', term)));
});
dash.draw('fdunit', (el) => {
  const f = fund();
  if (el.dataset.k === 'burn_4q') return el.replaceChildren(document.createTextNode(f && f.burn_4q > 0 ? `百万${CUR} / 月` : ''));
  el.replaceChildren(document.createTextNode(f && !f.self_funded ? '个月' : ''));
});
dash.draw('fdsub', (el) => {
  const f = fund(), k = el.dataset.k;
  if (!f) return el.replaceChildren(document.createTextNode('—'));
  let t = '';
  if (k === 'liquidity') {
    const bits = [`现金 ${yiOrDash(f.cash)}`];
    if (f.sti) bits.push(`短期投资 ${yiOrDash(f.sti)}`);
    if (f.lti) bits.push(`长期投资 ${yiOrDash(f.lti)}`);
    if (f.post_amount) bits.push(`报表日后到账 ${yiOrDash(f.post_amount)}`);
    t = bits.join(' + ');
  } else if (k === 'burn_4q') t = f.burn_4q != null && f.burn_4q <= 0 ? `${f.half ? '近两个半年' : '近四季'}经营现金流为正；近${f.half ? '半年' : '一季'}${f.burn_q > 0 ? '每月消耗 ' + fNum1(f.burn_q) + ' 百万' + CUR : '也为正'}`
    : `${f.half ? '近两个半年' : '近四季'}平均；近${f.half ? '半年' : '一季'} ${f.burn_q == null ? '—' : f.burn_q > 0 ? fNum1(f.burn_q) : '0'}`;
  else if (k === 'runway') {
    const e = fundEff(f);
    // 跑道封顶 120 个月：终点也封顶，不写几百年后的日期
    const long = e.end && days(f.funding_asof, e.end) / 30.4375 > 120;
    t = f.self_funded ? '经营现金流为正，不按跑道算' : long ? `10 年以上 · ${e.how}` : e.end ? `到 ${e.end.slice(0, 7)} · ${e.how}` : '';
  } else if (k === 'risk') t = f.risk_why || '';
  else if (k === 'net_cash') t = `可用资金 − 有息负债 ${f.debt == null ? '—' : fYi(f.debt / 100)}${f.debt_note ? '（' + f.debt_note + '）' : ''}`;
  else if (k === 'lev') t = f.cfo_4q > 0 ? `${f.half ? '近两个半年' : '近四季'}经营现金流 ${yiOrDash(f.cfo_4q)} 亿` : '';
  // 有融资流入没认出时，和现金流量卡一样写“—”，不写 0
  // 金额是 0 写“0”，不写“0.00 亿”；取不到写“—”，不带单位
  else if (k === 'dilution_1y') { const amt = (m) => (m == null ? '—' : Number(m) === 0 ? '0' : `${yiOrDash(m)} 亿`); t = f.equity_in_4q == null ? '' : `近四季股权融资 ${raisedUnknown() ? '—' : amt(f.equity_in_4q)} · 借款 ${amt(f.debt_in_4q)}`; }
  el.replaceChildren(document.createTextNode(t || '—'));
});
dash.draw('fdtier', (el) => {
  const f = fund();
  if (!f || !f.risk) return el.replaceChildren(document.createTextNode('—'));
  const p = make('span', 'ly-pill ly-fundtier'), sw = make('span', 'ly-sw');
  sw.style.background = FUND_TIER[f.risk] || 'var(--cds-chart-muted)';
  p.append(sw, document.createTextNode(f.risk));
  el.replaceChildren(p);
});
const fundSeries = () => (rowsOf('funding_series') || []).filter((r) => r.liq != null).map((r) => ({
  d: new Date(`${r.end}T00:00:00`), v: Number(r.liq) / 100, period: r.period, end: r.end,
  debt: r.debt == null || r.debt === '' ? null : Number(r.debt) / 100, cfo: r.cfo == null ? null : Number(r.cfo),
})).map((r) => ({ ...r, net: r.debt == null ? null : r.v - r.debt }));
dash.draw('fdlegend', (el) => {
  const f = fund();
  if (!f || !hasRaw('funding_series')) return el.replaceChildren();
  const ser = fundSeries(), items = [];
  const leg = (bg, txt, line) => {
    const it = make('span', 'ly-leg'), sw = make('span', line ? 'ly-sw ly-sw-line' : 'ly-sw');
    sw.style.background = bg;
    it.append(sw, document.createTextNode(txt));
    items.push(it);
  };
  leg(color(0), `${f.half ? '半年' : '季'}末可用资金`);
  if (ser.filter((r) => r.net != null).length >= 2) leg('var(--cds-chart-categorical-4)', '净现金（可用资金 − 有息负债，低于 0 即净负债）', true);
  el.replaceChildren(...items, make('span', 'ly-card-note', `亿${CUR}`));
});
// 期末可用资金（柱）和净现金（线）。横轴到最新一期为止，不往后推：能撑多久看上面的跑道条
dash.draw('fdchart', (el) => {
  const f = fund();
  el.replaceChildren();
  if (!f || !hasRaw('funding_series')) return;
  const ser = fundSeries();
  if (!ser.length) return;
  const last = ser[ser.length - 1], start = f.liquidity != null ? f.liquidity / 100 : last.v;
  const net = ser.filter((r) => r.net != null), showNet = net.length >= 2;
  const W = Math.max(320, el.clientWidth || 600), H = 220, bottom = H - 24, topY = 12;
  const svg = svgIn(el, W, H);
  const vals = ser.map((s) => s.v).concat([start, 0], showNet ? net.map((r) => r.net) : []);
  const y = d3.scaleLinear([d3.min(vals), d3.max(vals) || 1], [bottom, topY]).nice(5);
  const ticks = y.ticks(5), tf = tickFmt(ticks);
  const leftW = Math.ceil(textWidth(svg, ticks.map((t) => tf(t)), 'ly-tick')) + 12;
  const x = d3.scaleTime([d3.timeMonth.offset(ser[0].d, -2), d3.timeMonth.offset(last.d, 2)], [leftW, W - 10]);
  const g = svg.append('g');
  g.append('g').selectAll('line').data(ticks).join('line').attr('x1', leftW).attr('x2', W - 10).attr('y1', (t) => y(t)).attr('y2', (t) => y(t))
    .style('stroke', (t) => (t === 0 ? 'var(--color-fg-muted)' : 'var(--cds-chart-grid)'));
  g.append('g').attr('class', 'ly-tick').selectAll('text').data(ticks).join('text').attr('x', leftW - 8).attr('y', (t) => y(t)).attr('dy', '0.32em').attr('text-anchor', 'end').text((t) => tf(t));
  const bw = Math.max(6, Math.min(30, ((W - leftW) / Math.max(8, ser.length)) * 0.55));
  g.append('g').style('fill', color(0)).selectAll('rect').data(ser).join('rect').attr('x', (s) => x(s.d) - bw / 2).attr('width', bw)
    .attr('y', (s) => y(Math.max(0, s.v))).attr('height', (s) => Math.max(1, Math.abs(y(s.v) - y(0)))).attr('rx', 2)
    .attr('fill-opacity', (s, i) => (i === ser.length - 1 ? 1 : 0.6));
  if (f.post_amount) g.append('rect').attr('x', x(last.d) - bw / 2).attr('width', bw).attr('y', y(start)).attr('height', Math.max(1, y(last.v) - y(start))).style('fill', color(0)).attr('fill-opacity', 0.3).attr('rx', 2);
  if (showNet) {
    const c4 = 'var(--cds-chart-categorical-4)';
    g.append('path').attr('d', d3.line().x((r) => x(r.d)).y((r) => y(r.net))(net)).style('fill', 'none').style('stroke', c4).attr('stroke-width', 2).attr('stroke-linejoin', 'round');
    g.append('g').selectAll('circle').data(net).join('circle').attr('cx', (r) => x(r.d)).attr('cy', (r) => y(r.net)).attr('r', 2.5).style('fill', c4);
  }
  const yrs = d3.timeYear.range(d3.timeYear.ceil(x.domain()[0]), x.domain()[1]);
  g.append('g').attr('class', 'ly-tick').selectAll('text').data(yrs).join('text').attr('x', (d) => x(d)).attr('y', H - 6).attr('text-anchor', 'middle').text((d) => d.getFullYear());
  const tip = makeTip(el);
  g.append('g').selectAll('rect').data(ser).join('rect').attr('x', (s) => x(s.d) - Math.max(bw, 14) / 2).attr('width', Math.max(bw, 14)).attr('y', 0).attr('height', bottom).attr('fill', 'transparent')
    .on('pointerenter pointermove', (event, s) => {
      const [px, py] = d3.pointer(event, el);
      showTip(tip, el, px, py, (t) => {
        tipHead(t, `${s.period}（${s.end}）`);
        tipLine(t, color(0), zhEn('可用资金', enOf('terms', 'liquidity')), `${fYs(s.v)} 亿`);
        if (s.debt != null) tipLine(t, null, zhEn('有息负债', enOf('terms', 'total_debt')), `${fYs(s.debt)} 亿`);
        if (s.net != null) tipLine(t, 'var(--cds-chart-categorical-4)', s.net < 0 ? zhEn('净负债', enOf('terms', 'net_debt')) : zhEn('净现金', enOf('terms', 'net_cash')), `${fYs(Math.abs(s.net))} 亿`);
        if (s.cfo != null) tipLine(t, null, zhEn('经营现金流（资金口径）', enOf('terms', 'cfo')), `${fYs(s.cfo / 100)} 亿`);
        if (s === last && f.post_amount) tipLine(t, null, zhEn('报表日后到账', enOf('terms', 'post_period_proceeds')), `${fYs(f.post_amount / 100)} 亿`);
      });
    });
  svg.on('pointerleave', () => { tip.hidden = true; });
});
// 跑道条：报表日起的时间轴。底色是分级门槛（从今天算，紧 / 留意 / 宽），实心条到跑道终点，另标今天和公司指引
dash.draw('fdrunway', (el) => {
  const f = fund();
  el.replaceChildren();
  if (!f || f.self_funded) return;
  const e = fundEff(f), D = (t) => new Date(`${t}T00:00:00`), addM = (d, m) => new Date(d.getTime() + m * 30.4375 * 864e5);
  const t0 = D(f.asof), today = D(f.funding_asof), cap = addM(today, 120);
  const endD = e.end ? D(e.end) : null, guide = f.guide_end && f.guide_kind !== '12m' ? D(f.guide_end) : null;
  const tight = f.tier_tight || 12, watch = f.tier_watch || 24;
  const right = new Date(Math.min(cap, Math.max(addM(today, watch + 6), endD || 0, guide || 0)));
  const W = Math.max(320, el.clientWidth || 600), H = 76, y0 = 30, th = 12;
  const svg = svgIn(el, W, H);
  const x = d3.scaleTime([t0, right], [8, W - 12]).clamp(true);
  const g = svg.append('g');
  [[today, addM(today, tight), 'var(--color-bad)'], [addM(today, tight), addM(today, watch), 'var(--cds-chart-categorical-4)'], [addM(today, watch), right, 'var(--color-ok)']]
    .forEach(([a, b, c]) => { if (b > a) g.append('rect').attr('x', x(a)).attr('width', Math.max(0, x(b) - x(a))).attr('y', y0).attr('height', th).style('fill', c).attr('fill-opacity', 0.18); });
  g.append('rect').attr('x', x(t0)).attr('width', Math.max(0, x(today) - x(t0))).attr('y', y0).attr('height', th).style('fill', 'var(--cds-chart-grid)');
  if (endD) {
    const col = FUND_TIER[f.risk] || 'var(--color-fg-muted)';
    g.append('rect').attr('x', x(t0)).attr('width', Math.max(2, x(endD) - x(t0))).attr('y', y0 + 3).attr('height', th - 6).attr('rx', 2).style('fill', col);
    const over = endD > right;
    g.append('circle').attr('cx', x(endD)).attr('cy', y0 + th / 2).attr('r', 5).style('fill', col);
    g.append('text').attr('class', 'ly-tick').attr('x', x(endD)).attr('y', y0 - 6).attr('text-anchor', x(endD) > W - 60 ? 'end' : 'middle')
      .text(over ? '10 年以上 →' : `跑道终点 ${e.end.slice(0, 7)}`);
  }
  // 标签分上下两排，同一排里离得太近的不写（终点在上排；今天、报表日、公司指引按位置让开）
  const used = { up: endD ? [x(Math.min(endD, right))] : [], down: [] };
  const free = (row, px) => used[row].every((u) => Math.abs(u - px) > 96);
  const tick = (d, label, col) => {
    const px = x(d), row = free('up', px) ? 'up' : free('down', px) ? 'down' : null;
    g.append('line').attr('x1', px).attr('x2', px).attr('y1', y0 - 2).attr('y2', y0 + th + 2).style('stroke', col).attr('stroke-width', 2);
    if (!row) return;
    used[row].push(px);
    g.append('text').attr('class', 'ly-tick').attr('x', px).attr('y', row === 'down' ? y0 + th + 14 : y0 - 6).attr('text-anchor', px < 40 ? 'start' : px > W - 60 ? 'end' : 'middle').text(label);
  };
  tick(today, '今天', 'var(--color-fg)');
  if (guide && guide <= right) tick(guide, `公司指引 ${f.guide_label || f.guide_end.slice(0, 7)}`, 'var(--cds-chart-categorical-4)');
  if (free('down', x(t0) + 40)) g.append('text').attr('class', 'ly-tick').attr('x', x(t0)).attr('y', y0 + th + 14).attr('text-anchor', 'start').text(`报表日 ${f.asof.slice(0, 7)}`);
  const yrs = d3.timeYear.range(d3.timeYear.ceil(t0), right);
  g.append('g').attr('class', 'ly-tick').selectAll('text').data(yrs).join('text').attr('x', (d) => x(d)).attr('y', H - 4).attr('text-anchor', 'middle').text((d) => d.getFullYear());
});
dash.draw('fdtext', (el) => {
  const f = fund();
  if (!f) return el.replaceChildren();
  const out = [];
  const para = (cls, ...kids) => {
    const p = make('p', cls);
    p.append(...kids);
    out.push(p);
  };
  if (f.doubt_text) para('ly-fundwarn', make('b', null, '持续经营存疑 '), make('span', 'ly-en', enOf('terms', 'going_concern')), '：', make('q', null, f.doubt_text), ' ', link(f.doubt_url, f.doubt_form || '原文'));
  else if (f.doubt_past_form) para(null, `更早一份 ${f.doubt_past_form} 写过“持续经营存疑”，最新一份没有再写。`, link(f.doubt_past_url, '原文'));
  if (f.guide_text) para(null, make('b', null, `公司指引${f.guide_label ? ' · ' + f.guide_label : ''}`), ' ', make('span', 'ly-en', enOf('terms', 'company_guidance')), '：', make('q', null, f.guide_text), ' ', link(f.guide_url, f.guide_form || '原文'));
  if (f.post_text) para(null, make('b', null, `报表日后到账 ${yiOrDash(f.post_amount)} 亿${CUR}${f.post_gross ? '（毛额）' : ''}，已计入可用资金`), '：', make('q', null, f.post_text), ' ', link(f.post_url, f.post_form || '原文'));
  if (f.flags) {
    const ul = make('ul', 'ly-fundflags');
    f.flags.split(' | ').forEach((x) => ul.append(make('li', null, x)));
    out.push(ul);
  }
  el.replaceChildren(...out);
});

// ---------- 股价与估值 ----------
const CCY_ZH = { USD: '美元', CNY: '元', HKD: '港元', EUR: '欧元', GBP: '英镑', CHF: '瑞士法郎', DKK: '丹麦克朗', JPY: '日元' };
dash.draw('mkasof', (el) => {
  const f = fund();
  el.replaceChildren(document.createTextNode(f && f.price_date ? `行情 ${f.price_date} · ${f.quote_source || ''}` +
    (selPer() !== latestQ() ? ' · 最新行情，不随页头期间变' : '') : '—'));
});
dash.draw('mknum', (el) => {
  const f = fund(), k = el.dataset.k;
  hideEmpty(el, !f || f[k] == null);
  if (!f || f[k] == null) return el.replaceChildren(document.createTextNode('—'));
  // 市值按报表币种（和企业价值同一币种）；行情币种的原数写在副行
  const v = Number(k === 'mcap' && f.mcap_rc != null ? f.mcap_rc : f[k]);
  const t = k === 'mcap' || k === 'ev' ? fYs(v / 100) : k === 'ev_to_rev' ? fRatio(v) : k === 'cash_to_mcap' ? `${fInt(v)}%` : k === 'chg_1y' ? `${v > 0 ? '+' : ''}${fNum1(v)}%` : fRatio(v);
  const s = markEl('span', 'funding', k, whereOf({ id: f.id }), t);
  if (k === 'chg_1y') s.className = v >= 0 ? 'ly-up' : 'ly-down';
  el.replaceChildren(s);
});
dash.draw('mkunit', (el) => {
  const f = fund(), k = el.dataset.k;
  const c = f ? CCY_ZH[f.mcap_ccy] || f.mcap_ccy || '' : '';
  el.replaceChildren(document.createTextNode(!f ? '' : k === 'mcap' ? `亿${f.mcap_rc != null ? CUR : c}` : c));
});
dash.draw('mksub', (el) => {
  const f = fund();
  if (!f || f.mcap_rc == null || !f.fx_rate) return el.replaceChildren();
  const c = CCY_ZH[f.mcap_ccy] || f.mcap_ccy || '';
  const rate = f.fx_rate >= 1 ? `1 ${c} = ${LOC.format(',.2f')(f.fx_rate)} ${CUR}` : `1 ${CUR} = ${LOC.format(',.2f')(1 / f.fx_rate)} ${c}`;
  el.replaceChildren(document.createTextNode(`行情 ${fYs(f.mcap / 100)} 亿${c} · ${rate}（欧洲央行${f.fx_date ? ' ' + f.fx_date : ''}）`));
});
dash.draw('pxchart', (el) => {
  el.replaceChildren();
  const rows = !hasRaw('price_weekly') ? [] : (rowsOf('price_weekly') || []).map((r) => ({ d: new Date(`${r.date}T00:00:00`), v: Number(r.close), date: r.date })).filter((r) => Number.isFinite(r.v));
  // 行情没取到日线时整块不出现，不留空框（2026-12-16 晚腾讯日线接口整批出错）
  el.hidden = rows.length < 4;
  if (el.hidden) return;
  const f = fund(), c = f ? CCY_ZH[f.mcap_ccy] || '' : '';
  const W = Math.max(320, el.clientWidth || 600), H = 200, bottom = H - 22, topY = 10;
  const svg = svgIn(el, W, H);
  const y = d3.scaleLinear(d3.extent(rows, (r) => r.v), [bottom, topY]).nice(4);
  const ticks = y.ticks(4), pf = d3.max(ticks) >= 10 ? fInt : fRatio;
  const leftW = Math.ceil(textWidth(svg, ticks.map((t) => pf(t)), 'ly-tick')) + 12;
  const x = d3.scaleTime(d3.extent(rows, (r) => r.d), [leftW, W - 10]);
  const g = svg.append('g');
  g.append('g').selectAll('line').data(ticks).join('line').attr('x1', leftW).attr('x2', W - 10).attr('y1', (t) => y(t)).attr('y2', (t) => y(t)).style('stroke', 'var(--cds-chart-grid)');
  g.append('g').attr('class', 'ly-tick').selectAll('text').data(ticks).join('text').attr('x', leftW - 8).attr('y', (t) => y(t)).attr('dy', '0.32em').attr('text-anchor', 'end').text((t) => pf(t));
  g.append('path').attr('d', d3.line().x((r) => x(r.d)).y((r) => y(r.v))(rows)).style('fill', 'none').style('stroke', color(0)).attr('stroke-width', 2).attr('stroke-linejoin', 'round');
  g.append('g').attr('class', 'ly-tick').selectAll('text').data(x.ticks(6)).join('text').attr('x', (d) => x(d)).attr('y', H - 5).attr('text-anchor', 'middle').text(d3.timeFormat('%Y-%m'));
  const tip = makeTip(el), dot = g.append('circle').attr('r', 4).style('fill', color(0)).attr('visibility', 'hidden');
  const cross = g.append('line').attr('y1', topY).attr('y2', bottom).style('stroke', 'var(--color-fg-muted)').attr('visibility', 'hidden');
  const bis = d3.bisector((r) => r.d).center;
  g.append('rect').attr('x', leftW).attr('width', W - 10 - leftW).attr('y', 0).attr('height', bottom).attr('fill', 'transparent')
    .on('pointermove', (event) => {
      const [px, py] = d3.pointer(event, el), r = rows[bis(rows, x.invert(d3.pointer(event)[0]))];
      cross.attr('x1', x(r.d)).attr('x2', x(r.d)).attr('visibility', 'visible');
      dot.attr('cx', x(r.d)).attr('cy', y(r.v)).attr('visibility', 'visible');
      showTip(tip, el, px, py, (t) => {
        tipHead(t, `${r.date} 那一周收盘`);
        tipLine(t, color(0), zhEn('股价', enOf('terms', 'share_price')), `${fRatio(r.v)} ${c}`);
      });
    });
  svg.on('pointerleave', () => { tip.hidden = true; cross.attr('visibility', 'hidden'); dot.attr('visibility', 'hidden'); });
});

// 财报明细保留独立原生期间。例如 Q3 不能充当半年，也不能从年报均摊产品销售额。
function filingSource(text) {
  const note = make('p', 'ly-card-note');
  note.append('来源 · ');
  const parts = text.split(/(https?:\/\/[^\s；（]+|\d{10}-\d\d-\d{6})/g);
  parts.forEach((s) => {
    let url = null;
    if (/^https?:\/\/(?:www\.(?:sec\.gov|astrazeneca\.com|novartis\.com|novonordisk\.com|sanofi\.com|gsk\.com)|(?:www\d*\.)?hkexnews\.hk|static\.cninfo\.com\.cn)\//i.test(s)) url = s;
    if (CO.cik && /^\d{10}-\d\d-\d{6}$/.test(s)) {
      url = 'https://www.sec.gov/Archives/edgar/data/' + CO.cik + '/' + s.replace(/-/g, '') + '/' + s + '-index.html';
    }
    if (url) {
      const a = make('a', null, s.startsWith('http') ? s.split('/').pop() : s);
      a.href = url;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      note.append(a);
    } else note.append(s);
  });
  return note;
}

// 图形浏览器。选择原始科目后直接换图，同一份数据不再另绘一张数字表。
function sheetButton(parent,label,attr,value,active,pick) {
  const b=make('button',null,label);
  b.type='button';
  b.dataset[attr]=value;
  b.setAttribute('aria-pressed',String(active));
  b.onclick=pick;
  parent.append(b);
  return b;
}
function sheetDownload(el,tab) {
  const link=make('a','ly-btn','下载 CSV');
  link.href=CO.id?'data/'+tab+'.csv':'../../data/lly/'+tab+'.csv';
  link.download=tab+'.csv';
  link.setAttribute('aria-label','下载'+reportTerm({income:'income_statement',balance:'balance_sheet',cashflow:'cash_flow_statement'}[tab]).zh);
  el.append(link);
}
dash.draw('statementDownload',el=>{
  el.replaceChildren();
  if (CO.filings) sheetDownload(el,el.dataset.sheet);
});
function showSources(el,period,sources,note,opened=false) {
  const info=make('details','ly-source');
  info.open=opened;
  info.append(make('summary',null,period+' · 来源与口径'));
  if (note) info.append(make('p','ly-card-note',note));
  for(const src of new Set(sources.filter(Boolean))) info.append(filingSource(src));
  el.append(info);
}
// 原表跟页头期间走（docs/page-design.md B）：不再有报告期下拉和频率按钮；显示的不是页头期间时写明
// note=false：卡片自己的期间标签已经写了这句（现金流量），这里不再重复
function sheetPicker(host,rows,current,stock,onPick,note=true) {
  const controls=make('div','ly-report-tools');
  const target=reportTarget(selPer());
  if (note && current && filingKey(current)!==target && !(stock && current.pe===bsAsOf(selPer())))
    controls.append(make('span','ly-card-note',fallbackText(filingName(filingKey(current)))));
  host.append(controls);
  return controls;
}
function sheetFocus(host) {
  const el=document.activeElement;
  if (!host.contains(el) || !el.matches(':focus-visible')) return ()=>{};
  const attr=['metric','report','period','frequency','comparison'].find(k=>el.dataset[k]);
  return ()=>{
    const next=attr ? Array.from(host.querySelectorAll('[data-'+attr+']')).find(b=>b.dataset[attr]===el.dataset[attr])
      : host.querySelector(el.matches('.ly-report-metric')?'.ly-report-metric':'.ly-report-period');
    next?.focus({preventScroll:true});
  };
}
function breakdownMetrics(tab,rows) {
  const groups=d3.group(rows,r=>r.member);
  return Array.from(groups,([member,history],i)=>{
    const r=history[history.length-1];
    const name=r.zh||r.en||member;
    return {id:member,name,en:r.zh&&r.en!==name?r.en:'',group:AREA_ZH[r.group]||r.group||'收入拆分',
      color:tab==='product'&&r.group?areaColor(r.group):color(i),
      history:new Map(history.map(item=>[filingKey(item),item])),value:x=>x.v};
  });
}
// fixed：利润表、资产负债表；否则是公司披露的收入拆分原表，only 限定这张卡里给哪些拆分维度
// （分部、地区在「收入构成」，产品在「产品热力图」，docs/page-design.md）
function plotStatement(el,fixed,only=['segment','geography']) {
  if(!CO.filings) return;
  const restore=sheetFocus(el);
  const open=!!el.querySelector('details.ly-source[open]');
  el.replaceChildren();
  let tab=fixed;
  if(!fixed) {
    // 没有真产品的公司，产品轴上是业务线、收入类型：表名叫“分收入项目”
    const axes={product:CO.real_products===false?'revenue_items':'product_revenue',segment:'segment',geography:'geography'};
    const tabs=Object.keys(axes).filter(k=>only.includes(k)&&CO.filings.segments.some(r=>r.axis===k&&finite(r.v)));
    if(!tabs.length) return;
    tab=[param('report'),param('breakdown')].find(k=>tabs.includes(k))||tabs[0];
    if (tabs.length>1) {
      const group=make('div','ly-chips');
      tabs.forEach(k=>sheetButton(group,reportTerm(axes[k]).zh,'report',k,k===tab,()=>{
        if(k!==tab) chooseReport(k,null,null);
      }));
      el.append(group);
    }
  }
  const stock=tab==='balance', prefs=reportSelection(tab), p=selPer();
  const target=reportTarget(p), key=filingKey;
  const end=CO.filings.income.find(r=>key(r)===target)?.pe ||
    (rowsOf('income_annual')||[]).find(r=>String(r.year)===p && Number(r.months)===monthsOf(p))?.period_end;
  const data=fixed?statementData(tab):CO.filings.segments.filter(r=>r.axis===tab && finite(r.v) && r.currency===CO.currency);
  const all=fixed?statementMetrics(tab,data):breakdownMetrics(tab,data);
  if(!all.length) {
    el.append(make('p','ly-card-note','暂无可核对的同币种数据。'));
    return;
  }
  const requested=target;
  // 默认和快捷科目不复述核心指标（营收、研发、净利润）；资产负债科目的走势在上面的结构图里，这里不设快捷按钮
  const preferred=tab==='income'?['cost_of_sales','sga','operating_income','income_tax']:[];
  const byId=new Map(all.map(m=>[m.id,m]));
  // 收入拆分原表不设快捷按钮：分部、地区、产品的走势已经在收入趋势和产品热力图
  const shortcuts=fixed?preferred.map(k=>byId.get(k)).filter(Boolean):[];
  // 资产负债科目是下钻：没选科目时只列科目，不画图（docs/page-design.md C 第 7 条）
  const metric=byId.get(prefs.metric)||(stock||!fixed?null:shortcuts[0]||all[0]);
  const rows=fixed||!metric?data:[...metric.history.values()];
  const metricId=metric?.id||null;
  const ordered=rows.slice().sort((a,b)=>b.pe.localeCompare(a.pe)||b.m-a.m);
  const by=new Map(rows.map(r=>[key(r),r]));
  const selected=by.get(requested)||(stock&&rows.find(r=>r.pe===end))||
    ordered.find(r=>end && r.pe<=end)||ordered[0];
  const period=key(selected), kind=filingKind(period);
  const pickAt=pickFiling;
  const controls=sheetPicker(el,rows,selected,stock,pickAt);
  const compare=make('div','ly-seg'), allowPrev=stock||kind==='H'||kind==='Q';
  const qoq=allowPrev && prefs.compare==='qoq';
  for (const [k,name] of [['yoy','同比'],['qoq','环比']]) {
    const b=sheetButton(compare,name,'comparison',k,k===(qoq?'qoq':'yoy'),()=>chooseReport(tab,period,metricId,{[tab+'Cmp']:k}));
    b.disabled=k==='qoq'&&!allowPrev;
  }
  if (metric) controls.append(compare);
  const menu=make('div','ly-report-menu'), quick=make('div','ly-chips');
  const chooseMetric=m=>{
    if(m.id===metricId) return;
    const match=fixed ? rows.filter(r=>finite(m.value(r))) : [...m.history.values()];
    const valid=match.find(r=>key(r)===period) ||
      match.slice().sort((a,b)=>b.pe.localeCompare(a.pe)).find(r=>r.fp[0]===kind&&r.pe<=selected.pe) ||
      match.slice().sort((a,b)=>b.pe.localeCompare(a.pe))[0];
    chooseReport(tab,valid?key(valid):period,m.id);
  };
  for(const m of shortcuts) {
    const b=sheetButton(quick,m.name,'metric',m.id,metric===m,()=>chooseMetric(m));
    b.title=zhEn(m.name,m.en);
  }
  menu.append(quick);
  if (all.length>shortcuts.length) {
    const pick=make('select','dash-select ly-report-metric');
    pick.setAttribute('aria-label','全部科目');
    const first=new Option(shortcuts.length?'更多科目':'选择科目','');
    first.disabled=true; pick.add(first);
    for(const [title,metrics] of d3.group(all,m=>m.group)){
      const group=make('optgroup');
      group.label=title;
      for(const m of metrics) group.append(new Option(m.name,m.id));
      pick.append(group);
    }
    pick.value=metric && !shortcuts.includes(metric)?metric.id:'';
    pick.onchange=()=>chooseMetric(byId.get(pick.value));
    menu.append(pick);
  }
  el.append(menu);
  if (!metric) return;
  const value=r=>r?metric.value(r):null;
  const change=r=>{
    const before=by.get(qoq?reportPrevious(key(r),stock):fiscalPrior(key(r)));
    if (tab==='income' && before && r.originalScope!==before.originalScope &&
        !['net_income','net_income_parent'].includes(metric.id)) return null;
    if (!before || !finite(value(r)) || !finite(value(before)) || !(value(before)>0) ||
        metric.partial?.(r) || metric.partial?.(before)) return null;
    return value(r)/value(before)-1;
  };
  const cmpName=qoq?'环比':'同比', diff=change(selected);
  const unit=metric.unit||'亿'+CUR, scale=metric.unit?1:100;
  const stat=make('div','ly-report-stat');
  stat.setAttribute('aria-live','polite');
  const sw=make('span','ly-sw');sw.style.background=metric.color;
  stat.append(sw,withEn(make('span','ly-kpi-label',metric.name),metric.en));
  const amount=value(selected);
  if (finite(amount)) {
    stat.append(make('span','ly-kpi-num',metric.unit?filingNum(amount):fYs(amount/scale)),make('span','ly-kpi-unit',unit));
    const changeLabel=make('span','ly-card-note',cmpName+' ');
    changeLabel.append(make('span',!diff?'':diff>0?'ly-up':'ly-down',diff==null?'—':fSPct(diff)));
    stat.append(changeLabel);
    let base=stock?selected.total_assets:selected.revenue;
    if(!fixed) {
      const native=CO.filings.income.find(r=>key(r)===period && r.pe===selected.pe);
      const ref=tab==='product' && (rowsOf('product_revenue')||[]).find(r=>r.quarter===filingLabel(period) && !r.placeholder && r.revenue>0);
      base=ref?.revenue??native?.revenue;
    }
    if(!metric.unit && base>0 && !['revenue','total_assets'].includes(metric.id)) {
      stat.append(make('span','ly-card-note',(stock?'占总资产 ':'占营收 ')+(stock?fPct(amount/base):flowShare(amount/base))));
    }
    if(metric.product){
      const go=make('button','ly-slink','产品详情 ↓');
      go.type='button';
      go.onclick=()=>{
        pickProductPeriod(['FY','9M'].includes(selected.fp)?selected.fy:period,{p:metric.product});
        goToSection('product');
      };
      stat.append(go);
    }
  } else {
    stat.append(make('span','ly-card-note',period+' 未列金额'));
    const candidates=ordered.filter(r=>finite(value(r)));
    const near=candidates.find(r=>r.fp[0]===kind && r.pe<=selected.pe) ||
      candidates.find(r=>r.pe<=selected.pe) || candidates[0];
    if(near) {
      const jump=make('button','ly-btn','查看 '+key(near)+' 金额');
      jump.type='button';
      jump.onclick=()=>pickAt(key(near));
      stat.append(jump);
    }
  }
  el.append(stat);
  if(tab==='income' && rows.some(r=>r.originalScope) && (selected.originalScope || /^2023H/.test(period) || period==='2022FY')) {
    el.append(make('p','ly-card-note','2022 年半年数据含终止经营业务，下半年按原年报减上半年。全年及后续报告按重述口径列示。跨口径只比较合并净利润及归母净利润。'));
  }
  if(tab==='income' && selected.revenue==null) {
    const reason=CO.id==='prax' && period==='2026Q3' ? '未单列合并营收。季报披露该期没有产品销售收入，合作协议也未确认收入。' :
      CO.id==='smmt' && period==='2025FY' ? '年报利润表从营业费用列起，未单列合并营收。' : '';
    if(reason) el.append(make('p','ly-card-note',reason));
  }
  const points=ordered.filter(r=>stock||r.fp[0]===kind).reverse().map(r=>({
    period:key(r),pe:r.pe,amount:value(r),delta:change(r),comparison:cmpName,
    exact:finite(value(r)) ? filingNum(value(r))+' '+(metric.unit||'百万'+CUR) : null
  }));
  const plot=make('div','ly-chart');
  plot.dataset.series=metric.id;
  el.append(plot);
  periodBars(plot,points,[{id:'amount',name:metric.name,color:metric.color}],period,unit,scale,pickAt);
  const sources=selected.sources?.slice() || [selected.src];
  const notes=[];
  if (period!==target && !(stock&&selected.pe===end)) notes.push('本图与页头 '+perName(p)+' 的期间不同。');
  if (selected.sources) notes.push('累计金额按同财年连续季度核对。每股收益和股数不按季度加总。');
  if (selected.basis==='derived'&&!selected.sources) notes.push('该期间包含推算值。');
  if (metric.id.startsWith('claim-') || ['short_term_debt','accounts_payable','long_term_debt'].includes(metric.id)) {
    const report=CO.asset_detail?.[selected.pe]?.liabilities;
    if(report) {
      sources.push(report.url);
      notes.push('原文合并财务状况表。债务含借款和租赁负债，分项可单独查看。贸易及其他应付款按合并口径列示。');
    } else if (CO.id && finite(amount)) notes.push('按相同期末、币种和负债合计核对原表分项。');
  }
  if (metric.asset) {
    const info=CO.asset_detail[selected.pe];
    if(info?.url) sources.push(info.url);
    if(metric.id==='residual') notes.push('从非流动资产合计中扣除已列分项。');
  }
  if (metric.split) {
    const detail=CO.filings.segments.filter(r=>r.axis==='product' && key(r)===period &&
      (!metric.product||(CO.product_names?.[r.member]||r.member)===metric.product));
    sources.push(...detail.map(r=>r.src));
    if(metric.partial?.(selected)) notes.push('只合计单列的产品期间。');
  }
  const formula={other_opex:'按毛利扣除已列营业费用和营业利润计算。',other_net:'按税前利润减营业利润计算。',
    noncurrent_assets:'总资产减流动资产。',noncurrent_liabilities:'总负债减流动负债。'};
  if(formula[metric.id])notes.push(formula[metric.id]);
  showSources(el,period,sources,notes.join(' '),open);
  restore();
}
dash.draw('stmt',el=>plotStatement(el,'income'));
dash.draw('bsstmt',el=>plotStatement(el,'balance'));
// 没有真产品的公司：分产品那张原表其实是业务线、收入类型，放在收入构成里，和分部、地区原表在一起
dash.draw('filings',el=>plotStatement(el,null,CO.real_products===false?['segment','geography','product']:['segment','geography']));
dash.draw('pfilings',el=>plotStatement(el,null,['product']));
document.querySelectorAll('details.ly-breakdown').forEach(d=>d.addEventListener('toggle',()=>{
  if(d.open) d.querySelectorAll('[data-draw]').forEach(x=>dash.draw(x.dataset.draw));
}));
