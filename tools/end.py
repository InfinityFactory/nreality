# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Data of part 16 (END): the final picture, 960 tiles with a palette for each 8x8 square, and its colours on the way from white and to black.
`convert` is also for the pictures of the credits (tools/credits.py).
Usage: end.py END_Data.cpp output_prefix"""
import itertools, re, sys
import numpy as np
from img2nes import IDS, NES, png, resize

BANK = 53                                                    # first bank, page 0 of the CHR
GAMMA, NOISE, HUE = 1.6, .1, 2.4                             # the eye mixes light, sees two far colours side by side, and wrong hues more than wrong greys
WHITE, BLACK = 16, 8                                         # steps of the two fades, 7 frames each
def eye(a): return (np.clip(a, 0, 255) / 255.) ** GAMMA
def seen(light):
    """Light -> what is seen: grey, and two differences of colour"""
    v = np.maximum(light, 0) ** (1 / GAMMA); y = v @ [.3, .59, .11]; return np.stack([y, (v[..., 0] - y) * HUE * .6, (v[..., 2] - y) * HUE * .5], -1)
USED = np.array([i for i in IDS if i not in (0x2D, 0x3D)])   # the greys that change much from a television to another
EYE = eye(NES[USED]); SEEN = seen(EYE)
def bayer(n): return np.zeros((1, 1)) if n == 1 else np.block([[4 * (b := bayer(n // 2)), 4 * b + 2], [4 * b + 3, 4 * b + 1]])
THRESHOLD = (bayer(8) + .5) / 64

def array(text, name): return np.array([int(x, 0) for x in re.findall(r'0x[0-9A-Fa-f]+|\d+', re.search(name + r'\[[^=]*=\s*\{(.*?)\};', text, re.S)[1])])
def picture(path):
    """Lines x columns x colour, 0-255"""
    b = array(open(path).read(), 'end_pic').astype(int); at = (b[8] | b[9] << 8) * 16; out = []
    for _ in range(400):
        n = b[at] | b[at + 1] << 8; r = b[at + 2:at + 2 + n].tolist(); at += 2 + n; row = []
        while r:
            c = r.pop(0)
            if c & 128: row += [r.pop(0)] * (c & 127)
            else: row.append(c)
        out.append(row[:320])
    return b[16:784].reshape(256, 3)[np.array(out)] * 255 // 63

def cut(a): h, w = a.shape[:2]; return a.reshape(h // 8, 8, w // 8, 8, -1).swapaxes(1, 2).reshape(h * w // 64, 64, -1)
def join(t, w): return t.reshape(-1, w, 8, 8, *t.shape[2:]).swapaxes(1, 2).reshape(-1, w * 8, *t.shape[2:])

ANY = (0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3)              # colours of a palette in the same mix

def mixes(i, j, k, parts, price=None, tint=0):
    """All the mixes of three colours, in parts: shares, what is seen of each, its price as noise. `tint`: one more price, for lit colours of far hues: they look like dirt"""
    w = np.array([(parts - b - c, b, c) for b in range(parts + 1) for c in range(parts + 1 - b)], np.float32) / parts
    s = SEEN[[i, j, k]]; noise = w @ (s ** 2).sum(1) - ((w @ s) ** 2).sum(1); lit = w * (s[:, 0] > .1); hue = lit @ (s[:, 1:] ** 2).sum(1) - ((lit @ s[:, 1:]) ** 2).sum(1) / np.maximum(lit.sum(1), 1e-9)
    return w, seen(w @ EYE[[i, j, k]]).astype(np.float32), ((NOISE if price is None else price) * noise + tint * hue).astype(np.float32)
def nearest(x, points, price):
    """x: what should be seen -> error of the best mix, and which one"""
    e = (points ** 2).sum(1) + price - 2 * x @ points.T; k = e.argmin(1); return e[np.arange(len(x)), k] + (x ** 2).sum(1), k

def palettes(tiles, fixed=(), count=4, tries=10, seed=1):
    """The palettes with the least error, black in all of them. tiles: squares x 64 x RGB. `fixed`: palettes (3 numbers in USED) that must be there"""
    x = seen(eye(tiles).reshape(-1, 4, 2, 4, 2, 3).mean((2, 4))).reshape(-1, 3).astype(np.float32); n = len(USED); T = len(tiles)
    pair = np.zeros((n, n, T, 16), np.float32)
    for i in range(n):
        for j in range(i, n): pair[i, j] = pair[j, i] = nearest(x, *mixes(0, i, j, 8)[1:])[0].reshape(T, 16)
    def cost(p): return np.min([pair[p[0], p[1]], pair[p[0], p[2]], pair[p[1], p[2]]], 0)
    rng = np.random.default_rng(seed); best = (1e9,)
    for _ in range(tries):
        lab = rng.integers(0, count, T) if _ else np.argsort(np.argsort(x[:, 0].reshape(T, 16).sum(1))) * count // T
        pal = [list(p) for p in fixed] + [list(rng.integers(1, n, 3)) for _ in range(count - len(fixed))]; old = 1e9
        for turn in range(30):
            for p in range(len(fixed), count):
                m = lab == p
                if not m.any(): m = rng.random(T) < .1
                for _ in range(2):
                    for s in range(3):
                        a, b = [c for k, c in enumerate(pal[p]) if k != s]
                        e = np.minimum(np.minimum(pair[a][:, m], pair[b][:, m]), pair[a, b][m]); pal[p][s] = int(e.sum((1, 2)).argmin())
            c = np.stack([cost(p).sum(1) for p in pal]); lab = c.argmin(0); total = c.min(0).sum()
            twin = [p for p in range(len(fixed), count) if not (lab == p).any() or any(set(pal[p]) == set(q) for q in pal[:p])]
            if twin and turn < 12: worst = c.min(0).argsort()[-max(T // 40, 1) * (1 + turn % 4):]; lab[lab == twin[0]] = 0 if twin[0] else 1; lab[worst] = twin[0]; old = 1e9; continue    # an idle palette for the worst squares
            if total > old * .9999: break
            old = total
        if total < best[0]: best = (total, lab, np.array([[0, *p] for p in pal]))
    return best

def choose(tiles, colours, price=None, use=ANY, fixed=(), tint=0):
    """As `palettes`, for a single picture that deserves it: all the sets of three of these colours (and black) are tried on all the squares, with the mixes in `use`.
    `fixed`: sets that must be there"""
    x = seen(eye(tiles).reshape(-1, 4, 2, 4, 2, 3).mean((2, 4))).reshape(-1, 3).astype(np.float32); at = [int(np.where(USED == c)[0][0]) for c in colours]
    sets = list(itertools.combinations(at, 3)); known = {}
    def error(t):
        if t not in known: known[t] = nearest(x, *mixes(*t, 8, price, tint)[1:])[0]
        return known[t]
    e = np.stack([np.min([error(tuple((0, *s)[k] for k in t)) for t in use], 0).reshape(-1, 16).sum(1) for s in sets]); best = (1e9,); keep = [sets.index(tuple(int(np.where(USED == c)[0][0]) for c in f)) for f in fixed]
    for first in e.sum(1).argsort()[:8]:
        pick, old = [*keep, first], 1e9
        while len(pick) < 4: pick.append(int(np.minimum(e, e[pick].min(0)).sum(1).argmin()))
        while (total := e[pick].min(0).sum()) < old - 1e-3:
            old = total
            for k in range(len(keep), 4): pick[k] = int(np.minimum(e, e[pick[:k] + pick[k + 1:]].min(0)).sum(1).argmin())
        if total < best[0]: best = (total, e[pick].argmin(0), np.array([[0, *sets[p]] for p in pick]))
    return best

def dither(tiles, lab, pal, use=ANY, price=None, tint=0):
    """Each point: the best mix of three colours of its palette, then one of them by the threshold, from dark to bright"""
    out = np.zeros(tiles.shape[:2], int); th = np.tile(THRESHOLD.ravel(), (len(tiles), 1))
    for p, ids in enumerate(pal):
        m = lab == p
        if not m.any(): continue
        x = seen(eye(tiles[m])).reshape(-1, 3).astype(np.float32); best, r = np.full(len(x), 1e9), np.zeros(len(x), int)
        for t in use:
            t = sorted(t, key=lambda c: SEEN[ids[c]][0]); w, points, noise = mixes(*(ids[c] for c in t), 16, price, tint); e, k = nearest(x, points, noise)
            v = th[m].ravel(); pick = np.array(t)[(v[:, None] > np.cumsum(w[k], 1)[:, :2]).sum(1)]; r = np.where(e < best, pick, r); best = np.minimum(best, e)
        out[m] = r.reshape(-1, 64)
    return out

def convert(im, fixed=(), **more):
    """im: lines x columns x RGB -> error, palette of each square, palettes, points 0-3 of each square, picture"""
    t = cut(im); lit = t.max((1, 2)) > 6; lab = np.zeros(len(t), int); total, lab[lit], pal = palettes(t[lit], fixed, **more); pix = dither(t, lab, pal)
    return total, lab, USED[pal], pix, join(NES[USED[pal][lab[:, None], pix]], im.shape[1] // 8)

def bits(pix): p = pix.reshape(-1, 8, 8); return np.concatenate([np.packbits(p & 1, axis=2), np.packbits(p >> 1, axis=2)], 1).astype(np.uint8).reshape(-1, 16)

def fade(ids, frm, steps):
    """Colours from `frm` (0-255) to the palette: `steps` + 1 rows, the last one is the palette. Colour 20 is white as 30, so it is left out"""
    rows = [USED[((seen(eye(NES[ids] * s / steps + frm * (1 - s / steps)))[:, None] - SEEN) ** 2).sum(2).argmin(1)] for s in range(steps)]
    return np.array([[0x30 if frm else 0x0F] * len(ids) if i == 0 else r for i, r in enumerate(rows)] + [ids])
def table(name, rows): return name + ':\n' + ''.join('    .byte ' + ', '.join(f'${int(x):02X}' for x in r) + '\n' for r in rows)
def pack(lab): return (np.asarray(lab).reshape(-1, 4) << [0, 2, 4, 6]).sum(1).reshape(-1, 20)                      # palettes of four squares in a byte

def main(src, out):
    im = resize(picture(src), 256, 240); assert not im[:8].any()                     # the first row uses the empty tile 255
    total, lab, pal, pix, shot = convert(im); lab[:32] = 0; chr_ = bits(pix); assert not chr_[:32].any()
    open(out + '.chr', 'wb').write(chr_.tobytes().ljust(16384, b'\0')); png(out + '.png', np.concatenate([im, shot], 1)); np.savez(out + '.npz', lab=lab, pal=pal, pix=pix)
    open(out + '.exr', 'wb').write(bytes(int(p) << 6 | BANK + (3 if i < 32 else i >> 8) for i, p in enumerate(lab))); ids = pal.ravel()
    with open(out + '.inc', 'w') as f:
        f.write(f'; made by tools/end.py\nEND_BANK = {BANK}\nEND_WHITE = {WHITE}\nEND_BLACK = {BLACK}\n')
        f.write(table('end_white', fade(ids, 255., WHITE)[1:]) + table('end_black', fade(ids, 0., BLACK)[::-1]))
    print(out, 'error %.1f' % total, 'palettes', [' '.join('%02X' % x for x in p) for p in pal], np.bincount(lab))

if __name__ == '__main__': main(*sys.argv[1:3])
