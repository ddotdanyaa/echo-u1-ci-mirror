"""Static handoff builder. Freeze the index SHA in an independent trusted receipt.

All byte intervals are zero-based, half-open. Ownership of a finding is by
start byte; intersections with other units are context, never primary credit.
The IR address is over the actual JSON blob supplied, not a scanner's ID.
Neither coverage nor IR extraction is semantic completeness.
"""
import argparse
from copy import deepcopy
import base64
import errno
from bisect import bisect_right
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
from uuid import uuid4

MAX_PRIMARY = 90 * 1024
CONTEXT = 1024
SHA = re.compile(r"[0-9a-f]{64}")
GIT_ID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
MEDIA = frozenset(".png .jpeg .jpg .gif .svg .webp .ico .bmp .tiff .avif .mp3 .ogg .wav .webm .mp4 .mov .pdf .woff .woff2 .ttf .otf".split())


def digest(data):
    return sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def object_from(data):
    def pairs(items):
        d = dict(items)
        need(len(d) == len(items), "duplicate JSON key")
        return d

    value = json.loads(data.decode("utf-8"), object_pairs_hook=pairs)
    need(isinstance(value, dict), "expected JSON object")
    canonical(value)  # Reject non-finite numbers, invalid surrogates, etc.
    return value


def rows(obj, key):
    value = obj.get(key)
    need(isinstance(value, list) and all(isinstance(row, dict) for row in value), f"missing or invalid {key}")
    return value


def by_path(obj, path):
    records = [row for row in rows(obj, "files") if row.get("path") == path]
    need(len(records) == 1, "expected exactly one IR file row")
    return records[0]


def valid_span(finding, size):
    span = finding.get('span')
    need(isinstance(span, dict), "finding without span")
    a, b = span.get('start_byte'), span.get('end_byte')
    need(type(a) is int and type(b) is int and 0 <= a <= b <= size, "finding span outside pinned bytes")
    return span


def utf8_floor(raw, point):
    while point < len(raw) and (raw[point] & 0xC0) == 0x80:
        point -= 1
    return point


