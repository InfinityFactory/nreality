# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Data of the opening (part 00, ALKU): the 512 pixel wide horizon and the texts over it.
Usage: alku.py ALKU_directory output_prefix first_bank
The horizon fills two name tables. In ExAttr mode they share the palette and the 4K CHR bank of
each square, so palettes are chosen for pairs of squares 256 pixels apart.
The texts stand still while the horizon moves, so each has 8 sets of tiles, one per pixel."""
import sys
import numpy as np
import end
from lbm import load
from img2nes import NES, IDS, resize, err, png

TOP, ROWS, LEVELS = 3, 23, 8
FONT = "ABCDEFGHIJKLMNOPQRSTUVWXabcdefghijklmnopqrstuvwxyz0123456789!?,.:"
LOGO = '\1'                                                  # the Dolby Surround logo: the font has it in two halves
# (first row in tiles, text) as in MAIN.C
STILL = [[(9, 'A'), (12, 'Future Crew'), (15, 'Production')],
         [(11, 'First Presented'), (14, 'at Assembly 93')],
         [(9, 'in'), (12, LOGO)]]
MOVING = [[(7, 'Graphics'), (10, 'Marvel'), (13, 'Pixel')],
          [(7, 'Music'), (10, 'Purple Motion'), (13, 'Skaven')],
          [(5, 'Code'), (8, 'Psi'), (11, 'Trug'), (14, 'Wildfire')],
          [(7, 'Additional Design'), (10, 'Abyss'), (13, 'Gore')]]
TEXT_RGB = [(70, 80, 120), (150, 165, 205), (235, 240, 255)]

def glyphs(path):
    a = load(path).astype(int).sum(2); lv = np.unique(a); g = np.searchsorted(lv, a) / (len(lv) - 1)
    ink, out, x = g.any(0), {}, 0
    for ch in FONT:
        while not ink[x]: x += 1
        b = x
        while ink[x]: x += 1
        out[ch] = g[:, b:x]
    wide = np.flatnonzero(np.diff(np.r_[0, ink, 0])).reshape(-1, 2); (a, b), (c, d) = [w for w in wide if w[1] - w[0] > 100]
    half = np.zeros((2, 40, b - a)); half[0, :30], half[1, 19:] = g[:, a:b], g[:21, c:d]      # the second is 19 lines lower
    out[LOGO] = half.max(0); out[' '] = np.zeros((len(g), 16)); return out

def line(font, text):
    """320x400 pixels -> 256x240: 0.8 of the width, 0.6 of the height."""
    p = np.concatenate([np.pad(font[c], ((0, 0), (0, 2))) for c in text], 1); high = len(p) < 40
    p = np.pad(p, ((high, 9 * high), (0, -p.shape[1] % 5)))  # 40 lines become 24
    return resize(p[..., None], p.shape[1] * 4 // 5, 24)[..., 0]

def bits(pix):
    return np.concatenate([np.packbits(pix & 1, axis=-1), np.packbits(pix >> 1, axis=-1)], -2).astype(np.uint8)

def text(font, lines, shifts):
    """Runs of squares (row, column, count), and one CHR bank for each shift."""
    img = np.zeros((240, 272))
    for row, t in lines:
        a = line(font, t); x = 128 - a.shape[1] // 2; img[row*8:row*8+24, x:x+a.shape[1]] = a
    img = np.digitize(img, [.16, .42, .72]); ink = np.zeros((30, 34), bool)
    sh = [np.roll(img, s, 1) for s in range(shifts)]
    cut = [a.reshape(30, 8, 34, 8).swapaxes(1, 2) for a in sh]
    for c in cut: ink |= c.any((2, 3))
    runs = []                                                # gaps of 3 squares or more are skipped
    for r in range(30):
        for x in np.where(ink[r])[0].tolist():
            if runs and runs[-1][0] == r and x - runs[-1][1] - runs[-1][2] < 3: runs[-1][2] = x - runs[-1][1] + 1
            else: runs.append([r, x, 1])
    n = sum(k for _, _, k in runs)
    # A move writes 7 bytes of code for each square, up to 40 for each run (see alku.s)
    assert n * 7 + len(runs) * 40 + 5 <= 1216 and n <= 140, ('too large for the code in RAM or the vblank', lines, n, len(runs))
    return runs, [bits(np.concatenate([c[r, x:x+k] for r, x, k in runs])).tobytes().ljust(4096, b'\0') for c in cut], img

# Ground; ground and glow; the fighters of part 01, not used by the horizon (all the squares do better with the other two). Black, 0C and 00 make
# the dark slate blue of the original, that no colour of the NES has
LOOK, SHARP = (1.6, .08, 2), .5
PALETTES = np.array([[0x0F, 0x0C, 0x00, 0x10], [0x0F, 0x0C, 0x00, 0x04], [0x0F, 0x0C, 0x21, 0x31]])
THRESHOLD = np.array([[0,32,8,40,2,34,10,42],[48,16,56,24,50,18,58,26],[12,44,4,36,14,46,6,38],[60,28,52,20,62,30,54,22],
                      [3,35,11,43,1,33,9,41],[51,19,59,27,49,17,57,25],[15,47,7,39,13,45,5,37],[63,31,55,23,61,29,53,21]])

def tune(gamma, noise, hue):
    """How `mixture` sees (see end.py). Only for the program that runs"""
    end.GAMMA, end.NOISE, end.HUE = gamma, noise, hue; end.EYE = end.eye(NES[end.USED]); end.SEEN = end.seen(end.EYE)

def mixture(t, ids, parts=16):
    """The best mix of three colours of the palette for each point. t: ... x RGB -> error, the three from dark to bright, where the 2nd and the 3rd begin"""
    x = end.seen(end.eye(t)).reshape(-1, 3).astype(np.float32); at = [int(np.where(end.USED == i)[0][0]) for i in ids]
    err, three, start = np.full(len(x), 1e9), np.zeros((len(x), 3), int), np.ones((len(x), 2))
    for c in ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3)):
        c = sorted(c, key=lambda c: end.SEEN[at[c]][0]); w, seen, price = end.mixes(*(at[i] for i in c), parts); e, k = end.nearest(x, seen, price)
        m = e < err; err[m], three[m], start[m] = e[m], c, np.cumsum(w[k[m]], 1)[:, :2]
    s = t.shape[:-1]; return err.reshape(s), three.reshape(*s, 3), start.reshape(*s, 2)
def dither(m, th): return np.take_along_axis(m[1], (th[..., None] > m[2]).sum(-1)[..., None], -1)[..., 0]

def scattered(n=16, size=1.5):
    """Threshold n x n without a grid: each new point goes where the ones before it are farthest, round the sides too"""
    d = np.minimum(np.arange(n), n - np.arange(n)); near = np.exp(-(d[:, None] ** 2 + d ** 2) / (2 * size ** 2))
    full, out = np.random.default_rng(1).random((n, n)) * 1e-3, np.zeros((n, n))
    for i in range(n * n): y, x = np.unravel_index(full.argmin(), full.shape); out[y, x] = (i + .5) / n / n; full += np.roll(near, (y, x), (0, 1)); full[y, x] = 1e9
    return out

def horizon(path):
    """-> palette of each square (the same in both screens), palettes, points 0-3 of each square, how far it is from the original"""
    src = load(path)[:150].astype(float); tune(*LOOK)
    star = src.sum(2) * (np.arange(150) < 92)[:, None]; pad = np.pad(star, 4, 'wrap')
    sky = (star > 110) & (star > 3 * sum(np.roll(pad, (y, x), (0, 1))[4:-4, 4:-4] for y in range(-4, 5) for x in range(-4, 5)) / 81)       # not the rocks
    im = src.copy(); im[sky] = (0, 0, 15); im = resize(im, 512, 180)
    im[..., 2] -= 15 * np.clip(1 - (im @ [.3, .59, .11] - 2) / 12, 0, 1)                         # the darkest blue of the sky becomes black
    blur = sum(np.roll(im, (y, x), (0, 1)) for y in (-1, 0, 1) for x in (-1, 0, 1)) / 9; ground = np.arange(180)[:, None, None] > 60; im = np.where(ground, im + SHARP * (im - blur), im).clip(0)
    glow = (im[..., 1] < 6) & (im[..., 0] > 5); im[glow] *= 1.4                                 # few points: they need some help
    im, glow = np.concatenate([im, np.zeros((4, 512, 3))]).clip(0), np.concatenate([glow, np.zeros((4, 512), bool)])
    th = np.where(glow, np.tile(scattered(), (12, 32))[:184], np.tile((THRESHOLD + .5) / 64, (23, 64)))
    square = lambda a: a.reshape(ROWS, 8, 2, 32, 8, *a.shape[2:]).swapaxes(1, 2).swapaxes(2, 3)           # row, screen, column, 8 x 8
    t, th = square(im), square(th); got = [mixture(t, p) for p in PALETTES]
    cost = np.stack([g[0].sum((1, 3, 4)) for g in got]); cost[1, square(glow).sum((1, 3, 4)) < 4] = 1e9; lab = cost.argmin(0); pix = np.choose(lab[:, None, :, None, None], [dither(g, th) for g in got]).swapaxes(0, 1)     # screen, row, column
    for y, x in zip(*np.where(sky)):                         # one pixel for each star
        r, c = int(y * 1.2), int(x * .8); pix[c // 256, r // 8, c % 256 // 8, r % 8, c % 8] = 3 if star[y, x] > 225 and lab[r // 8, c % 256 // 8] == 0 else 2
    return lab, PALETTES, pix

# Steps from black, by hand: the nearest colours would go through olive. One change at each step
STEPS = {0x0C: '0F 0F 0F 0F 0F 0C 0C 0C 0C', 0x00: '0F 0F 0F 0C 0C 0C 0C 00 00', 0x10: '0F 0F 0C 0C 00 00 00 00 10', 0x04: '0F 0F 0F 0F 0F 0F 04 04 04',
         0x21: '0F 0F 0F 0C 0C 0C 11 21 21', 0x31: '0F 0F 0C 0C 00 00 10 31 31', 0x30: '0F 0C 0C 00 00 10 10 30 30'}
CLEAN = np.array([0x30] + [i for i in IDS if i & 15 not in (7, 8)])

def shade(ids, levels):
    return [[int(STEPS[int(i)].split()[s], 16) for i in ids] for s in range(levels + 1)]

def main(src, out, first):
    first = int(first); font = glyphs(src + '/FONA.LBM'); lab, pal, pix = horizon(src + '/HOI.LBM')
    chr_, names, ex = bytearray(), np.zeros((2, 30, 32), np.uint8), np.zeros((30, 32), np.uint8); ex[:] = first
    for g in range(0, ROWS, 4):                               # 4 rows of both screens in each bank
        tiles = {} if g else {bytes(16): 0}
        for r in range(g, min(g + 4, ROWS)):
            ex[TOP + r] = lab[r] << 6 | first + g // 4
            for s in range(2):
                for c in range(32): names[s, TOP + r, c] = tiles.setdefault(bits(pix[s, r, c]).tobytes(), len(tiles))
        assert len(tiles) <= 256, len(tiles); chr_ += b''.join(tiles).ljust(4096, b'\0')
    inc, shots = [], []
    for i, lines in enumerate(STILL + MOVING):
        runs, banks, img = text(font, lines, 1 if i < len(STILL) else 8); shots.append(img)
        inc.append((first + len(chr_) // 4096, runs)); chr_ += b''.join(banks)
    chr_ = chr_.ljust((end.BANK - first) * 4096, b'\0')       # the banks left are for the credits
    text_ids = IDS[err(np.array(TEXT_RGB, float), IDS).argmin(-1)]
    open(out + '.chr', 'wb').write(chr_); open(out + '.nam', 'wb').write(b''.join(n.tobytes().ljust(1024, b'\0') for n in names)); open(out + '.exr', 'wb').write(ex.tobytes().ljust(1024, b'\0'))
    with open(out + '.inc', 'w') as f:
        f.write(f'; made by tools/alku.py\nFIRST_BANK = {first}\n')
        f.write('text_lo: .byte ' + ', '.join(f'<text{i}' for i in range(len(inc))) + '\ntext_hi: .byte ' + ', '.join(f'>text{i}' for i in range(len(inc))) + '\n')
        for i, (bank, runs) in enumerate(inc):                # bank, then row, column, count; 0 = end
            f.write(f'text{i}: .byte {bank}' + ''.join(f', {r}, {x}, {n}' for r, x, n in runs) + ', 0\n')
        for name, ids in (('pic_pal', pal[:, 1:].ravel()), ('txt_pal', text_ids)):
            f.write(name + ':\n' + ''.join('    .byte ' + ', '.join(f'${int(x):02X}' for x in s) + '\n' for s in shade(ids, LEVELS)))
        full = np.r_[0x0F, pal[0, 1:], 0x0F, pal[1, 1:], 0x0F, pal[2, 1:], 0x0F, text_ids * 0 + 0x0F]
    rgb = np.concatenate([NES[pal[lab][..., None, :].repeat(64, 2).reshape(ROWS, 32, 8, 8, 4)[np.arange(ROWS)[:, None, None, None], np.arange(32)[None, :, None, None], np.arange(8)[:, None], np.arange(8), pix[s]]].swapaxes(1, 2).reshape(ROWS * 8, 256, 3) for s in range(2)], 1)
    full = np.zeros((240, 512, 3)); full[TOP*8:TOP*8+ROWS*8] = rgb; png(out + '.png', full)
    tp = np.concatenate([[(0, 0, 0)], NES[text_ids]]); png(out + '_text.png', np.concatenate([np.concatenate([tp[s[:, :256]] for s in shots[k:k+4]] + [np.zeros((240, 256, 3))] * max(0, k + 4 - len(shots)), 1) for k in (0, 4)]))
    print(out, len(chr_) // 4096, 'banks; palettes', [' '.join('%02X' % x for x in p) for p in pal], 'text', ['%02X' % x for x in text_ids], 'squares', [sum(n for _, _, n in r) for _, r in inc])

if __name__ == '__main__': main(*sys.argv[1:4])
