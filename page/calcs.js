// 公司财务看板：页面上所有派生数字的计算。每个计算只读附带的数据文件（或另一个计算），读者可以在“数据来源”里看到公式。
// 礼来是标准页面；其他公司用同一份计算，数据由统一格式换算成同样的 7 个文件（agent/core/pagedata.py），没披露的项目留空。
// 期间（period）有两种：季度（kind q，如 2026Q3）和年度（kind y，如 2025；当年未满四个季度时为年初至今）。财年不按自然年的公司用财年编号。

dash.calc('kpi', {
  title: '核心指标',
  description: '由利润表算出的营收（亿美元）、同比增速、毛利率、研发费用率、营业利润率、净利润和每股收益；带 _pp 的是比率与去年同期相比变化的百分点。营业利润率超过 ±1000% 时营收太小、比率没有可比性，不给数（op_margin_nm 为真，页面写“不适用”）。季度与去年同季比较；年度用礼来公布的全年或年初至今数字，与上年相同月数比较。',
  inputs: ['income_statement', 'income_annual'],
  fn: (income_statement, income_annual) => {
    const num = (v) => (v === '' || v == null ? null : Number(v));
    const pick = (r) => (r ? { revenue: num(r.revenue), gross: num(r.gross_margin), rnd: num(r.rnd), op: num(r.operating_income), pt: num(r.pretax_income), ni: num(r.net_income), eps: num(r.eps_diluted), epsNg: num(r.ng_eps_diluted), iprd: num(r.acquired_iprd) } : null);
    const r8 = (x) => (x == null || !Number.isFinite(x) ? null : Math.round(x * 1e8) / 1e8);   // 比率不先取到 0.01%：取两次位会和首页、横向比较差 0.1（恒瑞 2026Q3 同比 20.551% 曾显示 20.5%）
    const yi = (m) => (m == null ? null : m / 100);   // 亿，不先取整：页面显示时按统一规则取位一次（先取整再取位会和报表差一位）
    const ratio = (a, b) => (a == null || !b ? null : a / b);
    const growth = (a, b) => (a == null || b == null || b <= 0 ? null : r8(a / b - 1));
    const diff = (a, b) => (a == null || b == null ? null : Math.round((a - b) * 1000) / 10);
    // 营业利润率超过 ±1000%（营业利润或亏损是营收的 10 倍以上）不给数，标 op_margin_nm：营收太小，比率没有可比性
    const OP_MARGIN_CAP = 10;
    const opRatio = (r) => { const v = ratio(r.op, r.revenue); return v != null && Math.abs(v) > OP_MARGIN_CAP ? null : v; };
    // 税前利润率：利润表没有经营利润一行的公司（多数港股）用它代替营业利润率，同样的上限
    const ptRatio = (r) => { const v = ratio(r.pt, r.revenue); return v != null && Math.abs(v) > OP_MARGIN_CAP ? null : v; };
    // 研发费用率同样封顶（Beam 营收 31 万美元时是 35866%）：标 rnd_ratio_nm，页面写“不适用”，研发投入金额照常显示
    const rdRatio = (r) => { const v = ratio(r.rnd, r.revenue); return v != null && Math.abs(v) > OP_MARGIN_CAP ? null : v; };
    const build = (period, kind, months, c, p) => {
      const gm = ratio(c.gross, c.revenue), rd = rdRatio(c), opm = opRatio(c), ptm = ptRatio(c);
      return {
        period, kind, months,
        revenue_yi: yi(c.revenue),
        revenue_yoy: p ? growth(c.revenue, p.revenue) : null,
        gross_margin: r8(gm),
        gross_margin_pp: p ? diff(gm, ratio(p.gross, p.revenue)) : null,
        rnd_yi: yi(c.rnd),
        rnd_yoy: p ? growth(c.rnd, p.rnd) : null,
        rnd_ratio: r8(rd),
        rnd_ratio_nm: rd == null && ratio(c.rnd, c.revenue) != null,
        rnd_ratio_pp: p ? diff(rd, rdRatio(p)) : null,
        op_margin: r8(opm),
        op_margin_nm: opm == null && ratio(c.op, c.revenue) != null,
        op_margin_pp: p ? diff(opm, opRatio(p)) : null,
        pretax_margin: r8(ptm),
        pretax_margin_nm: ptm == null && ratio(c.pt, c.revenue) != null,
        pretax_margin_pp: p ? diff(ptm, ptRatio(p)) : null,
        net_income_yi: yi(c.ni),
        net_income_yoy: p ? growth(c.ni, p.ni) : null,
        eps: c.eps,
        eps_yoy: p ? growth(c.eps, p.eps) : null,
        eps_ng: c.epsNg,
        acquired_iprd_yi: yi(c.iprd),
      };
    };
    const lastYear = (q) => Number(q.slice(0, 4)) - 1 + q.slice(4);
    const quarters = [...income_statement].sort((a, b) => (a.quarter < b.quarter ? -1 : 1));
    const qBy = new Map(quarters.map((r) => [r.quarter, r]));
    // 季度 3 个月；只有半年报的公司期间写成 2026H1，6 个月
    const out = quarters.map((r) => {
      const prior = qBy.get(lastYear(r.quarter));
      const comparable = prior?.original_scope === r.original_scope;
      const item = build(r.quarter, 'q', r.quarter[4] === 'H' ? 6 : 3, pick(r), comparable ? pick(prior) : null);
      // 合并净利润包含终止经营，重列前后可比。
      if (prior && !comparable) item.net_income_yoy = growth(num(r.net_income), num(prior.net_income));
      return item;
    });
    const aBy = new Map(income_annual.map((r) => [`${String(r.year)}|${Number(r.months)}`, r]));
    for (const y of [...new Set(income_annual.map((r) => String(r.year)))].sort()) {
      const months = Math.max(...income_annual.filter((r) => String(r.year) === y).map((r) => Number(r.months)));
      const cur = pick(aBy.get(`${y}|${months}`));
      if (cur) out.push(build(y, 'y', months, cur, pick(aBy.get(`${Number(y) - 1}|${months}`))));
    }
    return out;
  },
});

