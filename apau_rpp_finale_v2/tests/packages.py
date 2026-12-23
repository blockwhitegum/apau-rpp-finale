"""Verify actual archives in empty per-role directories, including full CLI replay.
No reading source builders. Uses the project library only for the explicitly marked extra source stage.
"""
from pathlib import Path,PurePosixPath
import sys,os,hashlib,json,zipfile,tempfile,subprocess,re,collections
ROOT=Path(__file__).resolve().parents[1]
DIST=ROOT/'dist'
LIB=Path(os.environ.get('RPP_LIBRARY',ROOT.parent/'apau_rpp_library')).resolve()
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check(v,reason):
    if not v:raise RuntimeError(reason)
def call(cwd,cmd,ret=0):
    a=subprocess.run([sys.executable,'-I','-B','-X','utf8']+[str(x)for x in cmd],cwd=cwd,capture_output=True,encoding='utf8',errors='replace')
    check(a.returncode==ret,(cmd,a.returncode,a.stdout[-600:],a.stderr[-600:]))
    return a.stdout
def inventory(p):
    return {f.relative_to(p).as_posix():sha(f)for f in p.rglob('*')if f.is_file()}
def get_pack(dest,item):
    t=item['task'];role=item['role']
    p=DIST/item['path']
    check(p.resolve().is_relative_to(DIST.resolve()),item)
    check(p.stat().st_size==item['bytes']and sha(p)==item['sha256'],item)
    check(p.with_suffix('.zip.sha256').read_text('ascii').strip()==item['sha256']+'  '+p.name,item)
    check(p.name==t+'.zip' and p.parent.name==role,item)
    check(item['eligible_for_pilot']==(t!='r07') and not item['formal_release']and ('hold'in p.parts)==(t=='r07'),item)
    with zipfile.ZipFile(p)as f:
        files=f.namelist()
        check(len(files)==len(set(q.casefold()for q in files))==item['files'],('members',p))
        check(all(not PurePosixPath(q).is_absolute() and '..' not in PurePosixPath(q).parts and '\\'not in q and ':'not in q for q in files),p)
        check(not any(q.endswith(('.mp3','.rpp','.rpp-bak','.npz','.pt','.mid','.pdf','.pyc')) for q in files),p)
        check(not any(PurePosixPath(q).name in ['signoff.json','reference.html','review.html','arbitration.html','comparison.json']for q in files),'unsealed votes')
        if role!='evaluator':
            check(all(re.fullmatch('[a-z0-9_./]+',n)and 'private'not in n and 'evidence'not in n for n in files),p)
        f.extractall(dest)
    return dict(name=item['path'],files=item['files'],bytes=item['bytes'],sha256=item['sha256'])
