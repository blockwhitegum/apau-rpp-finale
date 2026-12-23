"""More public controls. No peeking at event answers. Calls only the feature functions."""
import numpy as np
from scipy import signal,ndimage as ndi
from scipy.optimize import linear_sum_assignment
import itertools
from controls_public import z,ma,delta,frames,FPS,runs,loc

def endings(job,F,M):
    if not M:return
    def last(x,q):
        f=ma(x,.10);p=np.flatnonzero(f>np.percentile(f,90)-q)
        return int(p[-1]) if len(p) else len(f)-1
    def transients(a,th,dist=.15):return signal.find_peaks(a,height=np.percentile(a,th),distance=frames(dist))[0]
    def prior(v,k,lookback):
        return loc(v,max(0,k/FPS-lookback),min(len(v)/FPS,max(.2,k/FPS)))[1]
    by={}
    for r,record in zip(F,job['tails']):
        x=M[r];f=F[r];d=f['d']
        info={}
        for drop in [6,9,12,15,18,24]:
            v=x['vocals']
            i=last(v,drop);end=min(d-.12,max(.5,i/FPS))
            for kind in ['attack','pitch','backtrace','single']:
                start=prior(x['vocals_flux'],i-4,4.)
                if kind=='pitch':
                    pc=ndi.median_filter(np.array(x['classes']),size=5)
                    pk=np.flatnonzero((pc[1:i-6]!=pc[:i-7]) & (v[1:i-6]>np.percentile(v,80)-12))
                    if len(pk):start=pk[-1]/FPS
                if kind=='backtrace':
                    u=ndi.binary_closing(v>np.percentile(v,90)-drop,np.ones(frames(.18)))
                    hits=[l for l,h in runs(u) if h-l>=frames(.21) and abs(i-h)<frames(1.)]
                    if hits:start=hits[-1]/FPS
                if kind=='single':
                    peak=transients(x['vocals_flux'][:max(4,i-6)],87)
                    if len(peak):start=peak[-1]/FPS
                info[kind,drop]=(max(0,min(start,end-.07)),end)
        for perc in (74,88,95,98):
            flux=x['drums_flux']
            drum=transients(flux,perc)
            drum=drum[drum<frames(d-2.)]
            if '鼓' in ''.join(record['shots']) and len(drum):band=drum[-1]/FPS
            else:
                u=transients(x['other_flux'],perc)
                u=u[u<frames(d-5.)]
                band=(u[-1]/FPS if len(u) else d*.5)
            other=transients(x['other_flux'],perc)
            other=other[other<frames(d-.6)]
            coda=other[-1]/FPS if len(other) else prior(f['flux'],last(f['level'],13),5.)
            info['peak',perc]=(band,coda)
        for drop in (6,12,20):
            quiet=last(x['drums'],drop)
            band=prior(x['drums_flux'],quiet+6,2.1) if '鼓'in ''.join(record['shots'])else prior(x['other_flux'],last(x['other'],10),8.)
            coda=prior(x['other_flux'],last(x['other'],drop)+4,6.)
            info['fade',drop]=(min(d-.12,band),min(d-.12,coda))
        by[r]=info
    for lead,drop in itertools.product(['attack','pitch','backtrace','single'],[6,9,12,15,18,24]):
        for inst,q in [('peak',i)for i in (74,88,95,98)]+[('fade',i)for i in(6,12,20)]:
            for method in ['novelty','lyrics','libretto','phrases','stem']:
                a=[]
                for r,record in zip(F,job['tails']):
                    voice,release=by[r][lead,drop]
                    band,coda=by[r][inst,q]
                    if '同起' in record['coda']:coda=voice
                    a.append(camera(r,record,F[r],M[r],voice,release,band,coda,method))
                yield f'end_{lead}{drop}_{inst}{q}_{method}',a

