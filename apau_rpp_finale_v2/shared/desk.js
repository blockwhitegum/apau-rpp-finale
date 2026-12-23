'use strict';
const $=id=>document.getElementById(id),job=DATA.job,t=job.task,blind=DATA.role==='listener',reels=job.reels;
let current=reels[0],file='',editing=null,events=[],book={},loop=false,A=0,B=0,timer,stream=new Audio(),dirty=false,zoom=1,viewStart=0;
const names={time:'批注落点',card:'卡号',start:'起点',end:'终点',last:'末击起音',lead:'主唱首末',harmony:'伴唱首末',begin:'特别小节',beats:'拍数',down:'回四拍',next:'下一小节',slot:'镜头',in_sample:'源入点',gain_db:'增益 dB',fade_ms:'淡化 ms',id:'交接号',stem:'分组',cut1:'切镜一',cut2:'切镜二',cut3:'切镜三',cut4:'切镜四',release:'主唱收住',coda:'器乐末击',host:'开麦'};
const seconds=['start','end','time','last','begin','down','next','cut1','cut2','cut3','cut4','release','coda'];
const buttons=(parent,title,handler,cls='minor')=>{let el=document.createElement('button');el.textContent=title;el.className=cls;el.onclick=handler;parent.append(el);return el};
function label(parent,text,cls='',tag='span'){const e=document.createElement(tag);e.textContent=text;e.className=cls;parent.append(e);return e}
function say(s){$('msg').textContent=s;clearTimeout(timer);timer=setTimeout(()=>$('msg').textContent='',5200)}
function require(v,msg){if(!v)throw Error(msg)}
function guarded(fn){return (...a)=>{try{return fn(...a)}catch(e){say(e.message)}}}
const fresh=()=>({evidence:'',verdict:''});
for(const r of reels)book[r.id]=fresh();
$('title').textContent=job.title;
$('role').textContent=blind?'独立首听　/　逐卷登记':'答题工作台　/　离线';
$('stats').textContent=t.toUpperCase()+'　·　'+reels.length+' 卷　/　'+reels.reduce((v,r)=>v+r.duration,0)+' s';
$('intro').textContent=job.brief.split('\n\n')[0].replaceAll('**','');
$('instructions').textContent=(job.brief.split('\n\n').slice(1).join('\n\n')+'\n\n'+job.instructions).trim().replaceAll('**','');
$('criteria').textContent=DATA.criteria||'';
if(t==='r06')$('pinhelp').textContent='合听时请一次选中本题 audio 目录全部 WAV。';
if(t==='r05')$('pinhelp').textContent='先选镜头。点「换算」会将当前位置作为同步点，自动减去镜内偏移。';
$('shortnote').textContent=blind?'写下本卷的一处声音和时间。若有歧义请说明另一种听法。':job.review[0];
$('rules').open=job.brief.split('\n\n').length>1;
if(blind){
  $('candidate').hidden=$('notes').hidden=$('marks').hidden=true;
  $('personal').hidden=$('verdict').hidden=false;
  $('answer').textContent='封存首听记录';
  $('dtitle').textContent='独立封存';
}
function savepage(){book[current.id]={evidence:$('note').value,verdict:$('verdict').value}}
$('note').oninput=$('verdict').onchange=()=>{savepage();dirty=true;tabs()};
function guide(){
  const box=$('guide');box.replaceChildren();
  function item(tag,text,extra){
    const el=label(box,'','row','div');
    label(el,tag,'code');label(el,'　'+text);
    if(extra)label(el,extra,'muted','div');
  }
  const c=current.id;
  $('gtitle').textContent='本卷提示';
  if(t==='r01'){ $('gtitle').textContent='待找回的批注';job.cards.forEach(i=>item(i.id,'「'+i.memo+'」',i.cue))}
  if(t==='r02'){item(c,'只登记连续的独立和声段','首末两次分别填写主唱和伴唱音级。');item('音级','C　C♯　D　D♯　E　F　F♯　G　G♯　A　A♯　B','用 0 至 11。两个数之间用逗号分开。')}
  if(t==='r03')item(c,job.cues[reels.indexOf(current)],'若前后都是完整四拍，不填动作。');
  if(t==='r04')item(c,'先圈推拉动作再检查相邻间隔。','只填动作本身，导出器会补两端上下文。');
  if(t==='r05'){$('gtitle').textContent='锁画表　·　25 fps';job.pictures.forEach(i=>item(i.id,i.description,'首帧 '+i.frame+'　长度 '+i.frames+' 帧　同步 +'+i.sync_frame+' 帧'))}
  if(t==='r06')job.hands.filter(h=>h.roll===c).forEach(i=>item(i.id,i.bus+'　'+i.name,i.start+' '+i.end));
  if(t==='r07'){let it=job.tails.find(i=>i.roll===c);it.shots.forEach((s,k)=>item('0'+(k+1),s));item('尾声',it.coda)}
}
function tabs(){
  const box=$('tabs');box.replaceChildren();
  let done=0;
  for(const r of reels){
    const any=events.some(e=>e.roll===r.id);
    const filled=blind?Boolean(book[r.id].verdict&&book[r.id].evidence.trim()):any||book[r.id].evidence.trim()!=='';
    done+=Number(filled);
    buttons(box,r.id,()=>loadReel(r),(current===r?'active ':'')+(filled?'filled':''));
  }
  $('progress').textContent=done+' / '+reels.length+' 已记录';
  $('total').textContent='动作 '+events.length+'　/　上限 '+job.limit;
}
function seek(s){
  const target=Math.min(current.duration,Math.max(0,s));
  stream.currentTime=target;
  draw();
}
function updatePlay(){ $('play').textContent=stream.paused?'▶　播放':'Ⅱ　暂停'}
async function play(){try{await stream.play()}catch(e){say('请解压全部文件，并确认 audio 目录与本页在同一层。')}}
function playPause(){if(stream.paused)play();else stream.pause()}
function switchAudio(f,preserve=false){
  const pos=preserve?stream.currentTime:0,go=preserve&&!stream.paused;
  stream.pause();
  file=f;
  ++mixEpoch;stream.src=file==='mix'?previousSum:'audio/'+file;
  stream.playbackRate=Number($('speed').value);
  if(pos)seek(pos);
  if(go)play();
  $('sources').replaceChildren();
  if(current.files.length>1)current.files.forEach((f,i)=>buttons($('sources'),'s'+(i+1),()=>switchAudio(f,true),'minor '+(f===file?'lit':'')));
  if(current.files.length>1)buttons($('sources'),'合听',()=>needMedia(hearSum),'minor '+(file==='mix'?'lit':''));
  draw()
}
function loadReel(r,init=false){
  if(!init)savepage();
  current=r;zoom=1;viewStart=0;$('zoom').textContent='波形 1×';A=0;B=r.duration;loop=false;editing=null;
  $('note').value=book[r.id].evidence;$('verdict').value=book[r.id].verdict;
  $('duration').textContent='/ '+r.duration.toFixed(3)+' s　'+r.id;
  $('rowhint').textContent=r.id+'　·　'+(t==='r05'?'采样帧':'卷内秒数');
  $('notetitle').textContent=r.id+'　听辨记录';
  $('cycle').textContent='循环关';$('cycle').classList.remove('lit');
  switchAudio(r.files[0]);guide();inputs();showEvents();tabs()
}
const canvas=$('wave'),ctx=canvas.getContext('2d');
function draw(){
  const p=stream.currentTime||0,d=current.duration;
  $('elapsed').textContent=p.toFixed(3);
  $('range').textContent=A.toFixed(2)+' — '+B.toFixed(2);
  canvas.setAttribute('aria-valuenow',p.toFixed(3));canvas.setAttribute('aria-valuemax',d);
  const ratio=window.devicePixelRatio||1,w=canvas.clientWidth,h=canvas.clientHeight;
  if(!w||!h||!DATA.waves[file])return;
  if(canvas.width!==Math.round(w*ratio)||canvas.height!==Math.round(h*ratio)){canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio)}
  ctx.setTransform(ratio,0,0,ratio,0,0);ctx.clearRect(0,0,w,h);
  const span=d/zoom;
  if(p<viewStart||p>viewStart+span)viewStart=Math.min(d-span,Math.max(0,p-span*.2));
  const pix=time=>(time-viewStart)*w/span;
  if(loop){ctx.fillStyle='#2c5251';ctx.fillRect(pix(A),0,(B-A)*w/span,h-16)}
  let wave=DATA.waves[file],mid=(h-16)/2;
  ctx.font='11px Consolas, monospace';
  let step=span>30?5:span>14?2:span>6?1:span>2 ? .5 : .2;if(w<500)step*=2;
  for(let k=Math.ceil(viewStart/step)*step;k<viewStart+span;k+=step){
    ctx.fillStyle='#355857';ctx.fillRect(pix(k),0,1,h-17);
    ctx.fillStyle='#b1c7c1';ctx.fillText(Number(k.toFixed(1))+'s',pix(k)+2,h-2)
  }
  for(let i=0;i<w;i++){
    let high=0,level=0,idx=Math.floor((viewStart+i*span/w)*200),end=Math.min(wave[0].length,Math.ceil((viewStart+(i+1)*span/w)*200));
    for(let k=idx;k<end;k++){high=Math.max(high,wave[0][k]);level+=wave[1][k]}
    const peak=Math.max(.75,high/255*mid),rms=Math.min(peak,Math.max(.5,level/Math.max(1,end-idx)/255*mid*1.6));
    ctx.fillStyle=i<pix(p)?'#7d9b72':'#56817d';ctx.fillRect(i,mid-peak,1,peak*2);
    ctx.fillStyle=i<pix(p)?'#d2ee99':'#a0ccc1';ctx.fillRect(i,mid-rms,1,rms*2)
  }
  for(let e of events.filter(e=>e.roll===current.id)){
    for(let field of seconds.concat(['in_sample'])){
      if(e[field]==null)continue;
      ctx.fillStyle='#ffc282';ctx.fillRect(pix(field==='in_sample'?e[field]/48000:e[field]),0,1.4,h-16)
    }
  }
  ctx.fillStyle='#fff';ctx.fillRect(pix(p),0,1.5,h-14)
}
function tick(){if(stream.paused)return;if(loop&&stream.currentTime>=B)stream.currentTime=A;draw();requestAnimationFrame(tick)}
stream.onplay=()=>{updatePlay();tick()};stream.onpause=()=>{updatePlay();draw()};
stream.onended=()=>{if(loop){seek(A);play()}};
stream.onloadedmetadata=()=>{stream.playbackRate=Number($('speed').value);draw()};
stream.onerror=()=>say('音频加载失败，请先完整解压文件。');
canvas.onpointerdown=e=>{seek(viewStart+(e.clientX-canvas.getBoundingClientRect().left)*current.duration/(canvas.clientWidth*zoom))};
window.addEventListener('resize',draw);
$('zoom').onclick=()=>{zoom=zoom===16?1:zoom*4;const span=current.duration/zoom;viewStart=Math.min(current.duration-span,Math.max(0,stream.currentTime-span/2));$('zoom').textContent='波形 '+zoom+'×';draw()};
$('play').onclick=playPause;
$('back').onclick=()=>seek(stream.currentTime-.1);$('forth').onclick=()=>seek(stream.currentTime+.1);
$('left').onclick=()=>{A=stream.currentTime;if(B<=A+.05)B=current.duration;draw()};
$('right').onclick=()=>{B=stream.currentTime;if(A+.05>=B)A=0;draw()};
$('cycle').onclick=()=>{if(B-A<.05){say('循环右端须在左端之后');return}loop=!loop;$('cycle').textContent=loop?'循环开':'循环关';$('cycle').classList.toggle('lit',loop);if(loop)seek(A);draw()};
$('speed').onchange=()=>stream.playbackRate=Number($('speed').value);
window.addEventListener('keydown',e=>{
  if(/input|select|textarea|button|summary/i.test(e.target.tagName))return;
  if(e.code==='Space'){e.preventDefault();playPause()}
  if(e.code==='ArrowLeft'||e.code==='ArrowRight'){e.preventDefault();seek(stream.currentTime+(e.code==='ArrowRight'?1:-1)*(e.shiftKey ? .01 : .1))}
});
function inputs(existing={}){
  const box=$('fields');box.replaceChildren();
  $('add').textContent=editing===null?'添加到本卷':'保存修改';
  for(let key of job.fields){
    if(key==='roll')continue;
    let choices=key==='stem'?['s1','s2','s3']:key==='id'?job.hands.filter(z=>z.roll===current.id).map(z=>z.id):key==='card'?job.cards.map(z=>z.id):key==='slot'?job.pictures.map(z=>z.id):key==='beats'?[2,3,5,6]:null;
    const el=label(box,'','field','div');
    const lab=label(el,names[key]+' · '+key,'','label');
    lab.htmlFor='f_'+key;
    const row=label(el,'','flex','div'),inp=document.createElement(choices?'select':'input');row.append(inp);
    inp.id='f_'+key;
    if(choices){
      inp.add(new Option('选择',''));
      for(let c of choices)inp.add(new Option(String(c),String(c)));
    }else if(key==='lead'||key==='harmony')inp.placeholder='音级, 音级';
    else {inp.type='number';inp.step=key==='in_sample'?'1':'any'}
    const defaults={fade_ms:t==='r06'?60:30,gain_db:t==='r06'?-9:0};
    inp.value=existing[key]??defaults[key]??'';
    if(seconds.includes(key)||key==='in_sample')buttons(row,key==='in_sample'?'换算':'取点',guarded(()=>{
      let s=stream.currentTime;
      if(key==='in_sample'){
        let slot=job.pictures.find(a=>a.id===$('f_slot').value);
        require(slot,'请先选择镜头');s=Math.round(s*48000)-slot.sync_frame*1920;
        require(s>=0,'源卷前段长度不够')
      }
      inp.value=key==='in_sample'?s:s.toFixed(5);dirty=true;
    }),'pin');
  }
}
function check(rows){
  require(rows.length<=job.limit,'超出动作上限');
  const seen=new Set(),ids={r01:'card',r03:'roll',r05:'slot',r06:'id',r07:'roll'};
  for(const e of rows){
    const r=reels.find(q=>q.id===e.roll);require(r,'未知卷号');
    const d=r.duration;
    require(Object.keys(e).length===job.fields.length&&job.fields.every(k=>Object.hasOwn(e,k)),'字段有缺失或多余');
    for(let k of job.fields){
      if(['roll','id','slot','card','stem'].includes(k))continue;
      if(['lead','harmony'].includes(k))require(Array.isArray(e[k])&&e[k].length===2&&e[k].every(x=>Number.isInteger(x)&&x>=0&&x<=11),'音级应为两个 0 到 11 的整数');
      else require(Number.isFinite(e[k]),'请填入有效数值');
      if(seconds.includes(k))require(e[k]>=0&&e[k]<=d,'动作超出卷长')
    }
    if(ids[t]){let val=e[ids[t]];require(!seen.has(val),'该编号已登记。请编辑原记录。');seen.add(val)}
    if(e.start!=null){
      require(Math.round(48000*e.end)-Math.round(48000*e.start)>=Math.round(48000*job.min_interval),'区间过短或方向有误');
      for(let q of rows)if(q!==e&&e.roll===q.roll&&e.stem===q.stem)require(Math.round(48000*e.end)<=Math.round(48000*q.start)||Math.round(48000*q.end)<=Math.round(48000*e.start),'同一路上不能重叠');
    }
    if(t==='r01')require(job.cards.some(z=>z.id===e.card)&&e.time>=1.5&&e.time<=d-2.5,'请检查卡号或四秒留量');
    if(t==='r02')require(e.last>=e.start+.2-1e-9&&e.last<=e.end-.04+1e-9&&e.lead.every((x,i)=>x!==e.harmony[i]),'请检查末击位置与两组不同音级');
    if(t==='r03')require([2,3,5,6].includes(e.beats)&&e.next<=d-.06&&[(e.down-e.begin)/e.beats,(e.next-e.down)/4].every(x=>x>=.24-1e-9&&x<=1.4+1e-9),'拍数或相邻拍值不符合工单');
    if(t==='r04')require(e.start>=.2&&e.end<=d-.2,'原声上下文须留足 0.20 秒');
    if(t==='r05'){
      const pic=job.pictures.find(z=>z.id===e.slot);
      require(pic&&Number.isInteger(e.in_sample)&&e.in_sample>=0&&e.in_sample+pic.frames*1920<=d*48000,'请检查镜头与入点');
      require(e.gain_db>=-6&&e.gain_db<=6&&e.fade_ms>=10&&e.fade_ms<=150,'增益或淡化超出范围');
      require(rows.filter(q=>q.roll===e.roll).length===1,'每卷只能使用一次')
    }
    if(t==='r06')require(job.hands.some(h=>h.id===e.id&&e.roll===h.roll)&&['s1','s2','s3'].includes(e.stem)&&e.gain_db>=-12&&e.gain_db<=-6&&e.fade_ms>=20&&e.fade_ms<=150,'请检查交接号、分组或过渡');
    if(t==='r07')require([1,2,3].every(i=>e['cut'+(i+1)]-e['cut'+i]>=.099999999)&&job.fields.slice(1).every(k=>e[k]<=d-.06),'切镜应递增并相隔至少 0.1 秒，各提示须留卷尾空隙')
  }
}
function showEvents(){
  const box=$('events');box.replaceChildren();
  for(let [i,e] of events.entries()){
    if(e.roll!==current.id)continue;
    let el=label(box,'','row','div'),line=label(el,'','flex','div');
    const at=e.time??e.start??e.begin??e.cut1??e.in_sample/48000;
    buttons(line,'▷ '+at.toFixed(3)+' s',()=>{seek(at-.8);play()});
    label(line,e.card||e.slot||e.id||'','code');label(line,'','spacer');
    buttons(line,'编辑',()=>{editing=i;inputs(e)});
    buttons(line,'移除',()=>{expirePrint();events.splice(i,1);editing=null;dirty=true;inputs();showEvents();tabs()});
    label(el,Object.entries(e).filter(z=>z[0]!=='roll').map(z=>z[0]+' '+z[1]).join('　'),'mono muted','div')
  }
  if(!box.childElementCount)label(box,'本卷还没有登记动作。','muted');
  draw()
}
$('add').onclick=guarded(()=>{
  let e={roll:current.id};
  for(let key of job.fields.filter(k=>k!=='roll')){
    let raw=$('f_'+key).value.trim();require(raw!=='','请填写 '+key);
    e[key]=['id','stem','slot','card'].includes(key)?raw:['lead','harmony'].includes(key)?raw.split(/[，,\s]+/).map(Number):Number(raw)
  }
  let proposed=events.slice();
  if(editing===null)proposed.push(e);else proposed[editing]=e;
  check(proposed);expirePrint();events=proposed;editing=null;inputs();dirty=true;tabs();showEvents();say('动作已登记')
});
$('reset').onclick=()=>{editing=null;inputs()};
function download(filename,obj){
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([typeof obj==='string'?obj:JSON.stringify(obj,null,2)+'\n'],{type:typeof obj==='string'?'text/markdown;charset=utf-8':'application/json'}));
  a.download=filename;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}
