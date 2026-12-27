# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Part 06, TECHNO: tiles and tables for src/techno.s.
Usage: techno.py KOE_Data.cpp TROLL.UP output_prefix
.chr, 13 banks: 0-6 the circles alone, two pictures of 256x224 with 3 of the 6 places of the rings
each, one for each name table; 7 = tiles of 4x2 points for the crossing circles, each one drawn as the
original is, in the mean, where its 8 points are on or off; 8 = tiles of 2x2 squares with 4 shades,
mixes of 3 colours, for the bars; 9-12 the troll.
.pat, 7 banks: the circles in points of 2x4 pixels, ready for any place of the window. 0-3: the
rings that move, one bank for each shift of 0-3 points, two phases in each; a byte is two rows of
4 points. 4-6: the wide rings, one row of 4 points in the low or in the high half of a byte.
.dat, 1 bank: the bars of each picture, then palettes and banks of the troll.
.inc: small tables next to the code."""
import re, struct, sys
import numpy as np
from alku import bits
from end import SEEN, THRESHOLD, USED, choose, cut as squares, dither, eye, join, seen
from fidelity import RGB, cielab
from img2nes import NES, IDS, err, resize, png

FPS, HZ, CHR = 60.0988, 70, 32                               # CHR = first bank, in the third page
at = lambda i: round(i * 2 * HZ / FPS)                       # original frame of a picture that lasts 2 frames
RING_FRAMES = 217                                            # NES frames of the first scene, up to white
CROSSINGS = 424                                              # pictures of the second
AW, AH, BW, BH = 45, 90, 51, 46                              # columns of 4 points and rows of the patterns
BARS = 420, 840, 980                                         # original frames of the three groups of bars
FLASHES = 12                                                 # NES frames of the flash of the bars
LUMP = 8                                                     # bytes for each picture of the bars

def numbers(src, name):
    s = open(src).read().split(name + '[] = {')[1].split('};')[0]; return np.array([int(x, 0) for x in re.findall(r'-?\w+', s)])

def phase(src):
    """Radius -> phase of the rings that move, from 0, 8 for each ring; the original has whole steps"""
    c = np.unpackbits(numbers(src, 'circle').astype(np.uint8).reshape(200, 3, 40), axis=-1); row = (c[199, 0] + 2 * c[199, 1] + 4 * c[199, 2])[::-1].astype(int)
    edge = np.where(np.diff(row))[0] + 1; return lambda r: np.interp(r, np.r_[0, edge], np.r_[0, np.arange(1, len(edge) + 1)])
wide = lambda r: (r >= 11) & ((r - 11) % 24 < 12)            # the other rings

def window(n): return round(25.5 + 25.5 * np.sin(n * np.pi / 128)), min(35, max(0, round(17.5 + 17.8 * np.sin(n * np.pi / 128))))    # place of the window, x and y
# The first values, in 1/256: phase of the rings, angle of the moving rings, of the others, of the wave. They are those of the original in the middle of the first picture
START = 980, 3 * 256, 14234, 11 * 256
def centres(ph):
    """Phase of the moving rings, 0-8, and the other rings, as functions of column and row of points in the whole area"""
    radius = lambda x, y: np.hypot(x * 2.5, y * 200 / 56)
    return lambda n, m, p: (ph(radius(n - 89.25, m - 45)) - 2 * p) % 8, lambda n, m: wide(radius(n - 105.2, m - 45))
def points(ph):
    """The two patterns: with the others off or on, the four phases that are lit are not exactly the opposite ones. The place between the two"""
    a, b = centres(ph); return lambda n, m, p: (a(n, m, p) - .1) % 8 < 4, b
def wave_step(): return [round(256 * 12.8 / 15 * np.sin(k * np.pi / 128)) for k in range(128)]
def place(i):
    """Picture i of the crossing circles: column and row of the moving rings, their phase 0-3, column of the others for each row, their row"""
    ph, a, b, w = [v + k * i for v, k in zip(START, (298, 745, 1044, 1044))]; a, b, w = a >> 8 & 255, b >> 8 & 255, w >> 8 & 255; power, step = min(15, 37 * max(0, i - 150) >> 8), wave_step()
    wave = np.array([(1, -1)[k >> 7 & 1] * (power * step[k & 127] >> 8) for k in (w // 8 + np.arange(56)) * 8 + w % 8])
    return window(a)[0], window(a + 64 & 255)[1], ph >> 8 & 3, window(b)[0] + 13 + wave, window(b + 64 & 255)[1]
def crossing(ph, i):
    """56 rows of 128 points"""
    a, b = points(ph); x, y, p, moved, down = place(i); row, col = np.indices((56, 128)); return a(x + col, y + row, p) ^ b(col + moved[:, None], down + row)
def names(v): return (v.reshape(28, 2, 32, 4).swapaxes(1, 2).reshape(28, 32, 8) << np.arange(8)).sum(2)

def learn(src, ph):
    """Tile of the crossing circles -> 8x8 colours: 1 lit, 2 dark, 3 between. The colours 1 and 2 change place with the phase, and then the names are the opposite
    ones: so a tile and the opposite tile with 1 and 2 swapped are the same picture. First the light of each point in the original, at the places of
    our pictures, then the colours that give it, one point after the other as long as the tile gets nearer when it is seen from a distance"""
    light = [numbers(src, n)[::5][:8] * 255 / 63 / 255 for n in ('pal1_KOEA', 'pal2_KOEA')]; a, b = centres(ph); total, count = np.zeros((2, 256, 64)), np.zeros((2, 256))
    yy, xx = (np.indices((448, 512)) + .5) / [[[8]], [[4]]] - .5
    for i in range(0, CROSSINGS, 2):
        x, y, p, moved, down = place(i); k = np.floor(ph(np.hypot((x + xx - 89.25) * 2.5, (y + yy - 45) * 200 / 56))).astype(int) - 2 * p & 7
        v = np.where(b(xx + np.repeat(moved, 8)[:, None], yy + down), light[1][k], light[0][k]) ** 2.2
        v = v.reshape(28, 8, 2, 32, 8, 2).mean((2, 5)).swapaxes(1, 2).reshape(-1, 64); n = names(crossing(ph, i) ^ bool(p & 2)).ravel(); s = p >> 1
        total[s] += np.stack([np.bincount(n, c, 256) for c in v.T], 1); count[s] += np.bincount(n, None, 256)
    many = count.sum(0); d = (total - count[..., None] * total.sum() / count.sum() / 64) / np.maximum(many, 1)[:, None]; mean = total.sum() / count.sum() / 64
    want = np.clip(np.stack([mean + 1.1 * (d[0] - d[1]), mean - 1.1 * (d[0] - d[1])]), .004, .9).reshape(2, 256, 8, 8)
    near = np.exp(-(np.arange(8)[:, None] - np.arange(8)) ** 2 / 1.62) * (abs(np.arange(8)[:, None] - np.arange(8)) < 3); near /= near.sum(1, keepdims=True)
    seen = lambda v: cielab(np.einsum('ij,...jkc,lk->...ilc', near, v, near).astype(np.float32)) * [1, .8, .8]
    colour = RGB[[CROSS[1], CROSS[2], CROSS[3]]]; both = colour, colour[[1, 0, 2]]; goal = [seen(v[..., None] * [1, .67, 1]) for v in want]
    error = lambda t: sum(((seen(c[t]) - g) ** 2).sum((1, 2, 3)) for c, g in zip(both, goal))
    level = colour @ [.21, .72, .07]; v = want[0] * .76; t = np.where(v > level[2], np.where((v - level[2]) / (level[0] - level[2]) > THRESHOLD, 0, 2), np.where((v - level[1]) / (level[2] - level[1]) > THRESHOLD, 2, 1)); best = error(t)
    for turn in range(2):
        for k in np.random.default_rng(turn).permutation(64):
            for c in range(3): u = t.copy(); u[:, k // 8, k % 8] = c; e = error(u); m = e < best - 1e-3; t[m], best[m] = u[m], e[m]
    return t + 1

# The shades of the bars: how many of the 16 points of a square have each colour, black first. Bars and overlaps are lilac greys in the original: here points of one pale lilac among greys, as two
# stronger hues, or black, look like dirt
SHADES = (16, 0, 0, 0), (0, 14, 0, 2), (0, 9, 3, 4), (0, 1, 10, 5)
SQUARES = np.stack([np.repeat(np.arange(4), n)[np.argsort(np.argsort(THRESHOLD[:4, :4].ravel()))].reshape(4, 4) for n in SHADES])
def flashes():
    """The three colours of the bars in each NES frame after a beat, the last first: those that make the shades nearest to the palettes of the original"""
    base = np.array([[0, 0, 0], [38, 33, 44], [52, 45, 58], [67, 61, 73], [83, 77, 89]]) * 64 // 111; ids = [0x00, 0x10, 0x30, 0x04, 0x14, 0x24, 0x25, 0x33, 0x34, 0x35]
    sets = np.array([(0x0F, a, b, c) for a in ids for b in ids for c in ids]); part = np.array(SHADES[1:]) / 16; mix = cielab((part @ RGB[sets]).astype(np.float32)); each = cielab(RGB[sets])
    noise = (part @ each ** 2 - (part @ each) ** 2) @ [.05, .25, .25]; out = []
    for k in range(FLASHES + 1):
        c = max(0, 15 - round(k * HZ / FPS)) if k < FLASHES else 0; v = (np.minimum(63, base * (10 + np.array([c, c * 7 // 9, c * 5 // 9])) // 10) / 63) ** 2.2
        goal = cielab(((v[1:4] + v[2:5]) / 2).astype(np.float32)); out.append(sets[(((mix - goal) ** 2).sum(2) + noise).sum(1).argmin()][1:])
    return out[::-1]

def cut(img): h, w = img.shape; return img.reshape(h // 8, 8, w // 8, 8).swapaxes(1, 2).reshape(-1, 8, 8).astype(np.uint8)

def rings(ph):
    y, x = np.indices((224, 256)); r = np.hypot((x - 127.5) * 1.25, (y - 111.5) * 200 / 224); p = ph(r); half = np.maximum(.5, (ph(r + .6) - ph(r - .6).clip(0)) / 2)
    two = []
    for k in (0, 1):
        v = np.zeros((224, 256), int)
        for j in range(3): v[np.abs((p - .5 - (2 * j + k) * 4 / 3 + 4) % 8 - 4) < half] = j + 1
        two.append(cut(v))
    out = np.zeros((7, 256, 8, 8), np.uint8); out[:, :128] = two[0].reshape(7, 128, 8, 8); out[:, 128:] = two[1].reshape(7, 128, 8, 8); return out

def c_div(a, b): return int(a / b)                           # as in C, towards 0

def bars(sin):
    """(original scene, frame) -> sine and size of the bars -> for each picture: centre, along, across, slide"""
    out = []; s = lambda a: int(sin[a & 1023])
    for scene, count in enumerate(BARS):
        rot, rota, rot2, vm, vma, xpos, xposa = (45, 10, 0, 50 * 64, 0, 320, 0) if scene != 1 else (50, 10, 0, 6400, 0, 320, 0)
        if scene == 2: vm = 6400
        while count > 0:
            if scene == 2 and count < 333:
                xpos = max(0, xpos - xposa // 4); xposa += xpos > 0
                if not xpos: break
            r = min(rot2, 32) if rot2 < 32 else 32; wx, wy = (c_div(s(rot2) * r, 8) + 160, c_div(s(rot2 + 256) * r, 8) + 100) if scene == 2 else (160, 100)
            if scene == 2 and rot2 >= 32: wx, wy = c_div(s(rot2), 4) + 160, c_div(s(rot2 + 256), 4) + 100
            rot2 += 17; count -= 1; z = c_div(vm, 64)
            hx, hy = c_div(s(rot) * 16 * 6, 5), s(rot + 256) * 16; vx, vy = c_div(c_div(s(rot + 256) * 6, 5) * z, 100), c_div(s(rot + 512) * z, 100)
            out.append((scene, wx, wy, hx, hy, vx, vy, 320 - xpos))
            step = 64 if scene == 0 else 1
            if scene == 0: rot += 2
            else: rot += rota // 10; rota += 1
            vm += vma * step; low = 25 * 64 if scene == 0 else 0
            if vm < low: vm -= vma * step; vma = -vma
            vma -= 1
    return out

def layer(b):
    """Bars of a picture -> by columns?, half a period, place of the first line in the strip, its change in each line"""
    _, wx, wy, hx, hy, vx, vy, _ = b; h, v, c = (hx * .2, hy * .28), (vx / 16 * .2, vy / 16 * .28), (wx * .2, wy * .28)
    d = abs(v[0] * h[1] - v[1] * h[0]); across = abs(h[0]) > abs(h[1])
    if across: h, c = h[::-1], c[::-1]
    slope = h[0] / h[1]; half = 2 * d / abs(h[1]); return across, half, 64 + 10.5 * half - c[0] + (c[1] - .5) * slope + .5, -slope

def pack(b):
    across, half, q, s = layer(b); f = lambda v, n: int(np.floor(v * n + .5))
    slide = min(32, (b[7] + 5) // 10)
    return struct.pack('<BHhBbBb', across << 7 | (b[0] == 2) << 6 | slide, f(half, 64), f(q, 256) >> 8, f(q, 256) & 255, f(s, 256) >> 8, f(s, 256) & 255, 0)[:LUMP]

def near(c, ids): return int(np.array(ids)[err(np.array(c, float).clip(0, 255), np.array(ids)).argmin()])

TROLL = 0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x0C, 0x10, 0x11, 0x12, 0x16, 0x17, 0x21, 0x22, 0x26, 0x27, 0x30, 0x32, 0x36, 0x37
HEAD = np.s_[:6, 13:20]                                      # squares of the head: 35 points wide, where the usual mixes hide eyes and mouth
def drawn(tone, ids, gain, mix):
    """The skin as a drawing: what differs from its surroundings is made stronger, and only two near colours meet, `mix` = how much. Dots only where the shade is soft"""
    k = np.exp(-np.arange(-10, 11) ** 2 / 18.); k /= k.sum(); mean = tone
    for ax in (0, 1): mean = np.apply_along_axis(lambda v: np.convolve(np.pad(v, 10, 'edge'), k, 'valid'), ax, mean)
    v, steps = mean + gain * (tone - mean), SEEN[ids][:, 0]; low = np.clip(np.searchsorted(steps, v, 'right') - 1, 0, len(ids) - 2)
    return low + ((v - steps[low]) / (steps[low + 1] - steps[low]) > .5 + (np.tile(THRESHOLD, (30, 32)) - .5) * mix)

def troll(path):
    d = open(path, 'rb').read(); _, w, h, colours, add = struct.unpack_from('<5h', d); pal = np.frombuffer(d, np.uint8, colours * 3, 16).reshape(-1, 3).astype(int) * 255 // 63
    out, p = np.zeros((h, w), np.uint8), add * 16
    for y in range(h):
        n = struct.unpack_from('<h', d, p)[0]; p += 2; end, x = p + n, 0
        while p < end:
            c = d[p]; p += 1
            if c & 128: out[y, x:x+(c & 127)] = d[p]; x += c & 127; p += 1
            else: out[y, x] = c; x += 1
    im = resize(pal[out], 256, 240); t = squares(im); lit = t.max((1, 2)) > 6; lab = np.zeros(960, int)
    _, lab[lit], pal = choose(t[lit], TROLL, .15, fixed=((0x00, 0x04, 0x22),), tint=.1)      # that one is for the sky, from violet to blue
    # the head all with the colours of the skin, but for the squares that are mostly something else, then the skin drawn again
    skin = (im[..., 0] > im[..., 2] * 1.35) & (im.max(2) > 30); share = squares(skin[..., None]).mean((1, 2)).reshape(30, 32); brown = int((USED[pal] == 0x37).any(1).argmax())
    lab = lab.reshape(30, 32); lab[HEAD][share[HEAD] > np.where(np.arange(6) < 2, .2, .6)[:, None]] = brown
    pix = join(dither(t, lab.ravel(), pal, price=.15, tint=.1)[..., None], 32)[..., 0]; big = lab.repeat(8, 0).repeat(8, 1); head = np.zeros((30, 32), bool); head[HEAD] = True; head = head.repeat(8, 0).repeat(8, 1)
    tone = seen(eye(im))[..., 0]; pix[head & (big == brown)] = 0
    for where, gain, mix in (~head, 1.6, .9), (head, 2.5, .3): m = skin & where & (big == brown); pix[m] = drawn(tone, pal[brown], gain, mix)[m]
    for p in range(4):                                       # ears and edges of the head in the other squares: black and brown, no grey
        q = np.where(USED[pal[p]] == 0x17)[0]
        if p != brown and len(q): m = skin & head & (big == p); pix[m] = drawn(tone, pal[p][[0, q[0]]], 2.5, .3)[m] * q[0]
    lab = lab.ravel(); pix = squares(pix[..., None]).reshape(960, 8, 8).astype(np.uint8); pal = USED[pal]
    chrs = np.zeros((4, 256, 8, 8), np.uint8); i = np.arange(960); chrs[i // 255, i % 255] = pix
    # for the fake crash that follows, in the free space of the fourth: the first line of a tile, from point e on or up to 7-e; a dot
    for e in range(8): chrs[3, 224 + e, 0, e:] = 1; chrs[3, 232 + e, 0, :8 - e] = 1
    chrs[3, 240, 0, 0] = 1
    return chrs, bytes(int(lab[k]) << 6 | CHR + 9 + k // 255 for k in i), pal

def slide_in():
    """Scroll of the troll and step of its flash in each NES frame"""
    x, a, out = 0, 0, []; sin = lambda n: int(round(256 * np.sin(n * np.pi / 512)))
    while x < 320: x += a // 4; a += x <= 320; x = min(x, 320); out.append((x, 99))
    r, p = 0, 8
    for c in range(50): p = 1024 if p > 1023 else p * 5 // 4; out.append((320 + c_div(sin(r & 1023), p), c)); r += p + 100
    n = [min(len(out) - 1, round(i * HZ / FPS)) for i in range(int(len(out) * FPS / HZ))] + [len(out) - 1]
    return [(int(np.floor((out[i][0] - 320) * .8 + .5)) & 511, out[i][1]) for i in n]

def tables(src):
    line = lambda n, v: f'{n}: .byte ' + ', '.join(str(int(x) & 255) for x in v) + '\n'; s = '; made by tools/techno.py\n'
    list_ = bars(numbers(src, 'koe_sin1024')); n = int(len(list_) * FPS / HZ / 2)
    s += f'BAR_PICTURES = {n}\nAW = {AW}\nBW = {BW}\nBH = {BH}\nFIRST_CHR = {CHR}\nLUMP = {LUMP}\nRING_FRAMES = {RING_FRAMES}\nCROSSINGS = {CROSSINGS}\n'
    grid = [window(k) for k in range(256)]
    s += line('sin_x', [a for a, _ in grid]) + line('sin_y', [b for _, b in grid])
    s += line('wave_step', wave_step()) + line('cross_start', [v >> k & 255 for v in START for k in (0, 8)])
    s += line('mul_lo', [k * BW for k in range(BH)]) + line('mul_hi', [k * BW >> 8 for k in range(BH)]) + line('awide_lo', [k * AW for k in range(36)]) + line('awide_hi', [k * AW >> 8 for k in range(36)])
    block = [(k // 3, 0xA000 + k % 3 * BW * BH) for k in range(8)]; s += line('block_bank', [a for a, _ in block]) + line('block_lo', [a for _, a in block]) + line('block_hi', [a >> 8 for _, a in block])
    # palettes. The rings alone: (0, 120, 160), from black to its colour, then all goes to white
    ring_ids, grey = [0x0F, 0x0C, 0x1C, 0x2C, 0x3C, 0x30], [0x0F, 0x00, 0x10, 0x30]; ring, ground = [], []
    for k in range(55):                                      # a step in 4 NES frames; the white comes in 32 original frames
        f = 2 * (k * 4 + 2) * HZ / FPS; white = max(0, f - 256) * 4; ring.append(near(np.array([0, 120, 160]) * min(1, f / 256) + white, ring_ids)); ground.append(near([white] * 3, grey))
    ring[-1] = ground[-1] = 0x30; s += line('ring_pal', ring) + line('ground_pal', ground)
    white = lambda c, f: NES[c] * (1 - f) + 255 * f; ids = [0x0F, 0x00, 0x10, 0x30, 0x31, 0x33]
    fade = lambda cs: [near(white(c, f), ids) if f < 1 else 0x30 for f in (1/8, 1/4, 3/4, 1) for c in cs]
    s += line('cross_pal', CROSS + CROSS[:1] + [CROSS[2], CROSS[1], CROSS[3]]) + line('cross_fade', fade(CROSS) + fade(CROSS[:1] + [CROSS[2], CROSS[1], CROSS[3]]))
    s += line('curtain_fade', fade([0x0F, 0x0F, 0x0F, 0x31])) + line('curtain_pal', [near(white(c, 1 - k / 7), ids) for k in range(8) for c in (0x0F, 0x31)])
    drop = [round(min(200, (k * 2 * HZ / FPS) * (k * 2 * HZ / FPS + 1) / 2) * .28) for k in range(1, 11)]; s += line('drop', drop) + f'DROPS = {len(drop)}\n'
    flash = flashes()                                        # after a beat the bars go from pink to their lilac
    for k in range(3): s += line(f'flash{k + 1}', [f[k] for f in flash])
    s += f'FLASH = {len(flash) - 1}\n'
    return s, list_, n, line
CROSS = [0x0F, 0x33, 0x0F, 0x00]                             # crossing circles: outside, lit, dark, between

def main(src, pic, out):
    np.seterr(all='ignore')
    ph = phase(src); a, b = points(ph); s, list_, n, line = tables(src)
    # tiles
    i = np.arange(256)[:, None, None]; y, x = np.indices((8, 8)); shade = SQUARES[i >> (y // 4 * 4 + x // 4 * 2) & 3, y % 4, x % 4]
    pic_chr, pic_ex, pal = troll(pic); tiles = np.concatenate([rings(ph).reshape(-1, 8, 8), learn(src, ph), shade, pic_chr.reshape(-1, 8, 8)]).astype(np.uint8)
    open(out + '.chr', 'wb').write(bits(tiles).tobytes())
    # patterns
    data = bytearray(); four = lambda f, c, s, m, *k: sum(f(c * 4 + s + j, m, *k).astype(int) << j for j in range(4))
    for shift in range(4):
        for p in (0, 1):
            c, m = np.arange(AW)[None], np.arange(AH)[:, None]; data += (four(a, c, shift, m, p) | four(a, c, shift, m + 1, p) << 4).astype(np.uint8).tobytes(); data += bytes(-len(data) % 4096)
    for k in range(8):
        v = four(b, np.arange(BW)[None], k >> 1, 45 + np.arange(BH)[:, None]) << (k & 1) * 4; data += v.astype(np.uint8).tobytes()
        if k % 3 == 2: data += bytes(-len(data) % 8192)
    open(out + '.pat', 'wb').write(data)
    # bars and troll
    lumps = b''.join(pack(list_[min(len(list_) - 1, at(k))]) for k in range(n)); assert max(layer(q)[1] for q in list_) < 13.2, max(layer(q)[1] for q in list_)
    dat = lumps + pic_ex; assert len(dat) <= 8192; open(out + '.dat', 'wb').write(dat)
    move = slide_in(); s += f'TROLL_EX = $8000 + {len(lumps)}\nMOVES = {len(move)}\n' + line('move_lo', [m for m, _ in move]) + line('move_hi', [m >> 8 for m, _ in move])
    levels, which = [45, 33, 21, 12, 6, 0], []
    for _, c in move: v = 0 if c == 99 else max(0, 45 - 3 * c); which.append(min(range(6), key=lambda k: abs(levels[k] - v)))
    s += line('move_pal', [k * 16 for k in which])
    s += line('troll_pal', [near(NES[c] + l * 4, IDS if l else [c]) if l else c for l in levels for c in pal.ravel()])
    open(out + '.inc', 'w').write(s); t = NES[pal[np.array([v >> 6 for v in pic_ex])][np.arange(960)[:, None], np.concatenate(pic_chr[:, :255])[:960].reshape(960, 64)]]
    png(out + '.png', t.reshape(30, 32, 8, 8, 3).swapaxes(1, 2).reshape(240, 256, 3))
    print(out, len(tiles) // 256, 'banks of tiles,', len(data), 'bytes of circles,', n, 'pictures of bars,', len(dat), 'bytes of data')

if __name__ == '__main__': main(*sys.argv[1:4])
