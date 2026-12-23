"""Public commissions, crop coordinates and deterministic source queries. No submission keys."""
from source import *

TITLES = {
 'r01':'把六张审听批注放回原带', 'r02':'和声歌手的换线返送',
 'r03':'多一拍，少一拍', 'r04':'去杂音之前，先保护搓碟',
 'r05':'双版锁画串剪', 'r06':'三路伴奏的现场交接', 'r07':'片尾四次切镜与主持开麦'}
ORIGINS={'r01':'新增的真实工单，关联 PE06','r02':'PE03、PE04，PE05 的切换工单','r03':'PE06、PE08','r04':'PE09、PE05 的真实搓碟声部','r05':'PE02、PE10','r06':'PE01','r07':'PE07'}
# These are input crops, never scores. Within a task each audio source sample occurs at most once.
# The same rule is checked across tasks.
CROPS={
 'r01':[('371674',151.82,21),('CQ640389:bak',114.64,21),('CP640241',16.36,26),
        ('371674',30.48,21),('CQ637955',60.76,21)],
 'r02':[('379596', 56.12, 22),('368909', 25.09, 48),('380754', 2.55, 28),
        ('366868', 48.79, 48),('377199', 137.87, 36),('380754', 35.03, 36),
        ('379596', 120.72, 30),('372904', 4.18, 22),('379596', 5.83, 23),
        ('366868', 178.18, 23),('366868', 102.05, 23)],
 'r03':[('CQ639670', 30.68, 18),('CQ637955', 0.12, 18),('CQ645806', 65.48, 20),
        ('367890', 176.22, 22),('CQ643572', 70.69, 20),('CP663622', 80.16, 18),
        ('CQ646837', 147.96, 20),('CQ643177', 111.42, 18),('367890', 153.18, 22),
        ('CQ645806', 44.24, 20),('CP646592', 98.68, 20),('CQ637955', 34.04, 20),
        ('367927', 207.64, 20),('CQ646837', 206.34, 22),('CQ643572', 92.92, 20),
        ('CQ643177', 196.23, 22),('CQ639670', 55.12, 18),('367927', 157.14, 22),
        ('CP646592', 126.92, 18),('CQ643177', 144.66, 20),('CP663622', 121.28, 18)],
 'r04':[('348535',20.42,18),('373937',85.37,17),('CP662597',120.95,18),
        ('372904',30.74,18),('377199',71.62,18),('379596',36.45,18)],
 'r05':[('371157',109.62,22),('363425',153.58,22),('371157',36.34,22),
        ('371627',1.16,22),('SP12061',.62,22),('364682',11.93,22),
        ('366868',274.40,22),('364567',68.83,22),('366868',18.24,22),
        ('373932',153.72,22),('371157',173.94,22),('369566',158.95,22)],
 'r06':[('CL539058',9.40,30),('CL539058',68.38,30),('CL539058',177.10,30),
        ('CL539058',209.22,30),('CL539058',274.94,30),('CL539058',101.56,30),
        ('CL539058',132.14,30),('CL539058',239.44,30),('CL539058',40.50,25)],
 'r07':[('CP637205',155.72,39),('CQ648392',259.80,39),('367927',241.54,39),('CQ637955',147.36,33)]
}
# Pair each distinct work with at least one other passage in 4/4. Reorder along with its spoken cue.
METER_ORDER=(1,19,2,3,18,21,8,4,5,10,17,7,9,11,12,13,16,20,6,14,15)
CROPS['r03']=[CROPS['r03'][n-1]for n in METER_ORDER]
# Whole-file offsets for listeners are defined by the natural order here. Files contain no pre-roll silence.
STEMS={'a01':{'s1':'other','s2':'guitar','s3':'piano'},'a02':{'s1':'piano','s2':'other','s3':'guitar'},'a03':{'s1':'guitar','s2':'piano','s3':'other'},
       'a04':{'s1':'piano','s2':'guitar','s3':'other'},'a05':{'s1':'guitar','s2':'other','s3':'piano'},'a06':{'s1':'other','s2':'piano','s3':'guitar'},
       'a07':{'s1':'guitar','s2':'other','s3':'piano'},'a08':{'s1':'piano','s2':'guitar','s3':'other'},
       'a09':{'s1':'other','s2':'piano','s3':'guitar'}}
