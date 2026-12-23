"""Custodian-only record validation. Human identity and first-listen isolation are procedural."""
from pathlib import Path
import sys, json, hashlib, unicodedata
from datetime import datetime
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here/'input'),str(here)]
import render as rd

def require(test,why):
    if not test:raise ValueError(why)
def identity(v):
    require(type(v)==str and 2<=len(v.strip())<=90,'复核人代号应为 2 至 90 字符')
    return unicodedata.normalize('NFKC',v).strip().casefold()
def content(v):
    return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def hashfile(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def material(root):
    return content({p.relative_to(root/'input').as_posix():hashfile(p)
                    for p in [root/'input/job.json',*sorted((root/'input/audio').glob('*.wav'))]})
def reason(v):
    require(type(v)==str and 4<=len(v.strip())<=8000,'每条依据请填写可定位到声音或文字的说明')
def records_by_id(arr,required):
    require(type(arr)==list and all(type(z)==dict for z in arr),'应为逐条记录的列表')
    z={q['id']:q for q in arr}
    require(len(z)==len(arr)and set(z)==set(required),'存在重复、缺项或意外编号')
    return z
def units(job):
    return [e['id']for e in job.get('cards',job.get('pictures',job.get('hands',job['reels'])))]
def when(s):
    require(type(s)==str,'记录缺时间')
    value=datetime.fromisoformat(s.replace('Z','+00:00'))
    require(value.tzinfo is not None,'签核时间须含时区')
    return value

def first_listens(root,job,records):
    from evaluate import metric
    ref=rd.strict(root/'private/reference.json')
    mid=material(root)
    require(type(records)==list and len(records)==2,'须有两份独立首听记录')
    listeners=set();raw=[]
    for vote in records:
        require(vote.get('kind')=='FIRST_LISTEN_V2' and vote.get('task')==job['task'] and vote.get('material_id')==mid,'首听任务或版本不对应')
        require(vote.get('independent')is True and not vote.get('fixture'),'首听未声明独立')
        who=identity(vote['reviewer']);listeners.add(who)
        when(vote['created'])
        notes=records_by_id(vote['reels'],[z['id']for z in job['reels']])
        decisions=vote['events']
        report=metric(job,ref,dict(task=job['task'],events=decisions))
        puzzled=set()
        for roll,item in notes.items():
            reason(item['evidence'])
            found=any(x['roll']==roll for x in decisions)
            require(item['verdict'] in ('uncertain','events' if found else 'none'),'有无动作与首听清单不一致')
            if item['verdict']=='uncertain':puzzled.add(roll)
        raw.append(dict(reviewer=who,focus=sorted(puzzled),items=report['items'],extra=report['extra'],id=content(vote)))
    require(len(listeners)==2,'首听须由不同人员完成')
    disputes=[]
    targets=[x for x in ref['targets']if not x.get('optional')]
    for g in targets:
        credit=[next(i['credit']for i in z['items']if i['id']==g['id'])for z in raw]
        if min(credit)<.999999 or any(g['roll'] in z['focus']for z in raw):
            disputes.append(dict(id=g['id'],roll=g['roll'],credits=credit))
    for r in job['reels']:
        k=r['id']
        if any(k in z['focus']or any(e['roll']==k for e in z['extra'])for z in raw):
            disputes.append(dict(id='check_'+k,roll=k,issue='另报动作或听者标为待核'))
    return dict(task=job['task'],material_id=mid,reference_id=hashfile(root/'private/reference.json'),
        blind_ids=[v['id']for v in raw],listeners=sorted(listeners),results=raw,disputes=disputes,
        status='ADJUDICATION' if disputes else 'AWAIT_CUSTODIAN')
def confirm(root,job,blind,review):
    cmp=first_listens(root,job,blind)
    if not review:return cmp|dict(reference_status=cmp['status'],confirmed=False)
    verify_record(review,job,'REFERENCE_REVIEW_V2')
    require(review['comparison_id']==content(cmp),'首听记录版本有变化')
    who=identity(review['reviewer'])
    require(who not in cmp['listeners'],'核定人须独立于两位首听人')
    require(when(review['created'])>=max(when(z['created'])for z in blind),'需先首听，后核定')
    req=[q['id']for q in cmp['disputes']]
    checks=records_by_id(review['decisions'],req)
    for i,v in checks.items():
        reason(v['evidence'])
        require(v['outcome'] in ('confirm','revise','exclude'),'未知复核决定')
    reason(review['evidence'])
    require(review['outcome'] in ('confirm','revise','exclude'),'未知参考核定状态')
    ok=all(x['outcome']=='confirm' for x in checks.values())and review['outcome']=='confirm'
    return cmp|dict(confirmed=ok,reference_status='CONFIRMED'if ok else 'REVISION_REQUIRED',
                    custodian=who,confirmation_id=content(review))
def verify_record(v,job,kind):
    require(v.get('kind')==kind and v.get('task')==job['task'] and v.get('independent')is True and not v.get('fixture'),'签核任务、记录类型或独立声明有误')
    identity(v['reviewer']);when(v['created'])
def binding(summary,confirmation):
    return content([summary['submission_id'],summary['reference_id'],confirmation['material_id'],
                    confirmation['blind_ids'],confirmation['confirmation_id'],summary['rubric_id']])
def rating(v,has_notes,unknown=True):
    marks=[v[a]for a in ('T','A1','A2')]
    for a in marks:
        require((a is None and unknown)or(type(a) in (int,float)and a in (0,.5,1)),'各项应为 0、0.5、1 或待仲裁')
    if not has_notes:require(marks[0]==0,'无交付说明，文字项应置零')
    reason(v['evidence'])
    return marks
def compare_grades(job,summary,cf,grades):
    b=binding(summary,cf)
    require(type(grades)==list and len(grades)<=2,'交付评阅人数量有误')
    group=[];names=set()
    for v in grades:
        verify_record(v,job,'SUBMISSION_REVIEW_V2')
        require(v['binding']==b,'答卷、参考材料或评阅版本不对应')
        who=identity(v['reviewer']);names.add(who)
        require(cf['custodian']!=who,'核定人不得同时为交付双评人')
        rows=records_by_id(v['decisions'],units(job))
        group.append({k:rating(row,summary['has_notes']) for k,row in rows.items()})
    require(len(names)==len(group),'两份交付评阅须由不同人员独立完成')
    differing=[];decided={}
    if len(group)==2:
        for k in units(job):
            x,y=group[0][k],group[1][k]
            if None in x+y or any(abs(a-b)>0.5 for a,b in zip(x,y)):differing.append(k)
            else:decided[k]=[(a+b)/2 for a,b in zip(x,y)]
    return dict(names=sorted(names),disputed=differing,decided=decided,comparison_id=content([b,grades]))
def resolve(root,job,summary,data):
    require(data.get('kind')=='REVIEW_PACKAGE_V2' and data.get('task')==job['task'],'签核包版本不符')
    require(data['reference_id']==summary['reference_id'] and data['submission_id']==summary['submission_id'] and data['rubric_id']==summary['rubric_id'],'签核与答卷版本不对应')
    require(not data.get('fixture')and not summary.get('engineering_fixture'),'工程自检不得签为正式成绩')
    cf=confirm(root,job,data['blind'],data.get('reference'))
    pending=dict(reference_status=cf['reference_status'],final_score=None)
    if job['task']=='r07':
        return pending|dict(status='HOLD_DIAGNOSTIC',review_disputes=cf['disputes'],eligible_for_pilot=False)
    if cf['reference_status']=='REVISION_REQUIRED':
        return pending|dict(status='REVISION_REQUIRED',review_disputes=cf['disputes'])
    if not cf['confirmed']:
        return pending|dict(status='ADJUDICATION'if cf['disputes']else 'PENDING_REVIEW',review_disputes=cf['disputes'])
    judges=data.get('judges',[])
    g=compare_grades(job,summary,cf,judges)
    if len(judges)<2:return pending|dict(status='PENDING_REVIEW')
    require(all(when(x['created'])>=when(data['reference']['created'])for x in judges),'先核定参考再评交付')
    settled=g['decided']
    if g['disputed']:
        arb=data.get('arbitration')
        if not arb:return pending|dict(status='ADJUDICATION',review_disputes=g['disputed'])
        verify_record(arb,job,'ADJUDICATION_V2')
        require(arb['comparison_id']==g['comparison_id'] and identity(arb['reviewer'])not in g['names'],'仲裁人或分歧版本无效')
        require(when(arb['created'])>=max(when(z['created'])for z in judges),'仲裁早于交付评阅')
        for k,row in records_by_id(arb['decisions'],g['disputed']).items():
            settled[k]=rating(row,summary['has_notes'],False)
    n=len(settled)
    parts={key:round(w*sum(row[i]for row in settled.values())/n,6)for i,(key,w) in enumerate([('T',8),('A1',6),('A2',6)])}
    total=round(summary['program_points']+sum(parts.values()),5)
    status='REWORK' if summary['needs_rework']or any(min(x[1:])==0 for x in settled.values())else 'SCORED'
    return dict(status=status,reference_status='CONFIRMED',human_points=parts,ratings=settled,final_score=total,
        needs_rework=status=='REWORK',pending_range=[total,total],review_id=content(data))