// 所有产品图共用期间与比较基数。原生全年、半年、季度分别存放，不把年度数据摊进单季。
dash.calc('product_metrics', {
  title: '产品与分组收入',
  description: '优先用原生全年数据。仅在没有全年记录且各期连续时按同一频率合计，年初至今与利润表月数一致。同比基数取上年同一期间，缺期不填零；占比用同一期间的总营收。',
  inputs: ['product_revenue', 'income_annual', 'income_statement'],
  fn: (product_revenue, income_annual, income_statement) => {
    const num = (v) => (v == null || v === '' ? null : Number(v));
    const amount = (v) => Math.round(v * 1000) / 1000;
    const ratio = (v, base) => (base > 0 ? Math.round(v / base * 10000) / 10000 : null);
    const rate = (v, base) => (v >= 0 && base > 0 ? ratio(v - base, base) : null);
    const lastYear = (p) => String(Number(p.slice(0, 4)) - 1) + p.slice(4);
    const previous = (p) => (p.endsWith('1') ? lastYear(p).slice(0, 5) + (p[4] === 'H' ? '2' : '4') : p.slice(0, 5) + (Number(p[5]) - 1));
    const raw = new Map();
    for (const r of product_revenue) {
      if (r.placeholder || num(r.total) == null) continue;
      const p = String(r.quarter);
      if (!raw.has(p)) raw.set(p, []);
      raw.get(p).push(r);
    }
    // kind：这一项是什么（revenue_items.KINDS）；余额（其他、差额）和多品牌合计不是单个产品，不进主要产品、不算同比。
    // scheme：同一套拆分的编号，同比、环比只在同一 scheme 里比；分组要每个都在同一套里，单列的项在两期都有的口径也要一样。
    const NOT_ITEM = new Set(['residual', 'brand_group']);
    const notItem = (r) => (r.kind ? NOT_ITEM.has(r.kind) : /^Other\b/i.test(r.product));
    const baseOf = (s) => String(s).replace(/r\d+$/, '');
    const comparable_ = (g, b) => {
      if (!b) return null;
      if (g.level === 'product' && [...g.kinds].some((k) => NOT_ITEM.has(k))) return null;
      if (g.level !== 'product' && [...g.kinds].every((k) => NOT_ITEM.has(k))) return null;
      const bases = new Set();
      for (const x of [g, b]) for (const set of x.schemes.values()) for (const sc of set) bases.add(baseOf(sc));
      if (bases.size > 1) return null;
      for (const [name, set] of g.schemes) {
        const other = b.schemes.get(name);
        if (other && [...set].sort().join() !== [...other].sort().join()) return null;
      }
      return b;
    };
    const periods = [...raw.keys()].sort();
    const parts = periods.filter((p) => p.length > 4);
    const native = parts.some((p) => p[4] === 'Q') ? 'Q' : 'H';
    const span = (ps) => ps.length * (ps[0].length === 4 ? 12 : ps[0][4] === 'Q' ? 3 : 6);
    const ytd = new Map();
    for (const r of income_annual) ytd.set(String(r.year), Math.max(ytd.get(String(r.year)) || 0, Number(r.months)));
    const windows = new Map(periods.map((p) => [p, [p]]));
    for (const y of new Set(parts.map((p) => p.slice(0, 4)))) {
      if (raw.has(y)) continue;
      // 一年同时有季度和半年记录时，至多选一套连续覆盖的期间。
      for (const fp of ['Q', 'H']) {
        const ps = parts.filter((p) => p.startsWith(y + fp));
        if (!ps.length || !ps.every((p, i) => p === y + fp + (i + 1))) continue;
        const months = span(ps);
        if (months === 12 || ytd.get(y) === months) {
          windows.set(y, ps);
          break;
        }
      }
    }

    // 主报表按半年、产品按季度披露的公司（阿斯利康）：分组层另用两个季度合成上、下半年，收入构成跟页头的半年走；
    // 产品层不合成（热力图、详情仍按季度）
    const halfBooks = (income_statement || []).some((r) => String(r.quarter)[4] === 'H');
    const fromQ = new Set();
    if (halfBooks && native === 'Q') {
      for (const y of new Set(parts.map((p) => p.slice(0, 4)))) for (const h of [1, 2]) {
        const key = `${y}H${h}`, ps = [1, 2].map((i) => `${y}Q${(h - 1) * 2 + i}`);
        if (!raw.has(key) && ps.every((p) => raw.has(p))) { windows.set(key, ps); fromQ.add(key); }
      }
    }

    // 主要产品按最近四季、两个半年或最近全年排名，只纳入最近一期仍有记录的产品。
    const recent = parts.length ? parts.filter((p) => p[4] === native).slice(native === 'Q' ? -4 : -2) : periods.slice(-1);
    const live = new Set((raw.get(recent[recent.length - 1]) || []).map((r) => r.product));
    const trailing = new Map();
    for (const p of recent) for (const r of raw.get(p)) {
      if (live.has(r.product) && !notItem(r)) trailing.set(r.product, (trailing.get(r.product) || 0) + Number(r.total));
    }
    const top = [...trailing].sort((a, b) => b[1] - a[1]).slice(0, 8).map(([p]) => p);
    const groups = (ps) => {
      if (!ps || !ps.every((p) => raw.has(p))) return new Map();
      const map = new Map();
      for (const p of ps) for (const r of raw.get(p)) {
        const rank = top.indexOf(r.product);
        const series = rank < 0 ? '其他产品' : r.product;
        for (const [level, name] of [['product', r.product], ['area', r.area], ['series', series]]) {
          const key = level + '|' + name;
          const g = map.get(key) || { level, area: r.area, name, rank: rank < 0 ? top.length : rank, total: 0, us: 0, intl: 0, split: true, coverage: new Set(),
            schemes: new Map(), kinds: new Set() };
          g.total += Number(r.total);
          g.coverage.add(p.slice(4));
          if (!g.schemes.has(r.product)) g.schemes.set(r.product, new Set());
          g.schemes.get(r.product).add(r.scheme || '');
          g.kinds.add(r.kind || '');
          if (num(r.us) == null || num(r.intl) == null) g.split = false;
          else { g.us += Number(r.us); g.intl += Number(r.intl); }
          map.set(key, g);
        }
      }
      return map;
    };
    const result = [];
    for (const [period, ps] of windows) {
      const annual = period.length === 4;
      const months = span(ps);
      const prior = annual && months === 12 ? windows.get(lastYear(period)) : ps.map(lastYear);
      // 上年只有年初至今时，不能用它与完整年度相比。
      const comparable = prior && span(prior) === months;
      const py = groups(comparable ? prior : null);
      const prev = groups(annual ? null : [previous(period)]);
      // 礼来原始产品表已逐期核对合计。其余公司仅用原生同期利润表作分母，缺少时留空。
      const denominators = ps.map((p) => {
        const rows = raw.get(p);
        return 'revenue' in rows[0] ? num(rows[0].revenue) : rows.reduce((a, r) => a + Number(r.total), 0);
      });
      const revenue = denominators.includes(null) ? null : amount(denominators.reduce((a, b) => a + b, 0));
      for (const [key, g] of groups(ps)) {
        if (fromQ.has(period) && g.level !== 'area') continue;
        const before = comparable_(g, py.get(key)), last = comparable_(g, prev.get(key));
        const partial = g.coverage.size !== ps.length;
        const base = before && !partial && before.coverage.size === prior.length ? amount(before.total) : null;
        const total = amount(g.total);
        const kind = annual ? 'y' : period[4] === native ? 'q' : 'h';
        const row = { period, kind, months, quarters: months / 3, total, revenue, partial,
          us: g.split ? amount(g.us) : null, intl: g.split ? amount(g.intl) : null, share: ratio(total, revenue),
          delta: base == null ? null : amount(total - base), yoy: rate(total, base), qoq: last ? rate(total, last.total) : null };
        // kind 是频率（q、h、y），收入项的类型另放在 item_kind：两者共用一个字段时，热力图、产品走势按频率都筛不到行
        if (g.level === 'product') Object.assign(row, { product: g.name, area: g.area, total_yi: total / 100, item_kind: [...g.kinds][0] || '' });
        else if (g.level === 'area') row.area = g.area;
        else Object.assign(row, { series: g.name, rank: g.rank });
        result.push(row);
      }
    }
    return result;
  },
});

