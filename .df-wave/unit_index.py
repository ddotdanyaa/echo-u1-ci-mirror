"""Automatic span inventory from verified static transport, without semantics by fiat."""
from bisect import bisect_right
from collections import defaultdict
from semantic_pack import digest

DECL={'function','method','type','decorator','dispatch','flag','string_key','heading'}
FUNCTIONS={'function','method'}


class Declined(ValueError):
    pass


def need(v, msg):
    if not v: raise Declined(msg)


def index_file(member, raw):
    """Preserve every chunk and finding, including unsupported and crossing spans.

    A chunk is an analysis obligation, not a feature. A declaration crossing an
    immutable chunk boundary has to be read from its exact joined source before
    anyone can claim its full contract.
    """
    disp=member['disposition']
    if disp=='INVENTORY_ONLY':
        need(raw is None,'inventory-only source must not enter text admission')
        return [dict(kind='inventory',route='INVENTORY_ONLY',reason=member['reason'],path=member['path'])]
    need(disp=='TEXT' and type(raw) is bytes and digest(raw)==member['source_sha256']
         and len(raw)==member['bytes'],'verified source byte pin mismatch')
    p=member['path']
    chunks=[]
    last=0
    outputs=[]
    for packet in member['packets']:
        q=packet['primary']
        a,b=q['start_byte'],q['end_byte']
        need(type(a) is int and type(b) is int and a==last and a<=b<=len(raw)
             and (a<b or not raw and not chunks) and b-a<=90*1024
             and digest(raw[a:b])==q['sha256'],'missing, shifted, or corrupted chunk')
        cid=packet['unit_id']
        need(isinstance(cid,str) and bool(cid),'chunk ID missing')
        chunks.append((a,b,cid));last=b
        outputs.append(dict(kind='chunk',route='READ_CHUNK' if raw else 'EMPTY_PINNED_FILE',
            path=p,byte_span=[a,b],chunks=[cid],sha256=q['sha256']))
    need(bool(chunks) and last==len(raw) and len({c[2] for c in chunks})==len(chunks),'incomplete chunk coverage')
    starts=[a for a,_,_ in chunks]
    line_edges=[0]+[i+1 for i,c in enumerate(raw) if c==10]
    refs=defaultdict(list)
    for edge in member['unresolved_graph']:
        refs[edge['evidence_id']].append(edge['id'])
    ids=set()
    for f in member['findings']:
        fid=f['id']; span=f['span']
        a,b=span['start_byte'],span['end_byte']
        need(isinstance(fid,str) and fid not in ids and type(a) is int and type(b) is int
             and 0<=a<=b<=len(raw),'malformed structural finding')
        ids.add(fid)
        first=bisect_right(starts,a)-1
        last=bisect_right(starts,max(a,b-1))-1
        kind=f['kind']
        route=('NEEDS_WHOLE_DECLARATION' if first!=last and kind in FUNCTIONS else
               'REVIEW_STRUCTURAL_UNIT' if kind in DECL else 'STRUCTURAL_CONTEXT')
        outputs.append(dict(id=fid,kind=kind,node_type=f['node_type'],route=route,path=p,
            byte_span=[a,b],line_span=[bisect_right(line_edges,a),bisect_right(line_edges,max(a,b-1))],
            chunks=[c[2] for c in chunks[first:last+1]],unresolved_edge_ids=sorted(refs.get(fid,[]))))
    need(set(refs)<=ids,'unresolved graph orphan')
    return outputs
