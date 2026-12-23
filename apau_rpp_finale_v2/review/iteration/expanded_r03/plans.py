"""Public commissions, crop coordinates and deterministic source queries. No submission keys."""
from source import *

TITLES = {
 'r01':'把六张审听批注放回原带', 'r02':'和声歌手的换线返送',
 'r03':'多一拍，少一拍', 'r04':'去杂音之前，先保护搓碟',
 'r05':'四十秒锁画串剪', 'r06':'三路伴奏的现场交接', 'r07':'主持开麦前的最后几声'}
ORIGINS={'r01':'新增的真实工单，关联 PE06','r02':'PE03、PE04，PE05 的切换工单','r03':'PE06、PE08','r04':'PE09、PE05 的真实搓碟声部','r05':'PE02、PE10','r06':'PE01','r07':'PE07'}
# These are input crops, never scores. Within a task each audio source sample occurs at most once.
# The same rule is checked across tasks.
CROPS={
 'r01':[('371674',151.82,21),('CQ640389:bak',114.64,21),('CP640241',16.36,26),
        ('371674',30.48,21),('CQ637955',60.76,21)],
 'r02':[('379596',60.27,22),('368909',28.42,40),('380754',33.26,36),
        ('366868',51.14,48),('377199',47.56,23),('366868',100.52,23),
        ('379596',120.72,30),('372904',6.52,20)],
 'r03':[('CQ639670',32.28,18),('CQ637955',.12,18),('CQ645806',65.68,20),
        ('367890',176.22,22),('CQ643572',71.14,20),('CP663622',81.76,18),
        ('CQ646837',147.16,20),('CQ643177',111.42,18),('367890',154.18,22),
        ('CQ645806',44.54,20),('CP646592',99.48,20),('CQ637955',35.64,20),
        ('367927',207.64,20),('CQ646837',206.34,22),('CQ643572',91.78,20),
        ('CQ643177',196.23,22)],
 'r04':[('348535',20.42,18),('373937',85.37,17),('CP662597',120.95,18),
        ('372904',30.74,18),('377199',71.62,18),('379596',36.45,18)],
 'r05':[('371157',109.62,22),('366868',274.40,22),('371157',36.34,22),
        ('371627',1.16,22),('371157',173.94,22),('366868',18.24,22)],
 'r06':[('CL539058',9.40,30),('CL539058',68.38,30),('CL539058',177.10,30),
        ('CL539058',209.22,30),('CL539058',274.94,30),('CL539058',101.56,30)],
 'r07':[('CP637205',155.72,39),('CQ648392',259.80,39),('367927',241.54,39),('CQ637955',147.36,33)]
}
# Whole-file offsets for listeners are defined by the natural order here. Files contain no pre-roll silence.
STEMS={'a01':{'s1':'other','s2':'guitar','s3':'piano'},'a02':{'s1':'piano','s2':'other','s3':'guitar'},'a03':{'s1':'guitar','s2':'piano','s3':'other'},
       'a04':{'s1':'piano','s2':'guitar','s3':'other'},'a05':{'s1':'guitar','s2':'other','s3':'piano'},'a06':{'s1':'other','s2':'piano','s3':'guitar'}}
CARDS={
 'k1':('CQ637955','双音','吉他独奏里快速重复的八度，转成两条间距更近的并行音。落在音程收紧处。'),
 'k2':('371674','遗漏低音','合唱或主旋律仍在时，一层低沉的合成弦乐重新托住段首。找低层进入，不找乐曲里最响的底鼓。'),
 'k3':('CP640241','渐强','原先反复的笛状短句让开，新的合成主音和长铺底在同一拍进入。从它们开始的地方标。'),
 'k4':('CQ640389:bak','conga','管乐穿插的段落里，找第一串高低交替、带皮面感的手鼓。留意它和原有拍手声的区别。'),
 'k5':('CP640241','底鼓有分层，这里有更加硬的底鼓','笛状音型仍在重复。标低鼓多出硬起音的第一下。'),
 'k6':('371674','这把吉他高音有明显的保持音','找整段密集失真节奏吉他加入的段首。批注说的是这段内部的上声部，落点要回到整段入口。')}
