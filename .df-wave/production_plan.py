"""Plan one bounded matrix for screened public source. The runner cap is independent."""
from static_wave_plan import (MAX_JOBS, MAX_INPUT_BYTES, MAX_ALLOWLIST_BYTES,
    SHA256, PlanError, require, read_json, repo_name, valid_hex,
    build_plan as plan_one, digest, canonical)
import argparse
from pathlib import Path
import sys

MAX_PRODUCTION_JOBS=200

def build_plan(wave, approved, expected_wave_sha256=None):
    require(isinstance(wave,dict) and set(wave)=={'jobs'},'bad production request')
    jobs=wave['jobs']
    require(isinstance(jobs,list) and 1<=len(jobs)<=MAX_PRODUCTION_JOBS,'production matrix size')
    seen=set()
    for row in jobs:
        require(isinstance(row,dict),'malformed production row')
        repo=repo_name(row.get('repo'))
        require(repo not in seen,'duplicate repository in production matrix')
        seen.add(repo)
    # Each entry is independently validated by the existing narrow planner.
    # Grouping is not part of identity; every packet hash uses the frozen recipe.
    rows=[]
    for i in range(0,len(jobs),MAX_JOBS):
        rows.extend(plan_one({'jobs':jobs[i:i+MAX_JOBS]},approved)['matrix']['include'])
    rows.sort(key=lambda r:r['repo'])
    normalized=[]
    for j in jobs:
        listed={**j,'repo':repo_name(j['repo']),'policy_tags':sorted(j['policy_tags'])}
        normalized.append(listed)
    normalized.sort(key=lambda r:r['repo'])
    wave_id=digest({'schema':'df-static-wave-v1','jobs':normalized})
    if expected_wave_sha256 is not None:
        valid_hex(expected_wave_sha256,SHA256,'expected wave SHA-256')
        require(wave_id==expected_wave_sha256,'wave SHA-256 mismatch')
    return {'wave_sha256':wave_id,'matrix':{'include':rows},'expected_receipts':[dict(j,wave_sha256=wave_id) for j in rows]}

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--approved-repos',type=Path,required=True)
    a.add_argument('--expected-wave-sha256',required=True)
    args=a.parse_args()
    try:
        with args.approved_repos.open('rb') as f: approved=read_json(f,MAX_ALLOWLIST_BYTES)
        wave=read_json(sys.stdin.buffer,MAX_INPUT_BYTES)
        print(canonical(build_plan(wave,approved,args.expected_wave_sha256)))
    except (OSError,ValueError,RecursionError) as e:
        print(f'production plan refused: {e}',file=sys.stderr)
        raise SystemExit(2)
