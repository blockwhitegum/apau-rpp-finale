"""Rebuild all three roles in a NEW temporary tree, then compare original ZIPs.
Read-only on both source libraries and released packages; records only the comparison.
The optional --infer flag repeats model inference from an existing, local checkpoint.
"""
from pathlib import Path
import os, subprocess, sys, hashlib, json, tempfile, shutil, zipfile, argparse, time
ROOT=Path(__file__).resolve().parents[1]
def data(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def ensure(q,r):
    if not q:raise RuntimeError(r)
def copy(p,target):
    target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(p,target)
def compare(a,b):
    with zipfile.ZipFile(a)as x,zipfile.ZipFile(b)as y:
        names=set(x.namelist())|set(y.namelist())
        return [n for n in sorted(names) if n not in x.namelist()or n not in y.namelist()or x.read(n)!=y.read(n)]
def main():
    opts=argparse.ArgumentParser()
    opts.add_argument('--infer',action='store_true')
    args=opts.parse_args()
    source=Path(os.environ.get('RPP_LIBRARY',ROOT.parent/'apau_rpp_library')).resolve()
    prior=ROOT.parent/'apau_music_post_pack'
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8',RPP_LIBRARY=str(source),OPENBLAS_NUM_THREADS='1',APAU_WORKERS='3')
    with tempfile.TemporaryDirectory(dir=ROOT/'tmp',prefix='recheck_')as td:
        parent=Path(td);base=parent/'fresh';base.mkdir()
        ensure(base.resolve().is_relative_to((ROOT/'tmp').resolve()),base)
        ensure(shutil.disk_usage(base).free>7*10**9,'need 7 GB free scratch space')
        for n in ['tools','tests','docs','shared','review/reports','review/iteration']:
            shutil.copytree(ROOT/n,base/n,ignore=shutil.ignore_patterns('__pycache__','*.png'))
        # Only the old source ledger and deduplication index. No earlier answers.
        for p in [prior/'audit/dedup_and_leakage_report.json',*prior.glob('tasks/pe*/evaluator/private/ledger.json')]:
            copy(p,parent/'apau_music_post_pack'/p.relative_to(prior))
        (base/'tmp/separation').mkdir(parents=True)
        c=ROOT/'tmp/separation'
        if not args.infer:
            for p in c.glob('*.npz'):copy(p,base/'tmp/separation'/p.name)
        else:
            path='hub/torchaudio/models/hdemucs_high_trained.pt'
            ensure(sha(c/path)=='a004b2790d73ffeaa535db458a1a79b539dfdbafbccc31f275d07e632ebd7816','checkpoint changed')
            copy(c/path,base/'tmp/separation'/path)
        stages=[]
        def run(command):
            print('Rechecking',command,flush=True)
            args=command.split(' ')
            commands=[sys.executable,'-B','-X','utf8',*args]if not command.startswith('node ')else args
            r=subprocess.run(commands,cwd=base,encoding='utf8',errors='replace',capture_output=True,env=env)
            ensure(r.returncode==0,(command,r.stdout[-750:],r.stderr[-1350:]))
            stages.append(command)
        for pr in ['pairs','build','verify_sources','probes','pages','exposure','archive_compare','ear_checks']:
            run('tools/'+pr+'.py')
        run('tools/package.py inputs')
        if args.infer:run('tools/separate.py tasks tmp/separation')
        hashes={path:h for routes in data(ROOT/'review/matrices_verified.json')['tasks'].values()for q in routes.values()for path,h in q['local_feature_hashes'].items()}
        changed=[name for name,h in hashes.items()if sha(base/'tmp/separation'/name)!=h]
        print(len(hashes),'public PCM analyses compared, byte differences',len(changed),flush=True)
        for s in ['tools/diagnostics.py --mode leaders','tools/reel_probes.py','tools/sensitivity.py','tools/priority.py','tests/windows.py','tests/run.py','tests/workflow.py','tools/release.py','node tests/browser.cjs','node tests/priority.cjs','tools/package.py evaluators']:run(s)
        results=[];differences={}
        for item in data(ROOT/'dist/manifest.json'):
            key=item['path'];p=ROOT/'dist'/key;dev=base/'dist'/key
            original=sha(p);other=sha(dev)
            ensure(original==item['sha256'],key)
            if original!=other:differences[key]=compare(p,dev)
            results.append(dict(name=key,original=original,rebuilt=other,identical=original==other))
        reports=['index.html','release_status.json','dist/manifest.json','dist/SHA256SUMS.txt',
          *['review/'+q for q in ['results.csv','source_ledger.csv','works.csv','exposure.json','sources_verified.json','isolation.json',
               'versions.json','versions.csv','listen_checks.json','harmony_phrases.csv','harmony_hits.csv','windows.json','sensitivity.json','stem_actions.csv','priority.html','examples/script.json','examples/a03_script.wav','examples/a08_script.wav','examples/a17_script.wav','regression.json',
               'workflow.json','browser_checks.json','priority_verified.json']]]
        matched={name:sha(ROOT/name)==sha(base/name) for name in reports}
        ok=not differences and all(matched.values()) and not changed
        report=dict(status='PASS_CLEAN_REBUILD'if ok else 'NEEDS_INVESTIGATION',model_inference_repeated=args.infer,
            original_recordings=True,old_answer_keys=False,old_inputs=['source ledgers','deduplication index'],
            historical_experiments='copied as prior evidence, not regenerated',shared_checkpoint=True if args.infer else None,
            analyses=len(hashes),analysis_hash_changes=changed,repeated_stages=stages,archives=results,
            differing_entries=differences,identical_reports=matched,independent_human=False)
        (ROOT/'review/rebuilt.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
        print(report['status'],len(results),'archives',len(matched),'evidence files',flush=True)
        ensure(ok,(differences,[k for k,v in matched.items()if not v],changed))
if __name__=='__main__':main()
