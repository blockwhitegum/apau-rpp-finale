"""State-machine tests only. All synthetic records are created in a temporary directory.
No identity, vote, rating, signed package or final score is exported.
"""
from pathlib import Path
import argparse,copy,json,tempfile,sys,shutil,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run import call,put,load
def exercise(base,command=True):
    base=base.resolve();sys.path[:0]=[str(base/'input'),str(base)]
    for m in ['render','evaluate','signoff','listening']:sys.modules.pop(m,None)
    import evaluate as E,render as rd,signoff as sg
    j=load(base/'input/job.json');t=j['task']
    memo='SOFTWARE TEST ONLY · 无真人、无听感判断。'
    passed=[]
    def ok(label,good):
        if not good:raise AssertionError((t,label))
        passed.append(label)
    def refuse(label,fn):
        try:fn()
        except (ValueError,RuntimeError,KeyError,TypeError):passed.append(label);return
        raise AssertionError(('expected refusal',t,label))
    def mark(kind,role,**kw):
        return dict(task=t,kind=kind,reviewer='SELFTEST-'+role,independent=True,
            created='2000-01-01T00:00:00+00:00',**kw)
    mat=sg.material(base)
    first=[mark('FIRST_LISTEN_V2',role,material_id=mat,events=[],
        reels=[dict(id=u['id'],evidence=memo,verdict='uncertain'if role=='B'else 'none')for u in j['reels']])for role in ('A','B')]
    compare=lambda pair:sg.first_listens(base,j,pair)
    for key,value in [('independent',False),('reviewer',' selftest-a '),('task','no'),('material_id','no'),('reels',[]),('fixture',True),('created','2001-02-03')]:
        refuse('invalid_first_'+key,lambda:compare([first[0],first[1]|{key:value}]))
    refuse('one_first_only',lambda:compare(first[:1]))
    v=copy.deepcopy(first);v[0]['reels'][0]['verdict']='events'
    refuse('inconsistent_notes',lambda:compare(v))
    c=compare(first)
    ok('uncertain_goes_to_review',c['status']=='ADJUDICATION'and len(c['disputes'])>=len(j['reels']))
    cf=mark('REFERENCE_REVIEW_V2','C',comparison_id=sg.content(c),outcome='confirm',evidence=memo,
            decisions=[dict(id=q['id'],evidence=memo,outcome='confirm')for q in c['disputes']])
    for key,value in [('reviewer','SELFTEST-A'),('comparison_id','no'),('decisions',[]),('evidence',''),('created','1998-01-01T00:00:00Z')]:
        refuse('invalid_confirm_'+key,lambda:sg.confirm(base,j,first,cf|{key:value}))
    pending=sg.confirm(base,j,first,None)
    ok('no_automatic_confirmation',not pending['confirmed'])
    confirm=sg.confirm(base,j,first,cf)
    ok('confirmation_route',confirm['confirmed'])
    bundle0=dict(kind='REVIEW_PACKAGE_V2',task=t,blind=first,reference=cf)
    with tempfile.TemporaryDirectory()as q:
        tmp=Path(q)
        submit=tmp/'submission';submit.mkdir()
        # Empty decisions cannot be mistaken for an official answer.
        put(submit/'answer.json',dict(task=t,events=[]));(submit/'notes.md').write_text(memo,'utf8')
        call([base/'input/render.py',submit],tmp)
        summary=E.assess(base,submit)
        ok('unsigned',summary['status']=='PENDING_REVIEW'and summary['final_score']is None)
        for key in ('reference_id','rubric_id','submission_id'):bundle0[key]=summary[key]
        resolve=lambda data:sg.resolve(base,j,summary,data)
        for z in ['reference_id','rubric_id','submission_id']:
            refuse('wrong_'+z,lambda:resolve(bundle0|{z:'no'}))
        refuse('fixture_summary',lambda:sg.resolve(base,j,summary|dict(engineering_fixture=True),bundle0))
        refuse('fixture_package',lambda:resolve(bundle0|dict(fixture=True)))
        bind=sg.binding(summary,confirm)
        units=sg.units(j)
        rate=[mark('SUBMISSION_REVIEW_V2',role,binding=bind,decisions=[dict(id=z,T=0,A1=.5,A2=0,evidence=memo)for z in units])for role in ('D','E')]
        bundle=bundle0|dict(judges=rate)
        if t=='r07':
            ok('cannot_release',resolve(bundle)['status']=='HOLD_DIAGNOSTIC'and resolve(bundle)['final_score']is None)
        else:
            for outcome in ('exclude','revise'):
                b=copy.deepcopy(bundle);b['reference']['decisions'][0]['outcome']=outcome
                ok('blocked_'+outcome,resolve(b)['status']=='REVISION_REQUIRED'and resolve(b)['final_score']is None)
            ok('no_confirmation_no_score',resolve(bundle|dict(reference=None))['final_score']is None)
            for which in [0,1]:ok('pending_'+str(which),resolve(bundle|dict(judges=rate[:which]))['final_score']is None)
            for field,value in [('reviewer','SELFTEST-D'),('reviewer','SELFTEST-C'),('binding','no'),('created','1998-01-01T00:00:00Z'),('fixture',True),('independent',False),('decisions',[])]:
                refuse('invalid_grade_'+field+str(value)[:12],lambda:resolve(bundle|dict(judges=[rate[0],rate[1]|{field:value}])))
            mk=copy.deepcopy(rate);mk[1]['decisions'][0]['T']=.8
            refuse('invalid_mark',lambda:resolve(bundle|dict(judges=mk)))
            refuse('missing_text_credit',lambda:sg.rating(dict(T=.5,A1=1,A2=1,evidence=memo),False))
            rat=copy.deepcopy(rate);rat[1]['decisions'][0]['A2']=.5
            ok('small_diff_averaged',resolve(bundle|dict(judges=rat))['ratings'][units[0]][2]==.25)
            ok('repair_status_keeps_arithmetic',resolve(bundle)['status']=='REWORK'and resolve(bundle)['final_score']==3.)
            rate[1]['decisions'][0]['A2']=1;rate[1]['decisions'][1]['A1']=None
            g=sg.compare_grades(j,summary,confirm,rate)
            ok('unknown_or_large_diff',g['disputed']==units[:2])
            ok('blocked_dispute',resolve(bundle)['status']=='ADJUDICATION'and resolve(bundle)['final_score']is None)
            arb=mark('ADJUDICATION_V2','F',comparison_id=g['comparison_id'],decisions=[dict(id=u,T=0,A1=.5,A2=0,evidence=memo)for u in g['disputed']])
            for field,value in [('comparison_id','no'),('reviewer','SELFTEST-E'),('decisions',[]),('created','1999-01-01T00:00:00Z')]:
                refuse('bad_arbitration_'+field,lambda:resolve(bundle|dict(arbitration=arb|{field:value})))
            ok('arbitrated',resolve(bundle|dict(arbitration=arb))['status']=='REWORK')
            refuse('arb_unknown',lambda:sg.rating(dict(A1=None,A2=0,T=0,evidence=memo),True,False))
            # Check the positive status path on an in-memory arithmetic case only.
            clean=copy.deepcopy(bundle|dict(arbitration=arb))
            for z in clean['judges']:
                for e in z['decisions']:e.update(A1=.5,A2=.5)
            clean.pop('arbitration')
            ok('complete_route',sg.resolve(base,j,summary|dict(needs_rework=False),clean)['status']=='SCORED')

        if command:
            out=tmp/'custodian'
            for n,a in enumerate(first):put(tmp/('first'+str(n)+'.json'),a)
            put(tmp/'ref.json',cf)
            argv=[base/'listening.py','compare','--blind','first0.json','first1.json','--out',out]
            call(argv,tmp)
            ok('cli_compare',load(out/'comparison.json')==c and 'REFERENCE_REVIEW_V2'in (out/'reference.html').read_text('utf8'))
            argv[1]='prepare';argv+=['--reference','ref.json','--submission',submit]
            if t=='r07':
                call(argv,tmp,2);ok('cli_hold',not (out/'review.html').exists())
            else:
                put(tmp/'ref.json',cf|dict(outcome='revise'))
                call(argv,tmp,2);ok('cli_revise_no_sheet',not (out/'review.html').exists())
                put(tmp/'ref.json',cf)
                call(argv,tmp)
                ok('cli_sheet',load(out/'control.json')['binding']==bind and 'SUBMISSION_REVIEW_V2'in (out/'review.html').read_text('utf8'))
                if t=='r03':ok('click_review_mix',(out/'actual_with_music.wav').stat().st_size>100000)
                for n,a in enumerate(rate):put(tmp/('judge'+str(n)+'.json'),a)
                argv[1]='collect';argv+=['--judges','judge0.json','judge1.json']
                call(argv,tmp)
                def report(code=0):
                    return json.loads(call([base/'evaluate.py',submit,'--signoff',out/'signoff.json'],tmp,code))
                sign=report()
                ok('cli_disputed',sign['status']=='ADJUDICATION'and sign['final_score']is None and (out/'arbitration.html').is_file())
                put(tmp/'arb.json',arb)
                call(argv+['--arbitration','arb.json'],tmp)
                ok('cli_third_vote',report()['status']=='REWORK')
                (submit/'notes.md').write_text(memo+' changed','utf8')
                earlier=report(2)
                ok('cli_stale_result',earlier['status']=='EVAL_ERROR'and earlier['final_score']is None)
                shutil.copyfile(base/'private/fixture/notes.md',submit/'notes.md')
                argv[1]='prepare'
                call(argv,tmp,2);ok('cli_fixture_refused',True)
                bad=tmp/'bad'
                bad.mkdir();shutil.copyfile(base/'evaluate.py',bad/'evaluate.py')
                (bad/'input').mkdir();shutil.copyfile(base/'input/render.py',bad/'input/render.py')
                error=json.loads(call([bad/'evaluate.py',submit],tmp,2))
                ok('cli_missing_assets',error['status']=='EVAL_ERROR'and error['final_score']is None)
    print(t,len(passed),'workflow tests PASS',flush=True)
    return dict(test_only=True,human_reviews=0,final_score=None,checks=passed)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('path',nargs='?',type=Path);a=p.parse_args()
    if a.path:exercise(a.path)
    else:
        root=Path(__file__).resolve().parents[1]
        data={w.name:exercise(w,True)for w in sorted((root/'tasks').glob('r??'))}
        put(root/'review/workflow.json',dict(status='TESTS_ONLY',tasks=data,count=sum(len(row['checks'])for row in data.values()),retained_human_signoffs=0))