def partition(raw, hints):
    """Use cached block ends first, then newline, then UTF-8 byte boundary.

    Hints cannot consume coverage and are frozen with the resulting map.
    A very long line still cannot exceed the transport limit.
    """
    cap, size = MAX_PRIMARY, len(raw)
    need(all(type(i) is int and 0 < i < size and utf8_floor(raw, i) == i for i in hints),
         "block hint not an interior UTF-8 byte boundary")
    hints = tuple(sorted(set(hints)))
    start = 0
    while size - start > cap:
        limit = start + cap
        hint_idx = bisect_right(hints, limit) - 1
        block = hints[hint_idx] if hint_idx >= 0 else 0
        newline = raw.rfind(b'\n', start + cap // 2, limit) + 1
        end = block if block >= start + cap // 2 else newline
        if end <= start:
            end = utf8_floor(raw, limit)
        yield start, end
        start = end
    yield start, size


def chunk(raw, start, end):
    data = raw[start:end]
    return dict(start_byte=start, end_byte=end, sha256=digest(data),
                content_b64=base64.b64encode(data).decode('ascii'))



def _path_graph(row, graph, path, size):
    finding_map = {}
    for finding in rows(row, 'findings'):
        fid = finding.get('id')
        need(isinstance(fid, str) and bool(fid) and fid not in finding_map, 'missing or duplicate finding id')
        finding_map[fid] = valid_span(finding, size)
    edges = {}
    for edge in graph:
        if edge.get('path') != path:
            continue
        eid, fid = edge.get('id'), edge.get('evidence_id')
        need(isinstance(eid, str) and bool(eid) and eid not in edges, 'invalid graph candidate id')
        need(isinstance(fid, str) and fid in finding_map and edge.get('status') == 'unresolved_candidate'
             and isinstance(edge.get('reason'), str) and bool(edge['reason']), 'invalid unresolved candidate context')
        edges[eid] = dict(edge, evidence_span=finding_map[fid])

    return finding_map, edges

class NativeProjection:
    """Process-local cache of one verified result/projection, never a new authority."""
    def __init__(self, result_bytes, ir_bytes, *, result_sha256):
        need(all(type(b) is bytes and 0 < len(b) <= 64 * 1024 * 1024 for b in (result_bytes, ir_bytes)),
             'expected bounded exact native bytes')
        result = object_from(result_bytes)
        projected = result.get('output')
        need(isinstance(projected, dict) and projected.get('semantic_completeness') is False,
             'invalid native projection')
        encoded = canonical(projected)
        need(ir_bytes == encoded or canonical(object_from(ir_bytes)) == encoded,
             'bytes do not encode native projection')
        payload = {k:v for k,v in result.items() if k != 'result_sha256'}
        need(result.get('result_sha256') == result_sha256 == digest(canonical(payload)),
             'native result digest mismatch')
        self._bind(result, projected, result_bytes, ir_bytes, result_sha256)

    @classmethod
    def from_worker(cls,result,result_bytes,ir_bytes,*,result_sha256,byte_budget):
        """For an in-process pinned scan only, never on a downloaded JSON blob."""
        need(type(byte_budget) is int and 0<byte_budget<=192*1024*1024
             and all(type(b) is bytes and 0<len(b)<=byte_budget for b in (result_bytes,ir_bytes)),
             'trusted worker projection bound exceeded')
        projected=result.get('output') if type(result) is dict else None
        need(type(projected) is dict and projected.get('semantic_completeness') is False
             and result_bytes==canonical(result) and ir_bytes==canonical(projected),
             'worker byte representation disagrees with constructed scan')
        payload={k:v for k,v in result.items() if k!='result_sha256'}
        need(result.get('result_sha256')==result_sha256==digest(canonical(payload)),
             'worker payload digest mismatch')
        context=cls.__new__(cls)
        context._bind(result,projected,result_bytes,ir_bytes,result_sha256)
        return context

    def _bind(self,result,projected,result_bytes,ir_bytes,result_sha256):
        self.__bound = (result_bytes, ir_bytes, result_sha256)
        self.__native = (result.get('repo'),result.get('revision'),projected.get('pinned_tree'),
                         result.get('packet_sha256'),projected.get('source_canonical_ir_id'),
                         digest(result_bytes),digest(ir_bytes))
        self.__paths = {}
        for row in rows(projected,'files'):
            if isinstance(row.get('path'), str):
                self.__paths.setdefault(row['path'], []).append(row)
        self.__graph = {}
        for edge in rows(projected,'unresolved_candidates'):
            if isinstance(edge.get('path'),str):
                self.__graph.setdefault(edge['path'], []).append(edge)

    def verify_inputs(self, result_bytes, ir_bytes, result_sha256):
        need((result_bytes, ir_bytes, result_sha256) == self.__bound, 'reused native context input mismatch')
        return self.__native

    def snapshot_path(self,path):
        found = self.__paths.get(path,[])
        need(len(found)==1, 'expected exactly one IR file row')
        return deepcopy(found[0]), deepcopy(self.__graph.get(path,[]))


def _index_material(raw, row, projected_file, binding, ir_ref, finding_map, edges, block_hints):
    """Derive one index from already authenticated exact source and IR material."""
    path = binding['path']
    scope = row['scope']
    media = PurePosixPath(path).suffix.lower() in MEDIA
    try:
        raw.decode('utf-8')
        is_text = b'\x00' not in raw
    except UnicodeError:
        is_text = False
    if scope == 'SYMLINK_NOT_FOLLOWED':
        disposition = 'symlink_not_followed'
    elif media:
        disposition = 'media'
    elif not is_text:
        disposition = 'binary'
    else:
        disposition = 'text'
    hints = tuple(block_hints)
    need(disposition == 'text' or not hints, 'block hints only for text')
    ranges = list(partition(raw, hints)) if disposition == 'text' else []
    units = [dict(unit_id=f'u-{a}-{b}', start_byte=a, end_byte=b, sha256=digest(raw[a:b])) for a, b in ranges]
    index = dict(schema='df.semantic_index/1', binding=binding, ir=ir_ref, disposition=disposition,
                 scanner_status=row['status'], scanner_reason=projected_file.get('reason'), scope=scope,
                 bytes=len(raw), max_primary_bytes=MAX_PRIMARY, context_bytes=CONTEXT,
                 block_hints=sorted(set(hints)), units=units,
                 unresolved_graph_sha256=digest(canonical([edges[eid] for eid in sorted(edges)])),
                 excluded_finding_ids=sorted(finding_map) if disposition != 'text' else [])
    index_sha256 = digest(canonical(index))
    return index, index_sha256


def build(raw, result_json, ir_json, *, repo, revision, tree, path, result_sha256, raw_sha256,
          ir_kind='native_projection', block_hints=(), context=None):
    """Build from caller-authenticated result digest and exact pinned bytes.

    For native projection pass the worker output object as JSON, e.g. its
    canonical encoding; bind the actual IR bytes too, independently of the
    native result's canonical payload digest. For local full IR pass genuine
    scanner JSON whose canonical id is committed by the same native result.
    This layer does not authenticate GitHub or pin provenance itself.
    """
    need(all(isinstance(x, bytes) for x in (raw, result_json, ir_json)), 'expected exact byte inputs')
    need(isinstance(repo, str) and re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo), 'invalid repo')
    need(all(isinstance(x, str) and GIT_ID.fullmatch(x) for x in (revision, tree)), 'invalid revision/tree pin')
    need(isinstance(path, str) and not re.search(r'[\\\x00]|^[A-Za-z]:', path)
         and all(part not in {'', '.', '..'} for part in path.split('/')), 'invalid repository path')
    need(all(isinstance(x, str) and SHA.fullmatch(x) for x in (result_sha256, raw_sha256)), 'invalid authority SHA256')
    need(digest(raw) == raw_sha256, 'raw byte digest mismatch')
    if context is not None:
        need(type(context) is NativeProjection and ir_kind=='native_projection', 'incompatible native context')
        cr, cv, ct, _, canonical_ir_id, result_json_hash, ir_json_hash = context.verify_inputs(
            result_json, ir_json, result_sha256)
        need((repo,revision,tree)==(cr,cv,ct), 'native context pin mismatch')
        need(isinstance(canonical_ir_id, str) and SHA.fullmatch(canonical_ir_id), 'missing canonical IR id')
        projected_file, graph = context.snapshot_path(path)
        row = projected_file
    else:
        result, ir = object_from(result_json), object_from(ir_json)
        need(result.get('repo') == repo and result.get('revision') == revision, 'wrong repository revision')
        payload = {k: v for k, v in result.items() if k != 'result_sha256'}
        need(result.get('result_sha256') == result_sha256 == digest(canonical(payload)), 'native result digest mismatch')
        projected = result.get('output')
        need(isinstance(projected, dict) and projected.get('pinned_tree') == tree
             and projected.get('semantic_completeness') is False, 'invalid native projection or tree mismatch')
        projected_file = by_path(projected, path)
        canonical_ir_id = projected.get('source_canonical_ir_id')
        need(isinstance(canonical_ir_id, str) and SHA.fullmatch(canonical_ir_id), 'missing canonical IR id')
        rows(projected, 'unresolved_candidates')
        if ir_kind == 'native_projection':
            need(canonical(ir) == canonical(projected), 'bytes do not encode native projection')
            graph = rows(ir, 'unresolved_candidates')
        elif ir_kind == 'local_full':
            ir_payload = {k: v for k, v in ir.items() if k != 'ir_id'}
            need(ir.get('schema') == 'df.canonical_ir/1' and ir.get('semantic_completeness') == 'not_claimed'
                 and ir.get('ir_id') == canonical_ir_id == digest(canonical(ir_payload)), 'invalid full IR identity')
            rows(ir, 'unsupported')
            graph = rows(ir, 'dependencies')
        else:
            raise ValueError('unknown IR kind')
        row = by_path(ir, path)
        result_json_hash, ir_json_hash = digest(result_json), digest(ir_json)
    need(row.get('sha256') == projected_file.get('sha256') == raw_sha256, 'IR file hash mismatch')
    need(projected_file.get('bytes') == len(raw) and row.get('scope') == projected_file.get('scope'), 'IR file inventory mismatch')
    need(row.get('status') == projected_file.get('status') and row.get('status') in {'parsed', 'unsupported'},
         'missing or inconsistent scanner status')
    finding_map, edges = _path_graph(row, graph, path, len(raw))

    binding = dict(repo=repo, revision=revision, tree=tree, path=path, raw_sha256=raw_sha256,
                   result_sha256=result_sha256, result_json_sha256=result_json_hash)
    ir_ref = dict(kind=ir_kind, sha256=ir_json_hash, canonical_ir_id=canonical_ir_id,
                  bytes=len(ir_json), start_byte=0, end_byte=len(ir_json), semantic_completeness=False)
    index, index_sha256 = _index_material(raw, row, projected_file, binding, ir_ref, finding_map, edges, block_hints)
    units = index['units']
    packets = []
    for unit in units:
        a, b = unit['start_byte'], unit['end_byte']
        left = utf8_floor(raw, max(0, a-CONTEXT))
        right = utf8_floor(raw, min(len(raw), b+CONTEXT))
        owned = {fid for fid, span in finding_map.items()
                 if a <= span['start_byte'] < b or b == len(raw) == span['start_byte']}
        nearby = {fid for fid, span in finding_map.items()
                  if (span['end_byte'] > left and span['start_byte'] < right)
                  or (span['end_byte'] == span['start_byte'] and left <= span['start_byte'] < right)}
        context = [chunk(raw, x, y) for x, y in ((left, a), (b, right)) if x < y]
        packets.append(dict(schema='df.semantic_handoff/1', binding=binding, ir=ir_ref,
                            index_sha256=index_sha256, unit_id=unit['unit_id'], primary=chunk(raw, a, b),
                            unresolved_graph_sha256=index['unresolved_graph_sha256'],
                            context=context, primary_finding_ids=sorted(owned), context_finding_ids=sorted(nearby-owned),
                            finding_spans={fid: finding_map[fid] for fid in sorted(owned | nearby)},
                            unresolved_candidates=[edges[eid] for eid in sorted(edges)]))
    return dict(index=index, index_sha256=index_sha256, handoffs=packets)


