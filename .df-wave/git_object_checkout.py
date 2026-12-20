"""Write exact Git blobs, without checkout filters; caller still runs frozen pin."""
import os
from pathlib import PurePosixPath
import subprocess

from merge import require

def materialize(env, source, revision, rows, invoke):
    # No git checkout: .gitattributes may request CRLF/smudge transformations.
    # This is a private fresh tree containing only the fetched repository.
    require(all(p.name=='.git' for p in source.iterdir()),'expected an empty private worktree')
    invoke(env,source,'update-ref','--no-deref','HEAD',revision)
    cmd=['git','-C',str(source),'-c','core.hooksPath=/dev/null','-c','credential.helper=',
         '-c','http.followRedirects=false','cat-file','--batch']
    with subprocess.Popen(cmd,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as reader:
        try:
            for path,(mode,obj,n) in sorted(rows.items()):
                if mode=='160000':
                    continue
                rel=PurePosixPath(path)
                require(not rel.is_absolute() and rel.as_posix()==path and
                        all(x.casefold() not in {'.','..','.git'} for x in rel.parts),'invalid raw worktree path')
                dest=source.joinpath(*rel.parts)
                require(dest.parent.resolve()==dest.parent,'symbolic worktree parent')
                dest.parent.mkdir(parents=True,exist_ok=True)
                require(dest.parent.resolve()==dest.parent,'symbolic worktree parent')
                reader.stdin.write(obj.encode('ascii')+b'\n')
                reader.stdin.flush()
                header=reader.stdout.readline(128).rstrip(b'\n').split(b' ')
                require(header==[obj.encode('ascii'),b'blob',str(n).encode('ascii')],'unexpected raw blob frame')
                if mode=='120000':
                    require(0<n<=4095,'unbounded symlink bytes')
                    target=reader.stdout.read(n)
                    require(len(target)==n and b'\x00' not in target,'invalid or truncated symlink bytes')
                    os.symlink(target,os.fsencode(dest))
                else:
                    require(mode in {'100644','100755'},'unexpected raw blob mode')
                    left=n
                    with dest.open('xb') as f:
                        while left:
                            payload=reader.stdout.read(min(left,1024*1024))
                            require(bool(payload),'truncated raw blob')
                            f.write(payload)
                            left-=len(payload)
                    dest.chmod(0o755 if mode=='100755' else 0o644)
                require(reader.stdout.read(1)==b'\n','unterminated raw blob frame')
            reader.stdin.close()
            require(reader.wait(timeout=15)==0,'raw blob reader failed')
        finally:
            if reader.poll() is None:
                reader.kill()
