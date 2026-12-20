"""Conservative container recognition; pure bytes, no decoder, no donor execution."""
from pathlib import PurePosixPath
import re

MP4_SUFFIXES = frozenset({'.mp4', '.m4v'})
CANDIDATE_SUFFIXES = frozenset({'.gif', '.jpg', '.jpeg', '.pdf', '.webp'}) | MP4_SUFFIXES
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

def _jpeg(data):
    """Recognize bounded JPEG marker framing only, without decoding coefficients."""
    if len(data)<12 or data[:2]!=b'\xff\xd8':
        return False
    p=2
    frames=0
    scans=0
    budget=200000
    in_scan=False
    scan_bytes=0
    frame_components=set()
    allowed_sof={0xc0,0xc1,0xc2}
    while p<len(data):
        budget-=1
        if budget<0:
            return False
        if in_scan:
            mark=data.find(b'\xff',p)
            if mark<0:
                return False
            scan_bytes+=mark-p
            p=mark
        elif data[p]!=0xff:
            return False
        while p<len(data) and data[p]==0xff:
            p+=1
        if p>=len(data):
            return False
        kind=data[p];p+=1
        if in_scan and kind==0:
            scan_bytes+=1
            continue
        if in_scan and 0xd0<=kind<=0xd7:
            continue
        if in_scan and scan_bytes==0:
            return False
        in_scan=False
        if kind==0xd9:
            return frames==1 and scans>0 and p==len(data)
        if kind not in allowed_sof|{0xc4,0xda,0xdb,0xdd,0xfe}|set(range(0xe0,0xf0)):
            return False
        if p+2>len(data):
            return False
        size=int.from_bytes(data[p:p+2],'big')
        end=p+size
        if size<2 or end>len(data):
            return False
        pos=p+2
        if kind in allowed_sof:
            if frames or end-pos<9:
                return False
            h=int.from_bytes(data[pos+1:pos+3],'big')
            width=int.from_bytes(data[pos+3:pos+5],'big')
            n=data[pos+5]
            if data[pos]!=8 or min(h,width)<1 or not 1<=n<=4 or end-pos!=6+3*n:
                return False
            frame_components={data[pos+6+3*i] for i in range(n)}
            if len(frame_components)!=n:
                return False
            frames=1
        elif kind==0xda:
            if not frames or end-pos<6:
                return False
            count=data[pos]
            if not 1<=count<=len(frame_components) or end-pos!=4+2*count:
                return False
            found={data[pos+1+2*i] for i in range(count)}
            if len(found)!=count or not found<=frame_components:
                return False
            scans+=1
            in_scan=True
            scan_bytes=0
        p=end
    return False


def _pdf(data):
    """Recognize header, final EOF and xref position; never parse PDF content."""
    if len(data)<32 or not re.match(rb'%PDF-(?:1\.[0-7]|2\.0)(?:\r\n|\r|\n)',data[:20]):
        return False
    tail=data[-4096:]
    m=re.search(rb'(?:\r\n|\r|\n)startxref[ \t\r\n]{1,16}([0-9]{1,12})[ \t\r\n]{1,16}%%EOF[ \t\r\n]{0,2048}\Z',tail)
    if m is None:
        return False
    offset=int(m[1])
    if not 8 <= offset < len(data)-len(tail)+m.start():
        return False
    head=data[offset:offset+160]
    return (re.match(rb'xref[ \t\r\n]',head) is not None
            or re.match(rb'[1-9][0-9]{0,11} [0-9]{1,6} obj(?:[ \t\r\n])',head) is not None)


def _webp(data):
    """Recognize bounded RIFF/WebP framing per RFC 9649, not bitstream decodability."""
    n = len(data)
    if n < 20 or data[:4] != b'RIFF' or data[8:12] != b'WEBP':
        return False

    def uint(start, length):
        return int.from_bytes(data[start:start+length], 'little')

    if uint(4,4)+8 != n:
        return False

    def chunks(start, stop, budget):
        pos = start
        while pos < stop:
            if budget == 0 or stop-pos < 8:
                raise ValueError('WEBP chunk budget or header')
            budget -= 1
            base = pos+8
            size = uint(pos+4,4)
            end = base+size
            nxt = end+(size & 1)
            if nxt > stop or size & 1 and data[end] != 0:
                raise ValueError('WEBP chunk extent or pad')
            yield data[pos:pos+4],base,size
            pos = nxt

    def image(tag, pos, size):
        if tag == b'VP8L':
            return size > 5 and data[pos] == 0x2f and not data[pos+4] & 0xe0
        if tag == b'VP8 ':
            return (size > 10 and not data[pos] & 1 and data[pos+3:pos+6] == b'\x9d\x01\x2a'
                    and bool(uint(pos+6,2)&0x3fff) and bool(uint(pos+8,2)&0x3fff))
        return False

    try:
        top = iter(chunks(12,n,65536))
        first = next(top,None)
        if first is None:
            return False
        tag, pos, size = first
        if tag != b'VP8X':
            return image(tag,pos,size) and next(top,None) is None
        if size != 10 or data[pos] & 0xc1 or data[pos+1:pos+4] != bytes(3):
            return False
        animated = bool(data[pos] & 2)
        width,height = uint(pos+4,3)+1,uint(pos+7,3)+1
        if width*height >= 1<<32:
            return False
        seen = set()
        found = False
        for tag,pos,size in top:
            if tag == b'ANMF':
                if not animated or b'ANIM' not in seen or size < 24 or data[pos+15] & 0xfc:
                    return False
                if (2*uint(pos,3)+uint(pos+6,3)+1 > width
                        or 2*uint(pos+3,3)+uint(pos+9,3)+1 > height):
                    return False
                frame = list(chunks(pos+16,pos+size,2))
                ids = tuple(q[0] for q in frame)
                if ids not in ((b'VP8 ',),(b'VP8L',),(b'ALPH',b'VP8 ')) or not image(*frame[-1]):
                    return False
                if ids[0] == b'ALPH' and frame[0][2] == 0:
                    return False
                found = True
                continue
            if tag in seen or tag not in {b'ICCP',b'ANIM',b'ALPH',b'VP8 ',b'VP8L',b'EXIF',b'XMP '}:
                return False
            seen.add(tag)
            if tag == b'ANIM' and (not animated or found or size != 6):
                return False
            if tag in {b'ALPH',b'VP8 ',b'VP8L'} and (animated or found or size == 0):
                return False
            if tag in {b'VP8 ',b'VP8L'}:
                if not image(tag,pos,size) or tag == b'VP8L' and b'ALPH' in seen:
                    return False
                found = True
        return found
    except ValueError:
        return False

def container_kind(path, content):
    """Recognize only supported media framing; never claim decodability/safety."""
    suffix = PurePosixPath(path).suffix.lower()
    if suffix == '.gif' and _gif(content):
        return 'gif'
    if suffix in MP4_SUFFIXES and _mp4(content):
        return 'mp4_video'
    if suffix in {'.jpg','.jpeg'} and _jpeg(content):
        return 'jpeg'
    if suffix == '.webp' and _webp(content):
        return 'webp_image'
    if suffix=='.pdf' and _pdf(content):
        return 'pdf_document'
    return None