CARDS={
 'k1':('CQ637955','双音','吉他独奏里快速重复的八度，转成两条间距更近的并行音。落在音程收紧处。'),
 'k2':('371674','遗漏低音','合唱或主旋律仍在时，一层低沉的合成弦乐重新托住段首。找低层进入，不找乐曲里最响的底鼓。'),
 'k3':('CP640241','渐强','原先反复的笛状短句让开，新的合成主音和长铺底在同一拍进入。从它们开始的地方标。'),
 'k4':('CQ640389:bak','conga','管乐穿插的段落里，找第一串高低交替、带皮面感的手鼓。留意它和原有拍手声的区别。'),
 'k5':('CP640241','底鼓有分层，这里有更加硬的底鼓','笛状音型仍在重复。标低鼓多出硬起音的第一下。'),
 'k6':('371674','这把吉他高音有明显的保持音','找整段密集失真节奏吉他加入的段首。批注说的是这段内部的上声部，落点要回到整段入口。')}
# Ordered by shot. Length and sync offset are integer picture frames at 25 fps.
PICTURE=[
 ('m1',118,20,'器乐开场。左右铺开的短促铜管与弹弦纹理已经建立，第一串深沉的成组大鼓加入时踩点。'),
 ('m2',111,3,'留出换景空隙。说唱停顿处，突然冒出的高弦乐八度长线第一次起弓。后面才接下一句人声。'),
 ('m3',181,6,'明亮间奏过去，钢鼓般有弹性的颗粒音型与主唱同时回到主歌。锁在人声首音。'),
 ('m4',224,7,'连续人声之后短暂留空，句头有一串激光般的快速音效。对准音效第一下，不要对到下一段。'),
 ('m5',160,20,'编配抽走，尾声有两次隔开、同型的短促人声回应。第一组的第一个字对点，第二组也要留完整。'),
 ('m6',206,14,'无人声尾奏。最后一轮镲滚奏结束时，钢琴弹出明显跳高的亮音，随后回到中声区做小尾巴。锁高音，保留自然落完。'),
 ('m7',156,55,'第二版开场。高处的吹管旋律下方响起定音鼓。找鼓响到第三下时冒出来的一小串向上拨弦，从最低音起锁。'),
 ('m8',164,36,'手风琴般的簧片和弦一格一格下行。从等距突然变密，锁在短间隔出现前的那一下，也就是第五个和弦。'),
 ('m9',184,33,'管乐特写。中音区萨克斯把同一个音吹了两次，低音萨克斯用两个往上的短音接话。取卷里第一次低音回答的第一击。'),
 ('m10',128,97,'前面有两串明亮的下行八度铃音。唱声中间，一道跨了几个八度的快速拨弦向上掠过。取这道上行的最高一粒。'),
 ('m11',168,70,'两条电吉他旋律并行向上。上方来回交替两音后跳高，声部突然多出八度加厚，最高点出现两次。取第一次。'),
 ('m12',200,64,'第二版落版。短小的电子主旋律反复循环，最后一轮突然比前几次更高一步，马上落回。取这一粒高音，留住最后的低音和尾响。')]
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
 'h12':('a06','托住上行','钢琴','接上项左手下跳处。','领奏吉他在一组两音动机后上跳到本卷最高音。'),
 'h13':('a07','单线折回','钢琴','领奏首次从低处连上八音，随即回落。取第一次回落的那一击。','这条线再次上行，首次跳到高处、时值约为前面两倍的长音。取长音开头。'),
 'h14':('a07','叠入高线','吉他','接前面的高长音。','主题从低处重新起步，多出一条平行的较高旋律。取双线首击。'),
 'h15':('a08','独奏转折','吉他','领奏开头的两段回答一段比一段低。取第二段落到全卷最低音的那一下。','到末段均匀上行之前，领奏达到局部最高、接着下半音。取这个高音。'),
 'h16':('a08','回到主题','钢琴','接前面下半音之前的高音。','领奏音符突然变密，重新开始一串等距上行。取这一串的最低音。'),
 'h17':('a09','两次分解','吉他','几下紧凑扫弦之后，出现两次节奏舒展、各五音的上行分解。取第一组最低音。','在第二组较高的低音起点还回。'),
 'h18':('a09','铺底合入','钢琴','接第二组上行分解的最低音。','稀疏的和弦之后，长铺底和两侧密集节奏吉他一起接上。对准新段第一拍。')}
