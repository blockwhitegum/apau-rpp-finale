"""Offline public / first-listen / source-review pages. Only review payloads may read private data."""
from source import *
from plans import TITLES
from build import locks,txt
import sys,html,shutil
sys.path.insert(0,str(ROOT/'shared'))
from signoff import material
def src(name):return (ROOT/'shared'/name).read_text('utf-8-sig')
def js(value):return json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e')
def shell(name,title,payload):
    return src(name).replace('@@TITLE@@',html.escape(title)).replace('@@CSS@@',src('style.css')).replace('@@PAYLOAD@@',js(payload))
def waves(base,j):
    w={}
    for r in j['reels']:
        for f in r['files']:
            x,s=sf.read(base/'input/audio'/f,dtype='float32',always_2d=True)
            bins=np.abs(x).reshape(-1,240*2)
            peak=bins.max(1);rms=np.sqrt((bins*bins).mean(1))
            top=np.percentile(peak,99.9)+1.e-9
            w[f]=[np.minimum(255,np.rint(250*band/top)).astype('uint8').tolist() for band in (peak,rms)]
    return w
def desk(base,j):
    t=j['task'];p=base/'input/prompt.md'
    public=dict(job=j,criteria=p.read_text('utf8').split('## 交付与回放')[-1].strip().replace('~~~text','').replace('~~~','').replace(chr(96),'').replace('## ',''),
              role='input',material_id=material(base),waves=waves(base,j),
              digests={f:sha(base/'input/audio'/f) for r in j['reels']for f in r['files']})
    def create(where,v):
        title=t.upper()+' · '+j['title']+(' · 答题' if where=='input' else ' · 独立首听')
        s=shell('desk.html',title,v).replace('@@SCRIPT@@',src('desk.js').replace('@@WAVE@@',src('wave.js')))
        txt(base/where/'index.html',s)
    create('input',public)
    private_fields={'marking','tau','review'}
    listen=public|dict(role='listener',job={k:v for k,v in j.items()if k not in private_fields},criteria='')
    create('listener',listen)
    path=base/'listener/audio';path.mkdir(exist_ok=True,parents=True)
    allowed={f for r in j['reels']for f in r['files']}
    for f in allowed:
        dest=path/f;audio=base/'input/audio'/f
        if not dest.is_file()or sha(dest)!=sha(audio):shutil.copyfile(audio,dest)
    ensure(allowed=={f.name for f in path.iterdir()},('listener file list',t))
    txt(base/'listener/readme.md','''# 独立首听

完整解压后打开 index.html。每位听者独立使用一份副本。逐卷记录动作、是否确定以及卷内声音证据。切勿在封存前查看参考位置、对照声音和他人记录。无需提交成品 WAV。碰到听不准的地方，保留能确定的动作并选择有争议。提交首听 JSON 后由保管人留存原件。

若要中途退出，先备份进度。恢复时选择同一版本的进度文件。仅供获准的本地评测与复核。不得上传音频、训练或转发，公开再分发授权待核。
''')

INTRO={
'r01':'先听批注指向的变化，再看原 take 批注与邻近演奏记录。批注可能描述早先草稿，不要求认定现有混音有错。',
'r02':'优先听原唱。配套伴奏与配平差值仅辅助定位，差值还含编码、混音和空间差异。音级必须靠人耳确认。两段弱证据保留为可选。',
'r03':'先听原卷数拍，再切到工程耳返复听。普通四拍整卷没有提示。遇到合理的二倍速或不同分组，请记录可操作的替代解。',
'r04':'复核分谱中每组搓碟在原混音里的可听性。特别留意与镲、喊声和白噪重叠的段落，不能因分谱有音符就判定一定听得见。',
'r05':'按镜头内同步帧倒推源入点。另听完整八十秒回放，检查两次回应、词头和尾音。音符间隙仅是筛查线索。',
'r06':'可在同一位置切换单听、原合听与按工单压低的回放。文件角色沿用真实存档名。串音和分离残留必须靠实际试听判断。',
'r07':'研究保留题。分离后追踪乐句的脚本已超过预设分数线。仅供比较和改题，不列入推荐试跑。'}
ALERT={
'r01':{'a01':'批注指这一段内部的高音。先找段首，再判断能否唯一定位。','a05':'批注比邻近双音起点略晚，须确认两者是否指同一演奏变化。'},
'r02':{'a06':'88 击的长段中，第 25 击的独立声部频谱支持偏弱。若听到断组，须重新核定入句与收句。','a01':'第二段末击的独立声部频谱支撑弱，已豁免整段。第一段末击仅约 77 ms，也请重点复听。','a04':'第二段末音有约两秒持续。请试听整个长音，留意初始滑动与稳定后的独立声部。','a07':'第一段首击的伴唱支撑弱，已豁免整段。请分辨后面同起的主唱与伴唱。'},
'r03':{'a03':'2/4 后恢复 4/4。不能从工程零点沿用每四拍一格。','a08':'原有 3/4 后，从每分钟 82.5 个四分拍改为 165。重点听人声弱起与鼓组落点。','a17':'特别小节首拍是延音。须从保持音、弱起和接回点推算，必要时撤下该卷。','a16':'钢琴和低弦处有自由速度。特别留意慢拍及一拍内的装饰音。'},
'r04':{'a02':'末组和第二组在分谱中都有 36 个起音。旧卷曾把末组排除，独立首听后再比较两处。','a06':'最短一组仅约 0.62 秒，重点核实动作是否足以区别于噪声。'},
'r05':{'a03':'镜头尾端在两组人声之间。前一组收住约 202 ms，后一组约 190 ms 后进入，须复听有无断词。','a11':'两组人声回应各六击，必须听到第二组自然结束。','a07':'最高钢琴音之后保留中音区小尾巴，复查第一版落版。','a12':'复听十六音上行的最后一粒与邻近铃音的区别。','a10':'复查主奏最后一轮与尾响完整性。','a06':'低音萨克斯首次回答与后续相似回答要区分。'},
'r06':{'a04':'h8 的钢琴在合听中偏弱。先对照单路，再听压低前后的整体。检查降音的八击和恢复后的长音。','a05':'h9 双线进入时，重点核实键盘组在合听里是否可辨。','a09':'h17 两组分解的低音与钢琴重叠。复听吉他单路是否能稳定定位。','a03':'第一个反复高音前有轻微扫弦。核对键盘重返和高音串的边界。','a06':'核对低根音变化和领奏最高音。'}} 

