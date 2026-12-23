"""Produce the local timing viewer without changing any distributed task."""
from source import ROOT, read, sha, ensure, json, csv
from pathlib import Path
HERE=ROOT/'review/timing'
def as_rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

NOTES={
'r01-a03':'同卷有两张批注。先找笛状音型仍在时的底鼓，再找短句让开后的主音。电平曲线另有较强的前一落点。',
'r02-a11':'一整段有独立伴唱。先用原唱判断起唱，再到证据页切换配套伴奏。只追音量容易跟上另一处脉冲。',
'r03-a02':'这是普通四拍对照。起音和音级的最佳位置差了一段时间。听交接时重音是否仍然符合连续四拍。',
'r03-a05':'普通四拍对照。电平的远处峰值高，建议用小提琴收住后交给钢琴与低弦的地方核对。',
'r03-a07':'请完整数过三拍小节。电平在提前约 315 毫秒的地方也能对上，不能直接据此移动小节线。',
'r03-a17':'第一拍有延音。频谱变化在提前 315 毫秒与滞后 25 毫秒处几乎一样强。交接之前的五拍能否独立听出，决定这个位置能不能用。',
'r03-a20':'分谱从六拍回到四拍。频谱的最强峰与近处的峰相隔 480 毫秒。请听主唱和铺底的交接，向前数完六拍再判断。',
'r05-a07':'落版后声音趋于稀疏，后半卷起音格不够单算。检查钢琴亮音和自然尾响。',
'r05-a11':'两组回应的六个音在分谱上逐个相同。全卷音级轮廓的峰值在 140 毫秒处。逐句听首字和收尾，勿整体平移镜头。'}
def main():
    verified=read(HERE/'verified.json')
    result=read(HERE/'results.json')
    profiles=read(HERE/'profiles.json')
    cues=read(HERE/'responses.json')
    ensure(verified['status']=='PASS_TIMING_FILES_AND_SHIFT_TESTS',verified['status'])
    for n,h in (result['files']|verified['files_sha256']).items():ensure(sha(HERE/n)==h,n)
    rms={r['task']+'-'+r['roll']:r for r in as_rows(HERE/'level_check.csv')}
    table=as_rows(HERE/'rolls.csv')
    priorities=read(ROOT/'review/priority_verified.json')['checked']
    items={}
    for t in sorted(set(r['task']for r in table)):
        base=ROOT/'tasks'/t
        job=read(base/'input/job.json')
        private=base/'private'
        projects=read(private/'ledger.json')
        aud=read(private/'audition.json')
        check=read(private/'source_check.json')
        for reel in job['reels']:
            key=reel['id']
            slug=t+'-'+key
            layers={}
            for row in table:
                if (row['task'],row['roll'])!=(t,key):continue
                layer=row['portion']
                layers[layer]=profiles[slug+'-'+layer]
            v=rms[slug]
            note=NOTES.get(slug)
            locations=[]
            labels={'time':'批注','start':'开始','end':'结束','down':'归位','begin':'变拍','next':'下一小节','last':'末击','anchor':'同步'}
            for a in next(z for z in check['reels'] if z['roll']==key)['events']:
                for k,sec in a['values'].items():
                    if k in labels:locations.append([a['id']+' '+labels[k],sec])
            if slug=='r05-a11':locations.append(['第二次回应',cues['groups'][1]['onset']])
            loc=projects['projects'][key]
            url=(private/aud[key]['clips'][0]['path']).resolve()
            ensure(url.exists() and url.is_relative_to(base),url)
            stems={r['role']:'../../tasks/'+t+'/input/audio/'+r['output'] for r in projects['audio'] if r['roll']==key and r['role'] in ('guitar','piano')}
            priority=next((t+'-'+v['id'] for v in priorities if v['task']==t and v['reel']==key),None)
            items[slug]=dict(task=t,roll=key,title=job['title'],t0=loc['start_s'],duration=reel['duration'],stems=stems,priority=priority,
                             original='../../'+url.relative_to(ROOT).as_posix(),project=loc['project'],cue=note,
                             positions=sorted(locations,key=lambda v:v[1]),levels=[int(v['rms_near_ms']),int(v['rms_peak_ms'])],
                             data=layers)
    ensure(len(items)==64 and sum(len(x['data']) for x in items.values())==99,'timing viewer')
    payload=json.dumps(dict(items=items,responses=cues),ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<','\\u003c')
    text=(ROOT/'shared/timing.html').read_text('utf-8-sig')
    text=text.replace('@@STYLE@@',(ROOT/'shared/style.css').read_text('utf-8-sig')).replace('@@PAYLOAD@@',payload)
    (HERE/'index.html').write_bytes(text.encode('utf-8'))
    print('Rendered timing evidence for',len(items),'reels')
if __name__=='__main__':main()
