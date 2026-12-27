# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Runs part 11 in jsnes and compares every frame with a drawing made here from the launches (tools/dots.py), and the music with the cues.
Usage: dots_test.py rom.nes labels.txt dots.npz [first frame]   (part5.nes has no music: then the cues are not checked; -v = frames of each picture)"""
import subprocess, sys
import numpy as np
import dots

if __name__ == '__main__':
    first = int(sys.argv[4]) if len(sys.argv) > 4 and sys.argv[4].isdigit() else 0; music = 'part5' not in sys.argv[1]
    z = np.load(sys.argv[3]); tiles = dots.banks(z['tiles']); bank, row = (np.repeat([v[i] for v in dots.LOOK], 32).reshape(25, 32) for i in (0, 1)); state = dots.Balls(); path, stays = zip(*dots.pictures()); fades = dots.fades()
    def drawing(names): return (tiles[bank, names] + 4 * row[..., None, None]).transpose(0, 2, 1, 3).reshape(200, 256)
    run = subprocess.Popen(['node', '--no-warnings', 'tools/frames.mjs', *sys.argv[1:3], str(first + 2700), str(first)], stdout=subprocess.PIPE)
    size, f, seen, bad, latest, last, shown, colours, marks, black, floor = 27 + 61440, first, 0, 0, 0, 0, {}, {}, {}, 0, False
    img = drawing(np.zeros((25, 32), int)); pal = None
    while len(b := run.stdout.read(size)) == size:
        f += 1; b = np.frombuffer(b, np.uint8); now = int(b[25]) + 256 * int(b[26]); place = '%02X:%d' % (b[3], b[4]); p, s = b[6:22].astype(int) & 63, b[27:].reshape(240, 256); why = ''
        def mark(name): marks.setdefault(name, (f, place))
        if not marks:                                                                   # from the first grey of the floor, after the black of the part before
            if (p == 0x0F).all() or now or list(p) != dots.DAWN[0][1] or (music and b[3] < 0x4B): continue
            mark('floor')
        seen += 1; latest = max(latest, int(b[22]))
        if now and now != last:
            if now != last + 1: why += f' number {now} after {last}'
            last = now; img = drawing(dots.names(z['ball'], z['shadow'], *state.step(path[now - 1]))); mark('first picture')
        if now: shown[now] = shown.get(now, 0) + 1
        elif last: mark('end'); black += 1
        want = p[img]                                                                   # the colours of each picture come a frame after it
        due = [c for t, c in fades if last and t <= path[last - 1]] or [c for t, c in dots.DAWN if t - dots.DAWN[0][0] <= f - marks['floor'][0]]; before = [c for t, c in fades if last > 1 and t <= path[last - 2]] or [dots.COLOURS]
        if list(p) != due[-1] and not (shown.get(last, 0) < 3 and list(p) == before[-1]): why += ' palette'
        if p[0] == 0x30: mark('white')
        if last > len(path) - 20 and (p == 0x0F).all(): mark('black')
        want = np.concatenate([np.full((24, 256), p[0]), want, np.full((16, 256), p[0])])
        for c in np.unique(want):
            v, n = np.unique(s[want == c], return_counts=True); m = colours.setdefault(int(c), int(v[n.argmax()])); wrong = int(n[v != m].sum())
            if wrong: why += f' {wrong} pixels of {c:02X}'
        if why:
            bad += 1
            if bad < 12: print('frame', f, place, 'picture', now, why[:150])
        if black > 5: break
    run.stdout.close(); run.terminate()
    q = [shown.get(i + 1, 0) for i in range(len(path))]; late = np.cumsum(q) - np.cumsum(stays)
    print(f'{seen} frames, {bad} wrong; ' + ', '.join(f'{k} {v[0]} ({v[1]})' for k, v in marks.items()))
    print(f'{sum(v > 0 for v in q)} pictures of {len(path)}, by frames {np.bincount(q)}, at most {late.max()} frames late; video writes end at line {latest} of 20; {len(colours)} colours')
    if '-v' in sys.argv: print(q)
    order = lambda name: int(marks[name][1].split(':')[0], 16)
    ok = {'floor', 'first picture', 'white', 'black', 'end'} <= set(marks) and (not music or order('first picture') == 0x4D and order('end') in (0x56, 0x58))
    sys.exit(bool(bad or not ok or latest > 19 or not all(q) or late.max() > 2 or len(set(colours.values())) != len(colours)))
