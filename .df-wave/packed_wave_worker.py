"""One bounded anonymous public-source scan. Never executes donor code."""
import argparse
from hashlib import sha1, sha256
from pathlib import Path, PurePosixPath
import json
import os
import re
import subprocess
import sys
import tempfile
from time import monotonic_ns
from ir_scan import scan_tree, PINS, canonical_id
from oversized_media import CANDIDATE_SUFFIXES, container_kind
from packed_transport import emit, projection_result_sha
from pin import pin_checkout
from git_object_checkout import materialize
from merge import canonical, require, sha

RECIPE_FILES=('pin.py','ir_scan.py','requirements-ir.txt','merge.py','static_wave_plan.py','packed_wave_worker.py','oversized_media.py','packed_transport.py','semantic_pack.py','unit_index.py','git_object_checkout.py')
REPO=re.compile(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}', re.ASCII)
CAP_PATHS=60000
CAP_TOTAL=450*1024*1024
CAP_BLOB=20*1024*1024
CAP_GENERATED_AST=2*1024*1024
CAP_MEDIA_BLOB=100*1024*1024
CAP_MEDIA_TOTAL=160*1024*1024
CAP_TEXT_TOTAL=192*1024*1024
MEDIA_SCOPE='VERIFIED_OVERSIZE_MEDIA'
MEDIA_REASON='verified_oversize_media_not_parsed'
OPAQUE_SCOPE='VERIFIED_OVERSIZE_OPAQUE'
OPAQUE_REASON='verified_oversize_opaque_binary_not_parsed'
DATA_REASON='large_structured_data_chunks_only'
GENERATED_REASON='large_generated_code_chunks_only'
LARGE_TEXT_KINDS=frozenset({'text_data','generated_text','structured_json_text'})
TEXT_CONTROLS=re.compile(rb'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')

def recipe(root):
    return sha({n:sha256((root/n).read_bytes()).hexdigest() for n in RECIPE_FILES})

def git(env, cwd, *args):
    return subprocess.check_output(['git','-C',str(cwd),'-c','core.hooksPath=/dev/null',
        '-c','credential.helper=','-c','http.followRedirects=false','-c','core.autocrlf=false',
        '-c','submodule.recurse=false',*args], env=env, stderr=subprocess.PIPE,timeout=140)

def large_data_path(path):
    rel=PurePosixPath(path)
    parents=tuple(v.lower() for v in rel.parts[:-1])
    parts=set(parents)
    lower=rel.name.lower()
    suffix=rel.suffix.lower()
    if (parents==('dist',) and lower.endswith(('.js.map','.mjs.map','.cjs.map'))
            or parents==('packages','core') and lower=='models.json'
            or rel.parts==('tests','e2e','api','collections','provider-harness.json')):
        return 'structured_json_text'
    if (parents==('src','main','webapp','js') and lower.endswith('.min.js')
            or parents==('crates','goose-mcp','src','autovisualiser','templates','assets')
                and lower=='mermaid.min.js'):
        return 'generated_text'
    if (parents==('website','public','debate_intermediates') and suffix=='.json'
            or parents==('data','cassettes') and suffix in {'.yaml','.yml'}
            or parents[:3]==('tests','docs','listings') and suffix=='.csv'):
        return 'text_data'
    if (('versioned_docs' in parts and lower=='api-typedoc.json')
            or ('data' in parts and rel.suffix.lower()=='.csv')
            or ('memory-tests' in parts and lower.endswith(('-chat-session.json','-transcript.json')))):
        return 'text_data'
    if parents==('tests','features','data') and lower.startswith('test_mesh_') and suffix=='.stl':
        return 'stl_fixture_opaque'
    if (parents[-2:]==('migration','test-files') and lower=='sqlite.db'):
        return 'sqlite_fixture_opaque'
    if 'models' in parts and rel.suffix.lower()=='.onnx':
        return 'onnx_opaque'
    if ('blobs' in parts and any(x.startswith('models--') and x.endswith('-onnx') for x in parts)
            and re.fullmatch(r'[0-9a-f]{64}',lower)):
        return 'content_addressed_onnx_opaque'
    if 'data' in parts and lower.endswith('-idx3-ubyte'):
        return 'idx3_opaque'
    return None