dash.calc('area_p', {
  title: '治疗领域收入',
  description: '按公司披露的分组汇总产品收入。分组内有产品未拆分美国与国际收入时，该项留空。',
  inputs: ['product_metrics'],
  fn: (rows) => rows.filter((r) => r.product == null && r.area != null),
});

dash.calc('series_p', {
  title: '主要产品收入',
  description: '最近四个季度、两个半年或最近全年收入最高且最近一期仍单列的八项，其余汇总为其他产品。',
  inputs: ['product_metrics'],
  fn: (rows) => rows.filter((r) => r.series != null),
});

dash.calc('product_p', {
  title: '产品收入',
  description: '原生产品收入、全年或年初至今合计，占同期总营收比例及同比、环比增速。部分期间单列的产品仅合计已列收入。余额（其他、差额）和多品牌合计不是单个产品，不列在这里，仍计入分组合计。',
  inputs: ['product_metrics'],
  // 产品板块只放真产品：余额、多品牌合计、业务线、收入类型都不是单个产品（业务线和收入类型在公司营收板块按分组看）
  fn: (rows) => rows.filter((r) => r.product != null && !NOT_PRODUCT.has(r.item_kind)),
});
const NOT_PRODUCT = new Set(['residual', 'brand_group', 'line', 'revenue_type']);

