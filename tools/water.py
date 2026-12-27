# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Part 12: the mirror balls on the water, and the sword that runs in front of them.
Usage: water.py Water_Data.cpp output_prefix

The original has a list of places on the screen for each point of a window of the sword, 158x34, which moves one column at a time. Here the sword is
drawn at each step too, in quarters of a square (4x4 points). A texture has 64 rows, each of them the strip of the sword seen more or less from far;
each quarter always looks at the same place of the window, in one row of the texture, and finds a shade there, 0 = empty. One more look, for the whole square, finds its
palette. The four shades choose one of 35 x 49 tiles. Rows, places, shades and palettes are learned here from the real pictures, so that the error on the screen is the least.
.chr  9 banks: 7 for the sword, 2 for the sea; .dat  the texture, one column after the other; .geo  the screen without the sword and where each square looks;
.inc  constants, palettes and tables; .out  code that writes the squares to the video memory; .npz  for the test"""
import sys
from itertools import combinations
import numpy as np
import end
from alku import bits
from forest import array
from img2nes import BAYER, NES, W, png, resize

FPS, HZ = 60.0988, 70
WIDE, HIGH, STEPS = 158, 34, 515                             # points of the sword that the original reflects, and steps of one column, each 3 frames of the original. After the last the sword is gone
ROWS, TOP = 25, 3                                            # of squares, and the first one on the screen
BANK, BANKS, PAIRS = 35, 9, 35                               # CHR banks in the page 2, and pairs of shades for the lower half of a tile: 5 in a bank, with all the 49 of the upper half
SEA = [0x0F, 0x01, 0x22, 0x32]                               # sea, balls and lights
SHADES = (0, 1), (1, 1), (1, 2), (2, 2), (2, 3), (3, 3)      # the two colours of a palette in a checker, for the shades 1-6
COOL, BROWN = 205, 228                                       # steps: the hot fire is gone and the green stones come; the red of the fire is gone, the coil is brown
PALS = [([0x0F, 0x06, 0x17, 0x10], [0x0F, 0x00, 0x10, 0x30], [0x0F, 0x17, 0x27, 0x38])]                      # fire and coil, blade, hot fire
PALS += [(*PALS[0][:2], [0x0F, 0x0B, 0x1A, 0x3B])]; PALS += [([0x0F, 0x07, 0x17, 0x10], *PALS[1][1:])]       # or stones, from each of the two steps on
LOOKS, NEAR = 64, 30                                         # rows of the texture; the first column of the window that is ever looked at, so that a row needs 128 columns
BOXES = [(1, 1), (1, 2), (2, 3), (3, 4), (4, 6), (6, 10), (12, 20), (24, 36)]     # points of the sword in one of the texture, for the first try
ROOM = 11200                                                 # bytes for the texture: the rest of two PRG banks is for .geo
PRICE = .12                                                  # of the noise of the checkers
GAMMA = 1.5                                                  # how the eye mixes the points (this and the next lines are for tools/jelly.py and tools/coman.py)
WEIGHT = W * [1, 1, 1.3]

class Water:
    def __init__(self, path):
        src = open(path).read(); sword = array(src, 'water_miekka'); self.back = array(src, 'water_tausta')[778:778 + 64000].reshape(200, 320).astype(int)
        self.pal = sword[10:778].reshape(256, 3).astype(int); self.font = sword[778:778 + 400 * HIGH].reshape(HIGH, 400)[:, :391].astype(int); self.map = np.full(64000, -1)
        for k in '123':
            p = array(src, 'water_wat' + k); p, i = p[:len(p) & ~1].view('<u2').tolist(), 0
            for q in range(WIDE * HIGH): n = p[i]; self.map[p[i + 1:i + 1 + n]] = q; i += 1 + n
        self.map = self.map.reshape(200, 320); self.rgb = self.pal * 255 // 63
        self.strip = np.pad(self.font, ((0, 0), (WIDE, STEPS + 20)))   # at the step s the column c of the window is s + c - 1 of this
    def picture(self, step):
        """Colours of the original, 320x200, after `step` columns. There the newest column is one row too low, for one step: not here"""
        w = self.strip[self.map.clip(0) // WIDE, self.map.clip(0) % WIDE + max(step, 1) - 1] * (self.map >= 0); return np.where(w, w, self.back)

eye = lambda v: 255 * (np.maximum(v, 0) / 255) ** GAMMA * WEIGHT
small = lambda f: eye(f).reshape(*f.shape[:-2], 4, 2, 4, 2, 3).mean((-4, -2)).reshape(*f.shape[:-2], 48)              # 2x2 points together
LEVEL = np.tile(BAYER, (2, 2)).ravel() + .5

def prices(t, pal):
    """Error of each square with each palette (4 numbers in end.USED), if every 2x2 points have the best mix of three of its colours"""
    x = end.seen(end.eye(t).reshape(-1, 4, 2, 4, 2, 3).mean((2, 4))).reshape(-1, 3).astype(np.float32)
    return np.array([np.min([end.nearest(x, *end.mixes(*c, 8)[1:])[0] for c in combinations(p, 3)], 0).reshape(len(t), 16).sum(1) for p in pal])
numbers = lambda pal: (np.array(pal)[..., None] == end.USED).argmax(-1)

def sea(back):
    """Points 0-3 of each square of the screen without the sword. The original has shades of one blue only: they go on one scale, black - blue - lilac - white"""
    light = lambda v: (v / 255) ** 2.2 @ [.1, .2, .7]
    x = 1.5 * light(resize(back, 256, ROWS * 8)); at = light(NES[SEA]); k = (np.searchsorted(at, x, 'right') - 1).clip(0, 2)
    return end.cut((k + ((x - at[k]) / np.diff(at)[k] > np.tile((end.bayer(4) + .5) / 16, (ROWS * 2, 64))))[..., None]).astype(np.uint8)[..., 0]

def tile(shades):
    """Points of the tile with these shades in its quarters. A quarter that is alone against its two neighbours loses the corner between them"""
    v = np.array(shades); t = np.repeat(np.repeat(v.reshape(2, 2), 4, 0), 4, 1); y, x = np.indices((8, 8)); q = y // 4 * 2 + x // 4
    corner = np.minimum(y, 7 - y) + np.minimum(x, 7 - x) >= 5; t = np.where(corner & (v[q ^ 1] == v[q ^ 2]) & (v[q ^ 1] != v[q]), v[q ^ 1], t)
    return np.array([(0, 0), *SHADES])[t, (y + x + 1) & 1].astype(np.uint8)

class Learn:
    """The texture (`shade`, `slot`: rows x columns), and the row and the column of the window for each quarter (`row`, `col`) and for the palette of each square (`prow`, `pcol`)"""
    def __init__(self, w):
        T = np.arange(STEPS); self.T = T; N = w.strip.shape[1]; q = w.map.reshape(ROWS * 2, 4, 64, 5).swapaxes(1, 2).reshape(ROWS * 2, 64, 20)
        lin = end.eye(w.rgb); on = (w.strip > 0) * 1.; colour = lin[w.strip] * on[..., None]; back = end.eye(w.rgb[w.back]).reshape(ROWS * 2, 4, 64, 5, 3).mean((1, 3))
        self.at = np.argwhere((q >= 0).sum(2) > 6); self.ids, self.sq = np.unique(self.at[:, 0] // 2 * 32 + self.at[:, 1] // 2, return_inverse=True); n = len(self.at)
        points = [(lambda p: (p // WIDE, p % WIDE))(p[p >= 0]) for p in q[tuple(self.at.T)]]
        a = np.array([on[r[:, None], c[:, None] + (T - 1).clip(0)].sum(0) / 20 for r, c in points], np.float32); light = np.array([colour[r[:, None], c[:, None] + (T - 1).clip(0)].sum(0) / 20 for r, c in points])
        self.r = np.array([r.mean() for r, c in points]); self.c = np.array([c.mean() for r, c in points]); self.high = np.array([np.ptp(r) + 1 for r, c in points]); self.wide = np.array([np.ptp(c) + 1 for r, c in points])
        # what each quarter should be at each step, and the error of the 3 palettes x 7 shades. Empty quarters stay empty
        seen = end.seen(light + (1 - a)[..., None] * back[tuple(self.at.T)][:, None] * .6); self.e = np.empty((n, STEPS, 3, 7), np.float32); time = (T >= COOL) * 1 + (T >= BROWN)
        self.look = np.zeros((3, 3, 7, 3)); noise = np.zeros((3, 3, 7))
        for t in range(3):
            for k in range(3):
                i = numbers(PALS[t][k]); s = np.array(SHADES); self.look[t, k, 1:] = end.seen(end.EYE[i[s]].mean(1)); noise[t, k, 1:] = ((end.SEEN[i[s[:, 0]]] - end.SEEN[i[s[:, 1]]]) ** 2).sum(1) / 4
            m = time == t; self.e[:, m] = ((seen[:, m][:, :, None, None] - self.look[t]) ** 2).sum(-1) + PRICE * noise[t]
        few, none = a < .2, a == 0; self.e[few] += .06; self.e[none] += .3; self.e[..., 0][few] = 0; self.e[..., 0][a > .6] += .02; self.n, self.N = n, N
        self.start(on, colour, a, light)
    def start(self, on, colour, a, light):
        """First try: means of the strip in boxes. The 64 rows of points that together are the nearest to the real quarters"""
        N, T, best, col, shade, slot = self.N, self.T, [], [], [], []; full = np.where((a > .4)[..., None], end.seen(light / np.maximum(a, 1e-9)[..., None]), 0).astype(np.float32)
        def mean(v, h, w): p = np.pad(v, ((h // 2 + 1, h - h // 2), (w // 2 + 1, w - w // 2)) + ((0, 0),) * (v.ndim - 2)).cumsum(0).cumsum(1); return ((p[h:, w:] - p[:-h, w:] - p[h:, :-w] + p[:-h, :-w])[:HIGH, :N]) / (h * w)
        when = np.arange(N) - WIDE; looks = np.concatenate([self.look[0], self.look[1][2:], self.look[2][:1]])          # K early, blade, hot, stones, coil
        for h, w in BOXES:
            al = mean(on, h, w); x = end.seen(mean(colour, h, w) / np.maximum(al, 1e-9)[..., None]); d = ((x[:, :, None, None] - looks[None, None, :, 1:]) ** 2).sum(-1); late = (when >= 125)[None, :, None]
            d = np.stack([np.where(late, d[:, :, 4], d[:, :, 0] + np.where(np.arange(6) > 3, 9, 0)), d[:, :, 1], np.where((when < 106)[None, :, None], d[:, :, 2], np.where((when >= 206)[None, :, None], d[:, :, 3], 9))], 2)
            is_ = al > .4; b = d.min(-1) * is_[..., None]; k = sum(np.pad(b, ((0, y), (0, z), (0, 0)))[y:, z:] for y in (0, h) for z in (0, w)).argmin(2)
            s = np.where(is_, np.take_along_axis(d, k[..., None, None], 2)[:, :, 0].argmin(-1) + 1, 0); shade.append(s); slot.append(k)
            what = np.where(is_[..., None], np.where(late, np.concatenate([self.look[2], self.look[1][2:]])[np.where(k == 2, 3, k), s], np.concatenate([self.look[0]])[k, s]), 0).astype(np.float32)
            e = np.full((self.n, HIGH), 1e3, np.float32); c = np.full((self.n, HIGH), NEAR)
            for i in range(self.n):
                if not .3 * self.wide[i] <= w <= 2.2 * self.wide[i] + 1: continue
                for y in range(max(0, round(self.r[i] - 2 - h / 3)), min(HIGH, round(self.r[i] + 3 + h / 3))):
                    for x in range(max(NEAR, round(self.c[i]) - max(2, w // 3)), min(WIDE, round(self.c[i]) + max(2, w // 3) + 1)):
                        if (v := ((what[y, x + (T - 1).clip(0)] - full[i]) ** 2).sum()) < e[i, y]: e[i, y] = v; c[i, y] = x
            best.append(e); col.append(c)
        best, col = np.concatenate(best, 1), np.concatenate(col, 1); pick, now = [], np.full(self.n, 1e3, np.float32)
        while len(pick) < LOOKS:
            pick.append(int(np.minimum(best, now[:, None]).sum(0).argmin()))
            for k in range(len(pick) - 1): rest = best[:, pick[:k] + pick[k + 1:]].min(1); pick[k] = int(np.minimum(best, rest[:, None]).sum(0).argmin())
            now = best[:, pick].min(1)
        pick = np.array(sorted(pick)); self.shade, self.slot = np.concatenate(shade)[pick], np.concatenate(slot)[pick]; self.height = pick % HIGH
        self.row = best[:, pick].argmin(1); self.col = col[np.arange(self.n), pick[self.row]]; first = np.unique(self.sq, return_index=True)[1]; self.prow, self.pcol = self.row[first].copy(), self.col[first].copy()
    def shades(self): return self.shade[self.row[:, None], self.col[:, None] + (self.T - 1).clip(0)]
    def slots(self): return self.slot[self.prow[:, None], self.pcol[:, None] + (self.T - 1).clip(0)]
    def errors(self):
        """Of each square at each step, for each palette"""
        e = self.e[np.arange(self.n)[:, None], self.T[None], :, self.shades()]; out = np.zeros((len(self.ids), STEPS, 3)); np.add.at(out, self.sq, e); return out
    def total(self): return float(np.take_along_axis(self.errors(), self.slots()[..., None], 2).sum())
    def gather(self, row, col, e):
        out = np.zeros((LOOKS * self.N, e.shape[-1])); np.add.at(out, (row[:, None] * self.N + col[:, None] + (self.T - 1).clip(0)).ravel(), e.reshape(-1, e.shape[-1])); return out.reshape(LOOKS, self.N, -1)
    def ask(self, k):
        """Error of each value for each place of the texture: 0 = shades, 1 = palettes"""
        return self.gather(self.row, self.col, self.e[np.arange(self.n)[:, None], self.T[None], self.slots()[self.sq]]) if k == 0 else self.gather(self.prow, self.pcol, self.errors())
    def better_shades(self): g = self.ask(0); g[..., 0] -= 1e-6; self.shade = g.argmin(2)
    def better_slots(self): self.slot = self.ask(1).argmin(2)
    def better_places(self):
        T = (self.T - 1).clip(0); slot = self.slots()[self.sq]
        def move(e, table, r, c, high, wide, row, col):
            """The best row and column near r, c: e = steps x values"""
            rows = np.nonzero(abs(self.height - r) <= high)[0]; rows = rows if len(rows) else np.arange(LOOKS); cols = np.arange(max(NEAR, round(c) - wide), max(NEAR + 1, min(WIDE, round(c) + wide + 1)))
            v = e[self.T, table[rows[:, None, None], cols[:, None] + T]].sum(2); a, b = divmod(int(v.argmin()), len(cols)); return (rows[a], cols[b]) if v[a, b] < e[self.T, table[row, col + T]].sum() - 1e-6 else (row, col)
        for i in range(self.n): self.row[i], self.col[i] = move(self.e[i, self.T, slot[i]], self.shade, self.r[i], self.c[i], max(3, self.high[i]), max(2, int(self.wide[i] // 4)), self.row[i], self.col[i])
        o = self.errors()
        for p in range(len(self.ids)): m = self.sq == p; self.prow[p], self.pcol[p] = move(o[p], self.slot, self.r[m].mean(), self.c[m].mean(), max(4, self.high[m].max() + 2), max(3, int(self.wide[m].max())), self.prow[p], self.pcol[p])
    def run(self):
        for _ in range(8): self.better_shades(); self.better_slots(); self.better_shades(); self.better_places()
        self.better_shades(); self.better_slots(); self.better_shades(); a = self.total(); self.sort(); lo, hi = 0., 4.
        for _ in range(12):
            price = (lo + hi) / 2; now = [self.calm(price) for _ in range(2)][-1]; self.shade, self.slot = now % 7, now // 7
            if len(columns(now)) > ROOM: lo = price
            else: hi = price; best = now
        self.shade, self.slot = best % 7, best // 7; print(f'error {a:.0f}, and {self.total():.0f} with {len(columns(best))} bytes of texture'); return self
    def sort(self):
        """Rows that are alike go near, for longer runs"""
        v = self.slot * 7 + self.shade; d = (v[:, None] != v[None]).sum(2); order = [0]
        while len(order) < LOOKS: rest = np.setdiff1d(np.arange(LOOKS), order); order.append(int(rest[d[order[-1], rest].argmin()]))
        place = np.argsort(order); self.shade, self.slot, self.height, self.row, self.prow = self.shade[order], self.slot[order], self.height[order], place[self.row], place[self.prow]
    def calm(self, price):
        """The texture, slot * 7 + shade, with the least error if each run of a value in a column costs `price`"""
        e = (self.ask(1)[..., None] + self.ask(0)[:, :, None]).reshape(LOOKS, self.N, 21); total, back, n = e[0] + 1e-7 * np.arange(21), [], np.arange(self.N)
        for y in range(1, LOOKS): b = total.argmin(1); stay = total <= total[n, b][:, None] + price; back.append(np.where(stay, np.arange(21), b[:, None])); total = np.where(stay, total, total[n, b][:, None] + price) + e[y]
        path = [total.argmin(1)]
        for b in back[::-1]: path.append(b[n, path[-1]])
        return np.array(path[::-1])

def lower(l):
    """The pairs of shades of the lower half that are kept, and which one each of the 49 becomes"""
    n = len(l.ids); corner = l.at[:, 0] % 2 * 2 + l.at[:, 1] % 2; e = np.zeros((n, 4, STEPS, 7), np.float32); s = np.zeros((n, 4, STEPS), int)
    e[l.sq, corner] = l.e[np.arange(l.n)[:, None], l.T[None], l.slots()[l.sq]]; s[l.sq, corner] = l.shades(); on, pair, g = s.any(1), s[:, 2] * 7 + s[:, 3], np.zeros((49, 49))
    for p in np.unique(pair[on]): m = on & (pair == p); g[p] = (e[:, 2][m].sum(0)[:, None] + e[:, 3][m].sum(0)).ravel()
    keep = [0]
    while len(keep) < PAIRS: keep.append(int(np.minimum(g, g[:, keep].min(1)[:, None]).sum(0).argmin()))
    keep = sorted(keep); to = g[:, keep].argmin(1); to[0] = 0; print(f'at most {on.sum(0).max()} squares with something; error {l.total():.0f}, and {g[:, keep].min(1).sum() - np.diag(g).sum():.0f} for the lower pairs'); return keep, to, s

def columns(v):
    """The texture, a column for each step, in two halves of 32 rows: value | (rows - 1) << 5, or $FF = the rest is empty"""
    out = bytearray()
    for c in v[:, WIDE - 2 + np.arange(1, STEPS)].T.reshape(-1, 32).tolist():
        while c and c[-1] == 0: c.pop()
        i = 0
        while i < len(c):
            n = 1
            while n < 7 and i + n < len(c) and c[i + n] == c[i]: n += 1
            out.append(c[i] | n - 1 << 5); i += n
        if len(c) < 32: out.append(0xFF)
    return bytes(out)

def fades(time):
    """6 palettes, from black to full"""
    return end.fade(np.array([SEA, *PALS[time]]).ravel(), 0., 5).tolist()

def main(src, out):
    w = Water(src); l = Learn(w).run(); keep, to, _ = lower(l); clean = sea(w.rgb[w.back]); chr_ = np.zeros((BANKS, 256, 8, 8), np.uint8); free = np.ones((BANKS, 256), bool); free[0, 0] = False
    bank, name = np.arange(PAIRS) // 5, np.arange(PAIRS) % 5 * 49 + (np.arange(PAIRS) >= 5)                         # the tile 0 is only for the square with nothing, that shows the sea
    for k, b in enumerate(keep): i = name[k] + np.arange(49); chr_[bank[k], i] = [tile((*divmod(a, 7), *divmod(b, 7))) for a in range(49)]; free[bank[k], i] = False
    slots = np.argwhere(free)[::-1].tolist(); at = {}
    for q in clean:
        if (q := q.tobytes()) not in at: b, i = at[q] = slots.pop(0); chr_[b, i] = np.frombuffer(q, np.uint8).reshape(8, 8)
    print(len(at), 'tiles for the sea,', len(slots), 'free'); snames, sattr = [np.array([at[q.tobytes()][k] for q in clean]) + (0, BANK)[1 - k] for k in (1, 0)]
    corner = l.at[:, 0] % 2 * 2 + l.at[:, 1] % 2; look = np.full((len(l.ids), 5, 2), -1); look[l.sq, corner, 0] = l.row; look[l.sq, corner, 1] = l.col; look[:, 4, 0] = l.prow; look[:, 4, 1] = l.pcol
    v = l.slot * 7 + l.shade
    np.savez_compressed(out + '.npz', chr=chr_, name=snames, attr=sattr, ids=l.ids, look=look, texture=v.astype(np.uint8), lname=name[to], lbank=bank[to])
    return snames, sattr, l.ids, look, v, name[to], bank[to], chr_

if __name__ == '__main__':
    out = sys.argv[2]; snames, sattr, ids, look, v, lname, lbank, chr_ = main(*sys.argv[1:3])
    line = lambda n, v: f'{n}: .byte ' + ', '.join(str(int(x)) for x in v) + '\n'
    open(out + '.chr', 'wb').write(bits(chr_).tobytes()); open(out + '.dat', 'wb').write(columns(v).ljust(ROOM, b'\xff'))
    geo = np.where(look[..., :1] < 0, [[[0, 0]]], np.stack([look[..., 1] - NEAR, 0x60 + look[..., 0]], -1)).astype(np.uint8)
    open(out + '.geo', 'wb').write(bytes(snames.tolist()) + bytes(sattr.tolist()) + b''.join(geo[p].tobytes() + bytes([sattr[i], snames[i]]) for p, i in enumerate(ids)))
    # code that writes the squares: the names in two halves, the ExRAM from the top down
    s = '; made by tools/water.py\n'; spans = []
    for p, i in enumerate(ids):
        if spans and i // 32 == spans[-1][-1][0] // 32 and i - spans[-1][-1][0] <= 3: spans[-1] += [(g, None) for g in range(spans[-1][-1][0] + 1, i)] + [(i, p)]
        else: spans.append([(i, p)])
    cost = np.cumsum([8 * len(q) + 19 for q in spans]); half = int((cost <= (cost[-1] + 8) / 2).sum()); print(len(ids), 'squares,', len(spans), 'runs of', sum(map(len, spans)), 'names, cycles', cost[half - 1], cost[-1] - cost[half - 1])
    for n, part in enumerate((spans[:half], spans[half:])):
        s += f'names{n}:\n'
        for q in part:
            a = 0x2000 + TOP * 32 + q[0][0]; s += f'    lda hidden\n    ora #${a >> 8:02X}\n    sta $2006\n    lda #${a & 255:02X}\n    sta $2006\n'
            s += ''.join((f'    lda #{snames[i]}\n' if p is None else f'    lda NAMES+{p}\n') + '    sta $2007\n' for i, p in q)
        s += '    rts\n'
    s += 'banks:\n' + ''.join(f'    lda BANKS+{p}\n    sta ${0x5C00 + TOP * 32 + i:04X}\n' for p, i in enumerate(ids)) + '    rts\n'; open(out + '.out', 'w').write(s)
    s = f'; made by tools/water.py\nSTEPS = {STEPS}\nSTEP = {round(HZ / FPS / 3 * 65536)}\nSQUARES = {len(ids)}\nROOM = {ROOM}\nCOOL = {COOL}\nBROWN = {BROWN}\n'
    for t, n in (0, 'fades'), (2, 'fadel'): s += ''.join(line(n if not i else f'{n}{i}', q) for i, q in enumerate(fades(t)))
    k = np.arange(21); s += line('shade7', k % 7 * 7) + line('shade1', k % 7) + line('palette', k // 7 + 1 << 6) + line('lower_bank', lbank + BANK) + line('lower_name', lname)
    open(out + '.inc', 'w').write(s)
