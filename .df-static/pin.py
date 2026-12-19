"""Read and verify a single immutable Git source tree without executing the donor."""
import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import subprocess

class PinError(ValueError):
    pass

def git(root,*args):
    try:
        return subprocess.check_output(["git","-C",str(root),*args],stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as e:
        raise PinError("Git read failed: "+e.stderr.decode(errors="replace").strip()) from e

def pin_checkout(root:Path,revision:str,dest:Path):
    root=root.resolve();dest=dest.resolve()
    if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}",revision):
        raise PinError("Full Git object ID required")
    if git(root,"rev-parse","HEAD").decode().strip()!=revision:
        raise PinError("HEAD differs from requested revision")
    commit_tree=git(root,"rev-parse",revision+"^{tree}").decode().strip()
    algo="sha256" if len(commit_tree)==64 else "sha1"
    if dest.exists() or dest.is_relative_to(root):
        raise PinError("Snapshot requires a fresh directory outside source checkout")
    rows=[];contents={}
    for raw in git(root,"ls-tree","-rz","--full-tree",revision).split(b"\0"):
        if not raw:
            continue
        meta,n=raw.split(b"\t",1);mode,kind,object_id=meta.decode("ascii").split()
        try:
            name=n.decode("utf-8")
        except UnicodeDecodeError as e:
            raise PinError("Unsupported Git filename encoding") from e
        rel=PurePosixPath(name)
        if rel.is_absolute() or any(q in ("..",".git") for q in rel.parts):
            raise PinError("Unexpected Git tree path")
        fp=root.joinpath(*rel.parts)
        if fp.parent.resolve()!=fp.parent:
            raise PinError("Unexpected symbolic directory in checkout")
        if kind=="commit" and mode=="160000":
            rows.append({"path":name,"mode":mode,"git_object":object_id,"sha256":None,"bytes":None,"scope":"SUBMODULE_NOT_FETCHED"})
            continue
        if mode=="120000" and kind=="blob" and fp.is_symlink():
            b=os.fsencode(os.readlink(fp))
            scope="SYMLINK_NOT_FOLLOWED"
        elif kind=="blob" and mode in ("100644","100755") and fp.is_file() and not fp.is_symlink():
            b=fp.read_bytes()
            contents[name]=b
            scope="SOURCE"
        else:
            raise PinError("Tracked object missing or changed type: "+name)
        blob=hashlib.new(algo,f"blob {len(b)}\0".encode()+b).hexdigest()
        if blob!=object_id:
            raise PinError("Tracked bytes differ from Git: "+name)
        rows.append({"path":name,"mode":mode,"git_object":object_id,"sha256":hashlib.sha256(b).hexdigest(),"bytes":len(b),"scope":scope})
    if not rows:
        raise PinError("Empty pinned tree")
    dest.mkdir(parents=True,exist_ok=False)
    for name,b in contents.items():
        path=dest.joinpath(*PurePosixPath(name).parts)
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(b)
    return {"revision":revision,"tree":commit_tree,"files":sorted(rows,key=lambda a:a["path"])}
