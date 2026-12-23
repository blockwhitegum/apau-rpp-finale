"""Self-contained acceptance tests. Call with path to one expanded evaluator or run under the source tree."""
from pathlib import Path
import sys,os,json,tempfile,subprocess,hashlib,copy,shutil,math,collections,argparse
import numpy as np
import soundfile as sf
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from independent_render import run as render_independent
PROJECT=HERE.parent
def load(p):return json.loads(p.read_text('utf-8-sig'))
def put(p,x):p.write_text(json.dumps(x,ensure_ascii=False,allow_nan=False)+'\n','utf8')
def call(argv,wd,code=0):
    s=subprocess.run([sys.executable,'-B','-I','-X','utf8']+[str(x)for x in argv],cwd=wd,capture_output=True,text=True,encoding='utf8',errors='replace')
    if s.returncode!=code:raise RuntimeError((argv,s.returncode,s.stderr[-700:],s.stdout[:300]))
    return s.stdout
def run(base):
    base=base.resolve()
    sys.path[:0]=[str(base/'input'),str(base)]
    for module in ['evaluate','render','signoff','listening']:sys.modules.pop(module,None)
    import evaluate as E,render as rd,signoff as sg
    j=load(base/'input/job.json');t=j['task']
    r=load(base/'private/reference.json')
    ref=load(base/'private/fixture/answer.json');alternate=load(base/'private/alternate.json')
    passed=[]
    def check(label,ok):
        if not ok:raise AssertionError((t,label))
        passed.append(label)
    def rejects(name,fn):
        try:fn()
        except (ValueError,RuntimeError,rd.Invalid,UnicodeError):passed.append(name);return
        raise AssertionError(('unexpected acceptance',t,name))
    def metric(a):return E.metric(j,r,a)
    def score(a):return metric(a)['program_gross_norm']
    E.verify_static(base);check('file_locks',True)
    check('scope',j['task']==r['task'] and len(r['targets'])>=4)
    check('engineering_points',score(ref)==100 and score(alternate)==100)
    check('rework_decoupled',not metric(ref)['rework_reasons'])
    check('empty',score(dict(task=t,events=[]))==0)
    check('omit',0<score(dict(task=t,events=ref['events'][1:]))<100)
    check('order',score(dict(task=t,events=ref['events'][::-1]))==100)
    check('public_windows',all(E.near(0,v,v)==1. and abs(E.near(0,v*1.5,v)-.5)<1.e-7 and E.near(0,2*v,v)==0. for v in j['tau'].values()))
    rejects('duplicate',lambda:score(dict(task=t,events=ref['events']+[ref['events'][0]])))
    for prop,value in [('roll','unknown'),('unexpected',0),('roll',['a01']),('roll',None)]:
        broken=copy.deepcopy(ref)
        broken['events'][0][prop]=value
        rejects('field_'+prop+'_'+str(value),lambda:score(broken))
    key=next(f for f,v in ref['events'][0].items()if type(v) in [float,int])
    for value in [-100000,10**120,float('inf'),float('nan'),False,None]:
        broken=copy.deepcopy(ref);broken['events'][0][key]=value
        rejects('invalid_number_'+str(value)[:12],lambda:score(broken))
    def mutated(index=-1,**kw):
        x=copy.deepcopy(ref);x['events'][index].update(kw);return x
    if t=='r01':
        rejects('short_context',lambda:score(mutated(time=.2)))
        x=mutated(time=ref['events'][-1]['time']+1.)
        check('not_just_reel',score(x)<90)
    if t=='r02':
        for k in (.30,.56):
            check('inclusive_last_'+str(k),len(rd.check(j,dict(task=t,events=[ref['events'][0]|dict(start=.1,last=k,end=.6)])))==1)
        for k in (.29999,.56001):
            rejects('outside_last_'+str(k),lambda:rd.check(j,dict(task=t,events=[ref['events'][0]|dict(start=.1,last=k,end=.6)])))
        check('grey_ignored',len(metric(alternate)['ignored_optional'])==2)
        check('eligibility',len(ref['events'])==6 and len(alternate['events'])==8)
        h=ref['events'][0]
        bad=[(o+5)%12 if (o+5)%12!=p else (o+2)%12 for o,p in zip(h['harmony'],h['lead'])]
        check('wrong_pitch',score(mutated(0,harmony=bad))<100)
        rejects('unison',lambda:score(mutated(0,harmony=h['lead'])))
        rejects('size',lambda:score(mutated(0,lead=[7,2,7])))
        rejects('swapped_time',lambda:score(mutated(0,last=h['end'])))
        x=copy.deepcopy(ref);x['events'].append(h|dict(roll='a02'))
        check('false_positive',score(x)<100 and len(metric(x)['extra'])==1)
        check('one_to_one',len(E.align(j,[r['targets'][0]],[h,h]))==1)
    if t=='r03':
        def bounds(d,n):
            return rd.check(j,dict(task=t,events=[dict(roll='a01',begin=.9,beats=2,down=d,next=n)]))
        for d,n in [(1.38,2.34),(3.7,9.3),(1.38,6.98),(3.7,4.66)]:
            check('inclusive_period_'+str(d)+'_'+str(n),len(bounds(d,n))==1)
        for d,n in [(1.37999,2.34),(3.70001,9.3),(1.38,2.33999),(3.7,9.30001)]:
            rejects('outside_period_'+str(d)+'_'+str(n),lambda:bounds(d,n))
        g=next(q for q in r['targets'] if q['id']=='a01')
        assert g['values']['beats']==5
        def check_single(**patch):
            a=dict(roll=g['roll'],**g['values'])|patch
            return metric(dict(task=t,events=[a]))['items'][0]
        check('three_correct_anchors_wrong_meter',check_single(beats=3)['credit']==.50)
        check('correct_transition_alone',check_single(beats=2,begin=12.46,down=13.86,next=16.66)['credit']==.20)
        check('complete_cue',check_single()['credit']==1. and check_single()['detail']['pulses']==1.)
        check('four_beats',len(r['context'])==10 and len(ref['events'])==11)
        x=copy.deepcopy(ref);x['events'].append(ref['events'][0]|dict(roll=next(iter(r['context']))))
        check('ordinary_transition',len(metric(x)['extra'])==1 and score(x)<100)
        e=ref['events'][0]
        rejects('wrong_meter',lambda:score(mutated(0,beats=4)))
        check('all_meters',{h['beats']for h in ref['events']}=={2,3,5,6})
        check('two_four_recovered',any(z['beats']==2 and abs(z['down']-z['begin']-1.04348)<.001 for z in ref['events']))
        check('half_tempo_recovered',any(abs((z['down']-z['begin'])/z['beats']/(z['next']-z['down'])*4-2)<.001 for z in ref['events']))
    if t=='r04':
        x=mutated(0,start=.2,end=j['reels'][0]['duration']-.2)
        check('whole_roll_not_hit',score(x)<100)
        rejects('submit_pad',lambda:score(mutated(0,pad=0.)))
        e=ref['events'][0]
        rejects('interval_overlap',lambda:score(dict(task=t,events=[e,e|dict(end=e['end']+.2)])))
        check('prior_exclusion_restored',any(h['roll']=='a02' and len(h['witness'])==36 and abs(h['values']['start']-13.479)<.002 for h in r['targets']))
        check('same_time_one_match',len(E.align(j,[r['targets'][0]],[e,e]))==1)
    if t=='r05':
        rejects('negative_sample',lambda:score(mutated(in_sample=-1)))
        rejects('end_overrun',lambda:score(mutated(in_sample=48000*22-5)))
        rejects('over_fade',lambda:score(mutated(fade_ms=150.1)))
        rejects('over_gain',lambda:score(mutated(gain_db=6.1)))
        check('first_sample_is_insufficient',score(dict(task=t,events=[q|dict(in_sample=0)for q in ref['events']]))<=10.001)
        bounds={p['id']:48000*22-p['frames']*1920 for p in j['pictures']}
        misaligned=[q|dict(in_sample=q['in_sample']+(9600 if q['in_sample']+9600<=bounds[q['slot']] else -9600))for q in ref['events']]
        check('slip_5_frames',score(dict(task=t,events=misaligned))<=10.001)
        check('both_sides_within_full_window',all(score(dict(task=t,events=[q|dict(in_sample=q['in_sample']+k*3840)for q in ref['events']]))>99.99 for k in [-1,1]))
        check('no_singing_on_edges',all(min(h['near_vocal_s'])>.135 for h in r['targets']))
        m2_index=next(i for i,item in enumerate(ref['events']) if item['slot']=='m2')
        early=metric(mutated(m2_index,in_sample=ref['events'][m2_index]['in_sample']-7200))
        check('cut_crossed_at_partial_credit',.1<next(v['credit']for v in early['items']if v['id']=='m2')<1 and
              any('m2 切边穿过' in v for v in early['rework_reasons']) and early['program_gross_norm']==early['program_final_norm'])
        for k in [-3840,3840]:
            within=metric(mutated(m2_index,in_sample=ref['events'][m2_index]['in_sample']+k))
            check('margin_two_frames_'+str(k),within['program_gross_norm']>99.99 and not within['rework_reasons'])
        check('fixed_picture',sum(f['frames'] for f in j['pictures'])==2000 and j['pictures'][6]['frame']==1000 and next(f for f in j['pictures']if f['id']=='m4')['frames']==224)
        e=next(h for h in ref['events']if h['slot']=='m4')
        detect=e['in_sample']/48000+180/25
        check('old_cut_crossed_backing_vocal',any(a<detect<b for a,b in r['vocal_activity'][e['roll']]))
        check('positive_and_negative_gain',{h['gain_db']for h in alternate['events']}=={-2.5,2.5})
    if t=='r06':
        rejects('wrong_roll',lambda:score(mutated(0,roll='a02')))
        rejects('excessive_reduction',lambda:score(mutated(gain_db=-35)))
        rejects('short_handoff',lambda:score(mutated(0,end=ref['events'][0]['start']+.2)))
        check('wrong_bus',abs(score(mutated(0,stem='s3'if ref['events'][0]['stem']!='s3' else 's1'))-100*(len(ref['events'])-1)/len(ref['events']))<.00001)
        check('routing_only',score(dict(task=t,events=[h|dict(start=.01,end=.6)for h in ref['events']]))<=10.001)
        check('premature_handoff',score(dict(task=t,events=[h|dict(start=h['start']-.4,end=h['end']-.4)for h in ref['events']]))<=10.001)
    if t=='r07':
        start=E.window(ref['events'][0])[0]
        check('opening_choice',all(score(mutated(0,host=start+k))==100 for k in (0,.33,.8)))
        check('early_host',score(mutated(0,host=start-.05))<100 and '话筒抢入'in metric(mutated(0,host=start-.05))['rework_reasons'])
        rejects('shot_order',lambda:score(mutated(cut1=20,cut2=19)))
    with tempfile.TemporaryDirectory()as wd:
        tmp=Path(wd);folder=tmp/'reply';folder.mkdir()
        file=folder/'answer.json'
        wav=folder/j['wav'];notes=folder/'notes.md'
        for ix,literal in enumerate(['{"task":"a","task":"b"}','[NaN]','[Infinity]','[-Infinity]','[1e400]','[]','{']):
            file.write_text(literal,'utf8')
            result=E.assess(base,folder,verify=False)
            check('bad_json_'+str(ix),result['status']=='INVALID_SUBMISSION'and result['program_points']==0 and result['final_score']is None)
        put(file,ref)
        result=E.assess(base,folder,verify=False)
        check('missing_wav_keeps_gross',result['program_gross_norm']==100 and result['program_final_norm']==0 and result['status']=='INVALID_SUBMISSION')
        shutil.copyfile(base/'private/fixture/notes.md',notes)
        call([base/'input/render.py',folder],tmp)
        rep=json.loads(call([base/'evaluate.py',folder],tmp))
        check('cli_engineering_only',rep['status']=='FIXTURE_ONLY'and rep['program_points']==80 and rep['program_gross_norm']==100 and rep['final_score']is None)
        check('output_shape',sf.info(wav).channels==2 and sf.info(wav).subtype=='PCM_24')
        x=sf.info(wav)
        if t=='r05':check('two_1000_frame_versions',x.frames==3840000)
        if t=='r04' or t=='r01':
            v=sorted(ref['events'],key=lambda w:(w['roll'],w.get('time',w.get('start'))))[0]
            pos=(rd.ns(v['time'])-72000 if t=='r01'else rd.ns(v['start'])-9600)
            width=(192000 if t=='r01' else rd.ns(v['end'])+9600-pos)
            a=sf.read(wav,frames=width+16800)[0]
            b=sf.read(base/'input/audio'/(v['roll']+'.wav'),start=pos,frames=width)[0]
            check('exact_pad_and_gap',np.array_equal(a[:width],b)and not a[width:].any())
            if t=='r04':
                old=sf.read(wav)[0]
                sf.write(wav,old[9600:-9600],48000,subtype='PCM_24')
                bad=E.assess(base,folder,verify=False)
                check('missing_padding',bad['program_final_norm']==0 and bad['status']=='INVALID_SUBMISSION')
        with sf.SoundFile(wav,'r+') as f:
            f.seek(173);f.write(np.full((128,2),.44))
        bad=E.assess(base,folder,verify=False)
        check('same_length_different_audio',bad['status']=='INVALID_SUBMISSION' and bad['program_gross_norm']==100 and bad['program_final_norm']==0)
        sf.write(wav,np.zeros((500,1)),44100,subtype='PCM_16')
        check('wrong_format',E.assess(base,folder,verify=False)['status']=='INVALID_SUBMISSION')
        wav.write_bytes(b'invalid audio')
        check('corrupt_wav',E.assess(base,folder,verify=False)['status']=='INVALID_SUBMISSION')
        put(file,alternate);notes.unlink()
        render_independent(base/'input',folder)
        independent=E.assess(base,folder,verify=False)
        check('alternate_own_renderer_float',independent['program_final_norm']==100 and independent['status']=='PENDING_REVIEW'and independent['final_score']is None)
        check('no_notes_upper',independent['pending_range']==[80.,92.]and independent['needs_rework'])
        notes.write_text('# '+t.upper()+'　听辨记录\n','utf8')
        check('empty_saved_header',not E.assess(base,folder,verify=False)['has_notes'])
        notes.write_text('供回归验证。无人工听审结论。','utf8')
        withnotes=E.assess(base,folder,verify=False)
        check('pending',withnotes['pending_range']==[80.,100.] and withnotes['final_score']is None)
        check('different_ids',withnotes['submission_id']!=independent['submission_id'])
        put(folder/'signoff.json',{})
        rejects('no_claimant_signoff',lambda:E.assess(base,folder,folder/'signoff.json',verify=False))
        put(tmp/'invalid.json',dict(kind='REVIEW_PACKAGE_V2',task='unrelated'))
        check('invalid_review_error',json.loads(call([base/'evaluate.py',folder,'--signoff',tmp/'invalid.json'],tmp,2))['status']=='EVAL_ERROR')
        (tmp/'private').mkdir();put(tmp/'private/lock.json',{})
        rejects('empty_lock',lambda:E.verify_static(tmp))
        party=copy.deepcopy(load(base/'private/lock.json'))
        put(tmp/'private/lock.json',party)
        rejects('missing_assets',lambda:E.verify_static(tmp))
        rejects('missing_dual',lambda:sg.first_listens(base,j,[]))
        rejects('reject_marked_fixture',lambda:sg.verify_record(dict(task=t,kind='REFERENCE_REVIEW_V2',fixture=True,independent=True),j,'REFERENCE_REVIEW_V2'))
        check('all_files_immutable',E.verify_static(base)is None)
    print(t,len(passed),'PASS',flush=True)
    return dict(status='PASS',checks=passed,source_replay=rep['program_gross_norm'],independent_float_replay=independent['program_gross_norm'],
                first_audio=rep['audio'],alternate_audio=independent['audio'],final_score=None,human_review='PENDING')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('path',nargs='?',type=Path)
    args=parser.parse_args()
    if args.path:
        print(json.dumps(run(args.path),ensure_ascii=False))
    else:
        results={p.name:run(p)for p in sorted((PROJECT/'tasks').glob('r??'))}
        dest=PROJECT/'review/regression.json'
        dest.write_text(json.dumps(dict(status='PASS',count=sum(len(e['checks'])for e in results.values()),tasks=results),ensure_ascii=False,indent=2)+'\n','utf8')

