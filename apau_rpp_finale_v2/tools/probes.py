"""Source-linked measurement checks and private audition tracks. No labels from model output."""
from source import *
from pairs import fit_pair
from plans import TITLES
import sys
sys.path.insert(0,str(ROOT/'shared'))
import render as rd
import evaluate as ev

def basename(t):return ROOT/'tasks'/t
def getjob(t):return read(basename(t)/'input/job.json')
def fixtures(t,variant=0):
    base=basename(t)
    job=getjob(t)
    ref=read(base/'private/reference.json')
    checks=read(base/'private/source_check.json')
    checked={z['id']:z for row in checks['reels']for z in row['events']}
    ensure(set(checked)=={g['id']for g in ref['targets']},'source checks out of date')
    events=[]
    for g in ref['targets']:
        if g.get('optional') and not variant:continue
        ctx=checked[g['id']]
        ensure(ctx['recomputed'] and ctx['values']==g['values'],g['id'])
        v=ctx['values'].copy()
        item=dict(roll=g['roll'])
        if t=='r01':
            item.update(card=g['id'])
            if variant:v['time']+=.091
        if t=='r02':
            opt=v.pop('harmony_options')
            v['harmony']=[q[-1 if variant else 0] for q in opt]
            if variant:
                for key in ('start','last','end'):v[key]+=.054
        if t=='r03' and variant:
            for key in ('begin','down','next'):v[key]-=.027
        if t=='r04' and variant:v.update(start=v['start']-.057,end=v['end']+.067)
        if t=='r05':
            picture=next(z for z in job['pictures'] if z['id']==g['id'])
            off=rd.ns(v.pop('anchor'))-picture['sync_frame']*1920
            gain=-2.5 if variant else 0.
            if variant and g['id'] in ('m1','m2','m6'):
                y=rd.read_audio(base/'input',g['roll']+'.wav')[off:off+picture['frames']*1920]
                if np.max(abs(y))*10**(2.5/20)<.998:gain=2.5
            v.update(slot=g['id'],in_sample=off,gain_db=gain,fade_ms=80 if variant else 28)
        if t=='r06':
            v.update(id=g['id'],gain_db=-6. if variant else -9.,fade_ms=150 if variant else 60)
        if t=='r07':
            early=max(v['release']+.4,v['cut4']+.18,v['coda']+.12)
            v.update(host=round(early+(.8 if variant else .4),7))
        events.append(item|v)
    ans=dict(task=t,events=events)
    rd.check(job,ans)
    return ans

def pitch_evidence(x,desired):
    """Strongest local harmonic-pitch support, not a transcription or a source classification."""
    x=np.asarray(x)
    if len(x)<1240:return dict(relative_db=None,classes=[])
    if len(x)>round(.45*FS):x=x[:round(.45*FS)]
    size=65536
    amp=abs(np.fft.rfft(x*np.hanning(len(x)),size))
    cand=np.arange(37,90)
    f=440.*2**((cand-69)/12)*size/FS
    vec=np.zeros(len(f))
    for k in (1,2,3,4):
        vec+=np.array([amp[round(i*k*.982):round(i*k*1.018)+1].max() for i in f])/math.sqrt(k)
    val=np.array([vec[cand%12==k].max() for k in range(12)])
    mx=max(val.max(),1e-6)
    rel=20*math.log10(max(1.e-7,val[desired]/mx))
    return dict(relative_db=round(rel,2),rank=int((val>val[desired]).sum())+1,classes=[int(k)for k in np.argsort(-val)[:4]])

