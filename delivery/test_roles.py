"""Test the actual role ZIPs from a flat download folder or local role subfolders.
Use Python 3.11 with NumPy and SoundFile. Pass --library for optional source checks (SciPy).
No user submissions or human responses are read or retained.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile

HERE=Path(__file__).resolve().parent

def ensure(value,message):
    if not value:
        raise RuntimeError(message)

def read(p):
    return json.loads(p.read_text("utf-8-sig"))

def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def run(cwd,*command):
    env=dict(os.environ,OPENBLAS_NUM_THREADS="1",PYTHONDONTWRITEBYTECODE="1",PYTHONIOENCODING="utf-8")
    env.pop("RPP_LIBRARY",None)
    env.pop("PYTHONPATH",None)
    p=subprocess.run([sys.executable,"-I","-B","-X","utf8",*command],cwd=cwd,env=env,encoding="utf8",capture_output=True)
    ensure(p.returncode==0,(command[0],p.stderr[-1000:]))
    return p.stdout.strip().splitlines()[-1]

def check(task,files,library):
    with tempfile.TemporaryDirectory(prefix="apau-role-") as td:
        base=Path(td)
        with zipfile.ZipFile(files[task,"evaluator"]) as z:
            for name in z.namelist():
                ensure((base/name).resolve().is_relative_to(base.resolve()),name)
            z.extractall(base)
        status=read(base/"release_status.json")
        ensure(status["task"]==task and status["formal_score"] is None and status["human_reference"]=="PENDING",task)
        ensure(sha(base/"distribution/listener.zip")==sha(files[task,"listener"])==status["listener"],"listener mismatch")
        ensure(status["inputs"]==sha(files[task,"input"]),"wrong inputs")
        with zipfile.ZipFile(files[task,"input"]) as z:
            actual={p.relative_to(base/"input").as_posix() for p in (base/"input").rglob("*") if p.is_file()}
            ensure(set(z.namelist())==actual,"input inventory")
            for name in actual:
                ensure(hashlib.sha256(z.read(name)).hexdigest()==sha(base/"input"/name),name)
        diagnostics=json.loads(run(base,"evidence/recheck.py","--all"))
        ensure(diagnostics["task"]==task and diagnostics["final_score"] is None and
               all(r["bit_identical"] for r in diagnostics["replays"]),"audio replay")
        scoring=json.loads(run(base,"evidence/tests/run.py","."))
        ensure(scoring==read(base/"evidence/regression.json"),"scoring replay")
        workflow=run(base,"evidence/tests/workflow.py",".")
        found=re.fullmatch(r"(r\d+) (\d+) workflow tests PASS",workflow)
        saved=read(base/"evidence/workflow.json")
        ensure(found and found[1]==task and int(found[2])==len(saved["checks"]) and saved["human_reviews"]==0,"workflow replay")
        result={"task":task,"input_matches":True,"listener_matches":True,"audio_replays":len(diagnostics["replays"]),
                "score_checks":len(scoring["checks"]),"workflow_checks":int(found[2]),"human_reviews":0,"formal_score":None}
        if library:
            source=json.loads(run(base,"evidence/source_rules.py","--one",".","--library",str(library)))
            ensure(source["task"]==task and source["source"]=="RECHECKED_WITH_ORIGINAL_LIBRARY" and not source["independent_human"],task)
            result["source"]=source
        print("PASS",task,json.dumps(result,ensure_ascii=False),flush=True)
        return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--library",type=Path)
    p.add_argument("--report",type=Path)
    opts=p.parse_args()
    data=read(HERE/"roles.json")
    paths={}
    for item in data:
        paths_found=list(opts.folder.rglob(item["filename"]))
        ensure(len(paths_found)==1 and sha(paths_found[0])==item["sha256"],item["filename"])
        paths[item["task"],item["role"]]=paths_found[0]
    ensure(len(paths)==18,"six distinct triples required")
    records=[check(f"r0{i}",paths,opts.library.resolve() if opts.library else None) for i in range(1,7)]
    totals={k:sum(r[k] for r in records) for k in ("audio_replays","score_checks","workflow_checks","human_reviews")}
    if opts.library:
        totals.update({k:sum(r["source"][k] for r in records) for k in ("reels","events","files","frames_checked")})
    status={"status":"PASS_SIX_ROLE_SETS","totals":totals,"tasks":records,"independent_human":False,"formal_scores":0}
    print(status["status"],totals)
    if opts.report:
        opts.report.write_bytes((json.dumps(status,indent=2,ensure_ascii=False)+"\n").encode("utf8"))

if __name__=="__main__":
    main()
