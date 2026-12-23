"""Check delivery in a fresh local directory. Python 3.11+. Use --browser for Edge/Playwright."""
from pathlib import Path, PurePosixPath
from html.parser import HTMLParser
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from urllib.parse import urlsplit,unquote
from build import PROJECT, LOCK, AUDIT, read, sha, ensure, freeze

HERE=Path(__file__).resolve().parent

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.destinations=[]
    def handle_starttag(self,tag,attrs):
        for k,v in attrs:
            if k in {"href","src"} and v:
                self.destinations.append(v)

def links(root):
    project=root/PROJECT
    selected=[root/"开始.html",root/"delivery/使用说明.md",root/AUDIT/"十题复核.md"]
    for group in ("docs","tasks","dist"):
        selected.extend((project/group).rglob("*.md"))
    selected.extend((project/"docs").rglob("*.html"))
    selected.extend((project/"tasks").rglob("index.html"))
    selected.extend([project/"README.md",project/"index.html",project/"guide.html",
                     project/"review/priority.html",project/"review/timing/index.html"])
    total=0
    for page in selected:
        text=page.read_text("utf-8-sig")
        if page.suffix==".html":
            parser=Links()
            parser.feed(text)
            destinations=parser.destinations
        else:
            destinations=re.findall(r"!?\[[^\]]*\]\(([^)]+)\)",text)
        for dest in destinations:
            url=urlsplit(dest)
            target=(page.parent/unquote(url.path)).resolve() if url.path else page
            ensure(not url.netloc and not url.scheme and target.is_relative_to(root) and target.exists(),
                   f"Broken or nonlocal target {page.name} {dest}")
            total+=1
    return {"documents":len(selected),"relative_destinations":total}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file",type=Path)
    parser.add_argument("--report",type=Path)
    parser.add_argument("--browser",action="store_true")
    args=parser.parse_args()
    output=args.report.resolve() if args.report else None
    if output:
        output.mkdir(exist_ok=True,parents=True)
    result={"sha256":sha(args.file),"bytes":args.file.stat().st_size,"original_report_sha256":LOCK}
    with tempfile.TemporaryDirectory(prefix="apau-rc-") as temp:
        base=Path(temp).resolve()
        with zipfile.ZipFile(args.file) as z:
            names=z.namelist()
            ensure(len(names)==len(set(n.casefold() for n in names)),"Collision")
            for name in names:
                path=PurePosixPath(name)
                ensure(not (set(path.parts)&{"..",".git","tmp","__pycache__"}) and
                       not path.is_absolute() and "\\" not in name and ":" not in name,
                       "Unsafe path "+name)
                ensure(path.suffix.lower() not in {".rpp",".rpp-bak",".mid",".mp3",".pt",".npz",".zip",".pyc",".jsonl"},"Unwanted file "+name)
            ensure(z.testzip() is None,"corrupt archive")
            z.extractall(base)
        result["members"]=len(names)
        content=read(base/"delivery/offline.json")["files"]
        ensure(set(names)==set(content)|{"delivery/offline.json"},"inventory")
        for item in content:
            ensure(sha(base/item)==content[item]["sha256"],item)
        project=base/PROJECT
        dist=project/"dist"
        def run(*opts,expected=0):
            cmd=[sys.executable,"-B","-X","utf8","restore.py",*opts]
            run=subprocess.run(cmd,cwd=base,capture_output=True,text=True,encoding="utf-8")
            ensure(run.returncode==expected,run.stderr[-800:])
            return run
        print("Checking offline files",flush=True)
        run("--check")
        if args.browser:
            print("Verifying all browser downloads without prebuilt ZIPs",flush=True)
            cli=["node",str(HERE/"test_offline.cjs"),str(base)]
            if output:
                cli.append(str(output))
            subprocess.run(cli,cwd=base,check=True)
            result["browser_exports"]=18
        test=dist/"input/r01.zip"
        test.write_bytes(b"DO NOT OVERWRITE")
        rejected=run("--pilot-only",expected=1)
        ensure("保留原件" in rejected.stderr and test.read_bytes()==b"DO NOT OVERWRITE","overwrite policy")
        test.rename(base/"negative-test")
        result["same_name_change_rejected"]=True
        print("Restoring original roles",flush=True)
        run("--pilot-only")
        ensure(len(list(dist.rglob("*.zip")))==18 and not list((dist/"hold").rglob("*.zip")),"role separation")
        run()
        run("--check")
        result["all_frozen_project_files"]=len(freeze(project))
        result["candidate_archives"]=18
        result["diagnostic_only"]=3
        result["offline_links"]=links(base)
        roles=read(base/"delivery/roles.json")
        for row in roles:
            p=project/row["source"]
            ensure(row["task"]!="r07" and row["sha256"]==sha(p) and p.stat().st_size==row["bytes"],p.name)
            with zipfile.ZipFile(p) as z:
                names=z.namelist()
                if row["role"]=="listener":
                    ensure(all(n in {"index.html","readme.md"} or n.startswith("audio/") for n in names),"listener boundary")
                if row["role"]=="input":
                    ensure(not any(n.startswith(("evidence/","private/","distribution/")) for n in names),"input boundary")
                if row["role"]=="evaluator":
                    ensure({"private/reference.json","private/ledger.json","evidence/recheck.py","distribution/listener.zip"}<=set(names),"evaluator boundary")
                    ensure(sha(z.read("distribution/listener.zip"))==sha(dist/"listener"/p.name),"nested listener")
        result["role_mappings"]=len(roles)
        result["status"]="PASS_CUSTODIAN_ARCHIVE"
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if output:
        (output/"bundle.json").write_bytes((json.dumps(result,ensure_ascii=False,indent=2)+"\n").encode())

if __name__=="__main__":
    main()