def verify(bundle, approved_index_sha256, raw, result_json, ir_json, **authority):
    """Rebuild from trusted inputs. A package-provided index digest isn't approval."""
    trusted = build(raw, result_json, ir_json, **authority)
    need(trusted['index_sha256'] == approved_index_sha256, 'independently approved index digest mismatch')
    need(canonical(bundle) == canonical(trusted), 'bundle differs from immutable reconstruction')




_MAX_SHARED_IR = 64 * 1024 * 1024
_SAFE_LINKS = (hasattr(os, 'O_NOFOLLOW') and hasattr(os, 'O_DIRECTORY') and hasattr(os, 'O_NONBLOCK')
               and all(f in os.supports_dir_fd for f in (os.open, os.mkdir, os.link, os.unlink))
               and os.link in os.supports_follow_symlinks)
_LINK_UNAVAILABLE = frozenset({errno.EXDEV, errno.ENOSYS, errno.EOPNOTSUPP, errno.EPERM, errno.EMLINK})


def _check_exact(parent, name, data):
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    except FileNotFoundError:
        raise
    except OSError as exc:
        raise ValueError('shared IR entry cannot safely be read') from exc
    with os.fdopen(fd, 'rb', buffering=0) as f:
        start = os.fstat(fd)
        need(stat.S_ISREG(start.st_mode) and start.st_size == len(data), 'shared IR size/type mismatch')
        position = 0
        while position < len(data):
            observed = f.read(min(65536, len(data) - position))
            need(bool(observed) and observed == data[position:position + len(observed)], 'shared IR byte mismatch')
            position += len(observed)
        end = os.fstat(fd)
        need(not f.read(1) and (start.st_mtime_ns, start.st_ctime_ns, start.st_size)
             == (end.st_mtime_ns, end.st_ctime_ns, end.st_size), 'shared IR changed during verification')


