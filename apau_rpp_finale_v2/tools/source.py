"""Read-only extraction for the selected REAPER projects. No dependency on legacy keys."""
from pathlib import Path
import os, re, json, math, hashlib, csv, collections, bisect, functools
from dataclasses import dataclass, asdict
import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parents[1]
LIB = Path(os.environ.get('RPP_LIBRARY',ROOT.parent/'apau_rpp_library')).resolve()
FS = 48000
def read(p):
    return json.loads(Path(p).read_text('utf-8-sig'))
def write(p,v):
    p=Path(p)
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n','utf8')
def csvfile(p,rows):
    p=Path(p)
    p.parent.mkdir(parents=True,exist_ok=True)
    rows=list(rows)
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(x for row in rows for x in row)))
        w.writeheader()
        w.writerows(rows)
def sha(p):
    with Path(p).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def ensure(b,msg):
    if not b: raise ValueError(msg)

CAT=read(LIB/'rpp_catalog.json')['projects']
def entry(code,branch=None):
    pool=[c for c in CAT if c['primary_project_file'] and
          (c['work_code']==code or c['work_code'].startswith(code+'-')) and
          (branch is None or c['batch']==branch or c['folder_relpath'].startswith(branch+'/'))]
    ensure(len(pool)==1,(code,branch,[p['folder_relpath'] for p in pool]))
    return pool[0]
@dataclass(frozen=True)
class Note:
    track:str
    t:float
    stop:float
    q:float
    qoff:float
    key:int
    vel:int
    line:int
    end_line:int
    item:int
    tick:int
@dataclass(frozen=True)
class Media:
    file:str
    track:str
    pos:float
    length:float
    soffs:float
    line:int
    pos_line:int
    off_line:int
    rate_line:int
    @property
    def offset(self):
        return self.pos-self.soffs

def sections(lines,token):
    out=[i for i,z in lines if z.startswith(token)]
    if not out: return []
    return [(i,[(j,s) for j,s in lines if j>i and j<k])
            for i,k in zip(out,out[1:]+[lines[-1][0]+1])]
def field(seg,k,default=None):
    for i,s in seg:
        if s.startswith(k+' '):return i,s[len(k)+1:].strip().strip('"')
    if default is not None:return 0,default
    raise ValueError((k,seg[:3]))
def num(seg,k,default=None):
    i,x=field(seg,k,default)
    return i,float(x.split()[0])

