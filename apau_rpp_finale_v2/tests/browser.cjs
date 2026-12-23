// Headless regression for locally generated deliverables. No personal browser profile.
const {chromium}=require('playwright');
const path=require('path'),fs=require('fs'),assert=require('node:assert/strict'),{pathToFileURL}=require('url');
const root=path.resolve(__dirname,'..'),staging=path.join(root,'tmp','web_checks');
fs.mkdirSync(staging,{recursive:true});
const target=(...args)=>pathToFileURL(path.join(root,...args)).href;
const lookup=(...args)=>JSON.parse(fs.readFileSync(path.join(root,...args),'utf8'));
async function main(){
 const br=await chromium.launch({executablePath:process.env.EDGE_BINARY||'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',headless:true,args:['--mute-audio','--disable-background-networking','--no-first-run']});
 const results=[],errors=[],unwanted=[];
 const temp=fs.mkdtempSync(path.join(require('os').tmpdir(),'apau_webtest_'));
 const py=(script,argv)=>require('child_process').execFileSync(process.env.APAU_PYTHON||'python',['-I','-B','-X','utf8',script,...argv],{encoding:'utf8',cwd:temp,env:{...process.env,OPENBLAS_NUM_THREADS:'1'}});
 try{
 const ctx=await br.newContext({acceptDownloads:true,viewport:{width:1370,height:950},offline:true});
 const page=await ctx.newPage();page.setDefaultTimeout(9000);
 page.on('pageerror',x=>errors.push(x.message));
 page.on('request',x=>{if(!x.url().startsWith('file:')&&!x.url().startsWith('blob:'))unwanted.push(x.url().slice(0,80))});
 page.on('dialog',d=>d.accept());
 async function save(selector,name){const a=page.waitForEvent('download');await page.click(selector);const r=await a,p=path.join(staging,name);await r.saveAs(p);return p}
 async function snap(file){await page.screenshot({path:path.join(staging,file+'.png')})}
 async function go(url){await page.goto(url,{waitUntil:'load'});assert.equal(errors.length,0,JSON.stringify(errors));}
 for(const t of ['r01','r02','r03','r04','r05','r06','r07']){
   const j=lookup('tasks',t,'input','job.json');
   const data=lookup('tasks',t,'private','fixture','answer.json');
   await go(target('tasks',t,'input','index.html'));
   assert.equal(await page.locator('h1').innerText(),j.title);
   assert.equal(await page.locator('#tabs button').count(),j.reels.length);
   await page.waitForFunction(()=>stream.readyState>=1);
   if(['r01','r02','r05','r06'].includes(t))await snap(t+'-desk');
   await page.click('#play');await page.waitForFunction(()=>stream.currentTime>.07);await page.click('#play');
   await page.click('#zoom');await page.click('#zoom');assert.equal(await page.locator('#zoom').textContent(),'波形 16×');
   await page.click('#forth');await page.click('#left');await page.click('#forth');await page.click('#right');await page.click('#cycle');
   assert.equal(await page.evaluate(()=>loop),true);await page.click('#cycle');
   const ex=data.events[0];
   const edges=t==='r02'?[{start:.1,last:.3,end:.6},{start:.1,last:.56,end:.6},{start:.1,last:.29999,end:.6},{start:.1,last:.56001,end:.6}]:
     t==='r03'?[[1.38,2.34],[3.7,9.3],[1.38,6.98],[3.7,4.66],[1.37999,2.34],[3.70001,9.3],[1.38,2.33999],[3.7,9.30001]].map(([down,next])=>({begin:.9,beats:2,down,next})):[];
   if(edges.length){
     const decisions=await page.evaluate(([e,z])=>z.map(p=>{try{check([{...e,...p}]);return true}catch{return false}}),[ex,edges]);
     assert.deepEqual(decisions,edges.map((_,i)=>i<edges.length/2));
   }
   await page.locator('#tabs').getByText(ex.roll,{exact:true}).click();
   for(const key of j.fields){
     if(key==='roll')continue;
     const input=page.locator('#f_'+key);
     if(await input.evaluate(el=>el.tagName)==='SELECT')await input.selectOption(String(ex[key]));
     else await input.fill(String(ex[key]));
   }
   await page.click('#add');assert.equal(await page.evaluate(()=>events.length),1,await page.locator('#msg').textContent());
   const written=await save('#answer',t+'.json');assert.deepEqual(JSON.parse(fs.readFileSync(written,'utf8')), {task:t,events:[ex]});
   await page.fill('#note','工程自检草稿 · 不作听审证据');const notes=await save('#notes',t+'.md');assert(fs.readFileSync(notes,'utf8').includes('工程自检'));
   const draft=await save('#draft',t+'_draft.json');await page.getByText('移除',{exact:true}).click();
   await page.setInputFiles('#file',draft);await page.waitForFunction(()=>events.length===1);
   await page.setInputFiles('#file',path.join(root,'tasks',t,'private','fixture','answer.json'));
   await page.waitForFunction(n=>events.length===n,data.events.length);
   const dir=path.join(temp,t);fs.mkdirSync(dir);
   const sources=j.reels.flatMap(r=>r.files.map(f=>path.join(root,'tasks',t,'input','audio',f)));
   const here=path.join(root,'tasks',t);
   if(t!=='r03'&&t!=='r07'){
     const choose=page.waitForEvent('filechooser');
     await page.click('#bounce');const picker=await choose;
     await picker.setFiles(sources);
   }else await page.click('#bounce');
   await page.waitForFunction(()=>!document.querySelector('#savewave').hidden||document.querySelector('#workstate').textContent.includes('不匹配'),null,{timeout:40000});
   assert(await page.locator('#savewave').isVisible(),await page.locator('#workstate').textContent());
   await page.waitForFunction(()=>document.querySelector('#preview').readyState>=1);
   const wav=path.join(dir,j.wav);
   const supplied=page.waitForEvent('download');
   await page.click('#savewave');await (await supplied).saveAs(wav);
   fs.copyFileSync(path.join(here,'private','fixture','answer.json'),path.join(dir,'answer.json'));
   fs.copyFileSync(path.join(here,'private','fixture','notes.md'),path.join(dir,'notes.md'));
   const receipt=JSON.parse(py(path.join(here,'evaluate.py'),[dir]));
   assert.equal(receipt.status,'FIXTURE_ONLY');
   assert.equal(receipt.program_final_norm,100);assert.equal(receipt.final_score,null);
   assert(Math.abs((await page.locator('#preview').evaluate(a=>a.duration))*48000-receipt.audio.frames)<2);
   if(t==='r06'){
     await page.locator('#sources').getByText('合听',{exact:true}).click();
     await page.waitForFunction(()=>file==='mix'&&stream.readyState>=1);assert(Math.abs((await page.evaluate(()=>stream.duration))-30)<.001);
     await page.locator('#sources').getByText('s2',{exact:true}).click();
   }
   fs.unlinkSync(wav);
   await page.setViewportSize({width:390,height:820});
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+2),t+' overflow');
   assert(await page.evaluate(()=>Array.from(document.querySelectorAll('.pin')).every(b=>b.scrollWidth<=b.clientWidth+1)),t+' pin');
   if(t==='r05')await snap('mobile');
   await page.setViewportSize({width:1370,height:950});
   await go(target('tasks',t,'listener','index.html'));
   assert(await page.locator('#marks').isHidden());assert(await page.locator('#verdict').isVisible());
   assert.equal(await page.evaluate(()=>DATA.job.tau),undefined);
   await page.click('#answer');assert((await page.locator('#msg').textContent()).includes('代号'));
   await page.locator('#tabs button').last().click();await page.waitForFunction(()=>stream.readyState>=1);
   assert.equal(await page.evaluate(()=>current.id),j.reels.at(-1).id);
   assert(await page.locator('#print').isHidden());
   if(t==='r01'){
     for(const [q,r]of j.reels.entries()){
       await page.locator('#tabs button').nth(q).click();
       await page.fill('#note','仅做软件测试，无实际首听。');await page.selectOption('#verdict','uncertain');
     }
     await page.fill('#person','SOFTWARE-TEST-ONLY');await page.locator('#declaration').check();
     const event=page.waitForEvent('download');await page.click('#answer');const name=path.join(temp,'drytest.json');await (await event).saveAs(name);
     const x=JSON.parse(fs.readFileSync(name,'utf8'));assert.equal(x.reels.length,j.reels.length);assert.equal(x.kind,'FIRST_LISTEN_V2');assert.equal(x.events.length,0);fs.unlinkSync(name);
   }
   await go(target('tasks',t,'private','index.html'));
   await page.waitForFunction(()=>document.querySelector('audio').readyState>=1);
   if(t==='r02'||t==='r03')await snap(t+'-proof');
   for(let n=0;n<j.reels.length;n++){
      await page.locator('#tabs button').nth(n).click();
      await page.waitForFunction(()=>player.readyState>=1);
      assert(Math.abs(await page.evaluate(()=>player.duration)-j.reels[n].duration)<.001);
      if(await page.locator('#proof button').count()){
        await page.locator('#proof button').first().click();await page.waitForFunction(()=>!player.paused);
      }
      const len=await page.locator('#tracks button').count();
      for(let i=1;i<len;i++){
        await page.locator('#tracks button').nth(i).click();await page.waitForFunction(()=>player.readyState>=1);
        assert(Math.abs(await page.evaluate(()=>player.duration)-j.reels[n].duration)<.001);
      }
      await page.evaluate(()=>player.pause());
   }
   assert(!errors.length,JSON.stringify(errors));
   results.push({task:t,roles:3,edge_cases:edges.length,rolls:j.reels.length,exported:true,draft_reload:true,audio:true,review_switch:true,browser_print:receipt.audio,source_check:receipt.program_final_norm,human:false});
   console.log(t,'OK');
 }
 // Exercise the same unsigned HTML form templates with synthetic, nonpersistent data.
 const checks=[];
 const template=fs.readFileSync(path.join(root,'tasks','r01','private','judge.template.html'),'utf8');
 for(const kind of ['REFERENCE_REVIEW_V2','SUBMISSION_REVIEW_V2','ADJUDICATION_V2']){
   const ref=kind==='REFERENCE_REVIEW_V2';
   const sample={task:'software-test',kind,items:[{id:'test',info:'仅测试表单',votes:[{evidence:'软件测试'}]}],explanation:'本页不是实际复核',context:{binding:'test'},has_notes:false};
   if(!ref)sample.playback={audio:target('tasks','r01','input','audio','a01.wav'),paired:false,notes:'测试用文本',units:{test:{hint:'软件测试',times:[1.5],decisions:[]}}};
   const form=path.join(temp,'form.html');
   fs.writeFileSync(form,template.replace('@@PAYLOAD@@',JSON.stringify(sample)));
   await go(pathToFileURL(form).href);
   if(!ref){
     await page.waitForFunction(()=>document.querySelector('#listen').readyState>=1);
     await page.locator('.pins button').click();await page.waitForFunction(()=>document.querySelector('#listen').currentTime>1.5);
     assert(await page.locator('#T0').isDisabled());await page.selectOption('#A10','0.5');await page.selectOption('#A20','0');
   }else{
     await page.selectOption('#outcome0','revise');await page.selectOption('#outcome1','exclude');
     await page.fill('#memo1','仅做软件测试。');
   }
   await page.fill('#memo0','无真人听审内容。');await page.fill('#name','TEST-FORM-ONLY');await page.check('#declare');
   const downloaded=page.waitForEvent('download');await page.click('button[type=submit]');
   const filename=path.join(temp,'test-form.json');await (await downloaded).saveAs(filename);const record=JSON.parse(fs.readFileSync(filename,'utf8'));
   assert.equal(record.kind,kind);assert.equal(record.task,'software-test');assert.equal(record.decisions.length,1);
   if(!ref){assert.equal(record.decisions[0].A1,.5);assert.equal(record.decisions[0].T,0)}else assert.equal(record.outcome,'exclude');
   fs.unlinkSync(filename);checks.push(kind);
 }
 if(fs.existsSync(path.join(root,'index.html'))){
   await go(target('index.html'));await snap('home');
   assert.equal(await page.locator('.lines .line').count(),6);assert.equal(await page.locator('.research .line').count(),1);
   await page.waitForFunction(()=>tracks.every(a=>a.readyState>=1));
   await page.click('#reset');await page.click('#play');await page.waitForFunction(()=>stream.currentTime>4.7);
   await page.click('#cue');await page.waitForFunction(()=>mode===1&&!stream.paused&&stream.currentTime>4.7);
   await page.click('#play');await page.click('#dry');await page.waitForFunction(()=>mode===0&&stream.paused&&stream.currentTime>=4.6);
   await page.locator('#sample a').click();await page.waitForFunction(()=>document.querySelector('#eid')?.textContent.startsWith('a03'));await go(target('index.html'));
   await page.setViewportSize({width:412,height:830});
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+2),'home mobile overflow');
   await snap('mobile_home');
 }
 assert.deepEqual(unwanted,[]);
 fs.writeFileSync(path.join(root,'review','browser_checks.json'),JSON.stringify({results,errors,network:unwanted,forms:checks,home:fs.existsSync(path.join(root,'index.html'))},null,2));
 }finally{await br.close();if(path.basename(temp).startsWith('apau_webtest_')&&path.dirname(temp)===path.resolve(require('os').tmpdir()))fs.rmSync(temp,{recursive:true,force:true})}
}
main().catch(e=>{console.error(e);process.exitCode=1})
