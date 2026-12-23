"""Regenerate sealed decision lists in an empty folder. Load the scoring key only afterwards.
Requires the local PCM-only feature cache for the separated track. No downloads or uploads.
"""
from pathlib import Path
from collections import Counter
import csv, io, json, hashlib, os, shutil, subprocess, sys, tempfile, zipfile
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
REPORT=ROOT/'review'/'matrices_verified.json'
def source(p):return json.loads(Path(p).read_text('utf-8-sig'))
def filehash(p):
    with Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def objhash(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def require(q,why):
    if not q:raise RuntimeError(why)
def call(p,*args):
    r=subprocess.run([sys.executable,'-B','-I','-X','utf8',*map(str,args)],cwd=p,encoding='utf8',capture_output=True,
                     env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'))
    require(r.returncode==0,(r.args,r.stderr[-1000:],r.stdout[-700:]))
    return r.stdout
def category(n):
    if n.startswith('paper_'):return 'random'
    if n.startswith('spread'):return 'spread'
    return n if n in ('paper','empty') else 'dsp'
def produce(t,role,folder,zipin,zipeval):
    with zipfile.ZipFile(zipin)as f:f.extractall(folder/'input')
    code={}
    with zipfile.ZipFile(zipeval)as f:
        for name in ['controls_public','strong','more','phrase_controls']:
            out=folder/(name+'.py')
            out.write_bytes(f.read('evidence/tools/'+out.name))
            code[out.name]=filehash(out)
    args=['controls_public.py','input','generated.json']
    cached={}
    if role=='separated':
        (folder/'pcm').mkdir()
        for wav in sorted((folder/'input/audio').glob('*.wav')):
            h=filehash(wav)
            key=f'{t}_{wav.stem}_{h[:12]}.npz'
            p=ROOT/'tmp/separation'/key
            with np.load(p,allow_pickle=False) as z:
                require(str(z['source_hash'])==h and set(z.files)=={'sr','source_hash','vocals','drums','bass','other'},p)
                require(int(z['sr'])==14700 and all(np.isfinite(z[k]).all()for k in ['bass','drums','vocals','other']),p)
            cached[key]=filehash(p)
            shutil.copyfile(p,folder/'pcm'/key)
        args.extend(['--cache','pcm'])
    call(folder,*args)
    answers=source(folder/'generated.json')
    return code,cached,answers
def recheck(t,role,folder,inp,ev):
    code,cached,answers=produce(t,role,folder,inp,ev)
    # The proposal process has exited. Now and only now unseal the matrix and key.
    with zipfile.ZipFile(ev)as f:
        path=f'evidence/{role}/'
        matrix=f.read(path+'matrix.csv')
        rows=list(csv.DictReader(io.StringIO(matrix.decode('utf-8-sig'))))
        details=json.loads(f.read(path+'overview.json'))
        require(details['public_archive']==filehash(inp),'input ID')
        require(matrix==(ROOT/'review/controls'/role/t/'matrix.csv').read_bytes(),'different copy')
        require(len(answers)==len(rows)and set(answers)=={r['name']for r in rows},(t,role,'different variants'))
        for r in rows:
            answer=answers[r['name']]
            require(objhash(answer)==r['decision']and len(answer['events'])==int(r['events'])and category(r['name'])==r['type'],(t,role,'decision mismatch',r['name']))
        require(dict(Counter(r['type']for r in rows))==details['proposals'],'counts')
        for kind,w in details['best'].items():
            require(json.loads(f.read(path+kind+'.json'))==answers[w['name']],'winner not reproducible')
        for member in ['evaluate.py','input/render.py','private/reference.json']:
            f.extract(member,folder)
        (folder/'score_rows.py').write_text("""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path.cwd()))
import evaluate
def data(p):return json.loads(Path(p).read_text('utf-8-sig'))
j=data('input/job.json')
ref=data('private/reference.json')
def pair(a):
    x=evaluate.metric(j,ref,a)
    return x['program_gross_norm'],x['program_final_norm']
out={k:pair(v)for k,v in data('generated.json').items()}
print(json.dumps(out,allow_nan=False))
""",'utf8')
        scores=json.loads(call(folder,'score_rows.py'))
        filtered=None
        if t in ('r02','r03'):
            for ext in ('json','csv'):
                name=f'evidence/filters/{role}.{ext}'
                f.extract(name,folder)
                require(f.read(name)==(ROOT/f'review/reel_tests/{t}_{role}.{ext}').read_bytes(),name)
            filtered=json.loads(call(folder,ROOT/'tests/filters.py',role))
    for x in rows:
        require(scores[x['name']]==[float(x['gross']),float(x['final'])],('score mismatch',t,role,x['name']))
    dsp=[x for x in rows if x['type']=='dsp']
    over=[x for x in rows if float(x['gross'])>35 or float(x['final'])>30]
    require(len(over)==details['dsp_exceed'],('unreported excess',t,role))
    result=dict(row_count=len(rows),dsp_rows=len(dsp),over_limit=len(over),exact_decisions=True,exact_scores=True,
                input_sha256=details['public_archive'],matrix_sha256=hashlib.sha256(matrix).hexdigest(),
                scripts=code,local_feature_hashes=cached,filters=filtered)
    print(t,role,'OK',len(rows),'decisions and score pairs',flush=True)
    return result
def main():
    m=source(ROOT/'dist/manifest.json')
    items={}
    for r in m:
        if r['role'] not in ('input','evaluator'):continue
        p=ROOT/'dist'/r['path']
        require(filehash(p)==r['sha256'],p)
        items.setdefault(r['task'],{})[r['role']]=p
    results={}
    for t,d in sorted(items.items()):
        results[t]={}
        for role in (['raw'] if t=='r06'else ['raw','separated']):
            with tempfile.TemporaryDirectory()as tmp:
                results[t][role]=recheck(t,role,Path(tmp),d['input'],d['evaluator'])
    def summary(include):
        values=[item for k,v in results.items()if include or k!='r07' for item in v.values()]
        return dict(routes=len(values),filter_combinations=sum(q['filters']['combinations']for q in values if q['filters']),
                    filters_over=sum(q['filters']['over_30']for q in values if q['filters']),cached_features=sum(len(q['local_feature_hashes'])for q in values),
                    **{k:sum(q[k]for q in values)for k in ('row_count','dsp_rows','over_limit')})
    out=dict(status='PASS_RECOMPUTED_ZIP_DECISIONS_AND_SCORES',manifest_sha256=filehash(ROOT/'dist/manifest.json'),
             candidate=summary(False),all=summary(True),independent_model_trial=False,feature_reinference=False,tasks=results)
    REPORT.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n','utf8')
    print('PASS',out['candidate'],out['all'])
if __name__=='__main__':main()
