// Exercise every article as a local file and test the links to the real workbench.
const fs=require('fs'),path=require('path'),assert=require('node:assert/strict'),{pathToFileURL,fileURLToPath}=require('url'),{chromium}=require('playwright');
const root=path.resolve(__dirname,'..'),target=(name)=>pathToFileURL(path.resolve(root,name)).href;
const pageNames=['guide.html',...fs.readdirSync(path.resolve(root,'docs')).filter(s=>s.endsWith('.html')).map(s=>'docs/'+s),...Array.from({length:7},(_,k)=>'docs/prompts/r0'+(k+1)+'.html')];
const out=path.resolve(root,'tmp','web_checks');fs.mkdirSync(out,{recursive:true});
async function main(){
 const browser=await chromium.launch({headless:true,executablePath:process.env.EDGE_BINARY||'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',args:['--mute-audio','--disable-background-networking','--no-first-run']});
 const report={pages:[],network:[],errors:[],tested_links:0,adjacent_project_sources:0};
 try{
  const context=await browser.newContext({offline:true,viewport:{width:1370,height:940}});
  const page=await context.newPage();
  page.on('pageerror',x=>report.errors.push(x.message));
  page.on('request',r=>{if(!r.url().startsWith('file:')&&!r.url().startsWith('blob:'))report.network.push(r.url())});
  for(const name of pageNames){
   await page.goto(target(name));
   await page.setViewportSize({width:1370,height:940});
   assert.equal(await page.locator('h1').count(),1,name);const title=await page.locator('h1').innerText();assert(title.length>3,name);
   const links=await page.locator('a').evaluateAll(els=>els.map(e=>e.href));
   for(let link of links){
     const url=new URL(link);assert.equal(url.protocol,'file:',link);
     const abs=fileURLToPath(url);if (!abs.startsWith(root))report.adjacent_project_sources++;
     if(!['final_checks.json','readable.json'].some(n=>abs===path.resolve(root,'review',n)))assert(fs.existsSync(abs),abs);
     if(url.hash.startsWith('#p'))assert.equal(await page.locator(url.hash).count(),1);
     report.tested_links++;
   }
   if(name==='guide.html'||name.includes('压测与'))await page.screenshot({path:path.resolve(out,name==='guide.html'?'guide.png':'diagnostics.png')});
   await page.setViewportSize({width:375,height:840});
   const scroll=await page.evaluate(()=>({screen:window.innerWidth,width:document.documentElement.scrollWidth,
      titles:[...document.querySelectorAll('h2')].length,nav:[...document.querySelectorAll('nav a')].length}));
   assert(scroll.width<=scroll.screen+2,name+' '+JSON.stringify(scroll));assert(scroll.titles===scroll.nav&&(scroll.nav>0||name==='docs/撤题留档.html'),name);
   if(name==='guide.html')await page.screenshot({path:path.resolve(out,'mobile-guide.png')});
   if(scroll.nav){await page.locator('nav a').last().click();assert(page.url().endsWith('#p'+scroll.nav),name);}
   if(name.startsWith('docs/prompts/')){
     await page.locator('.jump').first().click();await page.waitForFunction(()=>typeof DATA!=='undefined'&&DATA.role==='input');
     assert(title.includes(await page.locator('h1').innerText()));
   }
   report.pages.push({name,title,sections:scroll.titles,links:links.length});
  }
  await page.goto(target('index.html'));await page.click('a[href="guide.html"]');assert.equal(await page.locator('h1').count(),1);
  await page.locator('a[href$="priority.html#r03-a03"]').first().click();
  await page.waitForFunction(()=>typeof current!=='undefined'&&current.id==='a03'&&!waiting);
  assert.equal(await page.locator('#clips button').count(),3);
  await page.locator('#clips button').last().click();await page.waitForFunction(()=>!waiting&&clip.url.includes('_script.wav'));
  await page.click('#brief');assert((await page.locator('h1').innerText()).includes('R03'));
  assert(!report.network.length&&!report.errors.length,JSON.stringify(report));
  report.status='PASS_OFFLINE_GUIDES';
  fs.writeFileSync(path.resolve(root,'review/readable.json'),JSON.stringify(report,null,2)+'\n');
  assert(fs.existsSync(path.resolve(root,'review/readable.json')));
  console.log(pageNames.length,'pages',report.tested_links,'links',report.adjacent_project_sources,'in prior project');
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
