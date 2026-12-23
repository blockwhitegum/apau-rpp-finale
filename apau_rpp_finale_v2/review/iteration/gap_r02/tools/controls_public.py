"""Audio-only decision controls. This file accepts ONE candidate directory, not an evaluator.
Optional inference receives only the candidate PCM. No session filenames, marker times or answers.
The author has seen the benchmark; these are diagnostics, not an independent model trial.
"""
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import signal, ndimage as ndi
from scipy.optimize import linear_sum_assignment
import sys,json,argparse,hashlib,math,itertools
FPS=50
def frames(t):return round(t*FPS)
def ma(x,t=.12):
    return ndi.uniform_filter1d(np.asarray(x,float),max(1,frames(t)),mode='nearest')
def z(x):
    x=np.asarray(x,float);return (x-np.median(x))/(np.std(x)+1e-6)
def delta(x,t=.48):
    x=ma(x,t)
    k=frames(t*.5)
    return x[np.minimum(np.arange(len(x))+k,len(x)-1)]-x[np.maximum(np.arange(len(x))-k,0)]
def db(x):return 10*np.log10(np.maximum(x,1e-10))
def runs(mask):
    return np.flatnonzero(np.diff(np.r_[False,mask,False])).reshape(-1,2)
def feat(path):
    x,s=sf.read(path,dtype='float32',always_2d=True)
    assert s==48000
    n=round(len(x)*FPS/s)
    x=signal.resample_poly(x,1,2,axis=0)
    def mags(a):
        w=np.lib.stride_tricks.sliding_window_view(np.pad(a,(960,960)),1920)[::480][:n]
        return np.abs(np.fft.rfft(w*np.hanning(1920).astype('float32'),2048)).astype('float32')
    m=mags(x.mean(axis=1)); y=mags((x[:,0]-x[:,1])/2)
    f=np.fft.rfftfreq(2048,1/24000)
    def band(x,lo,hi):return x[:,(f>=lo)&(f<hi)]
    def power(lo,hi,stereo=False):return db(np.sum(band(m,lo,hi)**2,axis=1)+(np.sum(band(y,lo,hi)**2,axis=1) if stereo else 0))
    fr={}
    fr['level']=power(20,11400,True)
    fr['low']=power(35,130)
    fr['mid']=power(180,1800)
    fr['air']=power(4500,11500)
    fr['presence']=power(1500,4500)
    fr['side']=db(np.sum(band(y,170,4800)**2,axis=1))
    fr['center']=power(170,4800)-fr['side']
    fr['centroid']=m@f/(m.sum(1)+.0001)
    fr['flux']=np.maximum(np.diff(np.sqrt(m),axis=0,prepend=m[0:1]),0).mean(1)
    fr['frac']=fr['air']-fr['level']
    vm=band(m,175,950);vs=band(y,175,950)
    fr['tone']=db(np.max(vm,1)**2)-db(np.mean(vm**2,1))
    fr['clear']=db(np.max(np.maximum(vm-vs,0),1)**2)-fr['side']
    fr['peak']=np.argmax(vm,1)
    fi=band(m,3500,11000)
    fr['flat']=np.log(fi+.001).mean(1)-np.log(fi.mean(1)+.001)
    fr['voice']=power(250,3200)-fr['level']+.55*fr['center']+.4*fr['tone']
    e=np.diff(np.hstack([np.zeros((n,1)),np.cumsum(m*m,axis=1)] )[:,np.clip(np.rint(np.geomspace(4,950,33)).astype(int),0,1025)],axis=1)
    F=np.sqrt(np.maximum(e,0));F/=np.linalg.norm(F,axis=1)[:,None]+.001
    for seconds in [.42,1.2,2.8]:
        k=frames(seconds)//2
        B=ndi.uniform_filter1d(F,2*k,axis=0)
        v=np.linalg.norm(B[np.minimum(np.arange(n)+k,n-1)]-B[np.maximum(np.arange(n)-k,0)],axis=1)
        fr['nov'+str(seconds)]=v
    fr['repeat']=np.zeros(n)
    # Repeated local timbre, using no candidate-with-answer comparison.
    pooled=ndi.uniform_filter1d(F,10,axis=0)[::5]
    C=pooled@pooled.T
    u=np.arange(len(C));C[np.abs(u[:,None]-u)<18]=0
    fr['repeat']=np.repeat(C.max(1),5)[:n]
    # Foreground after nearest-neighbor background estimate.
    nn=np.argpartition(C,-10,axis=1)[:,-10:]
    background=np.median(m[::5][nn],axis=1)
    residual=np.maximum(m-.85*np.repeat(background,5,axis=0)[:n],0)
    fr['fore']=db(np.sum(band(residual,180,3400)**2,axis=1))-fr['side']
    fr['d']=n/FPS
    return fr

