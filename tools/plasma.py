# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Tiles and tables of the plasma of part 10. The CPU draws the plasma: for each 8x8 square it finds a brightness, how it grows to the
right and downwards, and a hue. A tile is a dithered slope: 24 levels between the 4 colours of a palette, 8 slopes to the right, 8 down.
Usage: plasma.py out   (writes out.chr, out.dat, out.sel, out.inc)"""
import sys
import numpy as np
from img2nes import NES, IDS, err

FIRST = 11                                                  # first of the CHR banks, in the last page
LEVELS, FULL = 24, 240                                      # levels of the tiles, brightness of the last colour
SLOPES = np.array([-20, -12, -6, -2, 2, 6, 12, 20])       # growth of the brightness in 8 points
AROUND = 1170                                               # places of the tables of the waves: 3.5 of the 4096 of the original, a quarter of a row
ROWS, COLS = 20, 32
FRAMES = 4                                                  # for each picture
RATE = 70 / 60.0988
START = np.array([[[3500, 2300, 3900, 3670], [1000, 2000, 3000, 4000]], [[1500, 2300, 3900, 1670], [1000, 2000, 4000, 4000]], [[3500, 3300, 2900, 2670], [3500, 1000, 3000, 1000]]])
SPEED = np.array([[-3, -2, 1, 2], [-1, -2, 2, 3]])          # in each frame of the original
PALS = np.array([[[0x02, 0x03, 0x15], [0x04, 0x04, 0x14], [0x05, 0x15, 0x15], [0x03, 0x04, 0x15]],
                 [[0x0C, 0x1B, 0x2A], [0x22, 0x02, 0x12], [0x38, 0x1B, 0x2C], [0x0C, 0x1C, 0x2C]],
                 [[0x00, 0x10, 0x10]] * 4])
# How bright a number of the original is: one in 8, for the three pictures. The light of a square is the sum of its two waves
LIGHTS = [[99, 99, 100, 102, 105, 108, 110, 113, 117, 116, 103, 87, 56, 21, 0, 0, 0, 0, 1, 4, 12, 36, 80, 80, 80, 82, 84, 93, 111, 120, 120, 120, 120],
          [36, 36, 35, 33, 30, 27, 24, 21, 17, 16, 18, 28, 53, 66, 80, 88, 91, 92, 79, 58, 47, 83, 112, 111, 110, 109, 110, 112, 118, 120, 120, 120, 120],
          [0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 9, 17, 26, 37, 45, 52, 54, 52, 45, 37, 26, 16, 7, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0]]
# The palette of a square: 16 steps of the first wave (rows), 16 of the second. Searched so that the light and the hue are near the mean of the two
# waves and that the squares side by side differ as in the original: so no square of another hue is alone
HUES = ["2222222222111322 2222222222111322 2222222222111322 2222222222111322 2222222222111322 2222222222100332 2222222221300333 2222222030000311 2222222300000311 2222221000000311 1111113000000331 1111100000000033 1111100000000003 3333333333000000 2222233113300000 2222233111330000",
        "1111111122222222 1111111112222222 1111111112222222 1111111111222222 1111111111222222 1111111111222222 1111111111322223 1111111111322233 2111111111322233 2211111111022223 2222223330000000 2222222222000000 2222222222000000 2222222222000000 2222222332000000 2222223332000000", " ".join(["0" * 16] * 16)]

def bayer():
    b = np.array([[0]])
    while len(b) < 8: b = np.block([[4 * b, 4 * b + 2], [4 * b + 3, 4 * b + 1]])
    return (b + .5) / 64
def slopes():
    """Tiles by level, slope down, slope to the right: colours 0-3"""
    at = (np.arange(8) - 3.5) / 8; v = (np.arange(LEVELS) + .5) * 3 / LEVELS; s = SLOPES * 3 / FULL
    return np.clip(np.floor(v[:, None, None, None, None] + s[None, :, None, None, None] * at[:, None] + s[None, None, :, None, None] * at + bayer()), 0, 3).astype(np.uint8)
def chr_of(t):
    t = np.asarray(t).reshape(-1, 8, 8); return np.concatenate([np.packbits(t & 1, 2)[..., 0], np.packbits(t >> 1, 2)[..., 0]], 1).astype(np.uint8)

def wave(a, parts): return sum(np.sin(a * 2 * np.pi / 4096 * m) * h for m, h in parts) + 64
psini = lambda a: np.trunc(wave(a, ((1, 55), (6, 5), (21, 4))))

def tables():
    z = np.arange(2 * AROUND + 86) % AROUND * 3.5; w16 = wave(z, ((1, 55), (4, 5), (17, 3))) * 16; w4 = wave(z, ((1, 55), (5, 8), (15, 2))) * 8
    t = dict(P=np.round(psini(np.arange(512) * 16)), W1=np.round(w16 / 16) % 256, W2=np.round((w4 + 2 * z) / 16) % 256)
    t['LUM'] = np.round([np.interp(np.arange(256), np.arange(0, 257, 8), k) for k in LIGHTS]); t['HUE'] = np.array([[int(c) for c in h.replace(' ', '')] for h in HUES])
    v = np.minimum(np.arange(256) * LEVELS // FULL, LEVELS - 1); t['LOW'] = v % 4 * 64; t['BANK'] = v // 4 + FIRST
    d = (np.arange(256) + 128) % 256 - 128; t['QX'] = np.abs(d[:, None] - SLOPES).argmin(1); t['QY'] = t['QX'] * 8
    return {k: v.astype(np.uint8) for k, v in t.items()}

def columns():
    """What is added for each of the 33 columns (the first is out of the screen): numbers of P, places of W1; numbers of P, places of W2"""
    c = 2 + 2.5 * (np.arange(-1, COLS) + .5) - .5
    a2, a4 = 320 - 4 * c, 16 * c
    return np.stack([np.round(8 * c / 16) % 256, np.round(a2 / 3.5) % AROUND, np.round((320 - 4 * c - 2 * a4) / 16) % 256, np.round(a4 / 3.5) % AROUND], 1).astype(int)
def phases(scene, k):
    """Of picture k: 4 numbers for each of the two waves, as in columns(). Sums of 8.8 (P) or 16.8 bits (W)"""
    s, v = START[scene].astype(float), SPEED * RATE * FRAMES; out = []
    for a, b in zip(s, v):
        first = [a[0] / 16, (a[1] + 7) / 3.5 - 4, (a[2] - 2 * a[3]) / 16, (a[3] + 7) / 3.5 - 4]; add = [b[0] / 16, b[1] / 3.5, (b[2] - 2 * b[3]) / 16, b[3] / 3.5]
        out.append([int(round(f * 256) + k * round(d * 256)) for f, d in zip(first, add)])
    return out
def field(t, ph):
    """The number of the original for each of the 21x33 squares (the first row and column are out of the screen)"""
    q = columns(); r = np.arange(ROWS + 1)[:, None] * 4; a, b, c, d = ((p // 256) % m for p, m in zip(ph, (256, AROUND, 256, AROUND)))
    return t['P'][(q[:, 0] + a) % 256 + t['W1'][(q[:, 1] + b) % AROUND + r]].astype(int) + t['P'][(q[:, 2] + c) % 256 + t['W2'][(q[:, 3] + d) % AROUND + r]]
def plasma(t, scene, k):
    """Name and attribute of the 20x32 squares of picture k"""
    a, b = (field(t, p) for p in phases(scene, k)); v = t['LUM'][scene][a].astype(int) + t['LUM'][scene][b]; now = v[1:, 1:]
    s = t['QY'][(now - v[:-1, 1:]) % 256] | t['QX'][(now - v[1:, :-1]) % 256]
    return t['LOW'][now] | s, t['BANK'][now] | t['HUE'][scene][(a & 0xF0 | b >> 4)[1:, 1:]] << 6
def fades():
    """Palettes of the three plasmas: from white in 9 steps, then from black in 5"""
    out = []
    for p, n, old in (0, 9, 255), (1, 5, 0), (2, 5, 0):
        for i in range(n):
            f = i / (n - 1); row = []
            ids = np.array([0x0F, 0x00, 0x10, 0x30]) if p == 2 else IDS
            for q in PALS[p]:
                want = [NES[c].astype(float) * f + old * (1 - f) for c in (0x0F, *q)]
                row += [int(c) if f == 1 else ids[err(w, ids).argmin()] for c, w in zip((0x0F, *q), want)]
            row[4::4] = [row[0]] * 3; out.append(row)
    return np.array(out, np.uint8)

def fall():
    """How many lines lower the picture is in each frame, when it falls"""
    t = np.minimum(np.round(np.arange(1, 56) * RATE), 64).astype(int); return (t * t // 4 * 43 // 128 * 160 / 280).astype(int)

if __name__ == '__main__':
    out = sys.argv[1]; t = tables(); chr_of(slopes()).tofile(out + '.chr'); q = columns(); col = np.arange(256)
    d = np.concatenate([t['P'], t['LUM'].ravel(), t['HUE'].ravel() << 6, col >> 4, t['W1'], t['W2'], fades().ravel(), fall(), [0]]).astype(np.uint8)
    d.tofile(out + '.dat')
    np.concatenate([t['QX'], np.roll(t['QY'], -1), t['LOW'], t['BANK']]).astype(np.uint8).tofile(out + '.sel')
    first = np.array([phases(s, 0) for s in range(3)]).reshape(3, 8); add = np.array(phases(0, 1)).reshape(8) - first[0]
    wrap = np.array([65536, AROUND * 256] * 4); low = lambda v: ','.join(str(int(x)) for x in v)
    with open(out + '.inc', 'w') as f:
        f.write('; made by tools/plasma.py\n')
        for name, v in ('first', first % wrap), ('add', (add % wrap)[None]):
            for r in range(len(v)): f.write(f'{name}{r}: .faraddr {low(v[r])}\n')
        for i, name in enumerate(('col_a', 'col_b', 'col_c', 'col_d')):
            if i % 2: f.write(f'{name}_lo: .lobytes {",".join("%s+%d" % ("W1" if i == 1 else "W2", v) for v in q[:, i])}\n{name}_hi: .hibytes {",".join("%s+%d" % ("W1" if i == 1 else "W2", v) for v in q[:, i])}\n')
            else: f.write(f'{name}: .byte {low(q[:, i])}\n')
        f.write(f'WAVE = {2 * AROUND + 86}\nAROUND = {AROUND}\nFIRST_CHR = {FIRST}\n')
