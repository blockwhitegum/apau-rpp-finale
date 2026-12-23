"""Produce three genuinely separate archives per task plus an individually portable evaluator."""
from pathlib import Path
import json,hashlib,os,sys,zipfile,re,shutil,struct,io,csv
from source import ROOT,LIB,sha,read,write,csvfile,ensure,sf
from plans import TITLES
from build import locks
DIST=ROOT/'dist'
def archive(role,t):
    return (DIST/'hold' if t=='r07' else DIST)/role/(t+'.zip')
PUBLIC={'index.html','render.py','job.json','prompt.md','usage.md','requirements.txt','answer.stub.json'}
FIRST={'index.html','readme.md'}
ENTRY={'evaluate.py','signoff.py','listening.py','README.md'}
def paths(d):
    return {p.relative_to(d).as_posix():p for p in d.rglob('*') if p.is_file()and '__pycache__' not in p.parts}
def inspect(base):
    t=base.name
    j=read(base/'input/job.json')
    ledger=read(base/'private/ledger.json')
    ref=read(base/'private/reference.json')
    out={}
    expected={'audio/'+f for r in j['reels']for f in r['files']}
    for role,white in [('input',PUBLIC),('listener',FIRST)]:
        db=paths(base/role)
        ensure(set(db)==white|expected,(t,role,set(db)^(white|expected)))
        for name,p in db.items():
            ensure(re.fullmatch(r'[a-z0-9._/]+',name) and not '..'in name,(role,name))
            if name.endswith('.wav'):
                with p.open('rb')as f:head=f.read(44)
                ensure(len(head)==44 and head[:4]==b'RIFF' and head[8:16]==b'WAVEfmt ' and head[36:40]==b'data',(t,p,'chunks'))
                ensure(struct.unpack('<I',head[40:])[0]+44==p.stat().st_size,(t,'extra WAV chunks'))
                ensure(sha(p)==next(g['sha256']for g in ledger['audio']if 'audio/'+g['output']==name),(t,name))
                continue
            s=p.read_text('utf-8-sig')
            banned=['apau_rpp_library','_inst.mp3','.rpp-bak','.rpp.mid','reference.json','ledger.json',
                    'source_check.json','/private/','file://','C:/Users/',r'C:\Users','http://','https://',
                    'harmony_options','approval_id','recomputed','fit_pair','B09-MELODY','PREEXISTING_SESSION']
            banned+=[Path(g['media']).name for g in ledger['projects'].values()]
            banned+=[o['rpp_sha256']for o in ledger['projects'].values()]
            banned+=[o['source_sha256']for o in ledger['audio']]
            ensure(not any(w.lower()in s.lower() for w in banned),(t,p,[w for w in banned if w.lower()in s.lower()]))
            if p.suffix=='.html':
                ensure('@@' not in s and 'const DATA='in s,(t,p,'template'))
                blob=json.JSONDecoder().raw_decode(s.split('const DATA=',1)[1])[0]
                ensure(set(blob)=={'role','job','material_id','waves','criteria','digests'}and blob['role']==role,'payload keys')
                exp=j if role=='input'else {k:v for k,v in j.items()if k not in ('review','marking','tau')}
                ensure(blob['job']==exp and (role=='input' or not blob['criteria']),'unexpected workbench')
                ensure(set(blob['waves'])=={Path(f).name for f in expected},'unlisted signals')
                ensure(blob['digests']=={Path(rel).name:sha(db[rel])for rel in expected},'wrong public check')
                # Check answered numerical times only against authored prose and code, not waveform bins.
                s=s[:s.index('const DATA=')]+json.dumps(blob['job'],ensure_ascii=False)+s[s.index('const $='):]
            coords={f'{x:.6f}' for g in ref['targets']for k,x in g['values'].items() if isinstance(x,float) and k not in ('beats',)}
            ensure(not any(v in s for v in coords),(role,name,'unexpected precise key'))
        out[role]=dict(file_count=len(db),audio=len(expected),strict_allowlist=True,public_text_scan=True,
                       answer_coordinate_scan=True,wav_header_only=True,answer_files=0)
    return out
