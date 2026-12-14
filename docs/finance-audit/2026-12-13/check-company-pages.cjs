#!/usr/bin/env node
// From lilly-dashboard. BASE=http://127.0.0.1:8000/ or default Pages.
// Optional LIVE_REV=..., IDS=azn,lly, WORKERS=4, WIDTH=1250. JSON lines to stdout.
'use strict';
const {chromium} = require('playwright');
const fs = require('node:fs'), assert = require('node:assert/strict');
const base = (process.env.BASE || 'https://youthme2026-6666.github.io/pharma-dashboard/').replace(/\/?$/, '/');
const rev = process.env.LIVE_REV;
const htmlURL = path => { const u = new URL(path,base); if(rev)u.searchParams.set('v',rev); return u.href; };
const filter = new Set((process.env.IDS||'').split(',').filter(Boolean));
const active = JSON.parse(fs.readFileSync('companies/registry.json','utf8')).companies.filter(c=>c.status==='active');
const companies = active.filter(c=>!filter.size||filter.has(c.id));
assert(companies.length && (!filter.size || companies.length===filter.size),'IDS must contain active companies');
const workers = Math.min(companies.length, Math.max(1, +process.env.WORKERS||4));
const width = Number(process.env.WIDTH)||1250;
const out = (name,data) => console.log(name, JSON.stringify(data));
const clean = x => String(x?.message||x).replace(/\s+/g,' ').slice(0,350);
const results = [], fatal = [], start = Date.now();
const timeout = setTimeout(()=>{out('timeout',{completed:results.length});process.exit(2);}, 540000);
const record = (obj,k,v) => { obj[k] = (obj[k]||0)+v; };
const cleanText = s => s.trim().replace(/\s+/g,' ');
const detailName = '#product [data-draw=pname]';
const amount = '#product [data-draw=pnum][data-k=total_yi]';
const readExpected = id => {
  const path=(process.env.SITE||'_site')+'/data/'+id+'/segments.csv';
  const csv=fs.existsSync(path) ? fs.readFileSync(path,'utf8') : '';
  const axes = new Set(), native = new Set(), rows={};
  for(const m of csv.matchAll(/^(\d{4}),(FY|[QH]\d|9M),[^,]+,[^,]+,(product|geography|segment),/gm)){
    axes.add(m[3]);
    if(m[3]==='product' && m[2]!=='9M'){
      const period=m[1]+(m[2]==='FY'?'':m[2]);
      native.add(period);record(rows,period,1);
    }
  }
  return {axes:[...axes], native:[...native], rows};
};
async function clickPressed(p, selector) {
  const button = p.locator(selector);
  await button.click();
  await p.locator(selector+'[aria-pressed=true]').waitFor();
}
async function selectDetail(p, label, period) {
  await p.waitForFunction(({label,detailName,period})=>{
    const name = document.querySelector(detailName)?.textContent.trim().replace(/\s+/g,' ');
    return name === label && (!period || document.querySelector('#ly-product-period')?.value===period);
  },{label:cleanText(label),detailName,period});
  assert.match(await p.locator(amount).innerText(), /\d/, 'no amount after selecting '+label);
  assert(await p.locator('#product [data-draw=pchart] svg').isVisible(),'no product trend for '+label);
}
// Three statement links and an optional revenue breakdown chart. No second set of statements.
const statements = {
  income: ['#statement','stmt','net_income'],
  balance: ['#balance-statement','bsstmt','total_assets'],
  cashflow: ['#cashflow','cfdetails']
};
async function verifyFilings(p,r,expected) {
  const panel = p.locator('#filings details.ly-breakdown');
  assert.equal(await panel.count(),expected.axes.length ? 1 : 0,'mismatched revenue breakdown');
  if (expected.axes.length) {
    assert.equal(await panel.evaluate(e=>e.open),false,'breakdown is expanded by default');
    await panel.locator(':scope > summary').click();
    await p.locator('#filings details.ly-breakdown[open] [data-report]').first().waitFor();
  }
  const tabs = await p.locator('#filings [data-report]').evaluateAll(els=>els.map(x=>x.dataset.report));
  r.tabs=tabs;
  assert.deepEqual(tabs.slice().sort(),expected.axes.slice().sort(),'only revenue dimensions belong above the statements');
  const jumpKeys=await p.locator('#filings [data-report-link]').evaluateAll(els=>els.map(x=>x.dataset.reportLink));
  assert.deepEqual(jumpKeys.sort(),Object.keys(statements).sort(),'statement shortcuts');
  for(const block of ['#filings','#statement','#balance-statement','#cashflow']) {
    assert.equal(await p.locator(block+' table,'+block+' .ly-reports').count(),0,'raw table remains in '+block);
  }
  assert.equal(await p.locator('#filings [data-series=total_assets],#filings [data-series=net_income],#filings [data-series=cfo]').count(),0,'duplicate statements');
  if(!tabs.length)assert.equal(await p.locator('#filings select.ly-report-period').count(),0,'orphan revenue controls');
  const sample=async tab=>{
    const statement=statements[tab];
    const scope=statement ? statement[0]+' [data-draw='+statement[1]+']' : '#filings [data-draw=filings]';
    if(statement) {
      await p.locator('#filings [data-report-link="'+tab+'"]').click();
      await p.waitForFunction(selector=>{
        const node=document.querySelector(selector), rect=node?.getBoundingClientRect();
        return rect && rect.top<innerHeight && rect.bottom>0 && document.activeElement===node &&
          new URLSearchParams(location.hash.slice(1)).get('view')===node.id;
      },statement[0]);
    } else await clickPressed(p,'#filings [data-report="'+tab+'"]');
    const root=p.locator(scope), sel=root.locator('select.ly-report-period');
    if(tab!=='cashflow') {
      // Pick a metric first. Different products may have different reporting windows.
      const buttons=root.locator('button[data-metric]:enabled'), menu=root.locator('select.ly-report-metric');
      const quick=await buttons.evaluateAll(a=>a.map(x=>x.dataset.metric));
      const options=await menu.count()?await menu.evaluate(s=>Array.from(s.options,o=>o.disabled?'':o.value).filter(Boolean)):quick;
      assert(options.length,'no available chart metrics in '+tab);
      const field=statement ? statement[2] : quick[0]||options[0];
      const pick=async metric=>{
        const n=await buttons.evaluateAll((a,key)=>a.findIndex(x=>x.dataset.metric===key),metric);
        if(n>=0)await buttons.nth(n).click();
        else await menu.selectOption(metric);
        await p.waitForFunction(({scope,metric})=>{
          const host=document.querySelector(scope);
          return [...host.querySelectorAll('[data-series]')].some(node=>node.dataset.series===metric);
        },{scope,metric});
      };
      const other=options.find(x=>!quick.includes(x))||options.find(x=>x!==field);
      if(other) await pick(other);
      await pick(field);
      r.reportMetrics[tab]=options.length;
    }
    const choices=await sel.evaluate(e=>Array.from(e.options,x=>x.value).filter(Boolean));
    assert(choices.length,'missing periods '+tab);
    const old=await sel.inputValue();
    const period=(!old||statement) ? choices.find(v=>v!==old && /(?:FY|[QH]\d)$/.test(v))||old : old;
    if(old!==period) await sel.selectOption(period);
    if(tab==='income')r.reportPeriod=period;
    const chart=tab==='cashflow' ? '#cashflow [data-draw=cfchart]' : scope;
    const bar=chart+(tab==='cashflow'?'':' [data-series]')+' [data-period][data-amount]';
    await p.waitForFunction(({bar,period})=>Array.from(document.querySelectorAll(bar)).some(el=>
      el.dataset.period===period && el.getAttribute('aria-pressed')==='true' &&
      el.dataset.amount!=='' && Number.isFinite(Number(el.dataset.amount)) && el.getBoundingClientRect().width>0
    ),{bar,period});
    assert.equal(await sel.inputValue(),period,tab+' stale period');
    const source=root.locator('details.ly-source');
    if(await source.count() && !await source.evaluate(el=>el.open)) await source.locator('summary').click();
    const body=await root.innerText();
    assert(/来源|出处/.test(body),'missing provenance in '+tab);
    if(tab!=='cashflow')assert(body.includes('同比'),'missing YoY comparison in '+tab);
    assert(!/\b(NaN|undefined|Infinity)\b/.test(body),'invalid chart in '+tab);
    r.filingPoints[tab]=await p.locator(bar).count();
    if(tab==='balance'||tab==='income') {
      const qoq=root.locator('[data-comparison=qoq]');
      assert.equal(await root.locator('[data-comparison=yoy]').count(),1,tab+' missing YoY control');
      if(await qoq.count() && await qoq.isEnabled()) {
        await clickPressed(p,scope+' [data-comparison=qoq]');
        await clickPressed(p,scope+' [data-comparison=yoy]');
        (r.compared??=[]).push(tab);
      }
    }
  };
  for(const tab of [...tabs,...Object.keys(statements)]) {
    try{await sample(tab);}catch(e){r.errors.push('filings/'+tab+' '+clean(e));}
  }
}
async function verifyMix(p,r,expected) {
  const tabs=await p.locator('#mix [data-param=cv]:visible').evaluateAll(a=>a.map(x=>x.dataset.value));
  r.mix=tabs;
  if(expected.native.length)assert(tabs.includes('product'),'product mix missing');
  for(const mode of r.revenueModes) assert(tabs.includes(mode),'missing mix control '+mode);
  for(const tab of tabs){
    await clickPressed(p,'#mix [data-param=cv][data-value="'+tab+'"]');
    const rows=p.locator('#mix .ly-mixrow[data-key]');
    assert(await rows.count(),'empty mix '+tab);
    if(tab==='product'){
      const item=rows.nth((await rows.count())>1?1:0);
      r.mixPick=await item.getAttribute('data-key');
      await item.click();await selectDetail(p,r.mixPick);
    }
  }
}
async function verifyOtherTrends(p,r,expected) {
  const chart='#trend [data-draw=trend]';
  const modes=await p.locator('#trend [data-param=tv]:visible').evaluateAll(ns=>ns.map(n=>n.dataset.value));
  r.trendMode=[];
  for(const mode of r.revenueModes) assert(modes.includes(mode),'missing revenue trend control '+mode);
  for(const [mode,axis] of [['segment','segment'],['region','geography']]) {
    if(!modes.includes(mode)) continue;
    assert(expected.axes.includes(axis),'unexpected trend axis '+axis);
    await clickPressed(p,'#trend [data-param=tv][data-value='+mode+']');
    await p.locator(chart+'[data-axis='+mode+'] svg').waitFor();
    assert(await p.locator(chart+' svg :is(path,rect,line)').count(),'empty revenue trend '+mode);
    r.trendMode.push(mode);
  }
}
async function verifyGrowth(p,r) {
  const scope='#growth .ly-growth-revenue', host=p.locator(scope);
  if(!await host.count()) {
    assert(r.id==='lly'||(!r.growthPairs && r.modules.growth==='explained'),'missing growth chart or disclosure notice');
    return;
  }
  const sel=host.locator('select');
  const choices=await sel.evaluate(s=>Array.from(s.options,o=>o.value).filter(Boolean));
  assert.equal(choices.length,r.growthPairs,'missing periods for revenue growth');
  const old=await sel.inputValue(), period=choices.find(v=>v!==old)||old;
  assert(period,'no growth periods');
  if(period!==old) await sel.selectOption(period);
  await p.waitForFunction(({scope,period})=>document.querySelector(scope)?.dataset.period===period,{scope,period});
  await host.locator('svg').first().waitFor();
  const axes=await host.locator('[data-growth-axis]').evaluateAll(ns=>ns.map(n=>n.dataset.growthAxis));
  assert(axes.includes('income'),'revenue growth needs a consolidated comparison');
  for(const axis of axes) {
    await clickPressed(p,scope+' [data-growth-axis="'+axis+'"]');
    assert.equal(await host.getAttribute('data-period'),period,'growth period changed switching axis');
    assert(await host.locator('svg rect').count(),'empty growth axis '+axis);
    const source=host.locator('[data-growth-source]');
    assert.equal(await source.getAttribute('data-growth-source'),axis,'growth source mismatch');
    const target=axis==='income'?'statement':'filings';
    await source.click();
    await p.waitForFunction(({target,axis,period})=>{
      const state=new URLSearchParams(location.hash.slice(1)), box=document.getElementById(target);
      const strip=box.querySelector('[data-series]');
      return state.get('view')===target && state.get('report')===axis && state.get('detail')===period &&
        document.activeElement===box && box.querySelector('select.ly-report-period')?.value===period &&
        strip?.dataset.series===state.get('metric') && strip.getBoundingClientRect().width>0;
    },{target,axis,period});
  }
  r.growth={period,axes};
}
async function verifyHeat(p,r,expected) {
  const buttons=await p.locator('#heat button:enabled[data-param]:visible').evaluateAll(a=>a.map(x=>[x.dataset.param,x.dataset.value]));
  const available=(k,v)=>buttons.some(([a,b])=>a===k&&b===v);
  const toggle=async(k,v)=>{
    await clickPressed(p,'#heat [data-param="'+k+'"][data-value="'+v+'"]');
    r.heatModes.push(k+'='+v);
  };
  const select=p.locator('#ly-product-period');
  const options=await select.evaluate(s=>Array.from(s.options,o=>o.value));
  r.periods=options.length;
  const missing=expected.native.filter(v=>!options.includes(v));
  assert(!missing.length,'missing reported product periods '+missing.join(' '));
  if(available('hs','top'))await toggle('hs','top');
  if(available('hs','all'))await toggle('hs','all');
  const heat=p.locator('#heat [data-draw=heat] svg rect');
  const cells=async()=>heat.evaluateAll(a=>a.flatMap((x,i)=>{
    const css=getComputedStyle(x), box=x.getBoundingClientRect();
    return css.cursor==='pointer' && css.fill!=='none' && box.width>1 && box.height>1 ? [i] : [];
  }));
  await toggle('hm','yoy');
  r.yoyCells=(await cells()).length; // Can be zero if only one period was reported.
  await toggle('hm','rev');
  const periods=['y','h','q'].filter(v=>available('hg',v));
  assert(periods.length,'no active heatmap frequency');
  if(expected.native.some(x=>x.length===4))assert(periods.includes('y'),'missing FY view');
  if(expected.native.some(x=>x.length>4))assert(periods.includes('q'),'missing native period view');
  for(const freq of periods){
    await toggle('hg',freq);
    const byPeriod=await heat.evaluateAll(rects=>rects.reduce((count,node)=>{
      const period=node.dataset.period;
      if(period)count[period]=(count[period]||0)+1;
      return count;
    },{}));
    for(const period of expected.native.filter(x=>x.length===4 ? freq==='y' : x[4]==='H' && periods.includes('h') ? freq==='h' : freq==='q')){
      if(byPeriod[period]!==expected.rows[period])r.errors.push('CSV vs heat '+period+' '+expected.rows[period]+' / '+(byPeriod[period]||0));
    }
    // Redraw replaces the SVG. Locate and measure its cells in the same animation frame.
    const ready=await p.waitForFunction(()=>{
      const indices=Array.from(document.querySelectorAll('#heat [data-draw=heat] svg rect')).flatMap((x,i)=>{
        const box=x.getBoundingClientRect(), css=getComputedStyle(x);
        return x.dataset.period && css.cursor==='pointer' && css.fill!=='none' && box.width>1 && box.height>1 ? [i] : [];
      });
      return indices.length && indices;
    });
    const clickable=await ready.jsonValue();
    await ready.dispose();
    assert(clickable.length,'no revenue heatmap cells for '+freq);
    r.cells[freq]=clickable.length;
    const cell=heat.nth(clickable[Math.floor(clickable.length/3)]);
    await cell.hover();
    const tip=p.locator('#heat .ly-tip:visible');
    const title=await tip.locator('.ly-tip-head').innerText();
    const name=await cell.getAttribute('data-product'), period=await cell.getAttribute('data-period');
    assert(name,'missing tooltip name '+title);
    assert(cleanText(title).startsWith(cleanText(name)),'tooltip product mismatch');
    assert.match(await tip.innerText(),/收入[\s\S]*\d/,'tooltip amount');
    await cell.click();
    await selectDetail(p,name,period);
    const value=await select.inputValue();
    assert.equal(value.length===4, freq==='y', 'wrong period after cell click '+value);
    assert(title.includes(value.slice(0,4)), 'tooltip and period disagree '+title+' '+value);
    r.heatPick.push([name,value]);
  }
}
async function verifyTree(p,r){
  const leaves=p.locator('#tree [data-draw=tree] svg g[transform]');
  const ready=await p.waitForFunction(()=>{
    const choices=Array.from(document.querySelectorAll('#tree [data-draw=tree] svg g[transform]')).flatMap((x,i)=>{
      const box=x.querySelector(':scope > rect')?.getBoundingClientRect();
      return box && box.width>8 && box.height>8 && getComputedStyle(x).cursor==='pointer' ? [{i,size:box.width*box.height}] : [];
    });
    return choices.length && choices.sort((a,b)=>b.size-a.size);
  });
  const choices=await ready.jsonValue();
  await ready.dispose();
  assert(choices.length,'no clickable treemap rectangles');
  r.tiles=choices.length;
  const item=leaves.nth(choices[choices.length>1?1:0].i);
  await item.hover();
  const tip=await p.locator('#tree .ly-tip:visible .ly-tip-head').innerText();
  r.treePick=tip.split(' · ').slice(0,-1).join(' · ');
  assert(r.treePick,'missing treemap tooltip');
  await item.click();await selectDetail(p,r.treePick);
}
async function inspectDetails(p,r,expected) {
  const bs = p.locator('#balance .ly-nca');
  r.defaultPeriod=await p.locator('#ly-period').inputValue();
  assert.match(await bs.innerText(), /非流动资产明细/);
  r.assetItems = await bs.locator('.ly-nca-row').count();
  if (!r.assetItems) assert.match(await bs.innerText(), /尚无核对|本期缺少/);
  else {
    const data = await bs.locator('.ly-nca-row').evaluateAll(rows => rows.map(el=>[el.dataset.item, +el.dataset.amount, el.innerText]));
    assert(data.every(([k,n,t])=>k && Number.isFinite(n) && t.trim()),'asset label/value');
    const key=await bs.locator('.ly-nca-head').innerText();
    r.assetDate=key.match(/\d{4}-\d\d-\d\d/)?.[0];
    assert(r.assetDate,'missing asset date');
    const sum=data.reduce((s,x)=>s+x[1],0);
    const total=Number(key.match(/合计\s+([\d.,]+)/)[1].replaceAll(',',''));
    assert(Math.abs(sum-total)<=1.1,'asset reconciliation '+key+' / '+sum);
  }
  if (r.id==='azn') {
    assert(r.assetItems>=9);
    assert.match(await bs.innerText(),/商誉/);
    assert.match(await bs.innerText(),/递延所得税资产/);
    const labels=await p.locator('#balance [data-draw=bsbars] .ly-flowname:visible').allInnerTexts();
    for(const label of ['贸易及其他应付款','流动债务（含租赁）','长期债务（含租赁）']) {
      assert(labels.some(s=>s.startsWith(label)),'missing balance label '+label);
    }
    assert.match(await p.locator('#cashflow [data-draw=buyLabel]:visible').innerText(),/员工福利信托购股/);
  }
  const events=p.locator('#events tbody tr[data-key]');
  r.events=Number((await p.locator('#events [data-ev-count]').innerText()).match(/\d+/)?.[0]);
  assert(r.events,'no event entries');
  assert.match(await events.first().locator('a').first().getAttribute('href'),/^https?:/);
  const before=await p.locator('#events [data-ev-count]').innerText();
  const dates=await events.first().locator('td').first().innerText();
  const search=p.locator('#events .ly-ev-find');
  await search.fill(r.id==='azn'?'AZD-9291':dates.slice(0,10));
  await p.waitForFunction(()=>document.querySelector('#events tbody tr[data-key]'));
  if(r.id==='azn')assert.match(await events.first().innerText(),/Tagrisso/i);
  await p.locator('#events [data-ev-clear]').click();
  await p.waitForFunction(t=>document.querySelector('#events [data-ev-count]').innerText===t,before);
  const linked=p.locator('#events tbody tr[data-key][data-linked]');
  if(await linked.count()){
    // On narrow screens the period is in the date cell, and tapping the row selects it.
    const jump=linked.first().locator('td:nth-child(2) button:visible, td:first-child .ly-ev-mobile:visible');
    const target=await jump.innerText();
    await jump.click();
    await p.waitForFunction(t=>document.querySelector('#ly-product-period')?.value===t || document.querySelector('#ly-period')?.value===t ||
      document.querySelector('#events tr.ly-hl td:nth-child(2)')?.innerText.includes(t),target);
    r.eventPeriod=target;
  }
}
async function verifyAssetTrend(p,r) {
  const latest=p.locator('#overview .ly-latest');
  if(await latest.isVisible())await latest.click();
  await p.waitForFunction(period=>document.querySelector('#ly-period').value===period,r.defaultPeriod);
  const bs=p.locator('#balance .ly-nca');
  let date=r.assetDate;
  if(!date){
    const nearest=p.locator('#balance [data-draw=bsbars] button').filter({hasText:'期末数据'});
    if(await nearest.count()){
      const target=(await nearest.innerText()).match(/\d{4}-\d\d-\d\d/)[0];
      await nearest.click();
      await bs.locator('.ly-nca-head').filter({hasText:target}).waitFor();
    }
    const fallback=bs.locator('button.ly-btn');
    if(await fallback.count())await fallback.click();
    else if(!await bs.locator('.ly-nca-row').count())return;
    await bs.locator('.ly-nca-row').first().waitFor();
    date=r.assetFallbackDate=(await bs.locator('.ly-nca-head').innerText()).match(/\d{4}-\d\d-\d\d/)[0];
  }
  await bs.locator('.ly-nca-head').filter({hasText:date}).waitFor();
  const rows=bs.locator('.ly-nca-row');
  const keys=await rows.evaluateAll(nodes=>nodes.map(n=>n.dataset.item));
  assert(keys.length,'missing noncurrent assets after returning to latest period');
  const series=new Set();
  for(const [index,key] of keys.entries()) {
    // Two source lines may share a category and even the same translated name.
    if(index && keys.indexOf(key)===keys.lastIndexOf(key)) continue;
    const {label,metric}=await verifyAssetRow(p,rows.nth(index),date);
    assert(metric&&!series.has(metric),'two noncurrent asset rows share a chart '+label);
    series.add(metric);
    if(!index)r.assetTrend=label;
  }
  r.assetDrilldowns=series.size;
}
async function verifyAssetRow(p,row,date) {
  const button=row.locator('button.ly-slink');
  const label=await button.evaluate(el=>el.firstChild.textContent.trim());
  const value=Number(await row.getAttribute('data-amount'));
  await button.click();
  const host=p.locator('#balance-statement'), stat=host.locator('.ly-report-stat');
  await p.waitForFunction(()=>document.activeElement?.id==='balance-statement');
  await stat.locator('.ly-kpi-label').filter({hasText:label}).waitFor();
  const selected=host.locator('select.ly-report-period option:checked');
  assert((await selected.textContent()).includes(date),'wrong asset date '+label);
  const bar=host.locator('[data-series] [data-period][data-amount][aria-pressed=true]');
  assert.equal(await bar.getAttribute('data-period'),await selected.getAttribute('value'),'asset period');
  assert(Math.abs(Number(await bar.getAttribute('data-amount'))-value)<1e-6,'asset chart value '+label);
  const shown=(await stat.locator('.ly-kpi-num').innerText()).replaceAll(',','');
  const digits=shown.split('.')[1]?.length||0;
  assert.match(await stat.locator('.ly-kpi-unit').innerText(),/^亿/);
  assert(Math.abs(Number(shown)-value/100)<=0.5*10**(-digits)+1e-8,'asset displayed value '+label);
  return {label,metric:await host.locator('[data-series]').getAttribute('data-series')};
}
async function inspectMap(p,r,expected){
  const tiles=p.locator('#tree svg g[role=button]');
  const measurements=await tiles.evaluateAll(nodes=>nodes.map(n=>{
    const rect=n.querySelector('rect').getBoundingClientRect(), label=n.querySelector('.ly-tree-label'), value=n.querySelector('.ly-tree-value');
    return label?.textContent && /\d/.test(value?.textContent||'') && label.getBoundingClientRect().width<=rect.width+1 && value.getBoundingClientRect().width<=rect.width+1;
  }));
  assert(measurements.length&&measurements.every(Boolean),'blank/overflow product tiles');
  const all=p.locator('#tree button[data-product]');
  const period=await p.locator('#ly-product-period').inputValue();
  assert.equal(await p.locator('#tree select').first().inputValue(),period);
  if(expected.rows[period])assert.equal(await all.count(),expected.rows[period]);
  const last=all.last(), name=await last.getAttribute('data-product');
  await last.click();await selectDetail(p,name,period);
  const group=p.locator('#tree select').last();
  if(await group.locator('option').count()>2){
    await group.selectOption({index:1});
    assert(await all.count());
    await group.selectOption({index:0});
  }
  r.labelCount=measurements.length;
}

