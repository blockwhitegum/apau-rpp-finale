"""Second, read-only derivation. No imports from the builder, configuration, or evaluator.
Reopen every referenced RPP, reparse the selected tracks as integral event streams, use
decimal seconds and a forward walk over breakpoints. Check the PCM against source audio.
The checks validate the recorded arrangement, not what listeners can hear.
"""
from pathlib import Path
from decimal import Decimal as D, getcontext
from functools import lru_cache
from collections import defaultdict,Counter
import argparse, hashlib, csv, json, re, os, math
import numpy as np
import soundfile as sf
from scipy import signal
getcontext().prec=36
root=Path(__file__).resolve().parents[1]
lib=Path(os.environ.get('RPP_LIBRARY',root.parent/'apau_rpp_library')).resolve()
def load(p):return json.loads(p.read_text('utf-8-sig'))
def verify(v,what):
    if not v:raise RuntimeError(repr(what))
@lru_cache(maxsize=256)
def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def save(path,items):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(items,ensure_ascii=False,indent=2,allow_nan=False)+'\n','utf8')
def close(x,y,desc='time'):
    verify(abs(float(x)-float(y))<.000002,(desc,x,y))
def get(lines,a,b,k):
    for j in range(a,b):
        if lines[j].startswith(k+' '):return lines[j][len(k)+1:].strip()
    raise RuntimeError((a,b,k))

