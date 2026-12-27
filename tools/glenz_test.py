# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Draws part 04 again from its data and compares every frame of jsnes with it.
Usage: glenz_test.py rom.nes labels.txt"""
import subprocess, sys
import numpy as np

d = np.load('build/glenz.npz'); shapes, name, pick, wait, pal = d['shapes'], d['name'], d['pick'], d['wait'], d['pal'][d['group']]
run = subprocess.Popen(['node', '--no-warnings', 'tools/frames.mjs', *sys.argv[1:3], '8500', '5300'], stdout=subprocess.PIPE)
size, last, f, bad, checked, latest, lasts, start, colours, black = 27 + 61440, 0, 0, 0, 0, 0, np.zeros(len(wait) + 1, int), None, {}, None
while len(b := run.stdout.read(size)) == size:
    f += 1; b = np.frombuffer(b, np.uint8); now = int(b[25]) + 256 * int(b[26]) if f > 20 else 0; s, last = last, now
    if now == 1 and start is None: start = (int(b[3]), int(b[4]))
    if not s: black = b[27:]; continue
    if now < s: break                                       # the next part
    lasts[s] += 1; checked += 1; latest = max(latest, int(b[22])); q = np.zeros((240, 256), int)
    q[8:232] = (shapes[name[s-1]] + 4 * pick[s-1][:, None]).reshape(28, 32, 8, 8).swapaxes(1, 2).reshape(224, 256)
    want = np.where(q % 4, pal[s-1][q], 0x0F).ravel(); screen = b[27:]; wrong = 0
    for c in np.unique(want):
        v, n = np.unique(screen[want == c], return_counts=True); m = colours.setdefault(int(c), int(v[n.argmax()])); wrong += int(n[v != m].sum())
    wrong += (b[6:22] != pal[s-1]).sum(); bad += wrong > 0
    if wrong and bad < 6: print('frame', f, 'picture', s - 1, 'wrong pixels', wrong)
run.stdout.close(); run.terminate()
late = [i for i in range(1, len(wait)) if lasts[i] != wait[i]]
print(f'{checked} frames, {bad} wrong; {(lasts > 0).sum()} of {len(wait)} pictures, {len(late)} with the wrong duration {late[:8]}; starts at order {start[0]:02X} row {start[1]:02X}; video writes end at line {latest} of 20')
sys.exit(bool(start[0] != 2 or not 0x39 <= start[1] <= 0x3C or bad or late or not lasts[1:].all() or latest > 19 or len(set(colours.values())) < len(colours) or len(np.unique(black)) > 1))
