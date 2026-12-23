"""Track exact reuse of sources, projects and public PE01–10 source intervals. Never reads PE answers."""
from source import ROOT, read, write, csvfile, ensure, sha, Path, collections
from decimal import Decimal
from itertools import chain

def merge(parts):
    merged=[]
    for a,b in sorted(parts):
        if merged and merged[-1][1]>=a:merged[-1][1]=max(merged[-1][1],b)
        else:merged.append([a,b])
    return merged
def main():
    old=ROOT.parent/'apau_music_post_pack'
    selected=read(old/'audit/dedup_and_leakage_report.json')['dedup']
    oldr={v:k for k,v in selected['rpp_hashes'].items()}
    oldm={v:k.split(':')[0]for k,v in selected['mp3_hashes'].items()}
    oldfiles=collections.defaultdict(list);log={}
    for file in sorted((old/'tasks').glob('pe*/evaluator/private/ledger.json')):
        name=file.parts[-4];log[name]=sha(file)
        for row in read(file)['entries']:
            if row['visibility']=='input':oldfiles[row['source_sha256']].append((name,row))
    ensure(len(log)==10 and len(oldr)==14,len(log))
    tasks={};tab=[]
    for task in sorted((ROOT/'tasks').glob('r??')):
        data=read(task/'private/ledger.json')
        proj={}
        for r,p in data['projects'].items():
            prev=oldm.get(p['audio_sha256'])or oldr.get(p['rpp_sha256'])
            proj[p['project']]=dict(rpp_sha256=p['rpp_sha256'],media_sha256=p['audio_sha256'],
                prior_work=prev,identical_rpp=oldr.get(p['rpp_sha256']),known_project=bool(prev))
        arr=[]
        for g in data['audio']:
            sr=g['source_rate']
            idx=g['source_sha256']
            start,stop=g['start_sample'],g['end_sample']
            matches=[]
            for name,row in oldfiles.get(idx,[]):
                a,b=(round(Decimal(str(row[n]))*sr)for n in ('source_start_s','source_end_s'))
                x,y=max(start,a),min(stop,b)
                if x<y:
                    matches.append(dict(prior=name,source_samples=[x,y],new_reel_s=[(x-start)/sr,(y-start)/sr]))
            merged=merge(z['source_samples']for z in matches)
            reused=sum(y-x for x,y in merged)
            entry=dict(task=task.name,roll=g['roll'],file=g['output'],source_sha256=idx,
                 source_rate=sr,start_sample=start,end_sample=stop,seconds=(stop-start)/sr,
                 previously_used_file=idx in oldfiles,overlap_s=reused/sr,overlap_intervals=matches)
            arr.append(entry)
            tab.append({k:v for k,v in entry.items()if k!='overlap_intervals'}|
                dict(earlier_inputs=' '.join(sorted({h['prior']for h in matches})),
                affected_regions=json_str([h['new_reel_s']for h in matches])))
        byroll=collections.defaultdict(list)
        for w in arr:
            for k in w['overlap_intervals']:byroll[w['roll']].append(k['new_reel_s'])
        tasks[task.name]=dict(projects=proj,files=arr,overlap_files=sum(f['overlap_s']>0 for f in arr),
            overlap_reels=len(byroll),file_seconds=sum(f['seconds']for f in arr),overlap_file_seconds=round(sum(f['overlap_s']for f in arr),6),
            reel_seconds=sum(p['duration_s']for p in data['projects'].values()),
            overlap_reel_seconds=round(sum(b-a for parts in byroll.values() for a,b in merge(parts)),6),
            affected_reels=sorted(byroll),unseen_claim=False)
    def group(ts):
        p={k:x for t in ts for k,x in t['projects'].items()}
        return dict(projects=len(p),same_rpp=sum(bool(x['identical_rpp']) for x in p.values()),
           known_works=sum(x['known_project'] for x in p.values()),additional_works=sum(not x['known_project']for x in p.values()),
           files=sum(len(x['files'])for x in ts),source_files=len({y['source_sha256']for x in ts for y in x['files']}),
           prior_tasks_covered=sorted({q['prior_work'].split('-')[0]for q in p.values() if q['known_project']}),
           **{key:round(sum(t[key]for t in ts),6)for key in ['overlap_files','overlap_reels','file_seconds','overlap_file_seconds','reel_seconds','overlap_reel_seconds']})
    res=dict(scope='Prior PE public input rows, exact source hashes and source seconds converted at current file rate. Reels count simultaneous stems once. No inference about other recordings or public availability.',prior_ledger_hashes=log,
         tasks=tasks,all=group(list(tasks.values())),pilot=group([v for k,v in tasks.items()if k!='r07']))
    write(ROOT/'review/exposure.json',res);csvfile(ROOT/'review/exposure.csv',tab)
    print(res['all']);print(res['pilot'])
    for t,v in tasks.items():print(t,v['overlap_reel_seconds'],v['affected_reels'])
def json_str(l):
    import json
    return json.dumps(l,separators=(',',':'))
if __name__=='__main__':main()
