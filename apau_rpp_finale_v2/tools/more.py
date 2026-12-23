"""Targeted cue localization controls using only the public prompts and sound."""
from scipy import signal,ndimage as nd
import numpy as np,itertools
from controls_public import z,delta,ma,loc,FPS,runs,frames

def prompts(j,F,M):
    # No reel names, fixed offsets or correct permutations.
    for scale in [.20,.45,.70,1.25,2.0]:
        for depth in [0,.7,1.4]:
            for mix in (0,.5,1.0) if M else (0,):
                for uniform in [True,False]:
                    ev=[]
                    for card in j['cards']:
                        text=card['memo']+card['cue']
                        options=[]
                        for r,f in F.items():
                            def change(tag):return z(delta(f[tag],scale))
                            role='other'
                            if '手鼓' in text:
                                role='drums';u=change('presence')+change('mid')-change('air')+.6*z(f['flux'])
                            elif '硬' in text:
                                role='drums';u=change('low')+.7*change('presence')+z(f['low'])+.7*z(f['flux'])
                            elif '低层' in text:
                                role='bass';u=change('low')+.7*z(f['low'])+.4*change('mid')-.4*change('air')
                            elif '近' in text:u=-change('tone')+change('mid')-.3*z(f['low'])+.4*z(f['flux'])
                            elif '失真' in text:u=change('side')+change('presence')+.8*z(f['air'])
                            else:u=change('mid')+change('tone')+.45*z(f['peak'])+.4*change('side')
                            if mix:u=u*(1-mix)+mix*(z(delta(M[r][role],scale))+.5*z(M[r][role+'_flux']))
                            u=u+depth*(z(f['nov1.2'])+.4*z(f['nov2.8']))
                            if uniform:u=z(u)
                            v,t=loc(u,1.5,f['d']-2.5)
                            options.append((v,r,t))
                        _,r,t=max(options)
                        ev.append(dict(card=card['id'],roll=r,time=t))
                    yield f'card_{scale}_{depth}_{mix}_{uniform}',ev

def scratch(j,F,M):
    for prop in ['texture','bent','roll','rough','side','broad','drumless','similar']:
        for length in (0.08,.25,.5):
            for th in (.70,.82,.9,.94):
                out=[]
                for r,f in F.items():
                    a=z(f['flat']);b=z(f['frac']);c=z(f['centroid']);u=z(f['flux'])
                    p=z(abs(np.gradient(ma(f['peak'],.10))))
                    v=z(abs(np.gradient(ma(f['centroid'],.06))))
                    w=z(f['repeat'])
                    val={'texture':a+.6*b+.4*u,'bent':c+v+.6*p,'roll':v+.4*u+.55*p,
                         'rough':a+b+v+.55*c,'side':z(f['side']-f['mid'])+.5*c+.55*b,
                         'broad':v+u+.8*z(f['presence']-f['low']),'drumless':b+a-.8*z(M[r]['drums'] if M else f['low']),
                         'similar':w+.55*v+.35*b}[prop]
                    q=ma(val,length)
                    m=nd.binary_closing(q>np.quantile(q,th),np.ones(frames(.60)))
                    for i,k in runs(m):
                        if k-i<frames(.45):continue
                        out.append((float(np.mean(q[i:k]))*np.sqrt(k-i),dict(roll=r,start=i/FPS,end=k/FPS)))
                order=[w for v,w in sorted(out,key=lambda t:-t[0])][:j['limit']]
                yield f'protect_{prop}_{length}_{th}',order
                yield f'protect_{prop}_{length}_{th}_shortlist',order[:2*len(F)]

def harmony(j,F,M):
    if not M:return
    # Source-separation phrase detection with support for intervals and octave ambiguity.
    for q in (7,11,14,18,23):
        for width in (.35,.60,.74,1.):
            collected=[]
            for r,b in M.items():
                v=ma(b['vocals'],.08)
                voicing=nd.binary_closing(v>np.percentile(v,85)-q,np.ones(frames(width)))
                poly=np.array(b['poly']); f=F[r]
                for i,k in runs(voicing):
                    if k-i<frames(1.30):continue
                    maxp=signal.find_peaks(b['vocals_flux'][i:k-4],distance=frames(.11))[0]+i
                    last=[p for p in maxp if p>i+frames(.22) and p<k-3 and b['vocals_flux'][p]>np.percentile(b['vocals_flux'],70)]
                    if not last:continue
                    last=last[-1]
                    main=[int(b['classes'][a])for a in (i,last)]
                    harmony=[int(b['second'][a])for a in (i,last)]
                    base=dict(roll=r,start=float(i/FPS),end=float(k/FPS),last=float(last/FPS),lead=main,harmony=harmony)
                    scores=(np.mean(v[i:k]),np.mean(poly[i:k]),np.mean(f['side'][i:k]-f['mid'][i:k]),
                        np.mean(z(v)[i:k]+z(poly)[i:k]),k-i)
                    collected.append((scores,base))
            for which in range(5):
                order=[row for s,row in sorted(collected,key=lambda u:-u[0][which])][:j['limit']]
                for n in (len(F),2*len(F),j['limit']):
                    for shift in [0,3,4,5]:
                        yield f'phrase_{q}_{width}_{which}_{n}_{shift}',[
                            v if shift==0 else v|dict(harmony=[(x-shift)%12 for x in v['lead']]) for v in order[:n]]

def controls(j,F,M):
    fn={'r01':prompts,'r02':harmony,'r04':scratch}.get(j['task'])
    if fn:yield from fn(j,F,M)