def camera(r,record,f,x,vin,vout,band,coda,method):
    # Competing shot detection from public musical descriptions. All span priors are fractions of the estimated tail.
    d=f['d'];end=min(d-.18,max(5.,vout,coda))
    q=record['shots']
    nov=z(f['nov1.2'])+.50*z(f['nov2.8'])
    onset=z(f['flux'])
    vflux=z(x['vocals_flux']) if x else onset
    v=z(x['vocals']) if x else z(f['mid'])
    o=z(x['other_flux']) if x else onset
    pitch=z(f['peak'])
    contour=ndi.median_filter(f['peak'].astype(float),size=9)
    if x:contour=ndi.median_filter(np.array(x['classes'],float),size=8)
    stable=-z(ma(np.abs(np.diff(contour,prepend=contour[0])),.8))
    inst=o+.45*nov-.4*v
    def find(u,lo,hi):
        a=min(d-.32,max(0,float(lo)))
        b=min(d-.1,max(a+.18,float(hi)))
        return loc(u,a,b)[1]
    picks=[]
    for i,cue in enumerate(q):
        target=nov+.35*onset
        lo,hi=end*i/4,end*(i+1)/4
        if method!='novelty':
            if '最高音' in cue and ('唱' in cue and '琴' not in cue or i==0):target=pitch+v+.6*vflux
            elif any(k in cue for k in ['琴','奏','吉他','弦']):target=inst
            elif '最久' in cue:target=stable+v+.55*vflux
            else:target=vflux+.8*delta(v,.5)
        if method in ('libretto','phrases','stem'):
            if '最高音'in cue and i==0:lo,hi=.12,min(end*.62,max(2.1,vout*.57))
            if '三击'in cue or '三个音'in cue:
                lo,hi=max(.5,vin-7),max(2,vin-.12)
                target=vflux+ma(v,.48)+.6*stable
            if '收尾四个'in cue:lo,hi=max(.5,vin-3.4),max(.6,vin-.32)
            if '中弦'in cue:lo,hi=vout+.4,coda-.45
            if '长音结束'in cue:lo,hi=end*.27,end*.72
            if '最后一次达'in cue:lo,hi=max(2.,vin-4.2),max(2.5,vin-.24)
            if '钢琴高处'in cue:target=pitch+ma(o,.2)+.65*o
            if '低音和弦'in cue:target=z(f['low'])+o
            if '大串'in cue:lo,hi=max(.5,vin-1),max(vin+1.2,coda-.8);target=z(delta(f['low'],.36))+o
            if '清音吉他开始'in cue and method=='stem':picks.append(band);continue
            if '第四组'in cue:
                lo,hi=band+1.1,coda-.55
                if method=='phrases':
                    k=max(0,frames(band));u=o[k:frames(coda)]
                    if len(u)>35:
                        ac=signal.correlate(u,u)[len(u)-1:]
                        per=(np.argmax(ac[frames(.19):frames(.62)])+frames(.19))/FPS
                        picks.append(band+12*per);continue
            if method=='stem':target=target+.45*nov
        picks.append(find(target,lo,hi))
    picks=sorted(picks)
    for i in range(4):picks[i]=float(min(d-.2-(3-i)*.14,max(picks[i],picks[i-1]+.13 if i else .06)))
    return dict(roll=r,**{f'cut{k+1}':t for k,t in enumerate(picks)},release=float(vout),coda=float(coda),
                host=float(min(d-.1,max(vout+.4,picks[3]+.18,coda+.12)+.4)))

