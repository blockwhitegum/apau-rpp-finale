"""Second timing test. Use time-domain signal level changes at the original sample rate.
Check signs with delayed copies of the actual candidate data, never used for item grading.
"""
import sys, csv
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import signal
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from source import ROOT, FS, project, read, write, sha, ensure, csvfile
from plans import CROPS
import timing
DIR=ROOT/'review/timing'

def measurements():
    p=read(DIR/'method.json')
    r=read(DIR/'results.json')
    ensure(all(sha(DIR/k)==h for k,h in r['files'].items()),'method or output changed')
    ensure(sha(ROOT/'tools/timing.py')==p['script_sha256'] and sha(ROOT/'tools/verify_sources.py')==p['reader_sha256'],'diagnostic files')
    data=read(DIR/'profiles.json')
    with (DIR/'rolls.csv').open(encoding='utf-8-sig',newline='') as f:
        table=list(csv.DictReader(f))
    ensure(len(data)==len(table)==99,'all streams')
    for row in table:
        key='-'.join(row[k] for k in ('task','roll','portion'))
        m=data[key]
        for col,axis,delta in [('flux_curve','onsets',5),('pitch_curve','pitch',20)]:
            y=m[col];d=m[axis]
            if not y:
                ensure(d['active']<(12 if delta==5 else 50),key)
                continue
            n=500//delta
            ensure(len(y)==n*2+1 and y[n]==d['zero'] and max(y)==d['peak'],key)
            ensure(y[n+d['best_ms']//delta]==max(y),key)
            j=75//delta
            ensure(-75<=d['near_ms']<=75 and y[n+d['near_ms']//delta]==max(y[n-j:n+j+1]),key)
    return p,data

def act(x):
    # Difference of adjacent 20 ms RMS windows sampled at 5 ms. No spectral analysis.
    y=np.mean(x.reshape(-1,240,2)**2,axis=(1,2))
    areas=np.cumsum(np.r_[0.,np.pad(y,4)])
    levels=np.sqrt(np.maximum(0,areas[4:]-areas[:-4]))
    # The padded windows also describe exactly duration_s, outside the
    # half-open track. Drop that boundary to agree with the STFT frame clock.
    return np.maximum(0,levels[4:]-levels[:-4])[:-1]

def corrs(music,density,period=100):
    a=density[period:-period]
    a=a-a.mean()
    # Valid convolution with a fixed-length score excerpt. Do not let end padding win.
    cov=np.correlate(music,a,mode='valid')
    e=np.cumsum(np.r_[0,music**2])
    s=np.cumsum(np.r_[0,music])
    ss=e[len(a):]-e[:-len(a)]-(s[len(a):]-s[:-len(a)])**2/len(a)
    return cov/np.maximum(1.e-10,np.sqrt(np.maximum(0,ss)*np.dot(a,a)))

def timedomain(p,data):
    summary=[]
    for task in p['tasks']:
        path=ROOT/'tasks'/task
        j=read(path/'input/job.json')
        ledger=read(path/'private/ledger.json')
        ensure(sha(ROOT/'dist/input'/(task+'.zip'))==p['source_archives'][task],task)
        for reel,(code,a,duration) in zip(j['reels'],CROPS[task],strict=True):
            rid=reel['id'];entry=ledger['projects'][rid];obj=project(code)
            ensure(obj.rhash==entry['rpp_sha256'] and entry['start_s']==a and entry['duration_s']==duration,(task,rid))
            raw=[]
            for file in reel['files']:
                wav=path/'input/audio'/file
                ensure(sha(wav)==next(w['sha256']for w in ledger['audio'] if w['output']==file),file)
                v,rate=sf.read(wav,always_2d=True)
                ensure(rate==48000 and len(v)==rate*duration,file)
                raw.append(v)
            signal_in=sum(raw)/len(raw)
            flux=act(signal_in);counts=np.zeros_like(flux)
            ensure(len(flux)==duration*200,(task,rid,"time bins"))
            for note in obj.notes:
                k=int(np.floor(200*(note.t-a)+.5))
                if 0<=k<len(counts):
                    counts[k]+=note.vel/127
            root=np.sqrt(counts)
            key=task+'-'+rid+'-mix'
            ensure(np.count_nonzero(root[100:-100])==data[key]['onsets']['active'],key)
            alignment=corrs(flux,root)
            peak=int(np.argmax(alignment))*5-500
            near=int(np.argmax(alignment[85:116]))*5-75
            if task=='r01' and rid=='a01':
                for shift in (-140,0,90):
                    rolled=np.roll(signal_in,shift*48,axis=0)
                    observed=act(rolled)
                    ensure(int(np.argmax(corrs(observed,flux)))*5-500==shift,'rms sign')
                    freq=timing.acoustic_onsets(signal.resample_poly(rolled,1,2,axis=0))
                    regular=timing.acoustic_onsets(signal.resample_poly(signal_in,1,2,axis=0))
                    result,_=timing.score_part(freq,regular,5)
                    ensure(result['best_ms']==shift,'frequency sign')
                chroma=timing.acoustic_pitch(signal.resample_poly(signal_in,1,2,axis=0))
                for shift in (-140,0,100):
                    result,_=timing.score_part(np.roll(chroma,shift//20,axis=0),chroma,20)
                    ensure(result['best_ms']==shift,'chroma sign')
            summary.append(dict(task=task,roll=rid,starts_in_study=int(np.count_nonzero(root[100:-100])),
                rms_peak_ms=peak,rms_near_ms=near,rms_peak=round(float(alignment.max()),6),
                rms_zero=round(float(alignment[100]),6),spec_near_ms=data[key]['onsets']['near_ms'],
                spec_peak_ms=data[key]['onsets']['best_ms'],local_difference_ms=near-data[key]['onsets']['near_ms'],
                would_include_extra_bin=bool(root[-100]>0)))
    return summary

def two_responses():
    # No synthetic reply. Read the two consecutive phrases in this real mix.
    t='r05';roll='a11';i=int(roll[1:])-1
    code,crop,d=CROPS[t][i]
    p=project(code)
    notes=p.select('^B09-MELODY$',crop,crop+d)[-12:]
    ensure(len(notes)==12 and [n.key for n in notes[:6]]==[n.key for n in notes[6:]],'reply pitch sequence')
    wave=ROOT/'tasks/r05/input/audio/a11.wav'
    x,s=sf.read(wave,always_2d=True)
    starts=[notes[i].t-crop for i in (0,6)]
    interval=starts[1]-starts[0]
    blocks=[]
    env=[]
    traces=[]
    for t0 in starts:
        a=round(t0*s)
        def rms(l,r):
            v=x[a+round(s*l/1000):a+round(s*r/1000)]
            return float(10*np.log10(np.mean(v**2)+1.e-15))
        before=rms(-80,-40);hit=rms(-20,20)
        blocks.append(dict(onset=round(t0,7),earlier_40_ms_db=round(before,4),center_40_ms_db=round(hit,4),
            rise_db=round(hit-before,4)))
        tr=[rms(k-5,k+5) for k in range(-200,1251,5)]
        traces.append([round(z,4)for z in tr])
        env.append(np.array(tr))
    # Full waveform & level comparisons use the same 1.15 seconds, starting 50 ms early.
    w=round(1.15*s);lim=round(.35*s)
    m,n=[round((a-.05)*s) for a in starts]
    raw=x[m:m+w];search=x[n-lim:n+w+lim]
    products=sum(signal.correlate(search[:,k],raw[:,k],mode='valid') for k in range(2))
    sq=signal.fftconvolve((search**2).sum(1),np.ones(w),mode='valid')
    xc=products/np.sqrt(np.maximum(1.e-20,sq*(raw**2).sum()))
    return dict(item='r05-a11-m5',purpose='Repeated phrase audit, selected after inspecting alignment. No source isolation.',
        wave=sha(wave),project=p.rhash,lines=[n.line for n in notes],keys=[n.key for n in notes],groups=blocks,
        spacing_s=round(interval,7),level_correlation=round(float(np.corrcoef(env)[0,1]),6),
        level_step_ms=5,level_start_ms=-200,level_end_ms=1250,level_window_ms=10,stereo_levels=traces,
        waveform_unshifted=round(float(xc[lim]),6),waveform_best=round(float(np.max(xc)),6),
        waveform_best_lag_ms=round(1000*(int(np.argmax(xc))-lim)/s,4),shift_search_ms=350)

def run():
    p,data=measurements()
    samples=timedomain(p,data)
    ensure(len(samples)==64,'64 candidate reels')
    csvsave=DIR/'level_check.csv'
    csvfile(csvsave,samples)
    replies=two_responses()
    write(DIR/'responses.json',replies)
    nums=[abs(v['local_difference_ms'])for v in samples]
    report=dict(status='PASS_TIMING_FILES_AND_SHIFT_TESTS',scope='time and spectral measurements only',
         method='Adjacent 20 ms RMS increases every 5 ms, local +/-75 ms, full +/-500 ms. Original 48 kHz.',
         signed_delay_probes=9,source_bins_rebuilt=64,reels=len(samples),profile_records=len(data),
         local_delta_median_ms=float(np.median(nums)),local_delta_max_ms=max(nums),local_delta_over_20=sum(x>20 for x in nums),
         level_global_within_75=sum(abs(x['rms_peak_ms'])<=75 for x in samples),
         prior_onset_ambiguities=[x for x in samples if abs(x['spec_peak_ms'])>75],
         endpoint_regression=dict(problem='Earlier RMS check included the final instant. Now use 0 <= tick < duration and trim 0.5 s on each end.',
             affected=[x['task']+'-'+x['roll'] for x in samples if x['would_include_extra_bin']]),
         human=False,authoritative=False,adjusted_scores=0,files_sha256={fn:sha(DIR/fn) for fn in ('level_check.csv','responses.json','results.json')})
    write(DIR/'verified.json',report)
    print(report)
    print({k:v for k,v in replies.items()if k!='stereo_levels'})
    print('RMS exceptions',[r for r in samples if abs(r['rms_peak_ms'])>75 or abs(r['local_difference_ms'])>20])

if __name__=='__main__':run()