def review(base,j):
    t=j['task'];p=base/'private'
    check=read(p/'source_check.json')
    led=read(p/'ledger.json')
    ref=read(p/'reference.json')
    sources={k:{n:v[n]for n in ('project','rpp_sha256','media','audio_sha256','media_offset','start_s')}for k,v in led['projects'].items()}
    previews=read(p/'audition.json')
    for r in previews:
        if t=='r03'and r in ref['context']:
            previews[r]['negative']=[dict(name='原段落标记 '+m['name'],time=m['t']-sources[r]['start_s'])for m in ref['context'][r]['sections']]
        if t=='r02' and not any(g['roll']==r for g in ref['targets']):
            previews[r]['negative']=[dict(name='齐唱或八度候选',time=ev[0]['on']-sources[r]['start_s'])for ev in ref['context'][r]['unison_samples'][:2]]
    rows=[]
    for g in ref['targets']:
        k=g['id'];r=g['roll'];v=g['values'];extra='';h=g['witness']
        if t=='r01':
            c=next(c for c in j['cards']if c['id']==k)
            description='「'+c['memo']+'」　'+c['cue']
            times=[('批注',v['time'])]
        if t=='r02':
            description='连续 '+str(g['count'])+' 击异音级伴唱。'
            times=[('接入',v['start']),('末击',v['last']),('收音',v['end'])]
            scale='C C♯ D E♭ E F F♯ G A♭ A B♭ B'.split()
            fmt=lambda y:' / '.join(scale[x] for x in y)
            extra='主唱 '+fmt(v['lead'])+'　伴唱 '+' / '.join(fmt(z)for z in v['harmony_options'])
        if t=='r03':
            description=j['cues'][int(r[1:])-1]
            times=[(str(v['beats'])+'/4',v['begin']),('恢复四拍',v['down']),('下一小节',v['next'])]
            z=previews[r]['signals'][k]
            extra=f"每分钟四分拍数　{z['first_bpm']} → {z['second_bpm']}"
        if t=='r04':
            description='连续搓碟动作　'+str(len(h))+' 个分谱起音'
            times=[('推拉开始',v['start']),('直接声结束',v['end'])]
            extra=f"按工单摘取 {v['start']-.20:.3f} – {v['end']+.20:.3f} s"
        if t=='r05':
            slot=next(i for i in j['pictures']if i['id']==k)
            description=slot['description']
            left=v['anchor']-slot['sync_frame']/25
            times=[('源入',left),('同步',v['anchor']),('源出',left+slot['frames']/25)]
            extra=f"成片首帧 {slot['frame']}　同步 +{slot['sync_frame']} 帧　长度 {slot['frames']} 帧"
        if t=='r06':
            it=next(i for i in j['hands']if i['id']==k)
            description=it['name']+'　'+it['bus']+' '+v['stem']+'\n'+it['start']+' '+it['end']
            times=[('让位',v['start']),('交还',v['end'])]
        if t=='r07':
            description='\n'.join(next(q['shots']for q in j['tails']if q['roll']==r))
            times=[(name,value)for name,value in v.items()]
            lo=max(v['release']+.4,v['cut4']+.18,v['coda']+.12)
            extra=f'开麦允许窗 {lo:.3f} – {lo+.8:.3f} s'
        rows.append(g|dict(description=description,extra=extra,times=times))
    payload=dict(job=j,clips=previews,source=sources,refs=rows,lines={q['roll']:q['raw_lines']for q in check['reels']},
        alerts=ALERT.get(t,{}),general=INTRO[t],assembly=t in ('r01','r04','r05'))
    txt(p/'index.html',shell('review.html',t.upper()+' · 证据复核',payload))
    txt(p/'judge.template.html',src('judge.html').replace('@@CSS@@',src('style.css')))
if __name__=='__main__':
    for t in TITLES:
        if len(sys.argv)>1 and t not in sys.argv:continue
        base=ROOT/'tasks'/t;j=read(base/'input/job.json')
        desk(base,j);review(base,j)
        print(t,'ready')
    locks()