def meters(job,F,M):
    # Fit a local bar phase either side of each candidate point.
    plans={}
    for r,guide in zip(F,job['cues']):
        f=F[r];d=f['d'];N=len(f['flux']);plans[r]={}
        flux=z(ma(f['flux'],.055))
        novelty=z(f['nov1.2'])+.55*z(f['nov2.8'])
        low=z(f['low'])
        for style in ['music','percussion','cue']:
            env=flux+.3*low
            if M:
                b=M[r]
                if style=='percussion':env=.45*flux+.55*z(b['drums_flux'])+.25*z(b['bass_flux'])
                if style=='cue':
                    role='vocals' if '唱' in guide else 'other' if any(k in guide for k in ['琴','独奏','吉他'])else 'drums'
                    novelty2=novelty+.85*z(delta(b[role],.75))+.55*z(delta(b['bass'],.36))
                    env=.5*flux+.4*z(b[role+'_flux'])+.3*z(b['bass_flux'])
            if style!='cue' or not M:novelty2=novelty
            ac=signal.correlate(env-env.mean(),env-env.mean())[N-1:]
            ac/=max(ac[0],1e-8)
            peaks=signal.find_peaks(ac)[0]
            candidates=sorted([i for i in peaks if 14<=i<=60],key=lambda k:-ac[k])[:5]+[25]
            groups={}
            for period in set(candidates):
                first=period*2 if '慢' in guide and period<34 else period
                if first>70:continue
                for count in [2,3,5,6]:
                    idx=np.arange(max(1,count*first+10),N-4*period-10)
                    if len(idx)==0:continue
                    start=idx-count*first
                    before=np.mean([env[np.maximum(0,start-k*first)] for k in range(1,6)],0)
                    after=np.mean([env[np.minimum(N-1,idx+k*period)] for k in range(1,7)],0)
                    inner=np.mean([env[idx-k*first]for k in range(1,count+1)],0)
                    accents=env[idx]+.55*env[start]+.45*env[idx+4*period]
                    align=(before+after+inner)+ac[period]*3
                    distinct=novelty2[idx]+.32*novelty[start]
                    for weight in [0.,.55,1.2]:
                        score=distinct+weight*(align+.65*accents)
                        key=int(np.argmax(score))
                        groups.setdefault(weight,[]).append((float(score[key]),count,period,int(start[key]),int(idx[key])))
            for weight,options in groups.items():
                for pref in ('best',2,3,5,6,'prior'):
                    filt=[u for u in options if u[1]==pref]if isinstance(pref,int)else options
                    if not filt:filt=options
                    value,cnt,per,i,j=max(filt,key=lambda row:row[0]+(.8 if pref=='prior' and row[1]==(3 if '慢'in guide else 2)else 0))
                    plans[r][style,weight,pref]=float(value),dict(roll=r,begin=i/FPS,down=j/FPS,next=(j+4*per)/FPS,beats=cnt)
    for key in plans[next(iter(F))]:
        ordered=sorted((plans[r][key] for r in F),key=lambda z:-z[0])
        for pct in (1,.75,.50):
            yield 'phase_'+'_'.join(map(str,key))+'_'+str(pct),[e for sc,e in ordered[:round(len(F)*pct)]]

