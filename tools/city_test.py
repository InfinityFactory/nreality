# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Draws the pictures of part 15 again from the choice of tools/city.py, and compares every frame of jsnes with them; then the opening, the cues and the times.
Usage: city_test.py rom.nes labels.txt city.npz [first frame]   (part5.nes has no music: then the cues are not checked)"""
import subprocess, sys
import numpy as np
from city import FRAMES, HIGH, look

TOP, SHOWN = 40, slice(8, 232)
if __name__ == '__main__':
    D = np.load(sys.argv[3]); N = len(D['name']); first = int(sys.argv[4]) if len(sys.argv) > 4 else 0; music = 'part5' not in sys.argv[1]
    run = subprocess.Popen(['node', '--no-warnings', 'tools/frames.mjs', *sys.argv[1:3], str(first + 4500), str(first), 'raster'], stdout=subprocess.PIPE)
    size, f, bad, seen, colours, marks, shown, last, old = 27 + 61440, first, 0, 0, {}, {}, {}, 0, None
    block, band = np.zeros((240, 256), bool), np.zeros((240, 256), bool); block[:, 56:200] = True; band[TOP:TOP + HIGH] = True
    def check(want, why):
        """The picture must have these colours, each of them always the same one for jsnes"""
        for c in np.unique(want):
            v, k = np.unique(s[want == c], return_counts=True); m = colours.setdefault(int(c), int(v[k.argmax()])); wrong = int(k[v != m].sum())
            if wrong: why += f' {wrong} pixels of {c:02X}'
        return why
    while len(b := run.stdout.read(size)) == size:
        f += 1; b = np.frombuffer(b, np.uint8); now = int(b[25]) + 256 * int(b[26]); pal = [int(v) & 63 for v in b[6:22]]; s = b[27:].reshape(240, 256); why = ''
        def mark(name): marks.setdefault(name, (f, '%02X:%d' % (b[3], b[4])))
        if 'white' not in marks:                                               # the block, then the band
            if music and b[3] != 0x12: old = None; continue
            if now or pal[1] == 15 and pal[9] == 15 or pal[2] != 15: continue
        if set(pal) == {0x30} : mark('end'); why = check(np.full((240, 256), 0x30), why)
        elif not now:
            mark('white'); w = np.full((240, 256), 15); w[block & band] = pal[1]; w[block & ~band] = pal[5]; w[band & ~block] = pal[9]; why = check(w, why)
            if pal[5] == 15 and pal[9] == 0x30: mark('band')
        else:
            mark('start'); i = now - 1; shown.setdefault(i, f)
            if now != last and now != last + 1: why += f' picture {now} after {last}'
            last = now; w = np.full((240, 256), 15); want = D['pal'][i]
            if pal == want.ravel().tolist(): w[band] = look(D, i).ravel(); why = check(w, why)
            elif now == N: mark('fade')
            else: why += ' palette'
        seen += 1
        if why:
            bad += 1
            if bad < 12: print('frame', f, 'picture', now, why[:150])
        if 'end' in marks and f > marks['end'][0] + 30: break
    run.stdout.close(); run.terminate(); at = lambda name: marks.get(name, (0, '?'))
    t0 = shown.get(0, 0); late = [i for i in range(N) if shown.get(i, 0) != t0 + FRAMES * i]; print(f'{seen} frames, {bad} wrong; ' + ', '.join(f'{k} {v[0]} ({v[1]})' for k, v in marks.items()) + f'; {len(shown)} of {N} pictures, {len(late)} not at their time {late[:8]}; {len(colours)} colours')
    good = len(shown) == N and 'end' in marks and at('band')[0] - at('white')[0] in range(70, 90) and at('end')[0] - at('fade')[0] in range(8, 16) and at('fade')[0] - t0 == FRAMES * N
    sys.exit(bool(bad or late or not good or (music and (at('white')[1][:3] != '12:' or at('start')[1] != '13:0' or at('end')[1][:3] != '19:')) or len(set(colours.values())) != len(colours)))
