"""Timing audit. Reopen session streams and the public recordings from the six actual ZIPs.
The overall alignment of two event sequences does not validate any label or playing technique.
No answer sheets, opening times of scored events, or generated audition files are read.
"""
from pathlib import Path
import io, math, re, zipfile, json, hashlib, csv, collections
import numpy as np
import soundfile as sf
from scipy import ndimage, signal
from verify_sources import session, lib, root, load, save, sha, verify

DEST=root/'review/timing'
TASKS=[f'r0{i}' for i in range(1,7)]
NONPITCH=re.compile(r'DRUM|KICK|NOISE|HI[ -]?HAT|S[.]E(?:\s|$)|[- ]SN(?:\s|$)|B[.]D|CONCERT BD|SCRATCH|METRONOME|CYM|CLAP|GUN|PERCUSS|CUTOFF|ROLL|GUIDEMELO|CHIMES|SNARE|(?:^|[- ])TOM\b|STICK|BONGO|CONGA|TRIANGLE|TIMBALE|MARACA|SHAKER|SFX',re.I)
AUDIO_RATE=24000
PLAN=dict(tasks=TASKS,inputs='48 kHz stereo from the actual public ZIP. R06 is an equal sum divided by 3. Extra tracks are separate diagnostics.',
    score='Decimal reconstruction of unmuted note starts and releases from the selected archived project. No answer key.',
    onset=dict(frame_step_ms=5,frame_length_ms=40,smoothing_sigma_ms=12,search_ms=500,near_ms=75,
        flag_if_near_peak_abs_over_ms=40,flag_if_wide_peak_abs_over_ms=75,flag_if_half_gap_above_ms=60),
    pitch=dict(frame_step_ms=20,frame_length_ms=160,search_ms=500,minimum_note=32,maximum_note=95,
        flag_if_peak_abs_over_ms=100,excluded_track_patterns=NONPITCH.pattern),
    minimum_onset_bins=12,minimum_pitch_frames=50,
    caveat='Flags prioritize re-listening only. Periodic musical patterns may favour adjacent notes or beats. No score or label adjustment.')

def csvsave(p,items):
    with p.open('w',encoding='utf-8-sig',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=list(dict.fromkeys(k for row in items for k in row)))
        writer.writeheader()
        writer.writerows(items)

