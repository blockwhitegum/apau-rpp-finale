"""Standalone second computation in the temporary extraction.
Recompute each published cut directly on each decision list. Does not use the fast mask sums.
"""
from pathlib import Path
import csv, json, hashlib, sys, math
import numpy as np
import soundfile as sf
def load(p):return json.loads(Path(p).read_text('utf-8-sig'))
def ensure(x,y):
    if not x:raise RuntimeError(y)
def values(p,cue):
    y,s=sf.read(p,always_2d=True)
    ensure(s==48000,'clock')
    def power(x):return math.sqrt(float((x*x).mean()))
    v=dict(duration=len(y)/s,rms=power(y),peak=float(abs(y).max()),head=power(y[:s//2]),tail=power(y[-s//2:]),
           side=power(y[:,0]-y[:,1]),mid=power((y[:,0]+y[:,1])/2),mean=float(y.mean()))
    if cue is not None:
        v.update(cue_letters=len(cue),cue_first=cue.index('。'),cue_commas=cue.count('，'),cue_pulse=int('拍'in cue),
                 cue_singer=int('唱'in cue),cue_speed=int(any(s in cue for s in ['慢','快'])),cue_group=int('组'in cue),
                 cue_check=int('核对'in cue or '对照'in cue),cue_reset=int(any(k in cue for k in ['归位','倒数','开始数'])))
    return v
def main():
    role=sys.argv[1]
    j=load('input/job.json');t=j['task']
    x=load('generated.json')
    options={k:v for k,v in x.items() if k!='empty' and not k.startswith('paper_')}
    features={r['id']:values(Path('input/audio')/r['files'][0],j['cues'][i]if t=='r03'else None)for i,r in enumerate(j['reels'])}
    sets={}
    for feat in next(iter(features.values())):
        for sign,name in [(-1,'large'),(1,'small')]:
            ranks={r:sign*row[feat]for r,row in features.items()}
            for pct in [.33,.5,.66,.8]:
                cut=sorted(ranks.values())[round(len(ranks)*pct)-1]
                sets[f'{feat}_{name}_{pct}']=[k for k,val in ranks.items()if val<=cut]
    # With all the decisions and cut sets fixed, now read the scoring material.
    sys.path.insert(0,str(Path.cwd()))
    import evaluate
    ref=load('private/reference.json')
    truth={q['roll']for q in ref['targets']if not q.get('optional')}
    saved=load('evidence/filters/'+role+'.json')
    ensure(saved['task']==t and saved['route']==role and saved['positive']==sorted(truth) and saved['filter_sets']==sets,'sets')
    for r,f in features.items():
        for k,v in f.items():ensure(abs(saved['whole_file'][r][k]-v)<1e-12,'file features')
    for f,v in saved['auc'].items():
        a=[row[f]for r,row in features.items()if r in truth]
        b=[row[f]for r,row in features.items()if r not in truth]
        value=sum(1 if u>w else .5 if u==w else 0 for u in a for w in b)/(len(a)*len(b))
        ensure(round(value,6)==v,'AUC')
    with open('evidence/filters/'+role+'.csv',encoding='utf-8-sig')as f:per={r['proposal']:r for r in csv.DictReader(f)}
    ensure(set(per)==set(options),'option table')
    digest=hashlib.sha256();memos={};maximum=0;above=0;tried=0
    for name,a in options.items():
        scores={}
        for tag,kept in sets.items():
            use=dict(task=t,events=[w for w in a['events'] if w['roll'] in kept])
            identity=hashlib.sha256(json.dumps(use,sort_keys=True,separators=(',',':')).encode()).digest()
            if identity not in memos:
                r=evaluate.metric(j,ref,use)
                ensure(r['program_gross_norm']==r['program_final_norm'],'invalid')
                memos[identity]=r['program_gross_norm']
            val=memos[identity];scores[tag]=val
            digest.update(identity);digest.update(f'{val:.5f}\n'.encode())
            if name==saved['best_name'] and tag==saved['best_rule']:
                ensure(use==saved['winning_answer'] and val==saved['best_gross'],'winner')
        row=per[name]
        m=max(scores.values());count=sum(v>30 for v in scores.values())
        ensure(m==float(row['top_for_proposal'])==scores[row['filter']]and count==int(row['above']),(name,m,count,row))
        tried+=len(scores);maximum=max(maximum,m);above+=count
    ensure(maximum==saved['best_gross']==saved['best_final']and above==saved['over_30']and tried==saved['combinations'],'maximum')
    print(json.dumps(dict(combinations=tried,distinct_per_route=len(memos),over_30=above,maximum=maximum,
       all_decision_score_digest=digest.hexdigest(),checked_filter_sets=len(sets),checked_features=True)))
if __name__=='__main__':main()
