# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Part 14: the picture that falls and shakes like jelly.
Usage: jelly.py JP_Data.cpp Common.cpp output_prefix

The original keeps the area: when the picture is lower its middle is wider. The height is made on the NES, line by line. The width is
prepared: the whole picture with 7 bulges; the NES has two in its name tables, and changes the hidden one in time for when it is needed.
.chr  6 banks; .nam  names of the 7 pictures, a page for each third, and the actions of each frame; .inc  tables; .npz  for the test"""
import re, sys
import numpy as np
import end
from alku import bits
from forest import array
from img2nes import NES
from water import GAMMA, WEIGHT, eye, numbers, prices, small

FPS, HZ = 60.0988, 70
BULGES = [-4, -2, 0, 2, 4, 7, 10]                            # of the 16 of the original, from -5 to 10
ROWS, LEFT, WIDE, BANK, BANKS, SKY = 25, 4, 24, 48, 6, 24    # squares; first bank in the page 2; first line on the screen
CHUNKS = [0, 9, 17, 25]                                      # rows that go to the hidden name table in one frame
PAL = [[0x0F, 0x00, 0x10, 0x30], [0x0F, 0x17, 0x27, 0x37], [0x0F, 0x07, 0x10, 0x17], [0x0F, 0x10, 0x17, 0x37]]
SHAKE = 700                                                  # frames of the original, after the fall

end.GAMMA = 2.; end.EYE = end.eye(NES[end.USED]); end.SEEN = end.seen(end.EYE)       # with the 1.6 of tools/end.py this picture is too light

def div(a, b): return int(a / b)                             # as in C
def picture(path):
    """Lines x columns x colour, 0-255"""
    b = array(open(path).read(), 'jl_pic'); high, add = int(b[4]) | int(b[5]) << 8, int(b[8]) | int(b[9]) << 8; at = add * 16; pal = b[16:784].reshape(256, 3).astype(int); out = []
    pal[64] = 0
    for _ in range(400):
        n = int(b[at]) | int(b[at + 1]) << 8; r = b[at + 2:at + 2 + n].tolist(); at += 2 + n; row = []
        while r:
            c = r.pop(0)
            if c & 128: row += [r.pop(0)] * (c & 127)
            else: row.append(c)
        out.append(row[70:254])
    out = np.array(out); out[out == 0] = 64; return pal[np.concatenate([out, np.full((400, 1), 65)], 1)] * 255 // 63

def springs():
    """First line and line after the last of the picture, in 400ths of the screen, for each frame of the original"""
    halt, y1, up, y2, down, soft, a, f = 0, 0, 500, 399 * 16, 500, 1, 400, []
    for n in range(200):
        if not halt:
            y1 += up; y2 += down; down += 16
            if y2 > 6400: y2 -= down; down = div(-down * soft, 8); soft += 3 * (soft < 4)
            up += 16; last = a; a = y2 - y1 - 6400
            if (a ^ last) & 0x8000: up = div(up * 7, 8)
            up += div(a, 8); down -= div(a, 8)
        if n > 90:
            if y2 >= 399 * 16: y2, halt = 6400, 1
            else: down = 8
            y1 = y2 - 6400
        f.append((y1, y2))
    return [tuple(div(div(f[k // 4][i] * (3 - k % 4) + f[k // 4 + 1][i] * (k % 4), 3), 16) for i in (0, 1)) for k in range(512)]

def slide():
    a, y, out = 64, 400 * 64, []
    while y > 0: y = max(y - a, 0); a += 6; out.append(-(y // 64))
    return out

def bulged(pic, sin, x):
    """The picture 256 points wide and 200 lines high, with the bulge x"""
    out = np.zeros((200, 256, 3))
    for y in range(400):
        a = 184 + (int(sin[y * 32 // 25]) * x + 32 >> 6) & ~1; e = 128 + (np.arange(186) * a / 185 - a / 2) * .8           # the edges of its points
        x0 = np.arange(256)[:, None]; w = np.clip(np.minimum(e[1:], x0 + 1) - np.maximum(e[:-1], x0), 0, None); out[y // 2] += eye(pic[y].astype(float)[None])[0].T.dot(w.T).T / 2
    return out

def frames():
    """For each frame of the NES: bulge of the original, and its lines: first, end, and the first line of the picture and the step in 256ths"""
    fall, shake = slide(), springs(); a, b = [], []
    for n in range(round(len(fall) * FPS / HZ)): y = fall[min(round(n * HZ / FPS), len(fall) - 1)]; a.append((y, y + 400))
    for n in range(round(SHAKE * FPS / HZ)): b.append(shake[min(round(n * HZ / FPS), 511)])
    out = []
    for y1, y2 in a + b:
        s = 102400 // (y2 - y1); s0, s1 = max(-(-y1 // 2), 0), min(y2 // 2, 200); b0 = (2 * s0 + 1 - y1) * 51200 // (y2 - y1) - 0
        s1 = min(s1, s0 + (199 * 256 + 255 - b0) // s + 1); out.append((div(400 - (y2 - y1), 8), SKY + s0, SKY + s1, b0, s))
    return len(a), out

def schedule(want):
    """Which picture to show in each frame. A change takes 3 frames of writing before it -> picture for each frame"""
    n, gap = len(want), len(CHUNKS); cost = np.abs(np.array(want)[:, None] - np.array(BULGES)) ** 1.5; best = np.full((n, len(BULGES), gap + 1), np.inf); back = np.zeros((n, len(BULGES), gap + 1, 2), int)
    best[0, 2, gap] = 0
    for t in range(1, n):
        for v in range(len(BULGES)):
            for g in range(1, gap + 1):
                for h in ([g - 1] if g < gap else [gap - 1, gap]):
                    if best[t - 1, v, h] < best[t, v, g]: best[t, v, g] = best[t - 1, v, h]; back[t, v, g] = v, h
            w = best[t - 1, :, gap].copy(); w[v] = np.inf; k = int(w.argmin()); best[t, v, 0] = w[k] + .5; back[t, v, 0] = k, gap
        best[t] += cost[t][:, None]
    v, g = np.unravel_index(best[-1].argmin(), best[-1].shape); out = []
    for t in range(n - 1, -1, -1): out.append(int(v)); v, g = back[t, v, g]
    return out[::-1]

def actions(show):
    """Work of each NMI: 1 + 4 * picture + third to write; 128 = then the other name table"""
    out = [0] * len(show); at = [t for t in range(1, len(show)) if show[t] != show[t - 1]]
    for t in at:
        for c in range(3): assert not out[t - 2 + c]; out[t - 2 + c] = 1 + 4 * show[t] + c
        out[t] |= 128
    return out

squares = lambda a: a.reshape(ROWS, 8, 32, 8, -1).swapaxes(1, 2)[:, LEFT:LEFT + WIDE].reshape(ROWS * WIDE, 64, -1)

def main(path, common, out):
    pic = picture(path); sin = np.array([int(x) for x in re.findall(r'-?\d+', re.search(r'sin1024\[[^\]]*\]\s*=\s*\{([^}]*)\}', open(common).read())[1])]); fall, way = frames(); show = schedule([w[0] for w in way])
    x = np.array([squares(bulged(pic, sin, b)) for b in BULGES]); usage = np.bincount(show, minlength=7) + 8.; usage[2] = 400; usage /= usage.sum(); print('frames of each bulge', np.bincount(show, minlength=7).tolist())
    pal = PAL; n = len(x[0]); t = np.maximum(x.reshape(-1, 64, 3) / 255 / WEIGHT, 0) ** (1 / GAMMA) * 255; lab = (prices(t, numbers(pal)).reshape(4, 7, n) * usage[:, None]).sum(1).argmin(0)
    pts = end.dither(t, np.tile(lab, 7), numbers(pal)).reshape(7, n, 64).swapaxes(0, 1).astype(np.uint8)                    # square, picture, point
    # up to 7 tiles for each square; the budget goes where it helps most
    looks = eye(NES)[np.array(pal)[lab][:, None, None], ].reshape(n, 1, 1, 4, 3); looks = np.take_along_axis(np.broadcast_to(looks, (n, 7, 64, 4, 3)), pts[..., None, None].astype(int), 3)[:, :, :, 0]
    groups, gain = [], []
    for k in range(n):
        u, i = np.unique(pts[k], axis=0, return_inverse=True); i = i.ravel(); w = np.bincount(i, usage); f = small(looks[k][[int(np.where(i == j)[0][0]) for j in range(len(u))]]) if len(u) > 1 else None; blank = [bool((p == 0).all()) for p in u]
        g = list(range(len(u))); d = {}; steps = [(g[:], 0.)]; w = w.tolist()
        while len(set(g)) > 1:                               # joins two pictures: the one shown less takes the tile of the other
            ids = sorted(set(g)); e, a, b = min((w[a] * float(((f[a] - f[b]) ** 2).sum()), a, b) for a in ids for b in ids if a != b and w[a] <= w[b]); g = [b if q == a else q for q in g]; w[b] += w[a]; steps.append((g[:], e))
        groups.append((u, i, steps)); need = lambda g: sum(not blank[q] for q in set(g)); gain += [(steps[s][1], k, s) for s in range(1, len(steps))]
    level = [len(s) - 1 for _, _, s in groups]; count = lambda k: sum(bool(groups[k][0][q].any()) for q in set(groups[k][2][level[k]][0])); total = sum(map(count, range(n))); order = []
    while total < BANKS * 255 - 8:
        best = max((k for k in range(n) if level[k]), key=lambda k: groups[k][2][level[k]][1], default=None)
        if best is None: break
        total -= count(best); level[best] -= 1; total += count(best)
    # banks: the squares with most tiles first, each where there is most room
    room, bank, chr_ = [255] * BANKS, np.zeros(n, int), np.zeros((BANKS, 256, 8, 8), np.uint8); name = np.zeros((7, n), np.uint8)
    for k in sorted(range(n), key=lambda k: -count(k)):
        b = int(np.argmax(room)); u, i, s = groups[k]; g = s[level[k]][0]; ids = {}; bank[k] = b
        for q in sorted(set(g)):
            if u[q].any(): ids[q] = 256 - room[b]; chr_[b, ids[q]] = u[q].reshape(8, 8); room[b] -= 1
            else: ids[q] = 0
        assert room[b] >= 0; name[:, k] = [ids[g[j]] for j in i]
    print('tiles', total, 'free', room); attr = lab << 6 | BANK + bank; attr[(name == 0).all(0)] = 63
    np.savez_compressed(out + '.npz', chr=chr_, name=name, attr=attr, pal=np.array(pal).ravel(), show=show, way=np.array(way), fall=fall); open(out + '.chr', 'wb').write(bits(chr_.reshape(-1, 8, 8)).tobytes())
    page = np.zeros((7, 3, 256), np.uint8); at = name.reshape(7, ROWS, WIDE)
    for c in range(3): a = at[:, CHUNKS[c]:CHUNKS[c + 1]].reshape(7, -1); page[:, c, :a.shape[1]] = a
    act = actions(show); last = max(i for i, a in enumerate(act) if a); still = next(i for i in range(len(way)) if all(w == way[-1] for w in way[i:])); length = max(last, still) + 1
    open(out + '.nam', 'wb').write(page.tobytes()); line = lambda n, v: f'{n}: .byte ' + ', '.join(str(int(x)) for x in v) + '\n'
    text = f'; made by tools/jelly.py\nFALL = {fall}\nLENGTH = {length}\nEND = {len(way) - fall}\nLEFT = {LEFT}\nWIDE = {WIDE}\nROWS = {ROWS}\ncolours: .byte ' + ', '.join(str(c) for p in pal for c in p) + '\n'
    text += line('first', attr) + line('chunk_row', CHUNKS)
    for k, v in (('act', act), ('from', [w[1] - 1 for w in way]), ('end', [w[2] - 1 for w in way]), ('ys_lo', [w[3] & 255 for w in way]), ('ys_hi', [w[3] >> 8 for w in way]), ('add_lo', [w[4] & 255 for w in way]), ('add_hi', [w[4] >> 8 for w in way])): text += line('way_' + k, v[:length])
    open(out + '.inc', 'w').write(text)

if __name__ == '__main__': main(*sys.argv[1:])
