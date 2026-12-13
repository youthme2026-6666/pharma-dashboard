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
async function verifyFilings(p,r,expected) {
  const tabs = await p.locator('#filings [data-report]').evaluateAll(els=>els.map(x=>x.dataset.report));
  r.tabs=tabs;
  assert(tabs.includes('income') && tabs.includes('balance'),'missing standard financial tabs');
  for(const axis of expected.axes) assert(tabs.includes(axis),'missing filing tab '+axis);
  const sample=async tab=>{
    await clickPressed(p,'#filings [data-report="'+tab+'"]');
    const sel=p.locator('#filings select');
    const choices=await sel.evaluate(e=>Array.from(e.options,x=>x.value).filter(Boolean));
    assert(choices.length,'missing periods '+tab);
    // Cover the entire tab strip, plus a real period change on the income statement.
    if(!(await p.locator('#filings tbody tr').count()) || (tab==='income' && choices.length>1)){
      const old=await sel.inputValue();
      const period=choices.find(v=>v!==old)||old;
      await sel.selectOption(period);
      await p.waitForFunction(x=>document.querySelector('#filings b')?.innerText.includes(x),period);
      if(tab==='income')r.reportPeriod=period;
    }
    const values=await p.locator('#filings tbody tr td:nth-child(2)').allInnerTexts();
    assert(values.length,'empty '+tab+' filing');
    const {series,current} = await p.locator('#filings').evaluate(f=>({
      current:f.querySelector('select').value,
      series:Array.from(f.querySelectorAll('tbody [data-series]'),strip=>({
        selected:strip.querySelector('[aria-pressed=true]')?.dataset.period,
        rects:strip.querySelectorAll('[data-period][data-amount] .ly-filing-bar').length,
        width:strip.getBoundingClientRect().width
      }))
    }));
    assert.equal(series.length, values.length, 'every row needs history or a missing-data label');
    assert(series.some(x=>x.selected===current && x.rects && x.width>10),tab+' missing current period marker');
    assert(series.every(x=>!x.selected||x.selected===current),tab+' selected periods disagree');
    assert(values.some(x=>/\d/.test(x)),'no reported values in '+tab);
    const body=await p.locator('#filings .ly-filings').innerText();
    assert(body.includes('来源'),'missing provenance in '+tab);
    assert(!/\b(NaN|undefined|Infinity)\b/.test(body),'invalid cell in '+tab);
    r.filingRows[tab]=values.length;
  };
  for(const tab of tabs) {
    try{await sample(tab);}catch(e){r.errors.push('filings/'+tab+' '+clean(e));}
  }
}
async function verifyMix(p,r,expected) {
  const tabs=await p.locator('#mix [data-param=cv]').evaluateAll(a=>a.map(x=>x.dataset.value));
  r.mix=tabs;
  if(expected.native.length)assert(tabs.includes('product'),'product mix missing');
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
    await p.waitForFunction(()=>Array.from(document.querySelectorAll('#heat [data-draw=heat] svg rect[data-period]')).some(x=>x.getBoundingClientRect().width>1 && getComputedStyle(x).cursor==='pointer' && getComputedStyle(x).fill!=='none'));
    const clickable=await cells();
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
  await p.waitForFunction(()=>Array.from(document.querySelectorAll('#tree [data-draw=tree] svg g[transform]')).some(x=>{
    const box=x.querySelector(':scope > rect')?.getBoundingClientRect();
    return box&&box.width>8&&box.height>8&&getComputedStyle(x).cursor==='pointer';
  }));
  const choices=await leaves.evaluateAll(a=>a.flatMap((x,i)=>{
    const rect=x.querySelector(':scope > rect'), box=rect?.getBoundingClientRect();
    return box && box.width>8 && box.height>8 && getComputedStyle(x).cursor==='pointer' ? [{i,size:box.width*box.height}] : [];
  }).sort((a,b)=>b.size-a.size));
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
  assert.match(await bs.innerText(), /非流动资产明细/);
  r.assetItems = await bs.locator('.ly-nca-row').count();
  if (!r.assetItems) assert.match(await bs.innerText(), /尚无核对|本期缺少/);
  else {
    const data = await bs.locator('.ly-nca-row').evaluateAll(rows => rows.map(el=>[el.dataset.item, +el.dataset.amount, el.innerText]));
    assert(data.every(([k,n,t])=>k && Number.isFinite(n) && t.trim()),'asset label/value');
    const key=await bs.locator('.ly-nca-head').innerText();
    const sum=data.reduce((s,x)=>s+x[1],0);
    const total=Number(key.match(/合计\s+([\d.,]+)/)[1].replaceAll(',',''));
    assert(Math.abs(sum-total)<=1.1,'asset reconciliation '+key+' / '+sum);
  }
  if (r.id==='azn') {
    assert(r.assetItems>=9);
    assert.match(await bs.innerText(),/商誉/);
    assert.match(await bs.innerText(),/递延所得税资产/);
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
  const jump=p.locator('#events tbody tr[data-key] td:nth-child(2) button').first();
  if(await jump.count()){
    const target=await jump.innerText();
    await jump.click();
    await p.waitForFunction(t=>document.querySelector('#ly-product-period')?.value===t || document.querySelector('#ly-period')?.value===t ||
      document.querySelector('#events tr.ly-hl td:nth-child(2)')?.innerText.includes(t),target);
    r.eventPeriod=target;
  }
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
  const r={id,modules:{},filingRows:{},heatModes:[],heatPick:[],cells:{},errors:[],warnings:[]};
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
      const probes={overview:'#ly-year option',kpis:'.ly-kpi-num',mix:'.ly-mixrow[data-key]',filings:'tbody tr',
        flow:'[data-draw=flow] .ly-flowrow .ly-num',balance:'[data-draw=bsbars] .ly-bsrow:has(.ly-flowseg)',
        statement:'[data-draw=stmt] .ly-srow',events:'[data-draw=erows] tr','balance-statement':'[data-draw=bsstmt] .ly-srow',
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
      return {modules,title:document.title,width:document.documentElement.scrollWidth,svg:document.querySelectorAll('svg').length};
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
    for(const t of Object.keys(r.filingRows))record(interactions,'report_'+t,1);
    if(r.mixPick)record(interactions,'mix_product',1);
    if(r.treePick)record(interactions,'tree',1);
    for(const [name,value] of r.heatPick)record(interactions,'heat_'+(value[4]||'FY'),1);
    for(const mode of r.heatModes)record(interactions,mode,1);
  }
  const failed=results.filter(r=>r.errors.length).map(({id,errors})=>({id,errors}));
  out('RESULT',{tested:results.length,passed:results.length-failed.length,totals,interactions,fatal,failed,seconds:Math.round((Date.now()-start)/1000)});
  if(fatal.length||failed.length||results.length!==companies.length)process.exitCode=1;
})().catch(e=>{console.error(e);process.exitCode=1;}).finally(()=>clearTimeout(timeout));
