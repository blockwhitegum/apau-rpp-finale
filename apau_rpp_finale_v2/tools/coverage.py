"""Count opportunities across the frozen library, separating duplicate saves from works.
A name, configuration or marker is only a possible clue, never an added answer.
"""
from source import *
def summary(p):
    b=p.read_bytes()
    ensure(b.startswith(b'<REAPER_PROJECT'),p)
    sigs=[]
    block=b.split(b'  <TEMPOENVEX',1)
    if len(block)>1:
        block=block[1].split(b'\n  >')[0]
        for q in re.findall(rb'^\s*PT\s+([^\r\n]+)',block,re.M):
            v=q.split()
            if len(v)>=4 and int(v[3])>0:
                s=int(v[3]);sigs.append((s&65535,s>>16))
    text=re.findall(rb'^\s*TKM\s+(\S+)\s+(.+?)\s+\S+\s+\S+\s*$',b,re.M)
    comments=[v.strip(b' "').decode('utf-8','replace') for k,v in text if v.strip(b' "')]
    tracks=[v.decode('utf-8','replace').strip(' "').upper() for v in re.findall(rb'^    NAME ([^\r\n]*)',b,re.M)]
    return dict(sha256=hashlib.sha256(b).hexdigest(),nonempty_take_markers=len(comments),
        meter_changes=sum(a!=q for a,q in zip(sigs,sigs[1:])),special_then_four=sum(
            a in [(2,4),(3,4),(5,4),(6,4)]and q==(4,4)for a,q in zip(sigs,sigs[1:])),
        scratch_track=any(re.search(r'\bSCRATCH$',n)for n in tracks),
        cues=sorted(set(comments)))
def main():
    mappings={r['folder_relpath']:r['work_code']for r in CAT}
    roles=collections.defaultdict(set)
    for t in sorted((ROOT/'tasks').glob('r??')):
        for rec in read(t/'private/ledger.json')['projects'].values():
            roles[mappings[Path(rec['project']).parent.as_posix()]].add(t.name)
    source=[r for r in CAT if r['apau_used_by']=='unused'and r['primary_project_file']and r['mp3_count']>0]
    work=collections.defaultdict(list)
    for r in source:work[r['work_code']].append(r)
    known={h for r in CAT if r['apau_used_by']!='unused'for h in r.get('mp3_all_sha256',[])}
    rows=[];datasets={};files=0;variants=set()
    ensure(len(work)==len(set(r['mp3_sha256']for r in source)),'check duplicate IDs')
    for code,items in sorted(work.items()):
        audio={h for x in items for h in x['mp3_all_sha256']}
        ensure(not known.intersection(audio),('previously used',code))
        ensure(len({x['mp3_sha256']for x in items})==1,'same code different source')
        files_in={}
        for item in items:
            folder=LIB/item['folder_relpath']
            for p in sorted(folder.glob('*.rpp*')):
                detail=summary(p)
                variants.add(detail['sha256']);files+=1
                if p.relative_to(LIB).as_posix()==item['primary_project_file']:ensure(detail['sha256']==item['rpp_sha256'],p)
                files_in[p.relative_to(LIB).as_posix()]=detail
        def good(k):return any(v[k]for v in files_in.values())
        include=sorted(roles.get(code,set())-{'r07'})
        n=len({q for v in files_in.values()for q in v['cues']})
        for rec in files_in.values():rec.pop('cues')
        datasets[code]=files_in
        rows.append(dict(code=code,folder_copies=len(items),saves=len(files_in),unique_saves=len(set(v['sha256']for v in files_in.values())),
            main_source_index_hash=items[0]['mp3_sha256'],pair=any(s['has_inst_mp3']for s in items),stems=any(s['has_wav_stems']for s in items),
            scratch=good('scratch_track'),meter_change=good('meter_changes'),return_to_four=good('special_then_four'),
            take_notes=n>0,unique_nonempty_note_texts=n,has_pdf=any(s['has_pdf'] for s in items),
            pilot=','.join(include),research='r07' in roles.get(code,set())))
    csvfile(ROOT/'review/opportunities.csv',rows)
    def stat(k):
        f=[r for r in rows if r[k]]
        t={'pair':'r02','stems':'r06','scratch':'r04','return_to_four':'r03','meter_change':'r03','take_notes':'r01'}.get(k)
        return dict(works=len(f),in_any_pilot=sum(bool(x['pilot'])for x in f),used_for_this_task=sum(t in x['pilot']for x in f)if t else None,
                    task=t,unassigned=[r['code']for r in f if (t and t not in r['pilot'])or(not t and not r['pilot'])])
    feature={k:stat(k)for k in ('pair','stems','scratch','return_to_four','take_notes','meter_change','has_pdf')}
    brief=dict(catalog_rows=len(CAT),historical_rows=sum(q['apau_used_by']!='unused'for q in CAT),
        unused_with_audio_and_project=len(source),distinct_works=len(rows),folders_without_audio_project=len([q for q in CAT if q['apau_used_by']=='unused'])-len(source),
        inspected_saves=files,distinct_saves=len(variants),pilot_works=sum(bool(r['pilot'])for r in rows),
        including_hold=sum(bool(r['pilot'])or r['research']for r in rows))
    ensure(brief['pilot_works']==31 and brief['including_hold']==33,'coverage')
    result=dict(index_sha256=sha(LIB/'rpp_catalog.json'),basis='Catalog unused flag reflects older transcription/game series only. Per code, all discovered direct *.rpp* saves. Name and signature clues only.',
      summary=brief,signals=feature,saves=datasets)
    write(ROOT/'review/opportunities.json',result)
    print(brief)
    for k,v in feature.items():print(k,v)
if __name__=='__main__':main()
