"""Private R03 transfer diagnostic, out of the distributed set.
Use the frozen controls with new recordings. No authored delivery or hearing claim.
"""
from source import *
import sys, tempfile, shutil, subprocess, argparse
import verify_sources as second
from plans import wit
from build import sample
from reel_probes import signals, cue_features, rules, auc
import evaluate as E, render as rd
import diagnostics
out=ROOT/'review/transfer'
work=ROOT/'tmp/transfer'
CACHE=work/'pcm'
current=ROOT/'review/reel_tests/r03_separated.json'
def key(s):return int.from_bytes(hashlib.sha256(('apau-r03-check-v1/'+s).encode()).digest()[:8],'big')
def scripts():
    return {k:sha(ROOT/k) for k in ['shared/render.py','shared/evaluate.py','tools/controls_public.py',
        'tools/strong.py','tools/more.py','tools/phrase_controls.py','tools/separate.py','tools/reel_probes.py','tools/transfer.py']}
def guide(notes,t):
    # Same inventory rule for a marked four-beat section and the incoming downbeat of a change.
    near=[n for n in notes if t-.45<=n.t<t+.75]
    roles=[]
    for rx,title in [('VOCAL|MELODY|CHOIR','唱线'),('GUITAR|[AE]\\.G|[AE]G |D\\.G','吉他'),
        ('PIANO|A.PNO','钢琴'),('STRING|VIOLIN|CELLO','弦乐'),('DRUM|HHAT|KICK|SNARE|CYMBAL','鼓组'),('BASS','低音')]:
        if any(re.search(rx,n.track,re.I)for n in near):roles.append(title)
    return '留意' + ('、'.join(roles[:3])if roles else '乐队')+'在相邻乐句中的起音。结合交接前后的重音核对小节。'
def find_pair(p):
    low=max(p.full.soffs,0.);high=min(p.length,p.full.soffs+p.full.length)
    def valid(a):return low+.02<=a and a+20<=high-.02 and p.bar_info(a)[0]['num']==p.bar_info(a)[0]['den']==4
    def nonfour(a):return [m for m in p.sigs if m['sec']-p.offset>=a and m['sec']-p.offset<a+20 and (m['num'],m['den'])!=(4,4)]
    for i,(z,b) in enumerate(zip(p.sigs,p.sigs[1:])):
        if i==0 or z['num'] not in [2,3,5,6] or z['den']!=4 or (b['num'],b['den'])!=(4,4):continue
        if (p.sigs[i-1]['num'],p.sigs[i-1]['den'])!=(4,4) or abs(b['qn']-z['qn']-z['num'])>.001:continue
        down=b['sec']-p.offset
        a=round(down-(7.5+key(p.code+'/pos')%501/100),2)
        if not valid(a)or nonfour(a)!=[z]:continue
        pts=[round(p.at(z['qn']+j)-a,7)for j in range(z['num']+5)]
        if not (pts[0]>=3.5 and pts[-1]<17.5 and all(.24<=y-x<=1.4 for x,y in zip(pts,pts[1:]))):continue
        for m in sorted(p.marks,key=lambda m:(abs(m['t']-down),m['line'])):
            loc=m['t'];na=round(loc-(7.5+key(p.code+'/neg')%501/100),2)
            if abs(a-na)<20.1 or not valid(na)or nonfour(na):continue
            if abs(p.bar_info(loc)[1]-m['qn'])>.02:continue
            if not any(abs(n.t-loc)<.2 for n in p.notes):continue
            good=dict(start=a,cue=guide(p.notes,down),values=dict(begin=pts[0],beats=z['num'],down=pts[z['num']],next=pts[-1]),
                      pulse_times=pts,witness=[dict(type='tempo',**pt)for pt in (z,b)])
            no=dict(start=na,cue=guide(p.notes,loc),continuous_meter=dict(type='tempo',**p.bar_info(na)[0]),
                    changes=[dict(type='tempo',**v)for v in p.pts if na<v['sec']-p.offset<na+20],
                    sections=[m],attacks=[wit(n)for n in p.notes if abs(n.t-loc)<.2][:4])
            return good,no
