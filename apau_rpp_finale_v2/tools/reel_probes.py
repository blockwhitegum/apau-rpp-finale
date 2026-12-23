"""Measure whole-file correlates in tasks where silence is a decision.
Fit no classifier. Test both directions of file and written cue features atop the public controls.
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
def cue_features(s):
    return dict(cue_letters=len(s),cue_first=len(s.split('。')[0]),cue_commas=s.count('，'),
       cue_pulse=int('拍' in s),cue_singer=int('唱' in s),cue_speed=int('慢' in s or '快' in s),
       cue_group=int('组' in s),cue_check=int('对照' in s or '核对' in s),
       cue_reset=int('归位' in s or '倒数' in s or '开始数' in s))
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
        if t=='r03':
            for r,guide in zip(job['reels'],job['cues']):table[r['id']].update(cue_features(guide))
        choices={x:v for x,v in ans.items()if not x.startswith('paper_')and x!='empty'}
        filters=dict(rules(table))
    ref=read(base/'private/reference.json')
    main=[x for x in ref['targets']if not x.get('optional')]
    truth={g['roll']for g in main}
    # Use the normal event-order arithmetic, including its published 5-place rounding.
    # The original batched floating-point sum changed a tie by 0.00001 point.
    winners=[];trial_rows=[]
    for name,a in choices.items():
        local={}
        scores={}
        for key,keep in filters.items():
            entries=tuple(i for i,e in enumerate(a['events'])if e['roll'] in keep)
            if entries not in local:
                reduced=dict(task=t,events=[a['events'][i]for i in entries])
                local[entries]=ev.metric(job,ref,reduced)['program_gross_norm']
            scores[key]=local[entries]
        k=max(scores,key=scores.get)
        trial_rows.append(dict(proposal=name,filter=k,top_for_proposal=scores[k],above=sum(v>30 for v in scores.values())))
        winners.append((scores[k],name,k))
    top,name,rule=max(winners)
    best=dict(task=t,events=[e for e in choices[name]['events']if e['roll'] in filters[rule]])
    result=ev.metric(job,ref,best)
    ensure(result['program_gross_norm']==top,'match metric')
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
        filter_sets=filters,distinct_masks=len(set(map(tuple,filters.values()))),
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
