# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Draws part 13 again from the place of the camera (tools/coman.py) and compares every frame of jsnes with it, the cues and the speed.
Usage: coman_test.py rom.nes labels.txt COMAN_Data.cpp Common.cpp coman.npz [first frame]   (part5.nes has no music: then the cues are not checked)"""
import subprocess, sys
import numpy as np
from coman import BANK, COUNT, END, FIRST, FPS, HOLD, HZ, INNERS, LEAVE, LEVELS, PAL, RISE, ROWS, SKIES, TOP, Field, q, shown

D = np.load(sys.argv[5]); field = Field(*sys.argv[3:5]); PALETTE = [c for p in PAL for c in p]; SPEED = round((HZ / FPS - 1) * 256)
TABLES = (lambda a, b: D['smooth'][q(a, LEVELS), q(b, LEVELS)], lambda p, a, b: D['inner'][(p >> 1) * 16 + q(a, INNERS) * 4 + q(b, INNERS)], lambda p, a: D['skies'][p * 8 + q(a, SKIES)])
def points(n):
    """Colour 0-15 of the 120 lines of the ground, in the picture n"""
    s = field.cells([field.way[shown(n)]], TABLES)[0]; k = s[:, :-1] * 64 + s[:, 1:]; a = D['attr'][k]; t = np.where((a == 63)[..., None, None], 0, D['chr'][np.minimum((a & 63) - BANK, 3) * 256 + D['name'][k]])
    return (t + (a >> 6 << 2)[..., None, None]).swapaxes(1, 2).reshape(ROWS * 8, 256)
def heights():
    """Lines to go, in each frame from the first one"""
    rise, part, out = RISE, 0, []
    for clock in range(1, END + 20):
        if clock < LEAVE and rise or clock >= LEAVE and rise < RISE:
            part += SPEED; step = 1 + (part >> 8); part &= 255; rise = max(rise - step, 0) if clock < LEAVE else rise + step
        out.append(rise)
    return out

if __name__ == '__main__':
    first = int(sys.argv[6]) if len(sys.argv) > 6 else 0; music = 'part5' not in sys.argv[1]
    run = subprocess.Popen(['node', '--no-warnings', 'tools/frames.mjs', *sys.argv[1:3], str(first + 2700), str(first), 'ahead'], stdout=subprocess.PIPE)
    size, f, seen, bad, latest, late, last, colours, marks, rise = 27 + 61440, first, 0, 0, 0, 0, 0, {}, {}, heights()
    while len(b := run.stdout.read(size)) == size:
        f += 1; b = np.frombuffer(b, np.uint8); now = int(b[25]) + 256 * int(b[26]); pal = [int(v) & 63 for v in b[6:22]]; s = b[27:].reshape(240, 256); why = ''
        def mark(name): marks.setdefault(name, (f, '%02X:%d' % (b[3], b[4])))
        if not marks and (pal != PALETTE or now > 1 or (music and b[3] < 0x5C)): continue
        mark('light'); seen += 1; latest = max(latest, int(b[22])); clock = f - marks['light'][0]
        if set(pal) == {0x0F}:                                                                     # the end; then the next part begins
            mark('black'); bad += len(np.unique(s)) > 1; break
        if pal != PALETTE: why += ' palette'
        r = rise[min(max(clock - 1, 0), len(rise) - 1)]; screen = np.zeros((240, 256), int)
        if now not in (last, last + 1) or now > COUNT: why += f' picture {now} after {last}'
        if now and now <= COUNT:
            if now != last: ground = points(now - 1); late = max(late, abs(clock - 1 - (FIRST + HOLD * (now - 1))))
            if TOP * 8 + r < 240: screen[TOP * 8 + r:][:ROWS * 8] = ground[:240 - TOP * 8 - r]
        if now == COUNT: mark('last picture')
        if r == 0: mark('up')
        elif 'up' in marks: mark('down')
        last = now; want = np.array(pal)[screen]
        for c in np.unique(want):
            v, n = np.unique(s[want == c], return_counts=True); m = colours.setdefault(int(c), int(v[n.argmax()])); wrong = int(n[v != m].sum())
            if wrong: why += f' {wrong} pixels of {c:02X}'
        if why:
            bad += 1
            if bad < 12: print('frame', f, 'clock', clock, 'picture', now, why[:150])
    run.stdout.close(); run.terminate()
    print(f'{seen} frames, {bad} wrong; ' + ', '.join(f'{k} {v[0]} ({v[1]})' for k, v in marks.items()) + f'; {last} pictures, at most {late} frames late; video writes end at line {latest} of 20; {len(colours)} colours')
    at = lambda name: marks[name][1]
    ok = {'light', 'up', 'down', 'last picture', 'black'} <= set(marks) and (not music or at('light')[:4] == '5D:0' and at('down') in ('60:34', '60:35', '60:36') and at('black') in ('60:56', '60:57', '60:58'))
    sys.exit(bool(bad or not ok or late > 1 or latest > 19 or len(set(colours.values())) != len(colours)))
