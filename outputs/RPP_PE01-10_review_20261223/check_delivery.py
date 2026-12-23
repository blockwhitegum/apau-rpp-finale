"""Re-score recorded outputs and compare local split editions. Never rebuild or write into any pack."""
import sys, csv, zipfile, json, subprocess, collections, tempfile, hashlib, os
from check_inputs import OUT,PACK,get_json,write_json,score_task
from apau_post.catalog import TASK_IDS,WHITELIST,get_project_entry
from pathlib import Path

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def normsha(p):
    if p.suffix in ('.wav','.mp3','.zip'):
        return sha(p)
    return hashlib.sha256(p.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
def inspect():
    report={}
    repos=[PACK.parent/name for name in ('apau_editorial_delivery_pack','apau_broadcast_qc_pack','apau_live_showcontrol_pack')]
    report['split_editions']={}
    keys={}
    for r in repos:
        status=get_json(r/'release_status.json')
        for t in status['tasks']: keys[t]=r
        head=subprocess.check_output(['git','-C',str(r),'rev-parse','--short','HEAD'],text=True).strip()
        core=['apau_post/'+p+'.py' for p in ('scorers','render','scoring','matching')]
        diff=[f for f in core if normsha(r/f)!=normsha(PACK/f)]
        report['split_editions'][r.name]=dict(head=head,scoring_files_different=diff,status=status)
    assert sorted(keys)==sorted(TASK_IDS)
    report['zip_checks']=[]
    for record in get_json(PACK/'dist/manifest.json')['archives']:
        z=PACK/record['zip']
        with zipfile.ZipFile(z) as h:
            names=h.namelist()
            private=any('private' in Path(n).parts for n in names)
            includes_lib=any('apau_post/' in n for n in names)
            report['zip_checks'].append(dict(name=z.name,hash_match=sha(z)==record['sha256'],has_private=private,has_apau_post=includes_lib))
    with tempfile.TemporaryDirectory() as d:
        with zipfile.ZipFile(PACK/'dist/evaluator/pe06-evaluator.zip') as z:
            assert all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in z.namelist())
            z.extractall(d)
        # -I keeps the working checkout off sys.path, as on a separate review machine.
        proc=subprocess.run([sys.executable,'-I','-B','evaluate.py','private/gold'],cwd=d,capture_output=True,text=True)
        report['clean_unzip_pe06']=dict(exit_code=proc.returncode,stderr_last=proc.stderr.strip().splitlines()[-1:] or None)
    report['tasks']={}
    results=[]
    ledger_hashes={}
    for t in TASK_IDS:
        d=PACK/'tasks'/t
        pr=d/'evaluator/private'
        gold=pr/'gold'
        req=get_json(d/'input/answer_contract.json')['deliverables']
        actual=sorted(p.name for p in gold.iterdir())
        ls=get_json(pr/'ledger.json')['entries']
        for e in ls:
            name=e['source_file']
            if name in ledger_hashes:continue
            key=e['source_key']
            _,folder,_=get_project_entry(key)
            p=folder/name
            if p.is_file():
                h=sha(p)
            else:
                with zipfile.ZipFile(folder/WHITELIST[key]['inst_zip']) as z:
                    h=hashlib.sha256(z.read(name)).hexdigest()
            ledger_hashes[name]=dict(match=h==e['source_sha256'],sha256=h,visibility=e['visibility'])
        comparison=[p for f in [d/'input',pr] for p in f.rglob('*') if p.is_file() and p.suffix.lower() in ('.json','.wav','.csv','.md')]
        diffs=[]
        for p in comparison:
            q=keys[t]/p.relative_to(PACK)
            if not q.exists() or normsha(p)!=normsha(q):diffs.append(str(p.relative_to(d)))
        no_fixture=score_task(t,gold,judge_fixture=False)
        report['tasks'][t]=dict(edition=keys[t].name,files_checked=len(comparison),different=diffs,
           requested=req,gold_delivered=actual,missing_in_gold=sorted(set(req)-set(actual)),human_review_files=len([p for p in (pr/'reviews').rglob('*') if p.is_file()]),
           no_fixture={k:no_fixture[k] for k in ('program_final_norm','final_score','pending_range','status')})
        ref=get_json(pr/'baselines/results.json')
        for name,r in ref.items():
            work=PACK/'work/baselines'/t/name
            answer=score_task(t,work,judge_fixture=name in ('gold','valid_variant'))
            fields=['program_gross_norm','program_final_norm','gross_upper_bound','pending_range','status','fixture_final_score','final_score']
            results.append(dict(tid=t,name=name,record_match=all(answer[k]==r[k] for k in fields),**{k:answer[k] for k in fields}))
        print(t,report['tasks'][t]['missing_in_gold'],diffs,flush=True)
    report['ledger_audio']=ledger_hashes
    report['replay']=results
    a=[r for r in results if r['name'] not in ('gold','valid_variant')]
    report['summary']=dict(record_matches=sum(r['record_match'] for r in results),exercises=len(a),
        gross_upper_above_35=sum(r['gross_upper_bound']>35 for r in a),
        pending_upper_above_30=sum(r['pending_range'][1]>30 for r in a),
        blind_above_5=[r['tid'] for r in a if r['name']=='blind' and r['program_final_norm']>5],
        hedge_above_10=[r['tid'] for r in a if r['name']=='hedge' and r['program_final_norm']>10],
        gold_missing_files=[t for t,x in report['tasks'].items() if x['missing_in_gold']],
        hash_count=len(ledger_hashes),hash_match=sum(r['match'] for r in ledger_hashes.values()),
        zip_hash_match=sum(r['hash_match'] for r in report['zip_checks']))
    print(report['summary'],report['clean_unzip_pe06'])
    write_json(OUT/'delivery_checks.json',report)
if __name__=='__main__':
    inspect()
