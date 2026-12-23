"""Official public renderer. Its inputs are ONLY the public job and the submitted edit decisions."""
from pathlib import Path
import argparse, json, math, sys, csv
import numpy as np
import soundfile as sf

FS=48000
class Invalid(ValueError):
    pass

def require(condition, reason):
    if not condition:raise Invalid(reason)

def strict(path):
    def pairs(items):
        d=dict(items)
        require(len(d)==len(items),'JSON 对象有同名字段')
        return d
    def bad(s):
        raise Invalid('非法数值 '+s)
    def safe(f):
        x=float(f)
        require(math.isfinite(x),'非有限数')
        return x
    return json.loads(Path(path).read_text('utf-8-sig'),object_pairs_hook=pairs,parse_constant=bad,parse_float=safe)

def number(v,a,b,desc,integer=False):
    require(type(v) in ((int,) if integer else (int,float)) and a<=v<=b, f'{desc} 须在 [{a}, {b}] 内'+('且为整数' if integer else ''))
    return v

def keyed(d,fields):
    require(type(d)==dict and set(d)==set(fields),f'字段集合应为 {list(fields)}')
def tag(t,choices,field):
    require(type(t)==str and t in choices,f'{field} 必须取自 {list(choices)}')
    return t

def ns(s):return math.floor(s*FS+.5)
def one_of(t):return {'r01':'card','r03':'roll','r05':'slot','r06':'id','r07':'roll'}.get(t)
def check(job,ans):
    t=job['task']
    keyed(ans,['task','events'])
    require(ans['task']==t,'任务号不符')
    ev=ans['events']
    require(type(ev)==list and len(ev)<=job['limit'],'events 应为数组且不得超过工单所列上限')
    durations={r['id']:r['duration'] for r in job['reels']}
    assign=one_of(t)
    unique=set()
    bands={}
    order={s['id']:i for i,s in enumerate(job.get('pictures',[]))}
    byid={s['id']:s['roll'] for s in job.get('hands',[])}
    for e in ev:
        keyed(e,job['fields'])
        r=tag(e['roll'],durations,'roll')
        d=durations[r]
        if t=='r01':
            tag(e['card'],[c['id'] for c in job['cards']],'card')
            number(e['time'],1.5,d-2.5,'time')
        if t in ['r02','r04','r06']:
            pad=.2 if t=='r04' else 0
            s=number(e['start'],pad,d-pad,'start')
            q=number(e['end'],pad,d-pad,'end')
            require(ns(q)-ns(s)>=ns(job['min_interval']),'区间过短或端点颠倒')
            k=(r,tag(e['stem'],('s1','s2','s3'),'stem') if t=='r06' else None)
            for lo,hi in bands.setdefault(k,[]):
                require(ns(q)<=ns(lo) or ns(s)>=ns(hi),'同卷同路区间重叠')
            bands[k].append((s,q))
        if t=='r02':
            require(type(e['pitches'])==list and len(e['pitches'])==4,'须填四个定音音级')
            for key in e['pitches']:number(key,0,11,'音级',True)
            for field in ('arm','last','follow'):
                number(e[field],0,d-.13,field)
            tag(e['side'],('out','in'),'side')
            number(e['harmony'],0,11,'和声音级',True)
            require(e['harmony']!=e['pitches'][1 if e['side']=='out' else 2],'和声必须与主线为不同音级')
            require(e['arm']+.05<=e['last']<e['start']<e['end'] and e['end']+.05<=e['follow'],'四个提示音的时序不符')
            for u,v in bands.setdefault((r,'cue'),[]):
                require(e['arm']>=v or e['follow']+.13<=u,'四击提示组不可叠压')
            bands[(r,'cue')].append((e['arm'],e['follow']+.13))
        if t=='r03':
            number(e['beats'],2,5,'beats',True)
            require(e['beats'] in (2,3,5),'非常规小节拍数只能是 2、3 或 5')
            for field in ('begin','down','next'):number(e[field],0,d-.06,field)
            b0=(e['down']-e['begin'])/e['beats']
            b1=(e['next']-e['down'])/4
            require(.24<=b0<=1.4 and .24<=b1<=1.4,'每个四分拍须在 0.24 到 1.40 秒之间')
        if t=='r05':
            idx=order[tag(e['slot'],order,'slot')]
            number(e['in_sample'],0,ns(d)-job['pictures'][idx]['frames']*1920,'in_sample',True)
            number(e['gain_db'],-6,6,'gain_db')
            number(e['fade_ms'],10,150,'fade_ms')
        if t=='r06':
            require(r==byid[tag(e['id'],byid,'id')],'交接号和卷号不符')
            number(e['gain_db'],-12,-6,'gain_db')
            number(e['fade_ms'],20,150,'fade_ms')
            require(2*ns(e['fade_ms']/1000)<=ns(e['end'])-ns(e['start']),'淡化超过片段')
        if t=='r07':
            for field in ('band','voice','release','coda','host'):number(e[field],0,d-.06,field)
            require(e['voice']<e['release'],'主唱末音起点须早于收音')
        if assign:
            require(e[assign] not in unique,'同一编号不能提交两个答案')
            unique.add(e[assign])
    if t=='r05':
        require(len(set(e['roll'] for e in ev))==len(ev),'每卷至多用一次')
    return sorted(ev,key=lambda e:(e['roll'],e.get('start',e.get('time',0)),e.get('id','')))

