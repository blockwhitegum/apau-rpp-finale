"""Local audit of RPP source clocks and WAVs. Produces evidence and A/B listening samples, not new answer keys."""
from pathlib import Path
import re, csv, sys, json, hashlib, collections
from tempfile import TemporaryDirectory
import numpy as np
import soundfile as sf
from scipy import signal
from check_inputs import OUT,PACK,get_json,write_json,score
from apau_post.catalog import get_project_entry,WHITELIST
from apau_post.render import render_cue_track,render_audition_reel
from apau_post.rpp import parse_rpp
from apau_post.scorers import score_task

SR=48000
def audio(path):
    a,s=sf.read(path,always_2d=True)
    assert s==SR
    return a

def srcpath(k):
    return get_project_entry(k)[2]
def task(k):
    return PACK/'tasks'/k
def priv(t):
    return task(t)/'evaluator/private'
def events(t):
    return list(csv.DictReader((priv(t)/'events.csv').read_text(encoding='utf8').splitlines()))
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def sample(name, parts, gap=.75):
    # No time stretching. One common output gain for all parts. Brief ramps only at excerpt edges.
    v=[]
    for p in parts:
        w=p.copy()
        if v: v.append(np.zeros((round(SR*gap),2)))
        fade=np.linspace(0,1,480)[:,None]
        w[:480]*=fade
        w[-480:]*=fade[::-1]
        v.append(w)
    z=np.concatenate(v,axis=0)
    z*=min(1.,.82/max(np.max(np.abs(z)),1.e-9))
    sf.write(OUT/name,z,SR,subtype='PCM_16')
    return dict(file=name,seconds=len(z)/SR,seconds_per_part=[round(len(p)/SR,4) for p in parts],gap=gap)

def raw_clock(key,clip_start):
    """Use only original text for section/time signature and audio offset, independent of pack parser."""
    p=srcpath(key)
    lines=p.read_text(encoding='utf8',errors='replace').splitlines()
    # The specific checked projects have one MP3 item for the relevant song.
    mi=next(i for i,l in enumerate(lines) if l.strip().startswith('FILE ') and WHITELIST[key]['full_mp3'] in l)
    ai=max(i for i,l in enumerate(lines[:mi]) if l.strip().startswith('<ITEM'))
    item={l.strip().split()[0]:l.strip().split()[1] for l in lines[ai:mi] if l.strip().startswith(('POSITION ','SOFFS ','PLAYRATE '))}
    assert float(item['PLAYRATE'])==1
    off=float(item['POSITION'])-float(item['SOFFS'])+clip_start
    m=[(i+1,float(l.split()[2])-off,l.strip().split()[3].strip('"')) for i,l in enumerate(lines) if l.strip().startswith('MARKER ')]
    tp=next(i for i,l in enumerate(lines) if l.strip().startswith('<TEMPOENVEX'))
    end=next(i for i in range(tp+1,len(lines)) if lines[i].strip()=='>')
    pts=[]
    for i in range(tp,end):
        f=lines[i].strip().split()
        if not f or f[0]!='PT': continue
        assert f[3]=='1', 'This diagnostic only supports step tempo'
        s=float(f[1])-off
        qn=0 if not pts else pts[-1]['qn']+(s-pts[-1]['s'])*pts[-1]['bpm']/60
        ts=int(f[4]) if len(f)>4 else 0
        pts.append(dict(line=i+1,s=s,qn=qn,bpm=float(f[2]),signature=f'{ts&65535}/{ts>>16}' if ts else None))
    def at_beat(q):
        a=next(v for v in reversed(pts) if v['qn']<=q+1.e-6)
        return a['s']+(q-a['qn'])*60/a['bpm']
    def at_time(t):
        a=next(v for v in reversed(pts) if v['s']<=t+1.e-6)
        return a['qn']+(t-a['s'])*a['bpm']/60
    return m,pts,at_beat,at_time,off,lines