def scope_sizes(inventory):
    total=0
    media_total=0
    text_total=0
    rows={}
    candidates={}
    require(len(inventory)<=CAP_PATHS,'capacity: too many tracked paths for this worker')
    for line in inventory:
        fields=line.split(b'\t',1)
        require(len(fields)==2,'unrecognized inventory record')
        head,path=fields
        meta=head.decode('ascii').split()
        require(len(meta)==4,'unrecognized inventory record')
        mode,kind,obj,size=meta
        path=path.decode('utf-8')
        require(path not in rows and '\\' not in path and
                not re.match(r'^[A-Za-z]:',path) and
                all(x.casefold() not in {'','.','..','.git'} for x in path.split('/')),
                'unrecognized or duplicate inventory path')
        require(re.fullmatch(r'[0-9a-f]{40}',obj),'unrecognized object identity')
        if kind=='commit':
            require(mode=='160000' and size=='-','unrecognized gitlink record')
            rows[path]=(mode,obj,None)
            continue
        require(kind=='blob' and mode in {'100644','100755','120000'} and
                re.fullmatch(r'[0-9]+',size),'unrecognized blob record')
        n=int(size)
        rows[path]=(mode,obj,n)
        total+=n
        data_kind=large_data_path(path) if n>CAP_GENERATED_AST else None
        # A pinned generated bundle can blow up in projection even when its
        # raw bytes fit the ordinary per-file cap. Verify its bytes before
        # admitting it to chunk-only review rather than expanding its AST.
        bounded_generated=(n>CAP_GENERATED_AST and mode=='100644' and data_kind=='generated_text')
        if n>CAP_BLOB or bounded_generated:
            # Executable mode is deliberately not eligible for skipping.
            require(mode=='100644' and n<=CAP_MEDIA_BLOB and
                    (PurePosixPath(path).suffix.lower() in CANDIDATE_SUFFIXES or data_kind is not None),
                    'capacity: unclassified or over-limit large blob')
            if data_kind in LARGE_TEXT_KINDS:
                text_total+=n
            else:
                media_total+=n
            candidates[path]=(obj,n)
    require(total<=CAP_TOTAL,'capacity: oversize tree; no partial success')
    require(media_total<=CAP_MEDIA_TOTAL,'capacity: aggregate media verification limit')
    require(text_total<=CAP_TEXT_TOTAL,'capacity: aggregate structured text limit')
    return rows,candidates

def _binary_stl_framed(raw):
    # The fixture remains opaque; never interpret triangle records.
    if len(raw)<84 or raw.startswith((b'\x7fELF',b'MZ',b'#!',b'PK\x03\x04')):
        return False
    triangles=int.from_bytes(raw[80:84],'little')
    return triangles>0 and len(raw)==84+50*triangles


def _sqlite_fixture_framed(raw):
    # Read only fixed header fields; never open the database or its pages.
    if len(raw)<100 or raw[:16]!=b'SQLite format 3\0':
        return False
    u=lambda a,b:int.from_bytes(raw[a:b],'big')
    page=u(16,18)
    if page==1:
        page=65536
    return (512<=page<=65536 and page & (page-1)==0 and len(raw)%page==0
            and u(28,32)==len(raw)//page and raw[24:28]==raw[92:96]
            and raw[18] in (1,2) and raw[19] in (1,2) and page-raw[20]>=480
            and raw[21:24]==bytes((64,32,32)) and u(44,48) in (1,2,3,4)
            and u(56,60) in (1,2,3) and raw[72:92]==bytes(20))


def classify_large_candidate(path, raw):
    # The caller has already checked ordinary non-executable mode, the
    # supported media suffix, the Git object id, and bounded byte counts.
    data_kind=large_data_path(path)
    if data_kind in LARGE_TEXT_KINDS:
        if data_kind=='structured_json_text':
            # Classify framing only; do not parse or claim JSON validity.
            head=raw[:4096].removeprefix(b'\xef\xbb\xbf').lstrip()[:1]
            tail=raw[-4096:].rstrip()[-1:]
            if (head,tail) not in {(b'{',b'}'),(b'[',b']')}:
                return None
        if data_kind=='generated_text':
            # Generated JavaScript can embed an occasional literal control
            # character. Do not treat binary-like content as a text bundle.
            if b'\0' in raw:
                return None
            control_limit=len(raw)//1024
            if any(i>=control_limit for i,_ in enumerate(TEXT_CONTROLS.finditer(raw))):
                return None
        elif TEXT_CONTROLS.search(raw) is not None:
            return None
        try:
            raw.decode('utf-8')
        except UnicodeDecodeError:
            return None
        return data_kind
    if data_kind=='stl_fixture_opaque':
        return 'opaque_binary' if _binary_stl_framed(raw) else None
    if data_kind=='sqlite_fixture_opaque':
        return 'opaque_binary' if _sqlite_fixture_framed(raw) else None
    if data_kind=='onnx_opaque':
        return 'opaque_binary' if b'\0' in raw else None
    if data_kind=='content_addressed_onnx_opaque':
        return 'opaque_binary' if b'\0' in raw and sha256(raw).hexdigest()==PurePosixPath(path).name.lower() else None
    if data_kind=='idx3_opaque':
        if len(raw)<16 or raw[:4]!=bytes((0,0,8,3)):
            return None
        dims=[int.from_bytes(raw[i:i+4],'big') for i in (4,8,12)]
        return 'opaque_binary' if all(dims) and dims[0]*dims[1]*dims[2]==len(raw)-16 else None
    kind=container_kind(path,raw)
    if kind is not None:
        return kind
    # A NUL-containing blob is not text input. Keep it as opaque binary in
    # inventory, not as verified JPEG or MP4. Never execute/decode it.
    if b'\0' in raw and PurePosixPath(path).suffix.lower() in CANDIDATE_SUFFIXES:
        return 'opaque_binary'
    return None