def ml(path,cache,tid):
    if not cache:return None
    h=hashlib.sha256(path.read_bytes()).hexdigest()
    dst=cache/(tid+'_'+path.stem+'_'+h[:12]+'.npz')
    if not dst.is_file():return None
    q=np.load(dst,allow_pickle=False)
    if str(q['source_hash'])!=h:raise RuntimeError('PCM hash mismatch')
    n=int(q['sr'])//FPS
    def features(a):
        b=np.pad(a,(0,(-len(a))%n)).reshape(-1,n)
        rms=db((b*b).mean(1))
        flux=np.maximum(np.diff(abs(np.fft.rfft(b,axis=1)),axis=0,prepend=np.zeros((1,n//2+1))),0).sum(1)
        return rms,flux
    out={}
    for tag in ['vocals','drums','bass','other']:
        out[tag],out[tag+'_flux']=features(q[tag])
    # A crude pitch estimator uses harmonic summation, with explicit octave equivalence.
    a=q['vocals']
    w=int(q['sr']*.12)
    data=np.lib.stride_tricks.sliding_window_view(np.pad(a,(0,w)),w)[::n]
    spec=np.abs(np.fft.rfft(data*np.hanning(w).astype('float32'),4096))
    h=ndi.maximum_filter1d(spec,3,axis=1)
    tones=np.arange(40,84)
    freqs=(440*2**((tones-69)/12))*4096/int(q['sr'])
    values=sum(h[:,np.rint(freqs*k).astype(int)]/k**.5 for k in range(1,6))
    out['classes']=(tones[values.argmax(1)]%12).tolist()
    pcs=np.stack([values[:,tones%12==k].max(1)for k in range(12)],axis=1)
    ind=np.argsort(pcs,axis=1)
    sort=np.take_along_axis(pcs,ind,axis=1)
    out['second']=ind[:,-2].tolist()
    out['poly']=sort[:,-2]/np.maximum(sort[:,-1],1e-6)
    return out

def loc(x,start=0,stop=None):
    at=max(0,frames(start));en=max(at+1,frames(stop) if stop is not None else len(x))
    return (float(np.max(x[at:en])),float((at+np.argmax(x[at:en]))/FPS))
def choice(f,which):
    if which=='novelty':return f['nov1.2']
    if which=='rhythm':return ma(f['flux'],.10)
    if which=='rise':return delta(f['level'],.28)
    if which=='fall':return -delta(f['level'],.40)
    return f[which]

def r01(job,F,M):
    # Independent feature assignment per ticket. No one-to-one assumption on input reels.
    for mode in ['novelty','rhythm','rise','timbre','timbre_context']+(['separated']if M else []):
        ev=[]
        for c in job['cards']:
            values=[]
            for r,f in F.items():
                d=f['d'];u=c['cue']+c['memo']
                if '手鼓' in u:x=delta(f['mid'],.66)+.7*delta(f['presence'],.66)+.6*z(ma(f['flux']))
                elif '硬' in u:x=delta(f['low'],.48)+.45*delta(f['presence'],.48)
                elif '低层' in u:x=delta(f['low'],1.6)-.6*delta(f['air'],1.6)
                elif '近' in u:x=-delta(f['tone'],.55)+.4*delta(f['mid'],.5)
                elif '密集' in u:x=delta(f['side'],1)+.6*delta(f['air'],1)
                else:x=delta(f['mid'],1.2)+.4*delta(f['level'],1.2)
                if mode=='timbre_context':x=z(x)+.7*z(f['nov1.2'])
                elif mode=='separated':
                    b=M[r];role='drums' if ('手鼓'in u or '硬'in u)else 'bass' if '低层'in u else 'other'
                    x=z(delta(b[role],.85))+.7*z(f['nov1.2'])+.55*z(x)
                elif mode!='timbre':x=choice(f,mode)
                a,t=loc(x,1.55,d-2.52)
                values.append((a,r,t))
            _,r,t=max(values)
            ev.append(dict(card=c['id'],roll=r,time=t))
        yield mode,ev

def gaps(job,F,M):
    for prop in ['level','mid','presence','center','voice','clear','fore','focus']+(['vocals','vocal_rel'] if M else []):
        for q in ([.12,.23,.38] if prop not in ['vocals','vocal_rel'] else [7,11,15,19]):
            ev=[]
            for r,f in F.items():
                if prop in ['vocals','vocal_rel']:
                    value=M[r]['vocals']
                    if prop=='vocal_rel':value=value-f['level']
                    x=ma(value,.08);thr=np.percentile(x,85)-q
                else:
                    value=f[prop] if prop!='focus' else z(f['clear'])+z(f['voice'])+z(f['mid'])+z(f['fore'])
                    x=ma(value,.22);thr=np.quantile(x,q)
                quiet=x<thr
                quiet=ndi.binary_closing(quiet,np.ones(frames(.17)))
                for u,v in runs(quiet):
                    if v-u<frames(.55) or u<frames(.2) or v>=len(x)-frames(.2):continue
                    a,b=u/FPS,v/FPS
                    ev.append(dict(roll=r,start=a,end=b))
            yield f'{prop}_{q}',ev[:job['limit']]

def four_hits(ev,F,M,method,route):
    cues=[];ends={}
    for e in ev:
        r=e['roll'];s=e['start'];q=e['end'];f=F[r]
        if s<.18 or q>f['d']-.15 or s<ends.get(r,0)+.19:continue
        if method=='even':
            k=min(.22,s*.40,(f['d']-q)*.6)
            arm=s-2*k;last=s-k;follow=q+k
        else:
            prop=M[r]['vocals_flux'] if M and method=='singer' else f['flux']
            pks=signal.find_peaks(prop,height=np.percentile(prop,60),distance=frames(.09))[0]/FPS
            earlier=pks[(pks<s-.035)&(pks>s-2.0)&(pks>ends.get(r,-1))]
            later=pks[(pks>q+.084)&(pks<q+1.10)]
            last=earlier[-1] if len(earlier) else s-.1
            arm=earlier[-2] if len(earlier)>1 else last-.22
            follow=later[0] if len(later) else q+.22
        if arm<max(0,ends.get(r,0)) or follow>f['d']-.13:continue
        def estimate(t):
            side=z(f['side']-f['mid'])
            diffuse=ma(side,.20)[frames(t)]-.45*ma(z(f['tone']),.20)[frames(t)]
            return 'solo' if diffuse<-.26 else ('chord' if diffuse>.5 else 'unison')
        leave,enter=route if route else (estimate(last),estimate(q))
        pitches=[int(M[r]['classes'][frames(k)]) for k in [arm,last,q,follow]] if M else [
            round(69+12*np.log2((int(f['peak'][frames(k)])+15)*24000/(2048*440)))%12 for k in [arm,last,q,follow]]
        cues.append(dict(**e,arm=float(arm),last=float(last),follow=float(follow),leave=leave,enter=enter,pitches=pitches))
        ends[r]=follow+.13
    return cues

def harmony_controls(job,F,M):
    for name,ev in gaps(job,F,M):
        strong=name.startswith(('vocals_','vocal_rel_'))
        for method in (['singer','even','flux'] if strong else ['flux']):
            raw=four_hits(ev,F,M,method,None)
            estimates=[]
            for e in raw:
                r=e['roll'];other=M.get(r,{})
                times=[frames(e[k]) for k in ('last','end')]
                v=[float(np.mean(other['poly'][i:i+3])) if other else float(1/(1+np.exp(-z(F[r]['side']-F[r]['mid'])[i])))for i in times]
                event={k:x for k,x in e.items()if k not in ('leave','enter')}
                def harmonize(side,shift):
                    ix=0 if side=='out' else 1
                    pc=e['pitches'][ix+1]
                    return event|{'side':side,'harmony':int(other['second'][times[ix]]) if other and shift==0 else (pc+(shift or -4))%12}
                where='out' if v[0]>v[1] else 'in'
                estimates.append((v,[harmonize(where,0),harmonize('out',-4),harmonize('in',-4),harmonize(where,-3)]))
            for i,tag in enumerate(('harmonics','out3','in3','third')):
                if i and not strong:continue
                for mode in (['all','contrast','change','wide'] if strong else ['all']):
                    arr=[]
                    for vals,preds in estimates:
                        if mode=='contrast' and abs(vals[0]-vals[1])<.15:continue
                        if mode=='change' and (vals[0]>.68)==(vals[1]>.68):continue
                        if mode=='wide' and (vals[0]>.8)==(vals[1]>.8):continue
                        arr.append(preds[i])
                    prefix=f'{name}_{method}_{tag}_{mode}'
                    yield prefix,arr
                    if strong:
                        for bound in (.70,.75,.80,.90):
                            yield prefix+'_min'+str(int(round(bound*100))),[e for e in arr if e['end']-e['start']>=bound-1e-9]

def r02(job,F,M):
    if 'harmony' in job['fields']:
        yield from harmony_controls(job,F,M)
        return
    for name,v in gaps(job,F,M):
        if 'leave' not in job['fields']:
            yield name,v
            continue
        yield name+'_flux',four_hits(v,F,M,'flux',None)
        if name.startswith(('vocals','vocal_rel')) or name in ('level_0.23','focus_0.38'):
            for method in ['singer','even']:
                yield name+'_'+method,four_hits(v,F,M,method,None)
                for route in itertools.product(('solo','chord','unison'),repeat=2):
                    yield name+'_'+method+'_'+'_'.join(route),four_hits(v,F,M,method,route)

def r03(job,F,M):
    for strategy in ['novelty','rise','rhythm','phrase','phase','drum_accents']+(['separated'] if M else []):
        ev=[]
        for r,guide in zip(F,job['cues']):
            f=F[r];d=f['d'];env=ma(f['flux'],.06)
            if strategy=='separated':env=env+.001*ma(M[r]['drums_flux'],.06)
            # autocorrelation and a few possible half-tempo solutions
            a=env-ma(env,.45)
            ac=signal.correlate(a,a)[len(a)-1:]
            ac/=max(ac[0],1e-8)
            peak,_=signal.find_peaks(ac)
            tempi=sorted([i for i in peak if 15<=i<=54],key=lambda i:-ac[i])[:4]+[25]
            rise=z(delta(f['low'],.48))+z(delta(f['level'],1.1))
            nov=z(f['nov1.2'])+.5*z(f['nov2.8'])
            ud=z(env)
            if strategy in ('novelty','rise','rhythm'):
                t=loc(choice(f,strategy),3.9,d-4.55)[1]
                n=3 if '慢'in guide else 2
                b=tempi[0]/FPS
                a0=t-n*b
                a1=t+4*b
            else:
                options=[]
                for per in set(tempi):
                    old=per*2 if '慢'in guide and per<=32 else per
                    for count in (2,3,5):
                        lo=count*old+frames(.6)
                        hi=len(env)-4*per-frames(.4)
                        idx=np.arange(lo,hi)
                        if not len(idx):continue
                        shift=idx-count*old
                        hi0=ud[idx]+.45*ud[shift]+.3*ud[idx+4*per]
                        prior=sum(ud[np.maximum(0,shift-j*old)] for j in [1,2,3,4])+sum(ud[idx+j*per] for j in [1,2,3,4])
                        if strategy=='phrase':val=nov[idx]+.4*rise[idx]+.35*nov[shift]+.48*hi0+.12*prior
                        elif strategy=='phase':val=.4*nov[idx]+.35*nov[shift]+.72*hi0+.32*prior
                        elif strategy=='drum_accents':val=hi0+.8*z(f['low'])[idx]+.40*prior
                        else:
                            role='other' if '吉他'in guide else 'bass'
                            val=nov[idx]+z(delta(M[r][role],.65))[idx]+.48*hi0+.20*prior
                        i=int(np.argmax(val));options.append((float(val[i])+ac[per]*2,count,int(shift[i]),int(idx[i]),int(idx[i]+4*per)))
                _,n,u,k,v=max(options);a0,t,a1=u/FPS,k/FPS,v/FPS
            ev.append(dict(roll=r,begin=a0,beats=n,down=t,next=a1))
        yield strategy,ev

def r04(job,F,M):
    for prop in ['flat','air','frac','centroid','movement','impulse','noisy','repeat']+(['other'] if M else []):
        for q in [.70,.84,.93]:
            ev=[]
            for r,f in F.items():
                if prop=='movement':v=ma(abs(np.diff(f['centroid'],prepend=f['centroid'][0])),.16)
                elif prop=='impulse':v=ma(f['flux'],.12)
                elif prop=='noisy':v=z(f['frac'])+.7*z(f['flat'])+.6*z(f['flux'])
                elif prop=='other':v=z(M[r]['other']-M[r]['drums'])+z(f['fraction'] if 'fraction' in f else f['frac'])+.6*z(f['flat'])
                else:v=f[prop]
                u=ma(v,.16)
                mask=ndi.binary_closing(u>np.quantile(u,q),np.ones(frames(.60)))
                for lo,hi in runs(mask):
                    if hi-lo<frames(.45):continue
                    ev.append((np.sum(u[lo:hi]-np.percentile(u,50))/len(u[lo:hi])**.4,
                               dict(roll=r,start=lo/FPS,end=hi/FPS)))
            yield f'{prop}_{q}',[e for _,e in sorted(ev,key=lambda x:-x[0])[:job['limit']]]


def r05(job,F,M):
    ids=list(F)
    def proposal(s,f,how,m):
        desc=s['description']
        offset=s['sync_frame']/25
        length=s['frames']/25
        upper=f['d']-length+offset
        if how in ('edge','centroid','energy'):
            return 0, offset if how!='energy' else upper
        if how in ('novelty','rise','rhythm'):v=choice(f,how)
        else:
            if '大鼓'in desc:v=z(delta(f['low'],.7))+.55*z(f['flux'])+.2*z(f['low'])
            elif '高弦'in desc:v=z(delta(f['tone'],.5))+z(delta(f['presence'],.35))-.4*z(f['low'])
            elif '主歌'in desc:v=z(delta(f['voice'],1))+.6*z(delta(f['center'],.45))+.5*z(f['nov1.2'])
            elif '激光'in desc:v=z(f['centroid'])+z(f['flat'])+.35*z(f['flux'])
            elif '回应'in desc:
                v=z(delta(f['mid'],.32))+.5*z(f['repeat'])+.5*z(f['voice'])
            else:v=z(f['peak'])+.6*z(f['tone'])+z(f['flux'])-.4*z(f['low'])
            if how in ('context','separated'):
                v+=.7*z(f['nov1.2'])
                if '回应'in desc:v+=z(ndi.uniform_filter1d(-f['level'],58,origin=28))
                if '尾奏'in desc:v+=1.7*z(-np.roll(ma(f['level'],.9),-frames(6.7)))
            if how=='separated':
                tag='drums' if '大鼓' in desc else 'vocals' if ('主歌' in desc or '回应' in desc) else 'other'
                v+=1.1*z(delta(m[tag],.25))+.8*z(m[tag+'_flux'])
        value,t=loc(v,offset+.04,upper-.02)
        if '尾奏' in desc:value+=max(0,(np.median(f['level'])-np.mean(f['level'][-60:]))/7)
        if how=='separated':
            if '尾奏'in desc or '大鼓'in desc:value+=max(0,(-30-np.mean(m['vocals'][frames(t-offset):frames(t-offset+length)]))*.35)
            elif '回应'in desc:value+=float(np.std(m['vocals']))*.28
        return value,t
    for how in ['edge','centroid','energy','novelty','rise','rhythm','spot','context']+(['separated']if M else []):
        slots=job['pictures']
        grid=[[proposal(s,F[r],how,M.get(r)) for r in ids]for s in slots]
        if how in ['centroid','energy']:
            order=sorted(range(len(F)),key=lambda j:np.mean(F[ids[j]]['centroid' if how=='centroid' else 'level']))
        elif how=='edge':order=range(len(F))
        else:order=linear_sum_assignment([[-v for v,_ in row]for row in grid])[1]
        ev=[]
        for i,j in enumerate(order):
            s=slots[i]
            ev.append(dict(slot=s['id'],roll=ids[j],in_sample=max(0,round(48000*(grid[i][j][1]-s['sync_frame']/25))),gain_db=0.,fade_ms=28.))
        yield how,ev

def r06(job,F,M):
    for stem_choice in ['abc','centroid','rhythm','sparse']:
        for strategy in ['fractions','rms','texture','linked']:
            events=[]
            for r,channels in F.items():
                d=channels['s1']['d']
                def rness(f):
                    x=f['flux']-f['flux'].mean()
                    corr=signal.correlate(x,x)[len(x)-1:]
                    return np.max(corr[frames(.67):frames(1.32)])/(corr[0]+1e-7)
                if stem_choice=='centroid':
                    keys=sorted(channels,key=lambda s:np.mean(channels[s]['centroid']))
                    pi,gt,other=keys
                elif stem_choice=='abc':pi,other,gt='s1','s2','s3'
                else:
                    other=min(channels,key=lambda s:np.mean(channels[s]['level']))
                    keys=sorted([s for s in channels if s!=other],key=lambda s:rness(channels[s]),reverse=True)
                    if stem_choice=='sparse':keys.sort(key=lambda k:np.mean(channels[k]['centroid']))
                    pi,gt=keys
                g,p,o=channels[gt],channels[pi],channels[other]
                hand=[u for u in job['hands'] if u['roll']==r]
                low=np.mean([k['low']for k in channels.values()],axis=0)
                if strategy=='fractions':edges=[d*.22,d*.46,d*.46,d*.78]
                elif strategy in ['rms','texture']:
                    a1=delta(g['level'],.6) if strategy=='rms' else g['nov1.2']
                    a2=delta(p['level'],.6) if strategy=='rms' else p['nov1.2']
                    intro=loc(a1 if hand[0]['bus']=='吉他' else a2,1.2,d*.43)[1]
                    split=loc(a2 if hand[0]['bus']=='吉他' else a1,intro+2,d*.75)[1]
                    end=loc(-delta(o['level'],.65) if strategy=='rms' else g['nov1.2'],split+.8,d-.5)[1]
                    edges=[intro,split,split,end]
                elif any('上行'in h['name'] for h in hand):
                    start=loc(z(delta(g['mid'],1.1))-z(delta(g['tone'],.65))+.6*z(g['nov1.2']),2,d*.5)[1]
                    stop=loc(-delta(o['level'],1.2),d*.55,d-1)[1]
                    mid=loc(g['nov0.42'],start+2,max(start+3,stop-2))[1]
                    edges=[start,mid,mid,max(mid+.5,stop)]
                elif any('同音'in h['name'] for h in hand):
                    start=loc(delta(p['level'],.7),.7,d*.46)[1]
                    run=loc(delta(g['tone'],.9)+.55*delta(g['mid'],.9),start+1.8,d*.75)[1]
                    ac=signal.correlate(p['flux'],p['flux'])[len(p['flux'])-1:]
                    beat=(np.argmax(ac[frames(.35):frames(.72)])+frames(.35))/FPS
                    edges=[start,run,run,min(d-.1,run+16*beat)]
                else:
                    start=loc(z(delta(g['presence'],.5))+.7*z(delta(g['tone'],.32)),1,d*.37)[1]
                    stop=loc(-delta(g['mid'],.5),start+1.1,start+4.5)[1]
                    again=loc(delta(g['mid'],.34),stop+.46,stop+3.5)[1]
                    end=loc(abs(delta(p['low'],.42)),again+.8,again+5.2)[1]
                    edges=[start,stop,again,end]
                for u,lo,hi in zip(hand,edges[::2],edges[1::2]):
                    events.append(dict(id=u['id'],roll=r,stem=pi if u['bus']=='钢琴' else gt,
                            start=lo,end=hi,gain_db=-8.,fade_ms=60))
            yield stem_choice+'_'+strategy,events

def r07(job,F,M):
    def last(env,below,limit=None):
        x=ma(env,.16)
        e=np.percentile(x,80)-below
        v=np.flatnonzero(x>e)
        return float(v[-1]/FPS) if len(v) else len(x)/FPS-1.
    def onset(f,t,look):
        return loc(f,max(.12,t-look),max(.3,t-.10))[1]
    for strategy in ['rel','rel_tight','rel_loose','changes','valley']+(['split8','split12','split17','split22','stem_peaks']if M else []):
        ev=[]
        for r,spec in zip(F,job['tails']):
            f=F[r];d=f['d']
            if strategy.startswith('split') or strategy=='stem_peaks':
                o=M[r];drop=int(strategy[5:]) if strategy.startswith('split') else 13
                vout=min(d-.15,last(o['vocals'],drop))
                vin=onset(o['vocals_flux'],vout,3.75)
                ly=last(o['other'],drop)
                coda=onset(o['other_flux'],ly,5.)
                if '鼓'in spec['band']:band=onset(o['drums_flux'],last(o['drums'],12)+.18,1.6)
                else:band=loc(abs(delta(o['other'],.55)),1,d-6)[1]
                if strategy=='stem_peaks':
                    v=signal.find_peaks(o['vocals_flux'][:frames(vout-.10)],height=np.percentile(o['vocals_flux'],72),distance=frames(.12))[0]
                    if len(v):vin=float(v[-1]/FPS)
                    v=signal.find_peaks(o['other_flux'],height=np.percentile(o['other_flux'],77),distance=frames(.14))[0]
                    if len(v):coda=float(v[-1]/FPS)
            else:
                limit=8 if strategy=='rel_tight' else 20 if strategy=='rel_loose' else 13
                end=last(f['level'],limit)
                band=loc(-delta(f['air'],1.45),1.8,d-7)[1]
                coda=onset(f['flux'],end+.12,5)
                vout=last(f['mid'],limit)
                vin=onset(f['flux'],vout,3.2)
                if strategy in ('changes','valley'):
                    band=loc(f['nov2.8'],d*.15,d*.75)[1]
                    vout=loc(-delta(f['mid'],1.02),d*.44,d-.85)[1]
                    vin=onset(f['flux'],vout,4.8)
                    if strategy=='valley':
                        rebound=ma(f['mid'],.42)
                        valley=ndi.maximum_filter1d(rebound,frames(4),origin=-frames(2)+1)-rebound
                        band=loc(valley,d*.13,d*.75)[1]
                        coda=onset(f['flux'],end,8)
            vout=max(.65,min(d-.25,vout))
            vin=max(0,min(vin,vout-.12))
            host=min(d-.12,max(vout+.4,band+.18,coda+.12)+.34)
            ev.append(dict(roll=r,band=band,voice=vin,release=vout,coda=coda,host=host))
        yield strategy,ev

def blind(job,rng=None):
    ev=[]
    for j,r in enumerate(job['reels']):
        roll=r['id'];d=r['duration'];t=job['task']
        frac=lambda :float(.5 if rng is None else rng.uniform(.12,.88))
        if t=='r01':continue
        elif t=='r02' or t=='r04':
            count=2 if rng is None else int(rng.integers(1,5))
            for i in range(count):
                width=min(d/count*.50,1.6)
                a=(i+.12+.52*frac())*d/count
                ev.append(dict(roll=roll,start=a,end=min(a+width,d-.22)))
        elif t=='r03':
            b=int(rng.choice([2,3,5]))if rng is not None else 3
            q=float(rng.uniform(.32,.9))if rng is not None else .5
            x=d*(.26+.46*frac())
            ev.append(dict(roll=roll,begin=x-b*q,beats=b,down=x,next=x+q*4))
        elif t=='r05':
            slot=job['pictures'][j]
            ev.append(dict(slot=slot['id'],roll=roll,in_sample=round((d-slot['frames']/25)*48000*frac()),gain_db=0.,fade_ms=35.))
        elif t=='r06':
            for n,h in enumerate([u for u in job['hands'] if u['roll']==roll]):
                ev.append(dict(id=h['id'],roll=roll,stem='s'+str(1+n if rng is None else int(rng.integers(1,4))),
                   start=(n+.43*frac())*d*.5,end=(n+.56+.4*frac())*d*.5,gain_db=-9.,fade_ms=65.))
        elif t=='r07':
            x=d*(.52+.32*frac())
            ev.append(dict(roll=roll,band=d*(.15+.56*frac()),voice=x,release=x+1.7,
                           coda=d*(.51+.45*frac()),host=x+2.4))
    if job['task']=='r01':
        for i,c in enumerate(job['cards']):
            r=job['reels'][i%len(job['reels']) if rng is None else int(rng.integers(0,len(job['reels'])))]
            ev.append(dict(card=c['id'],roll=r['id'],time=r['duration']*frac()))
    if job['task']=='r05' and rng is not None:
        rr=[e['roll']for e in ev];rng.shuffle(rr)
        for e,r in zip(ev,rr):e['roll']=r
    if job['task']=='r02' and 'harmony' in job['fields']:
        return [dict(**e,arm=e['start']-.36,last=e['start']-.18,follow=e['end']+.18,side='in',harmony=7,pitches=[0]*4)for e in ev if e['start']>=.36 and e['end']<=next(r['duration']for r in job['reels']if r['id']==e['roll'])-.32][:job['limit']]
    if job['task']=='r02' and 'leave' in job['fields']:
        return [dict(**e,arm=e['start']-.36,last=e['start']-.18,follow=e['end']+.18,leave='solo',enter='solo',pitches=[0]*4)for e in ev if e['start']>=.36 and e['end']<=next(r['duration']for r in job['reels']if r['id']==e['roll'])-.24]
    return ev

def proposals(root,cache=None):
    job=json.loads((root/'job.json').read_text('utf8'))
    t=job['task']
    F={};M={}
    for r in job['reels']:
        rid=r['id']
        paths=[root/'audio'/name for name in r['files']]
        if len(paths)==1:
            F[rid]=feat(paths[0])
            M[rid]=ml(paths[0],cache,t)
        else:F[rid]={'s'+str(k+1):feat(p) for k,p in enumerate(paths)}
    if not all(M.values()):M={}
    yield 'empty',[]
    yield 'paper',blind(job)
    if t in ('r02','r04'):
        for k in [1,2]:
            wide=[dict(roll=r['id'],start=r['duration']*i/k+.48,end=r['duration']*(i+1)/k-.48)for r in job['reels'] for i in range(k)]
            if t=='r02' and 'leave' in job['fields']:wide=four_hits(wide,F,M,'even',('solo','solo'))
            if t=='r02' and 'harmony' in job['fields']:wide=[e|{'arm':e['start']-.36,'last':e['start']-.18,'follow':e['end']+.18,'side':'in','harmony':7,'pitches':[0]*4}for e in wide]
            yield 'spread'+str(k),wide
    yield from globals()[t](job,F,M)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('candidate',type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('--cache',type=Path)
    flags=cli.parse_args()
    t=json.loads((flags.candidate/'job.json').read_text('utf8'))['task']
    result={k:dict(task=t,events=v) for k,v in proposals(flags.candidate,flags.cache)}
    flags.output.write_text(json.dumps(result,indent=1,allow_nan=False),'utf8')

