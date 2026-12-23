/* Browser-side print. Runs against user-selected copies of the supplied WAVs.
   Uses a separate PCM implementation. No address outside the local folder is read. */
const localWavs=new Map(),rate=48000,Q=v=>Math.round(rate*v);
let priorPrint='',pendingRun=null,previousSum='',mixEpoch=0;
const ring=$('preview');
const pauseGame=()=>{if(ring&&!ring.paused)ring.pause()};
ring.onplay=()=>stream.pause();
stream.addEventListener('play',pauseGame);
function statusPrint(message){$('workstate').textContent=message}
function expirePrint(){
  if(!priorPrint)return;
  ring.pause();ring.removeAttribute('src');ring.hidden=true;
  URL.revokeObjectURL(priorPrint);priorPrint='';$('savewave').hidden=true;
  statusPrint('决策有改动，请重新生成成品。')
}
function chooseMedia(fn){
  pendingRun=fn;$('media').value='';$('media').click()
}
function needMedia(fn){
  if(localWavs.size===Object.keys(DATA.digests).length)return fn();
  chooseMedia(fn);
}
$('media').onchange=async event=>{
  try{
    const files=new Map(Array.from(event.target.files,f=>[f.name,f]));
    const errors=Object.keys(DATA.digests).filter(x=>!files.has(x));
    require(!errors.length,'请一次选中 audio 目录内的全部原卷，当前缺少 '+errors.slice(0,4).join('、'));
    const verified=[];
    for(const name of Object.keys(DATA.digests)){
      const buffer=await files.get(name).arrayBuffer();
      const digest=await crypto.subtle.digest('SHA-256',buffer);
      const sha=Array.from(new Uint8Array(digest),x=>x.toString(16).padStart(2,'0')).join('');
      require(sha===DATA.digests[name],'原卷不匹配，请选择本题随附的 '+name);
      verified.push([name,files.get(name)]);
    }
    for(const [n,f] of verified)localWavs.set(n,f);
    statusPrint('已经核对 '+localWavs.size+' 份本题原卷。文件只在本页使用。');
    const next=pendingRun;pendingRun=null;if(next)await next();
  }catch(e){say(e.message);statusPrint(e.message)}
}
async function pcm24(name){
  const b=new Uint8Array(await localWavs.get(name).arrayBuffer(),44);
  const x=new Float32Array(b.length/3);
  for(let k=0,n=0;k<b.length;k+=3,n++)x[n]=((b[k]<<8)|(b[k+1]<<16)|(b[k+2]<<24))/2147483648;
  return x;
}
function audioBlock(x){
  const z=new Uint8Array(x.length*3);
  for(let n=0,k=0;n<x.length;n++,k+=3){
    const a=x[n];if(!Number.isFinite(a)||Math.abs(a)>=1)throw Error('成品有削波或无效采样，请检查增益。');
    const v=Math.floor(a*8388608);
    z[k]=v;z[k+1]=v>>8;z[k+2]=v>>16
  }
  return z
}
function waveform(parts){
  const size=parts.reduce((c,p)=>c+p.byteLength,0);
  const head=new DataView(new ArrayBuffer(44));
  const s=(i,v)=>[...v].forEach((c,k)=>head.setUint8(i+k,c.charCodeAt(0)));
  const l=(i,v)=>head.setUint32(i,v,true),u=(i,v)=>head.setUint16(i,v,true);
  s(0,'RIFF');l(4,size+36);s(8,'WAVEfmt ');l(16,16);u(20,1);u(22,2);l(24,rate);l(28,6*rate);u(32,6);u(34,24);s(36,'data');l(40,size);
  return new Blob([head.buffer,...parts],{type:'audio/wav'})
}
function duck(x,e,db,ms){
  const a=Q(e.start),b=Q(e.end),d=Q(ms*.001),g=Math.pow(10,db/20);
  for(let k=a;k<b;k++){
    const fade=Math.min(1,(k-a)/(d-1),(b-k-1)/(d-1));
    const v=1+(g-1)*fade;x[2*k]*=v;x[2*k+1]*=v
  }
}
function pulse(x,s,hz,g=.4,ch=-1){
  let p=Q(s),n=Q(.045);
  for(let k=0;k<n;k++){
    const z=g*Math.sin(2*Math.PI*hz*k/rate)*(.5-.5*Math.cos(2*Math.PI*k/(n-1)));
    if(ch!==1)x[2*(p+k)]+=z;
    if(ch!==0)x[2*(p+k)+1]+=z
  }
}
async function buses(reel,rows=[]){
  const mix=new Float32Array(2*Q(reel.duration));
  for(let k=0;k<3;k++){
    const src=await pcm24(reel.files[k]);
    for(const e of rows)if(e.stem==='s'+(k+1))duck(src,e,e.gain_db,e.fade_ms);
    for(let n=0;n<src.length;n++)mix[n]+=src[n]/3;
  }
  return mix
}
async function hearSum(){
  const reel=current,jobId=++mixEpoch;
  const x=await buses(reel);
  if(current!==reel||jobId!==mixEpoch)return;
  const blob=waveform([audioBlock(x)]);
  if(previousSum)URL.revokeObjectURL(previousSum);
  previousSum=URL.createObjectURL(blob);
  let peak=[],rms=[],m=1e-6;
  for(let i=0;i<x.length;i+=480){
    let hi=0,p=0;
    for(let k=i;k<i+480;k++){hi=Math.max(hi,Math.abs(x[k]));p+=x[k]*x[k]}
    peak.push(hi);rms.push(Math.sqrt(p/480));m=Math.max(m,hi);
  }
  DATA.waves.mix=[peak,rms].map(b=>b.map(v=>Math.round(v*250/m)));
  switchAudio('mix',true)
}
async function printed(reel,rows){
  let x=new Float32Array(2*Q(reel.duration));
  if(t==='r06')return buses(reel,rows);
  if(t==='r02'){
    const voice=await pcm24(reel.files[0]);
    for(const e of rows){
      duck(voice,e,-9,15);
      for(let m=0;m<=1;m++){
        const off=Q(m?e.last:e.start),n=Math.min(Q(.18),Q(e.end)-off);
        const omega=pc=>2*Math.PI*440*Math.pow(2,(pc-9)/12)/rate;
        const lead=omega(e.lead[m]),choir=omega(e.harmony[m]);
        for(let k=0;k<n;k++){
          x[2*(off+k)+1]+=(.18*Math.sin(lead*k)+.38*Math.sin(choir*k))*(.5-.5*Math.cos(2*Math.PI*k/(n-1)));
        }
      }
    }
    for(let k=0;k<x.length;k+=2)x[k]=(voice[k]+voice[k+1])/2;
  }
  for(const e of rows){
    if(t==='r03'){
      for(let i=0;i<e.beats;i++)pulse(x,e.begin+(e.down-e.begin)*i/e.beats,i?720:1050);
      for(let i=0;i<4;i++)pulse(x,e.down+(e.next-e.down)*i/4,i?720:1760);
      pulse(x,e.next,1380)
    }
    if(t==='r07'){
      for(const [i,name]of ['cut1','cut2','cut3','cut4','release','coda'].entries())pulse(x,e[name],[480,660,840,1020,1200,1500][i],.22,0);
      pulse(x,e.host,1870,.4,1);
    }
  }
  return x
}
async function makePrint(rows){
  check(rows);
  const parts=[];
  function push(x){if(parts.length&&job.gap_s)parts.push(new Uint8Array(Q(job.gap_s)*6));parts.push(audioBlock(x))}
  if(t==='r05'){
    for(const s of job.pictures){
      const e=rows.find(r=>r.slot===s.id),n=s.frames*1920;
      if(!e){push(new Float32Array(n*2));continue}
      const start=e.in_sample,x=(await pcm24(e.roll+'.wav')).subarray(2*start,2*(start+n)),d=Q(e.fade_ms*.001),g=10**(e.gain_db/20);
      for(let i=0;i<n;i++){
        const f=g*Math.min(1,i/(d-1),(n-1-i)/(d-1));
        x[2*i]*=f;x[2*i+1]*=f;
      }
      push(x)
    }
  }else for(const r of reels){
    const items=rows.filter(e=>e.roll===r.id);
    if(t==='r01'||t==='r04'){
      if(!items.length)continue;
      const src=await pcm24(r.files[0]);
      items.sort((a,b)=>(a.time??a.start)-(b.time??b.start));
      for(const e of items){
        const i=t==='r01'?Q(e.time)-72000:Q(e.start)-9600;
        const j=t==='r01'?i+192000:Q(e.end)+9600;
        push(src.subarray(2*i,2*j))
      }
    }else push(await printed(r,items))
  }
  if(!parts.length)push(new Float32Array(2*rate));
  return waveform(parts)
}
async function preparePrint(){
  const text=JSON.stringify(events);
  try{
    $('bounce').disabled=true;statusPrint('正在本机生成成品…');
    await new Promise(r=>requestAnimationFrame(r));
    const audio=await makePrint(JSON.parse(text));
    require(text===JSON.stringify(events),'清单已更新，请重新生成。');
    expirePrint();priorPrint=URL.createObjectURL(audio);ring.src=priorPrint;ring.hidden=false;
    $('savewave').hidden=false;$('savewave').textContent='下载 '+job.wav;
    statusPrint('48 kHz　·　24 位立体声　·　'+((audio.size-44)/288000).toFixed(3)+' 秒。确认试听后，提交 WAV、清单和说明。')
  }catch(e){say(e.message);statusPrint(e.message)}
  finally{$('bounce').disabled=false}
}
$('bounce').onclick=()=>['r03','r07'].includes(t)||events.length===0&&['r01','r04','r05'].includes(t)?preparePrint():needMedia(preparePrint);
$('savewave').onclick=()=>{
  if(!priorPrint)return;
  let a=document.createElement('a');a.href=priorPrint;a.download=job.wav;document.body.append(a);a.click();a.remove();
};
if(blind)$('print').hidden=true;
else if(['r03','r07'].includes(t))$('mediahint').textContent='从已登记的动作生成独立提示音，原声不混入。试听前请调低音量。';
