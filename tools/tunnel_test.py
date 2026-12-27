# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Draws part 05 again from the data of the original, dot by dot, and compares every frame of jsnes with it.
Usage: tunnel_test.py rom.nes labels.txt Tunneli_Data.cpp [first frame to look at]"""
import subprocess, sys
import numpy as np
from tunnel import load, scale, shade, at, RINGS, PICTURES, GREYS

quarter, path = scale(*load(sys.argv[3])); circles = load(sys.argv[3])[0]
full = np.stack([quarter[..., 0] * np.sign(circles[..., 0]), quarter[..., 1] * np.sign(circles[..., 1])], -1)

def draw(f):
    """-> NES colour of each pixel of picture `f` (frame of the original)"""
    place = lambda z: path[max(0, f - 101 + z)]; age = lambda z: f - 99 + z
    centre = lambda z: np.array([64, 42]) + place(z) - place(5)
    dots = np.zeros((84, 128), bool); light = np.full((28, 32), shade(RINGS[0] + 3, age(RINGS[0]) & 8))
    for z in RINGS:
        if not 1 <= age(z) <= 958: continue
        p = full[z] + centre(z); p = p[((p >= 0) & (p < [128, 84])).all(1)]; dots[p[:, 1], p[:, 0]] = True
    for r in range(0, 28, 2):                               # by pairs of rows: another light inside some rings
        left, right = 0, 31
        for z in range(RINGS[0] + 1, RINGS[-1] + 1):
            c = centre(z); x = (c[0] + 2) // 4; y = (c[1] + 1) // 3; d = abs(r - y) - (r < y)
            if age(z) % 8 or d * 3 > edge(z)[0][-1]: continue
            w = int(round(np.interp(d * 3, *edge(z)) / 4))
            if x - w > 31: continue                         # out of the screen
            left, right = max(left, x - w), min(right, max(x + w, left - 1, x - w - 1)); light[r:r+2, left:right+1] = shade(z + 3, age(z) & 8)
    out = np.full((240, 256), 0x0F); y, x = np.where(dots)
    out[8 + np.array([1, 4, 6])[y % 3] + y // 3 * 8, x * 2] = np.array(GREYS)[light[y // 3, x // 4]]; return out
def edge(z): c = quarter[z][:17]; c = c[np.argsort(c[:, 1])]; return c[:, 1], c[:, 0]

if __name__ == '__main__':
    first = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    run = subprocess.Popen(['node', '--no-warnings', 'tools/frames.mjs', *sys.argv[1:3], str(first + 1700), str(first)], stdout=subprocess.PIPE)
    size, f, bad, checked, latest, lasts, start, colours, inside, want, end = 27 + 61440, first, 0, 0, 0, np.zeros(PICTURES + 1, int), None, {}, False, None, 0
    while len(b := run.stdout.read(size)) == size:
        f += 1; b = np.frombuffer(b, np.uint8); now = int(b[25]) + 256 * int(b[26]); s = now
        if b[3] >= 15 and now == 1 and not inside: inside, start = True, (int(b[3]), int(b[4]), f)
        if not inside or not s or s > PICTURES: continue
        if s == PICTURES and lasts[s] == 5: end = len(np.unique(b[27:])); break      # and it stays black
        if not lasts[s]: want = draw(at(s - 1)).ravel()
        lasts[s] += 1; checked += 1; latest = max(latest, int(b[22])); screen = b[27:]; wrong = 0
        for c in np.unique(want):
            v, n = np.unique(screen[want == c], return_counts=True); m = colours.setdefault(int(c), int(v[n.argmax()])); wrong += int(n[v != m].sum())
        bad += wrong > 0
        if wrong and bad < 6: print('frame', f, 'picture', s - 1, 'wrong pixels', wrong)
    run.stdout.close(); run.terminate()
    late = [i for i in range(1, PICTURES + 1) if lasts[i] != 5]
    print(f'{checked} frames, {bad} wrong; {(lasts > 0).sum()} of {PICTURES} pictures, {len(late)} not of 5 frames {late[:8]}; starts at order, row, frame {start}; video writes end at line {latest} of 20; {len(colours)} colours')
    sys.exit(bool(bad or late or not start or start[0] != 15 or start[1] > 2 or latest > 19 or len(colours) != 5 or len(set(colours.values())) < 5 or end != 1))
