"""Public static transport: no donor source bytes, destinations or snippets."""
from pathlib import PurePosixPath
from collections import defaultdict
from hashlib import sha256
import unicodedata

import semantic_pack as sp
from merge import require
from unit_index import index_file

SCHEMA='df.packed-static-result/v2'
MAX_PROJECTION=192*1024*1024
SHARD_BUDGET=64*1024*1024
MAX_ROOT_PROJECTION=3*1024*1024*1024


def _text(raw):
    try:
        return all(unicodedata.category(c) != 'Cc' or c in '\t\r\n'
                   for c in raw.decode('utf-8'))
    except UnicodeError:
        return False


def canonical_fragments(value):
    """Same canonical JSON, with bounded fragments for the large owned arrays."""
    require(type(value) is dict,'canonical transport root must be an object')
    yield b'{'
    for i,k in enumerate(sorted(value)):
        if i:
            yield b','
        yield sp.canonical(k)
        yield b':'
        item=value[k]
        if k=='output' and type(item) is dict:
            yield from canonical_fragments(item)
        elif k in {'files','unresolved_candidates'} and type(item) is list:
            yield b'['
            for j,row in enumerate(item):
                if j:
                    yield b','
                yield sp.canonical(row)
            yield b']'
        else:
            yield sp.canonical(item)
    yield b'}'


def bounded_measure(data, *, limit):
    total=0
    digest=sha256()
    for part in canonical_fragments(data):
        total+=len(part)
        require(total<=limit,'transport: root projection exceeds bounded streaming route')
        digest.update(part)
    return total,digest.hexdigest()


def projection_result_sha(payload):
    return bounded_measure(payload,limit=MAX_ROOT_PROJECTION)[1]


def projection_groups(projection, *, budget, hard_limit=None):
    """Cover each exact pinned path and its graph once without changing root IR."""
    hard_limit=budget if hard_limit is None else hard_limit
    require(0<budget<=hard_limit,'invalid transport shard bounds')
    files=projection['files']
    known={r['path'] for r in files}
    require(len(known)==len(files),'transport shard duplicate path')
    graph=defaultdict(list)
    for edge in projection['unresolved_candidates']:
        require(edge['path'] in known,'transport shard orphan path')
        graph[edge['path']].append(edge)
    paths=[]
    edges=[]
    n=0
    for row in files:
        related=graph.get(row['path'],[])
        # Stable upper estimate for the actual canonical arrays; full bytes are checked below.
        add=len(sp.canonical(row))+1+sum(len(sp.canonical(e))+1 for e in related)
        if add>hard_limit:
            path_hash=sha256(row['path'].encode('utf-8')).hexdigest()
            require(False,'transport: a single path projection exceeds sharding budget '
                    f'path_sha256={path_hash} projection_bytes={add} '
                    f'source_bytes={row["bytes"]} limit={hard_limit}')
        if paths and n+add>budget:
            yield paths, edges
            paths=[];edges=[];n=0
        paths.append(row)
        edges.extend(related)
        n+=add
    if paths:
        yield paths, edges