def _shared_ir(output_root, destination, name, data, key):
    """Reuse only reverified regular files on the same filesystem."""
    if not _SAFE_LINKS or not 1 <= len(data) <= _MAX_SHARED_IR:
        return False
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    root_fd = os.open(output_root, flags)
    try:
        try:
            os.mkdir('ir-objects', mode=0o700, dir_fd=root_fd)
        except FileExistsError:
            pass
        cache_fd = os.open('ir-objects', flags, dir_fd=root_fd)
        try:
            destination_fd = os.open(destination, flags)
            try:
                if os.fstat(cache_fd).st_dev != os.fstat(destination_fd).st_dev:
                    return False
                try:
                    _check_exact(cache_fd, key, data)
                except FileNotFoundError:
                    temporary = '.new-' + uuid4().hex
                    temp_fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                      mode=0o400, dir_fd=cache_fd)
                    try:
                        with os.fdopen(temp_fd, 'wb') as f:
                            f.write(data)
                        try:
                            os.link(temporary, key, src_dir_fd=cache_fd, dst_dir_fd=cache_fd,
                                    follow_symlinks=False)
                        except FileExistsError:
                            pass
                    finally:
                        os.unlink(temporary, dir_fd=cache_fd)
                    _check_exact(cache_fd, key, data)
                os.link(key, name, src_dir_fd=cache_fd, dst_dir_fd=destination_fd,
                        follow_symlinks=False)
                # Compare the linked directory entry too, not just the cache name.
                try:
                    _check_exact(destination_fd, name, data)
                except (ValueError, OSError):
                    os.unlink(name, dir_fd=destination_fd)
                    raise
                return True
            except OSError as exc:
                if exc.errno in _LINK_UNAVAILABLE:
                    return False
                raise
            finally:
                os.close(destination_fd)
        finally:
            os.close(cache_fd)
    finally:
        os.close(root_fd)


