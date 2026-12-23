"""Calibrate by measured audio delay, independent of REAPER track names."""
from source import *
def fit_pair(a,b):
    # lag>0 means the full version is behind the instrumental
    a=a.mean(1);b=b.mean(1)
    c=signal.correlate(a,b,'full',method='fft')
    i=int(np.argmax(c));delay=i-len(b)+1
    return delay, float(c[i]/max(1e-9,np.linalg.norm(a)*np.linalg.norm(b)))

def analyze(key, save=True):
    p=project(key)
    full=get_audio(p.audio)
    inst=get_audio(p.inst)
    upper=min(len(full),len(inst))/FS
    checks=[]
    for t in range(2,int(upper)-6,8):
        delay,r=fit_pair(clip(full,t,t+6),clip(inst,t,t+6))
        checks.append(dict(start=t,samples=delay,corr=round(r,6)))
    lag=int(np.median([r['samples'] for r in checks if r['corr']>.25]))
    a=max(0,lag)
    b=min(len(full),len(inst)+lag)
    data={}
    x=full[a:b]
    y=inst[a-lag:b-lag]
    # broadband fit to keep relative level. Diagnostic only. Not an isolated vocal.
    scale=float(np.sum(x*y,dtype='float64')/np.sum(y*y,dtype='float64'))
    data['instrumental']=dict(file=p.inst.relative_to(LIB).as_posix(),sha256=sha(p.inst),delay_samples=lag,
        delay_ms=lag/48,valid_s=[a/FS,b/FS],projection_gain=scale,windows=checks)
    y2=p.media[0] if p.media[0].file!=p.full.file else p.media[1]
    data['map_delay_s']=y2.offset-p.full.offset
    print(key,'project %.5f measured %.5f'%(data['map_delay_s'],lag/FS),
          'deltas',collections.Counter(r['samples']-lag for r in checks),'scale',round(scale,4),'NCC',
          np.round([min(r['corr'] for r in checks),np.median([r['corr']for r in checks])],3))
    z=x-scale*y
    def measurements(s,e):
        i=round(s*FS)-a;j=round(e*FS)-a
        if i<0 or j>len(x) or i>=j:return {}
        v=x[i:j];w=y[i:j]
        cc=float(np.sum(v*w)/max(1e-9,np.linalg.norm(v)*np.linalg.norm(w)))
        return dict(cos=round(cc,4),diff_rel_db=round(db(z[i:j])-db(v),2),diff_abs_db=round(db(z[i:j]),2))
    windows=[]
    for i in range(math.ceil(a/FS),math.floor(b/FS)):
        windows.append(dict(s=i,**measurements(i,i+1)))
    data['diag']=windows
    runs=groups(p.select(r'^B09-MELODY( RAP)?$'),.75)
    info=[]
    for g in runs:
        s=g[0].t;e=g[-1].stop
        info.append(dict(t=s,last=g[-1].t,end=e,label=g[0].track,keys=len(g),
                    rise=measurements(s,s+.4),pre=measurements(s-.6,s-.2),fall=measurements(e-.4,e),post=measurements(e+.35,e+.75)))
    data['groups']=info
    if save: write(ROOT/'review'/'calibration'/(key+'.json'),data)
    return data
if __name__=='__main__':
    for k in ['368909','377199','379596','380754','372904','366868']:
        analyze(k)
