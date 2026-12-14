#!/usr/bin/env node
// Run in lilly-dashboard after building _site, or set SITE to the matching Pages bundle.
// BASE=http://127.0.0.1:8000/ IDS=azn,lly,cspc WIDTH=375 node docs/finance-audit/2026-12-13/check-report-trends.cjs
'use strict';
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {BASE, LIVE_REV, IDS, WORKERS, WIDTH, CHROME, SITE = '_site'} = process.env;
const base = (BASE || 'https://youthme2026-6666.github.io/pharma-dashboard/').replace(/\/?$/, '/');
const width = Number(WIDTH || 1250);
const filter = new Set((IDS || '').split(',').map(s => s.trim()).filter(Boolean));
const ids = JSON.parse(fs.readFileSync('companies/registry.json', 'utf8')).companies
  .filter(c => c.status === 'active' && (!filter.size || filter.has(c.id))).map(c => c.id);
assert(ids.length && (!filter.size || filter.size === ids.length), 'IDS must contain active companies');
const workers = Math.min(ids.length, Number(WORKERS || 4));
assert(Number.isInteger(workers) && workers > 0 && Number.isInteger(width) && width > 0);
const log = (name, data) => console.log(name, JSON.stringify(data));
const clean = e => String(e.message || e).replace(/\s+/g, ' ').slice(0, 360);
const detail = '#cashflow [data-draw=cfdetails]';
const report = '#filings [data-report-link=cashflow]';
const select = detail + ' select.ly-report-period';
const chart = '#cashflow [data-draw=cfchart] [data-period][data-amount]';
const caption = '#cashflow [data-draw=cfperiod]';

