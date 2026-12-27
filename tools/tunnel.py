# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Part 05, TUNNELI: tables for the tunnel of dots, that the NES draws in real time.
Usage: tunnel.py Tunneli_Data.cpp output_prefix
The screen is a map of 128x84 points, 4x3 in each tile: the 4096 combinations are all in the CHR.
Name of a tile = its first two rows of points, bank = the third. The palette is the grey of the
square. A ring is a list of (dx, dy) for a quarter of it, the others are its mirrors, sorted by dy % 3.
.chr = the tiles; .bin = the bank seen at $8000; .inc = tables next to the code and constants."""
import re, sys
import numpy as np
from alku import bits

FRAMES, STEP = 1060, 5 * 70 / 60.0988                        # length; original frames for each picture, that lasts 5 frames
PICTURES, LEAD = 182, 11                                     # LEAD = original frame of the first picture
RINGS = [z for z in range(4, 66) if z < 32 or z % 2 == 0]    # those drawn, of the 77 of the original; the farthest are black
GREYS = [0x30, 0x10, 0x00, 0x2D]
at = lambda i: round(LEAD + i * STEP)                        # original frame shown by picture i

def load(path):
    s = open(path).read()
    cut = lambda n: np.array([int(x, 16) for x in re.findall(r'0x(\w\w)', s.split(n + '[]')[1].split('};')[0])], np.uint8).view(np.int16).astype(int)
    sini, tun = cut('_tunnel_sini'), cut('_tunnel_tun'); sin, cos = sini[:4097], sini[4097:4097+2048]
    circles = tun[:138*128].reshape(138, 64, 2) - [160, 100]; n = np.arange(FRAMES + 8)
    path = np.stack([-sin[n * 3 & 4095], sin[n * 2 & 4095] - cos[n & 2047]], 1)
    return circles[[min(137, 16384 // (z * 7 + 95)) for z in range(101)]], path       # radius of each ring, where the tunnel goes

def scale(circles, path):
    """320x200 -> 128x84 points"""
    r = lambda v: np.floor(v + .5).astype(int)
    q = np.abs(np.stack([r(np.abs(circles[..., 0]) * .4), r(np.abs(circles[..., 1]) * .42)], -1))
    return q, np.stack([r(path[:, 0] * .4), r(path[:, 1] * .42)], 1)

def shade(z, dim):
    """Palette of a ring: the light falls with the distance, 8 rings out of 16 are dimmer"""
    v = (64 - z / 1.3) * (.75 if dim else 1)
    return 0 if v >= 53 else 1 if v >= 36 else 2 if v >= 20 else 3     # the nearest grey for the eye

def main(data, out):
    circles, path = scale(*load(data)); line = lambda n, v: f'{n}: .byte ' + ', '.join(str(int(x) & 255) for x in v) + '\n'
    n = np.arange(4096)[:, None, None]; y, x = np.indices((8, 8)); row = np.array([9, 0, 9, 9, 1, 9, 2, 9])[y]
    tile = np.where((row < 9) & (x % 2 == 0), n >> (np.minimum(row, 2) * 4 + x // 2) & 1, 0)
    open(out + '.chr', 'wb').write(bits(tile.astype(np.uint8)).tobytes())
    # the bank at $8000: path (x, y) with 100 zeros before, rings, half widths of the rings in tiles
    b = bytearray(); lists, wide = [], []
    for a in (0, 1): b += bytes(128) + bytes(int(v) & 255 for v in path[:FRAMES, a]); b += bytes(-len(b) % 256)
    for z in RINGS:
        p = sorted({(int(q[1]) % 3, int(q[1]) // 3, int(q[0])) for q in circles[z][:17]}); dx, dy = [], []
        for g in range(3): dx += [q[2] for q in p if q[0] == g] + [0]; dy += [q[1] for q in p if q[0] == g] + [255]
        if len(b) % 256 + len(dx) * 2 > 256: b += bytes(-len(b) % 256)
        lists.append((0x8000 + len(b), 0x8000 + len(b) + len(dx))); b += bytes(dx + dy)
    for z in range(RINGS[0], RINGS[-1] + 1):                 # half width at each distance in rows from the centre
        c = circles[z][:17]; c = c[np.argsort(c[:, 1])]; w = [int(round(np.interp(r * 3, c[:, 1], c[:, 0]) / 4)) for r in range(int(c[-1, 1]) // 3 + 1)]
        if len(b) % 256 + len(w) > 256: b += bytes(-len(b) % 256)
        wide.append((0x8000 + len(b), len(w))); b += bytes(w)
    assert len(b) <= 8192; open(out + '.bin', 'wb').write(b)
    m = circles[RINGS].max((0, 1)) + 1; cy = np.arange(160) - 40; i = np.arange(m[0] + 4); rows = [0] * 256
    for r in range(28): rows[64 + r] = rows[200 - r] = 0x60 + r
    where = [at(k) for k in range(PICTURES)]
    s = '; made by tools/tunnel.py\n' + f'PICTURES = {PICTURES}\nRINGS = {len(RINGS)}\nNEAR = {RINGS[0]}\nFAR = {RINGS[-1]}\nPATH_X = $8000\nPATH_Y = PATH_X + {len(bytes(128)) + FRAMES + 255 & ~255}\nZEROS = 128\n.align 256\n'
    s += line('rowtab', rows) + line('shade_a', [shade(z, 0) for z in range(80)]) + line('shade_b', [shade(z, 1) for z in range(80)])
    s += line('rowp', 64 + cy // 3) + line('rowq', 200 - cy // 3) + line('mod3', cy % 3)
    s += line('col_r', 25 + i // 4) + line('col_l', 25 - i // 4) + line('low_r', 1 << i % 4) + line('high_r', 16 << i % 4) + line('low_l', 1 << -i % 4) + line('high_l', 16 << -i % 4)
    s += line('ring_z', RINGS) + line('dx_lo', [a for a, _ in lists]) + line('dx_hi', [a >> 8 for a, _ in lists]) + line('dy_lo', [a for _, a in lists]) + line('dy_hi', [a >> 8 for _, a in lists])
    s += line('wide_lo', [a for a, _ in wide]) + line('wide_hi', [a >> 8 for a, _ in wide]) + line('wide_n', [a for _, a in wide])
    s += line('when_lo', where) + line('when_hi', [v >> 8 for v in where]) + line('tunnel_pal', sum(([0x0F, g, 0x0F, 0x0F] for g in GREYS), []))
    open(out + '.inc', 'w').write(s); print(out, len(RINGS), 'rings,', len(b), 'bytes of data, original frames', where[0], 'to', where[-1])

if __name__ == '__main__': main(*sys.argv[1:3])
