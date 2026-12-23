"""Build input and local evaluator trees without ever importing old package answer data."""
import sys, shutil
from plans import *
from briefs import *
def txt(p,s):
    p.parent.mkdir(exist_ok=True,parents=True)
    p.write_text(s,encoding='utf8')
def sample(p,a,d,files,r,role,outputs,ledger,tid):
    if role=='mix':
        source=p.audio; name=r+'.wav'
    else:
        source=p.d/f'{p.code}_{STEMS[r][role]}.wav'
        name=r+'_'+role+'.wav'
    out=outputs/'audio'/name
    out.parent.mkdir(exist_ok=True,parents=True)
    s=sf.info(source).samplerate
    x=get_audio(source,a,a+d)
    ensure(len(x)==round(d*FS),('crop duration',p.code,name,len(x)))
    x=signal.fftconvolve(x,signal.firwin(193,19500,fs=FS,window=('kaiser',8.0)).astype('float32')[:,None],mode='same',axes=0)
    # Keep original balance of each stem set. Singles have constant gain over the entire reel.
    gain=(10**((-20.0-db(x))/20) if role=='mix' else .68)
    gain=min(gain,.89/max(1e-9,float(abs(x).max())))
    x*=gain
    ramp=np.linspace(0,1,round(FS*.008),dtype='float32')[:,None]
    x[:len(ramp)]*=ramp
    x[-len(ramp):]*=ramp[::-1]
    sf.write(out,x,FS,subtype='PCM_24')
    ledger.append(dict(task=tid,roll=r,output=name,original=source.relative_to(LIB).as_posix(),source_sha256=sha(source),
         start_sample=round(a*s),end_sample=round((a+d)*s),source_rate=s,role=STEMS[r][role] if role!='mix' else role,
         gain=float(gain),frames=len(x),sha256=sha(out),rms_db=round(db(x),4),
         peak=float(abs(x).max())))
    files.append(name)

