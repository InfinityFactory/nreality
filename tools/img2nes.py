# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Shared by the tools of the parts: the colours of the NES, a resize by averages, the error of a colour, PNG files"""
import struct, zlib
import numpy as np

NES = np.array([int(x, 16) for x in """
626262 001FB2 2404C8 5200B2 730076 800024 730B00 522800 244400 005700 005C00 005324 003C76 000000 000000 000000
ABABAB 0D57FF 4B30FF 8A13FF BC08D6 D21269 C72E00 9D5400 607B00 209800 00A300 009942 007DB4 000000 000000 000000
FFFFFF 53AEFF 9085FF D365FF FF57FF FF5DCF FF7757 FA9E00 BDC700 7AE700 43F611 26EF7E 2CD5F6 4E4E4E 000000 000000
FFFFFF B6E1FF CED1FF E9C3FF FFBCFF FFBDF4 FFC6C3 FFD59A E9E681 CEF481 B6FB9A A9FAC3 A9F0F4 B8B8B8 000000 000000
""".split()])
NES = np.stack([NES >> 16, NES >> 8 & 255, NES & 255], 1).astype(float)
IDS = np.array([0x0F] + [r*16+c for r in range(4) for c in range(13) if r*16+c != 0x20])
W = np.array([.55, .77, .33])               # perceptual weights for R,G,B
BAYER = np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]]) / 16 - .47

def resize(a, w, h):
    """Area average, separable."""
    def m(n, o):
        e = np.linspace(0, n, o+1); i = np.arange(n)
        k = np.clip(np.minimum(e[1:, None], i+1) - np.maximum(e[:-1, None], i), 0, None)
        return k / k.sum(1, keepdims=True)
    rows = np.einsum('yj,jic->yic', m(a.shape[0], h), a.astype(float))
    return np.einsum('yic,xi->yxc', rows, m(a.shape[1], w))

def err(px, ids):
    return (((px[..., None, :] - NES[ids]) * W) ** 2).sum(-1)

def png(path, rgb):
    h, w, _ = rgb.shape
    raw = b''.join(b'\0' + r.astype(np.uint8).tobytes() for r in rgb)
    c = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + c(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                           + c(b'IDAT', zlib.compress(raw)) + c(b'IEND', b''))
