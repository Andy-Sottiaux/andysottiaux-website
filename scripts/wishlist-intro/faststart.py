"""faststart.py <in.mp4> <out.mp4> -- move the moov index ahead of the media data (like qt-faststart), so a
browser can start playing before the whole file arrives. Chunk offsets (stco/co64) are shifted to match."""
import struct
import sys

CONTAINERS = {b'moov', b'trak', b'mdia', b'minf', b'stbl', b'edts', b'dinf', b'udta', b'mvex'}


def atoms(buf, start, end):
    pos = start
    while pos + 8 <= end:
        size, kind = struct.unpack('>I4s', buf[pos:pos + 8])
        header = 8
        if size == 1:
            size = struct.unpack('>Q', buf[pos + 8:pos + 16])[0]
            header = 16
        elif size == 0:
            size = end - pos
        yield pos, size, header, kind
        pos += size


def shift_offsets(moov, delta):
    moov = bytearray(moov)

    def walk(start, end):
        for pos, size, header, kind in atoms(moov, start, end):
            if kind in CONTAINERS:
                walk(pos + header, pos + size)
            elif kind == b'stco':
                count = struct.unpack('>I', moov[pos + header + 4:pos + header + 8])[0]
                base = pos + header + 8
                for i in range(count):
                    o = base + 4 * i
                    moov[o:o + 4] = struct.pack('>I', struct.unpack('>I', moov[o:o + 4])[0] + delta)
            elif kind == b'co64':
                count = struct.unpack('>I', moov[pos + header + 4:pos + header + 8])[0]
                base = pos + header + 8
                for i in range(count):
                    o = base + 8 * i
                    moov[o:o + 8] = struct.pack('>Q', struct.unpack('>Q', moov[o:o + 8])[0] + delta)

    for pos, size, header, kind in atoms(moov, 0, len(moov)):
        walk(pos + header, pos + size)
    return bytes(moov)


def main(src, dst):
    data = open(src, 'rb').read()
    top = list(atoms(data, 0, len(data)))
    kinds = [k for _, _, _, k in top]
    if b'moov' not in kinds or b'mdat' not in kinds:
        raise SystemExit('faststart: no moov/mdat in %s' % src)
    if kinds.index(b'moov') < kinds.index(b'mdat'):
        open(dst, 'wb').write(data)
        print('faststart: already fast-start')
        return
    moov_pos, moov_size = [(p, s) for p, s, _, k in top if k == b'moov'][0]
    mdat_index = kinds.index(b'mdat')
    head = b''.join(data[p:p + s] for p, s, _, k in top[:mdat_index] if k != b'moov')
    tail = b''.join(data[p:p + s] for p, s, _, k in top[mdat_index:] if k != b'moov')
    moov = shift_offsets(data[moov_pos:moov_pos + moov_size], moov_size)
    open(dst, 'wb').write(head + moov + tail)
    print('faststart: moov (%d bytes) moved ahead of mdat' % moov_size)


main(sys.argv[1], sys.argv[2])
