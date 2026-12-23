"""Verify spacing for interchangeable targets, and actual timing limits on playback.
Coincident endpoints in different, named tasks are listed separately.
"""
from pathlib import Path
from itertools import combinations
import json,math,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'shared'))
import evaluate as ev
def load(p):return json.loads(p.read_text('utf-8-sig'))
def check(b,m):
    if not b:raise AssertionError(m)
def measure(task):
    p=ROOT/'tasks'/task
    j=load(p/'input/job.json');tau=j['tau']
    ref=load(p/'private/reference.json')
    q=ref['targets'];duration={z['id']:z['duration']for z in j['reels']}
    neutral=load(p/'private/fixture/answer.json');other=load(p/'private/alternate.json')
    for a in [neutral,other]:check(ev.metric(j,ref,a)['program_gross_norm']==100,'valid timing')
    comparisons=[];special=[];extra=[];dual=[];edge=[]
    def log(k,a,b,u,v,r,s):
        d=abs(a-b)
        comparisons.append(dict(pair=k,first=u,second=v,spacing_ms=round(1000*d,5),
            gap_full_ms=round((d-r-s)*1000,5),gap_nonzero_ms=round((d-2*(r+s))*1000,5)))
        check(d>2*(r+s),(task,k,u,v,d))
    for a,b in combinations(q,2):
        if a['roll']!=b['roll']:continue
        x,y=a['values'],b['values'];i,k=a['id'],b['id']
        if task in ('r02','r04'):
            for f in tau:log(f,x[f],y[f],i,k,tau[f],tau[f])
            earlier,later=sorted([a,b],key=lambda z:z['values']['start'])
            log('inter-group',earlier['values']['end'],later['values']['start'],earlier['id'],later['id'],tau['end'],tau['start'])
        if task=='r01':log('time',x['time'],y['time'],i,k,tau['time'],tau['time'])
        if task=='r06':
            check(x['stem']!=y['stem']and i!=k,'unexpected shared channel')
            if abs(x['end']-y['start'])<1e-8:
                dual.append(dict(roll=a['roll'],end=i,start=k,stems=[x['stem'],y['stem']],time=x['end']))
            for f in ['start','end']:log(f,x[f],y[f],i,k,tau[f],tau[f])
    for g in q:
        k=g['id'];r=g['roll'];v=g['values'];length=duration[r]
        if task=='r03':
            times=g['pulse_times'];n=v['beats']
            check(len(times)==n+5 and abs(times[0]-v['begin'])<1e-6 and abs(times[n]-v['down'])<1e-6 and abs(times[-1]-v['next'])<1e-6,k)
            for i,(a,b) in enumerate(zip(times,times[1:])):
                log('pulse',a,b,k+'_'+str(i),k+'_'+str(i+1),tau['pulse'],tau['pulse'])
            for f,o in [('begin','down'),('down','next')]:log('anchors',v[f],v[o],k+'_'+f,k+'_'+o,tau[f],tau[o])
            played=[v['begin']+i*(v['down']-v['begin'])/n for i in range(n)]+[v['down']+i*(v['next']-v['down'])/4 for i in range(5)]
            err=max(abs(x-y)for x,y in zip(played,times))
            check(err<tau['pulse'],('tempo interpolation',r,err))
            check(v['next']+tau['next']+.06<=length and v['begin']>tau['begin'],k)
            special.append(dict(id=k,linear_approximation_error_ms=round(1000*err,5),min_beat_ms=round(min(y-x for x,y in zip(times,times[1:]))*1000,5)))
        if task=='r05':
            u=next(o for o in j['pictures'] if o['id']==k)
            start=v['anchor']-u['sync_frame']/25;end=start+u['frames']/25
            check(start>=tau['anchor'] and end<=length-tau['anchor'],('clip margin',k))
            for point,t in [('in',start),('out',end)]:
                closest=g['near_vocal_s'][0 if point=='in'else 1]
                local=min((max(a-t,t-b)for a,b in ref['vocal_activity'][r]),default=100000)
                check(closest<=local+.00001 and (abs(closest-local)<.00001 or closest>=min(t,length-t)-.00001),'crop vs full source')
                check(closest>tau['anchor'],('vocal risk at full credit',k))
                edge.append(dict(id=k,side=point,nearest_s=round(closest,7),full_margin_s=round(closest-tau['anchor'],7),partial_may_cross=closest<2*tau['anchor']))
        if task in ('r02','r04','r06'):
            pad=.2 if task=='r04' else 0
            check(v['start']>pad+tau['start'] and v['end']<=length-pad-tau['end'],(task,k,'not enough audio'))
            if v['end']-v['start']<j['min_interval']+tau['start']+tau['end']:
                extra.append(dict(id=k,why='duration_constraint',span=v['end']-v['start'],minimum=j['min_interval']))
            if task=='r02' and v['end']-v['last']<.04+tau['end']+tau['last']:
                extra.append(dict(id=k,why='last_and_release_distinct_fields',last_note_ms=round(1000*(v['end']-v['last']),5)))
        if task=='r01':check(1.5+tau['time']<v['time']<length-2.5-tau['time'],k)
        if task=='r07':
            for f,h in [('cut1','cut2'),('cut2','cut3'),('cut3','cut4')]:log('cut',v[f],v[h],k+f,k+h,tau[f],tau[h])
    return dict(status='PASS',comparisons=comparisons,closest=min(comparisons,key=lambda z:z['gap_nonzero_ms'],default=None),
        interpolation=special,shared_across_stems=dual,clip_edges=edge,within_event_constraints=extra,
        scope='Nearby alternative events in same reel and field. Release, last onset, and cross-channel handoffs are separate fields. Contract constraints still apply.')
if __name__=='__main__':
    results={q.name:measure(q.name)for q in sorted((ROOT/'tasks').glob('r??'))}
    for t,r in results.items():print(t,len(r['comparisons']),r['closest'],len(r['shared_across_stems']),r['within_event_constraints'])
    (ROOT/'review/windows.json').write_text(json.dumps(dict(status='PASS_TIMING_WINDOWS',tasks=results),indent=2,allow_nan=False)+'\n','utf8')
