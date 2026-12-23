"""离线恢复原始 ZIP 并验证 SHA-256。Python 3.11+，只用标准库。"""
import argparse
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import sys
import tempfile

BASE=Path(__file__).resolve().parent
PROJECT=BASE/"apau_rpp_finale_v2"
DIST=PROJECT/"dist"
DATA=BASE/"delivery"
PREFIX="window.APAU_ARCHIVES="
EXPECTED={("hold/" if i==7 else "")+f"{role}/r{i:02d}.zip"
          for role in ("input","listener","evaluator") for i in range(1,8)}

def require(value,message):
    if not value:
        raise ValueError(message)

def local(root,name):
    parts=PurePosixPath(name)
    require(not parts.is_absolute() and ".." not in parts.parts and "\\" not in name and ":" not in name,name)
    path=root.joinpath(*parts.parts)
    require(path.resolve().is_relative_to(root.resolve()) and path.resolve()==path, f"意外链接或路径 {name}")
    return path

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def load(path):
    return json.loads(path.read_text("utf-8-sig"))

def verify(path,row):
    require(path.is_file(),f"缺少 {path.relative_to(BASE)}")
    require(path.stat().st_size==row["bytes"] and sha(path)==row["sha256"],
            f"文件不同，停止操作，保留原件 {path.relative_to(BASE)}")

def recover(name,item,records,checked):
    target=local(DIST,name)
    if target.exists():
        verify(target,item)
        return "已核对"
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix="restore-") as temp:
        result=Path(temp)/"archive"
        with result.open("xb") as out:
            for part in item["parts"]:
                if "data" in part:
                    out.write(base64.b64decode(part["data"],validate=True))
                elif "wave" in part:
                    path=local(PROJECT/"tasks",part["wave"])
                    require(path.suffix==".wav","未知媒体")
                    if path not in checked:
                        verify(path,part)
                        checked.add(path)
                    with path.open("rb") as src:
                        shutil.copyfileobj(src,out,length=1024*1024)
                else:
                    key=part["archive"]
                    require(key in records and key.endswith("listener/"+name.split("/")[-1]) and
                            "evaluator/" in name,"首听分包路径不符")
                    path=local(DIST,key)
                    verify(path,records[key])
                    with path.open("rb") as src:
                        shutil.copyfileobj(src,out,length=1024*1024)
        verify(result,item)
        require(not target.exists(),f"目标已存在 {name}")
        result.rename(target)
    return "已还原"

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true",help="只验证总包内的文件及已经还原的 ZIP")
    parser.add_argument("--pilot-only",action="store_true",help="只处理 R01 至 R06 的 18 份分包")
    args=parser.parse_args()
    inventory=DATA/"offline.json"
    require(inventory.is_file(),"当前目录缺少保管人离线材料。请完整解压 APAU-RPP-v2-CUSTODIAN.zip。")
    catalog=load(inventory)
    for name,row in catalog["files"].items():
        verify(local(BASE,name),row)
    print("离线内容校验通过，共",len(catalog["files"]),"个文件。")
    raw=(DATA/"recipes.js").read_text("utf8").strip()
    require(raw.startswith(PREFIX) and raw.endswith(";"),"归档索引不完整")
    records=json.loads(raw[len(PREFIX):-1])
    expected=load(DIST/"manifest.json")
    require(set(records)=={s["path"] for s in expected}==EXPECTED and len(expected)==21,"分发清单不完整")
    selected=[]
    for r in expected:
        name=r["path"]
        item=records[name]
        require(item["bytes"]==r["bytes"] and item["sha256"]==r["sha256"],"版本不符 "+name)
        if args.pilot_only and name.startswith("hold/"):
            continue
        dest=local(DIST,name)
        if dest.exists():
            verify(dest,item)
        selected.append(name)
    todo=[name for name in selected if not (DIST/name).exists()]
    if args.check:
        print("已核对",len(selected)-len(todo),"份已还原的 ZIP，尚有",len(todo),"份可还原。")
        return
    need=sum(records[k]["bytes"] for k in todo)
    if need:
        require(shutil.disk_usage(BASE).free>need+16*1024**2,f"还需约 {need/1e9:.2f} GB 可用空间")
    checked=set()
    for key in sorted(selected,key=lambda k:("evaluator/" in k,k)):
        print(recover(key,records[key],records,checked),key,flush=True)
    print(f"完成。{len(selected)} 份分包均与冻结清单相符。只分发 dist 中 R01 至 R06 对应角色的 ZIP。")

if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        print("未完成。",exc,file=sys.stderr)
        sys.exit(1)