def verify_media(env,src,candidates):
    result={}
    for path,(obj,n) in sorted(candidates.items()):
        raw=git(env,src,'cat-file','blob',obj)
        h=sha1(f'blob {n}\0'.encode())
        h.update(raw)
        require(len(raw)==n and h.hexdigest()==obj,'exact media object verification failed')
        format_id=classify_large_candidate(path,raw)
        require(format_id is not None,'capacity: large blob has untrusted media framing')
        result[path]=(sha256(raw).hexdigest(),format_id)
    return result

def materialize_and_scan(repo,rev,*,packed_packet=None):
    require(REPO.fullmatch(repo) and repo.split('/')[1] not in {'.','..'} and not repo.lower().endswith('.git'),'invalid public repository')
    require(re.fullmatch(r'[0-9a-f]{40}',rev),'40-character pin required')
    started=monotonic_ns()
    def progress(phase, **counts):
        event=dict(phase=phase,elapsed_ms=(monotonic_ns()-started)//1_000_000,**counts)
        print('DF_PROGRESS '+canonical(event).decode('utf-8'),file=sys.stderr,flush=True)

    env={k:os.environ[k] for k in ('PATH','LANG','LC_ALL','TZ') if k in os.environ}
    env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL='/dev/null',GIT_TERMINAL_PROMPT='0',GIT_ALLOW_PROTOCOL='https')
    with tempfile.TemporaryDirectory(prefix='df-public-donor-') as name:
        d=Path(name);src=d/'src'; src.mkdir()
        home=d/'home'; home.mkdir()
        env.update(HOME=str(home),XDG_CONFIG_HOME=str(home))
        git(env,src,'init')
        progress('fetch_started')
        git(env,src,'fetch','--no-tags','--no-recurse-submodules','--depth','1',
            'https://github.com/'+repo+'.git',rev)
        require(git(env,src,'rev-parse','FETCH_HEAD').decode().strip()==rev,'fetched revision changed')
        progress('fetch_verified')
        inventory=git(env,src,'ls-tree','-rlz','--full-tree',rev).split(b'\0')
        original_tree=git(env,src,'rev-parse',rev+'^{tree}').decode().strip()
        rows,candidates=scope_sizes([r for r in inventory if r])
        progress('inventory_checked',tracked_paths=len(rows),large_candidates=len(candidates))
        media=verify_media(env,src,candidates)
        progress('large_objects_verified',large_candidates=len(media))
        materialize(env,src,rev,rows,git)
        pin=pin_checkout(src,rev,d/'snap')
        pinned={r['path']:r for r in pin['files']}
        require(pin['revision']==rev and pin['tree']==original_tree and
                len(pinned)==len(pin['files']) and set(pinned)==set(rows) and
                all((pinned[p]['mode'],pinned[p]['git_object'],pinned[p]['bytes'])==row
                    for p,row in rows.items()),'checkout does not match exact inventory')
        progress('checkout_pinned',tracked_paths=len(pinned))
        deferred_large={}
        for path,(digest,format_id) in list(media.items()):
            r=pinned[path]
            require(r['scope']=='SOURCE' and r['sha256']==digest,'large blob pin changed after classification')
            if format_id in LARGE_TEXT_KINDS:
                deferred_large[path]=format_id
                del media[path]
            else:
                r.update(scope=OPAQUE_SCOPE if format_id=='opaque_binary' else MEDIA_SCOPE, media_container=format_id)
        # Bounded text fixtures and generated bundles enter complete chunk review,
        # not parser coverage or a license to omit an executable file.
        deferred=set(deferred_large)
        for row in pin['files']:
            path=row['path']; parts=PurePosixPath(path).parts
            if (row['scope']=='SOURCE' and row['mode']=='100644' and row['bytes']>2*1024*1024
                    and PurePosixPath(path).suffix.lower()=='.json' and len(parts)>=3
                    and any(a in {'test','tests'} and b in {'fixture','fixtures','data'}
                            for a,b in zip(parts,parts[1:]))):
                deferred.add(path)
        progress('scan_started',deferred_text=len(deferred),opaque_or_media=len(media))
        scanned=scan_tree(d/'snap',[r for r in pin['files'] if
                                   r['sha256'] is not None and r['path'] not in media and r['path'] not in deferred])
        for path in sorted(deferred):
            if deferred_large.get(path)=='generated_text':
                language='javascript';source_context='generated_code';reason=GENERATED_REASON
            elif path in deferred_large:
                language=('json' if deferred_large[path]=='structured_json_text' else
                          PurePosixPath(path).suffix.lower().removeprefix('.'))
                source_context='generated_data' if language=='json' else 'data'
                reason=DATA_REASON
            else:
                language='json';source_context='test';reason='large_test_json_chunk_review'
            scanned['files'].append(dict(path=path,sha256=pinned[path]['sha256'],scope='SOURCE',
                language=language,context=source_context,status='unsupported',root=None,findings=[]))
            scanned['unsupported'].append(dict(path=path,language=language,reason=reason))
        for path in sorted(media):
            scope=pinned[path]['scope']
            scanned['files'].append(dict(path=path,sha256=pinned[path]['sha256'],scope=scope,
                                         language=None,context='source',status='unsupported',
                                         media_container=pinned[path]['media_container'],
                                         root=None,findings=[]))
            scanned['unsupported'].append(dict(path=path,language=None,reason=OPAQUE_REASON if scope==OPAQUE_SCOPE else MEDIA_REASON))
        if media or deferred:
            scanned['files'].sort(key=lambda row:row['path'])
            scanned['unsupported'].sort(key=lambda row:row['path'])
            del scanned['ir_id']
            scanned['ir_id']=canonical_id(scanned)
        require(len(scanned['files'])==sum(r['sha256'] is not None for r in pin['files']) and
                {r['path'] for r in scanned['files']}=={r['path'] for r in pin['files'] if r['sha256'] is not None},
                'scanner coverage differs from verified tree')
        require(scanned['parser_bundle']==PINS,'missing or changed parser bundle')
        require(not any(r['reason']=='sha256_mismatch' for r in scanned['unsupported']),'observed bytes changed')
        progress('scan_finished',scanned_records=len(scanned['files']),unsupported=len(scanned['unsupported']))
        if packed_packet is not None:
            progress('pack_started')
            header, destination=packed_packet
            result=dict(header,output=public_projection(pin,scanned))
            result['result_sha256']=projection_result_sha(result)
            emit(destination,d/'snap',result)
            progress('pack_finished')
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
        binary_routes={MEDIA_SCOPE:MEDIA_REASON, OPAQUE_SCOPE:OPAQUE_REASON}
        if p['scope'] in binary_routes or why and why['reason'] in binary_routes.values():
            require(p['scope'] in binary_routes and why and why['reason']==binary_routes[p['scope']] and
                    p['mode']=='100644' and CAP_BLOB<p['bytes']<=CAP_MEDIA_BLOB and
                    p['media_container']==r.get('media_container') and
                    ((p['scope']==OPAQUE_SCOPE)==(p['media_container']=='opaque_binary')) and
                    r['root'] is None and r['findings']==[],
                    'unsafe media/binary projection')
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
    a.add_argument('--packed-output',type=Path)
    p=a.parse_args()
    root=Path(__file__).parent
    if p.recipe:
        print(recipe(root))
    else:
        packet=json.loads(p.packet)
        require(packet['recipe_sha256']==recipe(root),'published recipe does not match packet')
        require(re.fullmatch(r'[0-9a-f]{64}',p.wave) and re.fullmatch(r'[0-9a-f]{64}',packet['packet_sha256']),'missing versioned identity')
        data=dict(wave_sha256=p.wave,**packet)
        require((p.output is None)!=(p.packed_output is None),'select exactly one output mode')
        if p.packed_output is not None:
            materialize_and_scan(packet['repo'],packet['revision'],packed_packet=(data,p.packed_output))
        else:
            pin,scan=materialize_and_scan(packet['repo'],packet['revision'])
            data['output']=public_projection(pin,scan)
            data['result_sha256']=sha(data)
            p.output.write_bytes(canonical(data)+b'\n')
