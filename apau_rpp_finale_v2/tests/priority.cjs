// Local-only UI smoke test. Exercise all original and aligned audio entries in the listening queue.
const {chromium}=require('playwright'),{pathToFileURL}=require('node:url'),path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..'),snap=path.join(root,'tmp','web_checks');
async function main(){
 const br=await chromium.launch({headless:true,executablePath:process.env.EDGE_BINARY||'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',args:['--mute-audio','--disable-background-networking','--no-first-run']});
 const errors=[],external=[],checked=[];
 fs.mkdirSync(snap,{recursive:true});
 try{
  const ctx=await br.newContext({viewport:{width:1370,height:940},offline:true});
  const page=await ctx.newPage();page.setDefaultTimeout(6500);
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if(!r.url().startsWith('file:')&&!r.url().startsWith('blob:'))external.push(r.url())});
  const wait=async()=>{await page.waitForFunction(()=>!waiting&&media.readyState>=1&&Math.abs(media.currentTime-clip.shift-point)<.03)};
  const width=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+2),'overflow');
  await page.goto(pathToFileURL(path.join(root,'index.html')).href);
  await page.locator('a[href="review/priority.html"]').click();
  const n=await page.locator('#nav button').count();assert.equal(n,17);
  for(let i=0;i<n;i++){
   if(i)await page.locator('#next').click();await page.waitForFunction(i=>index===i,i);
   await wait();
   const m=await page.locator('#clips button').count();
   await page.click('#play');await page.waitForFunction(()=>!media.paused&&media.currentTime-clip.shift>current.lo+.035);
   if(m>1){
    await page.locator('#clips button').last().click();
    await page.waitForFunction(()=>!waiting&&active&&!media.paused&&point>current.lo+.03);
   }
   await page.click('#play');assert(await page.evaluate(()=>media.paused));
   await page.click('#back');await wait();
   await page.locator('#points button').first().click();await page.waitForFunction(()=>active&&!media.paused);
   await page.click('#play');
   for(let k=0;k<m;k++){
    await page.locator('#clips button').nth(k).click();await wait();
    const result=await page.evaluate(()=>({shift:clip.shift,point,media:media.currentTime,dur:media.duration,stop:current.hi+clip.shift,error:media.error}));
    assert(!result.error&&Number.isFinite(result.dur)&&result.stop<=result.dur+.0001,JSON.stringify(result));
    assert(Math.abs(result.media-result.shift-result.point)<.012,'position');
   }
   await page.click('#back');
   if(i===1||i===9||i===13)await page.screenshot({path:path.join(snap,'priority-'+i+'.png')});
   if(i===1){
    await page.evaluate(()=>go(current.hi-.105));await page.click('#play');
    await page.waitForFunction(()=>active&&point<current.lo+.75);
    await page.click('#play');
    await page.click('#loop');await page.evaluate(()=>go(current.hi-.105));await page.click('#play');
    await page.waitForFunction(()=>!active&&media.paused&&point>current.hi-.1);
    await page.click('#loop');
   }
   await page.setViewportSize({width:390,height:835});await width();
   if(i===9)await page.screenshot({path:path.join(snap,'priority-mobile.png')});
   await page.setViewportSize({width:1370,height:940});await width();
   const q=await page.evaluate(()=>({id:current.id,reel:current.r,task:current.t,clips:current.clips.length}));
   checked.push(q);
  }
  await page.locator('#nav button').nth(9).click();await page.waitForFunction(()=>index===9);
  await page.reload();await wait();assert.equal(await page.evaluate(()=>index),9);
  await page.click('#more');await page.waitForFunction(()=>document.querySelector('#eid').textContent.includes('a06'));
  assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
  const out={status:'PASS_PRIORITY_AUDIO',checked,source_choices:checked.reduce((a,v)=>a+v.clips,0),original_clock:true,loop:true,desktop:true,mobile_width:true,errors,external,human:false};
  fs.writeFileSync(path.join(root,'review','priority_verified.json'),JSON.stringify(out,null,2)+'\n');
  console.log('PASS',checked.length,'items',out.source_choices,'audio choices, looping, original clock, direct links');
 }finally{await br.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
