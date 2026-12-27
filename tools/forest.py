# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Part 08: the mountains with the text that runs over them.
Usage: forest.py Forest_Data.cpp output_prefix

The original has a list of places on the screen for each point of a text 237x31. On the NES each 8x8 square of the
screen that the text can reach has a few tiles, made for it: they all have the same number, in different banks, so
one byte of the ExRAM chooses among them. To choose, the CPU looks at 1 to 6 points of the text, the ones that say
most about that square (`pick`), and finds the byte in a table.
.chr  14 banks; .scr  the screen without text, names then ExRAM; .txt  the text, 4 bytes for each column, the first point is the high bit;
.inc  constants, palettes and the writes to the ExRAM; .s  4 banks of code that looks at the points and their tables; .npz  for the test"""
import re, sys
from itertools import combinations
import numpy as np
import end
from alku import bits
from img2nes import NES, W, png, resize

FPS, HZ = 60.0988, 70
BANK, BANKS = 45, 14                                         # in the last page of 256K
WIDE, HIGH, LEFT = 237, 31, 104                              # the window of text; at the start its first 104 columns are empty
STEPS = 640 - 133 + 88                                       # one column each 3 frames of the original
CUT = 2000                                                   # and what one more has to give
MOST = 6                                                     # points of the text for a square
PAL = np.array([[0x0F, 0x0C, 0x00, 0x21], [0x0F, 0x00, 0x21, 0x33], [0x0F, 0x09, 0x00, 0x21], [0x0F, 0x09, 0x00, 0x33]])
KIND = np.array([0, 1, 1, 1,  0, 1, 1, 1,  0, 2, 2, 1,  0, 2, 1, 1]).reshape(4, 4)      # of each colour: ground and text, or leaves, which come first. Black is for all
CALM, LEAF = 3., 1.2                                         # price of the noise, more than in end.py; light of the leaves, for more flat green

def array(src, name):
    a = src.index(name + '[]'); a = src.index('{', a) + 1
    return np.array([int(x, 0) for x in re.findall(r'0x[0-9a-fA-F]+|\d+', src[a:src.index('}', a)])], np.uint8)

class Forest:
    def __init__(self, path):
        src = open(path).read(); back = array(src, 'forest_hback'); self.back = back[778:].reshape(200, 320).astype(int)
        self.pal = back[10:778].reshape(256, 3).astype(int)                         # 0-63
        self.text = array(src, 'forest_o2')[778:778 + 640 * HIGH].reshape(HIGH, 640).astype(int); self.map = np.full(64000, -1)
        for k in '123':
            p, i = array(src, 'forest_posi' + k).view('<u2').tolist(), 0
            for q in range(WIDE * HIGH):
                n = p[i]; self.map[p[i + 1:i + 1 + n]] = q; i += 1 + n
        self.map = self.map.reshape(200, 320)
    def window(self, step):
        c = np.arange(WIDE) - LEFT + step; return np.where(c < 0, 0, self.text[:, c.clip(0, 639)])
    def picture(self, step):
        """Colours of the original, 320x200, when the text has moved by `step` columns. None = no text"""
        if step is None: return self.back
        w = self.window(step).ravel()[self.map.clip(0)] * (self.map >= 0); return self.back + np.where(w, w + 128, 0) & 255

squares = lambda a: a.reshape(30, 8, 32, 8, -1).swapaxes(1, 2).reshape(960, 64, -1)
def blend(light, p, calm, slots=range(4)):
    """Light (m, 3) -> error, and shares (m, 4) of the colours p whose mix is seen as the nearest. slots: which colours can be used"""
    ids = [int(np.nonzero(end.USED == c)[0][0]) for c in p]; best, out = np.full(len(light), np.inf), np.zeros((len(light), 4)); seen = end.seen(light).astype(np.float32); slots = [0] * (3 - len(slots)) + list(slots)
    for t in combinations(slots, 3):
        w, points, price = end.mixes(*(ids[c] for c in t), 16); parts = [end.nearest(x, points, price * calm) for x in np.array_split(seen, len(seen) // 8192 + 1)]; e, k = (np.concatenate(v) for v in zip(*parts))
        m = e < best; best[m] = e[m]; z = np.zeros((m.sum(), 4))
        for c, v in zip(t, w[k[m]].T): z[:, c] += v
        out[m] = z
    return best, out

def quantise(t, kind, same=False):
    """Tiles -> palette and points. The leaves appear before the ground and the text: each has colours of its own. `same`: one palette for all"""
    x, kind = end.eye(t).reshape(-1, 3), np.broadcast_to(kind, t.shape[:2]).ravel(); x[kind == 2] *= LEAF; error, share = np.zeros((4, len(x))), np.zeros((4, len(x), 4))
    for p in range(4):
        for k in (1, 2):
            m = kind == k; error[p, m], share[p, m] = blend(x[m], PAL[p], CALM, [0] + np.nonzero(KIND[p] == k)[0].tolist())
    e = error.reshape(4, -1, 64).sum(2); lab = np.full(len(t), e.sum(1).argmin()) if same else e.argmin(0); s = np.cumsum(share.reshape(4, -1, 64, 4)[lab, np.arange(len(t))], 2)[..., :3]
    return lab, (end.THRESHOLD.reshape(1, 64, 1) > s).sum(2).astype(np.uint8)

def pick(cells, t):
    """The points of the text that say most about the square, one at a time. cells: steps x points, t: steps x values"""
    key, chosen, total = np.zeros(len(t), int), [], (t ** 2).sum()
    def cost(k):
        n = np.bincount(k); s = np.zeros((len(n), t.shape[1])); np.add.at(s, k, t); return total - ((s ** 2).sum(1) / np.maximum(n, 1)).sum()
    now = cost(key)
    while len(chosen) < MOST:
        c = [cost(key * 2 + cells[:, j]) for j in range(cells.shape[1])]; j = int(np.argmin(c))
        if now - c[j] < 64 * CUT: break
        chosen.append(j); key = key * 2 + cells[:, j]; now = c[j]
    return chosen, key

def merge(centre, n):
    """Joins the groups two by two, the most alike first -> for each number of tiles, the group of each group and the error"""
    alive, group, c, n = list(range(len(n))), np.arange(len(n)), centre.astype(float).copy(), n.astype(float).copy(); out = {len(n): (group.copy(), 0.)}; e = 0.
    while len(alive) > 1:
        a = c[alive]; m = n[alive]; d = ((a[:, None] - a[None]) ** 2).sum(2) * (m[:, None] * m[None] / (m[:, None] + m[None])); d[np.arange(len(m)), np.arange(len(m))] = np.inf
        i, j = divmod(int(d.argmin()), len(m)); e += d[i, j]; i, j = alive[i], alive[j]
        c[i] = (c[i] * n[i] + c[j] * n[j]) / (n[i] + n[j]); n[i] += n[j]; group[group == j] = i; alive.remove(j); out[len(alive)] = (group.copy(), e)
    return out

def main(src, out):
    f = Forest(src); rgb = np.round(f.pal * 255 / 63); shrink = lambda a: resize(rgb[a], 256, 240)
    share = lambda m: squares(resize(m[..., None] * 1., 256, 240))[..., 0] > .5; leaf = share((f.back >= 32) & (f.map < 0)) + 1
    clean = squares(shrink(f.back)); full = squares(shrink(f.back + np.where(f.map >= 0, 134, 0) & 255))
    moving = np.nonzero(np.abs(full - clean).max((1, 2)) > 24)[0]; still = np.setdiff1d(np.arange(960), moving)
    frames = np.stack([squares(shrink(f.picture(s)))[moving] for s in range(STEPS)], 1).astype(np.float32); at = {p: i for i, p in enumerate(moving)}   # square, step, point, colour
    written = np.stack([share(f.picture(s) >= 128)[moving] for s in range(STEPS)], 1)
    # what each square looks at, and its groups of steps
    yy, xx = ((np.arange(240) + .5) / 1.2).astype(int), ((np.arange(256) + .5) * 1.25).astype(int); places = squares(f.map[yy][:, xx][..., None])[..., 0]
    windows = np.stack([f.window(s).ravel() > 0 for s in range(STEPS)]); near = {}
    look, curve = {}, {}
    for p in moving:
        q = np.unique(places[p]); q = q[q >= 0]
        if not len(q): q = np.unique(f.map[int(p // 32 * 8 / 1.2):int(p // 32 * 8 / 1.2) + 8, int(p % 32 * 10):int(p % 32 * 10) + 10]); q = q[q >= 0]
        t = (frames[at[p]] * W).reshape(STEPS, -1); chosen, key = pick(windows[:, q].astype(int), t); have, inv, n = np.unique(key, return_inverse=True, return_counts=True)
        centre = np.zeros((len(have), t.shape[1])); np.add.at(centre, inv, t); centre /= n[:, None]; look[p] = q[chosen], have, inv, n, centre; curve[p] = merge(centre, n)
    # tiles for all: one more to the square that gains most, as long as there is room
    lab, pix = quantise(clean, leaf); static = {}
    for p in still: static.setdefault((int(lab[p]), pix[p].tobytes()), []).append(p)
    only = {k[1] for k in static}; room = BANKS * 256 - len(only) - 24; count = {p: 1 for p in moving}
    while sum(count.values()) < room:
        def gain(p):
            c = count[p]; return -1 if c + 1 not in curve[p] or c >= BANKS else curve[p][c][1] - curve[p][c + 1][1]
        if not near: near = {p: gain(p) for p in moving}
        p = max(near, key=near.get)
        if near[p] <= 0: break
        count[p] += 1; near[p] = gain(p)
    chr_, use = np.zeros((BANKS, 256, 8, 8), np.uint8), [0] * 256; name, attr = np.zeros(960, int), np.zeros(960, int); tables, clear = {}, {}
    for p in sorted(moving, key=lambda p: -count[p]):
        points, have, inv, n, centre = look[p]; group = curve[p][count[p]][0]; g = np.unique(group)
        seen = []
        for k in g:                                                          # a real picture for each tile and not a blend: sharper
            steps = np.nonzero(group[inv] == k)[0]; t = frames[at[p], steps]; seen.append(steps[((t - t.mean(0)) ** 2).sum((1, 2)).argmin()])
        green = leaf[p] == 2; t = frames[at[p], seen]
        if green.any(): t = np.where(green[:, None], clean[p], t)
        l, x = quantise(t, np.where(green, 2, 1) if green.any() else np.where(written[at[p], seen], 1, leaf[p]), green.any())   # the text is behind the leaves: their points never change
        fit = [k for k in range(256) if use[k] + len(g) <= BANKS]; assert fit, 'no room'; k = max(fit, key=lambda k: use[k]); name[p] = k
        byte = [int(l[i]) << 6 | BANK + use[k] + i for i in range(len(g))]; chr_[use[k]:use[k] + len(g), k] = x.reshape(-1, 8, 8); use[k] += len(g)
        table = np.full(1 << len(points), byte[0]); 
        where = {int(k): i for i, k in enumerate(g)}
        for i, k in enumerate(have): table[k] = byte[where[int(group[i])]]
        for k in range(len(table)):                                                                  # never seen: as the nearest one seen
            if k not in have: table[k] = table[min(have, key=lambda h: (bin(h ^ k).count('1'), h))]
        tables[p] = table; attr[p] = table[have[inv[0]]]                                              # as at the start
    slot = {}
    for x in sorted(only):
        k = min(range(256), key=lambda k: use[k]); assert use[k] < BANKS, 'no room'; chr_[use[k], k] = np.frombuffer(x, np.uint8).reshape(8, 8); slot[x] = k, use[k]; use[k] += 1
    for (l, x), ps in static.items(): name[ps] = slot[x][0]; attr[ps] = l << 6 | BANK + slot[x][1]
    print(len(moving), 'squares move,', len(only), 'tiles stay,', sum(use), 'tiles, points looked at', sum(len(v[0]) for v in look.values()), 'tables', sum(len(t) for t in tables.values()))
    np.savez(out + '.npz', chr=chr_, name=name, attr=attr, moving=moving, points=np.array([list(look[p][0]) + [-1] * (MOST - len(look[p][0])) for p in moving]), tables=np.concatenate([np.pad(tables[p], (0, 64 - len(tables[p]))) for p in moving]))
    return f, chr_, name, attr, moving, look, tables

# From black: the leaves, then the ground and the text; at last all goes. In the original the red, the green and the blue grow at the same speed, each until
# its value, so all is grey before it is blue; at the end they go down together, and the blue is the last. The five steps of each colour, in and out
GROW = {0x0C: '0F 0C 0C 0C 0C', 0x00: '0F 00 00 00 00', 0x21: '00 00 10 21 21', 0x33: '00 00 10 10 33', 0x09: '08 08 09 09 09'}
FALL = {0x0C: '0C 0F 0F 0F 0F', 0x00: '00 0C 0F 0F 0F', 0x21: '1C 0C 01 01 0F', 0x33: '10 00 03 01 0F'}        # the leaves are black at once
def fades():
    """16 palettes: black, 5 for the leaves, 5 for the rest, 5 to black"""
    def c(k, kind, i):
        if i > 10: return int(FALL[k].split()[i - 11], 16) if kind == 1 else 0x0F
        i -= 5 * (kind == 1); return int(GROW[k].split()[min(i, 5) - 1], 16) if kind and i > 0 else 0x0F
    return [[c(int(k), kind, i) for k, kind in zip(PAL.ravel(), KIND.ravel())] for i in range(16)]

def code(out, name, attr, moving, look, tables):
    """The code: for each square, the bits of its points make the index of its table. Four banks, about the same time for all"""
    line = lambda n, v: f'{n}: .byte ' + ', '.join(str(int(x)) for x in v) + '\n'; size = lambda p: sum(6 + (q // WIDE & 1) for q in look[p][0]) + 11 + len(tables[p])
    banks, full = [[]], 0
    for i, p in enumerate(moving):
        if full + size(p) > 8190: banks.append([]); full = 0
        banks[-1].append((i, p)); full += size(p)
    print('banks', [sum(size(p) for _, p in b) for b in banks]); assert len(banks) <= 4 and full + 1920 < 8190
    s = '; made by tools/forest.py\n'
    for n, b in enumerate(banks):
        s += f'.segment "FORLOOK{n}"\n'
        for i, p in b:
            for q in look[p][0]: s += f' lda RING+{q // WIDE // 2 * 512 + q % WIDE},x\n asl\n' + ' asl\n' * (q // WIDE & 1) + ' rol key\n'
            s += f' lda key\n and #{len(tables[p]) - 1}\n tay\n lda t{p},y\n sta BUF+{i}\n'
        s += ' rts\n' + ''.join(line(f't{p}', tables[p]) for _, p in b)
    open(out + '.s', 'w').write(s)
    # the ExRAM: rows up to 27 while the picture is drawn, each after the beam has left it; the last two in the vblank
    row = moving // 32; high = int((row < 28).sum()); first = int(max(np.ceil(8 * (r + 1) - (row < r).sum() * 8 / 113.67) for r in np.unique(row[:high]))) + 2
    assert first + high * 8 * 1.05 / 113.67 < 238, 'the picture ends before the writes'
    s = f'; made by tools/forest.py\nLOOKS = {len(banks)}\nFIRST_LINE = {first}\nSTEP = {round(HZ / FPS / 3 * 65536)}\nLAST_STEP = {STEPS - 15}\n' + ''.join(line('fades' if not i else f'fade{i}', q) for i, q in enumerate(fades()))
    for n, r in (('HIGH_ROWS', range(high)), ('LOW_ROWS', range(high, len(moving)))):
        s += f'.macro {n}\n' + ''.join(f' lda BUF+{i}\n sta $5C00+{moving[i]}\n' for i in r) + '.endmacro\n'
    open(out + '.inc', 'w').write(s); open(out + '.scr', 'wb').write(bytes(name.tolist()) + bytes(attr.tolist()))

def render(chr_, name, attr, pal=PAL):
    a = attr & 63; t = NES[pal[attr >> 6][np.arange(960)[:, None], chr_[a - BANK, name].reshape(960, 64)]]
    return t.reshape(30, 32, 8, 8, 3).swapaxes(1, 2).reshape(240, 256, 3)

if __name__ == '__main__':
    f, chr_, name, attr, moving, look, tables = main(*sys.argv[1:3]); code(sys.argv[2], name, attr, moving, look, tables); open(sys.argv[2] + '.chr', 'wb').write(bits(chr_).tobytes())
    t = np.packbits(np.concatenate([f.text > 0, np.zeros((1, 640), bool)]), 0); open(sys.argv[2] + '.txt', 'wb').write(t.T.tobytes())
    png(sys.argv[2] + '.png', render(chr_, name, attr))