def select():
    candidates=read(ROOT/'review/opportunities.json')['signals']['return_to_four']['unassigned']
    exp=read(ROOT/'review/exposure.json')
    earlier=read(ROOT.parent/'apau_music_post_pack/audit/dedup_and_leakage_report.json')['dedup']
    old={m['media_sha256']for z in exp['tasks'].values()for m in z['projects'].values()}|set(earlier['mp3_hashes'].values())
    chosen=[];excluded={}
    for code in sorted(candidates):
        inf=entry(code)
        if set(inf['mp3_all_sha256'])&old:excluded[code]='known_project';continue
        p=Project(code)
        ensure(not p.warnings and sha(p.audio)not in old,code)
        pair=find_pair(p)
        if pair:
            for idx,obj in enumerate(pair):chosen.append(dict(code=code,sort=key(code+'/'+str(idx)),**obj))
        else:excluded[code]='no_pair_at_fixed_offsets'
    chosen.sort(key=lambda z:z['sort'])
    ensure(len(chosen)>=12,'insufficient material')
    return chosen,excluded
def unchanged():
    fixed=read(out/'plan.json')
    ensure(fixed['scripts']==scripts()and fixed['current_champion_hash']==sha(current),'frozen code changed')
    return fixed
def prepare():
    choices,skip=select()
    order=[int(k)for k in range(1,len(choices)+1)]
    original=read(ROOT/'tasks/r03/input/job.json')
    j=original|dict(reels=[],limit=len(order),cues=[])
    ledger=dict(audio=[],projects={});ref=dict(task='r03',targets=[],context={})
    src=work/'tasks/r03/input'
    src.mkdir(parents=True,exist_ok=True)
    table=[];checked=[];which={}
    for n,item in zip(order,choices):
        p=project(item['code'])
        r='a%02d'%n;a=item['start'];files=[]
        sample(p,a,20,files,r,'mix',src,ledger['audio'],'r03')
        ledger['projects'][r]=dict(start_s=a,duration_s=20,**p.src_info())
        j['reels'].append(dict(id=r,duration=20,files=files));j['cues'].append(item['cue'])
        if 'values'in item:
            ref['targets'].append(dict(id=r,roll=r,**{k:item[k]for k in ['values','pulse_times','witness']}))
        else:ref['context'][r]={k:item[k]for k in ('continuous_meter','changes','sections','attacks')}
        which[r]=p.code
        table.append(dict(roll=r,work=p.code,start=a,seconds=20,source_sha256=sha(p.audio),wave_sha256=sha(src/'audio'/files[0]),
                    project=p.p.relative_to(LIB).as_posix(),project_sha256=sha(p.p),event='values'in item,cue=item['cue']))
    ensure(len(list((src/'audio').glob('*.wav')))==len(table),'old files in transfer workspace')
    write(src/'job.json',j)
    for r,z in ledger['projects'].items():
        checked.append(second.verify_reel('r03',j,ref,r,z,ledger))
    answer=dict(task='r03',events=[dict(roll=g['id'],**g['values'])for g in ref['targets']])
    ensure(E.metric(j,ref,answer)['program_gross_norm']==100.,'timing cannot be rendered')
    top=read(current)
    plan=dict(phase='FROZEN_BEFORE_SCRIPT_SCORES',scope='Extra recordings only. No audition or formal benchmark. Same procedure, automatic timbre prompts.',
        selection='All previously unused indexed works with a return to 4/4. Remove any candidate, research or earlier PE recording. First qualifying 2/3/5/6 to four transition. One separate 4/4 marker same recording. Fixed offsets determined by work code. No selection by DSP scores.',
        unit_seconds=20,scripts=scripts(),current_champion_hash=sha(current),primary=[top['best_name'],top['best_rule']],
        primary_control_unfiltered=top['best_name'],scales=['previous','current'],n=len(choices),works=len(choices)//2,
        excluded=skip,material=table,candidate_zip=sha(ROOT/'dist/input/r03.zip'),job_hash=sha(src/'job.json'))
    assets={'plan.json':plan,'job.json':j,'reference.json':ref,'recomputed.json':checked}
    for f,w in assets.items():
        if (out/f).exists():ensure(read(out/f)==w,('plan drift',f))
        else:write(out/f,w)
    print('transfer',len(table),'reels from',len(choices)//2,'projects',collections.Counter(x['values']['beats']for x in ref['targets']),flush=True)
def infer():
    plan=unchanged()
    checkpoint=Path('hub/torchaudio/models/hdemucs_high_trained.pt')
    src=ROOT/'tmp/separation'/checkpoint
    ensure(sha(src)=='a004b2790d73ffeaa535db458a1a79b539dfdbafbccc31f275d07e632ebd7816','checkpoint')
    if not (CACHE/checkpoint).is_file():
        (CACHE/checkpoint).parent.mkdir(exist_ok=True,parents=True)
        os.link(src,CACHE/checkpoint)
    subprocess.run([sys.executable,'-B',str(ROOT/'tools/separate.py'),str(work/'tasks'),str(CACHE),'r03'],check=True,
            env=dict(os.environ,APAU_WORKERS='3',OPENBLAS_NUM_THREADS='1'))
    ensure(len(list(CACHE.glob('*.npz')))==plan['n'],'cache')
def scores(j,ref,a):
    u=E.metric(j,ref,a)
    w=0
    for v in u['items']:
        d=v['detail']
        w+=.2*d.get('begin',0)+.35*d.get('down',0)+.2*d.get('next',0)+.25*d.get('pulses',0)
    return dict(current=u['program_gross_norm'],previous=round(200*w/(len(a['events'])+len(ref['targets'])),5))
def run(mode):
    plan=unchanged();source=work/'tasks/r03/input'
    ensure(sha(source/'job.json')==plan['job_hash'],'job')
    with tempfile.TemporaryDirectory(dir=ROOT/'tmp')as temp:
        tmp=Path(temp);src=tmp/'input';shutil.copytree(source,src)
        for name in ['controls_public.py','strong.py','more.py','phrase_controls.py']:
            shutil.copyfile(ROOT/'tools'/name,tmp/name)
        opts=[]
        if mode=='separated':
            (tmp/'pcm').mkdir()
            for w in plan['material']:
                fname='r03_'+w['roll']+'_'+w['wave_sha256'][:12]+'.npz'
                shutil.copyfile(CACHE/fname,tmp/'pcm'/fname)
            opts=['--cache','pcm']
        j=read(src/'job.json')
        table={}
        for k,r in enumerate(j['reels']):
            f=src/'audio'/r['files'][0]
            ensure(sha(f)==plan['material'][k]['wave_sha256'],'wave')
            table[r['id']]=signals(sf.read(f,always_2d=True)[0])|cue_features(j['cues'][k])
        filters=dict(rules(table))
        diagnostics.run(['controls_public.py','input','generated.json',*opts],tmp)
        generated=read(tmp/'generated.json')
    ref=read(out/'reference.json')
    keep={name:a for name,a in generated.items()if name not in ('paper','empty')and not name.startswith('paper_')}
    fixed,selection=plan['primary']
    def reduced(a,mask):return dict(task='r03',events=[e for e in a['events']if e['roll']in mask])
    fixedlist=reduced(keep[fixed],filters[selection])
    result=dict(mode=mode,source_plan=sha(out/'plan.json'),independent=False,formal_score=None,controls=len(keep),filters=len(filters),
        transfer_method=plan['primary'],fixed_filtered=scores(j,ref,fixedlist),fixed_unfiltered=scores(j,ref,keep[fixed]),
        fixed_events=fixedlist,whole_features=auc(table,{v['roll']for v in ref['targets']}))
    records=[];best={};answers={}
    for name,a in keep.items():
        memo={};per=[]
        for label,mask in [('all',[w['id']for w in j['reels']]),*filters.items()]:
            act=reduced(a,mask)
            fk=tuple(v['roll']for v in act['events'])
            if fk not in memo:memo[fk]=scores(j,ref,act)
            sc=memo[fk]
            for field in sc:
                strategy=('ordinary_' if label=='all'else 'filtered_')+field
                if strategy not in best or best[strategy]['score']<sc[field]:
                    best[strategy]=dict(score=sc[field],method=name,rule=label)
                    answers[strategy]=act
            per.append(dict(method=name,filter=label,**sc))
        records+=per
    csvfile(out/(mode+'.csv'),records)
    result.update(rows=len(records),exceed_current=sum(z['current']>30 for z in records),best=best,high_lists=answers)
    for name,a in [('fixed',fixedlist),*answers.items()]:
        m=rd.make(source,j,a)
        with tempfile.TemporaryDirectory()as td:
            path=Path(td)/'click.wav';sf.write(path,m,FS,subtype='PCM_24')
            q=E.compare_output(source.parent,j,a,path)
            result.setdefault('playback',{})[name]=dict(sha256=sha(path),**q)
    write(out/(mode+'.json'),result)
    print(mode,result['fixed_filtered'],result['fixed_unfiltered'],best,result['exceed_current'],flush=True)
if __name__=='__main__':
    for command in sys.argv[1:]or['prepare','infer','raw','separated']:
        if command=='prepare':prepare()
        elif command=='infer':infer()
        elif command in ['raw','separated']:run(command)
        else:raise RuntimeError(command)
