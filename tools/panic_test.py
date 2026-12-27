# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Draws part 07 again, from the picture of the troll and the numbers of the original, and compares every frame of jsnes with it.
Usage: panic_test.py rom.nes labels.txt TROLL.UP [first frame to look at]"""
import subprocess, sys
import numpy as np
from img2nes import IDS, NES
from panic import DOT, LINE, sample, squash
from techno import near, troll

BLACK, WHITE = 0x0F, 0x30
chrs, attr, pal = troll(sys.argv[3]); PICTURE = np.concatenate(chrs[:, :255])[:960].reshape(30, 32, 8, 8).swapaxes(1, 2).reshape(240, 256)
SQUARE = np.repeat(np.repeat(np.array(list(attr)).reshape(30, 32) >> 6, 8, 0), 8, 1); COLOUR = np.where(PICTURE, SQUARE * 4 + PICTURE, 0)

def wanted():
    for h, a, back in sample(squash()):
        n = round(h * 1.2); colours = np.array([back if i % 4 == 0 else near(NES[c] * (64 - a) / 64 + 255 * a / 64, np.r_[WHITE, IDS]) for i, c in enumerate(pal.ravel())])
        out = np.full((240, 256), back); out[120 - n // 2:][:n] = colours[COLOUR[[b * (240 * 256 // n) >> 8 for b in range(n)]]]; yield 'squash', out
    for e in sample(LINE):
        e = round(e * .8)
        if e < 128: out = np.full((240, 256), BLACK); out[120, e:256 - e] = WHITE; yield 'line', out
    for b in sample(DOT):
        out = np.full((240, 256), BLACK); out[120, 128] = near([b * 4] * 3, [BLACK, 0x00, 0x10, WHITE]); yield 'dot', out
    yield 'black', np.full((240, 256), BLACK)

if __name__ == '__main__':
    first = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    run = subprocess.Popen(['node', '--no-warnings', 'tools/frames.mjs', *sys.argv[1:3], str(first + 700), str(first)], stdout=subprocess.PIPE)
    want, size, f, step, before, bad, latest, colours, begin, end = list(wanted()), 27 + 61440, first, 0, 0, {}, 0, {}, None, None
    while len(b := run.stdout.read(size)) == size:
        f += 1; b = np.frombuffer(b, np.uint8); now = int(b[25]) + 256 * int(b[26]); place = '%02X:%d' % (b[3], b[4])
        if not step:
            if before > 1000 and now == 1: step, begin = 1, (f, place)
            before = now
            if not step: continue
        else: step += 1                                                          # a new picture in each frame, no one twice
        name, w = want[min(step, len(want)) - 1]; w = w.ravel(); s = b[27:]
        wrong = 0 if now == step or name == 'black' else 1                         # then part 08 clears the step
        for c in np.unique(w):
            v, n = np.unique(s[w == c], return_counts=True); m = colours.setdefault(int(c), int(v[n.argmax()])); wrong += int(n[v != m].sum())
        if wrong and len(bad) < 12: print('frame', f, name, 'step', now, step, 'wrong pixels', wrong)
        if wrong: bad[f] = wrong
        if name != 'squash': latest = max(latest, int(b[22]))                    # the squashed ones move the video address in each line
        if step == len(want): end = (f, place); break
    run.stdout.close(); run.terminate()
    print(f'{step} frames, {len(bad)} wrong; begin {begin}, end {end}; video writes of the line end at line {latest} of 20; {len(colours)} colours')
    sys.exit(bool(bad or not end or begin[1] != '25:58' or end[1][:3] != '27:' or latest > 19 or not 1.7 < step / 60.0988 < 1.8 or len(set(colours.values())) != len(colours)))
