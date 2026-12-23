"""Measure whole-file correlates in tasks where silence is a decision.
Fit no classifier. Test both directions of single-feature filters atop the public controls.
"""
from source import *
from diagnostics import make_candidates
import argparse,tempfile,itertools,zipfile,hashlib
import evaluate as ev
def signals(y):
    def amp(x):return float(np.sqrt(np.mean(np.square(x))))
    sid=y[:,0]-y[:,1]
    return dict(duration=len(y)/FS,rms=amp(y),peak=float(np.max(np.abs(y))),head=amp(y[:24000]),tail=amp(y[-24000:]),
        side=amp(sid),mid=amp(y.mean(axis=1)),mean=float(y.mean()))
def rules(signals):
    keys=list(signals)
    for f in next(iter(signals.values())):
        for reverse in [True,False]:
            vals=sorted([v[f]for v in signals.values()],reverse=reverse)
            for frac in [.33,.50,.66,.80]:
                edge=vals[round(len(keys)*frac)-1]
                yield f+'_'+('large'if reverse else 'small')+'_'+str(frac),[k for k in keys if (signals[k][f]>=edge if reverse else signals[k][f]<=edge)]
def auc(features,truth):
    result={}
    for name in next(iter(features.values())):
        score=np.mean([.5 if a[name]==b[name]else int(a[name]>b[name])for i,a in features.items()for j,b in features.items()if i in truth and j not in truth])
        result[name]=round(float(score),6)
    return result
def run(t,mode,preview,folder):
    base=ROOT/'tasks'/t
    with tempfile.TemporaryDirectory(dir=ROOT/'tmp')as td:
        # Candidate decisions are made and filtered before any reference is loaded.
        src=Path(td)
        hashed,ans=make_candidates(t,base/'input',src,mode=='separated',not preview)
        job=read(src/'input/job.json')
        table={p.stem:signals(sf.read(p,always_2d=True)[0])for p in sorted((src/'input/audio').glob('*.wav'))}
        choices={x:v for x,v in ans.items()if not x.startswith('paper_')and x!='empty'}
        filters=dict(rules(table))
    ref=read(base/'private/reference.json')
    main=[x for x in ref['targets']if not x.get('optional')]
    truth={g['roll']for g in main}
    ordered=sorted(table)
    masks=np.array([[int(k in w)for k in ordered]for w in filters.values()],dtype=int)
    # For these two contracts the matching and optional-event rules operate per reel.
    winners=[];trial_rows=[]
    for name,a in choices.items():
        assessment=ev.metric(job,ref,a)
        cp=collections.Counter(x['roll']for x in a['events'])
        cp.subtract(x['roll']for x in assessment['ignored_optional'])
        vv=collections.Counter()
        for x in assessment['items']:vv[x['roll']]+=x['credit']
        count=masks@np.asarray([cp[r]for r in ordered])
        score=200*(masks@np.array([vv[r]for r in ordered]))/(len(main)+count)
        i=int(np.argmax(score));k=list(filters)[i]
        trial_rows.append(dict(proposal=name,filter=k,top_for_proposal=round(float(score[i]),5),above=int((np.round(score,5)>30).sum())))
        winners.append((float(score[i]),name,k))
    top,name,rule=max(winners)
    best=dict(task=t,events=[e for e in choices[name]['events']if e['roll'] in filters[rule]])
    result=ev.metric(job,ref,best)
    ensure(abs(result['program_gross_norm']-top)<1e-5,'match metric')
    folder.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory()as td:
        from diagnostics import run as replay
        wd=Path(td);write(wd/'answer.json',best)
        replay([base/'input/render.py',wd],wd)
        check=json.loads(replay([base/'evaluate.py',wd],wd))
        ensure(check['program_gross_norm']==result['program_gross_norm']and check['status']=='PENDING_REVIEW','output')
        digest=sha(wd/job['wav'])
    counter=sum(x['above'] for x in trial_rows)
    h=dict(task=t,route=mode,public_archive=hashed,whole_file=table,positive=sorted(truth),auc=auc(table,truth),
        filters=len(filters),proposals=len(choices),combinations=len(filters)*len(choices),
        best_name=name,best_rule=rule,best_gross=check['program_gross_norm'],best_final=check['program_final_norm'],over_30=counter,
        winning_answer=best,winning_wave=digest,actual_check=check,independent=False)
    write(folder/f'{t}_{mode}.json',h)
    csvfile(folder/f'{t}_{mode}.csv',trial_rows)
    print(t,mode,h['auc'],name,rule,h['best_gross'],counter,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('tasks',nargs='*',default=['r02','r03'])
    p.add_argument('--preview',action='store_true')
    p.add_argument('--out',type=Path,default=ROOT/'review/reel_tests')
    o=p.parse_args()
    for t in o.tasks:
        for mode in ('raw','separated'):run(t,mode,o.preview,o.out)
