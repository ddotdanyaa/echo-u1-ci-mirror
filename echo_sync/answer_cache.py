"""Small, optional diskcache adapter for repeated stable definitions.

Uses grantjenks/python-diskcache (Apache-2.0), not a second dialogue engine.
Only hashed keys and bounded JSON strings are stored; no pickle/file payloads
are read. Existing private profile retention rules also apply to cached text.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re
import time
import unicodedata
from diskcache import Cache, Disk
from diskcache.core import MODE_RAW
from diskcache.core import ENOVAL

_TTL=300
_MAX_TEXT=20000
_KEY=re.compile(r'^[0-9a-f]{64}$')


from .answer_reuse import answer_key


class _TextDisk(Disk):
    def store(self,value,read,key=None):
        if type(value) is not str or len(value)>100000 or read:
            raise ValueError('Cache only supports bounded JSON text')
        return super().store(value,read,key)

    def fetch(self,mode,filename,value,read):
        if mode!=MODE_RAW or filename is not None or type(value) is not str or read:
            raise ValueError('Cache payload is not inline text')
        return value


class _BoundedCache(Cache):
    """Disable donor's separate 60-second setup/PRAGMA retry loops."""
    def __init__(self,*args,**kwargs):
        try:super().__init__(*args,**kwargs)
        except Exception:
            try:self.close()
            except Exception:pass
            raise

    @property
    def _sql_retry(self):
        # Base init sets SQLite timeout=0, normal operations use 50ms.
        # Optional caching may miss under contention; it must not queue voice.
        return self._sql

    def reset(self,key,value=ENOVAL,update=True):
        if not key.startswith('sqlite_') or value is ENOVAL:
            return super().reset(key,value,update)
        pragma=key[7:]
        if pragma not in {'auto_vacuum','cache_size','journal_mode','mmap_size','synchronous'}:
            raise ValueError('Unsupported cache PRAGMA')
        if type(value) is not int and not (type(value) is str and re.fullmatch(r'[A-Za-z_]+',value)):
            raise ValueError('Invalid cache PRAGMA value')
        sql=self._sql
        if update:sql('UPDATE Settings SET value = ? WHERE key = ?',(value,key))
        ((old,),)=sql('PRAGMA '+pragma).fetchall()
        if old!=value:sql('PRAGMA '+pragma+' = '+str(value)).fetchall()
        setattr(self,key,value)
        return value


class AnswerCache:
    def __init__(self,path,*,clock=None):
        self.path=Path(path);self.clock=clock or time.time

    def _open(self):
        return _BoundedCache(str(self.path),disk=_TextDisk,timeout=0.05,size_limit=8*1024*1024,
                     cull_limit=16,disk_min_file_size=1024*1024,sqlite_cache_size=2048,
                     eviction_policy='least-recently-used')

    def get(self,key):
        if not isinstance(key,str) or not _KEY.fullmatch(key):return None
        try:
            with self._open() as cache:value=cache.get(key,default=None,retry=False)
            if type(value) is not str:return None
            row=json.loads(value);now=self.clock()
            if not isinstance(row,dict) or row.get('schema')!=1 or row.get('key')!=key:return None
            created=row.get('created_at');text=row.get('text')
            if type(created) not in (int,float) or not 0<=now-created<=_TTL:return None
            if not isinstance(text,str) or not text.strip() or len(text)>_MAX_TEXT:return None
            if hashlib.sha256(text.encode('utf-8')).hexdigest()!=row.get('text_sha256'):return None
            return text
        except Exception:return None

    def put(self,key,text):
        if not isinstance(key,str) or not _KEY.fullmatch(key) or type(text) is not str or not text.strip() or len(text)>_MAX_TEXT:return False
        try:
            row={'schema':1,'key':key,'created_at':self.clock(),'text':text,
                 'text_sha256':hashlib.sha256(text.encode('utf-8')).hexdigest()}
            with self._open() as cache:
                return cache.set(key,json.dumps(row,ensure_ascii=False),expire=_TTL,retry=False)
        except Exception:return False
