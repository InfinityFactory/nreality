# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Draws part 17 again: pictures, texts and places of tools/credits.py, and compares every frame of jsnes with it, and the times.
Usage: credits_test.py rom.nes labels.txt credits.npz [first frame [folder for a picture of each screen]]"""
import sys
import numpy as np
from credits import GREY, LONG
from end import join
from end_test import Check
from img2nes import NES, png

D = np.load(sys.argv[3]); WAY = D['way']; COUNT = len(D['pix'])
def screen(n):
    """Colours of the picture and of the text of a screen, each on its black half of the television"""
    pic = np.full((120, 512), 15); pic[:, 320:448] = join(D['pal'][n][D['lab'][n][:, None], D['pix'][n]], 16); text = np.full((120, 256), 15)
    for k, t in enumerate(D['lines'][n]):
        if t < 0: continue
        g = D['text%d' % t]; y, x = 8 + 24 * k, D['x'][t] * 8; text[y:y + 24, x:x + g.shape[1]] = np.array(GREY)[g]
    return pic, text
def points(both, frame):
    scroll, split = WAY[frame]; out = np.full((240, 256), 15); out[:120] = both[0][:, (np.arange(256) + scroll) % 512]; out[split:] = both[1][:240 - split]; return out

if __name__ == '__main__':
    c = Check(int(sys.argv[4]) if len(sys.argv) > 4 else 0, 8000); folder = sys.argv[5] if len(sys.argv) > 5 else ''; last, still, begins, music = 0, 0, [], 'part5' not in sys.argv[1]
    before = None
    for now, pal in c:
        if not c.marks:                                      # the first frame of the first screen that shows
            if before == 0 and now == 1 and pal[:4] == GREY: c.mark('first screen')
            else: before = now; continue
        if now == last: still += 1
        else: still = 0
        if still > 3 or 'end' in c.marks and now != last: break                      # part 18 begins
        n, k = divmod(now - 1, LONG - 2); why = '' if still or now == last + 1 else f' {now} after {last}'
        if now != last and k == 0: both = screen(n); begins.append(c.f)
        if n == COUNT - 1 and k == 0: c.mark('last screen')
        if still and k != LONG - 3: why += ' late'
        if still and now == COUNT * (LONG - 2): c.mark('end')
        c.frame(points(both, k + 2) if not still else np.full((240, 256), 15), why); last = now
        if folder and k == 150: got = {v: NES[i] for i, v in c.colours.items()}; png(f'{folder}/credits{n:02d}.png', np.array([got.get(i, (255, 0, 255)) for i in range(256)])[c.points])
    ok = c.end(f'; {len(begins)} screens, one each {set(np.diff(begins).tolist())} frames'); print('screens:', *begins)
    sys.exit(not (ok and 'end' in c.marks and len(begins) == COUNT and set(np.diff(begins)) == {LONG} and (not music or c.marks['end'][1][:3] == '2B:')))