class Project:
    def __init__(self,code,branch=None,backup=False):
        info=self.info=entry(code,branch)
        self.code=code
        p=LIB/info['primary_project_file']
        if backup:
            p=p.with_suffix('.rpp-bak') if p.suffix=='.rpp' else p.with_suffix('.rpp.mid')
        self.p=p
        self.d=p.parent
        self.rhash=sha(p)
        ensure(backup or self.rhash==info['rpp_sha256'],f'Catalog hash changed {p.name}')
        ensure(info['apau_used_by']=='unused',f'prior use {code}')
        self.lines=p.read_text('utf8',errors='strict').splitlines()
        lines=list(enumerate(self.lines,1))
        t0=next(i for i,s in lines if s.startswith('  <TEMPOENVEX'))
        t1=next(i for i,s in lines if i>t0 and s=='  >')
        self.pts=[]
        self.sigs=[]
        self.qs=[]
        self.times=[]
        q=0.0
        for i,s in lines[t0:t1-1]:
            w=s.split()
            if not w or w[0]!='PT':continue
            t,b=float(w[1]),float(w[2])
            ensure(int(w[3])==1 and b>0,(code,'non-step or invalid tempo',s))
            if self.pts:q+=(t-self.times[-1])*self.pts[-1]['bpm']/60
            else:ensure(t==0.0,'tempo not from zero')
            point=dict(line=i,sec=t,bpm=b,qn=q)
            self.pts.append(point)
            self.qs.append(q)
            self.times.append(t)
            sig=int(w[4]) if len(w)>=5 else 0
            if sig:
                point.update(num=sig&65535,den=sig>>16)
                self.sigs.append(point)
        ensure(self.sigs and abs(self.sigs[0]['qn'])<1e-7,'no opening meter')
        self.media=[]
        self.tkm=[]
        items=[]
        for tr,chunk in sections(lines,'  <TRACK '):
            _,name=field(chunk,'    NAME','')
            tm=int(num(chunk,'    MUTESOLO','0')[1])
            for ii,seg in sections(chunk,'    <ITEM'):
                pf,pos=num(seg,'      POSITION')
                sfline,ofs=num(seg,'      SOFFS','0')
                lf,length=num(seg,'      LENGTH')
                rf,rate=num(seg,'      PLAYRATE')
                muted=int(num(seg,'      MUTE')[1])
                loop=int(num(seg,'      LOOP')[1])
                src_id,kind=field(seg,'      <SOURCE','')
                if kind=='MP3' or kind=='WAVE':
                    line,origin=field(seg,'        FILE')
                    file=origin.split('"')[0].replace('\\','/').split('/')[-1]
                    ensure(rate==1,(code,'media rate',rate))
                    self.media.append(Media(file,name,pos,length,ofs,line,pf,sfline,rf))
                for line,s in seg:
                    if s.startswith('      TKM '):
                        mt=re.match(r'\s+TKM\s+(\S+)\s+(.+?)\s+(\S+)\s+(\S+)$',s)
                        val=mt[2].strip('"')
                        if val:self.tkm.append(dict(track=name,text=val,item=ii,kind=kind,line=line,
                          pos=pos,soffs=ofs,source=float(mt[1]),project=pos+(float(mt[1])-ofs)/rate))
                if kind=='MIDI' and not tm and not muted:
                    items.append((name,ii,seg,pos,ofs,length,rate,loop))
        media=[m for m in self.media if m.file.lower().endswith('.mp3') and '_inst' not in m.file.lower() and m.file!='1.mp3']
        ensure(len(media)==1,(code,media))
        self.full=media[0]
        self.offset=self.full.offset
        self.audio=self.d/self.full.file
        if not self.audio.exists():
            choices=[f for f in self.d.glob('*.mp3') if '_inst' not in f.name and f.name!='1.mp3']
            ensure(len(choices)==1,(code,self.full.file))
            self.audio=choices[0]
        self.length=sf.info(self.audio).duration
        self.inst=next(self.d.rglob('*_inst.mp3'),None)
        for a in self.tkm:a['t']=a['project']-self.offset
        self.marks=[]
        for i,s in lines:
            if s.startswith('  MARKER '):
                m=re.match(r'\s+MARKER\s+\d+\s+(\S+)\s+(?:"([^"]*)"|(\S+))',s)
                self.marks.append(dict(line=i,t=float(m[1])-self.offset,qn=self.beat(float(m[1])),name=m[2] or m[3] or ''))
        self.notes=[]
        self.warnings=[]
        self.items={}
        for name,ii,seg,pos,ofs,length,rate,loop in items:
            if not any(re.match(r'        [Ee] \d+ 9',s) for i,s in seg):continue
            ensure(rate==1 and not loop and not any(s.startswith(('      SM ','      TAKE ')) for _,s in seg),(code,name,ii,'unsupported mapping'))
            _,hd=field(seg,'        HASDATA')
            ensure(hd.split()[2]=='QN',(code,name,hd))
            ppq=int(hd.split()[1])
            tick=0
            pending=collections.defaultdict(collections.deque)
            base=self.beat(pos-ofs)
            self.items[ii]=dict(name=name,pos=pos,soffs=ofs,length=length,ppq=ppq,base=base)
            for li,s in seg:
                if not s.startswith(('        E ','        e ','        Em ','        em ','        <X ','        <x ')):continue
                w=s.split()
                tick+=int(w[1])
                if len(w)<5 or w[0] not in ('E','e'): continue
                st=int(w[2],16)
                if st>>4 not in (8,9):continue
                pitch,vel=int(w[3],16),int(w[4],16)
                k=(st&15,pitch)
                if st>>4==9 and vel:
                    pending[k].append((tick,li,vel))
                elif pending[k]:
                    start,on,v=pending[k].popleft()
                    q0,q1=base+start/ppq,base+tick/ppq
                    ts,te=self.at(q0),self.at(q1)
                    if ts+self.offset<pos-1e-5 or ts+self.offset>=pos+length-1e-6:continue
                    self.notes.append(Note(name,ts,min(te,pos+length-self.offset),q0,q1,pitch,v,on,li,ii,start))
            if any(pending.values()):self.warnings.append([ii,'unpaired',sum(map(len,pending.values()))])
        self.notes.sort(key=lambda n:(n.t,n.line))
        self.tracks=sorted(set(n.track for n in self.notes))
    def beat(self,project_sec):
        j=max(0,bisect.bisect_right(self.times,project_sec+1e-10)-1)
        return self.qs[j]+(project_sec-self.times[j])*self.pts[j]['bpm']/60
    def at(self,q):
        j=max(0,bisect.bisect_right(self.qs,q+1e-9)-1)
        return self.times[j]+(q-self.qs[j])*60/self.pts[j]['bpm']-self.offset
    def select(self,pattern,a=-1e5,b=1e5):
        rx=re.compile(pattern,re.I)
        return [n for n in self.notes if a<=n.t<b and rx.search(n.track)]
    def bar_info(self,t):
        q=self.beat(t+self.offset)
        mt=next(x for x in self.sigs[::-1] if x['qn']<=q+1e-5)
        dur=4*mt['num']/mt['den']
        first=mt['qn']+dur*math.floor((q-mt['qn']+1e-5)/dur)
        return mt,first,dur
    def src_info(self):
        return dict(project=self.p.relative_to(LIB).as_posix(),rpp_sha256=self.rhash,
          media=self.audio.relative_to(LIB).as_posix(),audio_sha256=sha(self.audio),mapping=asdict(self.full),
          media_offset=self.offset,tempo=self.pts,markers=self.marks,warnings=self.warnings)
@functools.lru_cache(maxsize=16)
def project(code):
    return Project(code.split(':')[0], '2026(2)' if code=='379596' else None, code.endswith(':bak'))
def groups(notes,gap=1.0,heads=False):
    result=[]
    last=-1e9
    for n in notes:
        if n.t-last>gap+1e-7:result.append([])
        result[-1].append(n)
        last=n.t if heads else max(n.stop,last)
    return result

def get_audio(path,start=0.,end=None,rate=FS):
    s=sf.info(path).samplerate
    first=round(start*s)
    stop=sf.info(path).frames if end is None else round(end*s)
    ensure(0<=first<stop<=sf.info(path).frames,(path,first,stop))
    audio,_=sf.read(path,start=first,stop=stop,always_2d=True,dtype='float32')
    ensure(audio.shape==(stop-first,2),audio.shape)
    if s!=rate:
        g=math.gcd(s,rate)
        audio=signal.resample_poly(audio,rate//g,s//g,axis=0,window=('kaiser',9.0))
    return audio
def db(x):
    return float(10*np.log10(np.mean(np.square(x,dtype='float64'))+1e-15))
def clip(x,a,b,rate=FS):
    return x[max(0,round(a*rate)):round(b*rate)]

