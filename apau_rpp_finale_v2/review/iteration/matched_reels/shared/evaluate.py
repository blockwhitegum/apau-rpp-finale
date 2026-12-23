"""Offline evaluator. Usage: python evaluate.py SUBMISSION [--out report.json] [--signoff FILE]."""
from pathlib import Path
import sys, math, json, argparse, hashlib
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE/'input'),str(HERE)]
try:
    import numpy as np
    import soundfile as sf
    import render as rd
except (ImportError,OSError) as error:
    if __name__=='__main__':
        print(json.dumps(dict(status='EVAL_ERROR',final_score=None,error=str(error))))
        sys.exit(2)
    raise

def digest(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def record_id(folder,job):
    h=hashlib.sha256()
    for n in ['answer.json',job['wav'],'notes.md']:
        p=folder/n
        h.update(n.encode()+b'\0'+(digest(p) if p.is_file() else 'ABSENT').encode())
    return h.hexdigest()

def near(x,y,tau):
    return min(1.,max(0.,2.-abs(x-y)/tau))
def duo(a,b):
    return .25*(a+b)+.5*min(a,b)
def window(values):
    earliest=max(values['release']+.4, values['cut4']+.18,values['coda']+.12)
    return earliest,earliest+.80

def judge_event(job,g,e):
    if e is None or g['roll']!=e['roll']:
        return 0.,dict(reason='事件缺失或来源卷不符')
    t=job['task']
    v=g['values']
    tau=job['tau']
    def m(k):return near(e[k],v[k],tau[k])
    if t=='r01':
        return .15+.85*m('time'),dict(roll=1,time=m('time'),delta_ms=round(1000*(e['time']-v['time']),3))
    if t in ('r02','r04','r06'):
        if t=='r06' and e['stem']!=v['stem']:return 0.,dict(stem=0)
        start,end=m('start'),m('end')
        length=e['end']-e['start']
        span=v['end']-v['start']
        overlap=min(e['end'],v['end'])-max(e['start'],v['start'])
        ok=overlap>0 and abs(length-span)<=max(span*.65,2*max(tau.values()))
        loc=duo(start,end) if ok else 0.
        if t=='r02' and not g.get('optional'):
            last=m('last')
            lead=[x==y for x,y in zip(e['lead'],v['lead'])]
            choir=[x in y for x,y in zip(e['harmony'],v['harmony_options'])]
            def pair(i):return .2+.3*lead[i]+.5*choir[i]
            opening=start*pair(0)
            closing=last*pair(1)
            grade=.30*loc+.35*opening+.35*closing if ok else 0.
            return grade,dict(start=start,end=end,last=last,lead_ok=lead,harmony_ok=choir,
                              opening=opening,closing=closing,span_ok=ok,interval_credit=loc)
        return (.10+.90*loc if t=='r06' else loc),dict(start=start,end=end,
            start_error_ms=round(1000*(e['start']-v['start']),3),
            end_error_ms=round(1000*(e['end']-v['end']),3),span_ok=ok)
    if t=='r03':
        count=e['beats']==v['beats']
        bpm=[]
        if count:
            for j,b in enumerate(g['pulse_times']):
                if j<=e['beats']:x=e['begin']+(e['down']-e['begin'])*j/e['beats']
                else:x=e['down']+(e['next']-e['down'])*(j-e['beats'])/4
                bpm.append(near(x,b,tau['pulse']))
        pulses=sum(bpm)/len(bpm) if count else 0.
        return .20*m('begin')+.35*m('down')+.20*m('next')+.25*pulses,dict(
            begin=m('begin'),down=m('down'),next=m('next'),meter=count,pulses=pulses)
    if t=='r05':
        slot=next(x for x in job['pictures'] if x['id']==g['id'])
        src=e['in_sample']/rd.FS+slot['sync_frame']/25
        h=near(src,v['anchor'],tau['anchor'])
        return .10+.90*h,dict(roll=1,anchor=h,sync_error_ms=round(1000*(src-v['anchor']),3))
    if t=='r07':
        lo,hi=window(v)
        host=float(lo-1e-8<=e['host']<=hi+1e-8)
        part={k:m(k)for k in ('cut1','cut2','cut3','cut4','release','coda')}
        return .15*sum(part.values())+.10*host,dict(**part,host=host,allow=[round(lo,5),round(hi,5)],early=e['host']<lo-1e-8)
    raise RuntimeError(t)

def align(job,gold,pred):
    # Maximum weight strictly ordered one-to-one matching, local to each reel.
    n,k=len(gold),len(pred)
    w=[[0.]*(k+1) for _ in range(n+1)]
    trace={}
    for i in range(1,n+1):
        for j in range(1,k+1):
            weight=judge_event(job,gold[i-1],pred[j-1])[0]
            z,_,ix,jx=max((w[i-1][j],1,i-1,j),(w[i][j-1],2,i,j-1),
                (w[i-1][j-1]+weight,3 if weight>0 else -1,i-1,j-1))
            w[i][j]=z;trace[i,j]=(ix,jx)
    ret={}
    while n and k:
        i,j=trace[n,k]
        if i<n and j<k:ret[i]=j
        n,k=i,j
    return ret

def metric(job,reference,ans):
    rows=rd.check(job,ans)
    t=job['task']
    cases=reference['targets']
    main=[g for g in cases if not g.get('optional')]
    if not main:raise RuntimeError('无有效判分点')
    items=[]
    extras=[]
    ignored=[]
    def append(g,e):
        v,desc=judge_event(job,g,e)
        items.append(dict(id=g['id'],roll=g['roll'],credit=round(v,8),decision=e,detail=desc))
    if t in ['r02','r04']:
        for r in job['reels']:
            gold=[g for g in main if g['roll']==r['id']]
            opts=[g for g in cases if g['roll']==r['id'] and g.get('optional')]
            pred=[e for e in rows if e['roll']==r['id']]
            # Only sufficiently localized matches are optional. Each may be removed once.
            reserved=set()
            for op in opts:
                best=max([(judge_event(job,op,e)[0],j)for j,e in enumerate(pred) if j not in reserved],default=(0,-1))
                if best[0]>=.60:
                    reserved.add(best[1]);ignored.append(pred[best[1]])
            pred=[e for j,e in enumerate(pred) if j not in reserved]
            matched=align(job,gold,pred)
            for i,g in enumerate(gold):append(g,pred[matched[i]] if i in matched else None)
            extras.extend(e for j,e in enumerate(pred) if j not in matched.values())
        credit=2*sum(x['credit']for x in items)/(len(main)+len(rows)-len(ignored))
    else:
        byid={e[rd.one_of(t)]:e for e in rows}
        for g in main:append(g,byid.get(g['id']))
        if t=='r03':
            extras=[e for e in rows if e['roll'] not in {g['id']for g in main}]
            credit=2*sum(x['credit'] for x in items)/(len(main)+len(rows))
        else:credit=sum(x['credit'] for x in items)/len(main)
    violations=[]
    if extras:violations.append('有额外触发，请逐条复查')
    if any(x['credit']<.5 for x in items):violations.append('至少一个必要动作的得分不足一半')
    if t=='r02' and any(not all(x['detail'].get('harmony_ok',[False])) for x in items):violations.append('伴唱定音有缺漏，请核对进退提示')
    if t=='r03' and any(not x['detail'].get('meter',False) for x in items):violations.append('错拍号或未交')
    if t=='r07' and any(x['detail'].get('early') for x in items):violations.append('话筒抢入')
    if t=='r07' and any(x['detail'].get('host')==0 for x in items):violations.append('开麦点超出窗口')
    if t=='r05':
        for e in rows:
            f=next(m['frames'] for m in job['pictures'] if m['id']==e['slot'])
            for sec in [e['in_sample']/rd.FS,e['in_sample']/rd.FS+f/25]:
                if any(lo<sec<hi for lo,hi in reference['vocal_activity'][e['roll']]):
                    violations.append(e['slot']+' 切边穿过主唱或伴唱音符，请复听有无断词')
                    break
    gross=round(min(100.,100*credit),5)
    return dict(program_gross_norm=gross,program_final_norm=gross,
                items=items,extra=extras,
                ignored_optional=ignored,rework_reasons=violations)

def verify_static(root):
    filelist=rd.strict(root/'private'/'lock.json')
    required={'input/job.json','input/render.py','private/reference.json','private/ledger.json','private/rubric.json',
              'private/source_check.json','evaluate.py','signoff.py','listening.py'}
    if not required.issubset(filelist):raise RuntimeError('评阅校验表不完整')
    for rel,expected in filelist.items():
        if not (root/rel).is_file() or digest(root/rel)!=expected:raise RuntimeError('评阅材料缺失或变更 '+rel)

def compare_output(root,job,ans,path):
    rd.require(path.is_file(),f"缺 {job['wav']}")
    expected=rd.make(root/'input',job,ans)
    peak=total=0.
    rd.require(np.isfinite(expected).all() and np.max(abs(expected))<1,'按清单重建会削波')
    try:
        with sf.SoundFile(path) as f:
            rd.require(f.format in ('WAV','WAVEX') and f.subtype in ('PCM_24','FLOAT') and f.samplerate==rd.FS
               and f.channels==2 and f.frames==len(expected),'格式或采样帧数不符')
            for offset in range(0,len(expected),262144):
                ref=expected[offset:offset+262144]
                block=f.read(frames=len(ref),dtype='float32',always_2d=True)
                rd.require(block.shape==ref.shape,'音频数据截断')
                rd.require(np.isfinite(block).all() and np.max(abs(block))<1,'非有限信号或峰值越界')
                diff=block-ref
                peak=max(peak,float(np.max(abs(diff))))
                total+=float(np.sum(np.square(diff,dtype=np.float64)))
    except sf.LibsndfileError as ex:raise rd.Invalid('音频无法打开') from ex
    err=math.sqrt(total/expected.size)
    rd.require(peak<=3e-5 and err<=4e-6,'音频与清单不一致，或间隔、淡化、保护区改变')
    return dict(frames=len(expected),peak_residual=peak,rms_residual=err)

def signed(root,job,summary,sign_path):
    # Signatures are workflow records held by the evaluator, not claimant-provided identity proof.
    from signoff import resolve
    return resolve(root,job,summary,rd.strict(sign_path))

def assess(root,folder,sign_path=None,verify=True):
    if verify:verify_static(root)
    if not folder.is_dir():raise RuntimeError('未找到答卷目录')
    job=rd.strict(root/'input/job.json')
    ref=rd.strict(root/'private/reference.json')
    if not ref['targets'] or ref['task']!=job['task']:raise RuntimeError('评阅数据不一致')
    a=folder/'answer.json'
    result=dict(task=job['task'],status='PENDING_REVIEW',reference_status='PENDING',
        final_score=None,program_gross_norm=None,program_final_norm=None,
        release_status='HOLD_DIAGNOSTIC' if job['task']=='r07' else 'LOCAL_PILOT',
        integrity=[],rework_reasons=[],submission_id=record_id(folder,job),reference_id=digest(root/'private/reference.json'),rubric_id=digest(root/'private/rubric.json'))
    try:
        rd.require(a.is_file() and a.stat().st_size<=1048576,'缺 answer.json 或文件超过 1 MiB')
        try:ans=rd.strict(a)
        except (ValueError,RecursionError) as exc:raise rd.Invalid(f'答卷 JSON 无效 {str(exc)[:160]}') from exc
        result.update(metric(job,ref,ans))
        result['audio']=compare_output(root,job,ans,folder/job['wav'])
    except rd.Invalid as err:
        result['integrity'].append(str(err))
        result['needs_rework']=True
        result['program_final_norm']=0.
        result['status']='INVALID_SUBMISSION'
        result['program_points']=0.
        result['pending_range']=[0.,0.]
        return result
    part=round(.8*result['program_final_norm'],5)
    result['program_points']=part
    if result['rework_reasons']:result['needs_rework']=True
    else:result['needs_rework']=False
    notes=folder/'notes.md'
    try:note_text=notes.read_text('utf-8-sig').strip() if notes.is_file() and 0<notes.stat().st_size<=1048576 else ''
    except UnicodeError:note_text=''
    has=bool(note_text and note_text!='# '+job['task'].upper()+'　听辨记录')
    result['has_notes']=has
    result['engineering_fixture']=bool(has and 'ENGINEERING_FIXTURE_ONLY' in note_text)
    if result['engineering_fixture']:result['status']='FIXTURE_ONLY'
    if not has:
        result['rework_reasons'].append('缺有效 notes.md，文字项记零')
        result['needs_rework']=True
    result['pending_range']=[part,round(part+(20 if has else 12),5)]
    if sign_path:
        if sign_path.resolve().is_relative_to(folder.resolve()):raise ValueError('签核文件须由评阅方单独持有')
        result.update(signed(root,job,result,sign_path))
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('submission',type=Path)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--signoff',type=Path,help='仅评阅方的签核文件')
    args=parser.parse_args()
    try:report=assess(HERE,args.submission,args.signoff)
    except Exception as ex:report=dict(status='EVAL_ERROR',final_score=None,error=str(ex))
    out=json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)
    if args.out:args.out.write_text(out+'\n','utf8')
    print(out)
    return {'EVAL_ERROR':2,'INVALID_SUBMISSION':1}.get(report['status'],0)
if __name__=='__main__':sys.exit(main())

