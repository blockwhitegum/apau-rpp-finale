"""Additional acoustic review queue made from recorded material before any human evaluation.
No grades, no fixture input, and no automatic relabeling.
"""
from source import *
from probes import pitch_evidence
def event_review():
    base=ROOT/'tasks'/'r02';d=base/'private'
    ref=read(d/'reference.json');ledger=read(d/'ledger.json')
    phrases=[];rows=[]
    for key,data in ledger['projects'].items():
        events=[x for x in ref['targets']if x['roll']==key]
        if not events:continue
        a=data['start_s'];b=a+data['duration_s']
        raw=get_audio(LIB/data['media'],a,b)
        ctx=ref['context'][key]['calibration']
        y=get_audio(LIB/ctx['file'],a-1,b+.25)
        off=FS-ctx['delay_samples']
        z=raw-y[off:off+len(raw)]*ctx['projection_gain']
        for g in events:
            record=[]
            main=g['witness'][:g['count']];other=g['witness'][g['count']:]
            for i,m in enumerate(main):
                partner=[n for n in other if abs(n['on']-m['on'])<=.0600001 and n['pitch']%12!=m['pitch']%12]
                ensure(partner,(g['id'],i))
                for n in partner:
                    l=n['on']-a;r=n['off']-a
                    def measured(signal_in):
                        # A short, central slice shared by the two simultaneous voices.
                        t1=max(l,m['on']-a)
                        t2=min(r,m['off']-a)
                        ti=t1+.5*max(0.,t2-t1-.16)
                        seg=clip(signal_in,ti,min(t2,ti+.16))
                        ensure(len(seg)>=1240,(g['id'],i,'short overlap'))
                        features=[]
                        for sig in (seg.mean(axis=1),seg[:,0]-seg[:,1]):
                            features.append(pitch_evidence(sig,n['pitch']%12))
                        return min(e['rank']for e in features),max(e['relative_db']for e in features)
                    a1,a2=measured(raw);b1,b2=measured(z)
                    item=dict(roll=key,event=g['id'],optional=g['optional'],hit=i+1,part='first'if not i else 'last' if i==len(main)-1 else 'middle',
                              time_s=round(l,6),length_s=round(r-l,6),main_class=m['pitch']%12,other_class=n['pitch']%12,
                              lead_line=m['line'],other_line=n['line'],mix_rank=a1,mix_db=a2,residual_rank=b1,residual_db=b2)
                    record.append(item);rows.append(item)
            worst=min(record,key=lambda x:x['residual_db'])
            phrases.append(dict(roll=key,event=g['id'],optional=g['optional'],hits=len(main),other_notes=len(record),
                        median_mix_db=round(float(np.median([x['mix_db']for x in record])),3),
                        median_residual_db=round(float(np.median([x['residual_db']for x in record])),3),
                        least_relative_support_s=worst['time_s'],least_relative_support_db=worst['residual_db'],
                        least_relative_support_hit=worst['hit'],least_relative_support_line=worst['other_line']))
    csvfile(ROOT/'review/harmony_hits.csv',rows)
    csvfile(ROOT/'review/harmony_phrases.csv',phrases)
    return dict(hits=len(rows),groups=len(phrases),mandatory_hits=sum(not r['optional']for r in rows),
                shortest_s=min(h['length_s']for h in rows),phrases=phrases)
def stem_review():
    base=ROOT/'tasks/r06';d=base/'private'
    ref=read(d/'reference.json')
    job=read(base/'input/job.json');ledger=read(d/'ledger.json')
    checks=[z for v in read(d/'audition.json').values()for z in v['measurements']['stem_delay_checks']]
    rows=[]
    for k in job['reels']:
        key=k['id']
        sources={file[-6:-4]:sf.read(base/'input/audio'/file,always_2d=True)[0]for file in k['files']}
        orig=sum(sources.values())/3.
        for g in ref['targets']:
            if g['roll']!=key:continue
            v=g['values']
            lo,hi=[math.floor(v[x]*FS+.5)for x in ('start','end')]
            mix=orig[lo:hi];stem=sources[v['stem']][lo:hi]
            kb=next(q for q in job['hands']if q['id']==g['id'])
            role=next(h['role'] for h in ledger['audio'] if h['output']==key+'_'+v['stem']+'.wav')
            ensure({'钢琴':'piano','吉他':'guitar'}[kb['bus']]==role,(g['id'],kb['bus'],role))
            row=dict(id=g['id'],roll=key,role=role,stem=v['stem'],start=v['start'],end=v['end'],orig_mix_rms_dbfs=round(db(mix),4),
                     assigned_rms_dbfs=round(db(stem),4),assigned_part_relative_db=round(db(stem/3)-db(mix),4))
            for level in (6,9,12):
                # Compute change in the original three-way mix, including two inner 60 ms ramps.
                ramp=np.minimum(1.,np.minimum(np.arange(len(stem)),np.arange(len(stem))[::-1])/(2880-1))
                delta=(10**(-level/20)-1)*ramp[:,None]*stem/3
                row['mix_change_db_'+str(level)]=round(db(mix+delta)-db(mix),4)
                row['difference_to_mix_db_'+str(level)]=round(db(delta)-db(mix),4)
            rows.append(row)
    csvfile(ROOT/'review/stem_actions.csv',rows)
    return dict(count=len(rows),alignment_windows=len(checks),max_sample_shift=max(abs(q['samples'])for q in checks),
            correlation_range=[min(q['ncc']for q in checks),max(q['ncc']for q in checks)],
            smallest_changes_9db=sorted(rows,key=lambda q:abs(q['mix_change_db_9']))[:6])
def rhythm_review():
    base=ROOT/'tasks/r04'
    groups=[g for g in read(base/'private/reference.json')['targets']if g['roll']=='a02']
    x=sf.read(base/'input/audio/a02.wav',always_2d=True)[0]
    result=[]
    for i,j in [(0,2),(1,3)]:
        def notes(i):
            g=groups[i];w=g['witness']
            return sorted((q['tick']-w[0]['tick'],q['pitch'],q['vel'])for q in w)
        def portion(i):
            v=groups[i]['values'];return clip(x,v['start'],v['end'])
        def corr(x,y):
            a=x-x.mean(axis=0);b=y-y.mean(axis=0)
            return float((a*b).sum()/np.linalg.norm(a)/np.linalg.norm(b))
        left=portion(i);right=portion(j)
        ensure(notes(i)==notes(j)and left.shape==right.shape,'pattern check')
        hi=signal.butter(6,[4500,14000],fs=FS,btype='bandpass',output='sos')
        band=lambda s:signal.sosfilt(hi,s,axis=0)
        result.append(dict(first=groups[i]['id'],second=groups[j]['id'],notes=len(notes(i)),same_relative_onset_pitch_velocity=True,
                full_mix_correlation=corr(left,right),band_4500_14000_correlation=corr(band(left),band(right))))
    return result
if __name__=='__main__':
    status=dict(human=False,scoring=False,method='SIGNAL_DIAGNOSTICS_ONLY',r02=event_review(),r06=stem_review(),r04=rhythm_review())
    write(ROOT/'review/listen_checks.json',status)
    print(status['r02']['hits'],status['r06']['alignment_windows'],status['r04'])
