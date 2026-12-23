"""Cross-score the SAME submitted decision lists under both R03 allocations.
No new labels, no changes to the assessed files. This is a retrospective diagnostic.
"""
from source import *
from reel_probes import auc,cue_features
import evaluate as ev
def main():
    folder=ROOT/'review'
    old=folder/'iteration/matched_reels'
    results={}
    for t in ['r02','r03']:
        q=ROOT/'tasks'/t
        job=read(q/'input/job.json');other=read(old/t/'input/job.json')
        ref=read(q/'private/reference.json')
        ensure(ref==read(old/t/'private/reference.json'),'reference')
        ensure(read(q/'private/ledger.json')==read(old/t/'private/ledger.json'),'audio')
        result=dict(unchanged_events=True,unchanged_recordings=True,independent=False,rounds=[])
        for step,name in [('original_reels',folder/'iteration/original_reels'),
              ('matched_reels',old/'review/reel_tests'),('pilot',folder/'reel_tests')]:
            run=read(name/(t+'_separated.json'))
            result['rounds'].append(dict(version=step,input_hash=run['public_archive'],reels=len(run['whole_file']),
                analysis_sha256=sha(name/(t+'_separated.json')),positive_reels=len(run['positive']),auc=run['auc'],
                filters=run['filters'],combinations=run['combinations'],best=run['best_gross'],over_30=run['over_30'],
                proposal=run['best_name'],rule=run['best_rule']))
        if t=='r03':
            def written(j):return auc({r['id']:cue_features(s)for r,s in zip(j['reels'],j['cues'])},{g['id']for g in ref['targets']})
            result.update(previous_cues=written(other),current_cues=written(job),
                columns=['begin','down','next','pulses'],previous_weights=[.20,.35,.20,.25],current_weights=[.15,.20,.15,.50])
            trials=[]
            for version,d in [('matched_reels',old/'review/reel_tests'),('pilot',folder/'reel_tests')]:
                run=read(d/'r03_separated.json')
                a=run['winning_answer'];checked=ev.metric(job,ref,a)
                rows=[]
                for item in checked['items']:
                    detail=item['detail']
                    terms=[detail.get(k,0.)for k in result['columns']]
                    def share(which):return round(sum(x*w for x,w in zip(terms,result[which+'_weights'])),8)
                    ensure(abs(share('current')-item['credit'])<=1.e-8,'cue allocation')
                    rows.append(dict(roll=item['roll'],meter_ok=detail.get('meter'),terms=terms,previous=share('previous'),current=share('current')))
                scores={k:round(200*sum(z[k]for z in rows)/(len(rows)+len(a['events'])),5)for k in ['previous','current']}
                ensure(scores['current']==checked['program_gross_norm']and
                       scores['previous' if version=='matched_reels'else 'current']==run['best_gross'],'wrong replay')
                trials.append(dict(version=version,composition=run['best_name']+' / '+run['best_rule'],event_count=len(a['events']),
                    list=a,extra=checked['extra'],scores=scores,rows=rows))
                print(version,scores)
            result['same_decisions']=trials
        results[t]=result
    write(folder/'sensitivity.json',dict(status='CHECKED_SAME_REFERENCE_AND_INPUT_PCM',tasks=results))
if __name__=='__main__':main()
