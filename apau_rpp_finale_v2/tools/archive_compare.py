"""Check which existing event witnesses also occur in the other local saves.
This is a date-independent comparison of versions, not an additional listener vote.
"""
from collections import defaultdict, Counter
from decimal import Decimal as D
from pathlib import Path
import re,json,csv
from verify_sources import Session,lib,root,load,save,sha,verify
EPS=.000002
def close(a,b):return abs(float(a)-float(b))<EPS
def ident(p):return p.relative_to(lib).as_posix()
def alternatives(p):
    copies=defaultdict(list)
    for f in sorted(p.parent.iterdir()):
        if f==p or not f.is_file() or not f.name.lower().endswith(('.rpp','.rpp-bak','.rpp.mid')):continue
        with f.open('rb')as fd:
            if fd.read(16)!=b'<REAPER_PROJECT ':continue
        if sha(f)!=sha(p):copies[sha(f)].append(f)
    return copies
def inspect(s,data,events):
    media=[q for q in s.media if q[2].casefold()==Path(data['media']).name.casefold()]
    if len(media)!=1: return dict(matched_media=False,reason='媒体文件名不唯一或在此版本中缺失',items=[])
    src=s.items[media[0][1]]
    verify(src['rate']==1,'unsupported rate')
    s.offset=src['pos']-src['offs']
    start=data['start_s']
    end=start+data['duration_s']
    tempo=[(float(t-s.offset),float(bpm),flag) for t,bpm,flag,line in s.t]
    old=[(q['sec']-data['media_offset'],q['bpm'],q.get('num',0)+65536*q.get('den',0)) for q in data['tempo']]
    same_map=len(tempo)==len(old)and all(close(t,u)and close(b,c)and f==g for (t,b,f),(u,c,g)in zip(tempo,old))
    captions=[]
    for line,item in s.captions.items():
        d=s.items[item]
        w=s.lines[line].strip().rsplit(' ',2)[0].split(maxsplit=2)
        captions.append(dict(track=s.tracks[d['track']]['name'],text=w[2].strip('"'),line=line,
                 t=float(d['pos']+(D(w[1])-d['offs'])/d['rate']-s.offset)))
    tracks={h['track']for e in events for h in e['witness'] if h['type']=='note'}
    notes=defaultdict(list)
    same_times=defaultdict(list)
    if tracks:
        for n in s.by_track('.*'):
            if start-.5<n['on']<end+.5:
                notes[n['track'],n['pitch']].append(n)
                same_times[n['pitch']].append(n)
    def match(h):
        if h['type']=='tempo':
            return [l for t,bpm,flag,l in s.t if close(t-s.offset,h['sec']-data['media_offset'])and
                       close(bpm,h['bpm'])and flag==h['num']+65536*h['den']]
        if h['type']=='take':
            return [q['line']for q in captions if q['track']==h['track']and q['text']==h['text']and close(q['t'],h['t'])]
        return [n['line']for n in notes[h['track'],h['pitch']]if close(h['on'],n['on'])and close(h['off'],n['off'])and h['vel']==n['vel']]
    items=[]
    for e in events:
        rows=[]
        for h in e['witness']:
            alt=match(h)
            fallback=[]
            if not alt and h['type']=='note':
                fallback=[dict(track=n['track'],line=n['line'],offset_ms=round(1000*(n['on']-h['on']),4))for n in same_times[h['pitch']]if abs(n['on']-h['on'])<=.010]
            rows.append(dict(line=h['line'],type=h['type'],matches=alt,other_attack_candidates=fallback))
        items.append(dict(id=e['id'],total=len(rows),found=sum(bool(r['matches'])for r in rows),
                   all_found=all(r['matches']for r in rows),loose_attack_matches=sum(bool(r['other_attack_candidates'])for r in rows),missing_by_type=dict(Counter(r['type']for r in rows if not r['matches'])),comparisons=rows))
    return dict(matched_media=True,media_offset=float(s.offset),same_time_map=same_map,items=items)
def main():
    project_rows=defaultdict(list)
    for d in sorted((root/'tasks').glob('r??')):
        src=load(d/'private/ledger.json')
        keys=load(d/'private/reference.json')['targets']
        for roll,data in src['projects'].items():
            project_rows[data['project']].append((d.name,roll,data,[q for q in keys if q['roll']==roll]))
    out={};view=[];votes=defaultdict(list)
    for file,reels in sorted(project_rows.items()):
        p=lib/file
        other=alternatives(p)
        verify(sha(p)==reels[0][2]['rpp_sha256'],p)
        out[file]=dict(selected_hash=sha(p),other_saves=[])
        for t,r,data,events in reels:
            for e in events:votes[t,e['id']]
        for h,paths in other.items():
            s=Session(paths[0])
            checks=[]
            for t,r,data,events in reels:
                detail=inspect(s,data,events)
                checks.append(dict(task=t,roll=r,**detail))
                for item in detail['items']:
                    votes[t,item['id']].append(item['all_found'])
            out[file]['other_saves'].append(dict(names=list(map(ident,paths)),sha256=h,checks=checks))
        for t,r,data,events in reels:
            for event in events:
                v=votes[t,event['id']]
                verdict='no_other_version'if not other else 'no_matching_media' if not v else 'all_versions' if all(v) else 'partial_versions' if any(v)else 'selected_only'
                view.append(dict(task=t,roll=r,id=event['id'],reference=file,additional_versions=len(other),versions_with_media=len(v),
                         versions_with_same_witnesses=sum(v),result=verdict))
    def summary(include):
        sel=[i for i in view if include or i['task']!='r07']
        projs={d['project'] for rows in project_rows.values()for t,r,d,e in rows if include or t!='r07'}
        return dict(projects=len(projs),projects_with_other_saves=sum(bool(out[k]['other_saves'])for k in projs),
            distinct_other_saves=sum(len(out[k]['other_saves'])for k in projs),targets=len(sel),also_found=sum(r['versions_with_same_witnesses']>0 for r in sel),
            results=dict(Counter(k['result']for k in sel)))
    report=dict(pilot=summary(False),all=summary(True),evidence_type='SAME_LINEAGE_NOT_INDEPENDENT_VOTES',
           compare='by track and text or pitch, velocity, onset and release, or meter and tempo at point, within 2 microseconds on the same named source',
           other_attack_candidates='different or edited notes, same MIDI pitch and onset within 10 ms anywhere in the arrangement. No claim of identity.',
           projects=out)
    view.sort(key=lambda r:(r['task'],r['roll'],r['id']))
    with (root/'review/versions.csv').open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.DictWriter(f,fieldnames=list(view[0]));w.writeheader();w.writerows(view)
    save(root/'review/versions.json',report)
    print(report['pilot'],report['all'])
    for r in view:
        if r['result']!='all_versions':print(r['task'],r['id'],r['result'])
if __name__=='__main__':main()