// 倒算的余额、合计、“其他”不是产品，不当作“主要收入项”
const RESIDUAL = /^(Other|All other|Others)\b|^其他|^其它|\bless\b|减去|^营收减|^收入减|差额|余额|合计|^Total\b|\(total\)|residual|未细分|Remaining/i;
dash.calc('mix_p', {
  title: '收入结构',
  description: '礼来汇总 Mounjaro 与 Zepbound，其他公司取所选期间收入最高的单列产品。占比分母为同期总营收。',
  inputs: ['product_metrics', 'price_volume'],
  fn: (metrics, price_volume) => {
    const rows = metrics.filter((r) => r.product != null);
    const usRev = new Map();
    for (const r of price_volume) if (r.region === 'U.S.' && r.revenue != null && r.revenue !== '') usRev.set(r.quarter, Number(r.revenue));
    const tirz = ['Mounjaro', 'Zepbound'];
    const lilly = tirz.every((p) => rows.some((r) => r.product === p));
    const by = new Map();
    for (const r of rows) {
      if (!by.has(r.period)) by.set(r.period, []);
      by.get(r.period).push(r);
    }
    return [...by].map(([period, here]) => {
      const { kind, revenue } = here[0];
      const focus = lilly ? here.filter((r) => tirz.includes(r.product)) :
        here.filter((r) => !(r.item_kind ? NOT_PRODUCT.has(r.item_kind) : RESIDUAL.test(r.product))).sort((a, b) => b.total - a.total).slice(0, 1);
      const total = focus.length ? focus.reduce((v, r) => v + r.total, 0) : null;
      const us = here.every((r) => r.us != null) ? here.reduce((v, r) => v + r.us, 0) : usRev.get(period);
      const ratio = (v) => (v == null || !(revenue > 0) ? null : Math.round(v / revenue * 10000) / 10000);
      const yi = total == null ? null : total / 100, share = ratio(total);
      return { period, kind, us_share: ratio(us), tirz_yi: yi, tirz_share: share, focus_name: lilly ? '替尔泊肽' : focus.length ? focus[0].product : null, focus_yi: yi, focus_share: share };
    });
  },
});

dash.calc('prv_p', {
  title: '价格、汇率与销量拆分',
  description: '把季度拆分表和年度（年初至今）拆分表合在一起，按期间索引；数值照礼来公布的原样（小数，0.1 即 10%），礼来标为 NM 的留空。',
  inputs: ['price_volume', 'price_volume_annual'],
  fn: (price_volume, price_volume_annual) => {
    const n = (v) => (v === '' || v == null ? null : Number(v));
    const row = (period, kind, r) => ({ period, kind, region: r.region, revenue: Number(r.revenue), price: n(r.price), rate: n(r.rate), volume: n(r.volume), total_change: n(r.total_change) });
    return [...price_volume.map((r) => row(String(r.quarter), 'q', r)), ...price_volume_annual.map((r) => ({ ...row(String(r.year), 'y', r), months: n(r.months) }))];
  },
});

dash.calc('region_p', {
  title: '地区收入',
  description: '各地区每个季度和年度的收入（百万美元）、占总收入的比例，以及公司公布的收入同比增速（礼来）；公司没有公布增速时，yoy 是与去年同期同一地区收入相比算出的增速（年度只在月数相同时比较）。',
  inputs: ['prv_p'],
  fn: (prv_p) => {
    const total = new Map(prv_p.filter((r) => /total/i.test(r.region)).map((r) => [r.period, r.revenue]));
    const months = new Map(prv_p.filter((r) => r.kind === 'y').map((r) => [r.period, r.months]));
    const rev = new Map(prv_p.map((r) => [`${r.period}|${r.region}`, r.revenue]));
    const lastYear = (r) => (r.kind === 'y' ? String(Number(r.period) - 1) : Number(r.period.slice(0, 4)) - 1 + r.period.slice(4));
    const yoy = (r) => {
      const py = lastYear(r), b = rev.get(`${py}|${r.region}`);
      if (b == null || !(b > 0) || r.revenue < 0 || (r.kind === 'y' && months.get(py) !== months.get(r.period))) return null;
      return Math.round((r.revenue / b - 1) * 10000) / 10000;
    };
    return prv_p.filter((r) => !/total/i.test(r.region)).map((r) => ({ period: r.period, kind: r.kind, region: r.region, revenue: r.revenue, share: Math.round((r.revenue / total.get(r.period)) * 10000) / 10000, total_change: r.total_change, yoy: yoy(r) }));
  },
});