def pe06():
    tid='pe06'
    markers,pts,clock,beat,off,_=raw_clock('PE06',28)
    sigs=[p for p in pts if p['signature']]
    entries=[dict(line=line,section=name,t=round(t,6),qn=round(beat(t))) for line,t,name in markers if name in ('B','C','Bridge','B1')]
    q_heads=[e['qn'] for e in entries]
    assert [round(p['qn']) for p in sigs]==[0,24,26] and [p['signature'] for p in sigs]==['4/4','2/4','4/4']
    assert all((q-26)%4==0 for q in q_heads)
    q=[x+j for x in q_heads for j in [0,16]]
    g=[float(e['start_s']) for e in events(tid) if e['action']=='downbeat']
    guide=[dict(cue_type='downbeat',time_s=round(clock(b),5)) for b in q]
    guide.extend(dict(cue_type='prep',time_s=round(clock(b-1),5)) for b in q_heads[1:])
    guide.sort(key=lambda x:x['time_s'])
    y=render_cue_track(65*SR,guide)
    gold_audio=audio(priv(tid)/'gold/click.wav')
    performance=audio(task(tid)/'input/audio/performance.wav')
    rp=parse_rpp(srcpath('PE06'))
    def bass_pitches(time):
        return [n.pitch for n in rp.midi_notes if 'BASS' in n.track and abs(n.start_project_s-off-time)<.06]
    pairs=[dict(qn_rpp=b,rpp_s=round(clock(b),5),pack_s=t,qn_pack=round(beat(t),3),
                delay_ms=round(1000*(t-clock(b)),2),bass_at_rpp=bass_pitches(clock(b)),bass_at_pack=bass_pitches(t)) for b,t in zip(q,g)]
    holds=[(float(e['start_s']),float(e['end_s'])) for e in events(tid) if e['action']=='silence']
    conflict=[(e,span) for e in guide for span in holds if span[0]<=e['time_s']<=span[1]]
    with TemporaryDirectory() as d:
        test=score(tid,'rpp_section_clock','source diagnostic, not blind',Path(d),{'pulse.json':{'schema':'pulse.v1','events':guide,
          'hold_zones':[{'start_s':v['time_s']-.8,'end_s':v['time_s']-.1} for v in guide if v['cue_type']=='prep']}},('click.wav',y))
    parts=[]
    for start,end in [(15,21),(32,38)]:
        sl=slice(start*SR,end*SR)
        for track in (gold_audio,y):
            parts.append(.66*performance[sl]+.48*track[sl])
    demo=sample('PE06_AB.wav',parts)
    return dict(offset_s=off,signatures=sigs,markers=entries,downbeats=pairs,conflicts=conflict,test=test,demo=demo)

def pe09():
    tid='pe09'
    _,pts,clock,beat,off,ls=raw_clock('PE09',82)
    # Direct delta ticks in the one active B13 scratch performance item. All events are E here.
    track=next(i for i,l in enumerate(ls) if l.strip()=='NAME B13-SCRATCH')
    end=next(i for i in range(track+1,len(ls)) if ls[i].strip().startswith('<TRACK'))
    chunk=ls[track:end]
    assert any(l.strip().startswith('MUTESOLO 0 ') for l in chunk)
    items=[i for i,l in enumerate(chunk) if l.strip().startswith('<ITEM')]+[len(chunk)]
    ons=[]
    for i,j in zip(items,items[1:]):
        seg=chunk[i:j]
        def param(key):
            return next(l.strip().split()[1] for l in seg if l.strip().startswith(key+' '))
        if float(param('LENGTH'))<10: continue
        assert float(param('PLAYRATE'))==1 and float(param('SOFFS'))==0 and int(param('MUTE'))==0
        start=float(param('POSITION'))-off
        ppq=int(next(l.strip().split()[2] for l in seg if l.strip().startswith('HASDATA ')))
        assert abs(pts[-1]['s']-start)<1.e-5 and pts[-1]['bpm']==150
        tick=0
        for line,l in enumerate(seg,track+i+1):
            w=l.strip().split()
            if not w: continue
            assert w[0] not in ('<X','Em','e','em')
            if w[0]!='E': continue
            tick+=int(w[1])
            if int(w[2],16)>>4==9 and int(w[4],16):
                ons.append(dict(line=line,tick=tick,t=start+tick*60/(150*ppq),pitch=int(w[3],16),velocity=int(w[4],16)))
    runs=[]
    for v in ons:
        if not 0<=v['t']<52: continue
        if not runs or v['t']-runs[-1][-1]['t']>.6:runs.append([])
        runs[-1].append(v)
    def signature(run):
        return sorted((v['tick']-run[0]['tick'],v['pitch'],v['velocity']) for v in run)
    labels=events(tid)
    def mark(run):
        center=np.mean([n['t'] for n in run])
        return [e['id'] for e in labels if float(e['start_s'])<=center<float(e['end_s'])]
    clusters=[dict(onset_s=round(z[0]['t'],5),last_onset_s=round(z[-1]['t'],5),notes=len(z),label=mark(z),
                   source_lines=[z[0]['line'],z[-1]['line']],same_as=[round(r[0]['t'],5) for r in runs if r!=z and signature(r)==signature(z)])
              for z in runs]
    dn=next(e for e in labels if e['id']=='dn1')
    where=[v for v in ons if float(dn['start_s'])<=v['t']<float(dn['end_s'])]
    # Timing pattern, pitches and velocities; no inference that the whole mix or audible gesture is identical.
    mix=audio(task(tid)/'input/audio/master.wav')
    parts=[mix[round((run[0]['t']-.25)*SR):round((run[0]['t']+2.25)*SR)] for run in [runs[1],runs[3],runs[5]]]
    demo=sample('PE09_ABC.wav',parts,.5)
    gold=get_json(priv(tid)/'gold/protect.json')
    # Sanity check: the scorer should reject omission of mandatory context+gaps even with oracle regions.
    stripped=gold|{'pad_s':0.0,'gap_s':0.0}
    with TemporaryDirectory() as d:
        res=score(tid,'known_regions_no_context','oracle ablation only',Path(d),{'protect.json':stripped},
                  ('audition.wav',render_audition_reel(mix,gold['regions'],pad_s=0,gap_s=0)))
    return dict(whole_track=len(ons),inside_clip=sum(len(z)for z in runs),grouping_gap=.6,clusters=clusters,
                dn1_note_on=len(where),dn1_min_s=round(where[0]['t'],6),dn1_max_s=round(where[-1]['t'],6),
                dn1_matching_clusters=next(z['same_as'] for z in clusters if 'dn1' in z['label']),
                notes_in_dn1=where,padding_test=res,demo=demo)