function statementRows(id, table, field) {
  const lines = fs.readFileSync(SITE + '/data/' + id + '/' + table + '.csv', 'utf8').trim().split(/\r?\n/);
  const header = lines.shift().split(',');
  const source = header.indexOf('source'), tail = header.length - source - 1;
  const column = header.indexOf(field);
  assert(source > 1 && column > source, 'unexpected ' + table + '.csv columns');
  const rows = new Map();
  for (const line of lines) {
    // Only the source column can contain commas. Read numeric columns from the right.
    const cols = line.split(','), period = cols[0] + cols[1], value = cols.at(column-header.length);
    const raw = cols.slice(source, -tail).join(',').replace(/^"|"$/g,'');
    const refs = raw.match(/https?:\/\/[^\s"；（]+|\d{10}-\d\d-\d{6}/g) || [];
    assert(!rows.has(period) && raw && cols[header.indexOf('unit')] === 'millions', 'invalid disclosure ' + period);
    if (table==='cashflow') assert(refs.length,'missing CFO reference '+period);
    rows.set(period, {refs, raw, amount: value === '' ? null : Number(value)});
  }
  assert(rows.size, 'no ' + table + ' disclosures');
  return rows;
}

async function verifySource(page, scope, period, rows) {
  const {refs, raw} = rows.get(period);
  const details = page.locator(scope+' details.ly-source');
  if (await details.count() && !await details.evaluate(d=>d.open)) await details.locator('summary').click();
  const links = await page.locator(scope+' a[href]').evaluateAll(links => links.map(a => a.href));
  for (const ref of refs) assert(links.some(href => href.includes(ref)), scope+' '+period+' missing source '+ref);
  const text = await page.locator(scope).innerText();
  assert(/来源|出处/.test(text) && (refs.length || text.includes(raw)),scope+' '+period+' missing provenance');
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  assert(overflow <= 1, period + ' page overflow ' + overflow);
}

async function verifySelection(page, period, rows) {
  await page.waitForFunction(({select, caption, chart, period}) =>
    document.querySelector(select)?.value === period && document.querySelector(caption)?.dataset.period === period
    && document.querySelector(chart+'[aria-pressed=true]')?.dataset.period===period,
  {select, caption, chart, period});
  await verifySource(page, detail, period, rows);
}

// Compare all native periods of one non-null measure per statement. Derived YTD amounts are not FY.
async function verifyStatement(page, id, table, r) {
  const stock = table==='balance', scope = stock ? '#balance-statement [data-draw=bsstmt]' : '#statement [data-draw=stmt]';
  const field = stock ? 'total_assets' : 'net_income';
  const rows = statementRows(id,table,field);
  const host = page.locator(scope), sel = host.locator('select.ly-report-period');
  const button = host.locator('button[data-metric="'+field+'"]');
  const strip = scope+' [data-series="'+field+'"]';
  const bar = strip+' [data-period][data-amount]';
  const compare = async (period,prior,label)=>{
    const before=rows.get(prior)?.amount;
    const stat=await host.locator('.ly-report-stat').innerText();
    const value=stat.match(new RegExp(label+'\\s*(—|[-+−]?[0-9,.]+%)'))?.[1];
    assert(value,field+' '+period+' missing '+label);
    if (!(before>0)) assert.equal(value,'—',field+' invalid '+label+' base '+prior);
    else {
      const expected=100*(rows.get(period).amount/before-1);
      const rate=Number(value.replace(/[%+,]/g,'').replace(/−/g,'-'));
      assert(Math.abs(expected-rate)<=0.050001,field+' '+period+' '+label+' '+value);
    }
  };
  const check = async period=>{
    await page.waitForFunction(({scope,bar,period})=>document.querySelector(scope+' select.ly-report-period')?.value===period
      && document.querySelector(bar+'[aria-pressed=true]')?.dataset.period===period,{scope,bar,period});
    await verifySource(page,scope,period,rows);
    await compare(period,String(Number(period.slice(0,4))-1)+period.slice(4),'同比');
    const selected = page.locator(bar+'[aria-pressed=true]');
    assert(Math.abs(Number(await selected.getAttribute('data-amount'))-rows.get(period).amount)<1e-6,table+' '+period+' amount');
  };
  await button.click();
  await page.locator(strip).waitFor();
  const options = await sel.evaluate(s=>Array.from(s.options,o=>o.value).filter(Boolean));
  const derived = options.filter(k=>!rows.has(k));
  for (const key of derived) {
    // Only compare a modelled half/year-to-date figure if every component is available.
    assert(!stock && /^\d{4}(H1|9M)$/.test(key),'unexpected period '+key);
    const parts = Array.from({length:key.endsWith('9M')?3:2},(_,i)=>rows.get(key.slice(0,4)+'Q'+(i+1)));
    assert(parts.every(r=>r && Number.isFinite(r.amount)),key+' partial cumulative income');
    rows.set(key, {amount:parts.reduce((sum,row)=>sum+row.amount,0),refs:parts.flatMap(r=>r.refs),raw:parts[0].raw});
  }
  assert.deepEqual(options.sort(), [...rows.keys()].sort(), table+' missing period');
  for (const kind of stock ? ['all'] : ['F','H','Q','9']) {
    const periods = [...rows.keys()].filter(k=>(stock||k[4]===kind)&&rows.get(k).amount!=null).sort();
    if (!periods.length) continue;
    const selected = periods.at(-1);
    if (await sel.inputValue()!==selected) await sel.selectOption(selected);
    await check(selected);
    const bars = await page.locator(bar).evaluateAll(nodes=>nodes.map(n=>[n.dataset.period,n.dataset.amount]));
    assert.deepEqual(bars.map(([k])=>k).sort(),periods,table+' missing or mixed periods '+kind);
    for (const [period,value] of bars) {
      assert(value!=='' && Math.abs(Number(value)-rows.get(period).amount)<1e-6,table+' '+field+' '+period);
      if(derived.includes(period)) r.cumulativePoints++;
      else r[table+'Points']++;
    }
    const previous = periods.at(-2);
    if (previous) {
      await page.locator(bar+'[data-period="'+previous+'"]').click();
      await check(previous);
    }
    if(kind==='all'||kind==='Q'||kind==='H') {
      const qoq=host.locator('[data-comparison=qoq]');
      if (await qoq.isEnabled()) {
        await qoq.click();
        await host.locator('[data-comparison=qoq][aria-pressed=true]').waitFor();
        const chosen=previous||selected, year=Number(chosen.slice(0,4)), fp=chosen.slice(4);
        const prior=stock && fp==='FY' ? year+'H1' : stock && fp==='H1' ? (year-1)+'FY'
          : fp[1]==='1' ? (year-1)+(kind==='H'?'H2':'Q4') : year+fp[0]+(Number(fp[1])-1);
        await compare(chosen,prior,'环比');
        await host.locator('[data-comparison=yoy]').click();
        await host.locator('[data-comparison=yoy][aria-pressed=true]').waitFor();
        await check(previous||selected);
        r.comparisons++;
      }
    }
  }
}

async function checkFrequency(page, rows, kind, r) {
  const periods = [...rows.keys()].filter(p => p[4] === kind && rows.get(p).amount != null).sort();
  if (!periods.length) return;
  const selected = periods.at(-1);
  if (await page.locator(select).inputValue()!==selected) await page.locator(select).selectOption(selected);
  await verifySelection(page, selected, rows);
  const bars = await page.locator(chart).evaluateAll(nodes => nodes.map(n => [n.dataset.period, n.dataset.amount]));
  assert.deepEqual(bars.map(([period])=>period).sort(),periods,'missing or mixed CFO periods '+kind);
  for (const [period, value] of bars) {
    assert.equal(period[4], kind, selected + ' includes ' + period);
    assert(rows.has(period) && rows.get(period).amount != null, 'no CFO reported for ' + period);
    assert(value !== '' && Math.abs(Number(value) - rows.get(period).amount) < 0.000001, period + ' CFO ' + value);
  }
  r.points += bars.length;
  r.frequencies.push(kind);
  if (periods.length < 2) return;
  const previous = periods.at(-2);
  await page.locator(chart + '[data-period="' + previous + '"]').click();
  await verifySelection(page, previous, rows);
  await page.locator(select).selectOption(selected);
  await verifySelection(page, selected, rows);
  r.roundTrips++;
}

async function checkCompany(ctx, id) {
  const url = new URL('c/' + id + '/', base);
  if (LIVE_REV) url.searchParams.set('v', LIVE_REV);
  url.hash = 'view=filings&report=income'; // Old shared-card links still open the integrated income statement.
  const page = await ctx.newPage();
  page.setDefaultTimeout(8000);
  const r = {id, frequencies: [], points: 0, incomePoints: 0, balancePoints: 0, cumulativePoints: 0, comparisons: 0, roundTrips: 0, errors: []};
  page.on('pageerror', e => r.errors.push(clean(e)));
  page.on('console', msg => { if (msg.type() === 'error' && msg.text().includes('[dash]')) r.errors.push(clean(msg.text())); });
  try {
    const rows = statementRows(id,'cashflow','cfo');
    const response = await page.goto(url.href, {waitUntil: 'domcontentloaded', timeout: 35000});
    assert.equal(response?.status(), 200, url.href);
    await page.waitForFunction(()=>document.activeElement?.id==='statement');
    await page.locator(report).click();
    await page.waitForFunction(()=>{
      const box=document.querySelector('#cashflow')?.getBoundingClientRect();
      return document.activeElement?.id==='cashflow' && box && box.top<innerHeight && box.bottom>0;
    });
    for (const id of ['filings','cashflow','statement','balance-statement']) {
      assert.equal(await page.locator('#'+id+' table,#'+id+' .ly-reports').count(),0,id+' unexpected raw table');
    }
    for (const [module,table] of [['statement','income'],['balance-statement','balance'],['cashflow','cashflow']]) {
      const href = await page.locator('#'+module+' a[download][href$="/'+table+'.csv"]').first().getAttribute('href');
      assert.equal(new URL(href,url).pathname,new URL((id==='lly'?'data/lly/':'c/'+id+'/data/')+table+'.csv',base).pathname, table+' download');
    }
    assert.equal(await page.locator('#cashflow [data-draw=cfchart] svg').count(),1,'exactly one cash flow chart');
    assert.equal(await page.locator('#filings [data-series=cfo],#filings [data-series=total_assets],#filings [data-series=net_income]').count(),0,'duplicate statements');
    const options = await page.locator(select).evaluate(s => [...s.options].map(o => o.value).filter(Boolean));
    assert.deepEqual(options.sort(), [...rows.keys()].sort(), 'cash flow period options');
    assert(await page.locator('#funds').isVisible(), 'missing funding module');
    assert.equal(await page.locator('#cashflow .ly-cftable').count(), 0, 'duplicate cash flow table');
    for (const kind of ['F', 'H', 'Q']) await checkFrequency(page, rows, kind, r);
    assert(r.points, 'no reported CFO trend');
    const selected = await page.locator(select).inputValue();
    const current = page.locator(chart + '[data-period="' + selected + '"]');
    await current.hover();
    const tip=page.locator('#cashflow [data-draw=cfchart] .ly-tip:visible');
    await tip.waitFor();
    assert((await tip.innerText()).includes(selected.slice(0,4)));
    await verifyStatement(page,id,'income',r);
    await verifyStatement(page,id,'balance',r);
    assert.doesNotMatch(await page.locator('#cashflow, #filings, #statement, #balance-statement').allInnerTexts().then(a => a.join(' ')), /\b(NaN|undefined|Infinity)\b/);
  } catch (e) {
    r.errors.push(clean(e));
  } finally {
    await page.close();
  }
  log('COMPANY', r);
  return r;
}

(async () => {
  log('START', {base, rev: LIVE_REV, width, workers, tested: ids.length});
  const browser = await chromium.launch({executablePath: CHROME || undefined, headless: true});
  const results = [];
  try {
    const ctx = await browser.newContext({viewport: {width, height: 875}, locale: 'zh-CN', reducedMotion: 'reduce'});
    let next = 0;
    await Promise.all(Array.from({length: workers}, async () => {
      while (next < ids.length) results.push(await checkCompany(ctx, ids[next++]));
    }));
    await ctx.close();
  } finally {
    await browser.close();
  }
  const failed = results.filter(r => r.errors.length).map(({id, errors}) => ({id, errors}));
  const sum = key => results.reduce((n, r) => n + r[key], 0);
  log('RESULT', {tested: results.length, passed: results.length - failed.length, points: sum('points'), incomePoints: sum('incomePoints'), balancePoints: sum('balancePoints'), cumulativePoints: sum('cumulativePoints'), comparisons: sum('comparisons'), roundTrips: sum('roundTrips'), failed});
  if (failed.length || results.length !== ids.length) process.exitCode = 1;
})().catch(e => { console.error(e); process.exitCode = 1; });
