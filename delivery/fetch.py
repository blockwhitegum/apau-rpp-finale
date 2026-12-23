"""保管人从私有 Release 提取同一角色的单题或六题。需要已登录且有权限的 GitHub CLI。
例　python -B delivery/fetch.py listener --out ../handoff --task R01 R03
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
ROLES={"input":"答题者","listener":"独立首听人","evaluator":"评阅保管人"}
TASKS=tuple(f"r0{i}" for i in range(1,7))
REPO="blockwhitegum/apau-rpp-finale"
TAG="v2.0.0-rc.1"

def require(ok,message):
    if not ok:
        raise ValueError(message)

def valid(path,row):
    if not path.is_file() or path.is_symlink() or path.stat().st_size!=row["bytes"]:
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()==row["sha256"]

def items(role):
    records=json.loads((HERE/"roles.json").read_text("utf8"))
    selected={r["task"]:r for r in records if r["role"]==role}
    require(sorted(selected)==list(TASKS) and len(records)==18,"题号或角色清单不完整")
    for task,r in selected.items():
        require(r["filename"]==f"APAU-{task.upper()}-{role}.zip","分包名称与角色不符")
    return selected

def collect(role,root,chosen,check_only=False):
    records=items(role)
    require(bool(chosen) and set(chosen)<=set(TASKS),"仅支持 R01 到 R06")
    folder=root.resolve()/f"APAU-{role}-{TAG}"
    require(folder.resolve()==folder,"拒绝写入链接目录")
    if not check_only:
        folder.mkdir(parents=True,exist_ok=True)
    require(folder.is_dir(),"缺少对应角色目录")
    allowed={r["filename"] for r in records.values()}
    unknown=[f.name for f in folder.iterdir() if f.name not in allowed or f.is_symlink() or not f.is_file()]
    require(not unknown,"目录混入其他文件。请使用新的输出目录，保留原件。")
    pending=[]
    for k,row in records.items():
        p=folder/row["filename"]
        if p.exists():
            require(valid(p,row),"校验失败，保留同名原件 "+p.name)
        elif k in chosen:
            pending.append(row)
    if pending:
        require(not check_only,"有应交分包缺失")
        require(shutil.which("gh"),"需安装并登录 GitHub CLI")
        require(shutil.disk_usage(folder).free>sum(r["bytes"] for r in pending),"磁盘空间不足")
    for row in pending:
        name=row["filename"]
        print("正在下载",name,flush=True)
        with tempfile.TemporaryDirectory(dir=folder.parent,prefix="apau-download-") as temp:
            subprocess.run(["gh","release","download",TAG,"--repo",REPO,"--pattern",name,"--dir",temp],check=True)
            tmp=Path(temp)/name
            require(valid(tmp,row),"下载校验失败 "+name)
            dest=folder/name
            require(not dest.exists(),"保留已有文件 "+name)
            tmp.rename(dest)
    paths=[folder/records[t]["filename"] for t in sorted(set(chosen))]
    require(all(valid(p,records[k]) for p,k in zip(paths,sorted(set(chosen)))),"收尾核验失败")
    print("已核验",len(paths),"份",ROLES[role],"分包。目录为",folder)
    for p in paths:
        print(p.name)
    print("仅交付本次列出的文件。目录内可能留有相同角色的其他题号。")
    return paths

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("role",choices=ROLES)
    p.add_argument("--task",nargs="+",type=str.lower,choices=TASKS,default=TASKS)
    p.add_argument("--out",type=Path,required=True,help="各角色目录的上一级文件夹")
    p.add_argument("--check",action="store_true",help="只检查已下载的文件，不访问网络")
    opts=p.parse_args()
    collect(opts.role,opts.out,opts.task,opts.check)

if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        print("未完成。",exc,file=sys.stderr)
        sys.exit(1)