def create(name,files):
    name.parent.mkdir(parents=True,exist_ok=True)
    tmp=name.with_suffix('.building')
    with zipfile.ZipFile(tmp,'w',allowZip64=True)as f:
        for rel,path in sorted(files.items()):
            if not isinstance(path,bytes) and not path.is_file():raise FileNotFoundError(path)
            zi=zipfile.ZipInfo(rel,(2026,12,23,0,0,0));zi.create_system=3;zi.external_attr=0o100644<<16
            zi.compress_type=zipfile.ZIP_STORED if rel.endswith(('.wav','.zip'))else zipfile.ZIP_DEFLATED
            f.writestr(zi,path if isinstance(path,bytes)else path.read_bytes())
    with zipfile.ZipFile(tmp)as f:
        ensure(set(f.namelist())==set(files) and f.testzip()is None,(name,'zip corruption'))
    tmp.replace(name)
    h=sha(name)
    name.with_suffix('.zip.sha256').write_text(h+'  '+name.name+'\n','ascii')
    return dict(path=name.relative_to(ROOT).as_posix(),bytes=name.stat().st_size,files=len(files),sha256=h)
def inputs():
    results={}
    for t in TITLES:
        base=ROOT/'tasks'/t
        results[t]=inspect(base)
        for role in ('input','listener'):
            create(archive(role,t),paths(base/role))
        print('public',t,flush=True)
    write(ROOT/'review/isolation.json',results)
