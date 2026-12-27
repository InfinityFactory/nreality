# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Part 04, GLENZ: the floor that falls, the bouncing solid and the big transparent one around it.
Usage: glenz.py scenes_program title.pal output_prefix
Each colour of the original is one colour of a palette, or a chequer of two, or for the darkest a quarter of points
on black: so the faces are flat, and there are few different tiles. The exact
pictures would need 60000 tiles. They are replaced by the TILES most useful ones: the others look like one of
them (k-medoids on slightly blurred light), with any palette.
Rows 1-28 are used. A picture lasts as long as its upload needs: 7 rows of names in each vblank
(4 when the palettes change), plus a frame to unpack it. So small objects move at 20 frames per second, the big one at 12.
.bin, in banks of 8K for $A000. Each picture: frames it takes, first row, rows (0 = nothing), palettes
(0 or 1, $FF = same as before), then what changes in the 960 squares: 1-127 = skip n; $80+n = n times the
same name and attribute; $C0+n = n names, n attributes; 0 = end. $FF instead of the frames: next
bank; 0: end of the part."""
import itertools, subprocess, sys
import numpy as np
from img2nes import BAYER, NES, png
from alku import bits

TILES, BANK, START, FPS = 4096, 0, 59, 60.0988               # START: original frame where the floor starts to fall
GLOW = 1.3                                                   # the blue solid in the red one: only its own faces, a little brighter for the red that is not seen through them
LAST, RED, ALONE = 2475, 1131, 370                           # original frames: all is black; the second solid comes; nothing hides the floor yet, that is still from 200 on
PALETTES = np.array([[[0x0F, 0x00, 0x10, 0x0C], [0x0F, 0x00, 0x1C, 0x0C], [0x0F, 0x00, 0x04, 0x0C], [0x0F, 0x10, 0x1C, 0x0C]],
                     [[0x0F, 0x00, 0x06, 0x0C], [0x0F, 0x05, 0x06, 0x16], [0x0F, 0x00, 0x06, 0x16], [0x0F, 0x16, 0x06, 0x0C]]])
YY, XX = ((np.arange(224) + .5) * 200 / 224).astype(int), ((np.arange(256) + .5) * 1.25).astype(int)
TH = (np.tile(np.round(BAYER * 16 + 7.52), (2, 2)).ravel() // 2 + .5) / 8
SHARES = np.array([w for w in itertools.product(range(5), repeat=4) if sum(w) == 4 and (1 not in w or w[0] == 3)]) / 4
GAMMA = 2.2                                                  # the eye mixes light
GRAIN = np.array([.2, .1, .1])                               # price of a mix of colours that are far from each other: in light, in hue
SEAM = 6                                                     # price of a palette that shows a colour not as its best palette does: seams in the faces
SWITCH = .002                                                # and of any other texture than that one
SHARP = .8                                                   # weight of the points as they are, against the blurred ones, when tiles are compared
FIRST = 4                                                    # weight of the tiles of the solid alone: it is small and looked at
KEEP = 0, .08                                                # how much worse a square can be, to stay as it was or like the one on its left: fewer bytes

def eye(a): return (np.asarray(a) / 255.) ** GAMMA
def seen(light):
    """Light -> what is seen: grey, and two differences of colour"""
    v = np.maximum(light, 0) ** (1 / GAMMA); y = v @ np.array([.3, .59, .11], v.dtype); return np.stack([y, (v[..., 0] - y) * 1.44, (v[..., 2] - y) * 1.2], -1)
known = {}                                                   # colours already seen
def quantize(c, group):
    """A colour of the original -> error and 64 pixels for each palette: the mix that looks most like it, from dark to bright by the threshold"""
    if (group, c) in known: return known[group, c]
    x = seen(eye(np.array(c))); out = []
    for p in PALETTES[group]:
        order = p[np.argsort(seen(eye(NES[p]))[:, 0])]; s = seen(eye(NES[order])); points = seen(SHARES @ eye(NES[order]))
        e = ((points - x) ** 2).sum(1) + (SHARES @ s ** 2 - (SHARES @ s) ** 2) @ GRAIN; k = e.argmin()
        out.append((e[k], np.argsort(seen(eye(NES[p]))[:, 0])[(TH[:, None] > SHARES[k].cumsum()[:3]).sum(1)], points[k]))
    e, q, sight = (np.array(v) for v in zip(*out)); far = ((sight - sight[e.argmin()]) ** 2).sum(1); e = e + SEAM * far + SWITCH * (far > 1e-6); known[group, c] = e, q; return e, q

board = {}                                                   # which points of the floor are in a light square, while it falls and once it is still
def squares(red, on, top):
    """The squares of the floor without the grain of the original, whose bright points would be stray ones: 10 columns between
    two straight edges; the colours of a line only say which columns are light"""
    light = np.zeros(on.shape, bool); lines = np.where(on.sum(1) > 40)[0]; left, right = on.argmax(1), 319 - on[:, ::-1].argmax(1); m = lines[(left[lines] > 0) & (right[lines] < 319)]
    if len(m) < 3: return light
    a, b = (np.polyval(np.polyfit(m, e[m], 1), lines) for e in (left, right)); sign = 0
    for y, a, b in zip(lines, a, b):
        c = np.floor(((np.arange(320) - a) / (b - a) - .015) * 10.1).astype(int); inside = (c >= 0) & (c < 10); even, odd = (red[y, on[y] & inside & (c % 2 == i)].mean() for i in (0, 1))
        sign = np.sign(even - odd) if abs(even - odd) > 9 * top else sign      # a line between two rows is as the one above
        light[y] = inside & on[y] & (c % 2 == (0 if sign > 0 else 1)) & (sign != 0)
    return light

def source(frame, k):
    """A picture of the original -> lines x columns of colour numbers, the colours"""
    pal = frame[:1024].reshape(256, 4)[:, 2::-1].astype(int); im = frame[1024:].reshape(200, 320)[YY][:, XX]
    v, inv = np.unique(im, return_inverse=True); pal = pal[v]; r, g, b = pal.T
    floor = (r > g * 1.25) & (abs(r - b) < 13) & (r < 112)   # its grain would be lost in the mixes: two plain tints, that darken together in 8 steps
    if floor.any() and k < RED:
        top = r[floor].max() / 104; level = np.ceil(top * 8 - .3) / 8; fall = 1 if level == 1 else level ** .7 * np.array([1.08, .85, 1.08]) * (level > .3)    # it falls with more hue, or it would be grey
        full = frame[1024:].reshape(200, 320); on = np.isin(full, v[floor]); red = np.zeros(256); red[v] = r
        if k <= ALONE: board['light'] = squares(red[full], on, top)
        light = (on & board['light'])[YY][:, XX]; on = on[YY][:, XX]; inv = inv.reshape(im.shape).copy()
        inv[on & ~light], inv[light] = len(pal), len(pal) + 1; pal = np.r_[pal, np.round(np.array([(74, 52, 76), (92, 68, 92)]) * fall).astype(int)]
    if k < RED: pal[pal.max(1) < 20] = 0
    else:
        inner = g > 0; pal[inner] = np.minimum(np.stack([np.where(b > g * 1.4, g * .4, g), g, b], -1)[inner] * GLOW, 255)
    return inv.reshape(224, 256), pal

def convert(frame, k):
    """-> palette of each square (0-7), its 64 pixels"""
    group = int(k >= RED); im, pal = source(frame, k); q = [quantize(tuple(c), group) for c in pal.tolist()]; cost, look = np.stack([a for a, _ in q]), np.stack([a for _, a in q])
    at = im.reshape(28, 8, 32, 8).swapaxes(1, 2).reshape(-1, 64); p = cost[at].sum(1).argmin(1); pix = look[at, p[:, None], np.arange(64)].astype(np.uint8)
    p += 4 * group; p[~pix.any(1)] = 0
    return np.c_[p.astype(np.uint8), pix]

def look(pal, pix):
    """What is seen of a tile, slightly blurred, and a little of it as it is, or a coarse mix would do for a smooth one: 384 numbers"""
    x = eye(NES[PALETTES.reshape(8, 4)[pal[:, None], pix]]).reshape(-1, 8, 8, 3).astype(np.float32); sharp = seen(x)
    for ax in (1, 2):
        a = np.concatenate([np.take(x, [0], ax), x, np.take(x, [7], ax)], ax)
        x = (np.take(a, range(8), ax) + 2 * np.take(a, range(1, 9), ax) + np.take(a, range(2, 10), ax)) / 4
    return np.stack([seen(x), sharp * SHARP], 1).astype(np.float32).reshape(len(pix), -1)

def nearest(X, C):
    """Of the rows of C: the nearest one to each row of X, its distance, the distance of the next"""
    own = (C ** 2).sum(1); out = []
    for x in np.array_split(X, len(X) // 4096 + 1):
        d = own - 2 * x @ C.T; a = d.argmin(1); i = np.arange(len(x)); near = d[i, a].copy(); d[i, a] = 1e9; o = (x ** 2).sum(1); out.append((a, near + o, d.min(1) + o))
    return [np.concatenate(v) for v in zip(*out)]

def looks(shapes, g): return look(np.repeat(range(4 * g, 4 * g + 4), len(shapes)), np.tile(shapes, (4, 1)))
def serve(X, group, shapes):
    """For each tile: the shape that serves it best, with any palette of its group (number of the shape + shapes * palette), its error, the next one's"""
    a, d, second = np.zeros(len(X), int), np.zeros(len(X)), np.zeros(len(X))
    for g in (0, 1): m = np.where(group == g)[0]; a[m], d[m], second[m] = nearest(X[m], looks(shapes, g))
    return a, np.maximum(d, 0), np.maximum(second, 0)

