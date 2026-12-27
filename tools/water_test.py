# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Draws part 12 again from the texture of the sword and the places where each square looks (tools/water.py), and compares every frame of jsnes with it, the cues and the speed.
Usage: water_test.py rom.nes labels.txt water.npz [first frame]   (part5.nes has no music: then the cues are not checked)"""
import subprocess, sys
import numpy as np
from water import BANK, BROWN, COOL, FPS, HZ, NEAR, STEPS, TOP, fades

D = np.load(sys.argv[3]) if __name__ == '__main__' else None; FADES = [fades(t) for t in range(3)]
time = lambda step: (step >= COOL) + (step >= BROWN)
def points(step, d=None):
    """Colour 0-15 of each point of the screen; the empty lines have colour 0"""
    d = d or D; name, attr = d['name'].copy(), d['attr'].copy(); row, col = d['look'][..., 0], d['look'][..., 1]; v = np.where(row < 0, 0, d['texture'][row, col.clip(NEAR) + max(step, 1) - 1]); shade = v % 7
    low = shade[:, 2] * 7 + shade[:, 3]; n = d['lname'][low] + shade[:, 0] * 7 + shade[:, 1]; on = n > 0; at = d['ids'][on]; name[at] = n[on]; attr[at] = (v[:, 4] // 7 + 1 << 6 | d['lbank'][low] + BANK)[on]
    t = d['chr'][(attr & 63) - BANK, name] + (attr >> 6 << 2)[:, None, None]; s = np.zeros((240, 256), int); s[TOP * 8:TOP * 8 + 200] = t.reshape(-1, 32, 8, 8).swapaxes(1, 2).reshape(200, 256); return s

if __name__ == '__main__':
    first = int(sys.argv[4]) if len(sys.argv) > 4 else 0; music = 'part5' not in sys.argv[1]
    run = subprocess.Popen(['node', '--no-warnings', 'tools/frames.mjs', *sys.argv[1:3], str(first + 2700), str(first)], stdout=subprocess.PIPE)
    size, f, seen, bad, latest, late, last, black, level, colours, marks, shown = 27 + 61440, first, 0, 0, 0, 0, 0, 0, 0, {}, {}, None
    while len(b := run.stdout.read(size)) == size:
        f += 1; b = np.frombuffer(b, np.uint8); now = int(b[25]) + 256 * int(b[26]); pal = [int(v) & 63 for v in b[6:22]]; s = b[27:].reshape(240, 256); why = ''
        def mark(name): marks.setdefault(name, (f, '%02X:%d' % (b[3], b[4])))
        t = time(now) * ('full' in marks)
        if not marks and (pal != FADES[0][1] or (music and b[3] < 0x58)): continue                    # the black of the part before
        mark('light'); seen += 1; latest = max(latest, int(b[22])); out = now > STEPS // 2 and 'full' in marks
        if pal == FADES[0][5] and not out: mark('full')
        if pal != FADES[t][level]:                                                                    # one level at a time, up and then down
            level += -1 if out else 1
            if not 0 <= level <= 5 or pal != FADES[t][level]: why += ' palette'; level = min(max(level, 0), 5)
            elif out: mark('dark'); level == 0 and mark('black')
        if now and now != last: mark('sword')
        if now not in (last, last + 1) and level: why += f' step {now} after {last}'
        if now == STEPS - 1: mark('last step')
        if now and now < STEPS - 1 and level: late = max(late, abs(now - 1 - (f - marks['sword'][0]) * HZ / FPS / 3))   # the original moves in each third frame
        if level == 0: black += 1
        elif shown != now: shown = now; screen = points(now)
        last = now if level else last; want = np.array(pal)[screen]
        for c in np.unique(want):
            v, n = np.unique(s[want == c], return_counts=True); m = colours.setdefault(int(c), int(v[n.argmax()])); wrong = int(n[v != m].sum())
            if wrong: why += f' {wrong} pixels of {c:02X}'
        if why:
            bad += 1
            if bad < 12: print('frame', f, 'step', now, why[:150])
        if black > 4: break
    run.stdout.close(); run.terminate()
    print(f'{seen} frames, {bad} wrong; ' + ', '.join(f'{k} {v[0]} ({v[1]})' for k, v in marks.items()) + f'; {last} steps, at most {late:.1f} from the time of the original; video writes end at line {latest} of 20; {len(colours)} colours')
    at = lambda name: marks[name][1]
    ok = {'light', 'full', 'sword', 'dark', 'black'} <= set(marks) and (not music or at('light')[:3] == '58:' and at('sword') in ('59:16', '59:17') and at('dark') in ('5B:53', '5B:54', '5B:55'))
    sys.exit(bool(bad or not ok or late > 1.2 or latest > 19 or len(set(colours.values())) != len(colours)))