def _put_evidence(destination, name, data, *, shared_root=None):
    key = digest(data)
    if shared_root is None or not _shared_ir(shared_root, destination, name, data, key):
        with (destination / name).open('xb') as f:
            f.write(data)
    return dict(name=name, sha256=key, bytes=len(data))

def export_packet_evidence(output_root, packet_id, unit_id, bundle, approved_index_sha256,
                           raw, result_json, ir_json, *, share_ir=False, **authority):
    """Write an immutable byte-evidence sidecar, not a live delivery receipt.

    share_ir uses a byte-verified regular-file cache in output_root/ir-objects.
    Leave it disabled when evidence directories are not locally trusted.
    """
    verify(bundle, approved_index_sha256, raw, result_json, ir_json, **authority)
    need(isinstance(packet_id, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}', packet_id),
         'invalid external packet id')
    packets = [packet for packet in bundle['handoffs'] if packet['unit_id'] == unit_id]
    need(len(packets) == 1, 'unit not in immutable index')
    packet = packets[0]
    handoff = canonical(packet)
    graph = canonical(packet['unresolved_candidates'])
    destination = Path(output_root) / 'packets' / packet_id
    destination.mkdir(parents=True, exist_ok=False)

    def put(name, data):
        return _put_evidence(destination, name, data)

    manifest = dict(schema=1, packet_id=packet_id, packet_digest=digest(handoff),
                    repository=authority['repo'], revision=authority['revision'],
                    exact_ir=_put_evidence(destination, 'exact-ir.json', ir_json,
                                           shared_root=output_root if share_ir else None),
                    unresolved_graph=put('unresolved-graph.json', graph), handoff=put('handoff.json', handoff))
    put('packet-evidence.json', canonical(manifest))
    return manifest



