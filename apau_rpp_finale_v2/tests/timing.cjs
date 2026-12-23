const fs=require('fs'),path=require('path'),assert=require('node:assert/strict'),{pathToFileURL,fileURLToPath}=require('url'),{chromium}=require('playwright');
const root=path.resolve(__dirname,'..'),dir=path.resolve(root,'review/timing');
const url=pathToFileURL(path.resolve(dir,'index.html')).href;
const out=path.join(root,'tmp/web_checks');fs.mkdirSync(out,{recursive:true});
const read=(p)=>JSON.parse(fs.readFileSync(p,'utf8').replace(/^\ufeff/,''));
const check=async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.EDGE_BINARY||'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',args:['--mute-audio','--disable-background-networking','--no-first-run']});
 try{
  const context=await browser.newContext({offline:true,viewport:{width:1390,height:970}});
  const page=await context.newPage();
  page.setDefaultTimeout(5500);
  const report={rolls:0,layers:0,items:0,audio_sources:0,locations:0,errors:[],network:[],representative_starts:[]};
  page.on('pageerror',x=>report.errors.push(x.message));
  page.on('request',r=>{if(!r.url().startsWith('file:'))report.network.push(r.url())});
  await page.goto(url);
  assert.equal(await page.inputValue('#choose'),'r03-a17');
  assert.equal(await page.locator('#choose option').count(),9);
  await page.screenshot({path:path.join(out,'timing.png')});
  await page.click('#next');assert.equal(await page.inputValue('#choose'),'r03-a20');
  await page.click('#prev');assert.equal(await page.inputValue('#choose'),'r03-a17');
  await page.locator('#scan').press('ArrowRight');
  assert.equal(await page.inputValue('#scan'),'5');
  await page.click('#restore');assert.equal(await page.inputValue('#scan'),'0');
  await page.click('#onset',{position:{x:88,y:45}});assert(+await page.inputValue('#scan')<0);
  await page.selectOption('#filter','all');
  const keys=await page.locator('#choose option').evaluateAll(ls=>ls.map(el=>el.value));
  assert.equal(keys.length,64);
  const profiles=read(path.join(dir,'profiles.json'));
  const sources=new Set();
  const timesToTest=new Set(['r01-a03','r02-a11','r03-a17','r03-a20','r04-a02','r05-a11','r06-a03']);
  for(let key of keys){
   await page.selectOption('#choose',key);
   const [t,k]=key.split('-');
   const source=read(path.join(root,'tasks',t,'private/source_check.json')).reels.find(f=>f.roll===k);
   const want=source.events.flatMap(g=>Object.entries(g.values).filter(([name])=>['time','begin','start','last','end','next','down','anchor'].includes(name)).map(([,val])=>val));
   if(key==='r05-a11')want.push(read(path.join(dir,'responses.json')).groups[1].onset);
   want.sort((a,b)=>a-b);
   const data=await page.evaluate(()=>({layers:Object.keys(selected().data),times:selected().positions.map(x=>x[1]),buttons:document.querySelectorAll('#jumps button').length,src:player.src,proof:document.getElementById('proof').href,prompt:document.getElementById('prompt').href}));
   assert.deepEqual(data.times,want);assert.equal(want.length,data.buttons);report.locations+=data.buttons;
   assert(data.proof.endsWith('tasks/'+t+'/private/index.html#go='+k));assert(data.prompt.endsWith('docs/prompts/'+t+'.html'));
   if(timesToTest.has(key)){
    await page.waitForFunction(()=>player.readyState>=1);
    await page.locator('#jumps button').first().click();
    await page.waitForFunction(()=>!player.paused&&player.currentTime>0);
    const cur=await page.evaluate(()=>{player.pause();return player.currentTime});
    assert(Math.abs(cur-Math.max(0,want[0]-1.5))<.7,key+' playback '+cur);
    report.representative_starts.push(key);
   }
   report.items+=source.events.length;
   for(const [i,part] of data.layers.entries()){
    if(i>0)await page.locator('#switches button').nth(i).click();
    await page.waitForFunction(()=>player.readyState>=1&&Math.abs(player.duration-selected().duration)<.004);
    const ui=await page.evaluate(()=>({name:layer,near:document.querySelector('#near').textContent,best:document.querySelector('#wide').textContent,tone:document.querySelector('#tone').textContent,
         src:player.src,hidden:document.querySelector('#onset').hidden,pitch:document.querySelector('#toneGroup').hidden,w:document.documentElement.scrollWidth,screen:window.innerWidth}));
    const fmt=n=>n===undefined?'—':(n>0?'+':'')+n+' ms';
    let expect=profiles[key+'-'+part];
    assert.equal(ui.name,part);assert.equal(ui.near,fmt(expect.onsets.near_ms));assert.equal(ui.best,fmt(expect.onsets.best_ms));
    assert.equal(ui.tone,fmt(expect.pitch.best_ms));assert.equal(ui.hidden,!expect.flux_curve.length);assert.equal(ui.pitch,!expect.pitch_curve.length);
    assert(fs.existsSync(fileURLToPath(ui.src)));sources.add(ui.src);
    assert(ui.w<=ui.screen+2);report.layers++;
   }
   report.rolls++;
  }
  report.audio_sources=sources.size;
  assert.equal(report.items,67);assert.equal(report.layers,99);assert.equal(report.audio_sources,82);
  await page.goto(url+'#r05-a11');await page.waitForFunction(()=>cur==='r05-a11');
  assert(await page.locator('#reply').isVisible());
  await page.locator('#reply').scrollIntoViewIfNeeded();await page.locator('#reply').screenshot({path:path.join(out,'responses.png')});
  await page.setViewportSize({width:375,height:830});
  for(const id of ['r05-a11','r03-a20','r04-a06','r06-a02']){
   await page.selectOption('#choose',id);
   if(await page.locator('#switches').isVisible())await page.locator('#switches button').last().click();
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),id);
   if(id==='r03-a20')await page.screenshot({path:path.join(out,'timing-mobile.png'),fullPage:true});
  }
  await page.selectOption('#choose','r03-a17');
  await page.click('#ab');assert(page.url().endsWith('priority.html#r03-a17'));
  await page.goBack();await page.waitForFunction(()=>cur==='r03-a17');
  await page.click('#proof');assert(page.url().endsWith('tasks/r03/private/index.html#go=a17'));
  assert(!report.errors.length&&!report.network.length);
  report.narrow_screen=true;
  report.status='PASS_TIMING_VIEWER';
  fs.writeFileSync(path.join(dir,'viewer.json'),JSON.stringify(report,null,2)+'\n');
  console.log(report);
 }finally{await browser.close()}
};
check().catch(e=>{console.error(e);process.exitCode=1});
