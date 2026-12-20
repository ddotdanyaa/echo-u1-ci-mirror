"""Public static transport: no donor source bytes, destinations or snippets."""
from pathlib import PurePosixPath
import unicodedata

import semantic_pack as sp
from merge import require
from unit_index import index_file

SCHEMA='df.packed-static-result/v2'
MAX_PROJECTION=192*1024*1024


def _text(raw):
    try:
        return all(unicodedata.category(c) != 'Cc' or c in '\t\r\n'
                   for c in raw.decode('utf-8'))
    except UnicodeError:
        return False


def emit(destination, snapshot, result):
    projection=result['output']
    ir=sp.canonical(projection)
    native=sp.canonical(result)
    require(max(len(native),len(ir))<=MAX_PROJECTION,'transport: native projection exceeds validated recipe budget')
    context=sp.NativeProjection.from_worker(result,native,ir,result_sha256=result['result_sha256'],byte_budget=MAX_PROJECTION)
    destination.mkdir(mode=0o700,parents=False,exist_ok=False)
    members=[]
    unit_counts={}
    inventory_counts={}
    for i,r in enumerate(projection['files']):
        p=r['path']
        entry=dict(path=p,mode=r['mode'],git_object=r['git_object'],
                   source_sha256=r['sha256'],bytes=r['bytes'],scope=r['scope'])
        raw=None
        if r['scope']=='SOURCE' and PurePosixPath(p).suffix.lower() not in sp.MEDIA:
            raw=(snapshot/p).read_bytes()
            require(sp.digest(raw)==r['sha256'] and len(raw)==r['bytes'],'packing: source pin changed')
        if raw is None or not _text(raw):
            why={'VERIFIED_OVERSIZE_MEDIA':'verified_media','SYMLINK_NOT_FOLLOWED':'symlink_not_followed',
                 'SUBMODULE_NOT_FETCHED':'submodule_not_fetched'}.get(r['scope'],'media' if raw is None else 'binary')
            entry.update(disposition='INVENTORY_ONLY',reason=why,packets=[])
        else:
            require(r['status']=='parsed' or r['reason'] in ('no_adapter','parse_error','large_test_json_chunk_review'),
                    'transport: unsupported text has an unresolved scanner failure')
            b=sp.build(raw,native,ir,repo=result['repo'],revision=result['revision'],
                       tree=projection['pinned_tree'],path=p,result_sha256=result['result_sha256'],
                       raw_sha256=r['sha256'],context=context)
            packets=[]
            graph=[]
            for h in b['handoffs']:
                graph=h['unresolved_candidates']
                chunks=lambda c:{k:v for k,v in c.items() if k!='content_b64'}
                packets.append({k:v for k,v in h.items()
                                if k not in ('primary','context','unresolved_candidates')} |
                                dict(primary=chunks(h['primary']),context=[chunks(c) for c in h['context']]))
            entry.update(disposition='TEXT',reason=r['reason'],index=b['index'],index_sha256=b['index_sha256'],
                         packets=packets,findings=r['findings'],unresolved_graph=graph)
        disposition=entry['disposition']
        inventory_counts[disposition]=inventory_counts.get(disposition,0)+1
        entry['unit_index']=index_file(entry,raw if disposition=='TEXT' else None)
        entry['unit_index_sha256']=sp.digest(sp.canonical(entry['unit_index']))
        for unit in entry['unit_index']:
            route=unit['route']
            unit_counts[route]=unit_counts.get(route,0)+1
        payload=sp.canonical(entry)
        name=f'path-{i:06}.json'
        with (destination/name).open('xb') as f:
            f.write(payload)
        members.append(dict(name=name,path=p,bytes=len(payload),sha256=sp.digest(payload)))
    summary={k:v for k,v in result.items() if k!='output'}
    summary.update(schema=SCHEMA, native_result_bytes_sha256=sp.digest(native),
                   ir_bytes_sha256=sp.digest(ir),members=members,
                   pinned_tree=projection['pinned_tree'],source_canonical_ir_id=projection['source_canonical_ir_id'],
                   unit_counts=unit_counts,inventory_counts=inventory_counts,
                   parser_bundle=projection['parser_bundle'],semantic_completeness=False)
    summary['transport_sha256']=sp.digest(sp.canonical(summary))
    with (destination/'manifest.json').open('xb') as f:
        f.write(sp.canonical(summary))
    return summary
