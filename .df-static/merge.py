"""Deterministic catalog merge. Family/variant semantics come from checked inputs, not heuristics."""
import hashlib
import json
import re
from collections import defaultdict

class MergeError(ValueError):
    pass

def canonical(x):
    return json.dumps(x,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':')).encode('utf-8')

def sha(x):
    return hashlib.sha256(canonical(x)).hexdigest()

def require(x,msg):
    if not x:
        raise MergeError(msg)

def slug(s):
    return isinstance(s,str) and re.fullmatch(r'[a-z0-9]+(?:[.-][a-z0-9]+)*',s)

def valid_hash(s,n):
    return isinstance(s,str) and re.fullmatch('[a-f0-9]{'+str(n)+'}',s)

def nonempty(s):
    return isinstance(s,str) and bool(s.strip())

def merge(items):
    groups=defaultdict(dict)
    for row in items:
        f,k=row['family'],row['key']
        require(slug(f) and slug(k),'invalid family or variant key')
        semantics={n:row[n] for n in ('condition','effect')}
        require(all(nonempty(v) for v in semantics.values()),'missing condition or effect')
        o=row['origin']
        require(all(nonempty(o[n]) for n in ('repository','group')) and valid_hash(o['revision'],40),'unpinned origin')
        require(o['evidence'],'missing evidence')
        for s in o['evidence']:
            require(nonempty(s['file']) and valid_hash(s['sha256'],64) and nonempty(s['kind'])
                    and type(s['start']) is int and type(s['end']) is int
                    and 1<=s['start']<=s['end'],'unbound evidence range')
        o={**o,'evidence':[json.loads(text) for text in sorted({canonical(s) for s in o['evidence']})]}
        prev,origins=groups[f].setdefault(k,(semantics,{}))
        require(prev==semantics,'semantic key conflict: '+f+'/'+k)
        origins[sha(o)]=o
    return [{'family':f,'variants':[{'key':k,**v,'origins':[o[h] for h in sorted(o)]} for k,(v,o) in sorted(rs.items())]} for f,rs in sorted(groups.items())]