def verified_groups(result, *, root_projection_sha256, root_result_bytes_sha256, native, ir, partition):
    projection=result['output']
    if not partition:
        context=sp.NativeProjection.from_worker(result,native,ir,result_sha256=result['result_sha256'],byte_budget=MAX_PROJECTION)
        yield projection['files'], native, ir, result['result_sha256'], context, None
        return
    header={k:v for k,v in result.items() if k not in ('output','result_sha256')}
    root_header={k:v for k,v in projection.items() if k not in ('files','unresolved_candidates')}
    for seq,(rows,edges) in enumerate(projection_groups(projection,budget=SHARD_BUDGET,hard_limit=MAX_PROJECTION*9//10)):
        fragment=dict(root_header,files=rows,unresolved_candidates=edges)
        root_binding=dict(index=seq,root_result_sha256=result['result_sha256'],
                          root_projection_sha256=root_projection_sha256,
                          root_result_bytes_sha256=root_result_bytes_sha256)
        signed=dict(header,projection_shard=root_binding,output=fragment)
        signed['result_sha256']=sp.digest(sp.canonical(signed))
        native_shard=sp.canonical(signed)
        ir_shard=sp.canonical(fragment)
        context=sp.NativeProjection.from_worker(signed,native_shard,ir_shard,
                    result_sha256=signed['result_sha256'],byte_budget=MAX_PROJECTION)
        receipt=dict(root_binding,result_sha256=signed['result_sha256'],
                     result_bytes_sha256=sp.digest(native_shard),ir_sha256=sp.digest(ir_shard),path_count=len(rows))
        yield rows, native_shard, ir_shard, signed['result_sha256'], context, receipt


def emit(destination, snapshot, result):
    projection=result['output']
    projection_size,root_projection_sha256=bounded_measure(projection,limit=MAX_ROOT_PROJECTION)
    native_size,root_result_bytes_sha256=bounded_measure(result,limit=MAX_ROOT_PROJECTION)
    partition=max(native_size,projection_size)>MAX_PROJECTION
    if partition:
        native=None;ir=None
    else:
        ir=sp.canonical(projection)
        native=sp.canonical(result)
        require(len(ir)==projection_size and len(native)==native_size and
                sp.digest(ir)==root_projection_sha256 and sp.digest(native)==root_result_bytes_sha256,
                'canonical streaming and bounded bytes disagree')
    destination.mkdir(mode=0o700,parents=False,exist_ok=False)
    members=[]
    unit_counts={}
    inventory_counts={}
    shards=[]
    i=0
    for group,native_group,ir_group,group_result_sha,context,shard in verified_groups(result,
        root_projection_sha256=root_projection_sha256,root_result_bytes_sha256=root_result_bytes_sha256,
        native=native,ir=ir,partition=partition):
        if shard is not None:
            shards.append(shard)
        native,ir=native_group,ir_group
        for r in group:
            p=r['path']
            entry=dict(path=p,mode=r['mode'],git_object=r['git_object'],
                       source_sha256=r['sha256'],bytes=r['bytes'],scope=r['scope'])
            raw=None
            if r['scope']=='SOURCE' and PurePosixPath(p).suffix.lower() not in sp.MEDIA:
                raw=(snapshot/p).read_bytes()
                require(sp.digest(raw)==r['sha256'] and len(raw)==r['bytes'],'packing: source pin changed')
            if raw is None or not _text(raw):
                why={'VERIFIED_OVERSIZE_MEDIA':'verified_media','VERIFIED_OVERSIZE_OPAQUE':'verified_opaque_binary','SYMLINK_NOT_FOLLOWED':'symlink_not_followed',
                     'SUBMODULE_NOT_FETCHED':'submodule_not_fetched'}.get(r['scope'],'media' if raw is None else 'binary')
                entry.update(disposition='INVENTORY_ONLY',reason=why,packets=[])
            else:
                if not (r['status']=='parsed' or r['reason'] in ('no_adapter','parse_error','large_test_json_chunk_review','large_structured_data_chunks_only')):
                    reason=r['reason']
                    diagnostic=reason if reason in (
                        'extractor_failed','parser_plugin_failed','parser_returned_no_tree',
                        'parser_plugin_unavailable_or_unpinned','unreadable_regular_file',
                        'sha256_mismatch','non_utf8_or_binary','out_of_source_scope'
                    ) else 'unclassified'
                    require(False,'transport: unsupported text has an unresolved scanner failure '
                            f'path_sha256={sp.digest(p.encode("utf-8"))} reason={diagnostic}')
                b=sp.build(raw,native,ir,repo=result['repo'],revision=result['revision'],
                           tree=projection['pinned_tree'],path=p,result_sha256=group_result_sha,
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
            if shard is not None:
                entry['projection_shard_sha256']=shard['result_sha256']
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
            i+=1
    require(len(members)==len(projection['files']),'transport shard path coverage changed')
    summary={k:v for k,v in result.items() if k!='output'}
    summary.update(schema=SCHEMA, native_result_bytes_sha256=root_result_bytes_sha256,
                   ir_bytes_sha256=root_projection_sha256,members=members,
                   projection_shards=shards,
                   pinned_tree=projection['pinned_tree'],source_canonical_ir_id=projection['source_canonical_ir_id'],
                   unit_counts=unit_counts,inventory_counts=inventory_counts,
                   parser_bundle=projection['parser_bundle'],semantic_completeness=False)
    summary['transport_sha256']=sp.digest(sp.canonical(summary))
    with (destination/'manifest.json').open('xb') as f:
        f.write(sp.canonical(summary))
    return summary
