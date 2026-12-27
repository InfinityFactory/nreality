# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Part 11, the 512 balls: paths, tables and tiles. Usage: dots.py output_prefix
The balls of the original stay where they were launched and only bounce, while the floor turns. So here a ball is
a radius, an angle and a parabola: the apex (time and height) of its bounce. All numbers are those of the 6502,
and `Balls` is the same calculation as src/dots.s, for the choice of the tiles and for the test.
A tile has balls in 16 places (3x3 dots each) and shadows in 16 places. The 256 tiles are those that the part needs
most often, and `after` says which one follows when a ball is added to a square.
The light goes with the row: each has one of 3 banks (the floor with more or less grey) and one of 4 palettes (`LOOK`).
Writes .chr (the 3 banks), .nxt and .sha (tile after a ball or a shadow), .dat (tables), .run (launches)"""
import sys
import numpy as np
from collections import Counter
from img2nes import NES

COUNT, FRAMES, RATE = 512, 2450, round(70 / 60.0988 * 65536)       # frames of the demo (of 65536) for one of the NES
LONG = [(560, 900), (1870, 2450)]                                   # here a picture stays for 5 frames instead of 4: more balls to draw
FIRST = 32                                                          # CHR bank, page 2 of 256K
FLOOR, OFFSET = 8105, 24663                                         # height: (y + OFFSET) / 128, the floor is 256
RADII = [*range(33), 34, 36, 38, 40, 42, 45, 48, 50, 52, 55, 57, 62, 67, 72, 75]        # 48, in units of 256
SPOT = [0, 2, 4, 5]                                                 # places of a ball in a square, both ways
OFF = 0                                                             # depth of what is not on the screen
hi = lambda v: v >> 8

def sines():
    """Sine of 256 steps: 0-255 without the sign"""
    return np.minimum(np.round(np.abs(np.sin(np.arange(256) * np.pi / 128)) * 256), 255).astype(int)

def by_depth():
    """Tables by depth d (d * 64 is the divisor of the original): scale of X, scale of Y, line of the top, line of the shadow. In steps of 2 dots"""
    d = np.maximum(np.arange(256), 1); on = (np.arange(256) >= 65) & (np.arange(256) < 220)
    rx = np.where(on, np.round(14746 / d), 0); k = np.where(on, np.round(16384 / d), 0)
    top = np.where(on, np.floor(49 - OFFSET / 2 / d + .5), 128); shadow = np.where(on, np.floor((96 + 8192 / d) / 2), 128)
    return rx.astype(int), np.minimum(k, 255).astype(int), top.astype(int) & 255, shadow.astype(int)

def views():
    """For each radius and angle: place on the line in steps of 2 dots, and depth"""
    s = sines(); a = np.arange(256); r = np.array(RADII)[:, None]; rx = by_depth()[0]
    d = 141 + np.where(a & 128, -1, 1) * hi(r * s + 128)
    c = (a + 64) & 255; far = hi(hi(2 * r * s[c] + 128) * rx[d] + 128)
    x = 64 + np.where(c & 128, -1, 1) * far
    return np.where((x < 0) | (x > 127), 0, x), np.where((x < 0) | (x > 127), OFF, d)

def parabola():
    """Heights under the apex at each time; for each apex the next one and the time to it"""
    u = np.arange(256); u = np.where(u > 143, u - 256, u); fall = np.minimum(np.round(u * u * 1.5 / 128), 255).astype(int)
    h = np.arange(256); t = np.sqrt((256 - h) * 128 / 1.5); up = np.clip(np.round(256 - (256 - h) * (13 / 16) ** 2), 0, 255).astype(int)
    return fall, up, np.minimum(np.round(t + np.sqrt((256 - up) * 128 / 1.5)), 255).astype(int)     # no ball starts above 36

def nearest(r): return np.abs(np.array(RADII) - np.asarray(r)[..., None]).argmin(-1)

def launches():
    """What is launched in the frames 1-2359: radius, angle, height and time of the apex (after the frame)"""
    sin = lambda v: np.round(np.sin(np.asarray(v) * np.pi / 512) * 255).astype(int); out = np.zeros((2360, 4), int); rng = np.random.default_rng(11)
    f = np.arange(500) - 1; drop = np.maximum(22000 - 100 * f, 4000); x, z = sin(f * 11) * 40, sin(f * 17) * 40; y = sin(f * 13 + 256) * 10 - drop
    low = np.maximum(y, -20000); late = np.round(np.sqrt((FLOOR - y) / 1.5) - np.sqrt((FLOOR - low) / 1.5)).astype(int)
    out[:500] = np.stack([nearest(np.hypot(x, z) / 256), np.round(np.arctan2(z, x) * 128 / np.pi), (low + OFFSET) >> 7, late - 1], 1)
    f = np.arange(500, 900); out[f] = np.stack([f * 0 + RADII.index(55), (f - 500) * 15 / 4, f * 0 + 135, f * 0 + 86], 1)
    f = np.arange(900, 1700); a = np.trunc(sin(f) / 8).astype(int); out[f] = np.stack([abs(a), (f - 500) * 66 / 4 + (a < 0) * 128, f * 0 + 137, f * 0 + 99], 1)
    f = np.arange(1700, 2360); x, z = rng.uniform(-64, 64, (2, 660)); far = np.hypot(x, z) > 76; x[far] /= 1.3; z[far] /= 1.3
    out[f] = np.stack([nearest(np.hypot(x, z)), np.arctan2(z, x) * 128 / np.pi, (8000 - rng.integers(0, 16384, 660) + OFFSET) >> 7, f * 0 - 1], 1)
    out[:, 1:] &= 255; return out

def turns():
    """Angle of the view in each frame, of 256"""
    sin = lambda v: int(np.trunc(np.sin((v & 1023) * np.pi / 512) * 255)); rot, rots, rota, out = 0, 0, -64, [0]
    for frame in range(1, FRAMES + 1):
        out.append(rot >> 2 & 255); rots += 2                       # the picture has the angle of the step before
        if frame > 1900: rot += int(rota / 64); rota -= 1
        else: rot = sin(rots)
    return np.array(out)

FREE = 1920                                                         # from here gravity goes: 2, 1, then none
def pull(frame): return 0 if frame >= 1984 else 1 if frame >= 1952 else 2

class Balls:
    """The state of the balls, moved as the 6502 does"""
    def __init__(self):
        self.x, self.d = views(); self.fall, self.up, self.dt = parabola(); self.run = launches(); self.turn = turns(); _, self.k, self.top, self.shade = by_depth()
        self.r = np.zeros(COUNT, int); self.a = np.zeros(COUNT, int); self.h = np.full(COUNT, 41); self.t = np.zeros(COUNT, int)
        self.yl = np.zeros(COUNT, int); self.v = np.zeros(COUNT, int); self.frame = 0; self.free = False
    def step(self, frame):
        """To the picture of `frame`: place in the line, line of the ball and of the shadow, for each ball"""
        old, self.frame = self.frame, frame
        for f in range(old + 1, min(frame, 2359) + 1):
            i = f % COUNT; self.r[i], self.a[i], self.h[i], t = self.run[f]; self.t[i] = (f + t) & 255; self.yl[i] = self.v[i] = 0   # still, or on its parabola
        if frame < FREE:
            y = self.fall[(frame - self.t) & 255] + self.h
            while (b := y > 255).any():
                self.t[b] = (self.t[b] + self.dt[self.h[b]]) & 255; self.h[b] = self.up[self.h[b]]
                y = self.fall[(frame - self.t) & 255] + self.h
        else:
            if not self.free:                                       # from the parabola to height and speed
                self.free = True; u = (frame - self.t) & 255
                y = self.fall[u] + self.h; b = y > 255; y[b] = 255; self.h = y; u = np.where(u > 143, u - 256, u); u[b] = 0; self.v = u * SPEED; self.yl[:] = 0
            self.v += pull(frame) * PULL; y = self.h * 256 + self.yl + self.v
            b = (y >= 65536) & (self.v >= 0); lost = (y < 0) & (self.v < 0)
            v = self.v[b]; self.v[b] = -(v - (v >> 2) + (v >> 4)); y[b] = 65535; y[lost] = 0; self.v[lost] = 0
            self.h, self.yl = y >> 8, y & 255; y = self.h
        a = (self.a - self.turn[frame]) & 255; x, d = self.x[self.r, a], self.d[self.r, a]
        return x, (hi(y * self.k[d]) + self.top[d]) & 255, self.shade[d]
SPEED = round(3 * 2 * 5 * RATE / 65536)                                         # of a picture, in 256ths of a height
PULL = round(2 * (5 * RATE / 65536) ** 2)                                       # gravity 1

def pictures():
    """For each picture the frame of the demo that it shows, and how many of the NES it stays"""
    c, out = 0, []
    while (f := (c * RATE >> 16) + 1) < FRAMES: out.append((f, 5 if any(a <= f < b for a, b in LONG) else 4)); c += out[-1][1]
    return out
def frames(): return [f for f, _ in pictures()]

ROWS = 25
def squares(x, y):
    """Square (row * 32 + column) and place in it; -1 out of the picture"""
    ok = y < ROWS * 4; return np.where(ok, (y >> 2) * 32 + (x >> 2), -1), (y & 3) * 4 + (x & 3)

def stamp(p, small):
    m = np.zeros((8, 8), int); y, x = SPOT[p >> 2], SPOT[p & 3]
    if small: m[y:y + 2, x:x + 4] = 3                               # a shadow: no grey points here
    else: m[y, x + 1] = m[y + 2, x + 1] = m[y + 1, x] = m[y + 1, x + 2] = 1; m[y + 1, x + 1] = 2
    return m
STAMPS = [[stamp(p, s) for p in range(16)] for s in (False, True)]
def add(im, p, small):
    s = STAMPS[small][p]
    if small: return np.where(im, im, s)                            # behind the balls
    return np.where((s == 2) | (s == 1) & (im != 2), s, im)

def drawing(balls, shadows):
    im = np.zeros((8, 8), int)
    for p in balls: im = add(im, p, False)
    for p in shadows: im = add(im, p, True)
    return im

def choose():
    """256 tiles: empty, 63 with shadows only, 192 with balls"""
    b = Balls(); only, mixed = Counter(), Counter()
    for f in frames():
        x, y, s = b.step(f); cb, pb = squares(x, y); cs, ps = squares(x, s); cs[1::2] = -1; cell = {}
        for c, p in zip(cb, pb): c >= 0 and cell.setdefault(c, (set(), set()))[0].add(p)
        for c, p in zip(cs, ps): c >= 0 and cell.setdefault(c, (set(), set()))[1].add(p)
        for q, w in cell.values():
            if q: mixed[tuple(sorted(q)), tuple(sorted(w))] += 1
            else: only[tuple(sorted(w))] += 1
    def best(items, n, start):
        ims = np.array([drawing(*k) for k, _ in items]); w = np.array([v for _, v in items], float); keep = [drawing(*k) for k in start]
        weight = lambda im: np.where((im == 1) | (im == 2), 3, 1)
        cost = lambda im: ((ims != im) * np.maximum(weight(ims), weight(im))).sum((1, 2))
        now = np.min([cost(k) for k in keep], 0); table = np.array([cost(k) for k in ims])
        while len(keep) < n:
            gain = (np.maximum(now - table, 0) * w).sum(1); i = gain.argmax(); keep.append(ims[i]); now = np.minimum(now, table[i])
        return keep, (now * w).sum() / w.sum()
    small, e1 = best([(((), k), v) for k, v in only.most_common(900)], 64, [((), ())] + [((), (p,)) for p in range(16)])
    large, e2 = best(mixed.most_common(2500), 192, [((p,), ()) for p in range(16)])
    print(f'{len(only)} squares with shadows, {len(mixed)} with balls; mean error {e1:.2f} {e2:.2f}, {sum(v for _, v in mixed.most_common(2500)) / sum(mixed.values()):.2f} of the uses'); return np.array(small + large)

def after(tiles):
    """The tile that follows: [place][tile] for a ball, for a shadow (only the first 64 tiles)"""
    w = np.where((tiles == 1) | (tiles == 2), 3, 1)
    def near(im, group): 
        return int(((tiles[group] != im) * np.maximum(w[group], np.where((im == 1) | (im == 2), 3, 1))).sum((1, 2)).argmin()) + group.start
    ball = np.array([[near(add(t, p, False), slice(64, 256)) for t in tiles] for p in range(16)])
    shadow = np.array([[near(add(t, p, True), slice(0, 64)) for t in tiles[:64]] for p in range(16)]); return ball, shadow

def names(ball, shadow, x, y, s):
    """The squares of a picture, in the order of the 6502: from the last ball, the shadow of the even ones before the ball"""
    out = np.zeros(ROWS * 32 + 1, int); cb, pb = squares(x, y); cs, ps = squares(x, s)
    for half in (0, 256):
        for i in range(half + 255, half - 1, -1):
            if not i & 1 and cs[i] >= 0 and out[cs[i]] < 64: out[cs[i]] = shadow[ps[i], out[cs[i]]]
            if cb[i] >= 0: out[cb[i]] = ball[pb[i], out[cb[i]]]
    return out[:-1].reshape(ROWS, 32)

def backs():
    """The floor in the three banks, more grey points from the horizon on: up to 1 in 16, 1 in 8, 1 in 4. In the sky the grey is black"""
    y, x = np.mgrid[:8, :8]; return [v * 3 for v in ((y % 2 == 0) & (y > 0) & ((x + y * 3 // 2) % np.where(y < 6, 8, 4) == 0), (x + 3 * y) % 8 == 0, (x + 2 * y) % 4 == 0)]
def banks(tiles): return np.stack([np.where(tiles == 3, 0, np.where(tiles, tiles, b)) for b in backs()])

LOOK = [(0, 0)] * 6 + [(0, 1)] * 6 + [(0, 2), (1, 2)] + [(2, 2)] * 5 + [(2, 3)] * 6       # bank and palette of each row: the balls high in the sky and low on the floor are the near ones
def colours(near, far): return [0x0F, 0x0C, 0x2B, 0x0F, 0x0F, 0x0C, 0x1B, 0x0F, 0x0F, 0x0C, 0x2B, far, 0x0F, 0x1C, 0x2B, near]     # nothing, border and middle of a ball, floor
COLOURS = colours(0x00, 0x00)
DAWN = [(96, colours(0x00, 0x0F)), (102, COLOURS)]             # frames after the start of the part; as in the original only the end of the fade is seen, first the near half of the floor
def fades():
    """Frame of the demo and colours: to white, then to black"""
    grey = [0x0F, 0x00, 0x10, 0x30]; out = []
    ball = lambda c: [(0, 0, 0), (8, 40 * c >> 8, 45 * c >> 8), (16, 55 * c >> 8, 60 * c >> 8)]             # the original at the mean depth of these rows
    rgb = np.array([*ball(165), (0, 0, 0), *ball(135), (0, 0, 0), *ball(135), (13, 13, 13), *ball(195), (14, 14, 14)])
    for f in range(2360, 2441, 2):
        a = f - 2360; c = np.minimum(rgb + a * np.array([3, 3, 4]), 63) if a < 40 else np.full((16, 3), max(63 - 2 * (a - 40), 0)); c = c * 255 / 63
        ids = np.array(grey + [0x1C, 0x2C, 0x3C, 0x02, 0x12, 0x22, 0x32] if a < 40 else grey); q = [int(ids[((NES[ids] - v) ** 2).sum(1).argmin()]) for v in c]
        if a < 3: q = list(COLOURS)
        if not out or out[-1][1] != q: out.append((f, q))
    return out

if __name__ == '__main__':
    out = sys.argv[1]; tiles = choose(); ball, shadow = after(tiles); np.savez_compressed(out + '.npz', tiles=tiles, ball=ball, shadow=shadow)
    t = banks(tiles).reshape(-1, 8, 8); bits = lambda b: np.packbits(((t >> b) & 1).astype(np.uint8), axis=2)[..., 0]
    open(out + '.chr', 'wb').write(np.concatenate([bits(0), bits(1)], 1).tobytes())
    f = frames(); fade = list({sum(v < a for v in f): (a, c) for a, c in fades()}.values()); assert len(fade) <= 16       # the pictures where the colours change
    k = by_depth(); run = launches(); fall, up, dt = parabola(); col = lambda a, b, *c: [run[a:b, i] for i in c]; byte = lambda *a: np.concatenate(a).astype(np.uint8).tobytes()
    assert (run[64:500, 3] == 255).all() and (run[1700:, 3] == 255).all() and run[:, 2].min() > 35
    sign = (np.trunc(np.round(np.sin(np.arange(900, 1700) * np.pi / 512) * 255) / 8) < 0) * 128
    s = sines(); open(out + '.dat', 'wb').write(byte(*k, s, s[:64], *col(1, 501, 0, 1, 2), run[1:65, 3], run[900:1700, 0] + sign, *col(1700, 2360, 0, 1, 2), turns()[frames()], *[q for _, q in DAWN], *[q for _, q in fade]))
    small = np.array([[shadow[y * 4 + x, t] for x in range(4) for t in range(64)] for y in range(4)])
    open(out + '.nxt', 'wb').write(byte(ball.ravel(), small.ravel(), fall, up, dt))
    rows = [63] * 3 + [FIRST + b + 64 * p for b, p in LOOK] + [63] * 4                                # 63 is empty
    open(out + '.inc', 'w').write(f"""; Made by tools/dots.py
PICTURES = {len(f)}
DAWNS = {len(DAWN)}
RATE = {RATE}                                        ; frames of the demo for one of the NES, of 65536
SPEED = {SPEED}
PULL = {PULL}
stay_at: .word {', '.join(str(i) for i in range(1, len(f)) if pictures()[i][1] != pictures()[i - 1][1])}, $FFFF         ; from here 5 frames for each picture, then 4
fade_at: .word {', '.join(str(sum(v < a for v in f)) for a, _ in fade)}, $FFFF
dawn_at: .byte {', '.join(str(a) for a, _ in DAWN)}
look: .byte {', '.join('$%02X' % v for v in rows)}
radius_page: .byte {', '.join('$%02X' % (0x60 + 2 * (i & 15)) for i in range(48))}
""")