def reduce(tiles, count, total, turns=14):
    """The `total` shapes that serve best in place of all: k-medoids, where the least useful ones move to the worst places"""
    X = look(tiles[:, 0], tiles[:, 1:]); w = np.minimum(count, 60).astype(np.float32) * np.where(tiles[:, 0] < 4, FIRST, 1); rng = np.random.default_rng(1); o = np.argsort(-count, kind='stable')
    C = np.concatenate([o[:total//4], rng.choice(o[total//4:], total - total//4, replace=False)])
    for turn in range(turns):
        a, d, second = nearest(X, X[C]); order = np.argsort(a, kind='stable'); at = np.searchsorted(a[order], np.arange(len(C) + 1))
        for c in range(len(C)):                              # the member nearest to the middle
            m = order[at[c]:at[c+1]]
            if len(m) > 2: mid = (X[m] * w[m][:, None]).sum(0) / w[m].sum(); C[c] = m[((X[m] - mid) ** 2).sum(1).argmin()]
        if turn < turns - 2:
            use = np.bincount(a, w * (second - d), len(C)); move = total // (8 + 2 * turn); idle = np.argsort(use, kind='stable')[:move]
            loss = np.bincount(a, w * d, len(C)); worst = np.argsort(-loss, kind='stable')[:move]
            for i, c in zip(idle, worst):
                m = order[at[c]:at[c+1]]; C[i] = m[(w[m] * d[m]).argmax()]
    unique = lambda s: np.unique(np.r_[np.zeros((1, 64), np.uint8), s], axis=0); shapes = unique(tiles[C, 1:])
    while len(shapes) < total:                               # some shapes were the same with two palettes: room for the worst tile of others
        a, d, _ = serve(X, tiles[:, 0] // 4, shapes); a %= len(shapes)
        if not d.any(): break
        order = np.lexsort((-w * d, a)); first = order[np.r_[True, a[order][1:] != a[order][:-1]]]; first = first[np.argsort(-w[first] * d[first], kind='stable')][:total-len(shapes)]; shapes = unique(np.r_[shapes, tiles[first, 1:]])
    return shapes

def pack(old, new):
    """Differences of (name, attribute) pairs -> bytes"""
    out, i, diff = bytearray(), 0, (old != new).any(1); end = int(np.where(diff)[0].max(initial=-1)) + 1
    same = lambda i: next((j for j in range(i, min(end, i + 63)) if (new[j] != new[i]).any()), min(end, i + 63)) - i
    while i < end:
        n = 0
        while i + n < end and not diff[i+n] and n < 127: n += 1
        if n: out.append(n); i += n; continue
        n = same(i)
        if n >= 3: out += bytes([0x80 + n, *new[i]]); i += n; continue
        n = 1
        while i + n < end and n < 62 and same(i + n) < 4 and (diff[i+n] or (i + n + 1 < end and diff[i+n+1])): n += 1
        out += bytes([0xC0 + n]) + new[i:i+n, 0].tobytes() + new[i:i+n, 1].tobytes(); i += n
    return bytes(out) + b'\0'

def main(program, title, out):
    raw = np.frombuffer(subprocess.run([program, 'glenz'], stdout=subprocess.PIPE, check=True).stdout, np.uint8).reshape(-1, 65024)
    at = lambda t: int(START + t * 70 / FPS); blank = np.zeros((28 * 32, 65), np.uint8); t = 0; shown, dirty, steps = blank, np.ones(28, bool), []
    while at(t) < LAST:                                      # when each picture is shown, and the rows it needs
        for wait in range(3, 9):
            per = 7 if steps and steps[-1][4] == int(at(t + wait) >= RED) else 4
            new = convert(raw[min(at(t + wait), LAST)], at(t + wait)); change = (new != shown).any(1).reshape(28, 32).any(1); r = np.where(change | dirty)[0]
            n = int(r.max() - r.min() + 1) if len(r) else 0
            if n <= per * (wait - 1): break
        if 0 < n < 10: n = 10 if r.min() + 10 <= 28 else n   # few rows at the top: their attributes would be due before the music has played
        t += wait; steps.append([wait, int(r.min()) if n else 0, n, new, int(at(t) >= RED)]); shown, dirty = new, change if len(steps) > 1 else dirty
    tiles, inv, count = np.unique(np.concatenate([s[3] for s in steps]), axis=0, return_inverse=True, return_counts=True); inv = inv.ravel()
    shapes = reduce(tiles, count, TILES); assert not shapes[0].any() and len(shapes) <= TILES
    # any shape can have any palette of the group. A square stays as it was, or like its neighbour, if that is almost as good: fewer changes
    X = look(tiles[:, 0], tiles[:, 1:]); inv = inv.reshape(len(steps), -1); name = np.zeros(inv.shape, int); pick = np.zeros(inv.shape, int); n = len(shapes); black = int(inv[-1, 0])
    C = [looks(shapes, g) for g in (0, 1)]; good = serve(X, tiles[:, 0] // 4, shapes)[0]
    good[black] = 0; last, now = np.full(896, -1), np.zeros(896, int); group = 0
    for k, new in enumerate(inv):
        g = steps[k][4]; near = lambda i, c: ((X[new[i]] - C[g][c]) ** 2).sum(-1)
        for i in np.where((new != last) & (new != black) | (g != group))[0]:
            c = good[new[i]]; e = near(i, c); e += KEEP[g] * (e > 1e-3)     # an exact one stays exact
            if new[i] == black: c = 0
            elif g == group and now[i] and near(i, now[i]) < e: c = now[i]
            elif i % 32 and now[i-1] and near(i, now[i-1]) < e: c = now[i-1]
            now[i] = c
        now[new == black] = 0; name[k], pick[k] = now % n, now // n; last, group = new, g
    pairs = np.stack([name & 255, (name >> 8) + BANK | pick << 6], -1).astype(np.uint8)
    open(out + '.chr', 'wb').write(bits(shapes.reshape(-1, 8, 8)).tobytes())
    screen = np.zeros((960, 2), np.uint8); screen[:, 1] = BANK; data = bytearray(); group = -1; body = 0
    for (wait, first, n, _, g), p in zip(steps, pairs):
        new = screen.copy(); new[32:928] = p; b = bytes([wait, first + 1, n, 255 if g == group else g]) + pack(screen, new); group = g; screen = new; body += len(b)
        if len(data) % 8192 + len(b) + 1 > 8192: data += b'\xff'; data += bytes(-len(data) % 8192)
        data += b
    data += b'\0'; open(out + '.bin', 'wb').write(data)
    # the title: turns grey while two black shutters close on it; its third palette is black, for them. Rows to blank at each frame
    pal = np.frombuffer(open(title, 'rb').read(), np.uint8)[-16:]; grey = []
    for s in (1, 2, 3, 4): t_ = NES[pal] * (1 - s / 4) + 120 * s / 4; near = np.array([0x00, 0x10, 0x30, 0x0F]); grey.append(np.where(pal == 0x0F, 0x0F, near[((t_[:, None] - NES[near]) ** 2).sum(-1).argmin(-1)]))
    zy = [0]; speed = 0
    while zy[-1] < 260: speed += 1; zy.append(min(260, zy[-1] + speed // 4))
    top = [zy[min(int(f * 70 / FPS), len(zy) - 1)] for f in range(int(len(zy) * FPS / 70) + 2)]
    line = lambda name, v: f'{name}: .byte ' + ', '.join(f'${int(x):02X}' for x in v) + '\n'
    open(out + '.inc', 'w').write('; made by tools/glenz.py\n' + f'SHUTTER = {len(top)}\n' + line('shut_top', [min(30, z * 240 // 400 // 8 + (z == 260)) for z in top]) + line('shut_low', [30 + (-(125 * z // 260) * 240 // 400) // 8 for z in top])
        + line('grey_pal', np.concatenate(grey)) + line('glenz_pal', PALETTES.ravel()))
    np.savez_compressed(out + '.npz', shapes=shapes.astype(np.uint8), name=name.astype(np.uint16), pick=pick.astype(np.uint8), wait=[s[0] for s in steps], group=[s[4] for s in steps], pal=PALETTES.reshape(2, 16))
    waits = np.array([s[0] for s in steps]); print(out, len(steps), 'pictures in', waits.sum(), 'frames', np.bincount(waits)[3:6], len(tiles), 'tiles ->', len(shapes), ',', body, 'bytes in', -(-len(data) // 8192), 'banks')
    sheet = []
    for f in (90, 460, 560, 720, 1050, 1200, 1500, 1900, 2350):
        i = int(np.abs(START + waits.cumsum() * 70 / FPS - f).argmin()); sheet.append(NES[PALETTES[steps[i][4]][pick[i]][np.arange(896)[:, None], shapes[name[i]]]].reshape(28, 32, 8, 8, 3).swapaxes(1, 2).reshape(224, 256, 3))
    png(out + '.png', np.concatenate([np.concatenate(sheet[i:i+3], 1) for i in (0, 3, 6)]).astype(np.uint8))

if __name__ == '__main__': main(*sys.argv[1:4])