TAILS={
 'a01':(['给主唱。开头乐队与人声叠着走，卷内主线唯一的最高音起。','转近景。后段只剩轻伴奏，主唱最后一次连续三击同音，从第一击切。','转侧面。长音停了一口气，收尾四个唱音从较高处开始下台阶，取第一击。','给琴手。末字还在，钢琴从低处开始最后一大串连续上行，取最低的起点。'],'钢琴最后一粒最高音','A.PIANO'),
 'a02':(['给主唱。卷内最高音出现两次，第二次唱回来并拉长，取回到同高的起点。','给近景。主唱收尾的三个音，前一音较高，后两音同高，取这三音第一击。','给中弦。唱完后钢琴和弦乐先接住，随后一条中音独奏从较低处跳高，取独奏起点。','追独奏。刚才的中音独奏下行到最低处，随后回升，取最低音起点。'],'钢琴与弦乐终止和弦','A.PIANO'),
 'a03':(['给主唱。弦乐仍在时主唱进入本卷持续最久的一个音。','留给近景。该长音结束，主唱第一次重新进入，随后唱出连续下行。','转琴手。钢琴高处跨八度向上点出整卷最高音，主唱同时从低处起句。','拉回全景。上述钢琴高音之后、最后向下滚奏之前，有一组低音和弦单独落下，取和弦起点。'],'钢琴末尾向下滚奏的最后一粒','A.PIANO'),
 'a04':(['给主唱。开头齐唱加厚的那一轮退完后，主线独自接唱，取第一次重新起音。','转吉他手。整套鼓收住，清音吉他开始分解，取首击。','给指板。清音吉他每四击一组，低音支点逐次抬高，到第四组达到最高，取该组第一击。','回到主唱。最后一次达到本卷主旋律最高音，之后逐步下行收住。'],'清音电吉他最后一次拨弦，允许和最后一枚唱音同起','A11  E.G')}