dash.calc('cost_flow', {
  title: '营收去向',
  description: '每个季度和年度的营收在营业成本、各项费用、所得税和净利润之间的分配（百万美元）及各项占营收的比例。各项去向（dir=out）合计 = 营收 + 各项流入（dir=in）：其他收支、税项收益、税后单列收益、净亏损等，逐期加平。没有单列的部分（营收减去已列各项、所得税、净利润的差额）记为其他净支出或其他净收益；数据里有“其他营业费用”（other_opex，由营业利润倒算，非礼来公司才有）时单列一项。',
  inputs: ['income_statement', 'income_annual'],
  fn: (income_statement, income_annual) => {
    const out = [];
    const has = (r, k) => r[k] != null && r[k] !== '';
    const add = (period, kind, r) => {
      if (!has(r, 'revenue') || !has(r, 'net_income')) return;
      const v = (k) => Number(r[k] || 0), revenue = v('revenue');
      // 正数是去向（流出），负数是流入：营业性收益、税项收益、税后单列收益
      const flows = [];
      for (const k of ['cost_of_sales', 'rnd', 'msa', 'acquired_iprd', 'impairment_restructuring', 'other_opex', 'income_tax']) if (has(r, k)) flows.push([k, v(k)]);
      if (has(r, 'after_tax_items')) flows.push(['after_tax', -v('after_tax_items')]);
      // 没有单列的其他收支：营收减去已列各项、所得税和净利润（含税后单列项目）的差额
      const rest = revenue - flows.reduce((a, [, x]) => a + x, 0) - v('net_income');
      flows.push(['other', rest]);
      const items = [['revenue', revenue, 'in']];
      const IN = { cost_of_sales: null, rnd: null, msa: null, acquired_iprd: null, impairment_restructuring: 'operating_gain', other_opex: 'operating_gain',
        income_tax: 'tax_benefit', after_tax: 'after_tax_gain', other: 'other_income' };
      const OUT = { after_tax: 'after_tax_loss', other: 'other_expense' };
      let gain = 0;
      for (const [k, x] of flows) {
        if (Math.abs(x) < 0.05) continue;
        if (x > 0) items.push([OUT[k] || k, x, 'out']);
        else if (IN[k] === 'operating_gain') gain += -x;
        else if (IN[k]) items.push([IN[k], -x, 'in']);
        else items.push([k, -x, 'in']);       // 成本费用为负（冲回、补偿大于支出）：按流入列，图上才加得平
      }
      if (gain) items.push(['operating_gain', gain, 'in']);
      const ni = v('net_income');
      items.push(ni >= 0 ? ['net_income', ni, 'out'] : ['net_loss', -ni, 'in']);
      items.forEach(([item, amount, dir], order) => {
        out.push({ period, kind, item, dir, order, amount: Math.round(amount * 10) / 10, share: revenue ? Math.round((amount / revenue) * 10000) / 10000 : null });
      });
    };
    income_statement.forEach((r) => add(r.quarter, 'q', r));
    const months = new Map();
    income_annual.forEach((r) => months.set(String(r.year), Math.max(months.get(String(r.year)) || 0, Number(r.months))));
    income_annual.filter((r) => Number(r.months) === months.get(String(r.year))).forEach((r) => add(String(r.year), 'y', r));
    return out;
  },
});