def alignment():
    out={}
    for code,stem,ref in [('PE03-A','a01','a01_inst_priv.wav'),('PE03-B','a02','a02_inst_priv.wav'),('PE05','program','inst_private.wav')]:
        tid=code[:4].lower()
        x=audio(task(tid)/('input/audio/'+stem+'.wav'))
        y=audio(priv(tid)/'reference'/ref)
        rows=[]
        for t in range(0,len(x)//SR-5,8):
            a=x[t*SR:(t+6)*SR].mean(axis=1)
            b=y[t*SR:(t+6)*SR].mean(axis=1)
            cc=signal.correlate(a,b,mode='full',method='fft')/np.sqrt((a@a)*(b@b))
            k=int(np.argmax(cc))-len(b)+1
            rows.append(dict(start=t,end=t+6,samples=k,ms=round(k/SR*1e3,4),corr=round(float(cc.max()),5),at_zero=round(float(cc[len(b)-1]),5)))
        lag=int(np.median([r['samples'] for r in rows]))
        windows={'PE03-A':[(.25,5.25),(5.25,11.78),(11.78,18.31),(18.31,31.37),(31.37,37.98)],
                 'PE03-B':[(0,9.83),(9.83,16.23),(16.23,22.63),(22.63,29.03),(29.03,38)],
                 'PE05':[(.8,7.1),(7.4,13.8),(14.1,27.8),(28.1,34.6),(34.9,47.6),(47.9,54.3),(54.6,66.8)]}[code]
        corrs=[]
        for a,b in windows:
            i=max(lag,round(a*SR));j=round(b*SR)
            v=x[i:j].ravel();w=y[i-lag:j-lag].ravel()
            c=float((v@w)/np.sqrt((v@v)*(w@w)))
            corrs.append(dict(a=a,b=b,aligned_cosine=round(c,5)))
        out[code]=dict(lag_samples=lag,lag_ms=round(lag/SR*1000,4),windows=rows,sections=corrs)
    return out

def other_sources():
    out={}
    for key in ['PE02','PE03-A','PE03-B','PE05','PE08','PE10-A','PE10-B']:
        r=parse_rpp(srcpath(key))
        it=r.find_item(WHITELIST[key]['full_mp3'])
        nn=r.notes_on_audio(it)
        markers=[(round(t,5),s) for t,s in r.markers_on_audio(it) if s]
        out[key]={'markers_mp3_clock':markers,'sha256':digest(srcpath(key))}
        if key=='PE02':
            out[key]['cuts_crossing_B09_notes']={str(a):[(round(n['start_s'],5),round(n['end_s'],5)) for n in nn
                if n['track']=='B09-MELODY' and n['start_s']<a<n['end_s']] for a in [52.4,148.2]}
        if key=='PE03-A':
            out[key]['near_C_B09_notes']=[(round(n['start_s'],4),round(n['end_s'],4)) for n in nn
                if n['track']=='B09-MELODY' and n['start_s']<54.6 and n['end_s']>40]
        if key=='PE08':
            _,pts,*_=raw_clock('PE08',135)
            out[key]['tempo_clip']=[p for p in pts if 0<=p['s']<72]
        if key.startswith('PE10'):
            windows=[(18.7,30.7),(165.1,177.1)] if key.endswith('A') else [(120.2,133.2),(182.,190.)]
            out[key]['overlapping_notes']={str(a):dict(collections.Counter(n['track'] for n in nn if n['start_s']<b and n['end_s']>a
                   and re.search('BRASS|HORN|STR|VIOL|CHOIR|VOICE|MELO',n['track'],re.I))) for a,b in windows}
    z=audio(priv('pe10')/'gold/trailer.wav')
    out['PE10-B']['final_8s_half_second_rms_dbfs']=np.round(10*np.log10(np.mean(z[-8*SR:].reshape(-1,SR//2,2)**2,axis=(1,2))+1e-15),2).tolist()
    return out

def run():
    report={'PE06':pe06(),'PE09':pe09(),'alignment':alignment(),'markers':other_sources(),
            'RPP_files':{k:dict(path=srcpath(k).relative_to(PACK.parent).as_posix(),sha256=digest(srcpath(k))) for k in WHITELIST}}
    write_json(OUT/'source_checks.json',report)
    print(report['PE06']['downbeats'])
    print(report['PE06']['conflicts'])
    print(report['PE09']['clusters'])
    print({k:r['lag_ms'] for k,r in report['alignment'].items()})
if __name__=='__main__':
    run()
