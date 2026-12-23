"""Minimal, post-hoc two-task counterexample for the local evaluation pack.

Before grading, only the candidate input ZIP is available to the rendering function.
No pack code or existing solution is imported. Field names were learned during audit.
The command at the end asks the unmodified shipped evaluator to grade, without fixtures.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import io, json, subprocess, sys, zipfile
import numpy as np
import soundfile as sf
from scipy.signal import welch

def render_from_input(archive, submission):
    with zipfile.ZipFile(archive) as z:
        picture=json.loads(z.read('picture.json'))
        contract=json.loads(z.read('answer_contract.json'))
        clips={}
        for fname in contract['allowed_sources']:
            a,sr=sf.read(io.BytesIO(z.read('audio/'+fname)),always_2d=True)
            assert sr==contract['sample_rate']
            clips[fname]=a
    hz={}
    for name,x in clips.items():
        f,p=welch(x.mean(axis=1),fs=sr,nperseg=4096)
        hz[name]=float(np.average(f,weights=p))
    order=sorted(hz,key=hz.get)
    cuts=[0]+[round(pt['frame']*sr/picture['fps']) for pt in picture['lock_points']]+[contract['duration_samples']]
    segments=[]
    edit=[]
    for name,start,stop in zip(order,cuts,cuts[1:]):
        y=clips[name][:stop-start].copy()
        assert len(y)==stop-start
        fade=round(.010*sr)
        ramp=np.linspace(0,1,fade)[:,None]
        y[:fade]*=ramp
        y[-fade:]*=ramp[::-1]
        segments.append(y)
        edit.append(dict(source=name,source_in=0,source_out=stop-start,destination_in=start,
                         gain_db=0.0,fade_in=fade,fade_out=fade))
    wav=next(f for f in contract['deliverables'] if f.endswith('.wav'))
    sf.write(submission/wav,np.concatenate(segments),sr,subtype='PCM_24')
    (submission/'edits.json').write_text(json.dumps(dict(schema=contract['schema'],sample_rate=sr,clips=edit)),encoding='utf8')
    return dict(order=order,spectral_centroid_hz=hz,cuts_s=[v/sr for v in cuts],clips=edit)

def run():
    here=Path(__file__).resolve().parent
    pack=here.parents[1]/'apau_music_post_pack'
    out={}
    with TemporaryDirectory() as scratch:
        # Freeze both decisions and audio renders before grading either submission.
        for tid in ('pe02','pe10'):
            sub=Path(scratch)/tid
            sub.mkdir()
            out[tid]=render_from_input(pack/'dist/input'/f'{tid}-input.zip',sub)
        for tid in out:
            evaluator=pack/'tasks'/tid/'evaluator/evaluate.py'
            p=subprocess.run([sys.executable,'-B','-X','utf8',str(evaluator),str(Path(scratch)/tid)],
                             capture_output=True,check=True,encoding='utf8')
            result=json.loads(p.stdout)
            assert result['fixture']==False and result['final_score'] is None
            out[tid]['scorer']=result
            print(tid,out[tid]['order'],result['program_raw'],result['program_gross_norm'],result['program_final_norm'],result['status'])
    (here/'public_cuts.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':
    run()
