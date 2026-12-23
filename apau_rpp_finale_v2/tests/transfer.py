"""Replay the extra transfer experiment using control code from the R03 evaluator ZIP.
Use the old evaluator itself for the previous scheme and compare every row.
"""
from pathlib import Path
import hashlib,sys,json,csv,shutil,zipfile,tempfile,os,subprocess
from importlib.util import spec_from_file_location,module_from_spec
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def ck(q,msg):
    if not q:raise RuntimeError(msg)
def module(p,n):
    spec=spec_from_file_location(n,p);obj=module_from_spec(spec);spec.loader.exec_module(obj);return obj
def run():
    out=ROOT/'review/transfer'
    plan=read(out/'plan.json');source=ROOT/'tmp/transfer/tasks/r03/input';pcm=ROOT/'tmp/transfer/pcm'
    sys.path.insert(0,str(ROOT/'tools'))
    from reel_probes import signals,rules,cue_features,sf,np
    ck(sha(ROOT/'dist/input/r03.zip')==plan['candidate_zip']and all(sha(ROOT/n)==h for n,h in plan['scripts'].items()),'frozen inputs')
    cd=read(ROOT/'review/exposure.json')
    used={z['media_sha256'] for v in cd['tasks'].values()for z in v['projects'].values()}
    used.update(read(ROOT.parent/'apau_music_post_pack/audit/dedup_and_leakage_report.json')['dedup']['mp3_hashes'].values())
    ck(not used.intersection({z['source_sha256']for z in plan['material']}),'source reuse')
    ck(len(set(z['source_sha256']for z in plan['material']))==plan['works'],'count')
    for a in plan['material']:
        b,=[z for z in plan['material']if z['source_sha256']==a['source_sha256']and z['roll']!=a['roll']]
        ck(b['event']!=a['event']and abs(b['start']-a['start'])>=20,'pair')
    root=ROOT/'tmp/transfer'
    j=read(out/'job.json')
    scores={}
    for name in ('raw','separated'):
        with tempfile.TemporaryDirectory()as wd:
            wd=Path(wd)
            shutil.copytree(source,wd/'input')
            with zipfile.ZipFile(ROOT/'dist/evaluator/r03.zip')as z:
                for n in ['controls_public','strong','more','phrase_controls']:
                    p=wd/(n+'.py')
                    p.write_bytes(z.read('evidence/tools/'+p.name))
                    ck(sha(p)==plan['scripts']['tools/'+p.name],n)
            args=[]
            if name=='separated':
                (wd/'pcm').mkdir()
                for w in plan['material']:
                    cache=pcm/('r03_'+w['roll']+'_'+w['wave_sha256'][:12]+'.npz')
                    with np.load(cache,allow_pickle=False)as x:ck(str(x['source_hash'])==w['wave_sha256'],'features')
                    shutil.copyfile(cache,wd/'pcm'/cache.name)
                args=['--cache','pcm']
            command=[sys.executable,'-I','-X','utf8','-B','controls_public.py','input','generated.json',*args]
            subprocess.run(command,cwd=wd,check=True)
            candidates=read(wd/'generated.json')
            features={}
            for r in plan['material']:
                file=wd/'input/audio'/(r['roll']+'.wav')
                ck(sha(file)==r['wave_sha256'],'identity')
                features[r['roll']]=signals(sf.read(file,always_2d=True)[0])|cue_features(r['cue'])
            sets=dict(rules(features));sets['all']=list(features)
        info=read(out/(name+'.json'));ref=read(out/'reference.json')
        prev=module(ROOT/'review/iteration/matched_reels/shared/evaluate.py','prev')
        now=module(ROOT/'tasks/r03/evaluate.py','now')
        with (out/(name+'.csv')).open(encoding='utf-8-sig')as f:rows=list(csv.DictReader(f))
        ck(len(rows)==len(set((r['method'],r['filter'])for r in rows))==info['controls']*len(sets)==info['rows'],'coverage')
        ids={};diffs=[];exact=[]
        for line in rows:
            source_list=candidates[line['method']]
            ans=dict(task='r03',events=[x for x in source_list['events']if x['roll'] in sets[line['filter']]])
            k=json.dumps(ans,sort_keys=True)
            if k not in ids:
                scored=now.metric(j,ref,ans)
                items=[item['detail']for item in scored['items']]
                oldparts=[round(.20*d.get('begin',0)+.35*d.get('down',0)+.20*d.get('next',0)+.25*d.get('pulses',0),8)for d in items]
                exact_old=round(100*(2*sum(oldparts)/(len(items)+len(ans['events']))),5)
                ck(exact_old==prev.metric(j,ref,ans)['program_gross_norm'],'previous credit mismatch')
                ids[k]=(scored['program_gross_norm'],exact_old)
            ck(ids[k][0]==float(line['current']) and abs(ids[k][1]-float(line['previous']))<=1.0001e-5,([line],ids[k]))
            if ids[k][1]!=float(line['previous']):diffs.append(dict(**line,old_evaluator=ids[k][1]))
            exact.append(dict(method=line['method'],filter=line['filter'],current=ids[k][0],previous=ids[k][1]))
            if [line['method'],line['filter']]==plan['primary']:ck(info['fixed_events']==ans and ids[k][0]==info['fixed_filtered']['current'],'fixed')
        for axis in ['previous','current']:
            for family in ['filtered','ordinary']:
                maximum=max(row[axis]for row in exact if (row['filter']=='all')==(family=='ordinary'))
                ck(maximum==info['best'][family+'_'+axis]['score'],'changed maximum')
        path=out/(name+'_verified.csv')
        with path.open('w',encoding='utf-8-sig',newline='')as f:
            writer=csv.DictWriter(f,fieldnames=list(exact[0]))
            writer.writeheader();writer.writerows(exact)
        scores[name]=dict(rows=len(rows),distinct=len(ids),over_previous=sum(float(x['previous'])>30 for x in exact),
             over_current=sum(float(x['current'])>30 for x in rows),best_current=max(v[0]for v in ids.values()),
             best_previous=max(v[1]for v in ids.values()),scores_sha256=sha(out/(name+'.csv')),verified_csv_sha256=sha(path),current_identical=True,old_formula_rounding=diffs)
        print(name,{k:v for k,v in scores[name].items() if k!='old_formula_rounding'},'rounding differences',len(diffs),flush=True)
    data=dict(status='PASS_EXTRA_TRANSFER_REPLAY',works=plan['works'],reels=plan['n'],plan_hash=sha(out/'plan.json'),
        shares_frozen_controls=True,overlap_with_pilot_or_PE=0,independent_model=False,human=False,results=scores)
    (out/'verified.json').write_text(json.dumps(data,indent=2)+'\n','utf8')
if __name__=='__main__':run()
