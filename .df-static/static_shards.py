"""Plan, run and verify machine-only static shards without executing donor code."""
import argparse
import json
from pathlib import Path
import tempfile
from ir_scan import canonical_id, scan_tree, PINS
from pin import pin_checkout
from merge import canonical, require, sha

def layout(pin, count):
    require(type(count) is int and 1<=count<=20,'slot cap')
    files=pin['files']
    require(files and len(files)==len({r['path'] for r in files}),'bad inventory')
    buckets=[[] for _ in range(min(count,len(files)))]
    loads=[0]*len(buckets)
    for r in sorted(files,key=lambda v:(-(v['bytes'] or 1),v['path'])):
        i=min(range(len(buckets)),key=lambda i:(loads[i],len(buckets[i]),i))
        buckets[i].append(r)
        loads[i]+=r['bytes'] or 1
    return [{'index':idx,'paths':sorted(rows,key=lambda x:x['path'])} for idx,rows in enumerate(buckets)]

def create_plan(pin,count):
    d=dict(schema='df.static-shards/v1',revision=pin['revision'],tree=pin['tree'],pin_sha256=sha(pin),shards=layout(pin,count))
    return dict(d,plan_sha256=sha(d))

def verify_plan(pin,plan):
    require(plan==create_plan(pin,len(plan['shards'])),'noncanonical or stale shard plan')

def execute(snapshot,pin,plan,idx):
    verify_plan(pin,plan)
    require(0<=idx<len(plan['shards']),'invalid shard index')
    s=plan['shards'][idx]
    given=[r for r in s['paths'] if r['sha256'] is not None]
    excluded=[r for r in s['paths'] if r['sha256'] is None]
    require(all(r['scope']=='SUBMODULE_NOT_FETCHED' for r in excluded),'unexpected digestless object')
    d=dict(plan_sha256=plan['plan_sha256'],index=idx,
           scan=scan_tree(snapshot,given),unfetched=excluded)
    return dict(d,shard_sha256=sha(d))

def join(pin,plan,returns):
    verify_plan(pin,plan)
    expected={s['index']:s['paths'] for s in plan['shards']}
    seen=set()
    files=[]; unresolved=[]; deps=[]; unfetched=[]
    for r in returns:
        i=r['index']
        require(i in expected and i not in seen,'extra/duplicate shard')
        require(r['plan_sha256']==plan['plan_sha256'] and r['shard_sha256']==sha({k:v for k,v in r.items() if k!='shard_sha256'}),'wrong output version or checksum')
        scan=r['scan']
        require(scan['parser_bundle']==PINS and scan['ir_id']==canonical_id({k:v for k,v in scan.items() if k!='ir_id'}),'wrong parser versions or IR checksum')
        require([(v['path'],v['sha256'],v['scope']) for v in scan['files']]==
                [(v['path'],v['sha256'],v['scope']) for v in expected[i] if v['sha256'] is not None],
                'shard files do not match pin partition')
        require(r['unfetched']==[v for v in expected[i] if v['sha256'] is None],'missing submodule record')
        require(sorted(v['path'] for v in scan['unsupported'])==sorted(v['path'] for v in scan['files'] if v['status']=='unsupported'),
                'unsupported inventory mismatch')
        files.extend(scan['files']); unresolved.extend(scan['unsupported']); deps.extend(scan['dependencies']); unfetched.extend(r['unfetched'])
        seen.add(i)
    require(seen==set(expected),'missing shard')
    return dict(plan_sha256=plan['plan_sha256'],files=sorted(files,key=lambda v:v['path']),
                unsupported=sorted(unresolved,key=lambda v:v['path']),dependencies=sorted(deps,key=canonical),
                unfetched=sorted(unfetched,key=lambda v:v['path']), semantic_completeness=False)

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('checkout',type=Path);a.add_argument('rev');a.add_argument('output',type=Path)
    a.add_argument('--slots',type=int,default=20)
    options=a.add_mutually_exclusive_group()
    options.add_argument('--shard',type=int);options.add_argument('--collect-dir',type=Path)
    args=a.parse_args()
    with tempfile.TemporaryDirectory() as t:
        loc=Path(t)/'snapshot';pin=pin_checkout(args.checkout,args.rev,loc)
        plan=create_plan(pin,args.slots)
        if args.collect_dir is not None:
            results=[json.loads(path.read_bytes()) for path in sorted(args.collect_dir.rglob('df-static-*.json'))]
            result=join(pin,plan,results)
        elif args.shard is None:
            result=join(pin,plan,[execute(loc,pin,plan,i) for i in range(len(plan['shards']))])
            print(f"{len(plan['shards'])} shards; {len(result['files'])} files; {len(result['unsupported'])} unsupported; {len(result['unfetched'])} unfetched")
        else:
            result=execute(loc,pin,plan,args.shard)
        args.output.write_bytes(canonical(result)+b'\n')