dash.calc('is_lines', {
  title: '利润表逐项对比',
  description: '利润表每一行在每个季度和年度的金额（百万美元，每股收益为美元）、占营收的比例，以及与去年同期（年度为上年相同月数）、上一季度相比的变化率；基数为负时不计算变化率。',
  inputs: ['income_statement', 'income_annual'],
  fn: (income_statement, income_annual) => {
    const lines = ['revenue', 'cost_of_sales', 'gross_margin', 'rnd', 'msa', 'acquired_iprd', 'impairment_restructuring', 'other_opex', 'operating_income', 'other_net', 'pretax_income', 'income_tax', 'after_tax_items', 'net_income', 'eps_diluted', 'ng_gross_margin', 'ng_operating_income', 'ng_net_income', 'ng_eps_diluted'];
    const lastYear = (q) => Number(q.slice(0, 4)) - 1 + q.slice(4);
    const prevQ = (q) => (q.endsWith('H1') ? Number(q.slice(0, 4)) - 1 + 'H2' : q.endsWith('Q1') ? Number(q.slice(0, 4)) - 1 + 'Q4' : q.slice(0, 5) + (Number(q.slice(5)) - 1));
    const r4 = (x) => Math.round(x * 10000) / 10000;
    const rate = (v, base) => {
      const b = base == null || base === '' ? null : Number(base);
      return b != null && b > 0 && v >= 0 ? r4(v / b - 1) : null;
    };
    const out = [];
    const emit = (period, kind, r, py, pq) => {
      for (const line of lines) {
        if (r[line] === '' || r[line] == null) continue;
        const v = Number(r[line]);
        out.push({ period, kind, line, value: v, pct_rev: line.includes('eps') || !Number(r.revenue) ? null : r4(v / Number(r.revenue)), yoy: py && (line==='net_income' || r.original_scope===py.original_scope) ? rate(v, py[line]) : null, qoq: pq && (line==='net_income' || r.original_scope===pq.original_scope) ? rate(v, pq[line]) : null });
      }
    };
    const qBy = new Map(income_statement.map((r) => [r.quarter, r]));
    for (const r of [...income_statement].sort((a, b) => (a.quarter < b.quarter ? -1 : 1))) emit(r.quarter, 'q', r, qBy.get(lastYear(r.quarter)), qBy.get(prevQ(r.quarter)));
    const aBy = new Map(income_annual.map((r) => [`${String(r.year)}|${Number(r.months)}`, r]));
    for (const y of [...new Set(income_annual.map((r) => String(r.year)))].sort()) {
      const months = Math.max(...income_annual.filter((r) => String(r.year) === y).map((r) => Number(r.months)));
      const cur = aBy.get(`${y}|${months}`);
      if (cur) emit(y, 'y', cur, aBy.get(`${Number(y) - 1}|${months}`), null);
    }
    return out;
  },
});

dash.calc('bs_kpi', {
  title: '资产负债表核心指标',
  description: '每个季度末（年度取年末，当年未满四个季度时取最近一个季度末）的总资产、现金及短期投资、有息负债（短期借款加长期债务；没有拆分时用公司披露的债务合计 total_debt）、净负债、股东权益（亿美元），资产负债率、流动比率，以及与去年同期相比的变化；liab_ratio_pp 是资产负债率变化的百分点。没披露的项目留空。',
  inputs: ['balance_sheet', 'income_annual'],
  fn: (balance_sheet, income_annual = []) => {
    const ends = new Map(income_annual.map((r) => [String(r.year), r.period_end]).sort((a, b) => String(a[1]).localeCompare(String(b[1]))));
    const rows = [...balance_sheet].sort((a, b) => (a.quarter < b.quarter ? -1 : 1));
    const byQ = new Map(rows.map((r) => [r.quarter, r]));
    const v = (r, k) => (r[k] == null || r[k] === '' ? null : Number(r[k]));
    const r4 = (x) => (x == null || !Number.isFinite(x) ? null : Math.round(x * 10000) / 10000);
    const r2 = (x) => (x == null || !Number.isFinite(x) ? null : Math.round(x * 100) / 100);
    const yi = (m) => (m == null ? null : m / 100);   // 亿，不先取整：页面显示时按统一规则取位一次（先取整再取位会和报表差一位）
    const sub = (a, b) => (a == null || b == null ? null : a - b);
    const div = (a, b) => (a == null || !b ? null : a / b);
    const lastYear = (q) => Number(q.slice(0, 4)) - 1 + q.slice(4);
    const metrics = (r) => {
      const st = v(r, 'short_term_debt'), lt = v(r, 'long_term_debt');
      const debt = st != null && lt != null ? st + lt : v(r, 'total_debt');
      return { assets: v(r, 'total_assets'), cash: v(r, 'cash_and_sti'), debt, netDebt: sub(debt, v(r, 'cash_and_sti')), equity: v(r, 'total_equity'), liab: div(v(r, 'total_liabilities'), v(r, 'total_assets')), current: div(v(r, 'total_current_assets'), v(r, 'total_current_liabilities')) };
    };
    const growth = (a, b) => (a != null && b > 0 ? r4(a / b - 1) : null);
    const build = (period, kind, q) => {
      const c = metrics(byQ.get(q)), prior = byQ.get(lastYear(q)), p = prior ? metrics(prior) : null;
      return {
        period, kind, as_of: byQ.get(q).period_end,
        total_assets_yi: yi(c.assets), total_assets_yoy: p ? growth(c.assets, p.assets) : null,
        cash_yi: yi(c.cash), cash_yoy: p ? growth(c.cash, p.cash) : null,
        debt_yi: yi(c.debt), debt_yoy: p ? growth(c.debt, p.debt) : null,
        net_debt_yi: yi(c.netDebt),
        equity_yi: yi(c.equity), equity_yoy: p ? growth(c.equity, p.equity) : null,
        liab_ratio: r4(c.liab), liab_ratio_pp: p && c.liab != null && p.liab != null ? Math.round((c.liab - p.liab) * 1000) / 10 : null,
        current_ratio: r2(c.current), current_ratio_chg: p && c.current != null && p.current != null ? r2(c.current - p.current) : null,
      };
    };
    const out = rows.map((r) => build(r.quarter, 'q', r.quarter));
    for (const y of [...new Set(rows.map((r) => r.quarter.slice(0, 4)))]) {
      const qs = rows.filter((r) => r.quarter.startsWith(y)).map((r) => r.quarter);
      const q = qs[qs.length - 1];
      if (!ends.get(y) || ends.get(y) === byQ.get(q).period_end) out.push(build(y, 'y', q));
    }
    return out;
  },
});

