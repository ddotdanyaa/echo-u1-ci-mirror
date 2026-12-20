"""Compact pinned transport receipt for the static-only workflow."""
import argparse
from pathlib import Path
import re
from semantic_pack import canonical, digest, need, object_from

FIELDS=('repo','revision','recipe_sha256','packet_sha256','wave_sha256','pinned_tree',
        'result_sha256','native_result_bytes_sha256','ir_bytes_sha256','unit_counts','inventory_counts')

def summarize(manifest, artifact_id, archive_sha256):
    data=object_from(manifest)
    claimed=data.pop('transport_sha256')
    need(data['schema']=='df.packed-static-result/v2' and data['semantic_completeness'] is False
         and digest(canonical(data))==claimed,'invalid transport manifest')
    need(type(artifact_id) is int and artifact_id>0 and bool(re.fullmatch(r'[0-9a-f]{64}',archive_sha256)),'invalid provider artifact identity')
    need(sum(data['inventory_counts'].values())==len(data['members']),'invalid inventory total')
    return dict({x:data[x] for x in FIELDS},artifact_id=artifact_id,archive_sha256=archive_sha256,
                transport_sha256=claimed,member_count=len(data['members']),semantic_completeness=False)

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('manifest',type=Path);a.add_argument('artifact_id',type=int)
    a.add_argument('archive_sha256');a.add_argument('out',type=Path)
    p=a.parse_args()
    with p.out.open('xb') as f:
        f.write(canonical(summarize(p.manifest.read_bytes(),p.artifact_id,p.archive_sha256))+b'\n')
