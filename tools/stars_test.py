# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Starts part 19 with SELECT, draws it again with the arithmetic of tools/stars.py, and compares every frame of jsnes with it.
Then it compares the ROM with the frames of the original: how the stars move and how bright they are, the text and its times. At the end START must bring back the opening.
Usage: stars_test.py rom.nes labels.txt build/scenes DDStars_Data.cpp [frame when START goes down]"""
import os, subprocess, sys
import numpy as np
from end import fade
from end_test import Check
from img2nes import resize
from stars import FADE, FADE_STEP, INK, RISE, STARS, STEPS, WAIT, Stars, texts

TOP, WINDOW, HZ = 28, 40, 60.0988 / 70                       # first line of the picture; of the text in it; frames of the NES for one of the original
BACK = int(sys.argv[5]) if len(sys.argv) > 5 else 5000        # frame when START goes down

def squares(names):
    """The points of 22 x 32 names, 0-3"""
    out = np.zeros((176, 256), int); r, c = np.where(names >= 64); v = names[r, c].astype(int); y = v >> 3 & 7; out[r * 8 + np.where(r < 11, 7 - y, y), c * 8 + (v & 7)] = v >> 6; return out
def when():
    """Step of the text -> frame, for the four moves"""
    out = []
    for i, f in enumerate(RISE):
        for s in range(STEPS): out.append((f, i // 2, s + 1 if i % 2 == 0 else STEPS - 1 - s)); f += WAIT[s % 3]
    return out

def original():
    """One frame in two of the original: its stars, 200 x 320, and its text, 200 x 320 (it draws them on alternate lines)"""
    p = subprocess.Popen([sys.argv[3], 'stars'], stdout=subprocess.PIPE); size = 1024 + 320 * 400
    while len(b := p.stdout.read(size)) == size: a = np.frombuffer(b[1024:], np.uint8).reshape(400, 320); yield a[::2] & 3, np.maximum(a[1::2].astype(int) - 4, 0)
def growth(a, b, seconds):
    """How fast the stars of each light go away from the middle, in parts of their distance: each star of the upper half and the nearest one a bit further on the same line"""
    out = [[], [], []]; h, w = a.shape
    pts = [[(x - w / 2 + .5, y - h / 2 + .5, p[y, x]) for y, x in zip(*np.where(p[:h // 2]))] for p in (a, b)]; q = np.array(pts[1]).reshape(-1, 3)
    for x, y, v in pts[0]:
        r = np.hypot(x, y); along = (q[:, 0] * x + q[:, 1] * y) / r - r; aside = abs(q[:, 0] * y - q[:, 1] * x) / r
        m = (aside < 1) & (along > -.5) & (along < r * .2)
        if r > w / 4 and m.any(): out[int(v) - 1].append(along[m].min() / r / seconds)
    return out

def picture_change(hold, press, start, count):
    """Frames of the ROM from the first one that is not of one colour, after `start`; the last value: where it is"""
    os.environ.update(HOLD=hold, PRESS=press); c, out, at = Check(start, count), [], 0
    for now, pal in c:
        flat = c.points.min() == c.points.max(); at = at or (0 if flat else c.f)
        if at: out.append(c.points.copy())
    c.run.stdout.close(); c.run.wait(); return out, at
def same(a, b):
    """Frames that differ. Each run numbers its colours in its own way"""
    name, bad = {}, 0
    for p, q in zip(a, b):
        pair = np.unique(p.astype(int).ravel() << 8 | q.ravel()); bad += any(name.setdefault(v >> 8, v & 255) != v & 255 for v in pair.tolist())
    return bad + (len(set(name.values())) != len(name))

def main():
    os.environ.update(HOLD='select', PRESS=f'start:{BACK}'); c = Check(0, BACK + 600); T = texts(sys.argv[4]); sim = Stars(); ring = []; flips = when(); shown = (0, 0); first = None
    light = fade(np.array(STARS), 0., FADE); rom, pairs, high, still = [], {}, [], {}
    for now, pal in c:
        if first is None:
            if now != 1: continue
            first = c.f; c.mark('stars')
        if c.f > BACK: break
        f = c.f - first                                      # the picture sent with number f
        while sim.now <= f - 1: sim.frame()                  # what the program has done when it goes
        while flips and flips[0][0] <= f: _, t, s = flips.pop(0); shown = t, s; c.mark(f'text {t + 1}: {"in" if s in (1, STEPS - 1) and len(flips) % (2 * STEPS) >= STEPS else "out"}') if s in (1, STEPS - 1) else 0
        n = sim.names(f).copy(); want = np.full((240, 256), 0x0F); k = min(max(f, 0) // FADE_STEP, FADE); p = squares(n); a, b = np.array(light[k]), np.array(INK); im = a[p]; t, s = shown
        if s:
            lines = np.zeros((104, 256), int); lines[104 - 4 * s:] = T[t][:4 * s]; q = lines.reshape(13, 8, 32, 8).any((1, 3)).repeat(8, 0).repeat(8, 1); w = im[WINDOW:WINDOW + 104]; w[q] = b[lines[q]]
        want[TOP:TOP + 176] = im; c.frame(want, '' if pal[:4] == light[k].tolist() and pal[4:8] == INK and now == f + 1 & 0xFFFF else f' frame {now} palette {pal[:8]}'); rom.append((p > 0).sum())
        # what the comparison with the original needs comes from the frames of the ROM, not from the drawing
        see = c.points[TOP:TOP + 176]; code = c.colours
        if 60 < f < 330 and f % 20 < 3: pairs[f] = sum(i * (see == code.get(STARS[i], -1)) for i in (1, 2, 3))
        ink = sum(i * (see == code.get(INK[i], -1)) for i in (1, 2, 3)); y = np.where(ink.any(1))[0]; high.append(y[0] if len(y) else 176)
        if s == STEPS: still[t] = ink
    ok = c.end(f'; stars in the last picture {rom[-1]}, at most {sim.most} steps in a frame'); mine, his, late, like, count, prev = [[], [], []], [[], [], []], [], [], [], None
    for f in pairs:
        if f % 20 == 0 and f + 2 in pairs: mine = [a + b for a, b in zip(mine, growth(pairs[f], pairs[f + 2], 2 / 60.0988))]
    for i, (star, ink) in enumerate(original()):
        f = int(i * 2 * HZ)
        if f >= len(high): break
        if 40 <= i < 190 and i % 10 < 2:
            if i % 10: his = [a + b for a, b in zip(his, growth(prev, star, 2 / 70))]
            prev = star
        if i % 150 == 0: count.append(f'{(star > 0).sum()}/{rom[f]}')
        y = np.where(ink.any(1))[0]; a, b = y[0] if len(y) else 147, min(high[f], 137) + 10     # lines from the final place, which is 10 lower there
        if len(y) or high[f] < 176: late.append(b - a)
        if i in (1000, 2000): t = i // 1000 - 1; p = resize(ink[52 - 2:52 - 2 + 104, :, None] / 3., 240, 104)[..., 0]; q = still[t][WINDOW:WINDOW + 104, 8:248] / 3.; like.append(max(np.corrcoef(np.roll(p, d, 0).ravel(), q.ravel())[0, 1] for d in range(-14, 15)))
    a, b = [[float(np.median(v)) for v in w] for w in (mine, his)]
    print('speed of the stars, by light, in the ROM and in the original:', *[f'{x:.2f}/{y:.2f}' for x, y in zip(a, b)], '; stars every 300 frames, original/ROM:', *count)
    print(f'texts like the original: {like[0]:.2f} {like[1]:.2f}; their first line is {min(late):+d} to {max(late):+d} lines from its place of that moment')
    first_text, power = picture_change('', '', 10, 1923); after, back = picture_change('select', f'start:{BACK}', BACK + 5, 1923); lost = same(first_text, after)
    print(f'START: the opening shows {back - BACK} frames later, {power} from a normal power on; {lost} of {min(len(first_text), len(after))} frames differ')
    sys.exit(not (ok and not lost and len(first_text) > 400 and min(like) > .9 and max(map(abs, late)) < 10 and all(abs(x / y - 1) < .25 for x, y in zip(a, b))))

if __name__ == '__main__': main()