def mag(x,hop,wl,nfft):
    # Only one half-width of edge padding. Two channels retain their own phase.
    step=round(AUDIO_RATE*hop/1000)
    win=round(AUDIO_RATE*wl/1000)
    padded=np.pad(x,((win//2,win//2),(0,0)))
    data=np.lib.stride_tricks.sliding_window_view(padded,win,axis=0)[::step][:-1]
    window=np.hanning(win).astype('float32')
    for a in range(0,len(data),128):
        spec=np.abs(np.fft.rfft(data[a:a+128]*window,n=nfft,axis=-1))
        yield np.sqrt(np.mean(spec**2,axis=1)).astype('float64')

def acoustic_onsets(x):
    amps=np.vstack(list(mag(x,5,40,1024)))[:,2:470]
    floor=np.mean(amps,axis=0)*.25+max(np.max(amps)*1e-5,1.e-8)
    comp=np.log1p(amps/floor)
    change=np.maximum(0,comp[2:]-comp[:-2]).mean(axis=1)
    return ndimage.gaussian_filter1d(np.pad(change,(1,1)),12/5)

def score_onsets(notes,n):
    energy=np.zeros(n,dtype='float64')
    for a,b,p,v,track in notes:
        k=int(np.floor(a*200+.5))
        if 0<=k<n:
            energy[k]+=v/127
    return np.sqrt(energy)

def normalize(v):
    return v/(np.linalg.norm(v,axis=-1,keepdims=True)+1.e-10)

def acoustic_pitch(x):
    # Pool complex mixture amplitudes with a fixed MIDI frequency map, no score tuning.
    nfft=8192
    f=np.fft.rfftfreq(nfft,1/AUDIO_RATE)
    bins=np.flatnonzero((f>49)&(f<2300))
    scale=69+12*np.log2(f[bins]/440)
    freq=np.arange(32,96)
    weight=np.maximum(1-np.abs(scale[:,None]-freq[None,:]),0)
    weight/=np.maximum(1,weight.sum(0))
    fold=np.eye(12)[freq%12]
    chroma=[]
    for sm in mag(x,20,160,nfft):
        m=np.sqrt(sm[:,bins]@weight)
        whitened=np.maximum(0,m-ndimage.uniform_filter1d(m,7,axis=1))
        chroma.append(normalize(whitened@fold))
    return np.vstack(chroma)

def score_pitch(notes,n):
    spec=np.zeros((n,12),dtype='float64')
    for a,b,p,v,track in notes:
        if not 32<=p<=95 or NONPITCH.search(track):
            continue
        start=max(0,round(a*50))
        end=min(n,max(round(b*50),round(a*50)+1))
        if end>start:
            spec[start:end,p%12]+=math.sqrt(v/127)
    return normalize(np.sqrt(spec))

def profile(observed,scored,hop,start=0.,stop=1.):
    pad=500//hop
    lo=max(pad,int(start*len(scored)))
    hi=min(len(scored)-pad,int(stop*len(scored)))
    predicted=scored[lo:hi]
    active=int(np.count_nonzero(predicted if predicted.ndim==1 else np.linalg.norm(predicted,axis=1)))
    if active<(PLAN['minimum_onset_bins'] if hop==5 else PLAN['minimum_pitch_frames']):
        return None,active
    x=predicted-predicted.mean(axis=0)
    delays=np.arange(-pad,pad+1,dtype=int)
    norm=np.linalg.norm(x)
    result=[]
    for dt in delays:
        y=observed[lo+dt:hi+dt]
        y=y-y.mean(axis=0)
        value=float(np.sum(x*y)/max(1e-12,norm*np.linalg.norm(y)))
        result.append(value)
    return np.asarray(result),active

def score_part(observed,scored,hop,lo=0,hi=1):
    curve,active=profile(observed,scored,hop,lo,hi)
    if curve is None:return dict(active=active),[]
    center=len(curve)//2
    def r(v):return round(float(v),6)
    n=75//hop
    best=int(np.argmax(curve))
    central=int(np.argmax(curve[center-n:center+n+1]))-n
    record=dict(active=active,zero=r(curve[center]),best_ms=(best-center)*hop,peak=r(curve[best]),
        near_ms=central*hop,near_peak=r(curve[center+central]),median=r(np.median(curve)),
        zero_rank=round(float((curve<curve[center]).sum()/(len(curve)-1)),4))
    return record, [r(v) for v in curve]

def analyze(x,notes):
    # Non-overlapping halves except for the time shifts needed to evaluate a fixed support.
    narrow=signal.resample_poly(x,1,2,axis=0)
    flux=acoustic_onsets(narrow)
    P=score_onsets(notes,len(flux))
    on,curve=score_part(flux,P,5)
    left,_=score_part(flux,P,5,0,.5)
    right,_=score_part(flux,P,5,.5,1)
    harm=acoustic_pitch(narrow)
    tonal,trace=score_part(harm,score_pitch(notes,len(harm)),20)
    risk=[]
    if 'zero' not in on:risk.append('few_onsets')
    else:
        if abs(on['near_ms'])>40:risk.append('near_onset')
        if abs(on['best_ms'])>75:risk.append('wide_onset')
    if not all('near_ms' in part for part in (left,right)):risk.append('short_half')
    elif abs(left['near_ms']-right['near_ms'])>60:risk.append('halves')
    if 'zero' not in tonal:risk.append('few_pitched')
    elif abs(tonal['best_ms'])>100:risk.append('pitch')
    flat=dict(notes_started=sum(0<=a<len(x)/48000 for a,*_ in notes),
        bins=on['active'],zero=on.get('zero'),near_ms=on.get('near_ms'),best_ms=on.get('best_ms'),peak=on.get('peak'),
        onset_rank=on.get('zero_rank'),left_ms=left.get('near_ms'),right_ms=right.get('near_ms'),
        pitch_frames=tonal['active'],pitch_zero=tonal.get('zero'),pitch_ms=tonal.get('best_ms'),
        pitch_peak=tonal.get('peak'),pitch_rank=tonal.get('zero_rank'),review=' '.join(risk))
    return flat,dict(onsets=on,first_half=left,second_half=right,pitch=tonal,flux_curve=curve,pitch_curve=trace)

def main():
    DEST.mkdir(parents=True,exist_ok=True)
    manifest=load(root/'dist/manifest.json')
    signatures={r['task']:r['sha256'] for r in manifest if r['role']=='input' and r['task'] in TASKS}
    settings=PLAN|dict(source_archives=signatures,script_sha256=sha(Path(__file__)),reader_sha256=sha(root/'tools/verify_sources.py'))
    plan_path=DEST/'method.json'
    if plan_path.is_file():
        verify(load(plan_path)==settings,'A different timing method is already in the output directory')
    else:save(plan_path,settings)
    table=[];data={}
    for task in TASKS:
        path=root/'dist/input'/(task+'.zip')
        verify(sha(path)==signatures[task],path)
        ledger=load(root/'tasks'/task/'private/ledger.json')
        with zipfile.ZipFile(path) as z:
            job=json.loads(z.read('job.json'))
            for reel in job['reels']:
                key=reel['id']
                proj=ledger['projects'][key]
                save_path=lib/proj['project']
                verify(sha(save_path)==proj['rpp_sha256'],save_path)
                s=session(save_path)
                s.match_media(proj)
                start=proj['start_s']
                notes=[(q['on']-start,q['off']-start,q['pitch'],q['vel'],q['track'])
                        for q in s.by_track('.*') if q['on']<start+reel['duration'] and q['off']>start]
                waves={}
                for name in reel['files']:
                    source=next(r for r in ledger['audio'] if r['output']==name)
                    raw=z.read('audio/'+name)
                    verify(hashlib.sha256(raw).hexdigest()==source['sha256'],name)
                    wave,rate=sf.read(io.BytesIO(raw),dtype='float32',always_2d=True)
                    verify(rate==48000 and wave.shape==(reel['duration']*rate,2),name)
                    waves[source['role']]=wave
                def add(role,waveform,ns):
                    identity=f"{task}-{key}-{role}"
                    row,full=analyze(waveform,ns)
                    table.append(dict(task=task,roll=key,portion=role,**row,project=proj['project']))
                    data[identity]=full
                    print(identity,row['near_ms'],row['best_ms'],row['pitch_ms'],row['review'],flush=True)
                add('mix',sum(waves.values())/len(waves),notes)
                if task=='r06':
                    for role,rx in [('piano',r'PIANO'),('guitar',r'E\.G')]:
                        add(role,waves[role],[q for q in notes if re.search(rx,q[-1],re.I)])
                if task=='r02':
                    # Keep the full original mix, but limit the score to the main and ensemble lines.
                    add('vocal_score',waves['mix'],[q for q in notes if re.search(r'-MELODY|-CHOIRS',q[-1],re.I)])
                if task=='r04':
                    add('scratch_score',waves['mix'],[q for q in notes if re.search(r'\bSCRATCH$',q[-1],re.I)])
    csvsave(DEST/'rolls.csv',table)
    save(DEST/'profiles.json',data)
    counts={}
    for name in sorted({r['portion'] for r in table}):
        part=[r for r in table if r['portion']==name]
        counts[name]=dict(rolls=len(part),starts=sum(r['notes_started'] for r in part),
            flags=dict(collections.Counter(k for r in part for k in r['review'].split())),
            onsets_narrow_within_40=sum(r['near_ms'] is not None and abs(r['near_ms'])<=40 for r in part),
            onsets_wide_within_75=sum(r['best_ms'] is not None and abs(r['best_ms'])<=75 for r in part),
            pitch_within_100=sum(r['pitch_ms'] is not None and abs(r['pitch_ms'])<=100 for r in part))
    save(DEST/'results.json',dict(use='TIMING_DIAGNOSTIC_ONLY',changes_to_scores=0,human=False,scored=False,
        counts=counts,files={f:sha(DEST/f) for f in ('method.json','rolls.csv','profiles.json')}))
if __name__=='__main__':main()