dash.calc('bs_lines', {
  title: '资产负债表逐项对比',
  description: '资产负债表各项在每个季度末（年度取年末，当年未满四个季度时取最近一个季度末）的金额（百万美元）、占总资产的比例，以及与去年同期、上一季度末相比的变化率；非流动资产、非流动负债由合计数相减得出。公司没有单独披露的项目不列出。',
  inputs: ['balance_sheet', 'income_annual'],
  fn: (balance_sheet, income_annual = []) => {
    const ends = new Map(income_annual.map((r) => [String(r.year), r.period_end]).sort((a, b) => String(a[1]).localeCompare(String(b[1]))));
    const lines = ['cash_and_sti', 'accounts_receivable', 'inventories', 'other_current_assets', 'total_current_assets', 'investments', 'goodwill_intangibles', 'ppe', 'other_noncurrent_assets', 'noncurrent_assets', 'total_assets', 'short_term_debt', 'accounts_payable', 'sales_rebates', 'other_current_liabilities', 'total_current_liabilities', 'long_term_debt', 'other_noncurrent_liabilities', 'noncurrent_liabilities', 'total_liabilities', 'temporary_equity', 'total_equity', 'total_liabilities_equity'];
    const raw = (r, k) => (r[k] == null || r[k] === '' ? null : Number(r[k]));
    const diff = (a, b) => (a == null || b == null ? null : a - b);
    const val = (r, line) => (line === 'noncurrent_assets' ? diff(raw(r, 'total_assets'), raw(r, 'total_current_assets')) : line === 'noncurrent_liabilities' ? diff(raw(r, 'total_liabilities'), raw(r, 'total_current_liabilities')) : raw(r, line));
    const rows = [...balance_sheet].sort((a, b) => (a.quarter < b.quarter ? -1 : 1));
    const byQ = new Map(rows.map((r) => [r.quarter, r]));
    const lastYear = (q) => Number(q.slice(0, 4)) - 1 + q.slice(4);
    const prevQ = (q) => (q.endsWith('H1') ? Number(q.slice(0, 4)) - 1 + 'H2' : q.endsWith('Q1') ? Number(q.slice(0, 4)) - 1 + 'Q4' : q.slice(0, 5) + (Number(q.slice(5)) - 1));
    const r1 = (x) => Math.round(x * 10) / 10, r4 = (x) => Math.round(x * 10000) / 10000;
    const rate = (v, b) => (b != null && b > 0 && v >= 0 ? r4(v / b - 1) : null);
    const out = [];
    const emit = (period, kind, q, withQoq) => {
      const r = byQ.get(q), py = byQ.get(lastYear(q)), pq = withQoq ? byQ.get(prevQ(q)) : null, ta = Number(r.total_assets);
      for (const line of lines) {
        const v0 = val(r, line);
        if (v0 == null) continue;
        const v = r1(v0);
        out.push({ period, kind, as_of: r.period_end, line, value: v, pct_assets: r4(v / ta), yoy: py ? rate(v, val(py, line)) : null, qoq: pq ? rate(v, val(pq, line)) : null });
      }
    };
    rows.forEach((r) => emit(r.quarter, 'q', r.quarter, true));
    for (const y of [...new Set(rows.map((r) => r.quarter.slice(0, 4)))]) {
      const qs = rows.filter((r) => r.quarter.startsWith(y)).map((r) => r.quarter);
      const q = qs[qs.length - 1];
      if (!ends.get(y) || ends.get(y) === byQ.get(q).period_end) emit(y, 'y', q, false);
    }
    return out;
  },
});