def process(t,table):
    with tempfile.TemporaryDirectory(prefix='APAU_check_')as wd:
        tmp=Path(wd);candidate=tmp/'a';listener=tmp/'b';base=tmp/'c'
        report={r:get_pack(tmp/label,table[r])for r,label in [('input','a'),('listener','b'),('evaluator','c')]}
        j=read(candidate/'job.json')
        audio={'audio/'+w for f in j['reels']for w in f['files']}
        inp=inventory(candidate);blind=inventory(listener)
        check(inp==inventory(base/'input'),'candidate differs from evaluator '+t)
        check(set(inp)==audio|{'index.html','render.py','job.json','prompt.md','usage.md','requirements.txt','answer.stub.json'},t)
        check(set(blind)==audio|{'index.html','readme.md'},t)
        check(all(inp[k]==blind[k] for k in audio),'listener mismatch')
        check(sha(base/'distribution/listener.zip')==table['listener']['sha256'],'embedded listener')
        check(read(base/'release_status.json')['inputs']==table['input']['sha256'],'embedded candidate')
        check(read(base/'evidence/browser.json')['browser_print']['frames']==read(base/'evidence/regression.json')['first_audio']['frames'],'browser stale')
        check(read(base/'evidence/sources_verified.json')['verified_files']==len(audio),'source counts')
        for folder in (listener,candidate):
            s=(folder/'index.html').read_text('utf8')
            b=json.JSONDecoder().raw_decode(s.split('const DATA=',1)[1])[0]
            check(b['role']==('listener' if folder==listener else 'input'),t)
            check(set(b)=={'role','job','criteria','material_id','waves','digests'},'unexpected data')
            check(b['digests']=={k[6:]:inp[k]for k in audio},'file-hash UI')
            if folder==listener:check(not b['criteria'] and not {'review','tau','marking'}.intersection(b['job']),'review text in listener')
        # Legal blank delivery, produced by the public ZIP in an unrelated working directory.
        folder=tmp/'submission';folder.mkdir()
        (folder/'answer.json').write_bytes((candidate/'answer.stub.json').read_bytes())
        call(tmp,[candidate/'render.py',folder])
        reply=json.loads(call(tmp,[base/'evaluate.py',folder]))
        check(reply['program_gross_norm']==0 and reply['final_score']is None and reply['status']=='PENDING_REVIEW',t)
        detail=json.loads(call(tmp,[base/'evidence/recheck.py','--all']))
        check(all(row['bit_identical'] for row in detail['replays']),'replay PCM hash differs '+t)
        tested=json.loads(call(tmp,[base/'evidence/tests/run.py',base]).splitlines()[-1])
        check(tested==read(base/'evidence/regression.json'),'changed acceptance results '+t)
        out=call(tmp,[base/'evidence/tests/workflow.py',base])
        check('workflow tests PASS' in out and str(len(read(base/'evidence/workflow.json')['checks']))+' workflow'in out,'review workflow '+t)
        independent=json.loads(call(tmp,[base/'evidence/source_rules.py','--one',base,'--library',LIB]))
        check(independent['files']==len(audio)and independent['task']==t,'source library replay')
        # Remove a file only in the temporary extraction, exercise a recoverable assessor error.
        crucial=base/'private/source_check.json'
        check(crucial.resolve().is_relative_to(tmp.resolve()),'unexpected path')
        crucial.unlink()
        fail=json.loads(call(tmp,[base/'evaluate.py',folder],2))
        check(fail['status']=='EVAL_ERROR'and fail['final_score']is None,'error counted as candidate failure')
        print(t,'PASS',len(detail['replays']),'bit-exact control files',len(audio),'input files',flush=True)
        return dict(archives=report,raw_audio_count=len(audio),identical_shared_input=True,verified_role_boundaries=True,
            standalone_replay=detail,regressions=len(tested['checks']),workflow_checks=len(read(base/'evidence/workflow.json')['checks']),
            source_verified=independent,missing_resource_is_eval_error=True)
def main():
    items=read(DIST/'manifest.json')
    raw={line.split('  ',1)[1]:line.split('  ',1)[0]for line in (DIST/'SHA256SUMS.txt').read_text('ascii').splitlines()}
    check(len(raw)==len(items)==21,'inventory length')
    check({row['path']:row['sha256']for row in items}==raw,'manifest checksums')
    check(set(raw)=={w.relative_to(DIST).as_posix()for w in DIST.rglob('*.zip')},'unlisted archive')
    table=collections.defaultdict(dict)
    for row in items:table[row['task']][row['role']]=row
    results={k:process(k,table[k])for k in sorted(table)}
    out=dict(status='PASS_ARCHIVE_REPLAY',file_count=len(raw),archive_bytes=sum(item['bytes']for item in items),sha256_manifest=sha(DIST/'manifest.json'),
         replay_count=sum(len(v['standalone_replay']['replays'])for v in results.values()),human_review=False,tasks=results)
    (ROOT/'review/packages_verified.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n','utf8')
    print('PASS',out['file_count'],'archives',out['replay_count'],'control replays')
if __name__=='__main__':main()
