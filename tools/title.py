# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Data of part 03, the title: 960 tiles with a palette for each 8x8 square, and the colours on the way from white.
The letters have four flat colours in the original, white included, and so here, the upper bevel and the face as checkerboards: their edges are lines. The demon is drawn by tools/clean.py, the clouds softly.
Black is in all the palettes, for the shutters of part 04, but the picture has none.
Usage: title.py in.lbm output_prefix
Writes .chr (16K), .exr (960 bytes), .pal (9 steps of 16 colours from white to the last ones, which are for tools/glenz.py too), .png"""
import sys
import numpy as np
from clean import around, at, blur, palettes, points, wanted
from end import SEEN, USED, bits, cut, fade, join
from img2nes import NES, png, resize
from lbm import load

PALETTES = (0x21, 0x30, 0x32), (0x0C, 0x30, 0x32), (0x0C, 0x22, 0x32), (0x0C, 0x21, 0x32)          # of the letters, the demon, its shadows, where the two meet
MIX, STEPS = (4, .3, 0), 8                                   # parts, price and tint of a mix; steps of the fade, 14 frames each
# Colours of the original (those between them too), and ours for the even and the odd points: white, the upper bevel, the face, the side
LETTERS = (((0xFFFFFF,), (0x30, 0x30)), ((0xDBDBF7, 0xCBCFF3, 0xD3D7F3, 0xE3E3FB, 0xE7EFFF, 0xEBEBFF), (0x30, 0x32)), ((0xA7B7E7, 0xA3B3E7, 0xAFBBE7, 0xB7BFE7, 0xBBC3EB, 0xC3C7EF), (0x32, 0x21)),
           ((0x7B9FDB, 0x5F93CF, 0x6393CF, 0x6797D3, 0x6B97D3, 0x739BD7, 0x779FD7, 0x83A3DB, 0x87A7DF, 0x8FABDF, 0x93ABE3, 0x97AFE3, 0x9BAFE3), (0x21, 0x21)))

def goal(src):
    """What should be seen of each point, and which points are of the letters, with the white next to them"""
    im = resize(src, 256, 240); code = src.astype(int) @ [65536, 256, 1]; part = np.stack([resize(np.isin(code, c)[..., None], 256, 240)[..., 0] for c, _ in LETTERS]); solid = part[1:].sum(0); near = lambda m, s: blur(m[..., None] * 1., s)[..., 0]
    letter = solid + part[0] * (near(solid, 1.5) > .1) > .5; dark = wanted(im, 1)[..., 0] < .75; body = near(dark & (solid < .3), 3) > .08
    v = np.where(body[..., None], wanted(im, 1.6, 2), wanted(im, .5, 1.5)); kind = np.where(solid >= .5, part[1:].argmax(0) + 1, 0); odd = np.indices(kind.shape).sum(0) & 1; look = np.array([[SEEN[at(c)] for c in two] for _, two in LETTERS])
    odd[(kind == 1) & (around((kind == 0)[..., None], 1, np.max)[..., 0])] = 1; v[letter] = look[kind, odd][letter]; return v, letter

def main(src, out):
    v, letter = goal(load(src)); t = cut(v).astype(np.float32); total, lab, pal = palettes(t, sorted({c for p in PALETTES for c in p}), *MIX, PALETTES, False); pix = points(t, lab, pal, *MIX, False)
    flat = ((t[:, :, None] - SEEN[pal[:, 1:]][lab][:, None]) ** 2).sum(3).argmin(2) + 1; pix = np.where(cut(letter[..., None])[..., 0], flat, pix); ids = USED[pal]
    open(out + '.chr', 'wb').write(bits(pix).tobytes().ljust(16384, b'\0')); png(out + '.png', join(NES[ids[lab[:, None], pix]], 32))
    open(out + '.exr', 'wb').write(bytes(int(p) << 6 | i >> 8 for i, p in enumerate(lab)))
    open(out + '.pal', 'wb').write(fade(ids.ravel(), 255., STEPS).astype(np.uint8).tobytes())
    print(out, 'error %.2f' % total, 'palettes', [' '.join('%02X' % x for x in p) for p in ids], np.bincount(lab))

if __name__ == '__main__': main(*sys.argv[1:3])
