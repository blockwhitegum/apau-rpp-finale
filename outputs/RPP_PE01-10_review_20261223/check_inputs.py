"""Post-hoc diagnostic controls for the local RPP pack, with no human/fixture scores.
Run with python -B check_inputs.py. Only writes next to this script and in a disposable temp dir.
The plan builders use public task material only. They are transparent diagnostics, NOT a blind model trial.
The scoring adapter uses the original renderers and JSON field names to isolate musical decision quality.
"""
from pathlib import Path
from itertools import permutations
from tempfile import TemporaryDirectory
import sys, os, json, csv
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
import numpy as np
import soundfile as sf
from scipy import signal

OUT = Path(__file__).resolve().parent
PACK = OUT.parents[1] / 'apau_music_post_pack'
sys.path.insert(0, str(PACK))
from apau_post.scorers import score_task
from apau_post.render import render_gain_automation, render_edl

def get_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def write_json(path, obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')

def audio(tid):
    return {p.name:sf.read(p,always_2d=True)[0] for p in sorted((PACK/'tasks'/tid/'input'/'audio').glob('*.wav'))}

def score(tid, tag, desc, outdir, package, sound=None, info=None):
    for name, obj in package.items():
        write_json(outdir/name,obj)
    if sound:
        sf.write(outdir/sound[0],sound[1],48000,subtype='PCM_24')
    r=score_task(tid,outdir,judge_fixture=False)
    assert not r['fixture'] and r['final_score'] is None
    row={'id':tid,'test':tag,'decision':desc,'gross':r['program_gross_norm'],'effective':r['program_final_norm'],
         'program_raw':r['program_raw'],'max_raw':r['program_weight'],'pending_range':r['pending_range'],
         'rework':r['rework_reasons'],'status':r['status'],'caps':r['caps_triggered'],'gates':r['gates_triggered'],
         'program_atoms':{a['id']:a['raw_credit'] for a in r['atoms'] if a['channel']=='PROGRAM'},
         'output':package,'measurements':info}
    print(tid,tag,desc,row['gross'],row['effective'],row['rework'],flush=True)
    return row

def prep_edits(tid,names,src,style='public'):
    picture=get_json(PACK/'tasks'/tid/'input'/'picture.json')
    dur=round(picture['duration_s']*48000)
    points=[0]+[round(x['time_s']*48000) for x in picture['lock_points']]+[dur]
    clips=[]
    for i,(name,s,e) in enumerate(zip(names,points,points[1:])):
        length=e-s
        offset=0 if i<3 or style=='only_locks' else len(src[name])-length
        fade=480 if style=='only_locks' else 960
        if style=='shifted':
            offset=(len(src[name])-length)//2 if i<3 else 0
        clips.append(dict(source=name,source_in=offset,source_out=offset+length,destination_in=s,
                          gain_db=0.,fade_in=fade,fade_out=fade))
    return dict(schema='edl.v1',sample_rate=48000,clips=clips),dur

def pe01(d):
    tid='pe01'
    src=audio(tid)
    # Five windows in the public prompt, in order of appearance. No timing optimisation.
    windows=[(0,12,0),(12,24.5,1),(28,39.2,1),(49.6,56.2,2),(57.6,66.2,0)]
    rows=[]
    def bright(name):
        f,S=signal.welch(src[name].mean(axis=1),fs=48000,nperseg=4096)
        return float(np.average(f,weights=S))
    tags=[('permutation',order) for order in permutations(sorted(src))]
    # In the public brief "upper-frequency texture", guitar, keyboard.
    tags.append(('centroid_roles',sorted(src,key=bright,reverse=True)))
    for tag,order in tags:
        segs=[dict(stem=order[k],start_s=a,end_s=b,gain_db=-9.,fade_in_ms=60.,fade_out_ms=80.) for a,b,k in windows]
        auto=dict(schema='automation.v1',master_gain_db=-3.,segments=segs)
        y=render_gain_automation(src,segs,master_gain_db=-3.)
        label=' '.join(x.split('.')[0] for x in order)
        rows.append(score(tid,tag,label,d,{'automation.json':auto},('print.wav',y)))
    return rows

def editorial(tid,d):
    src=audio(tid)
    outname='spot.wav' if tid=='pe02' else 'trailer.wav'
    rows=[]
    for order in permutations(sorted(src)):
        edl,dur=prep_edits(tid,order,src)
        y=render_edl(src,edl['clips'],dur)
        label=' '.join(x.split('.')[0] for x in order)
        rows.append(score(tid,'permutation',label,d,{'edits.json':edl},(outname,y)))
    # Repeat the package's two crude ordering rules, now respecting public picture lock times.
    def centroid(x):
        freq,power=signal.welch(x.mean(axis=1),fs=48000,nperseg=4096)
        return float(np.average(freq,weights=power))
    by_level=sorted(src,key=lambda n:np.mean(src[n]**2))
    level=[by_level[i] for i in [0,2,3,1]]
    spectral=sorted(src,key=lambda n:centroid(src[n]))
    # Prefer clips with a falling ending. The opening is the quietest remaining start.
    # The two middle clips follow the original DSP-2 centroid sort.
    def ending(n):
        return np.mean(src[n][-96000:]**2)/np.mean(src[n]**2)
    last=min(src,key=ending)
    first=min((n for n in src if n!=last),key=lambda n:np.mean(src[n][:96000]**2)/np.mean(src[n]**2))
    middle=[n for n in spectral if n not in (first,last)]
    for tag,order in [('level_locks',level),('centroid_locks',spectral),('edge_locks',[first,*middle,last]),
                      ('same_dsp2_only_public_locks',spectral)]:
        edl,dur=prep_edits(tid,order,src,'only_locks' if tag.startswith('same_') else 'public')
        y=render_edl(src,edl['clips'],dur)
        label=' '.join(x.split('.')[0] for x in order)
        rows.append(score(tid,tag,label,d,{'edits.json':edl},(outname,y)))
    return rows

def pe04(d,zeros=False):
    tid='pe04'
    src=audio(tid)
    sections=[]
    for n,x in src.items():
        # Locate short two-sided fades via digital zeros or sharp valleys every millisecond.
        # Require a local trough 20 dB down relative to both 50 ms flanks.
        power=np.mean(x.reshape(-1,48,2)**2,axis=(1,2))
        from scipy.ndimage import uniform_filter1d
        sm=uniform_filter1d(power,50)
        valley=10*np.log10((np.minimum(np.roll(sm,50),np.roll(sm,-50)).clip(min=0)+1e-12)/(power+1e-12))
        pk=signal.find_peaks(valley,height=20,distance=1000)[0]
        cuts=[0]+[round(float(v)/1000,2) for v in pk if 500<v<len(power)-500]+[len(power)/1000]
        if zeros:
            cuts=[0]+[t for t in range(1,len(x)//48000) if not np.any(x[t*48000-1:t*48000+1])]+[len(x)/48000]
        for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
            sections.append((n,i,a,b))
    rows=[]
    durations=[round(b-a,2) for n,i,a,b in sections]
    from statistics import mode
    common=mode(durations)
    for tag,func in [('alternate_safe_first',lambda i,w:i%2==1),('alternate_block_first',lambda i,w:i%2==0),
                     ('modal_length',lambda i,w:w==common)]:
        blocked,safe=[],[]
        for n,i,a,b in sections:
            item=dict(reel=n,start_s=a,end_s=b)
            if func(i,round(b-a,2)):
                blocked.append(item|dict(reason_type='lexical_vocal'))
            else:
                safe.append(item)
        doc=dict(schema='clearance.v1',blocked_windows=blocked,safe_windows=safe)
        rows.append(score(tid,('zero_' if zeros else 'valley_')+tag,str(durations),d,{'clearance.json':doc}))
    if not zeros:
        rows.extend(pe04(d,True))
    return rows

def pe05(d):
    tid='pe05'
    src=audio(tid)
    # Estimate C,D,E,F,G as 5 equal-length sections of the 68-second program.
    length=len(src['program.wav'])/48000
    unit=length/10.
    windows=[dict(start_s=round(i*unit,3),end_s=round((i+1)*unit,3),fade_in_ms=40,fade_out_ms=60)
             for i in (1,4,7)]
    doc=dict(schema='switches.v1',mute_windows=windows)
    segs=[w|dict(stem='program.wav',gain_db=-36) for w in windows]
    y=render_gain_automation(src,segs)
    return [score(tid,'equal_sections','C-G',d,{'switches.json':doc},('monitor.wav',y))]

def pe07(d):
    tid='pe07'
    src=audio(tid)
    shows=[]
    for n,x in src.items():
        levels=10*np.log10(1e-15+np.mean(x.reshape(-1,4800,2)**2,axis=(1,2)))
        base=np.median(levels[:len(levels)//2])
        def last_above(delta):
            return float((np.flatnonzero(levels>base-delta)[-1]+1)/10)
        # Relative drop, one-second guard after the last prominent music. Stagger credits by 2s.
        host=round(last_above(10)+1.,1)
        fade=last_above(40)
        troughs=signal.find_peaks(-levels,distance=10,prominence=1)[0]
        idx=[int(i) for i in troughs if 5<i<10*(host-2)]
        v=max(idx,key=lambda i:levels[i+1:i+51].max()-levels[i])
        shows.append(dict(show=n,false_ending_s=v/10,host_mic_s=host,credit_cut_s=host+2.,full_fade_s=fade))
    return [score(tid,'relative_drop','two shows',d,{'release.json':dict(schema='release.v1',shows=shows)})]

def run():
    results=[]
    for tid,fun in [('pe01',pe01),('pe02',lambda d:editorial('pe02',d)),('pe04',pe04),('pe05',pe05),
                    ('pe07',pe07),('pe10',lambda d:editorial('pe10',d))]:
        with TemporaryDirectory() as tmp:
            results.extend(fun(Path(tmp)))
    write_json(OUT/'input_controls.json',results)
    summary={}
    for tid in ('pe01','pe02','pe10'):
        a=[r for r in results if r['id']==tid and r['test']=='permutation']
        vals=np.array([r['effective'] for r in a])
        raw=np.array([r['gross'] for r in a])
        summary[tid]=dict(n=len(a),mean=round(float(vals.mean()),3),median=round(float(np.median(vals)),3),
                          min=float(vals.min()),max=float(vals.max()),above_30=int((vals>30).sum()),
                          gross_above_35=int((raw>35).sum()),both_over=int(((vals>30)&(raw>35)).sum()),
                          over_50=int((vals>50).sum()),perfect=int((vals==100).sum()))
    write_json(OUT/'permutation_summary.json',summary)
    print(summary)
if __name__=='__main__':
    run()
