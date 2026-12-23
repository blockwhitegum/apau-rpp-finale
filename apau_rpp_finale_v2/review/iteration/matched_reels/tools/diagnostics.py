"""Re-run proposal generation in a fresh folder using a public package only.
Keep decision search separate from scoring. The optional Demucs cache is keyed by public PCM.
"""
import sys, os, json, tempfile, zipfile, shutil, subprocess, hashlib, argparse, platform, collections, time
from pathlib import Path
import numpy as np
import soundfile as sf
from source import ROOT,sha,write,read,ensure,csvfile
sys.path.insert(0,str(ROOT/'shared'))
import evaluate as e,render as rd
def run(command,cwd):
    p=subprocess.run([sys.executable,'-I','-B','-X','utf8']+list(map(str,command)),cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace')
    if p.returncode:raise RuntimeError((command,p.stdout[-2000:]))
    return p.stdout
def make_candidates(t,source,workspace,cache,onlyzip=True):
    dst=workspace/'input'
    path=ROOT/('dist/hold/input' if t=='r07' else 'dist/input')/(t+'.zip')
    if path.is_file() and onlyzip:
        with zipfile.ZipFile(path)as f:f.extractall(dst)
        if (dst/'input').is_dir():dst=dst/'input'
        h=sha(path)
    else:
        if onlyzip:raise ValueError(('build input ZIP first',t))
        shutil.copytree(source,dst);h='PREVIEW'
    j=read(dst/'job.json')
    for name in ['controls_public.py','strong.py','more.py','phrase_controls.py']:
        shutil.copy2(ROOT/'tools'/name,workspace/name)
    extra=[]
    if cache:
        out=workspace/'pcm';out.mkdir()
        for reel in j['reels']:
            if len(reel['files'])>1:continue
            name=reel['files'][0];fingerprint=sha(dst/'audio'/name)
            name=t+'_'+Path(name).stem+'_'+fingerprint[:12]+'.npz'
            src=ROOT/'tmp/separation'/name
            if not src.is_file():raise FileNotFoundError(name)
            with np.load(src,allow_pickle=False)as file:
                ensure(str(file['source_hash'])==fingerprint and set(file.files)=={'sr','vocals','drums','bass','other','source_hash'},name)
            shutil.copyfile(src,out/name)
        extra=['--cache','pcm']
    run(['controls_public.py',dst.relative_to(workspace),'events.json']+extra,workspace)
    return h,read(workspace/'events.json')

def score(t,ziponly,cache,mode):
    base=ROOT/'tasks'/t
    j=read(base/'input/job.json')
    ref=read(base/'private/reference.json')
    with tempfile.TemporaryDirectory(dir=ROOT/'tmp')as tmp:
        hz,cand=make_candidates(t,base/'input',Path(tmp),cache,ziponly)
    testid='separated' if cache else 'raw'
    target=ROOT/'review/controls'/testid/t
    target.mkdir(exist_ok=True,parents=True)
    summary=[]
    for name,a in cand.items():
        try:y=e.metric(j,ref,a)
        except Exception as err:raise RuntimeError((name,a,err))from err
        category='random' if name.startswith('paper_')else 'empty' if name=='empty' else 'paper' if name=='paper' else 'spread' if name.startswith('spread') else 'dsp'
        fingerprint=hashlib.sha256(json.dumps(a,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        summary.append(dict(name=name,type=category,events=len(a['events']),gross=y['program_gross_norm'],final=y['program_final_norm'],decision=fingerprint))
    csvfile(target/'matrix.csv',summary)
    counts=collections.Counter(u['type']for u in summary)
    def best(cat):return max((r for r in summary if r['type']==cat),key=lambda r:(r['final'],r['gross']))
    random=[v['gross']for v in summary if v['type']=='random']
    summary_info=dict(task=t,mode=testid,public_archive=hz,proposals=counts,seed=20261223,
        different_dsp_solutions=len({z['decision']for z in summary if z['type']=='dsp'}),
        distribution=dict(mean=round(float(np.mean(random)),4),median=float(np.median(random)),p95=round(float(np.percentile(random,95)),5),max=max(random),n=len(random)),
        best={cat:best(cat)for cat in counts},dsp_exceed=sum(1 for z in summary if z['type']=='dsp' and (z['gross']>35 or z['final']>30)))
    summary_info['dsp_gate']='HOLD' if summary_info['dsp_exceed'] else 'PASSED_MEASURED_ONLY'
    print(testid,t,best('dsp')['name'],best('dsp')['gross'],summary_info['distribution'],summary_info['dsp_exceed'],flush=True)
    done={}
    for cat in counts:
        name=best(cat)['name']
        answer=cand[name]
        write(target/(cat+'.json'),answer)
        if mode=='lists' or mode=='best' and cat!='dsp':continue
        with tempfile.TemporaryDirectory(dir=ROOT/'tmp')as tmp:
            folder=Path(tmp)
            write(folder/'answer.json',answer)
            run([base/'input/render.py',folder],folder)
            result=json.loads(run([base/'evaluate.py',folder],folder))
            ensure(result['status']=='PENDING_REVIEW' and result['final_score']is None,(t,cat,result))
            ensure(result['program_gross_norm']==best(cat)['gross']and result['program_final_norm']==best(cat)['final'],(t,cat,'replay'))
            result.update(control_name=name,wav_sha256=sha(folder/j['wav']),review='CONTROL_ONLY')
            write(target/(cat+'_wav.json'),result)
            done[cat]=dict(name=name,sha256=result['wav_sha256'],frames=result['audio']['frames'],gross=result['program_gross_norm'],final=result['program_final_norm'])
    summary_info['end_to_end']=done
    write(target/'overview.json',summary_info)
    return summary_info

def main():
    p=argparse.ArgumentParser()
    p.add_argument('task',nargs='*',default=[d.name for d in sorted((ROOT/'tasks').glob('r??'))])
    p.add_argument('--preview',action='store_true')
    p.add_argument('--mode',choices=['lists','best','leaders'],default='leaders')
    p.add_argument('--features',choices=['both','raw','separated'],default='both')
    a=p.parse_args()
    for t in a.task:
        if a.features!='separated':score(t,not a.preview,False,a.mode)
        if a.features!='raw'and t!='r06':score(t,not a.preview,True,a.mode)
if __name__=='__main__':main()
