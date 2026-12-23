"""Standalone verification inside an extracted evaluator package. Needs no source library."""
from pathlib import Path
import json,hashlib,sys,shutil,tempfile,subprocess,argparse,csv
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check(b,why):
    if not b:raise RuntimeError(why)
def run(argv,folder):
    p=subprocess.run([sys.executable,'-I','-B','-X','utf8']+list(map(str,argv)),cwd=folder,text=True,encoding='utf8',errors='replace',capture_output=True)
    check(not p.returncode,(p.returncode,str(argv[0]),p.stderr[-400:],p.stdout[-400:]))
    return p.stdout
def verify(base,all_routes=False):
    base=base.resolve()
    evidence=base/'evidence'
    manifest=read(base/'release_status.json')
    j=read(base/'input/job.json')
    lock=read(base/'private/lock.json')
    check(sha(base/'distribution/listener.zip')==manifest['listener'],'listener mismatch')
    check(j['task']==manifest['task'] and manifest['formal_score']is None,'role')
    for rel,h in lock.items():check(sha(base/rel)==h,'missing or changed '+rel)
    summary=[]
    for mode in ('raw','separated'):
        d=evidence/mode
        if not d.is_dir():
            check(mode=='separated'and j['task']=='r06','missing diagnostic report')
            continue
        data=read(d/'overview.json')
        check(data['public_archive']==manifest['inputs'],'wrong candidate version')
        with (d/'matrix.csv').open(encoding='utf-8-sig')as f:r=list(csv.DictReader(f))
        check(len(r)==sum(data['proposals'].values()),'matrix size')
        for key,best in data['best'].items():
            check(max(float(w['gross'])for w in r if w['type']==key)==best['gross'],'upper score')
            check(max(float(w['final'])for w in r if w['type']==key)==best['final'],'upper score')
            check(best['name']==data['end_to_end'][key]['name'],'sample mismatch')
            if not all_routes and key!='dsp':continue
            ans=read(d/(key+'.json'))
            dec=hashlib.sha256(json.dumps(ans,sort_keys=True,separators=(',',':')).encode()).hexdigest()
            check(best['decision']==dec,'candidate decision mismatch')
            with tempfile.TemporaryDirectory()as tmp:
                wd=Path(tmp)
                shutil.copyfile(d/(key+'.json'),wd/'answer.json')
                run([base/'input/render.py',wd],wd)
                q=json.loads(run([base/'evaluate.py',wd],wd))
                ref=data['end_to_end'][key]
                check(q['status']=='PENDING_REVIEW'and q['final_score']is None,'bad approval state')
                check(q['program_gross_norm']==best['gross']and q['program_final_norm']==best['final'],'score changed')
                check(q['audio']['frames']==ref['frames'],'duration changed')
                summary.append(dict(mode=mode,group=key,gross=best['gross'],net=best['final'],frames=ref['frames'],
                    bit_identical=sha(wd/j['wav'])==ref['sha256']))
        if j['task'] in ('r02','r03'):
            saved=read(evidence/'filters'/(mode+'.json'))
            check(saved['task']==j['task'] and saved['public_archive']==manifest['inputs'],'filter input mismatch')
            with (evidence/'filters'/(mode+'.csv')).open(encoding='utf-8-sig')as f:lines=list(csv.DictReader(f))
            check(len(lines)*saved['filters']==saved['combinations'] and max(float(r['top_for_proposal'])for r in lines)==saved['best_gross'],'filter results')
            with tempfile.TemporaryDirectory()as tmp:
                wd=Path(tmp)
                (wd/'answer.json').write_text(json.dumps(saved['winning_answer'],ensure_ascii=False,indent=2)+'\n','utf8')
                run([base/'input/render.py',wd],wd)
                q=json.loads(run([base/'evaluate.py',wd],wd))
                check(q['status']=='PENDING_REVIEW'and q['final_score']is None and q['program_gross_norm']==saved['best_gross']and q['program_final_norm']==saved['best_final'],'filter replay')
                check(q['items']==saved['actual_check']['items']and q['audio']==saved['actual_check']['audio'],'filter events')
                summary.append(dict(mode=mode,group='filtered',gross=q['program_gross_norm'],net=q['program_final_norm'],frames=q['audio']['frames'],
                    bit_identical=sha(wd/j['wav'])==saved['winning_wave']))
    return dict(task=j['task'],check='ENGINEERING_ONLY',locked=len(lock),replays=summary,final_score=None)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('evaluator',nargs='?',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--all',action='store_true',help='also rerender empty, paper, random and broad guesses')
    a=p.parse_args()
    print(json.dumps(verify(a.evaluator,a.all),ensure_ascii=False))

