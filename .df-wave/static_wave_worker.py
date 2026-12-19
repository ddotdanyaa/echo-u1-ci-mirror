"""One bounded anonymous public-source scan. Never executes donor code."""
import argparse
from hashlib import sha256
from pathlib import Path
import json
import os
import re
import subprocess
import tempfile
from ir_scan import scan_tree, PINS
from pin import pin_checkout
from merge import canonical, require, sha

RECIPE_FILES=('pin.py','ir_scan.py','requirements-ir.txt','merge.py','static_wave_plan.py','static_wave_worker.py')
REPO=re.compile(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}', re.ASCII)
CAP_PATHS=60000
CAP_TOTAL=450*1024*1024
CAP_BLOB=20*1024*1024

def recipe(root):
    return sha({n:sha256((root/n).read_bytes()).hexdigest() for n in RECIPE_FILES})

def git(env, cwd, *args):
    return subprocess.check_output(['git','-C',str(cwd),'-c','core.hooksPath=/dev/null',
        '-c','credential.helper=','-c','http.followRedirects=false','-c','core.autocrlf=false',
        '-c','submodule.recurse=false',*args], env=env, stderr=subprocess.PIPE,timeout=140)

def scope_sizes(inventory):
    total=0
    require(len(inventory)<=CAP_PATHS,'capacity: too many tracked paths for this worker')
    for line in inventory:
        fields=line.split(b'\t',1)[0].split()
        require(len(fields)==4,'unrecognized inventory record')
        if fields[1]==b'blob':
            size=int(fields[-1])
            require(size<=CAP_BLOB,'capacity: large blob; preserve as unresolved')
            total+=size
    require(total<=CAP_TOTAL,'capacity: oversize tree; no partial success')

def materialize_and_scan(repo,rev):
    require(REPO.fullmatch(repo) and repo.split('/')[1] not in {'.','..'},'invalid public repository')
    require(re.fullmatch(r'[0-9a-f]{40}',rev),'40-character pin required')
    env={k:os.environ[k] for k in ('PATH','LANG','LC_ALL','TZ') if k in os.environ}
    env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL='/dev/null',GIT_TERMINAL_PROMPT='0',GIT_ALLOW_PROTOCOL='https')
    with tempfile.TemporaryDirectory(prefix='df-public-donor-') as name:
        d=Path(name);src=d/'src'; src.mkdir()
        git(env,src,'init')
        git(env,src,'fetch','--no-tags','--no-recurse-submodules','--depth','1',
            'https://github.com/'+repo+'.git',rev)
        require(git(env,src,'rev-parse','FETCH_HEAD').decode().strip()==rev,'fetched revision changed')
        inventory=git(env,src,'ls-tree','-rlz','--full-tree',rev).split(b'\0')
        scope_sizes([r for r in inventory if r])
        git(env,src,'checkout','--detach',rev)
        pin=pin_checkout(src,rev,d/'snap')
        scanned=scan_tree(d/'snap',[r for r in pin['files'] if r['sha256'] is not None])
        require(scanned['parser_bundle']==PINS,'missing or changed parser bundle')
        require(not any(r['reason']=='sha256_mismatch' for r in scanned['unsupported']),'observed bytes changed')
        return pin,scanned

def public_projection(pin,scan):
    """Retain precise structural coordinates but never republish donor snippets or targets."""
    by_path={r['path']:r for r in scan['files']}
    issues={r['path']:r for r in scan['unsupported']}
    require(len(by_path)==len(scan['files']) and len(issues)==len(scan['unsupported']),'duplicate scanner path')
    rows=[]
    for p in pin['files']:
        name=p['path']
        if p['sha256'] is None:
            require(p['scope']=='SUBMODULE_NOT_FETCHED' and name not in by_path,'unresolved inventory mismatch')
            rows.append(dict(**p,status='unsupported',reason='submodule_not_fetched',findings=[]))
            continue
        r=by_path.pop(name)
        require((r['sha256'],r['scope'])==(p['sha256'],p['scope']),'pin/scan mismatch')
        why=issues.pop(name,None)
        require((why is not None)==(r['status']=='unsupported'),'unsupported inventory mismatch')
        rows.append(dict(**p,status=r['status'],language=r['language'],context=r['context'],root=r['root'],
                         reason=why['reason'] if why else None,
                         findings=[{k:v[k] for k in ('id','kind','node_type','span','owner')} for v in r['findings']]))
    require(not by_path and not issues,'unbound path in scanner output')
    links=[{k:v[k] for k in ('id','path','evidence_id','kind','status','reason')} for v in scan['dependencies']]
    return dict(pinned_tree=pin['tree'],source_canonical_ir_id=scan['ir_id'],parser_bundle=scan['parser_bundle'],
                files=rows,unresolved_candidates=links,semantic_completeness=False)

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--recipe',action='store_true')
    a.add_argument('--packet')
    a.add_argument('--wave')
    a.add_argument('--output',type=Path)
    p=a.parse_args()
    root=Path(__file__).parent
    if p.recipe:
        print(recipe(root))
    else:
        packet=json.loads(p.packet)
        require(packet['recipe_sha256']==recipe(root),'published recipe does not match packet')
        require(re.fullmatch(r'[0-9a-f]{64}',p.wave) and re.fullmatch(r'[0-9a-f]{64}',packet['packet_sha256']),'missing versioned identity')
        data=dict(wave_sha256=p.wave,**packet)
        pin,scan=materialize_and_scan(packet['repo'],packet['revision'])
        data['output']=public_projection(pin,scan)
        data['result_sha256']=sha(data)
        p.output.write_bytes(canonical(data)+b'\n')
