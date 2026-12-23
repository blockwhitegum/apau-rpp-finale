"""Create portable forms after independent first listens. Do not accept files from a candidate here."""
from pathlib import Path
import json,sys,argparse,html,shutil
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT),str(ROOT/'input')]
import render as rd, evaluate as ev, signoff as sg

def emit(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n','utf8')
def form(path,task,kind,items,explanation,context,has_notes=True,playback=None):
    data=dict(task=task,kind=kind,items=items,explanation=explanation,context=context,has_notes=has_notes,playback=playback)
    source=(ROOT/'private/judge.template.html').read_text('utf8')
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(source.replace('@@PAYLOAD@@',json.dumps(data,ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e')),'utf8')
def mixdown(folder,j,dest):
    import numpy as np,soundfile as sf
    # Same files as a submitted print. For clicks, place the actual cues over the corresponding reels.
    if j['task'] not in ('r03','r07'):return
    p=folder/j['wav']
    with sf.SoundFile(p)as source,sf.SoundFile(dest,'w',samplerate=48000,channels=2,subtype='PCM_16')as target:
        for k,reel in enumerate(j['reels']):
            if k:
                source.seek(48000,1);target.write(np.zeros((48000,2),'float32'))
            track=rd.read_audio(ROOT/'input',reel['files'][0])
            cues=source.read(len(track),always_2d=True,dtype='float32')
            target.write(.76*track+.36*cues)

def delivery_details(root,j,folder,out,report):
    # Preserve submitted files as-is. The reviewer page never displays a score or a proposed key.
    out.mkdir(parents=True,exist_ok=True)
    t=j['task']
    ans=rd.strict(folder/'answer.json')
    evs=rd.check(j,ans)
    dest=out/'submitted.wav'
    if not dest.is_file()or sg.hashfile(dest)!=sg.hashfile(folder/j['wav']):
        shutil.copyfile(folder/j['wav'],dest)
    mixdown(folder,j,out/'actual_with_music.wav')
    seconds={}
    fixed={};k=0
    for r in j['reels']:
        fixed[r['id']]=k
        k+=r['duration']+j['gap_s']
    if t in ('r01','r04'):
        cursor=0
        for e in evs:
            seconds[id(e)]=cursor/48000.
            n=192000 if t=='r01'else rd.ns(e['end'])-rd.ns(e['start'])+19200
            cursor+=n+rd.ns(j['gap_s'])
    ident=rd.one_of(t)or 'roll'
    details={}
    for unit in sg.units(j):
        sub=[x for x in evs if x[ident]==unit]
        times=[];label=''
        if t=='r01':
            q=next(v for v in j['cards']if v['id']==unit)
            label=q['memo']+'　'+q['cue']
        if t=='r05':
            q=next(v for v in j['pictures']if v['id']==unit)
            label='第 '+str(q['frame'])+' 帧起，镜内同步 +'+str(q['sync_frame'])+' 帧。'+q['description']
            times.append(q['frame']/25)
        if t=='r06':
            q=next(v for v in j['hands']if v['id']==unit)
            label=q['roll']+'　'+q['bus']+'　'+q['start']+' '+q['end']
            if not sub:times.append(fixed[q['roll']])
        if t=='r03':label=j['cues'][[w['id']for w in j['reels']].index(unit)]
        if unit in fixed and t not in ('r01','r04','r05'):times.append(fixed[unit])
        for e in sub:
            if t in ('r01','r04'):times.append(seconds[id(e)])
            if t in ('r02','r03','r06','r07'):
                for field in ('start','last','end','begin','down','next','cut1','cut2','cut3','cut4','release','coda','host'):
                    if field in e:times.append(fixed[e['roll']]+max(0,e[field]-.75))
        details[unit]=dict(decisions=sub,times=sorted(set(round(x,4)for x in times)),hint=label)
    return dict(audio=dest.name,paired=t in ('r03','r07'),units=details,
       notes=(folder/'notes.md').read_text('utf-8-sig')if report['has_notes'] else '未交有效文字说明。')

def listening_notes(votes,roll):
    values=[]
    for i,vote in enumerate(votes):
        v=next(q for q in vote['reels']if q['id']==roll)
        values.append(dict(listener=i+1,verdict=v['verdict'],evidence=v['evidence'],
                    events=[x for x in vote['events']if x['roll']==roll]))
    return values


def run(args):
    ev.verify_static(ROOT)
    j=rd.strict(ROOT/'input/job.json')
    votes=[rd.strict(Path(x))for x in args.blind]
    out=args.out
    if args.action=='compare':
        c=sg.first_listens(ROOT,j,votes)
        emit(out/'comparison.json',c)
        issues=[dict(id=e['id'],votes=listening_notes(votes,e['roll']),info=e['roll']+' · '+e.get('issue','首听与分谱存在差异'))for e in c['disputes']]
        form(out/'reference.html',j['task'],'REFERENCE_REVIEW_V2',issues,
          '先保存两份原始首听表。打开评阅包 private/index.html 和本目录 comparison.json，对照原声、工程行号和首听证据。逐条核查分歧，也要复听没有分歧的段落。不能确认时选修订或撤下。',dict(comparison_id=sg.content(c)))
        print(c['status'],len(issues),'项需要复核')
        return
    if j['task']=='r07':raise ValueError('HOLD_DIAGNOSTIC 研究题仅允许 compare，暂停交付签核')
    if not args.reference or not args.submission:raise ValueError('需要 --reference 和 --submission')
    decision=rd.strict(args.reference)
    cf=sg.confirm(ROOT,j,votes,decision)
    if not cf['confirmed']:raise ValueError('参考有待修订或撤项，重新冻结后再评答卷')
    if out.resolve().is_relative_to(args.submission.resolve()):raise ValueError('交付物和评阅方记录请分别保存')
    report=ev.assess(ROOT,args.submission)
    if report['status']!='PENDING_REVIEW' or report.get('engineering_fixture'):raise ValueError('答卷无效或为测试用例，无法签核')
    b=sg.binding(report,cf)
    how='对照原卷和交付 WAV 逐项独立评阅。请写明原卷号、卷内秒数、成品位置和可复查依据。T 为文字，A1 与 A2 为实听。达成给 1，部分达成给 0.5，未达成给 0。听不准时留给仲裁。\n'+'\n'.join(k+'　'+s for k,s in zip(('T','A1','A2'),j['review']))
    if args.action=='prepare':
        out.mkdir(parents=True,exist_ok=True)
        absent='缺说明文件，本次 T 项固定为零。\n' if not report['has_notes'] else ''
        form(out/'review.html',j['task'],'SUBMISSION_REVIEW_V2',[dict(id=v,info='') for v in sg.units(j)],absent+how,dict(binding=b),report['has_notes'],delivery_details(ROOT,j,args.submission,out,report))
        emit(out/'control.json',dict(task=j['task'],binding=b,submission_id=report['submission_id'],reference_id=report['reference_id']))
        print('独立交付评阅表已写入',out)
        return
    if not args.judges:raise ValueError('需要两份交付评阅表 --judges')
    grades=[rd.strict(x)for x in args.judges]
    if any(sg.when(z['created'])<sg.when(decision['created'])for z in grades):raise ValueError('提交评阅时间有误')
    g=sg.compare_grades(j,report,cf,grades)
    bundle=dict(kind='REVIEW_PACKAGE_V2',task=j['task'],reference_id=report['reference_id'],rubric_id=report['rubric_id'],
           submission_id=report['submission_id'],blind=votes,reference=decision,judges=grades)
    if g['disputed']and not args.arbitration:
        form(out/'arbitration.html',j['task'],'ADJUDICATION_V2',[dict(id=u,votes=[next(m for m in x['decisions']if m['id']==u)for x in grades],info='请独立复查两位评阅人的证据并裁决该单元三项')for u in g['disputed']],how,dict(comparison_id=g['comparison_id']),report['has_notes'],delivery_details(ROOT,j,args.submission,out,report))
    if args.arbitration:bundle['arbitration']=rd.strict(args.arbitration)
    valid=sg.resolve(ROOT,j,report,bundle)
    emit(out/'signoff.json',bundle)
    print(valid['status'],'有分歧时先填仲裁表，再以 --arbitration 重跑。')
def cli():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['compare','prepare','collect'])
    p.add_argument('--blind',nargs=2,type=Path,required=True)
    p.add_argument('--reference',type=Path)
    p.add_argument('--submission',type=Path)
    p.add_argument('--judges',nargs=2,type=Path)
    p.add_argument('--arbitration',type=Path)
    p.add_argument('--out',type=Path,required=True)
    try:run(p.parse_args())
    except Exception as z:
        print('EVAL_ERROR',str(z),file=sys.stderr)
        return 2
    return 0
if __name__=='__main__':sys.exit(cli())