// 关键事件分七类（docs/page-design.md 第 5 步）：数据里的 type 是细类，页面按大类筛选。“全部”是前五类；
// 默认只数页面生成日往前两年的事件（n），all 是不限时间的条数。认不出的细类归公司事项。
const EVENT_CATS = [
  ['获批与申报', 'Regulatory', ['获批', '申报']],
  ['临床', 'Clinical', ['临床']],
  ['管线', 'Pipeline', ['管线']],
  ['并购与合作', 'Deals', ['并购', '合作']],
  ['融资', 'Financing', ['融资']],
  ['公司事项', 'Corporate', ['重大事项', '产能', '定价与可及']],
  ['财报', 'Results', ['财报披露', '业绩说明']],
];
const EVENT_MAIN = 5;
dash.calc('event_counts', {
  title: '各类事件数量',
  description: '关键事件按七类计数：n 是页面生成日往前两年内的条数，all 是全部条数；“全部”只含前五类（获批与申报、临床、管线、并购与合作、融资），只有后两类时含全部。members 是每类包含的细类。',
  inputs: ['events', 'page_meta'],
  fn: (events, meta) => {
    const updated = meta && meta[0] && meta[0].updated;
    const cutoff = updated ? String(Number(updated.slice(0, 4)) - 2) + updated.slice(4) : '';
    const catOf = (t) => (EVENT_CATS.find((c) => c[2].includes(t)) || EVENT_CATS[5])[0];
    const rows = EVENT_CATS.map(([type, en, members], i) => ({ type, en, members: [...members], main: i < EVENT_MAIN, n: 0, all: 0, cutoff }));
    for (const e of events) {
      const r = rows.find((x) => x.type === catOf(e.type));
      if (!r.members.includes(e.type)) r.members.push(e.type);
      r.all += 1;
      if (e.date >= cutoff) r.n += 1;
    }
    const main = rows.filter((r) => r.main), only = !main.some((r) => r.all);
    const sum = (k) => (only ? rows : main).reduce((s, r) => s + r[k], 0);
    return [{ type: '全部', en: 'All', members: [], main: true, n: sum('n'), all: sum('all'), cutoff, only },
      ...rows.filter((r) => r.all)];
  },
});

dash.calc('cf', {
  title: '现金流量',
  description: '由现金流量表（cash_flow）算出每期和每年的经营现金流、资本开支、自由现金流（经营现金流 − 资本开支）、分红、回购，美股另有股权融资和借款所得；金额单位百万。年度优先采用年报，年初至今优先同跨度半年报，缺少时仅汇总起始期至期末连续完整的期间。自由现金流率 = 自由现金流 ÷ 同期营收（营收取自利润表）。',
  inputs: ['cash_flow', 'income_statement', 'income_annual'],
  fn: (cash_flow, income_statement, income_annual) => {
    const num = (v) => (v === '' || v == null ? null : Number(v));
    const KEYS = ['cfo', 'capex', 'fcf', 'dividends_paid', 'buybacks', 'equity_in', 'debt_in'];
    const rev = new Map(income_statement.map((r) => [r.quarter, num(r.revenue)]));
    const per = cash_flow.filter((r) => !Number(r.cumulative)).sort((a, b) => (a.quarter < b.quarter ? -1 : 1)).map((r) => {
      const o = { period: r.quarter, kind: 'q', period_end: r.period_end, revenue: rev.has(r.quarter) ? rev.get(r.quarter) : null };
      KEYS.forEach((k) => { o[k] = num(r[k]); });
      return o;
    });
    const sum = (rows, k) => (rows.length && rows.every((r) => r[k] != null) ? rows.reduce((a, r) => a + r[k], 0) : null);
    // 与利润表年度选择使用同一财年、月数和截止日，不能把零散季度当成年初至今。
    const years = new Map();
    const yearBySpan = new Map();
    for (const inc of income_annual) {
      const y = String(inc.year), months = Number(inc.months);
      const step = income_statement.some((r) => r.quarter.startsWith(y + 'Q')) ? 3 : 6;
      const parts = Array.from({ length: months / step }, (_, i) =>
        per.find((r) => r.period === y + (step === 3 ? 'Q' : 'H') + (i + 1)));
      const full = parts.length && parts.every(Boolean) && parts[parts.length - 1].period_end === inc.period_end;
      const direct = cash_flow.find((r) => r.quarter === y + (months === 12 ? 'FY' : months === 6 ? 'H1' : 'Q1')
        && Number(r.months) === months && r.period_end === inc.period_end);
      const row = { period: y, kind: 'y', period_end: inc.period_end, months, revenue: num(inc.revenue) };
      KEYS.forEach((k) => {
        const v = direct ? num(direct[k]) : null;
        row[k] = v != null ? v : full ? sum(parts, k) : null;
      });
      yearBySpan.set(y + '|' + months, row);
      if (!years.has(y) || years.get(y).months < months) years.set(y, row);
    }
    const out = per.concat([...years.values()].sort((a, b) => a.period.localeCompare(b.period)));
    const by = new Map(per.map((r) => [r.period, r]));
    const growth = (a, b) => (a == null || b == null || b <= 0 ? null : Math.round((a / b - 1) * 10000) / 10000);
    out.forEach((r) => {
      const priorYear = String(Number(r.period.slice(0, 4)) - 1);
      const p = r.kind === 'q' ? by.get(priorYear + r.period.slice(4)) : yearBySpan.get(priorYear + '|' + r.months);
      ['cfo', 'capex', 'fcf'].forEach((k) => { r[k + '_yoy'] = p ? growth(r[k], p[k]) : null; });
      r.raised = r.equity_in == null && r.debt_in == null ? null : (r.equity_in || 0) + (r.debt_in || 0);
      r.fcf_margin = r.fcf == null || !r.revenue ? null : Math.round((r.fcf / r.revenue) * 10000) / 10000;
    });
    return out;
  },
});
