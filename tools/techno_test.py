# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Draws part 06 again from the data of the original, point by point, and compares every frame of jsnes with it.
Usage: techno_test.py rom.nes labels.txt techno.inc KOE_Data.cpp TROLL.UP [first frame to look at]"""
import subprocess, sys
import numpy as np
from techno import CROSS, CROSSINGS, RING_FRAMES, SQUARES, at, bars, crossing, layer, names, numbers, phase, place as centre, troll

TOP, BLACK = 7, 0x0F                                         # the pictures are 7 lines above their place in the other parts
inc = {l.split(':')[0]: [int(v) for v in l.split('.byte')[1].split(',')] for l in open(sys.argv[3]) if '.byte' in l}
const = {l.split(' = ')[0]: int(l.split(' = ')[1]) for l in open(sys.argv[3]) if ' = ' in l and '$' not in l}
PICTURES, FLASH, MOVES = const['BAR_PICTURES'], const['FLASH'], const['MOVES']
CROSS1 = RING_FRAMES + 2; CURTAIN1 = CROSS1 + CROSSINGS + 4; BARS1 = CURTAIN1 + 96; TROLL1 = BARS1 + PICTURES + 2     # first steps of the scenes
SIN = numbers(sys.argv[4], 'koe_sin1024'); RADIUS = phase(sys.argv[4])

def screen(cells, w, h, colours, back):                      # 224 lines of squares, the rest in the colour of the border
    out = np.full((240, 256), back); out[8-TOP:232-TOP] = np.array(colours)[np.repeat(np.repeat(cells, h, 0), w, 1)]; return out

yy, xx = np.indices((224, 256)); R = lambda d: RADIUS(np.hypot((xx - 127.5) * 1.25, (yy - 111.5) * 200 / 224) + d)
WIDE = np.maximum(.5, (R(.6) - RADIUS((np.hypot((xx - 127.5) * 1.25, (yy - 111.5) * 200 / 224) - .6)).clip(0)) / 2)
near = lambda place: np.abs((R(0) - .5 - place * 4 / 3 + 4) % 8 - 4) < WIDE
PLACES = [near(p) & ~np.any([near(q) for q in range(p + 2, 6, 2)] + [xx < 0], 0) for p in range(6)]        # each point is of one ring only
def alone(j):
    out = np.full((240, 256), inc['ground_pal'][j // 4]); out[8:232][PLACES[(j * 224 >> 8) % 6]] = inc['ring_pal'][j // 4]; return out

col, row = np.meshgrid(np.arange(128), np.arange(56))
_tiles = np.unpackbits(np.fromfile(sys.argv[3][:-3] + 'chr', np.uint8)[7 * 4096:8 * 4096].reshape(256, 2, 8), axis=-1).reshape(256, 2, 8, 8); TILES = _tiles[:, 0] + 2 * _tiles[:, 1]
def crossed(i, colours, back):
    """The names are those of the points, or their opposite in half of the phases, when the lit colour and the dark one change place"""
    p = centre(i)[2] >> 1; return screen(TILES[names(crossing(RADIUS, i) ^ bool(p))].swapaxes(1, 2).reshape(224, 256), 1, 1, [colours[k] for k in ((0, 2, 1, 3) if p else (0, 1, 2, 3))], back)

BARS = bars(SIN)
def one(k):
    """The 11 bars of picture k alone, 64x56 squares"""
    if k < 0: return np.zeros((56, 64), int)
    across, half, q, s = layer(BARS[min(len(BARS) - 1, at(k))]); fix = lambda v, n: int(np.floor(v * n + .5)); half, q, s = fix(half, 64), fix(q, 256), fix(s, 256)
    line, place = np.meshgrid(np.arange(64), np.arange(56)) if across else (row[:, :64], col[:, :64])
    p = (q + s * line >> 8) + place; out = np.zeros(p.shape, int)
    for i in range(11): out |= (p >= (64 * 64 + 32 + 2 * i * half >> 6)) & (p < (64 * 64 + 32 + (2 * i + 1) * half >> 6))
    return out
_ring, OLD, _at = [-1] * 7, [], 0                            # the last 7 pictures, as the ROM keeps them
for _k in range(PICTURES): _ring[_at] = _k; OLD.append((_ring[(_at + 4) % 7], _ring[(_at + 1) % 7])); _at = (_at + (5 if BARS[min(len(BARS) - 1, at(_k))][0] == 2 else 1)) % 7
def trails(k, colours):
    cells = one(k) + one(OLD[k][0]) + one(OLD[k][1]); n = min(32, (BARS[min(len(BARS) - 1, at(k))][7] + 5) // 10) * 2
    return screen(SQUARES[np.concatenate([np.zeros((56, n), int), cells[:, :64 - n]], 1)].swapaxes(1, 2).reshape(224, 256), 1, 1, [BLACK, *colours], BLACK)

height, now = [0] * 4, 0
def curtain(step):
    quarter, n = divmod(step, 24); h = [56] * quarter + [inc['drop'][min(n - 1, 19) // 2] if n else 0] + [0] * 3
    cells = np.stack([np.arange(56) >= h[x // 32] for x in range(128)], 1).astype(int)
    dark, light = (inc['curtain_fade'][(n - 20) * 4], inc['curtain_fade'][(n - 20) * 4 + 3]) if n >= 20 else inc['curtain_pal'][min(n, 7) * 2:][:2]
    return screen(cells, 2, 4, [dark, light], dark)

chrs, attr, _ = troll(sys.argv[5]); PICTURE = np.concatenate(chrs[:, :255])[:960].reshape(30, 32, 8, 8).swapaxes(1, 2).reshape(240, 256)
SQUARE = np.repeat(np.repeat(np.array(list(attr)).reshape(30, 32) >> 6, 8, 0), 8, 1); COLOUR = np.where(PICTURE, SQUARE * 4 + PICTURE, 0)
def monster(n):
    both = np.concatenate([COLOUR, COLOUR * 0], 1); s = inc['move_lo'][n] + 256 * (inc['move_hi'][n] & 1)
    return np.array(inc['troll_pal'][inc['move_pal'][n]:][:16])[np.roll(both, -s, 1)[:, :256]]

if __name__ == '__main__':
    first = int(sys.argv[6]) if len(sys.argv) > 6 else 0
    run = subprocess.Popen(['node', '--no-warnings', 'tools/frames.mjs', *sys.argv[1:3], str(first + 3700), str(first)], stdout=subprocess.PIPE)
    size, f, bad, checked, latest, setup, inside, seen, colours, lasts, starts = 27 + 61440, first, {}, 0, 0, 0, False, 0, {}, {}, {}
    rows, last, beat, tint, drawn, want, end = [], 255, 0, [], None, None, None
    while len(b := run.stdout.read(size)) == size:
        f += 1; b = np.frombuffer(b, np.uint8); now = int(b[25]) + 256 * int(b[26]); place = (int(b[3]), int(b[4])); rows.append(place[1])
        if not inside:
            inside = place[0] == 0x14 and 0 < now < 100 and seen > 100; seen = now        # the steps start again from 0
            if not inside: continue
        name = 'rings' if now < CROSS1 else 'crossing' if now < CURTAIN1 else 'curtains' if now < BARS1 else 'bars' if now < TROLL1 - 1 else 'troll'
        starts.setdefault(name, (f, '%02X:%d' % place)); lasts[now] = lasts.get(now, 0) + 1
        if now == BARS1 or 'bars' in starts and now < BARS1 + PICTURES:              # the colours follow the beats of 2 frames before
            if now == BARS1 and lasts[now] == 1: last, beat = 255, 0
            r = rows[-3]
            if r != last: last = r; beat = FLASH if r % 8 == 7 else beat
            tint = [inc[f'flash{c}'][beat] for c in (1, 2, 3)]; beat = max(0, beat - 1)
        if 'troll' in starts and now < 100: end = (f, '%02X:%d' % place); break                 # the steps of part 07
        key = (now, tuple(tint))
        if key != drawn:
            drawn, fade = key, now - CURTAIN1 + 4
            if now < CROSS1: want = alone(min(now - 1, RING_FRAMES - 1))
            elif fade < 0: want = crossed(now - CROSS1, CROSS, BLACK)
            elif fade < 4: want = crossed(CROSSINGS - 1, inc['cross_fade'][fade * 4:][:4], inc['cross_fade'][fade * 4])
            elif now < BARS1: want = curtain(now - CURTAIN1)
            elif now < BARS1 + PICTURES: want = trails(now - BARS1, tint)
            elif now < TROLL1: want = np.full((240, 256), BLACK)
            else: want = monster(min(now - TROLL1, MOVES - 1))
            want = want.ravel()
        checked += 1; s = b[27:]; wrong = 0
        if int(b[22]) > 19 and len(np.unique(s)) == 1: setup += 1                    # tiles changed behind a screen of one colour
        else: latest = max(latest, int(b[22]))
        for c in np.unique(want):
            v, n = np.unique(s[want == c], return_counts=True); m = colours.setdefault(int(c), int(v[n.argmax()])); wrong += int(n[v != m].sum())
        if wrong:
            if len(bad) < 12: print('frame', f, name, 'step', now, 'wrong pixels', wrong)
            bad[f] = wrong
    run.stdout.close(); run.terminate()
    late = [i for i in range(CROSS1, BARS1 + PICTURES) if lasts.get(i) != (2 if i < CURTAIN1 - 4 or i >= BARS1 else 1) and (i - CURTAIN1) % 24 != 23 and (i - CURTAIN1) % 24 != 19]
    print(f'{checked} frames, {len(bad)} wrong; {CROSSINGS} pictures of circles, {PICTURES} of bars, late or lost: {late[:8]}; starts {starts}, end {end}; '
          f'video writes end at line {latest} of 20, {setup} frames of setup; {len(colours)} colours')
    ok = {'rings': '14:', 'crossing': '15:', 'curtains': '18:', 'bars': '1C:', 'troll': '23:'}
    sys.exit(bool(bad or late or not end or end[1] != '25:58' or latest > 19 or setup > 3 or len(set(colours.values())) != len(colours) or any(not starts[k][1].startswith(v) for k, v in ok.items())))
