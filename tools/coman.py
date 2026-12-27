# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Part 13: the field of sines, seen from a low flight.
Usage: coman.py scenes COMAN_Data.cpp Common.cpp output_prefix

The ground is f1(u) + f2(v), two waves in directions that turn. The NES follows 33 rays, one for each edge of a column of 8x8 squares, as the
original follows its 160: the nearest points come first, and a point is seen if it is higher on the screen than those before it. What a ray shows
inside a square, 8 lines, becomes one of 64 states: a slope of light, the crest of a hill, the sky. The states of the two edges of a square choose its
tile in a table. The states and the tiles are made here: for each pair the mean of what the original shows there, in the whole flight.
.chr  4 banks; .key  the table, 8K; .inc  constants and tables; .npz  for the test"""
import re, subprocess, sys
import numpy as np
import end
from alku import bits
from forest import array, blend
from img2nes import resize
from water import LEVEL

FPS, HZ = 60.0988, 70
HOLD, FIRST = 5, 10                                          # frames for each picture, and when the first one comes
RISE, LEAVE, END = 160, round(227 * 6 * 2.5 / 130 * FPS), round(249 * 6 * 2.5 / 130 * FPS)   # lines to rise; frames when it goes down (order 60 row 35) and when it ends (row 57)
COUNT = (END - FIRST) // HOLD
DEPTHS = [31 + 4 * i for i in range(9)] + [71 + 8 * i for i in range(16)]; NEAR = 9    # the original has 128 steps, to 190
COLUMNS, ROWS, TOP, LINE = 33, 15, 13, 80                      # first row of squares on the screen; first line of the original in it
STATES, TILES, BANK = 64, 1024, 44                           # bank of the tiles in the page 2
PAL = [(0x0F, 0x04, 0x03, 0x01), (0x0F, 0x0C, 0x01, 0x1C), (0x0F, 0x01, 0x1C, 0x11), (0x0F, 0x11, 0x1C, 0x2C)]
CALM = 1.3                                                   # price of the noise, more than in end.py: few black points among the blue ones
SKY, SKIES, INNERS = 0, 6, 4                                   # levels of light for a crest against the sky, and for one against a hill

def cut(a, b): return int(a / b)                             # as the division in C
class Field:
    def __init__(self, data, common):
        src = open(data).read(); w = [array(src, f'w{k}dta').view('<i2').astype(int).reshape(256, 128).mean(1).round().astype(int) for k in '12']
        self.f = [a - a.min() for a in w]; self.low = -sum(int(a.min()) for a in w)
        self.sin = np.array([int(x) for x in re.findall(r'-?\d+', re.search(r'sin1024\[[^\]]*\]\s*=\s*\{([^}]*)\}', open(common).read())[1])])
        wave = lambda j: int(16 * np.sin(j * np.pi * 6 / 192)); fall = lambda j: min(j, 64) + max(0, j - 64) / 2; k = [25.6 / j for j in DEPTHS]
        self.scale = np.array([round(c * 256) for c in k]); self.base = np.array([round(79 - LINE + (240 + self.low - wave(j) - fall(j)) * c) for j, c in zip(DEPTHS, k)])
        self.light = np.array([(wave(j) - self.low - 100 - j // 8) & 255 for j in DEPTHS]); assert self.base.max() < 256 and self.scale.max() < 256
        self.way = self.walk(int(END * HZ / FPS) + 20)
    def walk(self, n):
        """As the original, for each of its frames: angle and place"""
        turn = rot = x = y = 0; out = []
        for _ in range(n):
            turn += 4; rot += cut(int(self.sin[turn & 1023]), 15); r = rot >> 3; out.append((r, x & 65535, y & 65535))
            x += cut(160 * int(self.sin[r & 1023]), 256) * 4; y += cut(160 * int(self.sin[r + 433 & 1023]), 256) * 4
        return out
    def slopes(self, r):
        """For an angle: 8 steps of the first ray, u and v, and what 2 columns add, in 256ths"""
        s, c, s2, c2 = [int(self.sin[r + k & 1023]) for k in (0, 256, 177, 433)]; return (10 * s - 5 * c) >> 1, 80 * c, (10 * c2 + 5 * s2) >> 1, -80 * s2
    def heights(self, places):
        """places (n, 3) -> height for each picture, column and depth, with the sums of the NES"""
        a = np.array([self.slopes(p[0]) for p in places]); h = np.zeros((len(places), COLUMNS, len(DEPTHS)), int)
        for c in range(0, COLUMNS, 2):
            total = 0
            for k in range(2):
                step = (a[:, 2 * k] * 256 + c // 2 * a[:, 2 * k + 1]) >> 8; at = np.array([p[1 + k] for p in places]) + 4 * step
                for n in range(len(DEPTHS)):
                    if n: at = at + (step >> 1 if n < NEAR else step)
                    h[:, c, n] += self.f[k][(at & 65535) >> 8]
        h[:, 1::2] = h[:, :-1:2] + h[:, 2::2] >> 1; return h
    def cells(self, places, tables):
        """The state of each square of each ray (n, ROWS, COLUMNS), with the functions or tables smooth(low, high), inner(place, low, high), sky(place, light)"""
        smooth, inner, skies = tables; h = self.heights(places); n = len(places); I, C = np.indices((n, COLUMNS))
        top, seen, light, was, k, edge = np.full((n, COLUMNS), 120), np.zeros((n, COLUMNS), bool), np.zeros((n, COLUMNS), int), np.zeros((n, COLUMNS), int), np.full((n, COLUMNS), ROWS - 1), np.full((n, COLUMNS), -1)
        out = np.full((n, ROWS, COLUMNS), -1)
        for d in range(len(DEPTHS)):
            y = self.base[d] - (h[:, :, d] * self.scale[d] >> 8); s = h[:, :, d] + self.light[d] & 255; assert y.min() > 0
            vis = y < top; first = vis & (top == 120); was[first] = s[first]; e = vis & ~seen & ~first & (top & 7 > 0)
            edge[e] = inner(top[e] & 7, light[e], s[e]); top = np.where(vis, y, top); light = np.where(vis, s, light); seen = vis
            while (m := vis & (top <= 8 * k)).any():
                v = np.where(edge[m] >= 0, edge[m], smooth(was[m], s[m])); out[I[m], k[m], C[m]] = v; was[m] = s[m]; edge[m] = -1; k[m] -= 1
        m = top - 8 * k < 8; out[I[m], k[m], C[m]] = skies((top - 8 * k)[m], light[m]); return np.where(out < 0, SKY, out)

q = lambda s, k: np.clip((s - 78) * k // 146, 0, k - 1)       # light, 78 to 224, to k levels
LEVELS = 13
RAW = (lambda a, b: 1 + q(a, LEVELS) * 16 + q(b, LEVELS), lambda p, a, b: 300 + (p >> 1) * 16 + q(a, INNERS) * 4 + q(b, INNERS), lambda p, a: 400 + p * 8 + q(a, SKIES))

def original(scenes, frames):
    """The lines of the ground of some frames of the original, 256 points wide. It begins 17 frames after the start of the program"""
    raw = subprocess.run([scenes, 'coman'], stdout=subprocess.PIPE).stdout; out = []
    for i in frames:
        b = np.frombuffer(raw, np.uint8, 65024, 65024 * (i + 17)); out.append(resize(b[:1024].reshape(256, 4)[:, 2::-1][b[1024:].reshape(200, 320)[LINE:]].astype(float), 256, ROWS * 8))
    return np.array(out, np.float32)

def ward(m, w, k):
    """Joins the vectors m of weight w, the most alike first, until k groups are left -> the group of each"""
    n = len(m); m, w = m.copy(), w.astype(float); g = np.arange(n); s = (m ** 2).sum(1); d = np.maximum(s[:, None] + s - 2 * m @ m.T, 0) * (w[:, None] * w / (w[:, None] + w)); np.fill_diagonal(d, np.inf)
    for _ in range(n - k):
        i, j = divmod(int(d.argmin()), n); m[i] = (m[i] * w[i] + m[j] * w[j]) / (w[i] + w[j]); w[i] += w[j]; w[j] = 0; g[g == j] = i; d[j] = d[:, j] = np.inf
        r = ((m - m[i]) ** 2).sum(1) * (w * w[i] / np.maximum(w + w[i], 1e-9)); r[w == 0] = np.inf; r[i] = np.inf; d[i] = d[:, i] = r
    return np.unique(g, return_inverse=True)[1]

def mean(i, v, n=None):
    c = np.bincount(i, minlength=n or 0); return np.stack([np.bincount(i, v[:, k], n or 0) for k in range(v.shape[1])], 1) / np.maximum(c, 1)[:, None], c

def main(scenes, data, common, out):
    f = Field(data, common); frames = list(range(175, int(LEAVE * HZ / FPS) - 5, 4)); x = end.eye(original(scenes, frames)).astype(np.float32); n = len(x)
    raw = f.cells([f.way[i] for i in frames], RAW)
    # 64 states: joins the raw ones that show the same 8 lines
    at = np.clip(np.arange(COLUMNS) * 8, 1, 255); seen = (x[:, :, at - 1] + x[:, :, np.minimum(at, 254)]).reshape(n, ROWS, 8, COLUMNS, 3).transpose(0, 1, 3, 2, 4).reshape(-1, 24) / 2
    kinds, i = np.unique(raw, return_inverse=True); i = i.reshape(raw.shape); m, c = mean(i.ravel(), seen); assert kinds[0] == SKY
    group = np.r_[0, 1 + ward(m[1:], c[1:], STATES - 1)]; state = group[i]; look = mean(state.ravel(), seen, STATES)[0]
    # the mean square for each pair of states; for a pair never seen, from the two edges
    key = (state[:, :, :-1] * STATES + state[:, :, 1:]).ravel(); t = x.reshape(n, ROWS, 8, 32, 8, 3).transpose(0, 1, 3, 2, 4, 5).reshape(-1, 192); m, c = mean(key, t, STATES ** 2)
    w = (np.arange(8) + .5)[None, None, :, None] / 8; a = look.reshape(STATES, 1, 8, 1, 3); b = look.reshape(1, STATES, 8, 1, 3); guess = (a * (1 - w) + b * w).reshape(-1, 192); m = np.where(c[:, None] > 0, m, guess)
    print(f'{len(kinds)} kinds, {(c > 0).sum()} pairs; error', ((t - m[key]) ** 2).sum() / ((t - t.mean(0)) ** 2).sum())
    r = [blend(m.reshape(-1, 3), p, CALM) for p in PAL]; e = np.array([a.reshape(-1, 64).sum(1) for a, b in r]); lab = e.argmin(0); share = np.array([b for a, b in r]).reshape(4, -1, 64, 4)[lab, np.arange(STATES ** 2)]
    steps = np.cumsum(share, 2)[:, :, :3]; g = ward(steps.reshape(-1, 4, 2, 4, 2, 3).mean((2, 4)).reshape(-1, 48), (c + .02) ** .6, TILES); s, _ = mean(g, steps.reshape(-1, 192))
    tiles = (s.reshape(-1, 64, 3) <= LEVEL[None, :, None]).sum(2).reshape(-1, 8, 8).astype(np.uint8); name, attr = g & 255, lab << 6 | BANK + (g >> 8); name[SKY], attr[SKY] = 0, 63
    # a table for each step: from light to states
    place = {int(k): int(v) for k, v in zip(kinds, group)}; near = lambda k, c: place[min((o for o in place if c(o)), key=lambda o: abs(o - k))]
    grid = [(k, divmod(k - 1, 16)) for k in place if 0 < k < 300]
    smooth = [[place[min(grid, key=lambda o: (o[1][0] - a) ** 2 + (o[1][1] - b) ** 2)[0]] for b in range(16)] for a in range(LEVELS)]
    dist = lambda o, k: 8 * abs((o - 300 >> 4) - (k >> 4)) + abs((o - 300 >> 2 & 3) - (k >> 2 & 3)) + abs((o - 300 & 3) - (k & 3))
    inner = [place[min((o for o in place if 300 <= o < 400), key=lambda o: dist(o, k))] for k in range(64)]
    skies = [near(400 + k, lambda o: o >= 400) if k < 8 else place[min((o for o in place if o >= 400), key=lambda o: 4 * abs((o - 400 >> 3) - (k >> 3)) + abs((o - 400 & 7) - (k & 7)))] for k in range(64)]
    np.savez_compressed(out + '.npz', chr=tiles, name=name, attr=attr, smooth=smooth, inner=inner, skies=skies); return f, tiles, name, attr, np.array(smooth), inner, skies

def shown(n): return round((FIRST + HOLD * n + HOLD / 2 - .5) * HZ / FPS)          # frame of the original of each picture

if __name__ == '__main__':
    out = sys.argv[4]; f, tiles, name, attr, smooth, inner, skies = main(*sys.argv[1:]); open(out + '.chr', 'wb').write(bits(tiles).tobytes())
    # state l on the left, r on the right: page l >> 1, byte (l & 1) << 7 | r for the name, 64 more for the attribute
    a = np.stack([name.reshape(STATES, STATES), attr.reshape(STATES, STATES)], 1); open(out + '.key', 'wb').write(a.astype(np.uint8).tobytes())
    line = lambda n, v: f'{n}: .byte ' + ', '.join(str(int(x)) for x in v) + '\n'; s = np.arange(256); way = [f.way[shown(n)] for n in range(COUNT)]; r = [w[0] for w in way]; assert min(r) >= 0 and max(r) < 256
    text = f'; made by tools/coman.py\nHOLD = {HOLD}\nFIRST = {FIRST}\nCOUNT = {COUNT}\nLEAVE = {LEAVE}\nEND = {END}\nRISE = {RISE}\nSPEED = {round((HZ / FPS - 1) * 256)}\nDEPTHS = {len(DEPTHS)}\nNEAR = {NEAR}\nSKY = {SKY}\nTOP = {TOP}\nROWS = {ROWS}\n'
    text += 'colours: .byte ' + ', '.join(str(c) for p in PAL for c in p) + '\n' + line('BASE', f.base[::-1]) + line('SCALE', f.scale[::-1]) + line('LIGHT', f.light[::-1]) + line('INNER', inner) + line('SKIES', skies)
    text += line('PAGE', 128 + np.arange(64) // 2) + line('HALF', np.arange(64) % 2 * 128) + '.align 256\n' + line('F1', f.f[0]) + line('F2', f.f[1]) + line('LOW', q(s, LEVELS) * 16) + line('HIGH', q(s, LEVELS)) + line('IN_LOW', q(s, INNERS) * 4) + line('IN_HIGH', q(s, INNERS)) + line('SKY_LIGHT', q(s, SKIES))
    text += line('SMOOTH', smooth.ravel()) + line('angles', r)
    for k in range(4): text += line(f'way{k}', [p[1 + k // 2] >> 8 * (k % 2) & 255 for p in way])
    v = np.array([f.slopes(i) for i in range(max(r) + 1)]) & 65535
    for k, w in enumerate(('ua', 'ub', 'va', 'vb')): text += line(f'{w}_lo', v[:, k] & 255) + line(f'{w}_hi', v[:, k] >> 8)
    open(out + '.inc', 'w').write(text)