def evaluators():
    for t in TITLES:
        base=ROOT/'tasks'/t
        inspect(base)
        locked=read(base/'private/lock.json')
        for k,h in locked.items():ensure(sha(base/k)==h,('changed after lock',t,k))
        files={n:base/n for n in ENTRY}
        for folder in ('input','private'):
            for rel,p in paths(base/folder).items():
                if rel.startswith('fixture/')and rel.endswith('.wav'):continue
                files[folder+'/'+rel]=p
        files['distribution/listener.zip']=archive('listener',t)
        # The public tree is already present in full. Only listener materials are separately sealed.
        for mode in ('raw','separated'):
            d=ROOT/'review/controls'/mode/t
            if not d.is_dir():continue
            o=read(d/'overview.json')
            ensure(o['public_archive']==sha(archive('input',t))and 'dsp'in o['end_to_end'],('rerun sealed controls',t,mode))
            for name,p in paths(d).items():
                if p.suffix in ('.json','.csv'):files['evidence/'+mode+'/'+name]=p
        if t in ('r02','r03'):
            for mode in ('raw','separated'):
                d=ROOT/'review/reel_tests'
                results=read(d/f'{t}_{mode}.json')
                ensure(results['public_archive']==sha(archive('input',t)) and not results['over_30'],'filters changed')
                for ext in ('csv','json'):files['evidence/filters/'+mode+'.'+ext]=d/f'{t}_{mode}.{ext}'
            files['evidence/previous/sensitivity.json']=json.dumps(read(ROOT/'review/sensitivity.json')['tasks'][t],indent=2,ensure_ascii=False).encode()
        if t=='r02':
            for n in ('harmony_hits.csv','harmony_phrases.csv'):files['evidence/'+n]=ROOT/'review'/n
        if t=='r06':files['evidence/stem_actions.csv']=ROOT/'review/stem_actions.csv'
        contents=(ROOT/'review/versions.csv').read_text('utf-8-sig').splitlines()
        lines=[contents[0]]+[s for s in contents[1:] if s.startswith(t+',')]
        ensure(len(lines)==1+len(read(base/'private/reference.json')['targets']),'versions rows')
        files['evidence/versions.csv']=('\ufeff'+'\r\n'.join(lines)+'\r\n').encode()
        files['evidence/windows.json']=json.dumps(read(ROOT/'review/windows.json')['tasks'][t],indent=2).encode()
        for f in ['controls_public.py','strong.py','more.py','phrase_controls.py','separate.py']:
            files['evidence/tools/'+f]=ROOT/'tools'/f
        for f in ['independent_render.py','run.py','workflow.py']:
            files['evidence/tests/'+f]=ROOT/'tests'/f
        files['evidence/diagnostics.json']=json.dumps(read(ROOT/'release_status.json')['tasks'][t],ensure_ascii=False,indent=2).encode()
        files['evidence/regression.json']=json.dumps(read(ROOT/'review/regression.json')['tasks'][t],ensure_ascii=False,indent=2).encode()
        files['evidence/workflow.json']=json.dumps(read(ROOT/'review/workflow.json')['tasks'][t],ensure_ascii=False,indent=2).encode()
        files['evidence/browser.json']=json.dumps(next(v for v in read(ROOT/'review/browser_checks.json')['results'] if v['task']==t),ensure_ascii=False,indent=2).encode()
        files['evidence/sources_verified.json']=json.dumps(read(ROOT/'review/sources_verified.json')['tasks'][t],ensure_ascii=False,indent=2).encode()
        files['evidence/isolation.json']=json.dumps(read(ROOT/'review/isolation.json')[t],ensure_ascii=False,indent=2).encode()
        files['evidence/known_exposure.json']=json.dumps(read(ROOT/'review/exposure.json')['tasks'][t],ensure_ascii=False,indent=2).encode()
        ensure(all(not re.search(r'\.(mp3|rpp|rpp-bak|npz|pth|pyc)$',k)for k in files),'forbidden files')
        announce=dict(task=t,role='EVALUATOR_ONLY',release='HOLD_DIAGNOSTIC' if t=='r07' else 'LOCAL_PILOT_ONLY',
            copyright='REDISTRIBUTION_UNVERIFIED',training=False,unseen_claim=False,human_reference='PENDING',independent_model='PENDING',formal_score=None,
            inputs=sha(archive('input',t)),listener=sha(archive('listener',t)))
        files['release_status.json']=json.dumps(announce,ensure_ascii=False,indent=2).encode()
        files['requirements.txt']=base/'input/requirements.txt'
        files['evidence/recheck.py']=ROOT/'tests/recheck.py'
        files['evidence/source_rules.py']=ROOT/'tools/verify_sources.py'
        files['evidence/SAFETY.md']=ROOT/'docs/复核边界.md'
        if t in ('r05','r06'):
            old=ROOT/'review/iteration/phrase_controls_1'/t
            for variant in ('raw','separated'):
                d=old/variant
                if d.is_dir():
                    for key in ('overview.json','matrix.csv','dsp_wav.json'):
                        files['evidence/previous/'+variant+'/'+key]=d/key
        if t in ('r02','r03','r07'):
            names={'r02':['initial_r02','fifth_filter_r02','seventh_r02'],'r03':['strong_r03','expanded_r03'],'r07':['strong_r07']}[t]
            for name in names:
                file=ROOT/'review/reports'/(name+'.json')
                result=read(file)
                prev=result['summary'] if 'summary' in result else {k:[v['program_gross_norm'],v.get('program_final_norm',v['program_gross_norm'])]for k,v in result.items() if isinstance(v,dict)and 'program_gross_norm'in v}
                files['evidence/previous/'+name+'.json']=json.dumps(dict(status='SUPERSEDED_DEVELOPMENT',source_report_sha256=sha(file),scores=prev),indent=2).encode()
        create(archive('evaluator',t),files)
        print('evaluator',t,flush=True)
    manifest=[]
    for role in ['input','listener','evaluator']:
        for t in TITLES:
            p=archive(role,t)
            with zipfile.ZipFile(p)as z:count=len(z.namelist())
            manifest.append(dict(task=t,role=role,path=p.relative_to(DIST).as_posix(),bytes=p.stat().st_size,sha256=sha(p),files=count,
                distribution='LOCAL_ONLY',eligible_for_pilot=t!='r07',formal_release=False))
    write(DIST/'manifest.json',manifest)
    (DIST/'SHA256SUMS.txt').write_text(''.join(x['sha256']+'  '+x['path']+'\n'for x in manifest),'ascii')
if __name__=='__main__':
    if sys.argv[1:]==['inputs']:inputs()
    elif sys.argv[1:]==['evaluators']:evaluators()
    else:raise SystemExit('usage: package.py inputs | evaluators')