def listenwav(path,x,rate=24000):
    x=signal.resample_poly(x,1,FS//rate,axis=0,window=('kaiser',8.))
    x*=min(1.,.95/max(1e-8,float(np.abs(x).max())))
    sf.write(path,x,rate,subtype='PCM_16')
    return path.name

def process(t):
    base=basename(t)
    priv=base/'private'
    dest=priv/'listen';dest.mkdir(exist_ok=True)
    job=getjob(t);ref=read(priv/'reference.json');ledger=read(priv/'ledger.json')
    manifest={}
    for r in job['reels']:
        k=r['id'];d=r['duration']
        records=ledger['projects'][k];a=records['start_s'];b=a+d
        raw=get_audio(LIB/records['media'],a,b)
        wave=[rd.read_audio(base/'input',f)for f in r['files']]
        inp=sum(wave)/len(wave)
        fs=[dict(label='原卷' if len(wave)==1 else '三路合听',path='../input/audio/'+r['files'][0] if len(wave)==1 else 'listen/'+listenwav(dest/(k+'_sum.wav'),inp))]
        details={}
        targets=[g for g in ref['targets']if g['roll']==k]
        signals={}
        if t=='r02':
            c=ref['context'][k]['calibration']
            y=get_audio(LIB/c['file'],a-1,b+.25)
            lag=c['delay_samples']
            y=y[FS-lag:FS-lag+len(raw)]
            ensure(y.shape==raw.shape,'instrumental length')
            lag2,corr=fit_pair(raw,y)
            ensure(abs(lag2)<=6,(k,lag2))
            y*=c['projection_gain']
            diff=raw-y
            gain=next(z['gain']for z in ledger['audio'] if z['roll']==k)
            gain=min(gain,.94/max(np.max(abs(y)),np.max(abs(diff))))
            fs.extend([dict(label='配套伴奏 · 校时后',path='listen/'+listenwav(dest/(k+'_music.wav'),y*gain)),
                       dict(label='配平差值 · 含串音',path='listen/'+listenwav(dest/(k+'_residual.wav'),diff*gain))])
            details.update(lag_samples=lag,paired_check_lag=lag2,ncc=round(corr,5),gain=c['projection_gain'],preview_gain=float(gain))
            for g in targets:
                main=g['witness'][:g['count']]
                other=g['witness'][g['count']:]
                hints=[]
                for i in (0,-1):
                    u=main[i];left=u['on']-a;right=u['off']-a
                    for who,n in [('lead',u)]+[('choir',h)for h in other if abs(h['on']-u['on'])<.0600001]:
                        piece=clip(diff,n['on']-a+.008,min(n['off']-a+.008,n['on']-a+.38))
                        pc=n['pitch']%12
                        probes={nm:pitch_evidence(z,pc)for nm,z in [('mid',piece.mean(1)),('side',piece[:,0]-piece[:,1])]}
                        trace=[]
                        for shift in np.arange(0.,max(.001,n['off']-n['on']-.12),.065):
                            sub=clip(diff,n['on']-a+shift,min(n['on']-a+shift+.13,n['off']-a))
                            trace.append(max(pitch_evidence(z,pc)['relative_db']for z in (sub.mean(1),sub[:,0]-sub[:,1])))
                        hints.append(dict(role=who,pc=pc,support_slices_db=trace,edge='first' if i==0 else 'last',line=n['line'],duration_s=round(n['off']-n['on'],4),
                            pair_diff_dbfs=round(db(piece),3),**probes))
                signals[g['id']]=hints
        if t=='r06':
            for f,label in zip(r['files'],('s1','s2','s3')):fs.append(dict(label=label+' 单听',path='../input/audio/'+f))
            sumraw=sum(get_audio(LIB/v['original'],a,b)for v in ledger['audio'] if v['roll']==k)
            shifts=[]
            for i in range(0,d,5):
                lag,ncc=fit_pair(clip(raw,i,i+5),clip(sumraw,i,i+5))
                shifts.append(dict(t=i,samples=lag,ncc=round(ncc,6)))
            ensure(all(abs(v['samples'])<=2 for v in shifts),(k,shifts))
            details.update(stem_delay_checks=shifts)
            for g in targets:
                v=g['values'];s=next(i for i,x in enumerate(r['files'])if x==k+'_'+v['stem']+'.wav')
                signals[g['id']]=dict(assigned_stem_rms=round(db(clip(wave[s],v['start'],v['end'])),3))
        if t=='r05':
            for g in targets:
                lip=g['source_edges'][1]-a;lin=g['source_edges'][0]-a
                signals[g['id']]=dict(in_margin=g['near_vocal_s'][0],out_margin=g['near_vocal_s'][1],
                    last_200ms_db=round(db(clip(inp,lip-.20,lip)),2),first_200ms_db=round(db(clip(inp,lin,lin+.20)),2))
        if t=='r04':
            for g in targets:
                v=g['values'];body=clip(inp,v['start'],v['end'])
                signals[g['id']]=dict(notes=len(g['witness']),mixed_rms_db=round(db(body),3))
        if t=='r01':
            for g in targets:
                h=g['witness']
                signals[g['id']]=dict(memo=h[0]['text'],supporting_note_delta_ms=round(1000*(h[1]['on']-h[0]['t']),3))
        if t=='r03':
            for g in targets:
                v=g['values']
                signals[g['id']]=dict(first_bpm=round(60*v['beats']/(v['down']-v['begin']),3),
                    second_bpm=round(240/(v['next']-v['down']),3),
                    hits_near_first=sum(h['type']=='note'and abs(h['on']-a-v['begin'])<.065 for h in g['witness']))
        if t in ('r02','r03','r06','r07'):
            mini=job|dict(reels=[r])
            rows=[q for q in fixtures(t)['events']if q['roll']==k]
            x=rd.make(base/'input',mini,dict(task=t,events=rows))
            if t in ('r03','r07'):x=.75*inp+.42*x
            fs.append(dict(label={'r02':'工程进退提示','r03':'按工程数拍','r06':'按工单让位','r07':'工程切镜提示'}[t],
                          path='listen/'+listenwav(dest/(k+'_preview.wav'),x)))
        manifest[k]=dict(clips=fs,measurements=details,signals=signals)
    example=fixtures(t)
    folder=priv/'fixture';folder.mkdir(exist_ok=True)
    write(folder/'answer.json',example)
    write(priv/'alternate.json',fixtures(t,1))
    notes=['ENGINEERING_FIXTURE_ONLY','', '程序回归用。由工程事件机械换算，未包含独立听感判断，禁止签为参考答案。','']
    for g in ref['targets']:
        notes.append(f"- {g['id']} · {g['roll']}　{g['source_rule']}　对应工程行 "+'、'.join(str(h['line'])for h in g['witness'][:5])+' 等。')
    (folder/'notes.md').write_text('\n'.join(notes)+'\n','utf8')
    if t in ('r01','r04','r05'):
        x=rd.make(base/'input',job,example)
        listenwav(dest/'assembly.wav',x)
    write(priv/'audition.json',manifest)
    print(t,len(manifest),'review reels',flush=True)
if __name__=='__main__':
    for t in TITLES:
        if len(sys.argv)==1 or t in sys.argv:process(t)

