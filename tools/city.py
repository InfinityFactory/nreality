# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Part 15, U2E: the flight through the city, as pictures of 32x20 squares, 12 in a second.
Usage: city.py scenes_program citycode_program output_prefix

The polygons of the original are drawn again at the size of the NES, then each square takes one of 4 palettes, and a tile. The walls of the original are
greys with a little colour, that the NES does not have: most of them become a chequer of a grey and a colour. There are 7 banks of tiles with one
straight edge between two tones (24 angles x 10 places), so that the next square of the same line has a number that the NES can guess, and 2 banks
learned from the other squares. The name of the group at the end is drawn in four flat tones, always the same, and has more of the stream.
citycode.cpp chooses the tiles and packs them: src/city.s guesses in the same way and the stream corrects it.
.chr  the straight edges, then the part of the stream that waits in the CHR; .ch2  the learned tiles; .str  the rest of the stream, for the PRG;
.len  the lengths of its codes
.inc  constants, palettes and tables; .nxt  the numbers that go on with a line; .npz  for the test"""
import itertools, subprocess, sys, tempfile
from multiprocessing import get_context
import numpy as np
from alku import bits
from end import eye, seen
from img2nes import NES, png

FPS, HZ, FRAMES = 60.0988, 70, 5                                # NES frames for a picture
WIDE, HIGH, ROWS = 256, 160, 20                                 # 320x150 of the original: with these pixels the city keeps its shape
FIRST, SHIP = 270, 28                                           # frame of the scene where the flight starts; object of the ship, that counts more
SETS, SHORT = 60, 4                                             # sets of palettes before the name, and the least pictures in one
ANGLES, PLACES = 24, 10
EDGES, LEARNED, EDGE_BANK, LEARNED_BANK = 7, 2, 21, 59          # banks, in the page 3 of the CHR
IN_CHR, IN_PRG = 4 * 4096, 14 * 8192                            # bytes of the stream: they are worth more than four other banks of tiles
TONES = [(0, 0), (1, 1), (2, 2), (3, 3), (1, 2), (1, 3), (2, 3), (0, 1), (0, 2), (0, 3)]                # colours of a palette, or a chequer of two
PAIRS = [(1, 2), (0, 2), (0, 6), (2, 5), (2, 6), (4, 6), (6, 8)]                                        # of tones, with a bank of edges each: the best 7 of 45, found by trying. Colour 1 comes first: city.s draws the white block with it
CAND = [0x00, 0x10, 0x30, 0x07, 0x08, 0x17, 0x27, 0x28, 0x36, 0x0C, 0x1C, 0x3C, 0x21, 0x31, 0x32, 0x22, 0x0B, 0x09, 0x19, 0x1A, 0x2A, 0x3A]                             # black is always there
NOISE, VIVID, ROUGH = (.1, .08), 1.15, .4                       # price of a chequer of two far colours: light, hue. A little more colour than the original. The light of a rough square for the choice of the tiles
OTHER = .16                                                     # price of a square that has no straight edge
STILL, SAME, FRINGE = 30, 10, 3                                 # price of a wall that changes its look with the palettes, or in the same picture; there the noise of a chequer counts more
BORDER = 8                                                      # for the choice of the palettes a square with a border counts more: the saw teeth come from there
NAME, NAME_RAMP, TONE_AT = 3, (129, 159), (74, 135, 184)        # the name of the group: how much it counts, its colours in the original, the light where a tone ends
CHEQUER = np.indices((8, 8)).sum(0).ravel() & 1

# ---- the original ----
def scene(program):
    """Palette, and for each frame of 1/70 s from FIRST the polygons: object, colour, points from the camera"""
    a = np.frombuffer(subprocess.run([program, 'citypolys'], stdout=subprocess.PIPE, check=True).stdout, np.int32)
    pal = np.frombuffer(a[:256].tobytes(), np.uint8).reshape(256, 4)[:, 2::-1].astype(float); i, out = 256, {}
    while i < len(a):
        if a[i] == -1: now = out.setdefault(int(a[i + 1]) - FIRST, []); i += 2; continue
        n = a[i + 3]; now.append((int(a[i]), int(a[i + 2]), a[i + 4:i + 4 + 6 * n].reshape(n, 6))); i += 4 + 6 * n
    return pal, [out[k] for k in sorted(out)]

def lens(polys):
    """The zoom, from the points that are surely on the screen"""
    n = d = 0
    for _, _, v in polys: m = (v[:, 3] > 512) & (abs(v[:, 4]) < 4000) & (abs(v[:, 1]) > v[:, 3] // 8); x = v[m, 1] / v[m, 3]; n += (x * (v[m, 4] - 159)).sum(); d += (x * x).sum()
    return n / d if d else None

def draw(polys):
    """Number of the polygon at each pixel, -1 = the sky"""
    out = np.full((HIGH, WIDE), -1); zoom = lens(polys)
    if zoom is None: return out
    for k, (_, _, v) in enumerate(polys):
        v, q = v[:, 1:4].astype(float), []
        for a, b in zip(np.roll(v, 1, 0), v):                   # nothing nearer than 512
            if (a[2] < 512) != (b[2] < 512): q.append(a + (b - a) * (512 - a[2]) / (b[2] - a[2]))
            if b[2] >= 512: q.append(b)
        if len(q) < 3: continue
        q = np.array(q); b = np.stack([(159.5 + zoom * q[:, 0] / q[:, 2]) * WIDE / 320, (75 + zoom * 225 / 256 * q[:, 1] / q[:, 2]) * HIGH / 150], 1); a = np.roll(b, 1, 0)
        y0, y1 = max(0, int(np.ceil(b[:, 1].min() - .5))), min(HIGH, int(np.ceil(b[:, 1].max() - .5)))
        if y1 <= y0 or b[:, 0].max() < 0 or b[:, 0].min() > WIDE: continue
        ys = np.arange(y0, y1) + .5; m = (a[:, 1, None] <= ys) != (b[:, 1, None] <= ys)
        with np.errstate(all='ignore'): x = np.where(m, a[:, 0, None] + (ys - a[:, 1, None]) * ((b - a)[:, 0] / (b - a)[:, 1])[:, None], 1e9)
        x = np.sort(x, 0); x = np.where(x > 1e8, -9, np.clip(np.ceil(x - .5), 0, WIDE)).astype(int)
        for j in range(0, len(x) - 1, 2):
            for y in np.nonzero(x[j] < x[j + 1])[0]: out[y0 + y, x[j, y]:x[j + 1, y]] = k
    return out

square = lambda a: a.reshape(ROWS, 8, 32, 8).swapaxes(1, 2).reshape(ROWS * 32, 64)
def picture(polys):
    """Colour of the original and 1 = the ship, for each square and pixel"""
    b = draw(polys); return square(np.array([c for _, c, _ in polys] + [255], np.uint8)[b]), square(np.array([o == SHIP for o, _, _ in polys] + [False])[b])

# ---- palettes ----
ALL = [0x0F] + CAND; W = len(ALL); LIGHT = eye(NES[ALL]); MIX = seen((LIGHT[:, None] + LIGHT) / 2); TRIPLES = np.array([(0, *p) for p in itertools.permutations(range(1, W), 3)])
far = lambda look, some: some * ((MIX[:, :, None] - MIX.reshape(-1, 3)[np.maximum(look, 0)]) ** 2).sum(-1)
D = seen(LIGHT)[:, None] - seen(LIGHT); ROUGHNESS = (NOISE[0] * D[..., 0] ** 2 + NOISE[1] * (D[..., 1:] ** 2).sum(-1)) / 4
def prepare(pal):
    """FAR: how far each mix of two colours is from each colour of the original, and its noise"""
    return ((MIX[:, :, None] - seen(eye(pal)) * [1, VIVID, VIVID]) ** 2).sum(-1) + ROUGHNESS[..., None]

def kinds(squares, ship, most):
    """The colours in some pictures; different squares, as points of each colour; how much they count"""
    u, place = np.unique(squares, return_inverse=True); n = np.zeros((len(squares), len(u)), np.float32); np.add.at(n, (np.repeat(np.arange(len(squares)), 64), place.ravel()), 1)
    k, i = np.unique(n, axis=0, return_inverse=True); many = (np.bincount(i.ravel(), 1 + 1.5 * ship.mean(1)) * np.where(k.max(1) == 64, 1, BORDER)).astype(np.float32); m = ~((k.max(1) == 64) & (u[k.argmax(1)] == 255)); k, many = k[m], many[m]
    flat = k.max(1) == 64; r = np.nonzero(~flat)[0]
    if len(r) > most:
        t = many[r].sum(); r = np.random.default_rng(1).choice(r, most, False, many[r] / t); k, many = np.concatenate([k[flat], k[r]]), np.concatenate([many[flat], np.full(most, t / most, np.float32)])
    return u, k, many

def choose(job):
    """4 palettes for some pictures: each square uses the best, with an edge between two tones of PAIRS or a tile of another kind. -> error, palettes (rows of TRIPLES), the look of each colour"""
    squares, ship, far, start, tries, most = job; u, k, many = kinds(squares, ship, most); g = far[:, :, u].astype(np.float32); e = [g[TRIPLES[:, a], TRIPLES[:, b]] for a, b in TONES]
    cost = np.min(e, 0) @ k.T + np.float32(OTHER)
    for a, b in PAIRS: np.minimum(cost, np.minimum(e[a], e[b]) @ k.T, out=cost)
    rng = np.random.default_rng(1); best = 1e18, None
    for ps in ([list(start)] if start is not None else []) + [list(rng.integers(0, len(cost), 4)) for _ in range(tries)]:
        now = 1e18
        while True:
            for i in rng.permutation(4): others = np.delete(cost[ps], i, 0).min(0); v = np.concatenate([np.minimum(cost[j:j + 1024], others) @ many for j in range(0, len(cost), 1024)]); ps[i] = int(v.argmin())
            if v.min() > now * .9999: break
            now = float(v.min())
        if now < best[0]: best = now, ps
    lab, tone = paint(squares, best[1], far); return best[0], best[1], looks(squares, lab, tone, best[1])

def paint(squares, ps, far):
    """Squares -> palette, tone of each pixel"""
    u, place = np.unique(squares, return_inverse=True); place = place.reshape(squares.shape); best, lab, tone = np.full(len(squares), 1e9), np.zeros(len(squares), int), np.zeros(squares.shape, int)
    for i, p in enumerate(TRIPLES[ps]):
        e = np.stack([far[p[a], p[b]][u] for a, b in TONES])
        for q in PAIRS + [range(len(TONES))]: v = e[list(q)]; c = v.min(0)[place].sum(1) + (OTHER if len(q) > 2 else 0); m = c < best - 1e-9; best[m] = c[m]; lab[m] = i; tone[m] = np.array(q)[v.argmin(0)][place[m]]
    return lab, tone
def looks(squares, lab, tone, ps):
    """The mix that each colour of the original has most of the time, -1 = it is not there"""
    a, b = np.moveaxis(TRIPLES[ps][lab[:, None, None], np.array(TONES)[tone]], -1, 0); n = np.bincount((squares.astype(int) * W * W + np.minimum(a, b) * W + np.maximum(a, b)).ravel(), minlength=256 * W * W).reshape(256, -1)
    return np.where(n.any(1), n.argmax(1), -1)

def sets(pool, colour, ship, FAR):
    """The pictures in SETS pieces, each with its palettes, cut where few walls change their look -> first and last picture, palettes, tones"""
    N = len(colour); many = np.array([np.bincount(c.ravel(), minlength=256) for c in colour]).astype(float); many[:, 255] = 0; both = np.minimum(many[1:], many[:-1]); memo = {}
    job = lambda a, b, far, start, tries, most: (colour[a:b].reshape(-1, 64), ship[a:b].reshape(-1, 64), far, start, tries, most)
    def need(some):
        new = [k for k in some if k not in memo]; memo.update(zip(new, pool.map(choose, [job(*k, FAR, None, 1, 900) for k in new], 1)))
    def jump(at, x, y): m = (x >= 0) & (y >= 0); v = MIX.reshape(-1, 3); return STILL / 2 * (both[at - 1][m] * ((v[x[m]] - v[y[m]]) ** 2).sum(1)).sum()
    cuts = [0]
    for k in np.argsort(both.sum(1), kind='stable') + 1:
        if min(abs(k - c) for c in cuts + [N]) >= SHORT: cuts.append(int(k))
    cuts = sorted(cuts) + [N]
    while len(cuts) > SETS + 1:                                 # the piece that is best with the next one, or five at a time
        t = list(zip(cuts, cuts[1:], cuts[2:])); need([(a, b) for a, b in zip(cuts, cuts[1:])] + [(a, c) for a, _, c in t])
        gain = np.array([memo[a, c][0] - memo[a, b][0] - memo[b, c][0] - jump(b, memo[a, b][2], memo[b, c][2]) for a, b, c in t]); gone = []
        for i in np.argsort(gain, kind='stable')[:min(5, len(cuts) - SETS - 1)]:
            if not {i - 1, i + 1} & set(gone): gone.append(i)
        cuts = [c for i, c in enumerate(cuts) if i - 1 not in gone]
    cuts = list(zip(cuts, cuts[1:])); need(cuts); ps, look = [memo[c][1] for c in cuts], [memo[c][2] for c in cuts]
    def price(s, same):                                         # a wall keeps its look in the pieces before and after, and from a square to another
        e, n = FAR + (look[s] >= 0) * (far(look[s], same) + FRINGE * ROUGHNESS[..., None] * (np.arange(W * W).reshape(W, W, 1) != look[s])), np.maximum(many[slice(*cuts[s])].sum(0), 1)
        for t, k in ((s - 1, cuts[s][0]), (s + 1, cuts[s][1])):
            if 0 <= t < len(cuts): e = e + STILL * both[k - 1] / n * (look[t] >= 0) * far(look[t], 1)
        return e
    for turn in range(8):
        some = range(turn % 2, len(cuts), 2)
        for s, r in zip(some, pool.map(choose, [job(*cuts[s], price(s, SAME * min(1, (turn + 1) / 4)), ps[s], 0, 2600) for s in some], 1)): ps[s], look[s] = r[1:]
    got = pool.starmap(paint, [(colour[a:b].reshape(-1, 64), ps[s], price(s, SAME)) for s, (a, b) in enumerate(cuts)], 1); return cuts, np.array(ps), *(np.concatenate(v) for v in zip(*got))

def group(colour, ship, pal, FAR):
    """The same for the last pictures, with the name of the group: black, grey, light grey and pink, and a chequer of black and grey. With these colours in a
    circle, three palettes have an edge for any two of them. The ship has a palette when it comes near"""
    at = [ALL.index(c) for c in (0x00, 0x10, 0x36, 0x32)]; row = lambda *p: int(np.nonzero((TRIPLES[:, 1:] == p).all(1))[0][0]); g, l, p, b = at
    ps = [row(p, g, l), row(g, l, p), row(l, p, g), row(g, p, l)]; look = np.full(256, -1); look[255] = 0; ramp = np.arange(*NAME_RAMP); tone = np.searchsorted(TONE_AT, pal[ramp].mean(1), 'right'); look[ramp] = np.array([g, g * W + g, l * W + l, p * W + p])[tone]
    price = np.where(look >= 0, far(look, 30), FAR); dark = 1 + np.nonzero(np.isin(colour, ramp[tone == 0]).sum((1, 2)) > 1500)[0][-1]; look[ramp[tone == 0]] = g * W + g; firm = np.where(look >= 0, far(look, 30), FAR)      # small shadows as the rest
    near = np.nonzero(ship.sum((1, 2)) > 200)[0]; near = near[near > 20]; a, b_ = near[0], near[-1] + 1; cuts, four = [(0, dark), (dark, a), (a, b_), (b_, len(colour))], np.array([ps, ps, ps[:3] + [row(l, b, g)], ps])
    return cuts, four, *(np.concatenate(v) for v in zip(*[paint(colour[a:b].reshape(-1, 64), p, e) for (a, b), p, e in zip(cuts, four, (price, firm, firm, firm))]))

# ---- tiles ----
def lines():
    """1 = the second colour, for each angle and place; and the number of the tile where the line goes on to the right, below, and below on the left"""
    g = (np.arange(64) + .5) / 8 - 4; y, x = np.meshgrid(g, g, indexing='ij'); full = np.zeros((256, 8, 8), bool); full[241] = True; ways = np.tile(np.arange(256), (3, 1))
    for n in range(ANGLES * PLACES):
        a = 2 * np.pi * (n // PLACES) / ANGLES; c, s = np.cos(a), np.sin(a); step = 8 * (abs(c) + abs(s)) / PLACES; t = (n % PLACES - (PLACES - 1) / 2) * step
        full[n] = (x * c + y * s > t).reshape(8, 8, 8, 8).mean((1, 3)) >= .5
        for w, (dx, dy) in enumerate(((1, 0), (0, 1), (-1, 1))): k = int(np.floor((t - 8 * (dx * c + dy * s)) / step + PLACES / 2)); ways[w, n] = 241 if k < 0 else 240 if k >= PLACES else n // PLACES * PLACES + k
    n = full.sum((1, 2)); full[n < 3] = False; full[n > 61] = True         # a corner of a pixel or two is worse than none
    return full.reshape(256, 64), ways

index = lambda tone: np.array(TONES)[tone, CHEQUER]             # tones of the points of a square -> colours 0-3
def small(rgb):
    """What is seen of a square: the colour of each 2x2 points, and how rough they are. Without this, points of black and white would be a good grey"""
    v = eye(rgb).reshape(-1, 4, 2, 4, 2, 3); return np.concatenate([seen(v.mean((2, 4))).reshape(-1, 48), ROUGH * seen(v)[..., 0].std((2, 4)).reshape(-1, 16)], 1).astype(np.float32)

def learn(tiles, tone, cells, weight, of, pals, many):
    """The tiles (colours of the points) most useful for the squares that no straight edge does well, one after the other; then some are chosen again.
    Always there: the squares of one colour or chequer that are not with the edges.
    cells: how the squares should look; of: their set of palettes"""
    def errors(tiles):
        e = np.empty((len(cells), len(tiles)), np.float32); t2 = (cells ** 2).sum(1)[:, None]
        for s, four in enumerate(pals): m = np.nonzero(of == s)[0]; e[m] = np.min([t2[m] + (v ** 2).sum(1) - 2 * cells[m] @ v.T for v in (small(NES[p[tiles]]) for p in four)], 0)
        return np.maximum(e, 0)
    first = errors(tiles).min(1); hard = first > .02; tone, cells, weight, of, first = (v[hard] for v in (tone, cells, weight, of, first)); u, i = np.unique(tone, axis=0, return_inverse=True); n = np.bincount(i.ravel(), first * weight)
    flat = index(np.repeat([3, 7, 9], 64).reshape(3, 64)); some = np.unique(np.concatenate([flat, index(u[np.random.default_rng(1).choice(len(u), 5000, False, n / n.sum())])]), axis=0); e = errors(some); use = lambda c: float(np.maximum(now - e[:, c], 0) @ weight); pick = [int((some == t).all(1).argmax()) for t in flat]
    for turn in range(3):
        now = np.minimum(first, e[:, pick].min(1)) if pick else first; gain = np.array([use(c) for c in range(len(some))]); old = np.zeros(len(some), int)
        while len(pick) < many:
            c = int(gain.argmax())
            if old[c] < len(pick): gain[c], old[c] = use(c), len(pick)      # a gain can only fall
            else: pick.append(c); now = np.minimum(now, e[:, c]); gain[c] = -1
        if turn < 2: a = e[:, pick]; b = np.sort(a, 1)[:, :2]; loss = np.bincount(a.argmin(1), np.maximum(np.minimum(b[:, 1], first) - np.minimum(b[:, 0], first), 0) * weight, many); pick = [c for c, k in zip(pick, np.argsort(np.argsort(loss, kind='stable'))) if k >= many // 6 or c in pick[:3]]
    return some[pick]

def whiter(p):
    """The last colours on their way to white, in 4 steps"""
    n = np.array([c for c in range(64) if c & 15 < 13 and c != 32]); v = seen(eye(NES[n])); return [int(c) for k in range(1, 5) for c in n[((seen(eye(NES[p] + (255 - NES[p]) * k / 4))[:, None] - v) ** 2).sum(2).argmin(1)]]
def main(program, code, out):
    pal, frames = scene(program); N = int(np.ceil(len(frames) / HZ * FPS / FRAMES))
    with get_context('fork').Pool() as pool:
        colour, ship = map(np.array, zip(*pool.map(picture, [frames[min(1 + round(k * FRAMES * HZ / FPS), len(frames) - 1)] for k in range(N)], 8)))
        first = 1 + max(k for k in range(N) if ((colour[k] < NAME_RAMP[0]) | (colour[k] >= NAME_RAMP[1]) & (colour[k] < 255))[~ship[k]].any())        # the name of the group is alone from here
        a, b = sets(pool, colour[:first], ship[:first], prepare(pal)), group(colour[first:], ship[first:], pal, prepare(pal)); cuts = a[0] + [(x + first, y + first) for x, y in b[0]]; ps, lab, tone = (np.concatenate(v) for v in zip(a[1:], b[1:]))
    of = np.concatenate([np.full(b - a, s) for s, (a, b) in enumerate(cuts)]); every = np.repeat(of, ROWS * 32); pals = np.array(ALL)[TRIPLES[ps]]
    low, high = tone.min(1), tone.max(1); full, ways = lines(); tiles = index(np.stack([np.where(full, b, a) for a, b in PAIRS])); banks = EDGES + LEARNED; two = np.nonzero(low != high)[0]
    cells = np.concatenate([small(NES[pals[every[i:i + 8192], lab[i:i + 8192]][np.arange(len(lab[i:i + 8192]))[:, None], index(tone[i:i + 8192])]]) for i in range(0, len(lab), 8192)]); counts = np.repeat(np.where(np.arange(N) < first, 1, NAME), ROWS * 32); weight = (1 + 1.2 * ship.reshape(-1, 64).mean(1)) * counts
    more = learn(tiles[:, :242].reshape(-1, 64), tone[two], cells[two], weight[two].astype(np.float32), every[two], pals, LEARNED * 256 + EDGES * 14); tiles[:, 242:] = more[:EDGES * 14].reshape(EDGES, 14, 64)     # the names that an edge does not use are for them too
    tiles = np.concatenate([tiles.reshape(-1, 64), more[EDGES * 14:]]); print(f'{N} pictures, the name from {first}, sets from {[a for a, _ in cuts]}')
    with tempfile.TemporaryDirectory() as d:
        cells.tofile(d + '/cells.f32'); np.where(low == high, 20 * counts, weight).astype(np.float32).tofile(d + '/weight.f32'); np.concatenate([small(NES[p[tiles]]) for p in pals.reshape(-1, 4)]).tofile(d + '/tiles.f32')
        ways.astype(np.uint8).tofile(d + '/next.bin'); of.astype(np.uint8).tofile(d + '/sets.bin')
        print(subprocess.run([code, d] + [str(v) for v in (N, len(cuts), banks, EDGES, ANGLES, PLACES, IN_CHR + IN_PRG - 2)], stdout=subprocess.PIPE, check=True, text=True).stdout)
        states = np.fromfile(d + '/city.map', np.int32).reshape(N, -1); stream = open(d + '/city.str', 'rb').read().ljust(IN_CHR + IN_PRG, b'\0'); size = open(d + '/city.len', 'rb').read()
    b = (states >> 8) % banks; attr = states // (banks * 256) << 6 | np.where(b < EDGES, EDGE_BANK + b, LEARNED_BANK + b - EDGES); chr_ = bits(tiles.reshape(-1, 8, 8).astype(np.uint8)).tobytes()
    for name, data in (('.chr', chr_[:EDGES * 4096] + stream[:IN_CHR]), ('.ch2', chr_[EDGES * 4096:]), ('.str', stream[IN_CHR:]), ('.len', size), ('.nxt', ways.astype(np.uint8).tobytes())): open(out + name, 'wb').write(data)
    np.savez_compressed(out + '.npz', chr=tiles.reshape(-1, 256, 8, 8).astype(np.uint8), name=(states & 255).astype(np.uint8), attr=attr.astype(np.uint8), pal=pals[of].astype(np.uint8), colour=colour, original=pal)
    line = lambda n, v: f'{n}: .byte ' + ', '.join(str(int(x)) for x in v) + '\n'; at = [EDGE_BANK + k for k in range(EDGES)] + [LEARNED_BANK + k for k in range(LEARNED)]
    with open(out + '.inc', 'w') as f:
        f.write(f'; made by tools/city.py\nPICTURES = {N}\nFRAMES = {FRAMES}\nATTRS = {4 * banks}\nEDGE_BANK = {EDGE_BANK}\nEDGES = {EDGES}\n' + line('attrs', [k << 6 | v for k in range(4) for v in at]) + line('set_len', [b - a for a, b in cuts]))
        f.write(''.join(line(f'colours{k}', pals.reshape(-1, 16)[:, k]) for k in range(16) if k % 4) + line('fade', whiter(pals[-1].ravel())))
    show(out + '.png', out + '.npz', (40, 110, 200, 300, 350, 450, 530, 580))

def look(D, i):
    """A picture, as the NES shows it"""
    a = D['attr'][i].astype(int); b = a & 63; b = np.where(b < LEARNED_BANK, b - EDGE_BANK, b - LEARNED_BANK + EDGES); c = D['chr'][b, D['name'][i]].reshape(-1, 64)
    return D['pal'][i][(a >> 6)[:, None], c].reshape(ROWS, 32, 8, 8).swapaxes(1, 2).reshape(HIGH, WIDE)
def show(path, npz, some):
    D = np.load(npz); one = lambda i: np.concatenate([D['original'][D['colour'][i].reshape(ROWS, 32, 8, 8).swapaxes(1, 2).reshape(HIGH, WIDE)], NES[look(D, i)]])
    v = [one(i) for i in some]; png(path, np.concatenate([np.concatenate(v[i:i + 4], 1) for i in range(0, len(v), 4)]).astype(np.uint8))

if __name__ == '__main__': main(*sys.argv[1:4])
