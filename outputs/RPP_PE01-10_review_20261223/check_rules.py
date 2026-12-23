"""Known-answer perturbations. Every test here uses the old answer as an experimental control, never as truth."""
from check_inputs import OUT,PACK,get_json,write_json,score,audio,prep_edits
from check_sources import priv
from apau_post.render import render_cue_track,render_edl,render_gain_automation
from tempfile import TemporaryDirectory
from pathlib import Path
import re
import numpy as np
import soundfile as sf

def check():
    out=[]
    with TemporaryDirectory() as td:
        tid='pe04'
        prompt=(PACK/'tasks/pe04/input/prompt.md').read_text(encoding='utf8')
        advertised={n:float(s) for n,s in re.findall(r'`(a0[12]\.wav)` ([0-9.]+) s',prompt)}
        actual={p.name:sf.info(p).duration for p in (PACK/'tasks/pe04/input/audio').glob('*.wav')}
        assert advertised=={'a01.wav':56,'a02.wav':67} and actual=={'a01.wav':58,'a02.wav':65}
        doc=get_json(priv(tid)/'gold/clearance.json')
        for e in doc['blocked_windows']+doc['safe_windows']:
            if e['end_s']==actual[e['reel']]:
                e['end_s']=advertised[e['reel']]
        out.append(score(tid,'prompt_ends','keep all decisions and only use public reel endpoints',Path(td),
                      {'clearance.json':doc},info={'prompt':advertised,'actual':actual}))
    for tid,wt in [('pe02','spot.wav'),('pe10','trailer.wav')]:
        with TemporaryDirectory() as td:
            src=audio(tid)
            known=get_json(priv(tid)/'gold/edits.json')
            order=[c['source'] for c in known['clips']]
            plan,n=prep_edits(tid,order,src,'shifted')
            for c,k in zip(plan['clips'],known['clips']):
                c['fade_in']=k['fade_in']
                c['fade_out']=k['fade_out']
                assert c['source_in']!=k['source_in']
                assert c['source_out']-c['source_in']==k['source_out']-k['source_in']
            y=render_edl(src,plan['clips'],n)
            out.append(score(tid,'source_shift','all four source IN points changed',Path(td),{'edits.json':plan},(wt,y)))
    with TemporaryDirectory() as td:
        tid='pe06'
        gold=get_json(priv(tid)/'gold/pulse.json')
        t=[a['time_s'] for a in gold['events'] if a['cue_type']=='downbeat']
        est=np.linspace(t[0],t[-1],len(t))
        period=float((est[1]-est[0])/16)
        evs=[dict(cue_type='downbeat',time_s=round(float(x),6)) for x in est]
        evs.extend(dict(cue_type='prep',time_s=round(float(x-period),6)) for x in est[2::2])
        evs.sort(key=lambda e:e['time_s'])
        dd=[]
        for e,g in zip(evs,sorted(gold['events'],key=lambda a:a['time_s'])):
            assert e['cue_type']==g['cue_type']
            dd.append(round(1000*(e['time_s']-g['time_s']),3))
        meta={'bpm':60/period,'downbeat_delta_ms':np.round(1000*(est-t),3).tolist(),'event_deltas_ms':dd}
        y=render_cue_track(65*48000,evs)
        out.append(score(tid,'fixed_grid_with_two_given_anchors','Known first/last downbeat; linear spacing; inferred prep',Path(td),
            {'pulse.json':dict(schema='pulse.v1',events=evs)},('click.wav',y),meta))
    with TemporaryDirectory() as td:
        tid='pe08'
        gold=get_json(priv(tid)/'gold/show.json')
        evs=[]
        for c in gold['events']:
            # One different staging choice per lighting move, same section boundaries and rhythm.
            t=c['time_s']+({'chase':8*60/165,'hit':8*60/165}.get(c['cue_type'],0))
            evs.append(dict(cue_type=c['cue_type'],time_s=round(t,6),frame=round(t*25)))
        y=render_cue_track(72*48000,evs)
        out.append(score(tid,'next_eight_count','move chase and hit one full eight-count later',Path(td),
            {'show.json':dict(schema='show.v1',events=evs,fps=25)},('preview.wav',y)))
    with TemporaryDirectory() as td:
        tid='pe03'
        gold=get_json(priv(tid)/'gold/guide.json')
        # Swap which of the first two entrances goes to the audience. Keep all timings, counts and hold cues.
        evs=[]
        for i,c in enumerate(gold['events']):
            role=c['cue_type']
            if i%4 in (0,2): role={'lead':'crowd','crowd':'lead'}[role]
            evs.append(dict(cue_type=role,time_s=c['time_s']))
        y=render_cue_track(76*48000,evs)
        out.append(score(tid,'swap_roles','swap lead/crowd on the first two entrances in both songs',Path(td),
            {'guide.json':dict(schema='guide.v1',events=evs)},('guide.wav',y)))
    with TemporaryDirectory() as td:
        tid='pe01'
        gold=get_json(priv(tid)/'gold/automation.json')
        src=audio(tid)
        plan=gold|{'segments':[s|dict(start_s=s['start_s']+.4,end_s=s['end_s']+.4) for s in gold['segments']]}
        y=render_gain_automation(src,plan['segments'],master_gain_db=plan.get('master_gain_db',0))
        out.append(score(tid,'late_400ms','shift every boundary later by 400 ms',Path(td),{'automation.json':plan},('print.wav',y)))
        text=(priv(tid)/'gold/notes.md').read_text(encoding='utf8')
        selections={float(a):stem+'.wav' for a,stem in re.findall(r'`([0-9.]+)–[0-9.]+ s`（(s\d+)）',text)}
        changes=[dict(start=s['start_s'],json_stem=s['stem'],notes_stem=selections[s['start_s']])
                 for s in gold['segments'] if selections[s['start_s']]!=s['stem']]
        assert len(changes)==3
        translated=[dict(stem=selections[s['start_s']],start_s=s['start_s'],end_s=s['end_s'],gain_db=s['gain_db'],
                         fade_in_ms=s['fade_in_ms'],fade_out_ms=s['fade_out_ms']) for s in gold['segments']]
        plan={'schema':gold['schema'],'segments':translated,'master_gain_db':gold['master_gain_db']}
        y=render_gain_automation(src,translated,master_gain_db=plan['master_gain_db'])
        out.append(score(tid,'follow_reference_notes','use only stem choices described by gold notes',Path(td),{'automation.json':plan},('print.wav',y),changes))
    write_json(OUT/'rule_checks.json',out)
    for x in out: print(x['id'],x['test'],x['program_atoms'],x['measurements'])
if __name__=='__main__':
    check()
