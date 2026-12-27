# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Compares a frame with the expected picture. Emulators have their own RGB values for the
NES colours, so each expected colour must map to a single colour, different from the others.
Usage: compare.py expected.png frame.png"""
import struct, sys, zlib
import numpy as np

def read(path):
    d, i, z = open(path, 'rb').read(), 8, b''
    while i < len(d):
        n = struct.unpack('>I', d[i:i+4])[0]; t = d[i+4:i+8]
        if t == b'IHDR': w, h, depth, kind = struct.unpack('>IIBB', d[i+8:i+18])
        if t == b'IDAT': z += d[i+8:i+8+n]
        i += 12 + n
    assert depth == 8 and kind in (2, 6), 'only 8-bit RGB or RGBA'
    c = 3 if kind == 2 else 4; z = zlib.decompress(z); out = []; up = bytearray(w * c)
    for y in range(h):
        f, row = z[y*(w*c+1)], bytearray(z[y*(w*c+1)+1:(y+1)*(w*c+1)])
        for x in range(len(row) if f else 0):
            a, b, q = (row[x-c] if x >= c else 0), up[x], (up[x-c] if x >= c else 0)
            p = a + b - q; pa, pb, pc = abs(p-a), abs(p-b), abs(p-q)
            row[x] = row[x] + (0, a, b, (a+b) >> 1, a if pa <= pb and pa <= pc else b if pb <= pc else q)[f] & 255
        out.append(row); up = row
    a = np.array(out, np.uint8).reshape(h, w, c)[..., :3].astype(int)
    return (a * [65536, 256, 1]).sum(2)

if __name__ == '__main__':
    e, g = read(sys.argv[1]), read(sys.argv[2])
    assert e.shape == g.shape, (e.shape, g.shape)
    bad, seen = 0, []
    for c in np.unique(e):
        v, n = np.unique(g[e == c], return_counts=True); bad += int(n.sum() - n.max()); seen.append(int(v[n.argmax()]))
    same = len(seen) - len(set(seen)); far = 0                # and the colours must be near: a wrong palette can have the right shapes
    for c, v in zip(np.unique(e).tolist(), seen): far += max(abs((c >> s & 255) - (v >> s & 255)) for s in (0, 8, 16)) > 80
    print(f'{sys.argv[2]}: {bad} different pixels, {same} merged colours, {far} wrong colours')
    sys.exit(bool(bad or same or far))
