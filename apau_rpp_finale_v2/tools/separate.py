"""Optional strong control. Local inference only. The model never supplies labels."""
from pathlib import Path
import argparse, os, sys, json, hashlib, time, subprocess
import soundfile as sf
import numpy as np
from scipy import signal
import torch
import torchaudio
def run(paths,cache):
    cache.mkdir(exist_ok=True,parents=True)
    torch.manual_seed(20261223)
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_grad_enabled(False)
    torch.hub.set_dir(str(cache/'hub'))
    bundle=torchaudio.pipelines.HDEMUCS_HIGH_MUSDB_PLUS
    model=bundle.get_model()
    sr=bundle.sample_rate
    print('Local checkpoint loaded',sr,model.sources,flush=True)
    for p in paths:
        t0=time.time()
        k=p.parents[2].name+'_'+p.stem
        h=hashlib.sha256(p.read_bytes()).hexdigest()
        dst=cache/(k+'_'+h[:12]+'.npz')
        if dst.exists():continue
        wave,rate=sf.read(p,always_2d=True,dtype='float32')
        assert rate==48000
        track=signal.resample_poly(wave,147,160,axis=0)
        ref=track.mean(axis=1)
        sig=float(ref.std())
        x=torch.tensor(((track-ref.mean())/sig).T.copy())
        length=sr*8
        overlap=sr
        n=x.shape[1]
        y=np.zeros((len(model.sources),n),dtype='float32')
        wt=np.zeros(n,dtype='float32')
        for i in range(0,n,length-overlap):
            z=x[:,i:i+length]
            m=z.shape[-1]
            pad=max(0,sr*2-m)
            out=model(torch.nn.functional.pad(z,(0,pad))[None])[0,:,:,:m].mean(1).cpu().numpy()*sig
            w=np.ones(m,'float32')
            o=min(m,overlap)
            if i>0:w[:o]*=np.linspace(0,1,o)
            if i+m<n:w[-o:]*=np.linspace(1,0,o)
            wt[i:i+m]+=w
            y[:,i:i+m]+=out*w
            if i+m>=n:break
        assert wt.min()>.99
        y/=wt
        np.savez(dst,**{name:signal.resample_poly(line,1,3) for name,line in zip(model.sources,y)},sr=sr//3,source_hash=h)
        print(k,'seconds',round(time.time()-t0,2),flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('cache',type=Path)
    parser.add_argument('tasks',nargs='*',default=['r02','r07','r05','r03','r04','r01'])
    args=parser.parse_args()
    files=[p for t in args.tasks for p in sorted((args.source/t/'input'/'audio').glob('*.wav'))]
    workers=int(os.environ.get('APAU_WORKERS','1'))
    idx=os.environ.get('APAU_SLICE')
    checkpoint=args.cache/'hub/torchaudio/models/hdemucs_high_trained.pt'
    if workers>1 and idx is None and checkpoint.is_file():
        if workers>4:raise ValueError('Choose up to four processes.')
        processes=[subprocess.Popen([sys.executable,'-B',*sys.argv],env=dict(os.environ,APAU_SLICE=str(i))) for i in range(workers)]
        codes=[p.wait() for p in processes]
        if any(codes):raise SystemExit(str(codes))
    elif idx is not None:run(files[int(idx)::workers],args.cache)
    else:run(files,args.cache)

