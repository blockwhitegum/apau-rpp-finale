"""Controls that follow the public descriptions of picture cues and handoffs.
Only public input features; no source identifiers, answer times, permutation or private collection.
"""
import itertools
import numpy as np
from scipy import signal, ndimage as ns
from scipy.optimize import linear_sum_assignment
from controls_public import z,delta,frames,loc,ma,runs,FPS

def move(x,by):
    return x[np.clip(np.arange(len(x))+frames(by),0,len(x)-1)]

def accent(x):
    return np.clip(z(x),-3.5,3.5)

def pictures(j,F,M,advanced=False):
    names=list(F)
    for span in (.12,.32,.64):
        for silence in (0.,1.1,2.2):
            for border in (0.,1.15,2.3):
                possibilities=[]
                for pic in j['pictures']:
                    length=pic['frames']/25;off=pic['sync_frame']/25
                    desc=pic['description'];options=[]
                    for rid in names:
                        f=F[rid];b=M.get(rid);d=f['d']
                        idx=np.arange(len(f['level']))/FPS
                        vocal=accent(ma(b['vocals'] if b else f['voice'],.14))
                        voice=accent(b['vocals_flux']if b else f['fore'])
                        drum=accent(b['drums_flux']if b else f['flux'])
                        music=accent(b['other_flux']if b else f['mid'])
                        kick=accent(f['low'])
                        pulse=accent(f['flux'])
                        new=accent(f['nov1.2'])
                        power=accent(f['level'])
                        tail=move(ma(power,.5),length-off-.22)
                        left=move(vocal,-off);right=move(vocal,length-off)
                        silence_both=-left-right
                        vstart=accent(delta(vocal,span))
                        vsong=move(ma(vocal,max(.5,length*.8)),length*.5-off)
                        pre=move(ma(vocal,.65),-.49)
                        pre2=move(ma(vocal,1.25),-.96)
                        after=move(ma(vocal,.57),.36)
                        end=move(ma(vocal,.55),length-off-.53)
                        if '大鼓' in desc:
                            u=drum+accent(delta(f['low'],span))+.7*kick+.4*new
                            clue=-vsong+move(ma(kick,1),.5)-move(ma(kick,1),-.5)
                        elif '高弦' in desc:
                            u=music+accent(delta(f['tone'],span))+.55*pulse+.35*accent(f['peak'])
                            clue=-vocal-move(ma(vocal,.3),.18)+pre2+.6*move(ma(vocal,1),1.2)
                        elif '主歌'in desc:
                            u=voice+.8*vstart+.8*music+.5*new
                            clue=after-pre2+vsong
                        elif '激光' in desc:
                            u=accent(f['air'])+.75*accent(f['flat'])+voice+.6*vstart+.5*music
                            clue=vsong+.6*pre2-pre+after
                        elif '回应'in desc:
                            u=voice+.75*vstart+.45*accent(f['repeat'])+.65*new
                            clue=after-pre2+end-move(ma(vocal,.8),length*.45-off)-move(ma(power,.7),length-off-.25)
                        else:
                            u=music+accent(f['peak'])+.75*accent(delta(f['peak'],span))+.5*accent(f['tone'])
                            clue=-tail+move(ma(power,1),.5)-vsong
                        if advanced:
                            contour=accent(ns.median_filter(f['peak'],size=5))
                            turn=move(contour,-.2)+move(contour,.2)
                            if '定音鼓' in desc:
                                u=accent(delta(contour,.39))+music+.65*drum+.45*accent(f['air'])
                                clue=-vsong+.4*move(kick,-.35)
                            elif '簧片' in desc:
                                u=music+.7*accent(delta(ma(music,.5),.55))-accent(delta(contour,.6))+.6*pulse
                                clue=pre2-vsong
                            elif '萨克斯' in desc:
                                u=music+kick-accent(delta(contour,.20))+.65*accent(delta(f['mid'],span))
                                clue=vsong+.35*pre
                            elif '上行的最高' in desc:
                                u=contour+music+accent(delta(contour,.72))+.4*accent(f['presence'])
                                clue=vsong+.7*pre
                            elif '电吉他'in desc:
                                u=contour-.5*turn+music+.6*accent(f['side'])+.5*new
                                clue=-vsong+.2*move(vocal,length-off+.40)
                            elif '最后一轮' in desc:
                                u=2*contour-.7*turn+music+.6*pulse
                                clue=-tail-vsong
                        val=u+silence*clue+border*silence_both
                        region=np.flatnonzero((idx>=off+.08)&(idx<d-length+off-.04))
                        n=region[np.argmax(val[region])]
                        match=float(val[n])
                        if b:
                            singing=np.mean(np.clip((b['vocals']+45)/20,0,1))
                            match+=silence*4*singing*(-1 if ('大鼓'in desc or '尾奏'in desc)else 1)
                        if advanced and any(w in desc for w in ['定音鼓','簧片','电吉他','最后一轮'])and b:match-=silence*6*singing
                        if advanced and '最后一轮'in desc:match+=silence*max(0,np.mean(f['level'])-np.mean(f['level'][-FPS:]))/4
                        if '尾奏'in desc:match+=silence*max(0,np.mean(f['level'])-np.mean(f['level'][-FPS:]))/4
                        options.append((match,int(round((idx[n]-off)*48000))))
                    possibilities.append(options)
                col=linear_sum_assignment([[-v for v,_ in row]for row in possibilities])[1]
                for timing in ('activity','first_peak','earlier'):
                    result=[]
                    for i,q in enumerate(col):
                        pic=j['pictures'][i];rid=names[q];off=pic['sync_frame']/25
                        entry=possibilities[i][q][1]
                        n=frames(entry/48000+off)
                        if timing=='first_peak':
                            flux=F[rid]['flux'];s=max(0,n-frames(.14))
                            entry+=round((s+int(np.argmax(flux[s:n+3]))-n)*48000/FPS)
                        elif timing=='earlier':entry-=round(.06*48000)
                        result.append(dict(slot=pic['id'],roll=rid,in_sample=max(0,entry),gain_db=-1.,fade_ms=45.))
                    yield ('v2_'if advanced else '')+f'scene_{span}_{silence}_{border}_{timing}',result

