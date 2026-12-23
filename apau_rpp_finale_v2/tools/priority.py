"""Build the custodian's short listening list. All times are taken from the checked event files."""
from source import *
from functools import lru_cache
from probes import rd,listenwav
def replay_guide():
    import tempfile
    home=ROOT/'tasks/r03/input'
    info=read(ROOT/'review/reel_tests/r03_separated.json')
    ensure(info['public_archive']==sha(ROOT/'dist/input/r03.zip'),'public archive')
    job=read(home/'job.json')
    audio=rd.make(home,job,info['winning_answer'])
    with tempfile.TemporaryDirectory()as td:
        wav=Path(td)/'click.wav'
        sf.write(wav,audio,FS,subtype='PCM_24')
        ensure(sha(wav)==info['winning_wave'],'tested audio changed')
        x=sf.read(wav,dtype='float32',always_2d=True)[0]
    d=ROOT/'review/examples';d.mkdir(exist_ok=True,parents=True)
    i=0;clips={}
    for reel in job['reels']:
        r=reel['id'];n=round(FS*reel['duration'])
        if r in ('a03','a08','a17'):
            orig=rd.read_audio(home,r+'.wav')
            c=next(q for q in info['actual_check']['items']if q['roll']==r)
            track=d/(r+'_script.wav')
            listenwav(track,.75*orig+.42*x[i:i+n])
            clips[r]=dict(file='examples/'+track.name,sha256=sha(track),item=c,offset=i,frames=n)
        i+=n+round(FS*job['gap_s'])
    ensure(i-round(FS*job['gap_s'])==len(x),'clip sum')
    write(d/'script.json',dict(role='TEST_OUTPUT_NOT_A_REFERENCE',control=info['best_name'],rule=info['best_rule'],
        wave_hash=info['winning_wave'],program=info['best_gross'],mix=[.75,.42],items=clips))
    return clips
@lru_cache(None)
def data(t):
    p=ROOT/'tasks'/t
    return tuple(read(p/s)for s in ['private/reference.json','private/ledger.json','private/audition.json','input/job.json'])