class Session:
    def __init__(self,p):
        lines=self.lines=['']+p.read_text('utf8').splitlines()
        self.identity=p.relative_to(lib).as_posix()
        self.t=[]
        s=lines.index('  <TEMPOENVEX')
        end=lines.index('  >',s)
        for i in range(s,end):
            if lines[i].startswith('    PT '):
                w=lines[i].split()
                verify(w[3]=='1' and D(w[2])>0,'non-step tempo')
                self.t.append((D(w[1]),D(w[2]),int(w[4])if len(w)>4 else 0,i))
        verify(self.t and self.t[0][0]==0,p)
        self.cached={}
        self.meter=[(float(time),flag%65536,flag//65536,line)for time,rate,flag,line in self.t if flag]
        self.tracks={}
        self.media=[]
        self.items={}
        self.captions={}
        track=None
        for i,line in enumerate(lines):
            if line.startswith('  <TRACK '):
                track=i
                self.tracks[i]=dict(name=get(lines,i,lines.index('  >',i),'    NAME').strip('"'),mute=int(get(lines,i,lines.index('  >',i),'    MUTESOLO').split()[0]))
            if line.startswith('    <ITEM'):
                stop=lines.index('    >',i)
                def val(k):return D(get(lines,i,stop,'      '+k).split()[0])
                data=dict(track=track,i=i,stop=stop,pos=val('POSITION'),offs=val('SOFFS'),rate=val('PLAYRATE'),
                          length=val('LENGTH'),mute=int(val('MUTE')),loop=int(val('LOOP')))
                src=next((m for m in range(i,stop)if lines[m].startswith('      <SOURCE ')),None)
                if not src:continue
                kind=lines[src].split()[1]
                data.update(src=src,kind=kind)
                self.items[i]=data
                if kind in ('MP3','WAVE'):
                    j=next(n for n in range(src,stop)if lines[n].startswith('        FILE '))
                    name=lines[j].split('FILE ',1)[1].strip().split('"')
                    self.media.append((j,i,(name[1]if len(name)>1 else name[0]).replace('\\','/').split('/')[-1]))
                for m in range(i,src):
                    if lines[m].startswith('      TKM '):self.captions[m]=i
    def advance(self,origin,quarters):
        # Integrate *forwards* from the true item origin and stop on the first crossing.
        left=quarters
        for q,(t,bpm,flag,line) in enumerate(self.t):
            until=self.t[q+1][0] if q+1<len(self.t)else D('100000')
            if until<=origin:continue
            dt=(until-origin)*bpm/D(60)
            if left<=dt:return origin+left*D(60)/bpm
            origin=until;left-=dt
        raise RuntimeError('tempo exhausted')
    def match_media(self,data):
        m=data['mapping']
        j,i,name=next(k for k in self.media if k[0]==m['line'])
        src=self.items[i]
        verify(src['rate']==1 and name==Path(data['media']).name,(name,data['media']))
        for key in ['pos','length','soffs']:close(m[key],src[key if key!='soffs'else 'offs'])
        self.offset=src['pos']-src['offs']
        close(self.offset,data['media_offset'])
        verify(len(self.t)==len(data['tempo']),'tempo map length')
        for (s,b,f,line),expected in zip(self.t,data['tempo']):
            close(s,expected['sec']);close(b,expected['bpm'])
            verify(line==expected['line'] and f==expected.get('num',0)+65536*expected.get('den',0),('meter',line))
    def parse_item(self,i):
        if i in self.cached:return self.cached[i]
        src=self.items[i]
        a,stop=src['src'],src['stop']
        lines=self.lines
        verify(src['rate']==1 and not src['mute'] and not self.tracks[src['track']]['mute'] and not src['loop'],('inactive item',i))
        ppq=D(get(lines,a,stop,'        HASDATA').split()[1])
        active=defaultdict(list)
        tick=0
        found={}
        for n in range(a,stop):
            if not re.match(r'^        (?:[Ee]m?|<[Xx]) ',lines[n]):continue
            x=lines[n].split()
            tick+=int(x[1])
            if x[0].lower()!='e' or len(x)<5:continue
            code,pitch,vel=map(lambda b:int(b,16),x[2:5])
            key=code%16,pitch
            if code//16==9 and vel>0:active[key].append((n,tick,vel))
            elif code//16 in (8,9) and active[key]:
                first,start,velocity=active[key].pop(0)
                origin=src['pos']-src['offs']
                on=self.advance(origin,D(start)/ppq)
                off=min(src['pos']+src['length'],self.advance(origin,D(tick)/ppq))
                if on<src['pos']-D('.00001') or on>=src['pos']+src['length']-D('.000001'):continue
                found[first]=dict(on=float(on-self.offset),off=float(off-self.offset),line=first,end_line=n,
                    tick=start,ppq=int(ppq),vel=velocity,pitch=pitch,track=self.tracks[src['track']]['name'])
        verify(not any(active.values()),('unclosed notes',i))
        self.cached[i]=found
        return found
    def by_track(self,rx):
        rows=[]
        for k,it in self.items.items():
            tr=self.tracks[it['track']]
            if tr['mute'] or it['kind']!='MIDI' or it['mute'] or not re.search(rx,tr['name'],re.I):continue
            if not any(re.match('        [Ee] [0-9]+ 9',s)for s in self.lines[it['src']:it['stop']]):continue
            rows.extend(self.parse_item(k).values())
        return sorted(rows,key=lambda v:(v['on'],v['line']))
    def proof(self,w):
        line=w['line']
        if w['type']=='note':
            rec=self.parse_item(w['item'])[line]
            for k in ['pitch','vel','end_line','tick','track']:verify(rec[k]==w[k],(k,line,rec[k],w[k]))
            for k in ['on','off']:close(rec[k],w[k],(self.identity,line,k))
            return rec
        if w['type']=='tempo':
            s,n,d,_=next(row for row in self.meter if row[3]==line)
            close(s,w['sec'])
            verify((n,d)==(w['num'],w['den']),line)
            return dict(on=s-float(self.offset),num=n)
        verify(w['type']=='take' and self.captions[line]==w['item'],('TKM',w))
        it=self.items[w['item']]
        words=self.lines[line].strip().rsplit(' ',2)[0].split(maxsplit=2)
        pos=it['pos']+(D(words[1])-it['offs'])/it['rate']-self.offset
        verify(words[2].strip('"')==w['text'] and self.tracks[it['track']]['name']==w['track'],('memo',line))
        close(pos,w['t'])
        return dict(on=float(pos),text=w['text'])
@lru_cache(maxsize=4)
def session(path):return Session(path)

def musical_checks(task,s,r,a,b,targets,extracts):
    """Independently identify score landmarks without accepting a preselected line number."""
    if task not in ['r05','r06']:return {}
    def channel(rx):return [w for w in s.by_track(rx)if a<=w['on']<b]
    def highest(ns):return max(ns,key=lambda x:x['pitch'])
    def lowest(ns):return min(ns,key=lambda x:x['pitch'])
    def steps(voices):return [v['pitch']for v in voices]
    def rising(seq):return all(h<k for h,k in zip(seq,seq[1:]))
    def one_peak(ns,p):return steps(ns).count(p['pitch'])==1
    def keep(ns):
        for n in ns:
            for key in ('line','end_line'):extracts[n[key]]=s.lines[n[key]].strip()
    def same(id,*rows):
        g=next(g for g in targets if g['id']==id)
        verify([w['line']for w in rows]==[q['line']for q in g['witness'][:len(rows)]],('wrong landmark',r,id))
        keep(rows)
    if task=='r05':
        name=targets[0]['id']
        if name=='m1':
            z=channel('CONCERT BD');same(name,z[0]);keep(z[:8])
            verify(len(z)>=6 and z[0]['on']==z[1]['on'],'bass drum layers')
        if name=='m2':
            z=channel('HIGH STRING')
            same(name,lowest(z[:2]));keep(z[:4])
            verify(abs(z[1]['on']-z[0]['on'])<.06 and abs(z[0]['pitch']-z[1]['pitch'])==12,'upper octave')
        if name=='m3':
            z=channel('STEEL DRUMS')
            hit=next(q for q in channel('^B09-MELODY$') if abs(q['on']-z[0]['on'])<.06)
            same(name,z[0]);keep([hit]+z[:4])
        if name=='m4':
            z=channel('LASERGUN');same(name,z[0]);keep(z[:11])
            verify(len(z)>=6 and z[5]['on']-z[0]['on']<.8,'fx run')
        if name=='m5':
            z=channel('^B09-MELODY$')
            cuts=[n+1 for n,(i,j)in enumerate(zip(z,z[1:]))if j['on']-i['off']>2]
            verify(cuts[-2:]==[len(z)-12,len(z)-6],('responses',cuts,len(z)))
            same(name,z[-12]);keep(z[-12:])
            verify(steps(z[-12:-6])==steps(z[-6:]),'responses not identical in pitch')
            verify(z[-1]['off']<targets[0]['source_edges'][1],'lost reply')
        if name=='m6':
            keys=channel('PIANO')
            hi=highest(keys)
            rolls=channel('CYM ROLL')
            verify(one_peak(keys,hi) and hi!=keys[-1] and abs(rolls[-1]['on']-hi['on'])<.10,'outro piano')
            same(name,hi);keep(rolls[-4:]+keys[-9:])
        if name=='m7':
            harp=channel('^C02-HARP$');drum=channel('TIMPANI')
            verify(len(harp)==9 and rising(steps(harp)) and abs(harp[0]['on']-drum[2]['on'])<.015,'timps under harp')
            same(name,harp[0]);keep(harp+drum[:5])
        if name=='m8':
            z=channel('ACCORDIAN')
            ticks=[z[i]['on']for i in range(0,len(z),3)]
            gaps=[b-a for a,b in zip(ticks,ticks[1:])]
            verify(len(z)==36 and max(gaps[:4])-min(gaps[:4])<.01 and max(gaps[4:])<.61*gaps[0],'downward chords')
            verify(rising(steps(z[::3])[::-1]),'descending upper line')
            same(name,z[12]);keep(z)
        if name=='m9':
            z=channel('BARITONE SAX');x=channel('TENOR SAX')
            verify(x[0]['pitch']==x[1]['pitch']>z[1]['pitch']>z[0]['pitch']and x[1]['on']<z[0]['on']<x[2]['on'],'two saxophones')
            same(name,z[0]);keep(x[:3]+z[:3])
        if name=='m10':
            z=channel('^B13-HARP$')
            verify(len(z)==16 and rising(steps(z))and z[-1]['pitch']-z[0]['pitch']>36,'ascending harp')
            same(name,z[-1]);keep(z+channel('ANALOG BELL')[:16])
        if name=='m11':
            z=channel('^A13-EG SOLO 1$');u=highest(z)
            verify(steps(z).count(u['pitch'])==2 and any(w['pitch']==u['pitch']-12 and abs(w['on']-u['on'])<.01 for w in z),'first octave')
            same(name,u);keep(z+channel('^A14-EG SOLO 2$'))
        if name=='m12':
            z=channel('^A15-LEAD$');q=highest(z)
            verify(one_peak(z,q) and z[z.index(q)-1]['pitch']==z[z.index(q)+1]['pitch']==q['pitch']-2,'last lead turn')
            same(name,q);keep(z[-20:])
        return dict(identified_by_musical_rule=name)
    solo=channel('^A09  E.G SOLO 1$')
    high=channel('^A01  E.G SOLO 2$')
    piano=channel('PIANO')
    ids=[g['id']for g in targets]
    def root_after(t):
        lo=[q for q in piano if q['pitch']<48 and q['on']>=t-.00001]
        down=next(q for q in lo[1:]if q['pitch']<lo[0]['pitch'])
        keep(lo[:lo.index(down)+1])
        return down
    if r=='a01':
        pos=next(i for i,n in enumerate(high) if n['off']-n['on']>.8)
        verify(high[pos+1]['pitch']<high[pos]['pitch'],'upper descent')
        same('h1',high[0],high[pos+1]);same('h2',high[pos+1],high[-1]);keep(high)
    if r=='a02':
        verify(solo[2]['on']-solo[1]['off']>.8 and solo[0]['pitch']>solo[1]['pitch'] and
               solo[1]['off']-solo[1]['on']>solo[0]['off']-solo[0]['on'],'two-note answer')
        same('h3',solo[0],solo[1]);same('h4',solo[2],root_after(solo[2]['on']))
    if r=='a03':
        start=next(i for i in range(len(solo)-16)if len(set(steps(solo[i:i+17])))==1)
        run=solo[start:start+17]
        intervals=[q['on']-p['on'] for p,q in zip(run,run[1:])]
        verify(max(intervals)-min(intervals)<.012,'regular pulse')
        same('h5',piano[0],run[0]);same('h6',run[0],run[-1]);keep(run)
    if r=='a04':
        drop=next(i for i,u in enumerate(solo)if u['pitch']<solo[0]['pitch'])
        rise=drop+8
        verify(len(set(steps(solo[drop:rise])))==1 and solo[rise]['pitch']==solo[0]['pitch'],'repeat 8')
        end=next(i for i in range(rise,len(solo)-1)if solo[i+1]['on']-solo[i]['on']>1.5)
        verify(len(set(steps(solo[rise:end+1])))==1,'held note height')
        same('h7',solo[drop],solo[rise]);same('h8',solo[rise],solo[end]);keep(solo[:end+2])
    if r=='a05':
        h=highest(high)
        verify(one_peak(high,h) and abs(high[-1]['on']-solo[-1]['on'])<.01,'last attack')
        same('h9',high[0],h);same('h10',h,high[-1]);keep(high+[solo[-1]])
    if r=='a06':
        low,high=lowest(solo),highest(solo)
        turn=root_after(low['on'])
        verify(one_peak(solo,high) and low['on']<turn['on']<high['on'],'guitar range')
        same('h11',low,turn);same('h12',turn,high);keep(solo)
    if r=='a07':
        verify(rising(steps(solo[:8])) and solo[8]['pitch']<solo[7]['pitch'],'8 and turn')
        lengths=[v['off']-v['on']for v in solo]
        verify(lengths[12]>1.8*max(lengths[:12]) and abs(solo[23]['on']-high[0]['on'])<.01,'long and repeat')
        same('h13',solo[8],solo[12]);same('h14',solo[12],high[0]);keep(solo[:24]+high[:3])
    if r=='a08':
        turn=len(solo)-7
        verify(rising(steps(solo[turn:])) and max(steps(solo[:turn]))==solo[8]['pitch'] and solo[9]['pitch']==solo[8]['pitch']-1,'local peak and return')
        same('h15',lowest(solo),solo[8]);same('h16',solo[8],solo[turn]);keep(solo)
    if r=='a09':
        left=channel('^A05  E.G L$');pad=channel('^A08  PAD$')
        arp=[left[i:i+5]for i in range(len(left)-4) if rising(steps(left[i:i+5]))and all(.08<v['on']-u['on']<.16 for u,v in zip(left[i:i+4],left[i+1:i+5]))]
        verify(len(arp)==2 and arp[0][0]['pitch']<arp[1][0]['pitch'] and abs(pad[0]['on']-channel('^A06  E.G R$')[0]['on'])<.14,'arpeggio and pad')
        same('h17',arp[0][0],arp[1][0]);same('h18',arp[1][0],pad[0]);keep(arp[0]+arp[1]+pad)
    return dict(identified_by_musical_rule=ids)

def verify_reel(task,j,ref,r,data,ledger):
    path=lib/data['project']
    verify(sha(path)==data['rpp_sha256'] and sha(lib/data['media'])==data['audio_sha256'],data['project'])
    s=session(path)
    s.match_media(data)
    a=data['start_s'];b=a+data['duration_s']
    targets=[g for g in ref['targets'] if g['roll']==r]
    events=[];extracts={}
    for g in targets:
        values=g['values'];w=g['witness']
        rows=[s.proof(u) for u in w]
        def hit(key,i,edge='on'):
            close(values[key],rows[i][edge]-a,(task,r,g['id'],key))
        if task=='r01':
            hit('time',0)
            verify(rows[0]['text']==next(h['memo']for h in j['cards']if h['id']==g['id']),'verbatim')
            verify(abs(rows[0]['on']-rows[1]['on'])<.14,'missing second witness')
        if task=='r02':
            hit('start',0);hit('last',g['count']-1);hit('end',g['count']-1,'off')
            layer=rows[g['count']:]
            for k,i in enumerate([0,g['count']-1]):
                at=rows[i]
                verify(at['pitch']%12==values['lead'][k],'lead pitch')
                vv=sorted({h['pitch']%12 for h in layer if abs(h['on']-at['on'])<=.0600001 and h['pitch']%12!=at['pitch']%12})
                verify(vv==values['harmony_options'][k],('harmony',r,g['id']))
        if task=='r03':
            hit('begin',0);hit('down',1)
            verify(rows[0]['num']==values['beats'] and rows[1]['num']==4,'meter')
            for i,pos in enumerate(g['pulse_times']):
                q=s.advance(D(str(w[0]['sec'])),D(i))-s.offset-D(str(a))
                close(q,pos,('pulse',r,i))
            close(g['pulse_times'][-1],values['next'])
        if task=='r04':
            hit('start',0)
            close(max(h['off']for h in rows)-a,values['end'])
        if task=='r05':
            hit('anchor',0)
            h=next(z for z in j['pictures']if z['id']==g['id'])
            start=rows[0]['on']-h['sync_frame']/25
            end=start+h['frames']/25
            verify(a<=start<end<=b,'shot bounds')
            for x,cut in zip([start,end],g['source_edges']):close(x,cut)
            mel=s.by_track('-(?:MELODY|CHOIRS)')
            all_vocals=[(m['on']-a,m['off']-a)for m in mel if m['on']<b and m['off']>a]
            proof=ref['vocal_activity'][r]
            verify(len(proof)==len(all_vocals),'incomplete vocal checks')
            for vp,vu in zip(proof,all_vocals):
                close(vp[0],vu[0]);close(vp[1],vu[1])
            for i,cut in enumerate([start,end]):
                nearest=min(max(n['on']-cut,cut-n['off'])for n in mel)
                verify(nearest>.135 and abs(nearest-g['near_vocal_s'][i])<.000006,(r,'vocal edge',nearest))
        if task=='r06':
            hit('start',0);hit('end',1,w[1]['use'])
            z=next(z for z in ledger['audio']if z['output']==r+'_'+values['stem']+'.wav')
            req=next(h['bus']for h in j['hands']if h['id']==g['id'])
            verify(z['role']==g['source_role']=={'吉他':'guitar','钢琴':'piano'}[req] and z['original'].endswith('_'+z['role']+'.wav'),'stem path')
        if task=='r07':
            for i in range(4):hit('cut'+str(i+1),i)
            hit('release',4,'off');hit('coda',5)
            for k in (4,5):
                seq=s.by_track('^'+re.escape(rows[k]['track'])+'$')
                verify(seq[-1]['line']==rows[k]['line'],('last onset',r,k))
        for u in w:
            for k in ('line','end_line'):
                if k in u:extracts[u[k]]=s.lines[u[k]].strip()
        events.append(dict(id=g['id'],proof_lines=len(w),values=values,recomputed=True))
    extra=musical_checks(task,s,r,a,b,targets,extracts)
    if task=='r04':
        groups=[];latest=-100.
        for h in s.by_track(r'\bSCRATCH$'):
            if h['on']-latest>.6000001:groups.append([])
            groups[-1].append(h)
            latest=max(latest,h['off'])
        real=[[u['line']for u in group]for group in groups if group[0]['on']<b and max(n['off']for n in group)>a]
        verify(real==[[n['line']for n in g['witness']]for g in targets],('missing scratch',r))
        extra['all_scratch_notes']=sum(map(len,real))
    if task=='r02':
        c=ref['context'][r]['calibration']
        verify(sha(lib/c['file'])==c['sha256'],'instrumental')
        lead=s.by_track(r'^B09-MELODY( RAP)?$');choir=s.by_track('CHOIR')
        active=[];phrases=[]
        for i,n in enumerate(lead):
            other=[m for m in choir if abs(n['on']-m['on'])<.06000001 and (n['pitch']-m['pitch'])%12!=0]
            if not other or (active and n['on']-active[-1]['off']>=.7499999):
                if len(active)>=6:phrases.append(active)
                active=[]
            if other:active.append(n)
        if len(active)>=6:phrases.append(active)
        bars=[[h['line']for h in z]for z in phrases if z[0]['on']<b and z[-1]['off']>a]
        verify(bars==[[n['line']for n in g['witness'][:g['count']]]for g in targets],('missing vocal',r))
        extra['all_duet_hits']=sum(map(len,bars))
    if task=='r03':
        meter=[i for i in s.meter if i[0]-float(s.offset)<b and i[1:3]!=(4,4) and i[0]-float(s.offset)>=a]
        verify(len(meter)==len(targets),('missing meter',r))
        if not targets:
            verify([i for i in s.meter if i[0]-float(s.offset)<a][-1][1:3]==(4,4),'initial meter')
            z=ref['context'][r]
            for u in [z['continuous_meter']]+z['changes']:
                extracts[u['line']]=s.lines[u['line']].strip()
            for u in z['sections']:
                verify(s.lines[u['line']].lstrip().startswith('MARKER '),'section')
                extracts[u['line']]=s.lines[u['line']].strip()
            for u in z['attacks']:
                s.proof(u);extracts[u['line']]=s.lines[u['line']].strip()
            extra['continuous_4_4']=True
    return dict(roll=r,project=data['project'],source_begin=a,events=events,raw_lines=extracts,**extra)

def verify_wave(base,row):
    path=base/'input/audio'/row['output']
    source=lib/row['original']
    verify(sha(path)==row['sha256'] and sha(source)==row['source_sha256'],'audio checksum')
    y,s=sf.read(path,always_2d=True)
    verify(s==48000 and len(y)==row['frames'] and y.shape[1]==2 and sf.info(path).subtype=='PCM_24',(path,s,len(y)))
    x,rate=sf.read(source,start=row['start_sample'],stop=row['end_sample'],always_2d=True)
    verify(rate==row['source_rate'] and len(x)==row['end_sample']-row['start_sample'],(path,'native crop'))
    # Different numerical route: float64 and direct convolution on a regularly spaced sample.
    if rate!=48000:x=signal.resample_poly(x,48000,rate,axis=0,window=('kaiser',9.0))
    h=signal.firwin(193,19500,window=('kaiser',8.),fs=48000)
    k=np.unique(np.r_[np.arange(0,401),np.arange(0,len(y),503),np.arange(len(y)-401,len(y))])
    w=np.pad(x,((96,96),(0,0)))
    expected=np.einsum('ijk,j->ik',w[k[:,None]+np.arange(193)],h)*row['gain']
    expected*=np.minimum(1,np.minimum(k,len(y)-1-k)/383)[:,None]
    resid=float(abs(y[k]-expected).max())
    verify(resid<=.00001,(path,'mismatch',resid))
    return dict(file=path.name,samples_checked=len(k),max_error=resid)
def main():
    results={};m=[];catalog=load(lib/'rpp_catalog.json')['projects']
    old={h for v in catalog if v['apau_used_by']!='unused' for h in v.get('mp3_all_sha256',[])}
    for base in sorted((root/'tasks').glob('r??')):
        t=base.name
        j=load(base/'input/job.json')
        ref=load(base/'private/reference.json')
        ledger=load(base/'private/ledger.json')
        refs=[verify_reel(t,j,ref,r,x,ledger)for r,x in ledger['projects'].items()]
        expected={p for x in j['reels']for p in x['files']}
        verify(expected=={q.name for q in (base/'input/audio').iterdir()}=={v['output']for v in ledger['audio']},('extra or missing inputs',t))
        wav=[verify_wave(base,h)for h in ledger['audio']]
        m+=ledger['audio']
        save(base/'private/source_check.json',dict(method='DECIMAL_BREAKPOINT_WALK',reels=refs,waveforms=wav))
        results[t]=dict(reels=len(refs),targets=len(ref['targets']),note_or_marker_records=sum(len(g['witness'])for g in ref['targets']),
            negative_reels=sum(not z['events']for z in refs),verified_files=len(wav),frames_inspected=sum(g['samples_checked']for g in wav),
            max_abs_error=max(g['max_error']for g in wav))
        print(t,results[t],flush=True)
    for i,x in enumerate(m):
        verify(x['source_sha256'] not in old,'prior pack collision')
        for y in m[:i]:
            if y['source_sha256']==x['source_sha256']:
                verify(x['end_sample']<=y['start_sample'] or y['end_sample']<=x['start_sample'],(x,y))
    files={x['source_sha256']for x in m}
    projects={r['rpp_sha256']for p in sorted((root/'tasks').glob('r??'))for r in load(p/'private/ledger.json')['projects'].values()}
    save(root/'review/sources_verified.json',dict(status='PASS_SOURCE_CONSISTENCY',independent_human=False,projects=len(projects),
         files=len(m),source_files=len(files),overlaps=0,legacy_transcription_game_hash_hits=0,tasks=results))
def verify_one(base,origin):
    global lib
    lib=origin.resolve()
    base=base.resolve()
    job=load(base/'input/job.json');task=job['task']
    ledger=load(base/'private/ledger.json');ref=load(base/'private/reference.json')
    data=load(base/'private/source_check.json')
    rows=[verify_reel(task,job,ref,r,info,ledger)for r,info in ledger['projects'].items()]
    verify(json.loads(json.dumps(rows,ensure_ascii=False))==data['reels'],'event evidence differs from sealed file')
    audio=[verify_wave(base,h)for h in ledger['audio']]
    verify({a['file']for a in audio}=={q.name for q in (base/'input/audio').glob('*.wav')},'unexpected waves')
    print(json.dumps(dict(task=task,source='RECHECKED_WITH_ORIGINAL_LIBRARY',reels=len(rows),events=len(ref['targets']),
       files=len(audio),frames_checked=sum(p['samples_checked']for p in audio),independent_human=False)))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--one',type=Path)
    parser.add_argument('--library',type=Path,default=lib)
    args=parser.parse_args()
    if args.one:verify_one(args.one,args.library)
    elif Path(__file__).name=='source_rules.py':parser.error('Use --one PATH_TO_EVALUATOR --library PATH_TO_RPP_LIBRARY')
    else:
        lib=args.library.resolve()
        main()
