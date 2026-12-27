# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Part 07, the fake crash: the picture of the troll closes like the screen of a television that is turned off.
Usage: panic.py techno.inc output.inc   (from techno.inc: the colours of the troll)
Sizes, colours and times are those of PANIC/SHUTDOWN.C, at 70 Hz: half of the height on white, a quarter, then 32/200,
26/200... while the colours go to white, then a line that shrinks from both ends, then a dot that blinks."""
import sys
import numpy as np
from img2nes import IDS, NES
from techno import FPS, HZ, near

def squash():
    """(height out of 200, how far the colours are from white: 0-64, background) of each original frame"""
    out, a = [(100, 3, 0x30), (50, 20, 0x0F), (50, 20, 0x0F)], 32
    while a > 2: out.append((a, 63 - a, 0x0F)); a = a * 5 // 6
    return out
def sample(v): return [v[int(i * HZ / FPS)] for i in range(int(np.ceil(len(v) * FPS / HZ)))]

LINE = [max(44, 24 + 3 * k) for k in range(47)]              # left end, 0-319. The picture has 44 empty columns on each side
DOT = [int(np.cos(a / 120 * 3 * 2 * np.pi) * 31 + 32) for a in range(60)]

def main(src, out):
    line = lambda n, v: f'{n}: .byte ' + ', '.join(str(int(x) & 255) for x in v) + '\n'; s = '; made by tools/panic.py\n'
    pal = [l for l in open(src) if l.startswith('troll_pal')][0]; pal = [int(v) for v in pal.split('.byte')[1].split(',')][-16:]
    pictures = sample(squash()); high = [round(h * 1.2) for h, _, _ in pictures]; ids = np.r_[0x30, IDS]
    s += f'SQUASHES = {len(pictures)}\n' + line('sq_top', [120 - h // 2 for h in high]) + line('sq_high', high) + line('sq_lo', [240 * 256 // h for h in high]) + line('sq_hi', [240 // h for h in high])
    s += line('sq_pal', [back if i % 4 == 0 else near(NES[c] * (64 - a) / 64 + 255 * a / 64, ids) for _, a, back in pictures for i, c in enumerate(pal)])
    ends = [round(x * .8) for x in sample(LINE)]; ends = [e for e in ends if e < 128]; s += f'LINES = {len(ends)}\n' + line('line_end', ends)
    dots = [near([b * 4] * 3, [0x0F, 0x00, 0x10, 0x30]) for b in sample(DOT)]; s += f'DOTS = {len(dots)}\n' + line('dot_pal', dots)
    open(out, 'w').write(s); print(out, len(pictures), 'pictures,', len(ends), 'lines,', len(dots), 'dots')

if __name__ == '__main__': main(*sys.argv[1:3])