$('draft').onclick=()=>{savepage();download(t+'_'+DATA.role+'_draft.json',{version:2,task:t,role:DATA.role,material_id:DATA.material_id,book,events});dirty=false;say('已请求下载进度文件')};
$('answer').onclick=guarded(()=>{
  savepage();check(events);
  if(!blind){download('answer.json',{task:t,events});return}
  let user=$('person').value.trim();
  require(user.length>=2&&user.length<=90&&$('declaration').checked,'请填入代号并确认独立首听');
  const answers=reels.map(r=>{
    const q=book[r.id],found=events.some(z=>z.roll===r.id);
    require(q.evidence.trim().length>=4&&q.evidence.length<=8000&&['uncertain',found?'events':'none'].includes(q.verdict),'请复查 '+r.id+' 的动作、结论与听辨依据');
    return {id:r.id,...q}
  });
  download(t+'_listen_'+user.replace(/[^\w\u4e00-\u9fff-]/g,'_')+'.json',{kind:'FIRST_LISTEN_V2',task:t,reviewer:user,material_id:DATA.material_id,created:new Date().toISOString(),independent:true,events,reels:answers});dirty=false
});
$('notes').onclick=()=>{savepage();if(!reels.some(r=>book[r.id].evidence.trim())){say('请先写下听辨记录。');return}download('notes.md','# '+t.toUpperCase()+'　听辨记录\n\n'+reels.filter(r=>book[r.id].evidence.trim()).map(r=>'## '+r.id+'\n\n'+book[r.id].evidence.trim()+'\n').join('\n'))};
$('file').onchange=async e=>{
  try{
    const f=e.target.files[0];if(!f)return;
    require(f.size<=1048576,'文件过大');const obj=JSON.parse((await f.text()).replace(/^\uFEFF/,''));
    require(obj.task===t&&Array.isArray(obj.events),'任务号或文件类型不符');
    if(blind||obj.role)require(obj.material_id===DATA.material_id&&obj.role===DATA.role&&obj.book,'请使用同版本、同用途的进度备份');
    check(obj.events);
    if(obj.book){
      require(reels.every(r=>typeof obj.book[r.id]?.evidence==='string'&&typeof obj.book[r.id]?.verdict==='string'),'缺少分卷记录')
    }
    if(dirty&&!confirm('当前进度有改动。确认恢复文件吗？'))return;
    expirePrint();events=obj.events;if(obj.book)book=obj.book;
    loadReel(current,true);dirty=false;say('已恢复 '+events.length+' 个动作')
  }catch(err){say(err.message)}
  finally{e.target.value=''}
};
window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue=''}});
@@WAVE@@
loadReel(current,true);
