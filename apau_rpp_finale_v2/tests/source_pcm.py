"""Compare EVERY public stereo frame in the ZIP with its native source crop.
Use float64 time-domain FIR convolution instead of the float32 FFT build route.
"""
import hashlib, json, os, zipfile, io
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import signal
ROOT=Path(__file__).resolve().parents[1]
LIB=Path(os.environ.get('RPP_LIBRARY',ROOT.parent/'apau_rpp_library')).resolve()
def data(p):return json.loads(p.read_text('utf-8-sig'))
def digest(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check(truth,msg):
    if not truth:raise RuntimeError(msg)
def verify(row,archive,meta):
    native=LIB/row['original']
    check(digest(native)==row['source_sha256'],native)
    i=round(meta['start_s']*row['source_rate'])
    n=round(meta['duration_s']*row['source_rate'])
    check([i,i+n]==[row['start_sample'],row['end_sample']],('disagreeing native coordinates',row['output']))
    x,rate=sf.read(native,start=i,frames=n,dtype='float64',always_2d=True)
    check(x.shape==(n,2)and rate==row['source_rate'],'native file')
    payload=archive.read('audio/'+row['output'])
    check(hashlib.sha256(payload).hexdigest()==row['sha256'],row['output'])
    with sf.SoundFile(io.BytesIO(payload))as f:
        check(f.subtype=='PCM_24' and f.samplerate==48000 and f.channels==2 and f.frames==row['frames']==round(meta['duration_s']*48000),'format')
        y=f.read(dtype='float64')
    if rate!=48000:x=signal.resample_poly(x,48000,rate,axis=0,window=('kaiser',9.0))
    check(x.shape==y.shape,'resampling')
    # Explicit windowed sinc and synchronous, centred direct convolution per channel.
    taps=np.arange(-96,97)
    h=np.sinc((19500/24000)*taps)*np.kaiser(193,8.0);h/=h.sum()
    peak=0.;sq=0.
    for ch in range(2):
        ref=np.convolve(x[:,ch],h,'same')
        ref*=row['gain']
        ref[:384]*=np.arange(384)/383
        ref[-384:]*=np.arange(383,-1,-1)/383
        diff=np.abs(y[:,ch]-ref)
        check(np.isfinite(diff).all() and diff.max()<1e-5,('residual',row['output'],diff.max()))
        peak=max(peak,float(diff.max()));sq+=float(np.sum(diff**2))
    return dict(file=row['output'],source_sha256=row['source_sha256'],sha256=row['sha256'],stereo_frames=len(y),
                peak_error=peak,rms_error=(sq/y.size)**.5)
def main():
    results={}
    for item in data(ROOT/'dist/manifest.json'):
        if item['role']!='input':continue
        p=ROOT/'dist'/item['path'];t=item['task']
        check(digest(p)==item['sha256'],p)
        ledger=data(ROOT/'tasks'/t/'private/ledger.json')
        with zipfile.ZipFile(p)as z:
            rows=[verify(a,z,ledger['projects'][a['roll']])for a in ledger['audio']]
            check(sorted(q['file']for q in rows)==sorted(n[6:]for n in z.namelist()if n.endswith('.wav')),t)
        results[t]=dict(zip_sha256=item['sha256'],waves=rows)
        print(t,len(rows),sum(a['stereo_frames']for a in rows),max(a['peak_error']for a in rows),flush=True)
    def summary(all_tasks):
        items=[w for t,v in results.items()if t!='r07'or all_tasks for w in v['waves']]
        return dict(files=len(items),stereo_frames=sum(v['stereo_frames'] for v in items),
            maximum_error=max(v['peak_error']for v in items),largest_file_rms_error=max(v['rms_error']for v in items))
    out=dict(status='PASS_ALL_SOURCE_FRAMES',method='native source / 64 bit / centred windowed sinc / direct convolution / stereo',
        shared_decoding='libsndfile',shared_resampling='scipy.signal.resample_poly',independent_audibility=False,
        manifest_sha256=digest(ROOT/'dist/manifest.json'),candidate=summary(False),all=summary(True),tasks=results)
    (ROOT/'review/pcm_verified.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n','utf8')
    print('PASS',out['candidate'],out['all'])
if __name__=='__main__':main()