def lead_time(f):
    y=ma(f['flux'],.06)
    y=y-np.mean(y);a=signal.correlate(y,y)[len(y)-1:]
    a=a/(a[0]+1.e-8)
    # Repetition rate from the local waveform including its second and fourth harmonic.
    ticks=np.arange(frames(.29),frames(.74))
    best=ticks[np.argmax(a[ticks]+.7*a[ticks*2]+.35*a[ticks*4])]
    choices=[]
    for k in (1,2,4,8):
        start=k*best-max(1,k//2)
        peak=start+int(np.argmax(a[start:k*best+max(1,k//2)+1]))
        choices.append(peak/k/FPS)
    return float(np.median(choices))
def handoffs(j,F,M,advanced=False):
    for style in ('level','harmonics','midrange','bright'):
        assigned={}
        for r,v in F.items():
            def quality(k):
                y=v[k]
                def median(n):return np.median(y[n])
                rule={'level':median('level'),'harmonics':median('tone')-.18*median('low'),
                       'midrange':median('mid')-.23*median('low')+.33*median('tone'),
                       'bright':median('presence')+median('air')*.31}
                return rule[style]
            g=max(v,key=quality)
            p=max([k for k in v if k!=g],key=lambda k:np.median(v[k]['mid'])+.3*np.median(v[k]['tone']))
            assigned[r]=g,p
        for span,weight in itertools.product([.16,.4,.8,1.4],[0.,.6,1.3]):
            rows=[]
            for r,v in F.items():
                hand=[q for q in j['hands'] if q['roll']==r];cue=hand[0]['name']
                gt,pi=assigned[r];g=v[gt];p=v[pi]
                d=g['d']
                def loud(f):return accent(ma(f['level'],span))
                def changing(f):return accent(delta(f['level'],span))+.6*accent(f['flux'])
                def novelty(f):return accent(f['nov0.42'])+.7*accent(f['nov1.2'])
                def attack(f):return accent(f['flux'])+.65*accent(f['tone'])
                def pitch(f):return accent(ns.median_filter(f['peak'],size=max(3,frames(span))))
                def best(u,a=0,b=None):
                    a=min(d-.20,max(0,a));b=min(d-.08,max(a+.12,d-.1 if b is None else b))
                    return loc(u,a,b)[1]
                def repeat(f):return lead_time(f)
                hg=pitch(g);art=attack(g);note=changing(g);ch=novelty(g)
                bass=accent(abs(delta(p['low'],span)))+.5*accent(p['flux'])
                if advanced and '折回'in cue:
                    beat=repeat(g)
                    debut=best(note+weight*ch,.25,d*.35)
                    a=best(-accent(delta(hg,span))+.5*art+weight*ch,debut+5*beat,debut+10*beat)
                    b=best(hg+art-move(ma(art,.33),.32),a+.6,a+beat*9)
                    c=b;e=best(note+.8*accent(delta(g['side'],span))+weight*ch,b+2,d*.93)
                elif advanced and '独奏转折'in cue:
                    a=best(-hg+.55*art+weight*ch,.25,d*.43)
                    b=best(hg+.6*art-.7*accent(delta(hg,.35)),a+1.5,d*.71)
                    c=b;e=best(art+accent(delta(hg,.95))+weight*ch,b+1.2,d-.75)
                elif advanced and '两次分解'in cue:
                    v0=art+accent(delta(hg,.46))+.35*ch
                    a=best(v0,d*.11,d*.45);b=best(v0,a+1.8,d*.70)
                    c=b;e=best(note+weight*ch+.6*accent(delta(v[next(w for w in v if w not in (pi,gt))]['level'],.65)),c+1,d-.25)
                elif '降一档'in cue:
                    beat=repeat(g)
                    a=best(-accent(delta(hg,span))+.3*art+weight*ch,.2,d*.35)
                    b=a+8*beat
                    c=b
                    rest=move(ma(art,.75),.46)
                    e=best(art-rest+weight*ch,b+.4,d-.18)
                elif '重返'in cue:
                    a=best(changing(p)+weight*novelty(p),.35,d*.48)
                    b=best(note+weight*ch+.8*art+.6*hg,max(d*.35,a+.6),d*.77)
                    c=b;e=b+16*repeat(g)
                elif '低点'in cue:
                    a=best(-hg+.4*note+weight*ch,.25,d*.45)
                    b=best(bass,a+.6,d*.59)
                    c=b;e=best(hg+weight*ch+.5*art,c+.8,d-.2)
                elif '应答'in cue:
                    a=best(note+weight*ch+.55*art,.1,d*.35)
                    b=best(-accent(delta(g['level'],span))-.6*move(loud(g),.32),a+.75,a+d*.18)
                    c=best(note+weight*ch,b+.48,b+d*.19)
                    e=best(bass,c+.62,c+d*.26)
                else:
                    a=best(note+.7*accent(delta(g['side'],span))+weight*ch,.5,d*.5)
                    if '尾奏'in cue:
                        b=best(hg+.4*art+weight*ch,a+1,d*.8)
                        c=b;e=best(art-move(ma(art,1),.58)+weight*ch,c+1,d-.6)
                    else:
                        b=best(-accent(delta(hg,span))+.4*art+weight*ch,a+1,d*.7)
                        c=b;e=best(-accent(delta(g['level'],span))+weight*ch,c+1,d-.16)
                for it,lo,hi in zip(hand,[a,c],[b,e]):
                    lo=min(lo,d-.55);hi=min(d-.02,max(lo+.48,hi))
                    rows.append(dict(id=it['id'],roll=r,stem=gt if it['bus']=='吉他'else pi,start=lo,end=hi,gain_db=-9,fade_ms=80))
            yield ('v2_'if advanced else '')+f'play_{style}_{span}_{weight}',rows
def controls(j,F,M):
    routine={'r05':pictures,'r06':handoffs}.get(j['task'])
    if routine:
        yield from routine(j,F,M)
        yield from routine(j,F,M,True)
