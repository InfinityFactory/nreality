# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Pictures that stand still, drawn clean: firm shapes and flat areas instead of scattered points of far colours. For tools/title.py and tools/credits.py.
A point is one colour or a mix of two of its palette, in few parts, and a mix pays for how far its two colours are. All the sets of three colours are tried on all the squares"""
import itertools
import numpy as np
from end import EYE, SEEN, THRESHOLD, USED, cut, eye, join, seen
from img2nes import NES

COARSE = np.argsort(np.argsort(THRESHOLD[:4, :4].ravel())).reshape(4, 4) / 16 + 1 / 32               # 4x4: a mix in quarters is a regular pattern
ALL = tuple(int(c) for c in USED[1:])
def at(c): return int(np.where(USED == c)[0][0])
def blur(a, s):
    r = int(np.ceil(s * 3)); k = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * s * s)); k /= k.sum()
    for ax in (0, 1): p = np.pad(a, [(r, r) if x == ax else (0, 0) for x in range(3)], 'edge').swapaxes(0, ax); a = sum(w * p[i:len(p) - 2 * r + i] for i, w in enumerate(k)).swapaxes(0, ax)
    return a
def around(a, r, f): p = np.pad(a, ((r, r), (r, r), (0, 0)), 'edge'); h, w = a.shape[:2]; return f([p[i:i + h, j:j + w] for i in range(2 * r + 1) for j in range(2 * r + 1)], 0)

def wanted(im, gain=1.5, size=1.5, lift=1., vivid=1., limit=0):
    """What should be seen of a picture, a little drawn: `gain` for what differs from its surroundings, of this `size`, but no new border beyond the shades within `limit` points; `lift` under 1
    brings out the dark; `vivid`: the colours of the NES are strong, and a pale one would be a mix of far colours"""
    v = seen(eye(im)); mean = blur(v, size); w = mean + gain * (v - mean)
    if limit: w = np.clip(w, around(v, limit, np.min), around(v, limit, np.max))
    w[..., 0] = np.maximum(w[..., 0], 0) ** lift; w[..., 1:] *= vivid; return w

def pairs(x, ids, parts, price, tint):
    """Points x (what is seen) and colours -> for each two of them the error of the best mix, and its share of the second. `price` of the distance of the two, `tint` for the hue, if both are lit"""
    f = np.arange(parts + 1) / parts; own = (x ** 2).sum(1); out = {}
    for i, a in enumerate(ids):
        for j, b in enumerate(ids[i:], i):
            far = (SEEN[a] - SEEN[b]) ** 2; mix = seen(EYE[a] * (1 - f[:, None]) + EYE[b] * f[:, None]); cost = f * (1 - f) * (price * far.sum() + tint * far[1:].sum() * (min(SEEN[a][0], SEEN[b][0]) >= .1))
            e = (mix ** 2).sum(1) + cost - 2 * x @ mix.T; k = e.argmin(1); out[i, j] = (e[np.arange(len(x)), k] + own).astype(np.float32), f[k]
    return out

def palettes(tiles, colours, parts, price, tint, fixed=(), black=True, count=4):
    """-> error, palette of each square, the palettes: black (but `black` = not in the picture) and three of `colours`; `fixed` ones first"""
    ids = [0] + [at(c) for c in colours]; T, n = len(tiles), len(ids); pair = pairs(tiles.reshape(-1, 3).astype(np.float32), ids, parts, price, tint); sets = list(itertools.combinations(range(1, n), 3))
    two = {(i, j): np.minimum(np.minimum(pair[0, i][0], pair[0, j][0]), pair[i, j][0]) if black else pair[i, j][0] for i in range(1, n) for j in range(i + 1, n)}
    e = np.stack([np.minimum(np.minimum(two[a, b], two[a, c]), two[b, c]).reshape(T, -1).mean(1) for a, b, c in sets]); best = (1e9,)
    keep = [sets.index(tuple(sorted(1 + colours.index(c) for c in f))) for f in fixed]
    for first in e.sum(1).argsort()[:12]:
        pick, old = [*keep, int(first)][:count], 1e9
        while len(pick) < count: pick.append(int(np.minimum(e, e[pick].min(0)).sum(1).argmin()))
        while (total := e[pick].min(0).sum()) < old - 1e-4:
            old = total
            for k in range(len(keep), count): pick[k] = int(np.minimum(e, e[pick[:k] + pick[k + 1:]].min(0)).sum(1).argmin())
        if total < best[0]: best = (total, e[pick].argmin(0), np.array([[0] + [ids[i] for i in sets[p]] for p in pick]))
    return best

def points(tiles, lab, pal, parts, price, tint, black=True):
    """Points 0-3 of each square"""
    out = np.zeros(tiles.shape[:2], int); threshold = np.tile(np.tile(COARSE, (2, 2)).ravel(), (len(tiles), 1))
    for p, ids in enumerate(pal):
        m = lab == p; x = tiles[m].reshape(-1, 3); best, r, v = np.full(len(x), 1e9), np.zeros(len(x), int), threshold[m].ravel()
        for (i, j), (e, f) in pairs(x, ids.tolist(), parts, price, tint).items():
            if i == j or not (i or black): continue
            up = SEEN[ids[i]][0] <= SEEN[ids[j]][0]; r = np.where(e < best, np.where((f if up else 1 - f) > v, j if up else i, i if up else j), r); best = np.minimum(best, e)
        out[m] = r.reshape(-1, 64)
    return out

def convert(im, fixed=(), colours=ALL, leave=(), parts=4, price=.3, tint=.2, black=True, **look):
    """As the one of tools/end.py. `leave`: colours not to use"""
    t = cut(wanted(im, **look)).astype(np.float32); lit = cut(im).max((1, 2)) > 6; lab = np.zeros(len(t), int); mix = parts, price, tint
    total, lab[lit], pal = palettes(t[lit], [c for c in colours if c not in leave], *mix, fixed, black); pix = points(t, lab, pal, *mix, black)
    return total, lab, USED[pal], pix, join(NES[USED[pal][lab[:, None], pix]], im.shape[1] // 8)
