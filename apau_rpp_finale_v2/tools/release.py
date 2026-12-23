"""Write the custodian's landing page, measured status, evidence index and per-task handoffs."""
from source import ROOT,read,write,sha,ensure,csvfile,np,sf,Path,json,csv,collections
from package import archive
from plans import TITLES
import html,sys,platform,importlib.metadata as md
def txt(p,s):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(s.strip()+'\n','utf8')
def text(p):return (ROOT/p).read_text('utf-8-sig')
def clock(x):return '%d:%02d'%(x//60,x%60)
def n(x):return ('%.2f'%x if x!=None else '—')
def m(t):return 'dist/hold/' if t=='r07' else 'dist/'
INFO={
'r01':('审听索引','原带有变动，把六条旧批注放回对应的乐句。','六条文字和原位置来自工程 TKM 批注。新增检索提示将批注意图与附近的演奏记录关联。','首听人能否根据声音和提示独立定位。k1 的批注与双音起点略有偏差。k6 指段内部的保持音，需定位到段首。旧意见不证明现版仍有缺陷。','试听四秒摘录中的前后变化。若同一描述能稳定指向多个位置，承认合理替代或改写提示。'),
'r02':('舞台返送','持续分声部的首末两击，给和声歌手送双音。','六个项目都有原唱、伴奏与两类人声分谱。按同起、异音级和连续性筛查。考虑所有同时起音的异音级伴唱。','a01、a07 各一组弱证据已豁免。优先复核 a01 第一组极短末音、a04 第二组的长尾、a06 第 25 击。残差含串音，不能当作干净人声。','确认六个拟计分段能从原唱听出。主唱音级、和声音级、收音或连续击数无法达成一致时先修订。旁证可辅助复查，不给首听人。'),
'r03':('排练回放','先辨别普通交接，再为变拍小节与归位补点击。','按原始速度图与拍号累计四分拍。十一处真实变拍与十处同曲四拍交接混排，含 2、3、5、6 拍及半速转全速。','a03 核对两拍后接回。a08 核对 82.5 转 165。a16 有自由速度。a17 的首拍是延音，需从前后推算。','允许提出不同分组。必须能说明为什么在原混音中可区分，尤其复核保持音、弱起和变速。若两种听法均能带乐队进入，扩充可接受解或撤卷。当前分配在见过脚本结果后修改。新一轮最高分答卷按旧分配仍有 31.29 分，优先做未参与改题的独立复测。'),
'r04':('修复前保护','保住推拉擦声，把原混音和两端上下文送审。','目标来自独立 SCRATCH 轨。按前次释放至下次起音超过 0.60 秒分组，十二组共 254 个音符。逐采样检查摘录与留量。','a02 旧题的漏标已恢复。a06 含较短的组。关注擦声与镲、噪声、喊声重叠的部分。分谱无法证明混音中一定能听见。','复听每组直接声有没有截断。听不到的组须豁免或撤下。没有选入保护卷的部分不能自动按噪声清除。'),
'r05':('栏目锁画','两版各四十秒，按画面帧锁住十二个演奏动作。','同步物是原工程中的演奏动作。两份锁画表按 25 fps 连续编号，均为新拟工单。检查 24 个切边与原谱主唱、伴唱音符的关系。','第一版的 m4 尾端已移出伴唱，第二版的 m8 在手风琴加速前取点，m10 取上行最高一粒。m6、m12 应分别自然收尾。','逐镜核对乐器身份、同步、歌词完整与余韵。声部名可能只暗示音色。若实际录音另有清晰同步物，须允许有依据的替代。'),
'r06':('现场交接','九段三路伴奏，听清十八次接手和交还。','分组身份取自 CL539058 存档的 guitar、piano、other 文件。交接边界由演奏或收音记录定位。三组相加与全曲分窗校时。','不承诺是录音室干净分轨。先单听再合听，重点听 a03 的高音串、a04 的降音八击及 a09 的两次分解。','验证每次动作在原声中能定位，也要听目标路实际有没有相应内容。若串音或掩蔽使指令无法执行，撤去或改写。'),
'r07':('研究保留','演出尾声的四次切镜和开麦窗口。','原谱给出切镜事件、末次主唱收音与器乐起音。开麦窗由新拟的导播约定计算。','按公开声音分离并追踪末句的多组脚本超过限制。现版仅保留失败证据和复现能力。','暂停交付评阅，只能比较独立首听。重新出题并复测前不恢复。')}
def summarize():
    source=read(ROOT/'review/sources_verified.json')
    overlap=read(ROOT/'review/exposure.json')
    evidence={};dsp_count=0
    for t in TITLES:
        root=ROOT/'tasks'/t
        job=read(root/'input/job.json');ref=read(root/'private/reference.json')
        counts=source['tasks'][t];reuse=overlap['tasks'][t]
        modes={};digests=set();dsp=[]
        for mode in ('raw','separated'):
            if t=='r06' and mode=='separated':continue
            folder=ROOT/'review/controls'/mode/t
            data=read(folder/'overview.json')
            ensure(data['public_archive']==sha(archive('input',t)),'stale public controls '+t)
            with (folder/'matrix.csv').open(encoding='utf-8-sig')as f:rows=list(csv.DictReader(f))
            ensure(all(float(x['gross'])==float(x['final'])for x in rows),'gate affected valid controls')
            dsp.extend([x for x in rows if x['type']=='dsp'])
            digests.update(x['decision']for x in rows if x['type']=='dsp')
            modes[mode]=dict(variants=data['proposals']['dsp'],max_dsp=data['best']['dsp']['gross'],
                winning_name=data['best']['dsp']['name'],exceed=data['dsp_exceed'],trials=data['proposals'],
                end_to_end=len(data['end_to_end']))
        main=max(float(x['gross'])for x in dsp)
        alternatives=[dict(family='dsp',mode=k,label=q['winning_name'],score=q['max_dsp'])for k,q in modes.items()]
        filters={}
        if t in ('r02','r03'):
            for k in modes:
                f=read(ROOT/f'review/reel_tests/{t}_{k}.json')
                ensure(f['public_archive']==sha(archive('input',t)) and f['route']==k and f['task']==t and
                       f['best_gross']==f['best_final']==f['actual_check']['program_gross_norm'],'stale filter test')
                filters[k]={n:f[n]for n in ['filters','distinct_masks','proposals','combinations','best_name','best_rule','best_gross','best_final','over_30','auc','winning_wave']}
                alternatives.append(dict(family='filtered',mode=k,label=f['best_name']+' + '+f['best_rule'],score=f['best_gross']))
        top=max(alternatives,key=lambda v:v['score'])
        best=top['score']
        above=sum(q['exceed']for q in modes.values())+sum(q['over_30']for q in filters.values())
        ensure((above>0)==(t=='r07'),('revisit pilot',t))
        if not above:dsp_count+=len(digests)
        raw=read(ROOT/'review/controls/raw'/t/'overview.json')
        q=dict(id=t,title=job['title'],category=INFO[t][0],brief=INFO[t][1],status='HOLD_DIAGNOSTIC' if above else 'LOCAL_PILOT_ONLY',
            duration_s=sum(x['duration']for x in job['reels']),work_count=len(reuse['projects']),
            mandatory=sum(not q.get('optional')for q in ref['targets']),optional=sum(bool(q.get('optional'))for q in ref['targets']),
            **counts,known_overlap_s=reuse['overlap_reel_seconds'],known_overlap_reels=reuse['affected_reels'],
            program_gross_norm=best,program_final_norm=best,tested_dsp_rows=len(dsp),distinct_dsp_answers=len(digests),
            max_unfiltered=main,filter_tests=filters,filter_combinations=sum(z['combinations']for z in filters.values()),
            best=top,dsp_above_limit=above,random=raw['distribution'],paper=raw['best']['paper']['gross'],modes=modes,
            question_sha256=sha(archive('input',t)),formal_score=None,confirmed_human_reference=False,
            roles={role:m(t)+role+'/'+t+'.zip'for role in ('input','listener','evaluator')})
        evidence[t]=q
    regs=read(ROOT/'review/regression.json');flow=read(ROOT/'review/workflow.json')
    def aggregate(active,tag):
        fields=['duration_s','reels','verified_files','mandatory','optional','targets','note_or_marker_records','frames_inspected','distinct_dsp_answers','tested_dsp_rows','filter_combinations']
        sel=[evidence[t]for t in active]
        return dict(**{f:sum(x[f]for x in sel)for f in fields},max_abs_pcm_error=max(x['max_abs_error']for x in sel),exposure=overlap[tag])
    review=ROOT/'review'
    data=dict(version='2.0-local',built='2026-12-23',eligible_for_internal_listening=[t for t in TITLES if t!='r07'],
        hold=['r07'],public_release=False,unseen_claim=False,training_allowed=False,external_uploads_this_revision=False,
        independent_listening='PENDING',reference_confirmation='PENDING',submission_review='PENDING',arbitration='WHEN_DISPUTED',
        independent_code_only_model='PENDING',human_difficulty='PENDING',copyright_clearance='PENDING',human_records=0,
        measured_limits=dict(program_gross_norm=35,program_final_norm=30,applies_to='observed diagnostic proposals only'),
        pilot=aggregate([t for t in TITLES if t!='r07'],'pilot'),including_hold=aggregate(TITLES,'all'),tasks=evidence,
        regression=regs['count'],workflow_tests=flow['count'],source_check=source['status'],formal_scores=0,
        package_verification='review/packages_verified.json',browser_verification='review/browser_checks.json',
        review_priority=['r01','r04','r03'],modified_after_observing_results=['r02','r03','r05','r06','r07'],
        score_allocation_warning='R03: the strongest new filtered submission scores 31.29252 under the previous anchor-heavy allocation. Retest independently.',
        additional_evidence=dict(versions='review/versions.json',pcm='review/pcm_verified.json',all_proposals='review/matrices_verified.json',
            listening_checks='review/listen_checks.json',priority='review/priority.html',rebuild='review/rebuilt.json',tolerance='review/windows.json',sensitivity='review/sensitivity.json',release_check='review/final_checks.json'))
    write(ROOT/'release_status.json',data)
    return data
def homepage(data):
    pilot=data['pilot'];rows=[]
    for t,v in data['tasks'].items():
        name=html.escape(v['title']);score=n(v['program_gross_norm']);key=t.upper()
        path='tasks/'+t+'/'
        menu=''.join(f'<a href="{path}{role}/index.html" class="{css}">{label}</a>'for role,label,css in
         [('input','答题','start'),('listener','独立首听',''),('private','证据复核','')])
        rows.append(f"""<article class="line" id="{t}"><div class="code">{key}</div>
         <div><h3><a href="{path}input/index.html">{name}</a></h3><p class="muted">{v['brief']}</p></div>
         <div class="tot muted">{v['reels']} 卷　{clock(v['duration_s'])}<br> {v['category']}</div>
         <div class="rating"><div class="score">{score}<span class="rail"><em style="width:{2*float(score):.2f}%"></em></span></div><div class="muted">定向脚本最高</div></div>
         <div class="links">{menu}<a href="docs/prompts/{t}.html">题面</a></div></article>""")
    track,s=sf.read(ROOT/'tasks/r03/input/audio/a03.wav',always_2d=True)
    a=np.max(abs(track.reshape(-1,960)),axis=1)
    a=np.minimum(255,np.round(a/np.quantile(a,.995)*250)).astype('uint8')
    pulses=next(x['pulse_times']for x in read(ROOT/'tasks/r03/private/reference.json')['targets']if x['id']=='a03')
    fill=dict(CSS=text('shared/style.css'),TIME=clock(pilot['duration_s']),REELS=pilot['reels'],PROJECTS=pilot['exposure']['projects'],
        HOLD=n(data['tasks']['r07']['program_gross_norm']),RESEARCH=rows[-1],ROWS='\n'.join(rows[:-1]),
        PEAKS=json.dumps(a.tolist()),PULSES=json.dumps(pulses))
    out=text('shared/home.html')
    for k,v in fill.items():out=out.replace('@@'+k+'@@',str(v))
    ensure('@@'not in out,'unknown home marker')
    txt(ROOT/'index.html',out)

def taskdocs(data):
    for t,v in data['tasks'].items():
        caption,short,source,focus,decision=INFO[t]
        root=ROOT/'tasks'/t
        job=read(root/'input/job.json');key=t.upper()
        best=v['best']
        filter_note=f"常规最高 {n(v['max_unfiltered'])}。另用文件属性"+('和口令特征' if t=='r03' else '')+f"筛选各卷，复算 {v['filter_combinations']:,} 种组合，含相同决策。"if v['filter_combinations']else''
        hold=t=='r07'
        state='已撤下，仅供内部研究。禁止正式计分。'if hold else '仅供内部试听。尚无独立首听记录、专家核定或正式成绩。'
        notice='本题停止在程序诊断阶段。允许运行 compare 比对首听，禁止进入交付签核。'if hold else text('docs/签核操作.md')
        roles=(f'现有 {v["dsp_above_limit"]} 组音频分析策略超线。'if hold else '本轮实测音频分析策略均在程序双线内。')
        more=''
        if t in ('r02','r03'):more+=' 筛选组合和反例见 evidence/filters 与 evidence/previous/sensitivity.json。'
        if t=='r02':more+=' 逐击和声与段落摘要见 evidence/harmony_hits.csv 和 evidence/harmony_phrases.csv。'
        if t=='r06':more+=' 三种衰减的实测变化见 evidence/stem_actions.csv。'
        proof='、'.join(v['known_overlap_reels'])or'未查到'
        md=f"""# {key}　{v['title']}

**评阅保管人专用。{state}** 完整包内包含源位置与评分材料。只可在获准范围本地使用。原录音公开再分发权限未核，禁训练。

{short} 本题有 {v['reels']} 卷、{v['verified_files']} 个输入 WAV，实际时长按同时播放的分组只计一次，共 {clock(v['duration_s'])}。交付文件为 {job['wav']}、answer.json 和 notes.md。

- [答题工作台](input/index.html)　[完整题面](input/prompt.md)　[机读工单](input/job.json)
- [保管人对照页](private/index.html)　[逐项证据](private/source_events.csv)　[独立程序复算](private/source_check.json)
- [工程与取材记录](private/ledger.json)　[参考事件](private/reference.json)　[评分规则](private/rubric.json)　[豁免表](private/optional_events.csv)

## 取材和判分

{source} 共 {v['mandatory']} 个拟计分动作、{v['optional']} 个可选动作，涉及 {v['work_count']} 个工程。当前判据是可回查的工程事件。实听是否支持强制计分，需要另行确认。工单给出的岗位要求是本次设计条件。

**优先听什么**　{focus}

**什么情况下返工**　{decision}

和旧 PE 系列考生输入使用过相同录音区间的卷有 {proof}。重叠约 {v['known_overlap_s']:.2f} 秒。不能据此宣称是未见题。

## 实测范围

{roles} 常规音频分析共 {v['tested_dsp_rows']} 行，按决策清单去重后 {v['distinct_dsp_answers']} 种。{filter_note}定向脚本最高毛分及净分均为 {n(best['score'])}，来自 `{best['label']}`。同一程序刻度下，1,000 次随机作答均值 {n(v['random']['mean'])}，最高 {n(v['random']['max'])}。程序满分折合为总分 80。正式总分还需人工评阅。脚本作者见过题，成绩不能代表独立模型实测。

压缩包的 evidence 子目录存放成绩矩阵、最高分清单、测试记录和复算工具。其他存档版本和容差复核见 evidence/versions.csv 和 evidence/windows.json。{more}私有区的 fixture 和 alternate.json 只用于程序验证。不得将机械导出当作专家交付。程序项可同时接受不同合规的时刻、判法或音频参数，以题面为准。

{notice}

## 对单题压缩包做离线自测

解压评阅 ZIP，在根目录运行以下命令。前两行只用 Python 3.11、NumPy 和 SoundFile。全流程状态测试只写临时目录，不留下任何签核。
 
~~~text
python evidence/recheck.py --all
python evidence/tests/run.py .
python evidence/tests/workflow.py .
~~~

若持有项目原始素材库，可加装 SciPy 后复核时间、音符、工程与录音取材。替换下行中的素材库实际路径。原库、完整音乐与模型权重均不随包分发。

~~~text
python evidence/source_rules.py --one . --library ../apau_rpp_library
~~~

如需仅靠本题输入重跑基础音频分析，另需 SciPy。下面的命令只生成决策，程序分需随后另算。模型分离路线详见项目级复核与重建文档。

~~~text
python -I evidence/tools/controls_public.py input proposals.json
~~~
"""
        txt(root/'README.md',md)
def numbers(data):
    keys=['id','title','status','work_count','duration_s','reels','verified_files','mandatory','optional','tested_dsp_rows',
       'distinct_dsp_answers','max_unfiltered','filter_combinations','program_gross_norm','program_final_norm','dsp_above_limit','known_overlap_s','formal_score']
    csvfile(ROOT/'review/results.csv',[{k:v[k]for k in keys}|dict(average_guess=v['random']['mean'],highest_guess=v['random']['max'],
        winning_method=v['best']['label'],winning_route=v['best']['mode'],raw_audio=v['modes']['raw']['max_dsp'],with_separation=v['modes'].get('separated',{}).get('max_dsp'))
        for v in data['tasks'].values()])
    checks=[]
    for t,v in data['tasks'].items():
        job=read(ROOT/'tasks'/t/'input/job.json')
        ledger=read(ROOT/'tasks'/t/'private/ledger.json')
        for r in job['reels']:
            k=r['id'];p=ledger['projects'][k]
            checks.append(dict(task=t,reel=k,project=p['project'],project_sha256=p['rpp_sha256'],entry_start=p['start_s'],
                duration_s=r['duration'],used_region_in_PE=k in v['known_overlap_reels'],active=t!='r07'))
    csvfile(ROOT/'review/works.csv',checks)
def main():
    data=summarize();homepage(data);taskdocs(data);numbers(data)
    print('ready',data['pilot']['targets'],data['pilot']['reels'],data['pilot']['duration_s'])
if __name__=='__main__':main()
