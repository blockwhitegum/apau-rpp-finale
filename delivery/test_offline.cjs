// Exercise the extracted ZIP offline. No personal browser profile or external network.
"use strict";
const fs=require("node:fs");
const path=require("node:path");
const assert=require("node:assert/strict");
const crypto=require("node:crypto");
const {pathToFileURL,fileURLToPath}=require("node:url");
const {chromium}=require("playwright");
const base=path.resolve(process.argv[2]||".");
const out=process.argv[3] ? path.resolve(process.argv[3]) : null;
const project=path.join(base,"apau_rpp_finale_v2");
const roles=JSON.parse(fs.readFileSync(path.join(base,"delivery/roles.json"),"utf8"));
const source=pathToFileURL(path.join(base,"开始.html")).href;
async function digest(download){
  const stream=await download.createReadStream();
  const h=crypto.createHash("sha256");
  let bytes=0;
  for await(const buf of stream){h.update(buf);bytes+=buf.length;}
  return [h.digest("hex"),bytes];
}
async function run(){
  const browser=await chromium.launch({headless:true,executablePath:process.env.EDGE_BINARY||"C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
    args:["--mute-audio","--disable-background-networking","--no-first-run"]});
  const report={downloads:[],links:[],widths:[],blocked_missing_input:false,wrong_folder_rejected:false,errors:[],network:[]};
  if(out) fs.mkdirSync(out,{recursive:true});
  try {
    const ctx=await browser.newContext({offline:true,viewport:{width:1380,height:990},acceptDownloads:true});
    const page=await ctx.newPage();
    page.setDefaultTimeout(18000);
    page.on("pageerror",err=>report.errors.push(err.message));
    page.on("console",msg=>{if(msg.type()==="error") report.errors.push(msg.text().slice(0,250));});
    page.on("request",req=>{if(!/^(file|blob):/.test(req.url()))report.network.push(req.url());});
    await page.goto(source);
    assert.equal(await page.locator(".download").count(),6);
    const links=await page.locator("a").evaluateAll(ls=>ls.map(a=>a.href));
    for(const url of links){
      const dest=fileURLToPath(url);
      assert(fs.existsSync(dest),url);
      assert(!path.relative(base,dest).startsWith(".."));
      report.links.push(path.relative(base,dest).split(path.sep).join("/"));
    }
    for(const width of [1380,920,720,390,350,320]){
      await page.setViewportSize({width,height:width===1380?990:820});
      for(const role of ["listener","evaluator","input"]){
        await page.locator('label:has([value="'+role+'"]) span').click();
        assert.equal(await page.getAttribute("body","data-role"),role);
        assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1),String(width));
      }
      report.widths.push(width);
      if(out && (width===1380||width===390)){
        await page.evaluate(()=>scrollTo(0,0));
        await page.screenshot({path:path.join(out,"offline-"+width+".png"),fullPage:true});
      }
    }
    await page.setViewportSize({width:1380,height:990});
    await page.click('[data-task="r01"]');
    assert((await page.innerText("#status")).includes("先选择"));
    report.blocked_missing_input=true;
    await page.setInputFiles("#choose",path.join(project,"docs"));
    assert((await page.innerText("#status")).includes("没有找到"));
    report.wrong_folder_rejected=true;
    await page.setInputFiles("#choose",path.join(project,"tasks"));
    const details=await page.innerText("#status");
    console.log(details);
    assert(details.includes("读取"),details);
    for(const role of ["input","listener","evaluator"]){
      await page.locator('label:has([value="'+role+'"]) span').click();
      for(const item of roles.filter(r=>r.role===role)){
        const d=page.waitForEvent("download",{timeout:75000});
        await page.click('[data-task="'+item.task+'"]');
        const result=await Promise.race([d,page.waitForSelector("#status.error",{timeout:75000}).then(async()=>{throw new Error(await page.innerText("#status"));})]);
        assert.equal(result.suggestedFilename(),item.filename);
        const [hash,bytes]=await digest(result);
        assert.equal(hash,item.sha256);
        assert.equal(bytes,item.bytes);
        assert((await page.innerText("#status")).includes("一致"));
        await result.delete();
        report.downloads.push({filename:item.filename,sha256:hash,bytes});
        console.log("MATCH",item.filename,bytes);
      }
    }
    assert.equal(report.downloads.length,18);
    assert.equal(await page.locator('[data-task="r07"]').count(),0);
    const audition=page.locator('a[href$="priority.html"]');
    await audition.click();
    await page.waitForFunction(()=>typeof current!=="undefined"&&!waiting);
    assert(await page.locator("#clips button").count()>=2);
    await page.goto(source);
    await page.locator('a[href$="timing/index.html"]').click();
    await page.waitForFunction(()=>player.readyState>0);
    await page.locator("#jumps button").first().click();
    await page.waitForFunction(()=>!player.paused&&player.currentTime>0);
    report.playback=true;
    await page.goto(source);
    await page.click(".primary");
    await page.waitForSelector("h1");
    assert.equal(fileURLToPath(page.url()),path.join(project,"index.html"));
    assert.deepEqual(report.errors,[]);
    assert.deepEqual(report.network,[]);
    report.status="PASS_OFFLINE_CUSTODIAN";
    console.log(report.status,report.downloads.length,"downloads",report.links.length,"links");
  } finally {
    if(out) fs.writeFileSync(path.join(out,"browser.json"),JSON.stringify(report,null,2)+"\n");
    await browser.close();
  }
}
run().catch(err=>{console.error(err);process.exitCode=1});
