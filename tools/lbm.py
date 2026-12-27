# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Minimal reader of IFF PBM/ILBM pictures (Deluxe Paint) -> RGB array."""
import struct
import numpy as np

def _unpack(b, n):
    out, i = bytearray(), 0
    while len(out) < n:
        c = b[i]; i += 1
        if c < 128: out += b[i:i+c+1]; i += c + 1
        elif c > 128: out += bytes([b[i]]) * (257 - c); i += 1
    return bytes(out[:n])

def load(path):
    d = open(path, 'rb').read()
    kind, i, ch = d[8:12], 12, {}
    while i + 8 <= len(d):
        n = struct.unpack_from('>I', d, i+4)[0]
        ch.setdefault(d[i:i+4], d[i+8:i+8+n]); i += 8 + n + (n & 1)
    w, h = struct.unpack_from('>HH', ch[b'BMHD'])
    planes, mask, comp = ch[b'BMHD'][8:11]
    if kind == b'PBM ':
        row = w + (w & 1); size = row * h
    else:
        rb = (w + 15) // 16 * 2; np_ = planes + (mask == 1); size = rb * np_ * h
    body = _unpack(ch[b'BODY'], size) if comp else ch[b'BODY'][:size]
    a = np.frombuffer(body, np.uint8)
    if kind == b'PBM ':
        idx = a.reshape(h, row)[:, :w]
    else:
        bits = np.unpackbits(a.reshape(h, np_, rb), axis=2)[:, :planes, :w]
        idx = (bits * (1 << np.arange(planes))[None, :, None]).sum(1)
    pal = np.frombuffer(ch[b'CMAP'], np.uint8).reshape(-1, 3)
    return pal[idx]
