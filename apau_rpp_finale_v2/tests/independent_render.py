"""Second implementation of the public production instructions. Never imports the official renderer."""
from pathlib import Path
import sys,json,math
import numpy as np
import soundfile as sf
RATE=48000
def f(x):return int(math.floor(x*RATE+.5))
def load(p):return json.loads(p.read_text('utf-8-sig'))
def fade(length):return np.arange(length,dtype=np.float64)/(length-1)
def beep(hz,sec,g,limit=None):
    n=f(sec) if limit is None else min(f(sec),limit)
    u=np.arange(n,dtype=float)
    return .5*(1.-np.cos(2*np.pi*u/(n-1)))*g*np.sin(2*np.pi*hz*u/RATE)
def sound(path,i=0,end=None):
    v,s=sf.read(path,start=i,stop=end,dtype='float64',always_2d=True)
    if s!=RATE:raise ValueError('source rate')
    return v
def run(inp,folder,subtype='FLOAT'):
    job=load(inp/'job.json')
    t=job['task']
    a=load(folder/'answer.json')
    files=inp/'audio'
    events=a['events']
    function=lambda k: f(k)
    plain=lambda r:files/(r+'.wav')
    with sf.SoundFile(folder/job['wav'],'w',samplerate=RATE,channels=2,subtype=subtype)as dst:
        count=0
        def append(v):
            nonlocal count
            if count and job['gap_s']:dst.write(np.zeros((f(job['gap_s']),2)))
            count+=1
            dst.write(v)
        if t=='r05':
            for h in job['pictures']:
                n=h['frames']*RATE//25
                z=next((e for e in events if e['slot']==h['id']),None)
                if not z:append(np.zeros((n,2)));continue
                i=z['in_sample']
                y=sound(plain(z['roll']),i,i+n)
                q=f(.001*z['fade_ms']);g=pow(10,z['gain_db']*.05)
                env=g*np.minimum(1,np.minimum(np.arange(n),np.arange(n-1,-1,-1))/(q-1))
                append(y*env[:,None])
            return
        for reel in job['reels']:
            r=reel['id'];n=f(reel['duration'])
            rows=sorted((e for e in events if e['roll']==r),key=lambda e:e.get('start',e.get('time',0)))
            if t in ('r01','r04'):
                for e in rows:
                    if t=='r01':
                        i=f(e['time'])-72000;j=i+192000
                    else:
                        i=f(e['start'])-9600;j=f(e['end'])+9600
                    append(sound(plain(r),i,j))
                continue
            out=np.zeros((n,2))
            def mark(ch,sec,fr,strength,width=.045,limit=None):
                start=f(sec);sig=beep(fr,width,strength,limit)
                out[start:start+len(sig),ch]+=sig
            def attenuate(y,u,v,db,fade_ms):
                i=f(u);j=f(v)
                q=f(fade_ms*.001)
                env=np.minimum(1,np.minimum(np.arange(j-i),np.arange(j-i-1,-1,-1))/(q-1))
                y[i:j]*=(1-env*(1-10.**(db/20.)))[:,None]
            if t=='r02':
                y=sound(plain(r))
                for e in rows:
                    attenuate(y,e['start'],e['end'],-9,15)
                    for k,time in enumerate([e['start'],e['last']]):
                        for role,strength in [('lead',.18),('harmony',.38)]:
                            hz=440*2.**((e[role][k]-9)/12)
                            mark(1,time,hz,strength,.18,f(e['end'])-f(time))
                out[:,0]=(y[:,0]+y[:,1])*.5
            if t=='r03':
                for e in rows:
                    for lo,hi,m,first in [('begin','down',e['beats'],1050),('down','next',4,1760)]:
                        for k in range(m):
                            at=e[lo]+(e[hi]-e[lo])*k/m
                            mark(0,at,first if not k else 720,.4)
                    mark(0,e['next'],1380,.4)
                out[:,1]=out[:,0]
            if t=='r06':
                for name in reel['files']:
                    y=sound(files/name)
                    for z in rows:
                        if name==r+'_'+z['stem']+'.wav':attenuate(y,z['start'],z['end'],z['gain_db'],z['fade_ms'])
                    out+=y
                out/=3
            if t=='r07':
                for e in rows:
                    for k,hz in zip(('cut1','cut2','cut3','cut4','release','coda'),(480,660,840,1020,1200,1500)):mark(0,e[k],hz,.22)
                    mark(1,e['host'],1870,.40)
            append(out)
        if not count:append(np.zeros((RATE,2)))
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))