async function runOne(ctx,id) {
  const r={id,modules:{},filingPoints:{},reportMetrics:{},heatModes:[],heatPick:[],cells:{},errors:[],warnings:[]};
  const log=(key,x)=>{if(r[key].length<15)r[key].push(clean(x));};
  const attempt=async(label,fn)=>{try{await fn();}catch(e){log('errors',label+' '+clean(e));}};
  const expected=readExpected(id);
  const p=await ctx.newPage();p.setDefaultTimeout(6500);
  p.on('pageerror',e=>log('errors','JavaScript '+e));
  p.on('crash',()=>log('errors','page crash'));
  p.on('response',x=>{if(x.status()>=400)log(x.url().includes('favicon.ico')?'warnings':'errors',x.status()+' '+x.url());});
  p.on('requestfailed',x=>log(x.failure()?.errorText==='net::ERR_ABORTED'?'warnings':'errors',x.failure()?.errorText+' '+x.url()));
  p.on('console',x=>{if(x.type()==='error'&&!x.text().includes('Failed to load resource'))log('errors',x.text());});
  try {
    const url=htmlURL('c/'+id+'/');
    const response=await p.goto(url,{waitUntil:'domcontentloaded',timeout:25000});
    assert.equal(response?.status(),200,url);
    assert.equal(new URL(p.url()).pathname,new URL(url).pathname,'unexpected redirect');
    await p.locator('#trend svg, #trend [data-draw=trend] p').first().waitFor();
    Object.assign(r,await p.evaluate(()=>{
      const one=s=>document.querySelector(s), visible=x=>!!x&&!!x.getClientRects().length&&getComputedStyle(x).visibility!=='hidden';
      const modules={};
      const ids=['overview','kpis','trend','mix','filings','flow','balance','balance-trend','balance-statement','cashflow',
                 'funds','market','growth','heat','tree','product','statement','events','notes'];
      const probes={overview:'#ly-year option',kpis:'.ly-kpi-num',mix:'.ly-mixrow[data-key]',filings:'[data-report-link]',
        flow:'[data-draw=flow] .ly-flowrow .ly-num',balance:'[data-draw=bsbars] .ly-bsrow:has(.ly-flowseg)',
        statement:'[data-draw=stmt] button[data-metric]',events:'[data-draw=erows] tr','balance-statement':'[data-draw=bsstmt] button[data-metric]',
        funds:'[data-draw=fdnum]',market:'[data-draw=mknum]',notes:'dd'};
      for(const key of ids){
        const block=one('#'+key);
        if(!visible(block)){modules[key]='absent';continue;}
        if(visible(block.querySelector('.ly-absent'))){modules[key]='explained';continue;}
        const items=Array.from(block.querySelectorAll(probes[key]||'svg'));
        if(items.some(x=>x.tagName.toLowerCase()==='svg'?visible(x)&&x.querySelector('path,rect,circle,line,text'):x.textContent.trim()))modules[key]='ok';
        else if(Array.from(block.querySelectorAll('[data-draw], .ly-absent')).some(x=>visible(x)&&/暂无|尚无|无法|未收录|尚未收录|未披露|没有|缺少|无对应|无可用/.test(x.innerText)))modules[key]='explained';
        else modules[key]='empty';
      }
      // Some raw breakdowns have a different scope from consolidated revenue.
      // The trend and mix switches cover only periods that reconcile to that total.
      const profile=window.__COMPANY__||{};
      const revenueModes=Object.keys(profile.revenue_axes||{}).filter(axis=>axis==='segment'||axis==='geography')
        .map(axis=>axis==='geography'?'region':axis);
      return {modules,revenueModes,growthPairs:profile.revenue_pairs?.length||0,
        title:document.title,width:document.documentElement.scrollWidth,svg:document.querySelectorAll('svg').length};
    }));
    for(const [k,v] of Object.entries(r.modules)) {
      if(v==='empty'||v==='absent'&& !['funds','market','cashflow'].includes(k))log('errors',k+' '+v);
    }
    const moduleCount=await p.locator('.ly-module-grid button').count();
    if(moduleCount!==16)log('errors','module navigation '+moduleCount);
    if(r.width>width+1)log('errors','initial overflow '+r.width);
    if(!r.svg)log('errors','no rendered chart');
    for(const k of ['heat','tree','product']){
      const wanted=expected.native.length?'ok':'explained';
      if(r.modules[k]!==wanted)log('errors',k+' '+r.modules[k]+' expected '+wanted);
    }
    await attempt('detail',()=>inspectDetails(p,r,expected));
    await attempt('filings',()=>verifyFilings(p,r,expected));
    await attempt('mix',()=>verifyMix(p,r,expected));
    if(expected.native.length){
      await attempt('heat',()=>verifyHeat(p,r,expected));
      await attempt('tree',()=>verifyTree(p,r));
      await attempt('map',()=>inspectMap(p,r,expected));
      await attempt('names',async()=>{
        const field=p.locator('.ly-drug-search');
        await field.waitFor();
        const example={lly:['LY-3298176',['Mounjaro','Zepbound']],azn:['ＡＺＤ９２９１',['Tagrisso']],mrk:['MK-3475',['Keytruda']],nvo:['司美格鲁肽',['Ozempic','Rybelsus','Wegovy']]}[id];
        if(!example)return;
        await field.fill(example[0]);
        const buttons=p.locator('.ly-drug-results button');
        const names=(await buttons.allTextContents()).map(t=>t.split(' · ')[0]);
        assert.deepEqual(names.slice().sort(),example[1].slice().sort());
        await buttons.first().click();
        await selectDetail(p,names[0]);
        assert(await p.locator('.ly-drug-names a').count()>1);
        r.aliases=names;
      });
    }
    await attempt('trend',()=>verifyOtherTrends(p,r,expected));
    await attempt('growth',()=>verifyGrowth(p,r));
    await attempt('asset trend',()=>verifyAssetTrend(p,r));
    const final=await p.evaluate(()=>({error:document.querySelector('#dash-errors')?.textContent.trim(),
      bad:document.body.innerText.match(/\b(?:undefined|NaN|Infinity)\b/)?.[0],width:document.documentElement.scrollWidth}));
    if(final.error||final.bad||final.width>width+1)log('errors',JSON.stringify(final));
  }catch(e){log('errors',e);}finally{await p.close().catch(()=>{});}
  results.push(r);out('COMPANY',r);
}
(async()=>{
  out('START',{base,rev,width,workers,active:active.length,tested:companies.length});
  const b=await chromium.launch({executablePath:process.env.CHROME||undefined,headless:true,timeout:25000});
  try {
    const ctx=await b.newContext({viewport:{width,height:875},locale:'zh-CN',serviceWorkers:'block',reducedMotion:'reduce'});
    const home=await ctx.newPage();
    try {
      const resp=await home.goto(htmlURL(''),{waitUntil:'domcontentloaded',timeout:25000});
      assert.equal(resp?.status(),200,'home');
      const links=await home.locator('a.hm-live[id^=co-]').evaluateAll(a=>Object.fromEntries(a.map(x=>[x.id.slice(3),x.href])));
      for(const c of companies)if(links[c.id]!==new URL('c/'+c.id+'/',base).href)fatal.push('home link '+c.id);
    }catch(e){fatal.push(clean(e));}finally{await home.close();}
    let next=0;
    await Promise.all(Array.from({length:workers},async()=>{while(next<companies.length)await runOne(ctx,companies[next++].id);}));
    await ctx.close();
  }finally{await b.close();}
  const totals={}, interactions={};
  for(const r of results){
    for(const [k,v] of Object.entries(r.modules))record(totals[k]||={},v,1);
    for(const t of Object.keys(r.filingPoints))record(interactions,'report_'+t,1);
    for(const tab of (r.compared||[]))record(interactions,'compare_'+tab,1);
    for(const axis of (r.trendMode||[]))record(interactions,'trend_'+axis,1);
    if(r.growth)record(interactions,'growth_source',1);
    if(r.assetTrend)record(interactions,'asset_trend',1);
    if(r.assetDrilldowns)record(interactions,'asset_drilldowns',r.assetDrilldowns);
    if(r.mixPick)record(interactions,'mix_product',1);
    if(r.treePick)record(interactions,'tree',1);
    for(const [name,value] of r.heatPick)record(interactions,'heat_'+(value[4]||'FY'),1);
    for(const mode of r.heatModes)record(interactions,mode,1);
  }
  const failed=results.filter(r=>r.errors.length).map(({id,errors})=>({id,errors}));
  out('RESULT',{tested:results.length,passed:results.length-failed.length,totals,interactions,fatal,failed,seconds:Math.round((Date.now()-start)/1000)});
  if(fatal.length||failed.length||results.length!==companies.length)process.exitCode=1;
})().catch(e=>{console.error(e);process.exitCode=1;}).finally(()=>clearTimeout(timeout));