def direction(r,p,a,d):
    lead=p.select(r'VOCAL|^B09-MELODY$',a,a+d)
    inst=p.select(TAILS[r][2],a,a+d)
    extra=[]
    if r=='a01':
        one=max(lead,key=lambda n:n.key)
        ensure(sum(n.key==one.key for n in lead)==1,'voice peak not singular')
        same=max(i for i in range(len(lead)-2) if lead[i].key==lead[i+1].key==lead[i+2].key)
        two=lead[same]
        three=lead[-4]
        ensure(three.t-lead[-5].stop>.4 and all(x.key>=y.key for x,y in zip(lead[-4:],lead[-3:])),'last four')
        k=len(inst)-1
        while k and inst[k].key>inst[k-1].key and inst[k].t-inst[k-1].t<.6:k-=1
        four=inst[k]
        ensure(len(inst[k:])>=10,'piano run')
        extra=lead[same+1:same+3]+lead[-5:]+inst[k+1:]
    if r=='a02':
        tops=[n for n in lead if n.key==max(h.key for h in lead)]
        ensure(len(tops)==2 and lead[-1].key==lead[-2].key<lead[-3].key,'vocal phrase')
        one,two=tops[-1],lead[-3]
        solo=p.select('VIOLA SOLO',lead[-1].stop,a+d)
        three,four=solo[0],min(solo,key=lambda n:n.key)
        ensure(three.key<solo[1].key and sum(n.key==four.key for n in solo)==1,'solo motif')
        extra=lead+solo
    if r=='a03':
        one=max(lead,key=lambda n:n.stop-n.t)
        two=lead[lead.index(one)+1]
        three=max(inst,key=lambda n:n.key)
        four=next(n for n in inst if n.t>three.t+.05)
        chord=[n for n in inst if abs(n.t-four.t)<.04]
        ensure(len(chord)>=3 and sum(n.key==three.key for n in inst)==1,'chord after high piano')
        extra=lead[lead.index(one):]+inst[-14:]
    if r=='a04':
        group=p.select('CHOIR',a,a+d)
        one=next(n for n in lead if n.t>=group[-1].stop-.001)
        two,three=inst[0],inst[12]
        ensure(all(inst[k].key<inst[k+4].key for k in (0,4,8)) and inst[12].key>inst[16].key,'ascending bass')
        four=max(lead,key=lambda n:(n.key,n.t))
        extra=group[-3:]+inst[:18]+lead[-9:]
    seq=[one,two,three,four]
    ensure(all(v.t-u.t>.16 for u,v in zip(seq,seq[1:])),'shot order')
    ensure(inst[-1].line==p.select(TAILS[r][2])[-1].line and lead[-1].line==p.select(r'VOCAL|^B09-MELODY$')[-1].line,'incomplete ending')
    return seq,lead[-1],inst[-1],extra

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
                # Two phrases have a weak pitch at one edge of the aligned recordings.
                # Keep them for listening, exempt checking rather than inventing a pitch.
                weak={( '379596',71.302):'末击独立声部频谱支撑弱',
                      ('379596',130.148):'首击独立声部频谱支撑弱'}
                ambiguity=weak.get((p.code,round(u.t,3)),'不足八击' if len(s)<8 else '')
                put(r+'v'+str(ix),values,
                    '原主线连续至少八击各有同起异音级伴唱。主唱中断 0.75 秒或任一击失去独立和声即断组。返送按首末两击与末音释放。',
                    ev,optional=bool(ambiguity),optional_reason=ambiguity,count=len(s),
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
            for t in ts:ev+=attacks(p,r'DRUM|KICK|BASS|VOCAL|MELODY|PIANO|D.G L|SOLO|SINE|WAVE|CELLO',t)[:6]
            ev+=[wit(n,'hold')for n in p.notes if n.t+.08<ts[0]<n.stop-.05][:5]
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
             'a09':('m3','^A13-STEEL DRUMS',0,'钢鼓型与领唱重新同起'),
             'a03':('m4','LASERGUN',0,'激光效果的首个起点'),
             'a11':('m5','^B09-MELODY$',1,'尾声中隔开至少两秒的两组唱答，取第一组'),
             'a07':('m6','A.PIANO',2,'尾奏钢琴最高音，随后下落'),
             'a05':('m7','^C02-HARP$',0,'定音鼓第三击与上行竖琴第一音同拍'),
             'a08':('m8','-ACCORDIAN$',3,'十二个下行和弦的第五个，由此开始加速'),
             'a06':('m9','-BARITONE SAX$',0,'中音区管乐两击回应后的低音萨克斯首击'),
             'a12':('m10','-HARP$',2,'竖琴十六音上行的最高音'),
             'a02':('m11','^A13-EG SOLO 1$',4,'上方独奏第一次到顶，与同轨低八度一起发声'),
             'a10':('m12','^A15-LEAD$',2,'尾奏电子旋律最后一次循环中的唯一最高音')}[r]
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
            if mode==3:
                block=sorted(set(q.t for q in z))
                ensure(len(block)==12 and block[5]-block[4]<.6*(block[4]-block[3]),'accelerando')
                n=next(q for q in z if q.t==block[4])
            if mode==4:
                peaks=[q for q in z if q.key==max(h.key for h in z)]
                ensure(len(peaks)==2,'first peak')
                n=peaks[0]
            _,frames,sync,_=next(row for row in PICTURE if row[0]==id)
            start=n.t-sync/25
            end=start+frames/25
            ensure(a<=start and end<b,(r,start,end))
            lead=p.select('-(MELODY|CHOIRS)')
            distances=[]
            for cut in (start,end):
                margin=min(max(v.t-cut,cut-v.stop) for v in lead)
                ensure(margin>.135,(r,margin,cut))
                distances.append(round(margin,5))
            add=attacks(p,'MELODY|CHOIRS|HIGH STR|STEEL|CONCERT|PIANO|LASER|BASS|TIMPANI|HARP$|ACCORDIAN|SAX|EG SOLO|LEAD$',n.t)
            put(id,dict(anchor=pos(n.t)),desc,[wit(n)]+[x for x in add if x['line']!=n.line],
                near_vocal_s=distances,source_edges=[round(start,6),round(end,6)])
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
            if r=='a07':
                hi=p.select('^A01  E.G SOLO 2$',a,b)
                pivot=next(o for i,o in enumerate(sg) if i and o.key<sg[i-1].key)
                held=next(n for n in sg if n.t>pivot.t and n.stop-n.t>.8)
                windows=[('h13','piano',pivot,held,'on','第一串上行后的回落至首个双倍长音'),
                         ('h14','guitar',held,hi[0],'on','该长音至高线加入、主题重现')]
            if r=='a08':
                low=min(sg,key=lambda u:u.key)
                pivot=next(q for q,n in zip(sg,sg[1:])if q.t>low.t and n.key==q.key-1)
                turn=next(o for i,o in enumerate(sg[:-5]) if o.t>pivot.t and all(sg[j].key<sg[j+1].key for j in range(i,i+5)))
                windows=[('h15','guitar',low,pivot,'on','领奏低点至紧接下半音的局部高点'),
                         ('h16','piano',pivot,turn,'on','前述高点至末段等距上行的起点')]
            if r=='a09':
                z=p.select('^A05  E.G L$',a,b)
                arps=[q[0]for q in groups(z,.20,True)if len(q)==5 and q[-1].t-q[0].t>.4]
                ensure(len(arps)==2,'two arpeggios')
                pad=p.select('^A08  PAD$',a,b)
                windows=[('h17','guitar',arps[0],arps[1],'on','两次舒展的五音上行分解的起点之间'),
                         ('h18','piano',arps[1],pad[0],'on','第二次分解至长铺底引入的新段首拍')]
            for id,role,u,v,edge,desc in windows:
                stem=next(k for k,nm in STEMS[r].items() if nm==role)
                put(id,dict(stem=stem,start=pos(u.t),end=pos(v.t if edge=='on' else v.stop)),
                    desc,[wit(u),wit(v,edge)],source_role=role)
        if tid=='r07':
            shots,vocal,last,extra=direction(r,p,a,d)
            v={f'cut{i+1}':pos(n.t) for i,n in enumerate(shots)}
            v.update(release=pos(vocal.stop),coda=pos(last.t))
            points=shots+[vocal,last]
            put(r,v,'按导播给定的四个音乐动作在原分谱取起音。另取主唱末音释放、指定器乐末击。按工单留出开麦时间。',
                [wit(n)for n in shots]+[wit(vocal,'off'),wit(last)]+[wit(n)for n in extra if n not in points])
    ensure(len(set(x['id'] for x in refs))==len(refs),'duplicate id')
    if tid=='r01':ensure(set(x['id'] for x in refs)==set(CARDS),refs)
    if tid=='r05':ensure(set(x['id']for x in refs)==set(i[0] for i in PICTURE),refs)
    return refs,meta

if __name__=='__main__':
    for t in TITLES:
        rows,_=rolldata(t)
        print(t,len(rows),[(row['id'],row['roll'],[round(s,3) if isinstance(s,float)else s for s in row['values'].values()],row.get('optional',''))for row in rows])