# Ordered by shot. Length and sync offset are integer picture frames at 25 fps.
PICTURE=[
 ('m1',150,20,'器乐开场。左右铺开的短促铜管与弹弦纹理已经建立，第一串深沉的成组大鼓加入时踩点。'),
 ('m2',112,3,'留出换景空隙。说唱停顿处，突然冒出的高弦乐八度长线第一次起弓。后面才接下一句人声。'),
 ('m3',180,6,'明亮间奏过去，钢鼓般有弹性的颗粒音型与主唱同时回到主歌。锁在人声首音。'),
 ('m4',180,7,'连续人声之后短暂留空，句头有一串激光般的快速音效。对准音效第一下，不要对到下一段。'),
 ('m5',160,20,'编配抽走，尾声有两次隔开、同型的短促人声回应。第一组的第一个字对点，第二组也要留完整。'),
 ('m6',218,14,'无人声尾奏。最后一轮镲滚奏结束时，钢琴弹出明显跳高的亮音，随后回到中声区做小尾巴。锁高音，保留自然落完。')]
HAND={
 'h1':('a01','上行加线','吉他','上行主题再来，多出一条并行高线的首音。','高线第一次拉长之后，下行的第一下。'),
 'h2':('a01','键盘接过','钢琴','紧接上一个交接的下行第一下。','成组双线结束、配器明显收轻的第一拍。'),
 'h3':('a02','两音应答','吉他','伴奏里挑出的高音短、低音长的两音吉他回答。','第二音的拍值用完即还，不拖到下一句重弹。'),
 'h4':('a02','收住左手','钢琴','上述两音后有一个明显空口。同一把领奏吉他重新从高音唱起时开始。','钢琴左手从反复的同一个低音第一次明显向下换根音。'),
 'h5':('a03','键盘重返','钢琴','钢琴长时间隐退后重新打出的第一个较高和弦，别等低音补上。','吉他开始密集、均匀反复一个高音的地方。'),
 'h6':('a03','同音脉冲','吉他','接上一条的吉他高音反复处，以密集重复的首个高音为准。','这次交接只覆盖高音的前十六次等距拨动，在第十七次恢复。'),
 'h7':('a04','降一档','吉他','开头的吉他单音在重复。第一次整组移到较低音的那一击开始。','连续八下之后，同一条线重新抬高的第一击。'),
 'h8':('a04','追上重复音','钢琴','接前一组抬高的第一击。','密集重复转成一个同高的长音，间隔明显拉大。取长音起点。'),
 'h9':('a05','尾奏双线','钢琴','尾段的上行主题再来，第二条吉他线加入。','两条吉他中较高的一条达到这整卷的最高音。'),
 'h10':('a05','还给尾和弦','吉他','接前一项较高的吉他最高音。','最后一个两条吉他同时发出的长音，在起音处恢复。'),
 'h11':('a06','独奏低点','吉他','只跟领奏，忽略节奏吉他。领奏第一次达到整卷最低音。','钢琴左手的反复低音向下大跳换根音，取新低音的第一击。'),
 'h12':('a06','托住上行','钢琴','接上项左手下跳处。','领奏吉他在一组两音动机后上跳到本卷最高音。')}
TAILS={
 'a01':('整套鼓最后一下，包括收束的低击','钢琴最后一粒新音','^A10R DRUMS$','A.PIANO'),
 'a02':('弦乐群中音区独奏声部最后一次单独起音，早于终止合奏','钢琴与弦乐终止和弦','VIOLA SOLO','A.PIANO'),
 'a03':('大提琴与上层弦乐最后一次成组起音','钢琴末尾分解和弦的最后一粒','CELLO','A.PIANO'),
 'a04':('整套鼓最后一击，不数其后的镲尾','收尾清音电吉他的最后一次拨弦，允许与唱声同起','^A10R DRUMS$','A11  E.G')}
def reels(tid):
    for i,(key,begin,duration) in enumerate(CROPS[tid],1):
        yield 'a%02d'%i,project(key),begin,duration

def wit(n,edge='on'):
    return dict(type='note',track=n.track,line=n.line,end_line=n.end_line,item=n.item,
                pitch=n.key,vel=n.vel,tick=n.tick,qn=round(n.q,8),on=round(n.t,8),off=round(n.stop,8),use=edge)

def notes_for_rates(z):
    return [wit(n) for n in z]

def attacks(p,rx,t,dist=.065):
    return [wit(n) for n in p.select(rx,t-dist,t+dist)][:18]

def head(n):
    return n.t