def build_task(tid,sound=True):
    base=ROOT/'tasks'/tid
    dest=base/'input'
    priv=base/'private'
    priv.mkdir(parents=True,exist_ok=True)
    ledger=[]; jobs=[];origins={}
    if not sound:
        old=read(priv/'ledger.json')
        ledger=old['audio']
    for r,p,a,d in reels(tid):
        ensure(a+.001>=p.full.soffs and a+d<=p.full.soffs+p.full.length+.001 and not p.warnings,(p.p,p.warnings))
        paths=[]
        for role in (['s1','s2','s3'] if tid=='r06' else ['mix']):
            if sound:sample(p,a,d,paths,r,role,dest,ledger,tid)
            else:
                name=r+'_'+role+'.wav' if role!='mix' else r+'.wav'
                oldrow=next(x for x in ledger if x['output']==name)
                ensure(sha(dest/'audio'/name)==oldrow['sha256'] and a==oldrow['start_sample']/oldrow['source_rate'] and d*FS==oldrow['frames'] and p.code in oldrow['original'],'changed crop; rebuild audio')
                paths.append(name)
        jobs.append(dict(id=r,duration=d,files=paths))
        origins[r]=dict(start_s=a,duration_s=d,**p.src_info())
    refs,aux=rolldata(tid)
    ref=dict(task=tid,authority='PREEXISTING_SESSION_EVENTS',audibility='PENDING',targets=refs,context=aux)
    if tid=='r05':
        ref['vocal_activity']={r:[[round(n.t-a,7),round(n.stop-a,7)]for n in p.select('-(MELODY|CHOIRS)') if n.stop>a and n.t<a+d] for r,p,a,d in reels(tid)}
    job=contract(tid,jobs)
    write(dest/'job.json',job)
    write(dest/'answer.stub.json',dict(task=tid,events=[]))
    txt(dest/'prompt.md',prompt(job))
    txt(dest/'usage.md',NOTICES)
    txt(dest/'requirements.txt','numpy\nsoundfile\n')
    write(priv/'ledger.json',dict(projects=origins,audio=ledger,method='Sinc polyphase → 48k. Symmetric 193-tap FIR at 19.5 kHz, delay compensated. Whole-reel gain and 8 ms edge fades.'))
    write(priv/'reference.json',ref)
    data=rubric(job)
    data['program_events']=[dict(id=z['id'],roll=z['roll'],rule=z['source_rule'],route='PROGRAM',gt=z['values'],
         optional=bool(z.get('optional')),proof='reference.json#'+z['id'],weight_share=0 if z.get('optional')else 1,
         pass_rule=job['marking'],fail_rule='越界、不匹配或与对应来源不符不计。错报按公开配对公式处理。',tolerance=job['tau'])for z in refs]
    data['mandatory_count']=sum(not g.get('optional')for g in refs)
    data['review_units']=[x['id']for x in job.get('cards',job.get('hands',job.get('pictures',job['reels'])))]
    data['gates']=[dict(id='format',rule='answer.json 格式合法且文件可重建',failure='INVALID_SUBMISSION'),
                   dict(id='review',rule='参考核定与双评未完成时不出正式分数',failure='PENDING_REVIEW')]
    data['caps']=[]
    data['human_rule']='按单元分别给 0、0.5 或 1。相差 1 或有未知则仲裁，其余取均值。缺 notes.md 时文字固定零分。'
    write(priv/'rubric.json',data)
    csvfile(priv/'optional_events.csv',[dict(id=g['id'],roll=g['roll'],reason=g.get('optional_reason','短组'),start=g['values']['start'],end=g['values']['end'])for g in refs if g.get('optional')]) if any(g.get('optional')for g in refs)else txt(priv/'optional_events.csv','id,roll,reason,start,end\\n'.replace('\\n','\n'))
    csvfile(priv/'source_events.csv',[dict(id=h['id'],roll=h['roll'],treatment='ignore-if-matched' if h.get('optional') else 'provisional',
        **h['values'],rule=h['source_rule'],rpp=origins[h['roll']]['project'],evidence_lines=','.join(str(w['line'])for w in h['witness']))for h in refs])
    shutil.copyfile(ROOT/'shared/render.py',dest/'render.py')
    shutil.copyfile(ROOT/'shared/evaluate.py',base/'evaluate.py')
    for n in ('signoff.py','listening.py'):
        if (ROOT/'shared'/n).is_file():shutil.copyfile(ROOT/'shared'/n,base/n)
    print(tid,len(refs),'source events',sum(f['duration']for f in jobs),'s',len(ledger),'wav')
    return ledger

def ledger_check():
    audio=[]
    for t in TITLES:audio+=read(ROOT/'tasks'/t/'private/ledger.json')['audio']
    used={h for p in CAT if p['apau_used_by']!='unused' for h in p.get('mp3_all_sha256',[])}
    for i,x in enumerate(audio):
        ensure(x['source_sha256'] not in used,(x['original'],'historical reuse'))
        for y in audio[:i]:
            if x['source_sha256']!=y['source_sha256']:continue
            ensure(min(x['end_sample'],y['end_sample'])<=max(x['start_sample'],y['start_sample']),(x,y))
    csvfile(ROOT/'review'/'source_ledger.csv',audio)
    print('Ledger:',len(audio),'files;',len(set(x['source_sha256']for x in audio)),'unique source audio hashes')
def locks():
    for t in TITLES:
        base=ROOT/'tasks'/t
        paths=[p for p in (base/'input').rglob('*') if p.is_file() and '__pycache__' not in p.parts]
        paths+=[p for p in (base/'private').rglob('*') if p.is_file() and p.name!='lock.json' and '__pycache__'not in p.parts and 'diagnostics' not in p.parts and p.suffix!='.wav']
        paths+=[p for p in (base/'private'/'listen').glob('*.wav')]
        paths+=[p for p in base.glob('*.py')]
        write(base/'private/lock.json',{p.relative_to(base).as_posix():sha(p)for p in sorted(paths)})
if __name__=='__main__':
    for t in TITLES:
        if not any(c in sys.argv for c in TITLES) or t in sys.argv:build_task(t,'--fast' not in sys.argv)
    ledger_check()
    locks()