def read_audio(root,file):
    a,s=sf.read(root/'audio'/file,dtype='float32',always_2d=True)
    if s!=FS or a.shape[1]!=2 or not np.isfinite(a).all():raise RuntimeError('考生材料损坏')
    return a

def ramp(n):
    return np.linspace(0,1,n,dtype='float32')[:,None]
def tone(audio,sec,hz,strength=.4,channel=None):
    i=ns(sec)
    n=ns(.045)
    f=np.arange(n)/FS
    w=strength*np.sin(2*np.pi*f*hz)*np.hanning(n)
    if channel is None:audio[i:i+n]+=w[:,None]
    else:audio[i:i+n,channel]+=w

def join(parts,gap):
    if not parts:return np.zeros((FS,2),np.float32)
    pieces=[]
    for i,x in enumerate(parts):
        if i:pieces.append(np.zeros((ns(gap),2),np.float32))
        pieces.append(x)
    return np.concatenate(pieces,axis=0)

def make(root,job,ans):
    t=job['task']
    events=check(job,ans)
    parts=[]
    if t=='r05':
        clips={e['slot']:e for e in events}
        for slot in job['pictures']:
            n=slot['frames']*1920
            e=clips.get(slot['id'])
            if e is None:parts.append(np.zeros((n,2),np.float32));continue
            i=e['in_sample']
            x=read_audio(root,e['roll']+'.wav')[i:i+n].copy()
            x*=10**(e['gain_db']/20)
            k=ns(e['fade_ms']*.001)
            x[:k]*=ramp(k)
            x[-k:]*=ramp(k)[::-1]
            parts.append(x)
        return join(parts,0)
    for rec in job['reels']:
        r=rec['id'];n=ns(rec['duration'])
        rows=[e for e in events if e['roll']==r]
        if t in ('r01','r02','r04'):
            x=read_audio(root,r+'.wav')
            if t=='r02':
                w=ns(.015)
                for e in rows:
                    i=ns(e['start']);j=ns(e['end'])
                    x[i:i+w]*=ramp(w)[::-1]
                    x[i+w:j-w]=0
                    x[j-w:j]*=ramp(w)
                guide=np.zeros_like(x)
                guide[:,0]=x.mean(axis=1)
                for e in rows:
                    for j,field in enumerate(('arm','last','end','follow')):
                        i=ns(e[field])
                        w=min(ns(.13),n-i,ns(e[('arm','last','end','follow')[j+1]])-i if j<3 else n-i)
                        hz=440*2**((e['pitches'][j]-9)/12)
                        phase=2*np.pi*np.arange(w)/FS
                        wave=np.sin(hz*phase)
                        if j==(1 if e['side']=='out' else 2):
                            wave+=.85*np.sin(phase*440*2**((e['harmony']-9)/12))
                        guide[i:i+w,1]+=.32*wave*np.hanning(w)
                parts.append(guide)
            else:
                for e in rows:
                    if t=='r01':i=ns(e['time'])-ns(1.5);j=i+ns(4.)
                    else:i=ns(e['start'])-ns(.2);j=ns(e['end'])+ns(.2)
                    parts.append(x[i:j])
        if t=='r03':
            x=np.zeros((n,2),np.float32)
            for e in rows:
                for i in range(e['beats']):
                    tone(x,e['begin']+(e['down']-e['begin'])*i/e['beats'],1050 if i==0 else 720)
                for i in range(4):
                    tone(x,e['down']+(e['next']-e['down'])*i/4,1760 if i==0 else 720)
                tone(x,e['next'],1380)
            parts.append(x)
        if t=='r06':
            mix=np.zeros((n,2),np.float32)
            for stem in ('s1','s2','s3'):
                x=read_audio(root,r+'_'+stem+'.wav')
                for e in rows:
                    if stem!=e['stem']:continue
                    i=ns(e['start']);j=ns(e['end']);w=ns(e['fade_ms']*.001)
                    lo=10**(e['gain_db']/20)
                    f=1+(lo-1)*ramp(w)
                    x[i:i+w]*=f
                    x[i+w:j-w]*=lo
                    x[j-w:j]*=f[::-1]
                mix+=x/3
            parts.append(mix)
        if t=='r07':
            x=np.zeros((n,2),np.float32)
            for e in rows:
                for field,hz,ch in [('band',510,0),('voice',900,0),('release',1200,0),('coda',1500,0),('host',1870,1)]:
                    tone(x,e[field],hz,.22 if ch==0 else .4,ch)
            parts.append(x)
    return join(parts,job['gap_s'])

def main():
    cli=argparse.ArgumentParser(description='从答卷目录的 answer.json 导出对应成品。请另写 notes.md。')
    cli.add_argument('submission',type=Path)
    cli.add_argument('--float',action='store_true',help='使用 32 位浮点 WAV')
    args=cli.parse_args()
    root=Path(__file__).resolve().parent
    job=strict(root/'job.json')
    ans=strict(args.submission/'answer.json')
    audio=make(root,job,ans)
    require(np.max(np.abs(audio))<1,'存在削波风险，请调低片段增益')
    path=args.submission/job['wav']
    sf.write(path,audio,FS,subtype='FLOAT' if args.float else 'PCM_24')
    print(f'导出 {path.name}，{len(audio)} 帧采样，{len(audio)/FS:.4f} 秒')
if __name__=='__main__':
    try:main()
    except (OSError,ValueError) as e:
        print(str(e),file=sys.stderr)
        sys.exit(1)

