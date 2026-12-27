# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Draws part 08 again from the text and the places of the original, and compares every frame of jsnes with it. It also
measures how near the picture of each step is to the original, and how much of the text can be seen.
Usage: forest_test.py rom.nes labels.txt Forest_Data.cpp forest.npz [first frame to look at]"""
import subprocess, sys
import numpy as np
from forest import BANK, FPS, HZ, PAL, Forest, fades
from fidelity import cielab, errors, light
from img2nes import NES, resize

D = np.load(sys.argv[4]); F = Forest(sys.argv[3]); FADES = np.array(fades()); TABLES = D['tables'].reshape(-1, 64)
def points(step):
    """Colour 0-15 of each point: the squares look at their points of the text"""
    seen = np.append(F.window(step).ravel() > 0, False); a = D['attr'].copy()
    for p, table, look in zip(D['moving'], TABLES, D['points']):
        k = 0
        for q in look[look >= 0]: k = 2 * k + int(seen[q])
        a[p] = table[k]
    t = D['chr'][(a & 63) - BANK, D['name']] + (a >> 6 << 2)[:, None, None]; return t.reshape(30, 32, 8, 8).swapaxes(1, 2).reshape(240, 256)
RGB = np.round(F.pal * 255 / 63); mean = lambda a: light(a).reshape(1, 60, 4, 64, 4, 3).mean((2, 4)); old = lambda a: mean(resize(RGB[a], 256, 240))
def alike(p, step):
    """How far the squares of 4x4 points are from the original, as tools/fidelity.py measures it: light, colour, shape. Then, of the squares that the
    text changes, how many are more like the original with the text than without it"""
    now, text, clean = mean(NES[PAL.ravel()[p]]), old(F.picture(step)), old(F.back); far = lambda a, b: ((cielab(a) - cielab(b)) ** 2).sum(-1) ** .5
    m = far(text, clean) > 15; return *errors(text, now), (far(now, text) < far(now, clean))[m].mean() if m.any() else 1

if __name__ == '__main__':
    np.seterr(all='ignore')                                  # numpy warns for nothing in its products on some computers
    first = int(sys.argv[5]) if len(sys.argv) > 5 else 0
    run = subprocess.Popen(['node', '--no-warnings', 'tools/frames.mjs', *sys.argv[1:3], str(first + 2300), str(first)], stdout=subprocess.PIPE)
    size, f, bad, latest, colours, seen, fade, marks, drawn, late, last, good = 27 + 61440, first, {}, 0, {}, 0, 0, {}, None, 0, 0, []
    while len(b := run.stdout.read(size)) == size:
        f += 1; b = np.frombuffer(b, np.uint8); now = int(b[25]) + 256 * int(b[26]); place = '%02X:%d' % (b[3], b[4])
        if b[3] < 0x2A: continue                                                  # still black, part 07 checks its end
        s = b[27:]; latest = max(latest, int(b[22]))
        pal = [int(v) & 63 for v in b[6:22]]
        while fade < 15 and pal != FADES[fade].tolist(): fade += 1; marks[fade] = (f, place)
        if now and 'text' not in marks: marks['text'] = (f, place)
        if fade == 15 and marks[15][0] + 6 < f: break                         # then part 09 starts
        if fade < 15 and 'text' in marks: late = max(late, abs(now - 1 - (f - marks['text'][0]) * HZ / FPS / 3))       # the original moves in each third frame
        if (now, fade) != drawn:
            if not drawn or drawn[0] != now: p = points(now); good.append(alike(p, now))
            drawn = now, fade; last = max(last, now); want = FADES[fade][p].ravel()
        wrong = 0
        for c in np.unique(want):
            v, n = np.unique(s[want == c], return_counts=True); m = colours.setdefault(int(c), int(v[n.argmax()])); wrong += int(n[v != m].sum())
        if wrong and len(bad) < 12: print('frame', f, 'step', now, 'palette', fade, 'wrong pixels', wrong)
        if wrong: bad[f] = wrong
        seen += 1
    run.stdout.close(); run.terminate(); good = np.array(good)
    print(f'{seen} frames, {len(bad)} wrong; {last} steps, at most {late:.1f} from the time of the original; leaves {marks.get(1)}, ground {marks.get(6)}, text {marks.get("text")}, '
          f'end {marks.get(11)} to {marks.get(15)}; video writes end at line {latest} of 20; {len(colours)} colours')
    print('from the original: light %.2f (worst step %.2f), colour %.2f (%.2f), shape %.3f (%.3f)' % tuple(v for k in range(3) for v in (good[:, k].mean(), good[:, k].max())) + f'; {good[5:, 3].mean():.1%} of the text is there (worst {good[5:, 3].min():.1%})')
    ok = marks.get(15) and marks[1][1][:3] == '2A:' and marks['text'][1] == '2A:32' and marks[11][1] in ('2D:53', '2D:54') and marks[15][1][:3] == '2D:'
    sys.exit(bool(bad or not ok or late > 1.2 or latest > 19 or len(set(colours.values())) != len(colours) or (good[:, :3].max(0) > (4.5, 8, .2)).any() or good[5:, 3].mean() < .95))
