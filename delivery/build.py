"""Build the standalone custodian archive from the frozen project and this repository.
Run python -B delivery/build.py --source PATH_TO_apau_rpp_finale_v2 --out NAME.zip
The adjacent outputs/RPP_PE01-10_review_20261223 folder supplies two comparison WAVs.
No Git metadata, project caches or out-of-tree source libraries are traversed.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import zipfile

BASE=Path(__file__).resolve().parent.parent
PROJECT="apau_rpp_finale_v2"
AUDIT="outputs/RPP_PE01-10_review_20261223"
LOCK="a789bc062feeeb5416294c80d73b855671f80ab147e10585d19a4cf9c5d45386"

def ensure(value,msg):
    if not value:
        raise RuntimeError(msg)

def sha(p):
    if isinstance(p,bytes):
        return hashlib.sha256(p).hexdigest()
    with p.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()

def read(path):
    return json.loads(path.read_text("utf-8-sig"))

def encode(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode("utf8")

def freeze(project):
    summary=project/"review/final_checks.json"
    ensure(sha(summary)==LOCK,"Original verification record changed")
    files={}
    for folder,want in read(summary)["contents"].items():
        tree=project/folder
        entries=tree.iterdir() if folder=="." else tree.rglob("*")
        names=[p for p in entries if p.is_file() and p!=summary and
               "__pycache__" not in p.parts and p.suffix!=".pyc"]
        group={p.relative_to(project).as_posix():sha(p) for p in names}
        lines=sorted(h+"  "+n+"\n" for n,h in group.items())
        ensure(len(names)==want["files"] and sha("".join(lines).encode())==want["sha256_of_sorted_entries"],
               "Original project changed in "+folder)
        files.update(group)
    files["review/final_checks.json"]=LOCK
    return files

def recipe(project,row,hashes):
    """Preserve the exact original compressed stream around each stored PCM or nested ZIP."""
    task,role=row["task"],row["role"]
    name=row["path"]
    archive=project/"dist"/name
    parts=[]
    def literal(blob):
        if blob:
            parts.append({"data":base64.b64encode(blob).decode("ascii")})
    with archive.open("rb") as stream,zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            n=info.filename
            if not n.endswith((".wav",".zip")):
                continue
            ensure(info.compress_type==zipfile.ZIP_STORED,n)
            start=stream.tell()
            stream.seek(info.header_offset+26)
            filename,extra=struct.unpack("<HH",stream.read(4))
            offset=info.header_offset+30+filename+extra
            ensure(offset>start,n)
            stream.seek(start)
            literal(stream.read(offset-start))
            if n=="distribution/listener.zip":
                key=name.replace("evaluator/","listener/")
                expect=hashes["dist/"+key]
                parts.append({"archive":key})
            else:
                ensure(n.endswith(".wav"),n)
                source=task+"/"+("" if role=="evaluator" else role+"/")+n
                expect=hashes["tasks/"+source]
                parts.append({"wave":source,"bytes":info.file_size,"sha256":expect})
            ensure(sha(stream.read(info.file_size))==expect,f"PCM/archive mismatch {name} {n}")
        literal(stream.read())
    return {"sha256":row["sha256"],"bytes":row["bytes"],"parts":parts}

def layout(project):
    hashes=freeze(project)
    files={PROJECT+"/"+n:project/n for n in hashes if not n.endswith(".zip")}
    manifest=read(project/"dist/manifest.json")
    ensure(len(manifest)==21 and sum(r["eligible_for_pilot"] for r in manifest)==18,"role list")
    recipes={r["path"]:recipe(project,r,hashes) for r in manifest}
    files["delivery/recipes.js"]=b"window.APAU_ARCHIVES="+encode(recipes)+b";\n"
    for file in ["开始.html","restore.py","delivery/roles.json","delivery/build.py","delivery/priority.png",
                 "delivery/timing.png","delivery/offline.css","delivery/offline.js","delivery/使用说明.md"]:
        files[file]=BASE/file
    for n in ["check_delivery.py","check_inputs.py","check_rules.py","check_sources.py","replay_public_cuts.py",
              "delivery_checks.json","input_controls.json","permutation_summary.json","public_cuts.json",
              "rule_checks.json","source_checks.json","十题复核.md","PE06_AB.wav","PE09_ABC.wav"]:
        f=AUDIT+"/"+n
        files[f]=(project.parent if n.endswith(".wav") else BASE)/f
    catalog={}
    for name,p in sorted(files.items()):
        content=sha(p)
        if name.startswith(PROJECT+"/"):
            ensure(content==hashes[name[len(PROJECT)+1:]],name)
        catalog[name]={"bytes":len(p) if isinstance(p,bytes) else p.stat().st_size,"sha256":content}
    files["delivery/offline.json"]=encode({"files":catalog,"candidate_questions":6,
                      "held":["r07"],"original_report_sha256":LOCK,"distribution":"CUSTODIAN_ONLY"})+b"\n"
    return files

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    project=args.source.resolve()
    out=args.out.resolve()
    ensure(not out.exists() and out.suffix==".zip","Choose an unused ZIP path")
    ensure(not out.is_relative_to(project) or out.is_relative_to(project/"tmp"),"Output must be outside the snapshot")
    out.parent.mkdir(parents=True,exist_ok=True)
    files=layout(project)
    print("Offline files",len(files),"recipe bytes",len(files["delivery/recipes.js"]),flush=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        result=Path(tmp)/"bundle"
        with zipfile.ZipFile(result,"w",allowZip64=True) as z:
            for name,src in sorted(files.items()):
                data=src if isinstance(src,bytes) else src.read_bytes()
                info=zipfile.ZipInfo(name,(2026,12,23,0,0,0))
                info.create_system=3
                info.external_attr=0o100644<<16
                z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,
                           compresslevel=1 if name.endswith(".wav") else 6)
        ensure(result.stat().st_size<2**31,"Release size")
        with zipfile.ZipFile(result) as z:
            ensure(z.testzip() is None and sorted(z.namelist())==sorted(files),"Archive integrity")
        result.rename(out)
    print(out.name,out.stat().st_size,sha(out))

if __name__=="__main__":
    main()
