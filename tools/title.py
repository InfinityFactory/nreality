# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Data of part 03, the title: 960 tiles with a palette for each 8x8 square, and the colours on the way from white.
White is the colour that all the palettes share, so each has three blues. The letters have four flat colours in the original, white included, and so here, the bevel, the face and the side as regular
patterns, the same everywhere: their edges are lines, and their blue is the pale one of the original. The demon is drawn by tools/clean.py, the clouds softly, and neither takes the blues of the letters.
The third palette is not in the picture: it is black, for the shutters of part 04 (src/glenz.s).
Usage: title.py in.lbm output_prefix
Writes .chr (16K), .exr (960 bytes), .pal (9 steps of 16 colours from white to the last ones, which are for tools/glenz.py too), .png"""
import sys
import numpy as np
from clean import COARSE, around, blur, pairs, wanted
from end import SEEN, USED, bits, cut, fade, join
from img2nes import NES, png, resize
from lbm import load

PALETTES = np.array([(0x30, 0x21, 0x22, 0x32), (0x30, 0x0C, 0x22, 0x32), (0x30, 0x0F, 0x0F, 0x0F), (0x30, 0x0C, 0x21, 0x32)])      # of the letters, the demon, the shutters, and where the first two meet
DEMON, OVER = (0x30, 0x0C, 0x32), 172                        # its colours, but from this line on the letters lie over it, and tint it
MIX, STEPS = (4, .3, 0), 8                                   # parts, price and tint of a mix; steps of the fade, 14 frames each
# Colours of the original, those between them too: white, the upper bevel, the face, the side. The demon has none of them
LETTERS = ((0xFFFFFF,), (0xDBDBF7, 0xCBCFF3, 0xD3D7F3, 0xE3E3FB, 0xE7EFFF, 0xEBEBFF), (0xA7B7E7, 0xA3B3E7, 0xAFBBE7, 0xB7BFE7, 0xBBC3EB, 0xC3C7EF),
           (0x7B9FDB, 0x5F93CF, 0x6393CF, 0x6797D3, 0x6B97D3, 0x739BD7, 0x779FD7, 0x83A3DB, 0x87A7DF, 0x8FABDF, 0x93ABE3, 0x97AFE3, 0x9BAFE3))

def number(c): return (np.asarray(c)[..., None] == USED).argmax(-1)          # of colours, in USED

def goal(src):
    """What should be seen of each point, which points are of the letters, with the white next to them, and the colours of these"""
    im = resize(src, 256, 240); code = src.astype(int) @ [65536, 256, 1]; part = np.stack([resize(np.isin(code, c)[..., None], 256, 240)[..., 0] for c in LETTERS]); solid = part[1:].sum(0); near = lambda m, s: blur(m[..., None] * 1., s)[..., 0]
    letter = solid + part[0] * (near(solid, 1.5) > .1) > .5; dark = wanted(im, 1)[..., 0] < .75; body = near(dark & (solid < .3), 3) > .08
    kind = np.where(solid >= .5, part[1:].argmax(0) + 1, 0); y, x = np.indices(kind.shape); odd = (y + x) % 2 == 1; edge = around((kind == 0)[..., None], 1, np.max)[..., 0]
    flat = np.select([kind == 1, kind == 2, kind == 3], [np.where(odd | edge, 0x32, 0x30), np.where(odd, 0x32, np.where(y % 2, 0x22, 0x21)), np.where(odd, 0x21, 0x22)], 0x30)
    return np.where(body[..., None], wanted(im, 1.6, 2), wanted(im, .5, 1.5)), letter, flat

def draw(v, letter, flat):
    """-> palette of each square, its points 0-3"""
    v, letter, flat = cut(v).astype(np.float32), cut(letter[..., None])[..., 0], SEEN[number(cut(flat[..., None])[..., 0])]; n = len(v); cost, pix = [], []
    over = (np.arange(n)[:, None] // 32 * 8 + np.arange(64) // 8) >= OVER; threshold = np.tile(COARSE, (2, 2)).ravel()
    for p in PALETTES:
        ids = number(p); d = ((flat[:, :, None] - SEEN[ids]) ** 2).sum(3); best, r = np.full((n, 64), 1e9), np.zeros((n, 64), int)
        for (i, j), (e, f) in pairs(v.reshape(-1, 3), ids, *MIX).items():
            e, f = e.reshape(n, 64), f.reshape(n, 64); up = SEEN[ids[i]][0] <= SEEN[ids[j]][0]; m = (e < best) & (over | (p[i] in DEMON and p[j] in DEMON))
            r = np.where(m, np.where((f if up else 1 - f) > threshold, j if up else i, i if up else j), r); best = np.where(m, e, best)
        cost.append(np.where(letter, d.min(2), best).mean(1)); pix.append(np.where(letter, d.argmin(2), r))
    lab = np.argmin(cost, 0); assert not (lab == 2).any(); return lab, np.array(pix)[lab, np.arange(n)], np.min(cost, 0).sum()

def main(src, out):
    lab, pix, total = draw(*goal(load(src)))
    open(out + '.chr', 'wb').write(bits(pix).tobytes().ljust(16384, b'\0')); png(out + '.png', join(NES[PALETTES[lab[:, None], pix]], 32))
    open(out + '.exr', 'wb').write(bytes(int(p) << 6 | i >> 8 for i, p in enumerate(lab)))
    open(out + '.pal', 'wb').write(fade(PALETTES.ravel(), 255., STEPS).astype(np.uint8).tobytes())
    print(out, 'error %.2f' % total, np.bincount(lab, minlength=4))

if __name__ == '__main__': main(*sys.argv[1:3])
