# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Tiles, tables and path of the cube of part 10. The CPU draws the faces with the dithered slopes of the plasma: here are, for each
picture, where the edges are, how the picture of each face lies on the screen, and the light.
Usage: cube.py PLZ_Data.cpp out   (writes out.chr, out.dat, out.way)"""
import itertools, re, sys
import numpy as np
from img2nes import IDS, NES, err
from plasma import FIRST, FULL, LEVELS, RATE, SLOPES, bayer, chr_of, tables as slopes_of

WIDE, HIGH = 32, 28                                         # squares
FACES = [(1, 2, 3, 0, 0), (7, 6, 5, 4, 0), (0, 4, 5, 1, 1), (1, 5, 6, 2, 2), (2, 6, 7, 3, 1), (3, 7, 4, 0, 2)]      # corners, colour
POINTS = np.array([(125, 125, 125), (125, -125, 125), (-125, -125, 125), (-125, 125, 125), (125, 125, -125), (125, -125, -125), (-125, -125, -125), (-125, 125, -125)])
CORNERS = np.array([(64, 4), (190, 4), (190, 60), (64, 60)], float)                        # in the picture of a face
LAST = 1999                                                 # frames of the original
sini = np.trunc(np.sin(np.arange(1524) / 1024 * np.pi * 4) * 127)

def numbers(src, name):
    m = re.search(name + r'\[[^=]*=\s*\{(.*?)\n\s*\};', src, re.S); return m.group(1)
def splines(src):
    c = np.array([int(x) for x in re.findall(r'-?\d+', numbers(src, 'splinecoef'))]).reshape(4, 256)
    body = re.sub(r'/\*.*?\*/', '', numbers(src, 'buu'), flags=re.S).split('#define')[0]
    rows = [[eval(x) for x in r.split(',') if x.strip()] for r in re.findall(r'\{([^{}]*)\}', body)]
    return c, np.array(rows + [[0, 0, 500, 0, 0, 0, 256, 512]] * 100)
def scene(c, rows, frame):
    """As calculate() of the original: corners on the screen of 320x133.3 points, and the faces in sight with their light"""
    w = 1024 + int(frame) * 4; i, f = w >> 8, w & 255
    tx, ty, dis, kx, ky, kz, lx, ly = np.trunc((rows[i:i + 4][::-1] * c[:, f][:, None]).sum(0) / 32768)
    sin = lambda a: np.sin(a * np.pi / 512) * 32767; cos = lambda a: np.cos(a * np.pi / 512) * 32767
    lys, lxs, lzs = cos(lx) / 256, sin(lx) / 256 * sin(ly) / 32768, sin(lx) / 256 * cos(ly) / 32768
    sx, sy, sz, cx, cy, cz = (g(a) / 32768 for a in (0,) for g, a in ((sin, kx), (sin, ky), (sin, kz), (cos, kx), (cos, ky), (cos, kz)))
    m = np.array([[cy * cz, cy * sz, -sy], [sx * cz * sy - cx * sz, sx * sy * sz + cx * cz, cy * sx], [cx * cz * sy + sx * sz, cx * sy * sz - sx * cz, cy * cx]])
    p = POINTS @ m.T + (tx, ty, dis); xy = np.stack([p[:, 0] * 256 / p[:, 2] + 160, p[:, 1] * 142 / p[:, 2] + 66], 1); out = []
    for q in FACES:
        a, b, d = p[list(q[:3])]; n = np.cross(b - a, d - a)
        if -a @ n <= 0: out.append((q, (np.array([lxs, lys, lzs]) @ n) / 250000 + 32))
    return xy, out

CUTS = FIRST + LEVELS // 4                                  # CHR banks of the squares cut by an edge: one for each shade, the last for the flat edges
MASKS = [CUTS, CUTS + 1, CUTS + 2, CUTS + 3, 61, 62]
UNIT = 15                                                   # of the distance from an edge: a point, or 1.4 if the edge is at 45 degrees
def scans(xy, rows):
    """As do_poly() of the original: for the middle of each row the two sides (x, u, v) of a face. xy: its 4 corners, in squares"""
    out = []
    for r in rows:
        cut = []
        for i in range(4):
            a, b = xy[i], xy[(i + 1) % 4]
            if (a[1] <= r) != (b[1] <= r): f = (r - a[1]) / (b[1] - a[1]); cut.append((a[0] + (b[0] - a[0]) * f, *(CORNERS[i] + (CORNERS[(i + 1) % 4] - CORNERS[i]) * f)))
        out.append(sorted(cut)[:1] + sorted(cut)[-1:] if len(cut) > 1 else None)
    return out
def mapping(xy):
    """u and 2v of a square of the screen as a + b x + c y + d x y, in 1/256. Returns a, c, b, d for each, and the largest error"""
    at, want = [], []
    y0, y1 = xy[:, 1].min(), xy[:, 1].max(); ys = np.linspace(max(y0, 0) + .02, min(y1, HIGH) - .02, 40)
    for y, s in zip(ys, scans(xy, ys)):
        if s is None: continue
        (xa, *ta), (xb, *tb) = s
        if xb - xa < .2: continue
        for x in np.linspace(max(xa, 0), min(xb, WIDE), 12):
            if xa <= x <= xb: f = (x - xa) / (xb - xa); at.append((1, x - .5, y - .5, (x - .5) * (y - .5))); want.append([(ta[0] + (tb[0] - ta[0]) * f), 2 * (ta[1] + (tb[1] - ta[1]) * f)])
    if len(at) < 8: return None
    at, want = np.array(at), np.array(want); d = np.round(np.linalg.lstsq(at, want, rcond=None)[0][3] * 256)
    k = np.linalg.lstsq(at[:, :3], want - at[:, 3:] * d / 256, rcond=None)[0]; e = np.abs(at[:, :3] @ k + at[:, 3:] * d / 256 - want)
    out = []
    for j in (0, 1): a, b, c = (int(q) for q in np.round(k[:, j] * 256)); f = int(np.clip(d[j], -128, 127)); out += [a - b, c - f, b, f]      # from the column on the left of the screen
    return out, e
def compass():
    a = (np.arange(256) + .5) / 256 * np.pi - np.pi / 2; k = 8 * UNIT / (np.abs(np.cos(a)) + np.abs(np.sin(a))); return np.round(np.cos(a) * k).astype(int), np.round(np.sin(a) * k).astype(int)
A_OF, B_OF = compass()
def walk(p, q):
    """The squares that the edge from p to q (in points) crosses, downwards. Returns column, row, distance, squares, direction"""
    if q[1] < p[1]: p, q = q, p
    d = q - p; t0, t1 = 0., 1.
    for a, b, top in ((p[0], d[0], 256), (p[1], d[1], HIGH * 8)):                          # only the part on the screen
        if abs(b) < 1e-9:
            if not 0 <= a < top: return None
            continue
        lo, hi = sorted((-a / b, (top - .01 - a) / b)); t0, t1 = max(t0, lo), min(t1, hi)
    if t0 >= t1: return None
    a, b = p + d * t0, p + d * t1; normal = np.array([d[1], -d[0]]) / np.abs(d).sum()
    x, y = (int(v) // 8 for v in a); ex, ey = (int(v) // 8 for v in b); n = abs(ex - x) + ey - y + 1
    far = lambda x, y: (np.array([x * 8 + 4, y * 8 + 4]) - p) @ normal * UNIT
    turn, best = int((np.arctan2(normal[1], normal[0]) / np.pi + .5) * 255.99), None
    for t in range(max(turn - 3, 0), min(turn + 3, 255) + 1):                              # the sums are of whole numbers: the direction near this one that ends nearest
        e = [x, y, int(round(far(x, y))), n, t]; off = [far(x, y) - s for x, y, s in steps(e)]; e[2] += int(np.clip(round((min(off) + max(off)) / 2), -8, 8))
        wrong = max(abs(far(x, y) - s) for x, y, s in steps(e)) + 30 * (n - len(off)) + 100 * (steps(e)[-1][1] != ey)      # a row too few leaves a face open on a side
        if best is None or wrong < best[0]: best = wrong, e
    return best[1]
def steps(e):
    """Its squares, each with the distance of the middle (more than 0: on the right of the edge)"""
    x, y, s, n, turn = e[:5]; A, B = int(A_OF[turn]), int(B_OF[turn]); left = B > 0; out = []
    for i in range(n):
        if not (0 <= x < WIDE and 0 <= y < HIGH): break
        out.append((x, y, s)); c = s + ((B - A >> 1) if left else (A + B >> 1))
        if c < 0 if left else c >= 0: y += 1; s += B
        elif left: x -= 1; s -= A
        else: x += 1; s += A
    return out

SHADES = (.6, 1, 1.5, 2.2, 2.85)                            # of the squares at the border. A sprite can have all but the first
def lit_of(turns):
    """The lit points of a square: directions of the lit side, 8 distances of the middle. Half a turn more is the same upside down"""
    at = np.arange(8) - 3.5; a = turns / 256 * np.pi - np.pi / 2; c, s = np.cos(a)[:, None, None, None], np.sin(a)[:, None, None, None]
    return at * c + at[:, None] * s + (np.arange(8) - 3.5)[:, None, None] * (np.abs(c) + np.abs(s)) > 1e-9
LIT = lit_of(np.arange(32) * 16 + 8); LEVEL = lit_of(np.array([4, 12, 244, 252, 260, 268, 500, 508]))      # all around, near the horizontal
def masks():
    """Squares cut by an edge: 5 shades, then for the edges between two faces that are too flat for the sprites: colour 1 or 2 on the lit side, 3 on the other"""
    out = [LIT * np.minimum(np.floor(s + bayer()), 3) for s in SHADES] + [np.where(LEVEL, k, 3) for k in (1, 2)]; return np.concatenate([v.reshape(-1, 8, 8) for v in out] + [np.zeros((128, 8, 8))]).astype(np.uint8)
def tile_of(turn, swap):
    """Direction * 8 + distance, to turn over with the distance of a square. swap: the lit side is on the left"""
    return turn >> 1 & 0x78 ^ (0x87 if swap else 0)
def sprite_of(turn, swap):
    """The same for a sprite, which has the directions of a quarter: tile, and how it is turned"""
    t = tile_of(turn, swap); return (t ^ 0x38 if t & 0x40 else t) & 0x3F, (0xC0 if t & 0x80 else 0) ^ (0x80 if t & 0x40 else 0)

INKS = np.array([[[0x0F, 0x0F, 0x0F], [0x0F, 0x0F, 0x01], [0x0F, 0x01, 0x00], [0x01, 0x01, 0x22], [0x01, 0x02, 0x22], [0x02, 0x22, 0x32], [0x02, 0x22, 0x32], [0x02, 0x22, 0x30]],
                 [[0x0F, 0x0F, 0x0F], [0x0F, 0x07, 0x07], [0x06, 0x07, 0x18], [0x06, 0x07, 0x18], [0x06, 0x17, 0x28], [0x06, 0x17, 0x28], [0x16, 0x27, 0x28], [0x16, 0x27, 0x28]],
                 [[0x0F, 0x0F, 0x0F], [0x0F, 0x0F, 0x0B], [0x0F, 0x0F, 0x0B], [0x0F, 0x0B, 0x1B], [0x0F, 0x0B, 0x1B], [0x05, 0x0B, 0x1B], [0x04, 0x1B, 0x2B], [0x04, 0x1B, 0x2B]]])
def light_palettes(): """For the 3 colours and 8 lights: 3 colours of the face (about the 32nd, the 48th and the last of the 64 of the original: black, red, orange, yellow)"""; return INKS
def tables():
    """The picture of a face: v and u -> brightness; the slopes of the tiles for a growth; shades; edges"""
    t = dict(BEND=np.array([sini[(v % 128 // 2) * 8] / 3 for v in range(384)]), TURN=np.array([sini[2 * u] / 2 for u in range(256)]))
    t['GLOW'] = np.round(np.interp(np.trunc(sini[2 * np.arange(256)] / 4) + 32, [0, 14, 32, 48, 63], [0, 12, 72, 116, 226]))
    near = np.array([np.abs(np.array(SHADES) - (v + .5) * 3 / LEVELS).argmin() for v in range(LEVELS)]); t['SHADE'] = np.array(MASKS)[near]; t['INK'] = np.where(np.arange(LEVELS) < 4, 0x300, np.maximum(near - 1, 0) * 64); t['A'], t['B'] = A_OF, B_OF
    d = (np.arange(256) + 128) % 256 - 128; t['OFF'] = np.clip(np.round(d / UNIT + 3.5), 0, 7)
    t['DOWN'] = np.where(np.abs(d) < 72, np.abs(d[:, None] + 1 - SLOPES).argmin(1), 4) * 8          # after a clc sbc. More is of another place
    return {k: np.trunc(v).astype(int) % (1024 if k == 'INK' else 256) for k, v in t.items()}

def picture(c, rows, frame):
    """What the CPU draws: faces (colour, light, first and last row, mapping), edges (x, y, distance, squares, direction, faces on the left and right,
    how many squares at its start and at its end are special). The edges between two faces that sprites draw come first, the flat ones last"""
    xy, o = scene(c, rows, frame); q = xy * (.8, 1.68); edges, faces = {}, []
    for face, light in o:
        z = q[list(face[:4])]; m = mapping(z / 8)
        y = clip_rows(z)
        if m is None or y is None: continue
        for i in range(4):
            a, b = face[i], face[(i + 1) % 4]; e = edges.setdefault((min(a, b), max(a, b)), [3, 3]); p0, p1 = sorted((q[a], q[b]), key=lambda v: v[1])
            mid = z.mean(0); e[int((mid - p0) @ (p1[1] - p0[1], p0[0] - p1[0]) > 0)] = len(faces)
        faces.append((face[4], int(np.clip(light, 0, 63)) // 8, *y, *m[0]))
    edges = [(*w, *f) for (a, b), f in edges.items() if (w := walk(q[a], q[b]))]; best = None; polys = [q[list(f[:4])] for f, _ in o if clip_rows(q[list(f[:4])]) and mapping(q[list(f[:4])] / 8)]
    for order in itertools.permutations(range(len(faces))):                                 # the last face has the squares of the edges, the others come as sprites
        new = {f: i for i, f in enumerate(order)} | {3: 3}; flat = set()
        while True:
            e, wrong, rows_ = finish([(*e[:5], new[e[5]], new[e[6]]) for e in edges], [polys[i] for i in order], flat)
            if (rows_ <= 8).all() and rows_.sum() <= 64: break
            over = [(sum(rows_[y] > 8 for _, y, _ in steps(k)), i) for i, k in enumerate(edges) if max(k[5:7]) < 3 and i not in flat and (k[4] + 32 & 255) < 64]
            if not over: break                                                               # a real NES shows 8 in a line
            flat.add(max(over)[1])
        wrong += 1000 * (rows_ > 8).sum() + 1e5 * (rows_.sum() > 64)
        if best is None or wrong <= best[0]:
            e, far = few_colours([faces[i] for i in order], e, frame, *DATA)
            if best is None or (wrong, far) < best[:2]: best = wrong, far, [faces[i] for i in order], e
    low, high = spans(best[3])
    for f, (*_, r0, r1) in enumerate(q[:4] for q in best[2]):                                # a side may be missing only where the face goes out of the screen
        z = next(p for p, g in zip(polys, faces) if g is best[2][f])
        for r in range(r0, r1 + 1):
            part = np.array([s for s in scans(z / 8, np.linspace(r, r + 1, 9)) if s] or [[(0,), (WIDE,)]], dtype=object)
            assert (low[f, r] < 255 or min(s[0][0] for s in part) < 1) and (high[f, r] or max(s[1][0] for s in part) > WIDE - 1), f'frame {frame}: face {f} is open in row {r}'
    return best[2], best[3]
THIN = 48                                                   # as in src/plasma.s: from this distance on, less than a point of the square is of the other face: it is left out
def thin_of(x, s): return 1 if s >= THIN and x else -1 if s < -THIN else 0
def between(e): return max(e[5:7]) < 3
def finish(edges, polys, flat):
    """The special squares of each edge, searched so that the fewest points have the wrong face. Returns the edges in order, wrong points, sprites in each row"""
    ends = [[3 * (i in flat), 0] for i in range(len(edges))]; low, high = spans([(*e, *k) for e, k in zip(edges, ends)]); cells = {}; way = [steps(e) for e in edges]
    for i, e in enumerate(edges):
        for n, (x, y, s) in enumerate(way[i]):
            cells.setdefault((x, y), []).append((i, n, s))
    rank = lambda i: (2 if i in flat else 0) if between(edges[i]) else 1
    for c in cells.values(): c.sort(key=lambda h: (rank(h[0]), h[0]))
    at = np.arange(8) + .5; want, under = {}, {}
    for x, y in cells:
        px, py = x * 8 + at, (y * 8 + at)[:, None]; want[x, y] = np.full((8, 8), 3)
        for f, z in enumerate(polys):
            d = np.roll(z, -1, 0) - z; side = np.stack([d[k, 0] * (py - z[k, 1]) - d[k, 1] * (px - z[k, 0]) for k in range(4)]); want[x, y][(side >= 0).all(0) | (side <= 0).all(0)] = f
            if low[f, y] % 255 <= x <= (high[f, y] or WIDE) - 1: under[x, y] = f
    def cell(c):
        """Points of the wrong face, sprites"""
        now = np.full((8, 8), under.get(c, 3)); cut, colour, black = False, [], []
        for i, n, s in cells[c]:
            l, r = edges[i][5:7]; o = min(max(int(np.round(s / UNIT + 3.5)), 0), 7); m = LEVEL[edges[i][4] >> 3 & 3, o] if i in flat else LIT[edges[i][4] >> 4, o]; first, last = ends[i]; special = n < first or n >= len(way[i]) - last
            if between(edges[i]):
                if i in flat:
                    if not cut: now = np.where(m, r, l); cut = True
                elif not special and not thin_of(c[0], s): colour.append((m if r < l else ~m, min(l, r)))
            elif cut or special: black.append(m if r == 3 else ~m)
            else: now = np.where(m, r, l); cut = True
        for m, f in colour: now = np.where(m, f, now)
        for m in black: now = np.where(m, 3, now)
        return (now != want[c]).sum() + 6 * (i in flat), len(colour) + len(black)
    cost = {c: cell(c) for c in cells}
    for _ in range(2):
        for i in range(len(edges)):
            if i in flat: continue
            for end in (0, 1):
                near = {w[:2] for w in (way[i][:3] if end == 0 else way[i][-3:])}; best = None; rest = np.zeros(HIGH, int)
                for c, (w, n) in cost.items(): rest[c[1]] += 0 if c in near else n
                for v in range(3 if end == 0 and between(edges[i]) else 4):
                    if v > len(way[i]): break
                    ends[i][end] = v; now = {c: cell(c) for c in near}; rows = rest.copy(); total = sum(w + n for w, n in now.values())
                    for c in near: rows[c[1]] += now[c][1]
                    total += 100 * np.maximum(rows - 8, 0).sum()
                    if best is None or total < best[0]: best = total, v, now
                ends[i][end] = best[1]; cost.update(best[2])
    rows = np.zeros(HIGH, int)
    for (x, y), (w, n) in cost.items(): rows[y] += n
    return [(*edges[i], *ends[i]) for i in sorted(range(len(edges)), key=lambda i: (rank(i), i))], sum(w for w, n in cost.values()), rows
def clip_rows(z):
    """First and last row of the screen where a face is seen"""
    poly = [tuple(p) for p in z]
    for axis, edge, sign in ((0, 0, 1), (0, 255.99, -1), (1, 0, 1), (1, HIGH * 8 - .01, -1)):
        out = []
        for a, b in zip(poly, poly[1:] + poly[:1]):
            da, db = (a[axis] - edge) * sign, (b[axis] - edge) * sign
            if da >= 0: out.append(a)
            if (da >= 0) != (db >= 0): f = da / (da - db); out.append(tuple(a[i] + (b[i] - a[i]) * f for i in (0, 1)))
        poly = out
        if not poly: return None
    y = [p[1] for p in poly]; return int(min(y)) // 8, int(max(y)) // 8
def draw(t, pic, wave):
    """Name and attribute (bank, palette) of 28x32 squares, and the 64 sprites (row * 8, tile, attribute, column * 8). wave: movement of the picture of the faces"""
    faces, edges = pic; name, attr = np.zeros((HIGH + 2) * WIDE, int), np.full((HIGH + 2) * WIDE, 63); right = slopes_of()['QX'].astype(int)
    low, high = spans(edges); sprites = np.full((64, 4), 255); front, back = 0, 63
    for f, (color, light, r0, r1, u0, uy, ux, uxy, v0, vy, vx, vxy) in enumerate(faces):
        up = np.zeros(WIDE + 1, int)
        for r in range(r0, r1 + 1):
            a, b = low[f, r] % 255, high[f, r] or WIDE; du, dv = ux + uxy * r, vx + vxy * r
            for x in range(a, b + 1):                                                   # x - 1 is the column
                u, v = (u0 + uy * r + du * x) >> 8 & 255, (v0 + vy * r + dv * x) >> 8 & 255
                w = int(t['GLOW'][(v + t['TURN'][(u + t['BEND'][v + wave]) & 255]) & 255])
                if x > a: n = w * LEVELS // FULL; name[(r + 1) * WIDE + x - 1] = n % 4 * 64 + t['DOWN'][w - up[x] - 1 & 255] + right[w - up[x - 1] & 255]; attr[(r + 1) * WIDE + x - 1] = FIRST + n // 4 + color * 64
                up[x] = w
    shade = lambda i: (attr[i] % 64 - FIRST) * 4 + name[i] // 64
    for e in edges:
        ink = 0; turn, l, r, first, last = e[4:9]; way = steps(e); black = max(l, r) == 3; f = min(l, r); swap = r == 3 if black else l < r; color = faces[f][0]
        for n, (x, y, s) in enumerate(way):
            i = (y + 1) * WIDE + x; o = int(t['OFF'][s & 255]); special = n < first or n >= len(way) - last
            if black and not special and attr[i] % 64 in SMOOTH: attr[i], name[i] = t['SHADE'][shade(i)] + color * 64, tile_of(turn, swap) ^ o
            elif black: q, a = sprite_of(turn, not swap); sprites[front] = y * 8, q ^ o, a | 3, x * 8; front += 1
            elif first == 3:
                if attr[j := i + beside(turn, swap)] - color * 64 in SMOOTH: ink = 0 if shade(j) < (e[12] if len(e) > 9 else 0) else 64
                if attr[i] % 64 in SMOOTH: attr[i], name[i] = MASKS[5] + 192, (turn & 24 | (0x27 if swap else 0) ^ o) + ink
            else:
                j = i + beside(turn, swap)
                if special or thin_of(x, s): continue
                if attr[j] - color * 64 in SMOOTH: ink = int(t['INK'][shade(j)])                    # the square of this face beside it. If that is of another face too: as the last
                q, a = sprite_of(turn, swap); sprites[back] = y * 8, ink % 256 + (q ^ o), a | color | ink >> 8, x * 8; back -= 1
    return name[WIDE:-WIDE].reshape(HIGH, WIDE), attr[WIDE:-WIDE].reshape(HIGH, WIDE), sprites
SMOOTH = range(FIRST, CUTS)
def beside(turn, swap): return (-WIDE if (turn < 128) != swap else WIDE) if (turn + 64 & 255) < 128 else -1 if swap else 1
def colours(pic, lights):
    out = np.full((4, 4), 0x0F)
    for f in pic[0]: out[f[0], 1:] = lights[f[0], f[1]]
    for e in pic[1]: out[3, 1:] = e[9:12] if len(e) > 9 else out[3, 1:]
    return out
def few_colours(faces, edges, frame, t, lights):
    """For a flat edge: of the face that comes first two of its colours and from which brightness the second is there, one of the other. Returns the edges, the error"""
    flat = [i for i, e in enumerate(edges) if between(e) and e[7] == 3]
    if not flat: return edges, 0
    name, attr, _ = draw(t, (faces, [e[:9] for e in edges]), wave_at(frame)); i, = flat; e = edges[i]; pal = colours((faces, []), lights); found = []
    for f in sorted(e[5:7]):
        color = faces[f][0]; step = beside(e[4], f == e[5]) // WIDE; near = [(y + step, x) for x, y, _ in steps(e) if 0 <= y + step < HIGH]
        level = np.array([((attr[c] & 63) - FIRST) * 4 + name[c] // 64 for c in near if attr[c] - color * 64 in SMOOTH] or [0]); inks = NES[pal[color]].astype(float)
        want = np.stack([np.interp((level + .5) / 8, range(4), inks[:, k]) for k in range(3)], 1); far = np.stack([err(v, pal[color]) for v in want]); found.append((level, far, pal[color]))
    (level, far, own), (_, other, second) = found; best = None
    for a, b in itertools.product(range(4), range(4)):
        for limit in range(1, 25):
            total = np.where(level < limit, far[:, a], far[:, b]).mean()
            if best is None or total < best[0] - 1e-9: best = total, int(own[a]), int(own[b]), limit
    one = int(other.mean(0).argmin()); extra = best[1], best[2], int(second[one]), best[3]
    return [(*k, *extra) if n == i else k for n, k in enumerate(edges)], best[0] + other.mean(0)[one]
def cost(pic):
    """Frames that the CPU needs: measured"""
    faces, edges = pic; low, high = spans(edges); rows = [(f, r) for f, q in enumerate(faces) for r in range(q[2], q[3] + 1)]
    cells = sum(max((high[f, r] or WIDE) - low[f, r] % 255, 0) for f, r in rows); n = sum(len(steps(e)) for e in edges)
    return (cells * CELL + len(rows) * 374 + n * 310 + len(edges) * 290 + len(faces) * 1840 + 5800 + OTHER) / 28000
CELL, OTHER = 135, 16500                                    # cycles for a square; for the IRQs that send a picture
def spans(edges):
    """The first column of each face in each row, 255 = the first of the screen, and the one after the last, 0 = the last of the screen"""
    low, high = np.full((4, HIGH), 255), np.zeros((4, HIGH), int)
    for e in edges:
        for x, y, s in steps(e):
            thin = thin_of(x, s) if between(e) and e[7] < 3 else 0
            low[e[6], y] = min(x + (thin < 0), low[e[6], y]); high[e[5], y] = max(x + (thin <= 0), high[e[5], y])
    return low, high
def path(src):
    """The pictures of the scene: frame of the original, how many frames each one stays, what to draw"""
    c, rows = splines(open(src).read()); out, at, ahead = [], 0, 1.5
    while (first := round(at * RATE)) < LAST:
        pic = picture(c, rows, first + 1); need = cost(pic); stay = int(np.clip(np.ceil(need - max(ahead - .6, 0)), 3, 9)); ahead = min(ahead + stay - need, 1.5); out.append((at, stay, pic)); at += stay
    return out
def wave_at(frame): return (2 * ((frame & 63) + 1)) % 128
DATA = tables(), light_palettes()
def pack(pics):
    """A byte for faces, edges and frames; 5 for an edge, or 9; 16 for a face"""
    banks, b = [], b''
    for at, stay, (faces, edges) in pics:
        q = bytes([len(faces) | len(edges) << 2 | (stay - 3 & 3) << 6, wave_at(round(at * RATE) + 1) | (stay - 3 >> 2) << 7])
        assert q[0] > 1 and max(len(steps(e)) for e in edges or [[0, 0, 0, 0, 0]]) < 64 and sum(len(steps(e)) for e in edges) < 192
        for x, y, s, n, turn, l, r, first, last, *few in edges: q += bytes([x | l << 5 | (first & 1) << 7, y | r << 5 | first >> 1 << 7, s & 255, len(steps((x, y, s, n, turn))) | last << 6, turn, *few])
        for color, light, r0, r1, *m in faces:
            for j in (0, 4): m[j] += m[j + 1] * r0; m[j + 2] += m[j + 3] * r0                 # for its first row
            q += bytes([r0 | color << 5, r1 + 1 | light << 5])
            for j in (0, 4): q += b''.join((v & 0xFFFF).to_bytes(2, 'little') for v in m[j:j + 3]) + bytes([m[j + 3] & 255])
        if len(b) + len(q) > 8190: banks.append(b + b'\0'); b = b''                      # 0 = go on in the next bank
        b += q
    return banks + [b + b'\1']                                                          # 1 = the end
if __name__ == '__main__':
    src, out = sys.argv[1:3]; chr_of(masks()).tofile(out + '.chr'); pics = path(src); banks = pack(pics); t = tables(); n = sum(q[1] for q in pics)
    print(f'cube: {len(pics)} pictures, {n} frames, {[len(b) for b in banks]} bytes; pictures by frames', np.bincount([q[1] for q in pics]))
    open(out + '.way', 'wb').write(b''.join(b.ljust(8192, b'\xFF') for b in banks[:-1]) + banks[-1])
    np.concatenate([t[k].astype(np.uint8) for k in ('TURN', 'GLOW', 'DOWN', 'OFF', 'A', 'B', 'BEND', 'SHADE')] + [t['INK'], t['INK'] >> 8] + [light_palettes().ravel()]).astype(np.uint8).tofile(out + '.dat')
