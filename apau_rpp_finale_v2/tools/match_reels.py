"""Choose natural excerpt boundaries by balancing whole-file properties, never by proposal scores.
The two original song lists are fixed. No processing other than the standard public crop.
"""
from plans import *
from build import sample
from reel_probes import signals,auc
import tempfile
from pathlib import Path
OUT=ROOT/'review/iteration/matching'
VOICE=[
 ('379596',60.27,22,0),('368909',23.76,48,4),('380754',4.22,28,2.5),('366868',51.14,48,0),
 ('377199',138.54,36,4),('380754',33.26,36,0),('379596',120.72,30,0),('372904',5.25,22,3.2),
 ('379596',6.33,23,1.),('366868',175.48,23,2.7),('366868',100.52,23,0)]
METER=[
 ('CQ639670',32.28,18),('CP646592',128.52,18),('CQ637955',.12,18),('CQ645806',65.68,20),('367927',156.74,22),
 ('CP663622',120.08,18),('CQ643177',111.42,18),('367890',176.22,22),('CQ643572',71.14,20),('CQ645806',44.54,20),
 ('CQ639670',54.72,18),('CQ646837',147.16,20),('367890',154.18,22),('CP646592',99.48,20),('CQ637955',35.64,20),
 ('367927',207.64,20),('CQ643177',196.23,22),('CQ643177',143.86,20),('CP663622',81.76,18),('CQ646837',206.34,22),('CQ643572',91.78,20)]
MARGINS=[(1,1),(-1,1),(-1,1),(-1,1),(-1,1),(-1,1),(-1,1),(-1,1),(-1,1),(-1,1),(-1,1),(-1,1),(-1,1),(-1,1),(-1,1),(-1,1),(-1,1),(-1,1),(-1,1),(-1,1),(-1,1)]
def options(t):
    if t=='r02':
        for i,(code,initial,d,margin)in enumerate(VOICE,1):
            bounds={1:(56.12,64.36),4:(48.24,51.55),6:(34.04,38.),7:(117.42,122.52),11:(100.,103.52)}
            low,high=bounds.get(i,(initial-margin,initial+margin))
            candidates={round(float(x),2)for x in np.linspace(low,high,13)}
            if i==1:candidates.add(60.27)
            if i==7:candidates.add(120.72)
            if i==2:candidates|={round(float(x),2)for x in np.linspace(105.,117.,9)}
            yield code,d,i in (1,4,6,7,11),sorted(candidates)
    else:
        for i,(code,initial,d)in enumerate(METER,1):
            # Keep the old PE06 and PE08 correction, the most exposed first beat and the quiet passage untouched.
            left,right={3:(0,0),8:(0,0),16:(0,0),17:(0,0),4:(-.48,1.8),10:(-1.6,.48),9:(-1.6,.24),21:(-.24,1.6),13:(-2.,0),7:(-.9,.9)}.get(i,(-1.6,1.6))
            vals=sorted({round(x,2)for x in np.linspace(initial+left,initial+right,9)}|{initial})
            yield code,d,i in (1,3,7,8,9,10,14,16,17,19,20),vals
def examine(t):
    trials={}
    prev=OUT/'r02_candidates.json'
    earlier=read(prev)if t=='r02'and prev.is_file() else {}
    with tempfile.TemporaryDirectory(dir=ROOT/'tmp')as td:
        for i,(key,d,truth,opts)in enumerate(options(t),1):
            r=f'a{i:02}';p=project(key)
            trials[r]=dict(work=key,duration=d,positive=truth,variants=[])
            for a in opts:
                saved=next((g for g in earlier.get(r,{}).get('variants',[])if g['start']==a),None)
                if saved:trials[r]['variants'].append(saved);continue
                files=[];logs=[]
                sample(p,a,d,files,r,'mix',Path(td),logs,t)
                path=Path(td)/'audio'/files[0]
                f=signals(sf.read(path,always_2d=True)[0])
                trials[r]['variants'].append(dict(start=a,sha256=sha(path),measures=f))
            print(t,r,len(opts),'natural crops',flush=True)
    write(OUT/(t+'_candidates.json'),trials)
    return trials
def choose(t,trials):
    # Seeded selection evaluates both directions of all eight univariate ranks.
    rng=np.random.default_rng(20261223)
    n=180000 if t=='r02' else 60000
    mat=[];indices=[];labels=[]
    axes=list(trials['a01']['variants'][0]['measures'])
    for r,q in trials.items():
        v=q['variants']
        all_measures=np.array([[item['measures'][key]for key in axes]for item in v])
        idx=rng.integers(0,len(v),size=n)
        indices.append(idx)
        mat.append(all_measures[idx])
        labels.append(q['positive'])
    good=np.zeros((n,len(axes)))
    for i,a in enumerate(mat):
        if not labels[i]:continue
        for j,b in enumerate(mat):
            if labels[j]:continue
            good+=np.sign(a-b)
    m=sum(labels)*(len(labels)-sum(labels))
    scores=good/(2*m)+.5
    deviation=abs(scores-.5)
    cost=deviation.max(axis=1)+deviation.mean(axis=1)
    ix=int(np.argmin(cost))
    chosen={k:q['variants'][indices[i][ix]]for i,(k,q)in enumerate(trials.items())}
    res=dict(task=t,seed=20261223,combinations=n,ordinal=ix,objective='min max abs(AUC-0.5) + mean abs(AUC-0.5), development-only pairing',
              values=auc({r:x['measures'] for r,x in chosen.items()},{k for k,q in trials.items()if q['positive']}),
              cuts=[[q['work'],chosen[r]['start'],q['duration']]for r,q in trials.items()],files={r:x['sha256']for r,x in chosen.items()})
    print(t,res['values'],res['cuts'],flush=True)
    write(OUT/(t+'_result.json'),res)
if __name__=='__main__':
    for t in ('r03','r02'):
        f=OUT/(t+'_candidates.json')
        choose(t,examine(t) if t=='r02' or not f.exists()else read(f))