def export_feature_envelope_evidence(output_root, ledger, envelope_json, result_json, ir_json,
                                     path_inputs, approved_indexes, *, ir_kind='native_projection', share_ir=False, context=None):
    """Copy an original ledger envelope and add separately approved multi-file evidence.

    Each path input has raw bytes, its built bundle, and optional block_hints.
    Pass approved index digests separately from path packets. This adapter does
    not change the frozen envelope, write a ledger, or prove task delivery.
    share_ir optionally deduplicates only the exact IR bytes in a trusted root.
    """
    required = ('packet_id', 'packet_digest', 'repository', 'revision')
    need(isinstance(ledger, dict) and all(isinstance(ledger.get(k), str) for k in required),
         'missing trusted packet metadata')
    need(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}', ledger['packet_id']), 'invalid ledger packet id')
    need(isinstance(envelope_json, bytes) and digest(envelope_json) == ledger['packet_digest'],
         'original feature envelope digest mismatch')
    envelope = object_from(envelope_json)
    need(envelope.get('schema') == 'df.feature-input/v1' and envelope.get('readonly_static') is True
         and all(envelope.get(k) == ledger[k] for k in ('repository', 'revision')), 'invalid frozen feature envelope')
    scope = rows(envelope, 'paths')
    path_names = [x.get('path') for x in scope]
    need(bool(path_names) and all(isinstance(x, str) for x in path_names)
         and len(path_names) == len(set(path_names)), 'invalid envelope path scope')
    need(isinstance(path_inputs, dict) and isinstance(approved_indexes, dict)
         and set(path_inputs) == set(approved_indexes) == set(path_names),
         'path inputs and independent approvals must match exact scope')

    if context is None:
        result, ir = object_from(result_json), object_from(ir_json)
        original = result.get('packet_sha256')
        projection = result.get('output')
        need(isinstance(projection, dict), 'missing native projection')
        potential = rows(ir, 'dependencies' if ir_kind == 'local_full' else 'unresolved_candidates')
    else:
        need(type(context) is NativeProjection and ir_kind=='native_projection', 'incompatible native context')
        _, _, _, original, *_ = context.verify_inputs(result_json,ir_json,envelope.get('machine_result_sha256'))
    need(isinstance(original,str) and SHA.fullmatch(original)
         and envelope.get('original_wave_packet') == original, 'wrong original wave packet')
    metadata = ('sha256', 'git_object', 'bytes', 'mode', 'scope', 'status', 'reason')
    per_path_graph, indexes = [], []
    for entry in scope:
        path = entry['path']
        if context is None:
            pin, edge_row, edges_for_path = by_path(projection,path), by_path(ir,path), potential
        else:
            pin, edges_for_path = context.snapshot_path(path)
            edge_row = pin
        need(all(k in entry and k in pin and canonical(entry[k]) == canonical(pin[k]) for k in metadata),
             'envelope/native path inventory mismatch')
        item = path_inputs[path]
        need(isinstance(item, dict) and {'raw', 'bundle'} <= item.keys(), 'missing path handoff inputs')
        raw = item['raw']
        verify(item['bundle'], approved_indexes[path], raw, result_json, ir_json,
               repo=ledger['repository'], revision=ledger['revision'], tree=envelope.get('pinned_tree'),
               path=path, result_sha256=envelope.get('machine_result_sha256'), raw_sha256=pin['sha256'],
               ir_kind=ir_kind, block_hints=item.get('block_hints', ()), context=context)
        idx = item['bundle']['index']
        _, edges = _path_graph(edge_row, edges_for_path, path, len(raw))
        graph = [edges[key] for key in sorted(edges)]
        need(digest(canonical(graph)) == idx['unresolved_graph_sha256'], 'path graph does not match approved index')
        per_path_graph.append(dict(path=path, index_sha256=approved_indexes[path], edges=graph))
        indexes.append(dict(path=path, index_sha256=approved_indexes[path], index=idx))

    index_bytes = canonical(dict(schema='df.feature-envelope-index/1', paths=indexes))
    index_ref = dict(name='validated-index.json', sha256=digest(index_bytes), bytes=len(index_bytes))
    graph_bytes = canonical(dict(schema='df.feature-envelope-graph/1', packet_digest=ledger['packet_digest'],
                                 validated_indexes=index_ref, paths=per_path_graph))
    destination = Path(output_root) / 'packets' / ledger['packet_id']
    destination.mkdir(parents=True, exist_ok=False)

    def put(name, data):
        return _put_evidence(destination, name, data)

    manifest = dict(schema=1, **{k: ledger[k] for k in required},
                    handoff=put('handoff.json', envelope_json), exact_ir=_put_evidence(destination, 'exact-ir.json', ir_json,
                                           shared_root=output_root if share_ir else None),
                    unresolved_graph=put('unresolved-graph.json', graph_bytes))
    put(index_ref['name'], index_bytes)
    put('packet-evidence.json', canonical(manifest))
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('build', 'verify'))
    for field in ('raw', 'result-json', 'ir-json', 'bundle'):
        parser.add_argument('--'+field, type=Path, required=True)
    for field in ('repo', 'revision', 'tree', 'path', 'result-sha256', 'raw-sha256'):
        parser.add_argument('--'+field, required=True)
    parser.add_argument('--approved-index-sha256')
    parser.add_argument('--ir-kind', choices=('native_projection', 'local_full'), default='native_projection')
    parser.add_argument('--block-hint', action='append', type=int, default=[])
    args = parser.parse_args()
    try:
        data = (args.raw.read_bytes(), args.result_json.read_bytes(), args.ir_json.read_bytes())
        authority = {k: getattr(args, k) for k in ('repo', 'revision', 'tree', 'path', 'result_sha256', 'raw_sha256', 'ir_kind')}
        authority['block_hints'] = args.block_hint
        if args.action == 'build':
            bundle = build(*data, **authority)
            with args.bundle.open('xb') as f:
                f.write(canonical(bundle) + b'\n')
            print(bundle['index_sha256'])
        else:
            verify(object_from(args.bundle.read_bytes()), args.approved_index_sha256, *data, **authority)
            print('VERIFIED')
    except (ValueError, TypeError, OSError) as exc:
        parser.exit(2, f'SEMANTIC PACK BLOCK: {exc}\n')


if __name__ == '__main__':
    main()
