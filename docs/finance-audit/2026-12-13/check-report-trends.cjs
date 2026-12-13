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
const report = '#filings [data-report=cashflow]';
const select = '#filings select';
const trend = '#filings [data-series=cfo] [data-period][data-amount]';
const chart = '#cashflow [data-draw=cfchart] [data-period]';
const caption = '#cashflow [data-draw=cfperiod]';

function cashRows(id) {
  const lines = fs.readFileSync(SITE + '/data/' + id + '/cashflow.csv', 'utf8').trim().split(/\r?\n/);
  const header = lines.shift().split(',');
  const source = header.indexOf('source'), tail = header.length - source - 1;
  assert(source > 1 && header[source + 1] === 'cfo', 'unexpected cashflow.csv columns');
  const rows = new Map();
  for (const line of lines) {
    // Only the source column can contain commas. Read numeric columns from the right.
    const cols = line.split(','), period = cols[0] + cols[1], value = cols.at(-tail);
    const refs = cols.slice(source, -tail).join(',').match(/https?:\/\/[^\s"；（]+|\d{10}-\d\d-\d{6}/g);
    assert(!rows.has(period) && refs && cols[6] === 'millions', 'invalid disclosure ' + period);
    rows.set(period, {refs, amount: value === '' ? null : Number(value)});
  }
  assert(rows.size, 'no cash flow disclosures');
  return rows;
}

async function verifySelection(page, period, rows) {
  await page.waitForFunction(({select, caption, period}) =>
    document.querySelector(select)?.value === period && document.querySelector(caption)?.dataset.period === period,
  {select, caption, period});
  const links = await page.locator('#filings a[href]').evaluateAll(links => links.map(a => a.href));
  for (const ref of rows.get(period).refs) {
    assert(links.some(href => href.includes(ref)), period + ' missing source ' + ref);
  }
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  assert(overflow <= 1, period + ' page overflow ' + overflow);
}

async function checkFrequency(page, rows, kind, r) {
  const periods = [...rows.keys()].filter(p => p[4] === kind && rows.get(p).amount != null).sort();
  if (!periods.length) return;
  const selected = periods.at(-1);
  await page.locator(select).selectOption(selected);
  await verifySelection(page, selected, rows);
  await page.locator('#filings tbody tr[data-metric=cfo] .ly-metric-name').click();
  await page.locator(trend + '[data-period="' + selected + '"]').waitFor();
  const bars = await page.locator(trend).evaluateAll(nodes => nodes.map(n => [n.dataset.period, n.dataset.amount]));
  for (const [period, value] of bars) {
    assert.equal(period[4], kind, selected + ' includes ' + period);
    assert(rows.has(period) && rows.get(period).amount != null, 'no CFO reported for ' + period);
    assert(value !== '' && Math.abs(Number(value) - rows.get(period).amount) < 0.000001, period + ' CFO ' + value);
  }
  r.points += bars.length;
  r.frequencies.push(kind);
  if (periods.length < 2) return;
  const previous = periods.at(-2);
  await page.locator(trend + '[data-period="' + previous + '"]').click();
  await verifySelection(page, previous, rows);
  await page.locator(chart + '[data-period="' + selected + '"]').click();
  await verifySelection(page, selected, rows);
  r.roundTrips++;
}

async function checkCompany(ctx, id) {
  const url = new URL('c/' + id + '/', base);
  if (LIVE_REV) url.searchParams.set('v', LIVE_REV);
  const page = await ctx.newPage();
  page.setDefaultTimeout(8000);
  const r = {id, frequencies: [], points: 0, roundTrips: 0, errors: []};
  page.on('pageerror', e => r.errors.push(clean(e)));
  page.on('console', msg => { if (msg.type() === 'error' && msg.text().includes('[dash]')) r.errors.push(clean(msg.text())); });
  try {
    const rows = cashRows(id);
    const response = await page.goto(url.href, {waitUntil: 'domcontentloaded', timeout: 35000});
    assert.equal(response?.status(), 200, url.href);
    await page.locator(report).click();
    await page.locator(report + '[aria-pressed=true]').waitFor();
    const options = await page.locator(select).evaluate(s => [...s.options].map(o => o.value).filter(Boolean));
    assert.deepEqual(options.sort(), [...rows.keys()].sort(), 'cash flow period options');
    assert(await page.locator('#funds').isVisible(), 'missing funding module');
    assert.equal(await page.locator('#cashflow .ly-cftable').count(), 0, 'duplicate cash flow table');
    for (const kind of ['F', 'H', 'Q']) await checkFrequency(page, rows, kind, r);
    assert(r.points, 'no reported CFO trend');
    const selected = await page.locator(select).inputValue();
    const current = page.locator(trend + '[data-period="' + selected + '"]');
    await current.hover();
    await page.locator('#filings .ly-tip:visible').waitFor();
    assert((await page.locator('#filings .ly-tip:visible').innerText()).includes(selected));
    await page.locator('#filings [data-values="1"]').click();
    const n = await current.locator('.ly-bar-number').innerText();
    assert(Math.abs(Number(n.replace(/,/g,''))-rows.get(selected).amount)<0.000001);
    await page.locator('#filings [data-values="0"]').click();
    await page.locator('#filings [data-values="0"][aria-pressed=true]').waitFor();
    await verifySelection(page, selected, rows);
    assert.doesNotMatch(await page.locator('#cashflow, #filings').allInnerTexts().then(a => a.join(' ')), /\b(NaN|undefined|Infinity)\b/);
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
  log('RESULT', {tested: results.length, passed: results.length - failed.length, points: sum('points'), roundTrips: sum('roundTrips'), failed});
  if (failed.length || results.length !== ids.length) process.exitCode = 1;
})().catch(e => { console.error(e); process.exitCode = 1; });