def routing(job,F,M):
    # Operate independently on every local routing map. The stem choice is independent of phrase timing.
    for rule in ('level','air','tilt','purity'):
        rows={}
        for r,stems in F.items():
            def median(k,m):return np.median(stems[k][m])
            gt=max(stems,key=lambda k:median(k,{'level':'level','air':'air','tilt':'centroid','purity':'tone'}[rule]))
            rest=[k for k in stems if k!=gt]
            pi=max(rest,key=lambda k:median(k,'low') if rule=='tilt' else median(k,'level'))
            rows[r]=(gt,pi)
        for t in (.18,.50,1.10):
            for what in ('note','novelty','pulse'):
                ev=[]
                for r,stems in F.items():
                    gt,pi=rows[r];g=stems[gt];p=stems[pi];d=g['d']
                    hand=[u for u in job['hands'] if u['roll']==r]
                    def rise(f):
                        return z(delta(f['level'],t if t>.2 else .22))+.45*z(f['flux'])+.3*z(f['nov0.42'])
                    def snap(f,start,end):
                        return loc(rise(f) if what=='note' else z(f['nov1.2'])+.25*z(f['flux']) if what=='novelty' else z(f['flux'])+z(f['level'])+.6*z(f['peak']),start,end)[1]
                    if '上行' in hand[0]['name']:
                        a=snap(g,1,d*.43)
                        b=snap(g,a+1,d*.66)
                        c=b
                        e=loc(-delta(g['level'],t)+.3*z(g['nov1.2']),max(c+1,d*.62),d-.3)[1]
                    elif '同音'in hand[-1]['name']:
                        a=loc(rise(p),.8,d*.5)[1]
                        c=b=snap(g,max(d*.5,a+1),d*.7)
                        env=z(g['flux'][frames(c):])
                        ac=signal.correlate(env,env)[len(env)-1:]
                        beat=(np.argmax(ac[frames(.31):frames(.63)])+frames(.31))/FPS
                        e=min(d-.15,c+16*beat)
                    else:
                        a=snap(g,1,d*.40)
                        b=loc(-delta(g['level'],t),a+.55,a+4)[1]
                        c=loc(rise(g),b+.48,b+4.)[1]
                        e=loc(abs(delta(p['low'],t)),c+.5,c+6.)[1]
                    for h,lo,hi in zip(hand,(a,c),(b,e)):
                        ev.append(dict(roll=r,id=h['id'],stem=gt if h['bus']=='吉他'else pi,start=float(lo),end=float(hi),gain_db=-9.,fade_ms=80))
                yield f'stems_{rule}_{t}_{what}',ev

def spots(job,F,M):
    if not M:return
    for win in [.20,.40,.75,1.25]:
        for how in ['transition','texture','isolated']:
            mat=[];ids=list(F)
            for slot in job['pictures']:
                length=slot['frames']/25;offset=slot['sync_frame']/25;desc=slot['description']
                row=[]
                for r in ids:
                    f=F[r];x=M[r];d=f['d']
                    instrument='drums' if '大鼓'in desc else 'vocals' if '主唱' in desc or '回应' in desc else 'other'
                    no_song=any(w in desc for w in ('大鼓','尾奏'))
                    attr='air' if '激光'in desc else 'low' if '大鼓'in desc else 'tone' if '高弦'in desc else 'peak' if '尾奏' in desc else 'center'
                    score=z(delta(x[instrument],win))+.55*z(x[instrument+'_flux'])+.60*z(delta(f[attr],win))
                    if how=='texture':score+=.7*z(f['nov1.2'])+.45*z(f['side'])
                    if how=='isolated':score+=.62*z(f[attr])-.45*z(x['vocals']if instrument!='vocals' else x['drums'])
                    if '高弦' in desc or '激光' in desc:score-=.65*z(x['vocals'])
                    if '回应'in desc:score+=.5*z(f['repeat'])+.55*z(-delta(x['other'],1.3))
                    if '尾奏'in desc:score+=.7*z(f['peak'])+.7*z(-np.roll(ma(f['level'],1.0),-frames(length-offset-1)))
                    v,time=loc(score,offset+.03,d-length+offset-.03)
                    voice=x['vocals'][frames(time-offset):frames(time-offset+length)]
                    if no_song:v+=np.clip(-np.mean(voice)-30,-7,35)*.24
                    if instrument=='vocals':v+=np.clip(np.percentile(voice,80)+30,-12,8)*.28
                    if '尾奏'in desc:v+=np.clip(np.median(f['level'])-np.mean(f['level'][-80:]),-6,40)/4
                    row.append((float(v),max(0,round((time-offset)*48000))))
                mat.append(row)
            order=linear_sum_assignment([[-u[0]for u in row]for row in mat])[1]
            yield f'film_{win}_{how}',[dict(slot=s['id'],roll=ids[k],in_sample=mat[i][k][1],gain_db=-1.,fade_ms=45.)for i,(s,k) in enumerate(zip(job['pictures'],order))]

def extra(job,F,M):
    fn={'r03':meters,'r05':spots,'r06':routing,'r07':endings}.get(job['task'])
    if fn:yield from fn(job,F,M)