def make():
    rows=[];scripts=replay_guide()
    def case(t,k,title,desc,ask,markers,pre=1.65,post=1.60,add_pair=False):
        ref,source,probes,j=data(t)
        g=next(h for h in ref['targets']if h['id']==k)
        r=g['roll'];origin=source['projects'][r]
        marks=[]
        for label,key in markers:
            if type(key)==str:
                if key=='in' or key=='out':
                    point=g['source_edges'][0 if key=='in' else 1]-origin['start_s']
                else:point=g['values'][key]
            else:point=key
            marks.append([label,round(float(point),6)])
        lo=max(0,marks[0][1]-pre)
        hi=min(origin['duration_s'],marks[-1][1]+post)
        ensure(lo<hi and all(lo<=v[1]<=hi for v in marks),'position')
        clips=[dict(name=h['label'],url='../tasks/'+t+'/private/'+h['path'],shift=0.)for h in probes[r]['clips']]
        if t=='r03' and r in scripts:
            s=scripts[r];v=s['item']['decision']
            clips.append(dict(name='定向脚本 · 实测',url=s['file'],shift=0.))
            msg={'a03':'脚本找到了接回点，前后拍长接近分谱的两倍。','a08':'脚本连拍速变化也跟上了，按现有判据拿满本卷。','a17':'脚本找到了后两处重拍，却把五拍数成两拍。'}[r]
            desc+=msg
            ensure(v['beats']=={'a03':2,'a08':3,'a17':2}[r] and hi>v['next']+.12 and v['begin']>lo,'example cue')
        if add_pair:
            old=next(z for z in ref['targets']if z['id']=='a02s2')
            clips[0]['name']='第四组 · 旧版漏标'
            clips.append(dict(name='第二组 · 同写法',url=clips[0]['url'],shift=round(old['values']['start']-g['values']['start'],6)))
        if t=='r05':
            slot=next(s for s in j['pictures']if s['id']==k)
            clips.append(dict(name='成片接缝 · 工程试拼',url='../tasks/'+t+'/private/listen/assembly.wav',shift=round(slot['frame']/25-(g['source_edges'][0]-origin['start_s']),7)))
        for c in clips:
            path=ROOT/'review'/c['url']
            ensure(path.is_file() and lo+c['shift']>=0 and hi+c['shift']<=sf.info(path).duration+.001,(k,c))
        raw=sf.read(ROOT/'review'/clips[0]['url'],start=round(lo*sf.info(ROOT/'review'/clips[0]['url']).samplerate),stop=round(hi*sf.info(ROOT/'review'/clips[0]['url']).samplerate),always_2d=True)[0]
        peak=np.max(abs(raw),axis=1)
        bins=np.maximum.reduceat(peak,np.linspace(0,len(raw),540,endpoint=False).astype(int))
        rows.append(dict(t=t,r=r,id=k,topic=title,body=desc,question=ask,marks=marks,lo=round(lo,6),hi=round(hi,6),
                          clips=clips,bins=np.minimum(255,np.rint(bins/(np.quantile(bins,.99)+1e-10)*255)).astype(int).tolist(),
                          title=j['title'],optional=bool(g.get('optional')),project=origin['project'],lines=[h['line']for h in g['witness'][:3]]))
    case('r03','a03','两拍之后，乐队在哪儿接住？','旧题的取点把后面的重拍推迟了两拍。先连数前面的四拍，再对照按工程速度图导出的点击。','跟着第一次交接数完两拍，归位后还能再连续数满四拍吗？',[('两拍起','begin'),('四拍回归','down'),('下小节','next')],2.6,3.35)
    case('r04','a02s4','同一组推拉，为什么只保护一次？','两组各有 36 个起音，相对时间、音高、力度完全一致。切到第二组时，播放器把原卷位置前移 6.4 秒，按同一动作对齐。','两组都能听见搓碟吗？着重听最后一下擦声和尾端的鼓。',[('首击','start'),('释放','end')],1.10,1.15,True)
    case('r01','k4','不见了的 conga 批注','这条批注留在工程备份。另一份正式扩展名的工程还留有附近的音符，却找不到同一条文字。','在拍手和管乐之间，是否只有这一串手鼓能对上提示？',[('批注','time')],2.15,3.25)
    case('r01','k1','批注和音头差了 62 毫秒','源批注比相邻的双音起点晚约 62 毫秒。两个位置都在满分窗内。','听八度转为更近的并行音。标音头的听者应能正常得分。',[('演奏起点',data('r01')[2]['a05']['signals']['k1']['supporting_note_delta_ms']/1000+next(z for z in data('r01')[0]['targets']if z['id']=='k1')['values']['time']),('批注','time')],2.1,2.1)
    case('r03','a08','慢三拍换成快四拍','原工程四分拍速从 82.5 变成 165。先不用点击跟慢拍，恢复四拍后再比较两种速度。','能否从混音本身稳定听出换速和换拍发生在同一处？',[('三拍起','begin'),('转快','down'),('下小节','next')],2.6,1.8)
    case('r03','a17','延音上怎样找到第一拍？','工程里的五拍小节没有鲜明的第一下。先听后面的恢复重音，再倒数。','其他合理数法若也能带队进入，需补可接受解或撤卷。',[('五拍起','begin'),('归位','down'),('下小节','next')],2.7,1.25)
    case('r04','a06s1','短促擦声能否和镲声分开？','这一组仅约 0.62 秒。保护卷还要保留两侧各 0.20 秒的原混音。','能听到实际的往复动作，还是只有一个白噪或镲片瞬态？',[('首击','start'),('释放','end')],1.7,1.85)
    case('r02','a01v1','77 毫秒的末音够不够清楚？','这段首末击都写了两个音级。末音很短，分谱精确不等于现场一定听得清。先用原唱，再听配套伴奏和差值。','两位听者能否分别给出主唱、伴唱的末音和起点？',[('起唱','start'),('末击','last'),('收音','end')],1.0,1.0)
    case('r02','a01v2','被覆盖的伴唱末击','配平差值里，末音的伴唱音级比最强音级弱约 21 dB。这整段已豁免。差值还混有配器和编码差别。','报告完整一组与漏掉这一组都应保留解释机会。',[('末击','last'),('收音','end')],2.55,1.45)
    h=read(ROOT/'review/listen_checks.json')
    z=next(q for q in h['r02']['phrases']if q['event']=='a06v1')
    case('r02','a06v1','长段中途真的一直有和声吗？',f"工程连续记了 88 击。差值里第 {z['least_relative_support_hit']} 击的目标伴唱音级相对偏弱。乐器、混响和发音都可能改变结果。",'从前后几击连起来听。若听到断组，需重新判定前后两段和首末音。',[('复听此击',z['least_relative_support_s'])],2.45,2.55)
    case('r02','a04v2','两秒长尾，起音和后半段分开听','末音的早段频谱支持偏弱，中段更清楚。尾音中的颤动不要当作新起音。','听者能否确认同起的第二个音级？若只在后面出现，需改写这组。',[('末击','last'),('收音','end')],1.75,1.35)
    case('r02','a07v1','起唱时的独立声部','原谱把第二个音级写在起点。配平差值里该音级偏弱，整组已豁免。','起点能否与人声齐唱、拖音或乐器同音区分开？',[('起唱','start')],1.45,2.50)
    case('r05','m2','只剩 141 毫秒的切边余量','两版片中离人声音符最近的切边。切到工程试拼，听前一个镜头转入弦乐时有没有断词。时间轴仍按源卷显示。','实际声音有没有早于分谱入字，或晚于分谱收音？',[('镜头入','in'),('高弦','anchor')],1.75,2.75)
    case('r05','m4','镜头加长后，还会切进伴唱吗？','早期 180 帧出点穿过伴唱音符。现在用 224 帧，监听原卷与实际试拼的切边，时间轴按原卷对齐。','加长后是否留全了人声，下一镜头是否接得自然？',[('原出点',next(g for g in data('r05')[0]['targets']if g['id']=='m4')['values']['anchor']+(180-7)/25),('新出点','out')],1.15,1.75)
    for k,label in [('h8','吉他长音前，钢琴让位够明显吗？'),('h9','双线进入时，键盘还能辨认吗？'),('h17','分解和弦在吉他还是钢琴？')]:
        row=next(a for a in h['r06']['smallest_changes_9db']if a['id']==k)
        case('r06',k,label,f"目标路为 {row['stem']}。按 −9 dB 和 60 ms 淡化试做，合听的区间均方根电平只变化 {abs(row['mix_change_db_9']):.2f} dB。请同时核对单路和合听。",'如果单听也找不到实际接班的乐器，或只能凭串音猜测，先撤下这一项。',[('接手','start'),('交还','end')],1.2,1.2)
    text=(ROOT/'shared/priority.html').read_text('utf-8-sig').replace('@@CSS@@',(ROOT/'shared/style.css').read_text('utf-8-sig'))
    payload=json.dumps(rows,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    (ROOT/'review/priority.html').write_text(text.replace('@@ROWS@@',payload),'utf8')
    print(len(rows),'cases',sum(len(r['clips'])for r in rows),'sources')
if __name__=='__main__':make()
