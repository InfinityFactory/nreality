# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Draws part 18 again from the rows of tools/scroller.py, and compares every frame of jsnes with it, for more than a round of the text and beyond the end of the song.
Then it compares each letter seen in the ROM with the points of the original, and when each line comes.
Usage: scroller_test.py rom.nes labels.txt scroller.npz build/scenes ENDSCROL.TXT [first frame [frames]]"""
import subprocess, sys
import numpy as np
from end_test import Check
from img2nes import resize
from scroller import LEAD, RATE, TALL, gap, lines

VISIBLE, COLOURS, HZ, LOW = 232, np.array([0x0F, 0x00, 0x10, 0x30]), 70, 51      # the original writes a line 51 lines under the last that shows
ROWS = np.load(sys.argv[3])['rows']; TEXT = lines(sys.argv[5]); ROUND = len(ROWS) * 8
PAPER = np.concatenate([np.zeros((VISIBLE + LEAD * 8, 256), np.uint8)] + [ROWS.reshape(-1, 256)] * (3 + int(sys.argv[7]) // 9000 if len(sys.argv) > 7 else 3))                          # from the first line of the first frame

def original():
    """The paper of the original: the line that comes in at the bottom of each frame"""
    p = subprocess.Popen([sys.argv[4], 'scroller'], stdout=subprocess.PIPE); size = 1024 + 640 * 350; out = []
    while len(b := p.stdout.read(size)) == size: out.append(np.frombuffer(b[-640:], np.uint8))
    return np.array(out) / 3.
def letters(a):
    """The letters of a line of text, all made 16 x 12"""
    ink = np.concatenate([[0], a.any(0), [0]]).astype(int); return [resize(a[:, b:e, None], 12, 16)[..., 0] for b, e in zip(np.where(np.diff(ink) > 0)[0], np.where(np.diff(ink) < 0)[0])]

def main():
    first, count = [int(v) for v in sys.argv[6:8]] if len(sys.argv) > 7 else (0, 9000); c = Check(first, count); begun = back = k = 0; paper = []
    for now, pal in c:
        if not begun and (now != 1 or pal[:4] != COLOURS.tolist()): continue
        if not begun: begun = 1; c.mark('start')
        top = int(k * RATE); want = np.zeros((240, 256), int); want[:VISIBLE] = PAPER[top:top + VISIBLE]; k += 1
        c.frame(COLOURS[want], '' if now == k & 0xFFFF else f' frame {now} after {k - 1}'); order = int(c.head[3])
        if order < back: c.mark('the song goes back')
        if top == ROUND + LEAD * 8 - 1: c.mark('the text is in')
        if top == ROUND + LEAD * 8 + VISIBLE: c.mark('and out')
        back = order
        if int(k * RATE) > top: paper.append(c.points[VISIBLE - 1].copy())
        if now != k & 0xFFFF: break
    ok = c.end(); light = {v: i for i, col in enumerate(COLOURS) for q, v in c.colours.items() if q == col}
    nes = np.vectorize(light.get)(np.array(paper)) / 3.; pc = original(); y, t, late, like = LOW, LEAD * 8 + 1, [], []
    for l in TEXT:                                           # y: line of the original, t: of the NES
        if isinstance(l, int): y += l; t += 8 * gap(l); continue
        if l.strip():
            a, b = letters(pc[y:y + TALL]), letters(nes[t:t + 16]); assert l.count('"') in (0, 2)
            if '"' in l: i = len(l[:l.index('"')].replace(' ', '')); j = i + len(l[l.index('"') + 1:l.rindex('"')].replace(' ', '')); b = b[:i] + b[i + 1:j + 1] + b[j + 2:]        # the original has no quotes
            if len(a) != len(b): print('the letters are not the same:', l, len(a), len(b)); ok = False
            like += [(np.corrcoef(p.ravel(), q.ravel())[0, 1] if p.std() and q.std() else 1, l) for p, q in zip(a, b)]; late.append(t / RATE / 60.0988 - y / HZ)
        y += TALL; t += 16
    like.sort(); print(f'{len(late)} lines, {len(like)} letters against the original: least alike', *[f'{v:.2f} {l!r}' for v, l in like[:2]], f'mean {np.mean([v for v, _ in like]):.2f}; they come {min(late):+.2f} to {max(late):+.2f} s from its times')
    sys.exit(not (ok and like[0][0] > .5 and max(map(abs, late)) < 1.5 and 'and out' in c.marks and 'the song goes back' in c.marks))

if __name__ == '__main__': main()
