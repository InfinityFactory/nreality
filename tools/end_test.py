# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Draws part 16 again from its tiles and colours (tools/end.py), and compares every frame of jsnes with it, the cues and the times.
Usage: end_test.py rom.nes labels.txt end.npz [first frame]   (part5.nes has no music: then the cues are not checked)"""
import subprocess, sys
import numpy as np
from end import BLACK, WHITE, fade, join

STEP = 7
class Check:
    """Frames of jsnes from `first` on, and what is wrong in them. Its colours are numbers: each must always be the same colour of the NES"""
    def __init__(self, first, count):
        self.run = subprocess.Popen(['node', '--no-warnings', 'tools/frames.mjs', *sys.argv[1:3], str(first + count), str(first), 'raster'], stdout=subprocess.PIPE)
        self.f, self.seen, self.bad, self.latest, self.colours, self.marks, self.rgb = first, 0, 0, 0, {}, {}, None
    def __iter__(self):
        size = 27 + 61440
        while len(b := self.run.stdout.read(size)) == size:
            self.f += 1; b = np.frombuffer(b, np.uint8); self.head, self.points = b, b[27:].reshape(240, 256); yield int(b[25]) + 256 * int(b[26]), [int(v) & 63 for v in b[6:22]]
        self.run.stdout.close()
    def mark(self, name): self.marks.setdefault(name, (self.f, '%02X:%d' % (self.head[3], self.head[4])))
    def frame(self, want, why=''):
        """want: 240 x 256 colours of the NES"""
        self.seen += 1; self.latest = max(self.latest, int(self.head[22]))
        for c in np.unique(want):
            v, k = np.unique(self.points[want == c], return_counts=True); m = self.colours.setdefault(int(c), int(v[k.argmax()])); wrong = int(k[v != m].sum())
            if wrong: why += f' {wrong} pixels of {c:02X}'
        if why:
            self.bad += 1
            if self.bad < 12: print('frame', self.f, why[:150])
    def end(self, more=''):
        """True if all is well"""
        self.run.stdout.close(); self.run.terminate()
        print(f'{self.seen} frames, {self.bad} wrong; ' + ', '.join(f'{k} {v[0]} ({v[1]})' for k, v in self.marks.items()) + f'; video writes end at line {self.latest} of 20; {len(self.colours)} colours{more}')
        return not self.bad and self.latest < 20 and len(set(self.colours.values())) == len(self.colours) and self.seen > 0

def main():
    D = np.load(sys.argv[3]); ids = D['pal'].ravel(); picture = join(D['pix'] + (D['lab'][:, None] << 2), 32)
    steps = [np.full(16, 0x30), *fade(ids, 255., WHITE)[1:], *fade(ids, 0., BLACK)[::-1][1:]]; dark = 1 + WHITE + BLACK
    c = Check(int(sys.argv[4]) if len(sys.argv) > 4 else 0, 2000); music = 'part5' not in sys.argv[1]; last, held = None, 0
    for now, pal in c:
        if not c.marks and (set(pal) != {0x30} or now != 1): continue
        if not c.marks: c.mark('white'); last = 1
        if now != last and now not in (last + 1, 0) or held > 300: c.frame(np.full((240, 256), 15), f' step {now} after {last}'); break
        if now == 0: break                                   # the credits begin
        held = 1 if now != last else held + 1; last = now; k = now if held > 1 else now - 1         # the colours come a frame after the step
        if now == 2: c.mark('picture')
        if now == 1 + WHITE: c.mark('all of it')
        if now == 2 + WHITE: c.mark('to black')
        if k == dark: c.mark('black')
        if k == dark and held > 8: break
        c.frame(steps[max(k, 1) - 1][picture], '' if pal == steps[max(k, 1) - 1].tolist() else ' palette')
    m = c.marks; ok = c.end(); at = {k: v[0] for k, v in m.items()}
    sys.exit(not (ok and 'black' in m and abs(at['all of it'] - at['white'] - 134) < 6 and abs(at['black'] - at['to black'] - 50) < 6 and (not music or m['to black'][1] in ('1A:49', '1A:50'))))

if __name__ == '__main__': main()
