"""Conservative container recognition; pure bytes, no decoder, no donor execution."""
from pathlib import PurePosixPath

CANDIDATE_SUFFIXES = frozenset({'.gif', '.mp4'})
MP4_BRANDS = {b'isom', b'iso2', b'iso3', b'iso4', b'iso5', b'iso6', b'mp41',
              b'mp42', b'avc1', b'dash', b'M4V ', b'MSNV'}

def _gif(data):
    n = len(data)
    if n < 14 or data[:6] not in {b'GIF87a', b'GIF89a'}:
        return False
    if not (int.from_bytes(data[6:8],'little') and int.from_bytes(data[8:10],'little')):
        return False
    pos = 13
    if data[10] & 128:
        pos += 3 * (2 << (data[10] & 7))

    def subblocks(pos):
        while pos < n:
            length = data[pos]
            pos += 1
            if length == 0:
                return pos
            pos += length
        return n + 1

    frames = 0
    while pos < n:
        tag = data[pos]
        pos += 1
        if tag == 0x3B:
            return frames > 0 and pos == n
        if tag == 0x21:
            if pos >= n or data[pos] not in {0x01,0xF9,0xFE,0xFF}:
                return False
            label = data[pos]
            pos += 1
            start_length = {0x01:12, 0xF9:4, 0xFF:11}.get(label)
            if start_length is not None and (pos >= n or data[pos] != start_length):
                return False
            if label == 0xF9 and (pos+5 >= n or data[pos+5] != 0):
                return False
        elif tag == 0x2C:
            if pos+9 >= n or not (int.from_bytes(data[pos+4:pos+6],'little') and
                                   int.from_bytes(data[pos+6:pos+8],'little')):
                return False
            packed = data[pos+8]
            if not ((packed | data[10]) & 128):
                return False
            pos += 9
            if packed & 128:
                pos += 3 * (2 << (packed & 7))
            if pos+1 >= n or not 2 <= data[pos] <= 8 or data[pos+1] == 0:
                return False
            pos += 1
            frames += 1
        else:
            return False
        pos = subblocks(pos)
    return False

def _mp4(data):
    # Reject unframed/trailing bytes and unknown top-level types. No recursive
    # attacker-directed traversal; box counts are bounded even for small boxes.
    budget = 100_000

    def boxes(start, end):
        nonlocal budget
        while start < end:
            budget -= 1
            if budget < 0 or end-start < 8:
                raise ValueError('invalid box boundary')
            size = int.from_bytes(data[start:start+4],'big')
            kind = data[start+4:start+8]
            width = 8
            if size == 1 and end-start >= 16:
                size = int.from_bytes(data[start+8:start+16],'big')
                width = 16
            if kind == b'uuid':
                width += 16  # UUID extended type is part of the header.
            if not width <= size <= end-start:
                raise ValueError('unbounded box')
            yield kind,start+width,start+size
            start += size

    video = False
    payload = False
    seen = set()
    allowed = {b'ftyp',b'moov',b'mdat',b'free',b'skip',b'wide',
               b'moof',b'mfra',b'sidx',b'styp',b'pdin',b'meta',b'udta',b'uuid'}
    try:
        for kind,a,b in boxes(0,len(data)):
            if (not seen and kind != b'ftyp' or kind not in allowed
                    or kind in {b'ftyp',b'moov'} and kind in seen):
                return False
            seen.add(kind)
            if kind == b'ftyp':
                if b-a < 12 or b-a > 4096 or (b-a)%4:
                    return False
                if not any(data[i:i+4] in MP4_BRANDS for i in [a,*range(a+8,b,4)]):
                    return False
            elif kind == b'mdat':
                payload |= b > a
            elif kind == b'moov':
                for child,c,d in boxes(a,b):
                    if child == b'trak':
                        for field,e,f in boxes(c,d):
                            if field == b'mdia':
                                for item,g,h in boxes(e,f):
                                    video |= (item == b'hdlr' and h-g >= 24 and
                                              data[g:g+4] == b'\x00'*4 and data[g+8:g+12] == b'vide')
    except ValueError:
        return False
    return video and payload

def container_kind(path, content):
    """Recognize only supported media framing; never claim decodability/safety."""
    suffix = PurePosixPath(path).suffix.lower()
    if suffix == '.gif' and _gif(content):
        return 'gif'
    if suffix == '.mp4' and _mp4(content):
        return 'mp4_video'
    return None
