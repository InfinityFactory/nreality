# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Draws part 14 again from its tiles and from the lines of the original (tools/jelly.py), and compares every frame of jsnes with it, the cues and the times.
Usage: jelly_test.py rom.nes labels.txt jelly.npz [first frame]   (part5.nes has no music: then the cues are not checked)"""
import subprocess, sys
import numpy as np
from jelly import BANK, FPS, HZ, LEFT, ROWS, SHAKE, WIDE, frames

D = np.load(sys.argv[3]); PALETTE = D['pal'].tolist(); FALL, WAY = frames(); END = len(WAY) - FALL
def points(n):
    """Colour 0-15 of the screen in the frame n of the part"""
    _, s0, s1, b0, step = WAY[n]; a = D['attr']; t = D['chr'][np.minimum((a & 63) - BANK, 5), D['name'][D['show'][n]]] * (a != 63)[:, None, None] + (a >> 6 << 2)[:, None, None]
    p = t.reshape(ROWS, WIDE, 8, 8).swapaxes(1, 2).reshape(ROWS * 8, WIDE * 8); s = np.zeros((240, 256), int); l = np.arange(s0, s1); s[l, LEFT * 8:(LEFT + WIDE) * 8] = p[b0 + (l - s0) * step >> 8]; return s

if __name__ == '__main__':
    first = int(sys.argv[4]) if len(sys.argv) > 4 else 0; music = 'part5' not in sys.argv[1]
    run = subprocess.Popen(['node', '--no-warnings', 'tools/frames.mjs', *sys.argv[1:3], str(first + 1500), str(first), 'raster'], stdout=subprocess.PIPE)
    size, f, seen, bad, latest, last, black, colours, marks, stay = 27 + 61440, first, 0, 0, 0, 0, 0, {}, {}, 0
    while len(b := run.stdout.read(size)) == size:
        f += 1; b = np.frombuffer(b, np.uint8); now = int(b[25]) + 256 * int(b[26]); pal = [int(v) & 63 for v in b[6:22]]; s = b[27:].reshape(240, 256); why = ''
        def mark(name): marks.setdefault(name, (f, '%02X:%d' % (b[3], b[4])))
        if not marks and (pal != PALETTE or now != 1): continue
        seen += 1; dark = set(pal) == {0x0F}
        if dark: mark('black'); black += 1
        elif pal != PALETTE: why += ' palette'
        if not dark and now != last + 1: why += f' frame {now} after {last}'
        if black > 1: break                                                    # then the next part begins
        latest = max(latest, int(b[22])); mark('start'); last = now; n = now - 1
        if n >= FALL - 1:                                                        # the picture waits for the music, then shakes
            mark('fallen')
            if 'shake' not in marks and (s[24:224] != still).any() if n >= FALL else False: mark('shake'); stay = n - FALL
            n = n - stay if 'shake' in marks else FALL - 1
        if n == FALL - 1 and 'fallen' in marks and marks['fallen'][0] == f: still = s[24:224].copy()
        want = np.array(pal)[points(min(n, len(WAY) - 1))] if not dark else np.full((240, 256), 15)
        for c in np.unique(want):
            v, k = np.unique(s[want == c], return_counts=True); m = colours.setdefault(int(c), int(v[k.argmax()])); wrong = int(k[v != m].sum())
            if wrong: why += f' {wrong} pixels of {c:02X}'
        if why:
            bad += 1
            if bad < 12: print('frame', f, 'number', now, 'of the path', n, why[:150])
    run.stdout.close(); run.terminate(); long = marks['black'][0] - marks['shake'][0]
    print(f'{seen} frames, {bad} wrong; ' + ', '.join(f'{k} {v[0]} ({v[1]})' for k, v in marks.items()) + f'; shakes for {long} frames of {END}; video writes end at line {latest} of 20; {len(colours)} colours')
    at = lambda name: marks[name][1]
    sys.exit(bool(bad or abs(long - END) > 1 or (music and (at('start')[:3] != '60:' or at('shake') not in ('62:4', '62:5'))) or latest > 19 or len(set(colours.values())) != len(colours)))