def rolldata(tid):
    refs=[]
    meta={}
    for r,p,a,d in reels(tid):
        b=a+d
        def pos(s):
            ensure(a<=s<b,(tid,r,s,a,b))
            return round(s-a,7)
        def put(id,values,rule,evidence,**kw):
            refs.append(dict(id=id,roll=r,values=values,source_rule=rule,witness=evidence,**kw))
        if tid=='r01':
            for id,(code,comment,_) in CARDS.items():
                if code!=p.code and code.split(':')[0]!=p.code:continue
                for k in p.tkm:
                    if k['text']!=comment or not (a<=k['t']<b):continue
                    look={'k1':('D.G SOLO',None),'k2':('A02-SYN',None),'k3':('A07  LEAD 1',None),
                          'k4':('SUB DRUMS',{62,63,64}),'k5':('A10R DRUMS',{11}),'k6':('B15-D.G',None)}[id]
                    z=[n for n in p.select(look[0],k['t']-.14,k['t']+.85) if not look[1] or n.key in look[1]]
                    ensure(z and abs(z[0].t-k['t'])<.14,(id,k['t'],z[:2]))
                    put(id,dict(time=pos(k['t'])),'原始 take 批注所在的素材位置，按条目位置和偏移换算。附相邻音符供核对。',[dict(type='take',**k)]+notes_for_rates(z[:12]))
        if tid=='r02':
            z=p.select(r'^B09-MELODY( RAP)?$')
            cal=read(ROOT/'review/calibration'/(p.code+'.json'))
            c=cal['instrumental']
            lag=c['delay_samples']
            x=get_audio(p.audio,a,b)
            low=max(0,round(a-1,3))
            y=get_audio(p.inst,low,b+.25)
            off=round((a-low)*FS)-lag
            y=y[off:off+len(x)]
            ensure(y.shape==x.shape,(x.shape,y.shape))
            diff=x-c['projection_gain']*y
            def level(u,v):
                return round(db(clip(diff,u-a,v-a)),2)
            meta[r]=dict(calibration=c,project_delta=cal['map_delay_s'])
            # Rehearsal part is defined by the preexisting independent vocal staffs.
            # All harmonies local to one lead onset are retained, including chord members.
            choir=p.select('CHOIR')
            seq=[];last=-2;individual=[]
            for i,note in enumerate(z):
                onset=[h for h in choir if abs(h.t-note.t)<=.06000001]
                distinct=[h for h in onset if (h.key-note.key)%12]
                if not distinct:
                    if onset and a<=note.t<b:individual.append((note,onset))
                    continue
                if last+1!=i or note.t-z[last].stop>=.75-1e-7:seq.append([])
                seq[-1].append((note,distinct))
                last=i
            meta[r].update(unison_count=len(individual),unison_samples=[
                [wit(n)]+notes_for_rates(c0) for n,c0 in individual[:5]],short_runs=[],
                lead_count=len([n for n in z if a<=n.t<b]))
            ix=0
            for s in seq:
                u,v=s[0][0],s[-1][0]
                if u.t>=b or v.stop<=a:continue
                if len(s)<6:
                    meta[r]['short_runs'].append(dict(count=len(s),notes=[wit(n)for n,_ in s],
                         harmony=[wit(h)for _,hs in s for h in hs]))
                    continue
                ensure(a+.18<u.t<v.stop<b-.18,(r,u,v,'partial phrase'))
                ix+=1
                options=[sorted({h.key%12 for h in hs})for n,hs in [s[0],s[-1]]]
                values=dict(start=pos(u.t),last=pos(v.t),end=pos(v.stop),
                     lead=[u.key%12,v.key%12],harmony_options=options)
                ev=[wit(n)for n,_ in s]+[wit(h)for _,hs in s for h in hs]
                put(r+'v'+str(ix),values,
                    '原主线连续至少八击各有同起异音级伴唱。主唱中断 0.75 秒或任一击失去独立和声即断组。返送按首末两击与末音释放。',
                    ev,optional=len(s)<8,count=len(s),
                    pair_rms_db=[level(u.t,min(u.t+.32,u.stop)),level(v.t,v.stop)],
                    pair_relative_db=[round(level(n.t,n.stop)-db(clip(x,n.t-a,n.stop-a)),2) for n in [u,v]])
        if tid=='r03':
            marks=[s for s in p.sigs if s['num']!=4 and a<s['sec']-p.offset<b]
            if not marks:
                at=p.bar_info(a)[0]
                ensure(at['num']==4 and at['den']==4 and not any(h['den']!=4 and a<h['sec']-p.offset<b for h in p.sigs),(r,'not 4/4'))
                mm=[m for m in p.marks if a<m['t']<b]
                ensure(mm,(r,'missing section marker'))
                meta[r]=dict(continuous_meter=dict(type='tempo',**at),changes=[
                   dict(type='tempo',**c) for c in p.pts if a<c['sec']-p.offset<b],
                   sections=mm,attacks=attacks(p,'DRUM|VOCAL|MELODY|PIANO|GUITAR|BASS',mm[0]['t']))
                continue
            ensure(len(marks)==1,(p.code,marks))
            m=marks[0]; i=p.sigs.index(m); back=p.sigs[i+1]
            length=m['num']
            ensure(m['den']==4 and (back['num'],back['den'])==(4,4)
                   and abs(back['qn']-m['qn']-length)<.001,'time signature phase')
            ts=[m['sec']-p.offset,back['sec']-p.offset,p.at(back['qn']+4)]
            ev=[dict(type='tempo',**pt) for pt in [m,back]]
            for t in ts:ev+=attacks(p,r'DRUM|KICK|BASS|VOCAL|MELODY|PIANO|D.G L|SOLO',t)[:6]
            put(r,dict(begin=pos(ts[0]),beats=length,down=pos(ts[1]),next=pos(ts[2])),
                '原速度图的非常规拍号、恢复四拍所在点、其后四个四分拍。以累计拍数积分，保留变拍相位。',ev,
                pulse_times=[pos(p.at(m['qn']+j)) for j in range(length+5)])
        if tid=='r04':
            # Source clusters: rests between releases and attacks, never the number of onset messages.
            z=p.select(r'\bSCRATCH$')
            n=0
            for g in groups(z,.60):
                if not a<=g[0].t<b:continue
                last=max(g,key=lambda v:v.stop)
                ensure(g[0].t>=a+.20 and last.stop<=b-.2,(r,g[0],last))
                n+=1
                put(r+'s'+str(n),dict(start=pos(g[0].t),end=pos(last.stop)),
                    '独立 SCRATCH 轨上相邻动作之间的实际空白超过 0.60 秒就另开一组。首起音至最末释放。',
                    notes_for_rates(g),optional=(last.stop-g[0].t<.45 or len(g)<4))
            meta[r]=dict(other_cues=[wit(n) for n in p.select('WHITE NOISE|REVERSE|SCREAM|WIND CHIME|SCRATCHKEY',a,b)][:80])
        if tid=='r05':
            sel={
             'a04':('m1','^A13-CONCERT BD',0,'这一卷首组大鼓'),
             'a01':('m2','^C01-HIGH STRINGS',0,'本卷高弦乐首入'),
             'a06':('m3','^A13-STEEL DRUMS',0,'钢鼓型与领唱重新同起'),
             'a03':('m4','LASERGUN',0,'激光效果的首个起点'),
             'a05':('m5','^B09-MELODY$',1,'尾声中隔开至少两秒的两组唱答，取第一组'),
             'a02':('m6','A.PIANO',2,'尾奏钢琴最高音，随后下落')}[r]
            id,rx,mode,desc=sel
            z=p.select(rx,a,b)
            if mode==0: n=z[0]
            if mode==1:
                gs=groups(z,2.)
                ensure(len(gs)>=3 and len(gs[-1])==len(gs[-2])==6,'final answers')
                n=gs[-2][0]
            if mode==2:
                n=max(z,key=lambda n:n.key)
                ensure(sum(h.key==n.key for h in z)==1,'nonunique highest note')
            _,frames,sync,_=next(row for row in PICTURE if row[0]==id)
            start=n.t-sync/25
            end=start+frames/25
            ensure(a<=start and end<b,(r,start,end))
            lead=p.select('^B09-MELODY$')
            distances=[]
            for cut in (start,end):
                margin=min(max(v.t-cut,cut-v.stop) for v in lead)
                ensure(margin>.06,(r,margin,cut))
                distances.append(round(margin,5))
            add=attacks(p,'MELODY|CHOIRS|HIGH STR|STEEL|CONCERT|PIANO|LASER|BASS',n.t)
            put(id,dict(anchor=pos(n.t)),desc,[wit(n)]+[x for x in add if x['line']!=n.line],
                near_lead_s=distances,source_edges=[round(start,6),round(end,6)])
        if tid=='r06':
            sg=p.select('^A09  E.G SOLO 1$',a,b)
            pi=p.select('A.PIANO',a,b)
            if r=='a01':
                hi=p.select('^A01  E.G SOLO 2$',a,b)
                turn=next(j for j,n in enumerate(hi) if n.stop-n.t>.8)
                windows=[('h1','guitar',hi[0],hi[turn+1],'on','上方独奏声部首击到其首个长音后的第一次下行'),
                         ('h2','piano',hi[turn+1],hi[-1],'off','相同下行点至第二条独奏线结束')]
            if r=='a02':
                line=groups(sg,.8)
                ensure(len(line[0])==2,'call not isolated')
                resp=line[1][0]
                root=next(n for n in pi if n.t>=resp.t and n.key<48)
                drop=next(n for n in pi if n.t>root.t and n.key<root.key)
                windows=[('h3','guitar',line[0][0],line[0][-1],'off','独奏线两枚音组成的孤立回答'),
                         ('h4','piano',resp,drop,'on','吉他回答后再进入，到钢琴左手最低音下行')]
            if r=='a03':
                run=[n for n in sg if n.key==max(x.key for x in sg)]
                ensure(len(run)>=17 and abs(run[16].q-run[0].q-16)<.03,'pulse count')
                windows=[('h5','piano',pi[0],run[0],'on','钢琴重新进入至吉他同音串首击'),
                         ('h6','guitar',run[0],run[16],'on','高音重复串第一个起音至第十七个起音')]
            if r=='a04':
                low=next(n for n in sg if n.key<sg[0].key)
                ret=next(n for n in sg if n.t>low.t and n.key==sg[0].key)
                tail=next(m for m,n in zip(sg,sg[1:]) if m.t>ret.t and n.t-m.t>1.5)
                ensure(sum(low.t<=n.t<ret.t for n in sg)==8,'lower run count')
                windows=[('h7','guitar',low,ret,'on','同音串下移后的八击'),
                         ('h8','piano',ret,tail,'on','回到高音至长音起点')]
            if r=='a05':
                hi=p.select('^A01  E.G SOLO 2$',a,b)
                top=max(hi,key=lambda n:n.key)
                ensure(sum(n.key==top.key for n in hi)==1 and abs(hi[-1].t-sg[-1].t)<.01,'two-voice ending')
                windows=[('h9','piano',hi[0],top,'on','尾奏第二线进入到最高音'),
                         ('h10','guitar',top,hi[-1],'on','最高音起至末次双声部起音')]
            if r=='a06':
                low=min(sg,key=lambda n:n.key)
                root=next(n for n in pi if n.t>=low.t-.01 and n.key<48)
                drop=next(n for n in pi if n.t>root.t and n.key<root.key)
                top=max(sg,key=lambda n:n.key)
                ensure(low.t<drop.t<top.t and sum(n.key==top.key for n in sg)==1,'solo range')
                windows=[('h11','guitar',low,drop,'on','领奏低点至左手下移'),
                         ('h12','piano',drop,top,'on','左手下移至领奏最高点')]
            for id,role,u,v,edge,desc in windows:
                stem=next(k for k,nm in STEMS[r].items() if nm==role)
                put(id,dict(stem=stem,start=pos(u.t),end=pos(v.t if edge=='on' else v.stop)),
                    desc,[wit(u),wit(v,edge)],source_role=role)
        if tid=='r07':
            tr=TAILS[r]
            band=p.select(tr[2])[-1]
            vocal=p.select(r'VOCAL|^B09-MELODY$')[-1]
            last=p.select(tr[3])[-1]
            v=dict(band=pos(band.t),voice=pos(vocal.t),release=pos(vocal.stop),coda=pos(last.t))
            put(r,v,'各指定声部全曲最后一次有效起音，主唱另取最后一次释放。开麦窗按公开工单另算。',
                [wit(band),wit(vocal),wit(vocal,'off'),wit(last)])
    ensure(len(set(x['id'] for x in refs))==len(refs),'duplicate id')
    if tid=='r01':ensure(set(x['id'] for x in refs)==set(CARDS),refs)
    if tid=='r05':ensure(set(x['id']for x in refs)==set(i[0] for i in PICTURE),refs)
    return refs,meta

if __name__=='__main__':
    for t in TITLES:
        rows,_=rolldata(t)
        print(t,len(rows),[(row['id'],row['roll'],[round(s,3) if isinstance(s,float)else s for s in row['values'].values()],row.get('optional',''))for row in rows])
