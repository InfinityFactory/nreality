# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Data of part 19 (DDSTARS), the hidden part: a tile for each place and light of a star, the way of the stars, and the two texts.
`Stars` does what src/stars.s does, for tools/stars_test.py.
Usage: stars.py DDStars_Data.cpp output_prefix"""
import sys
import numpy as np
from end import array, bits, fade, table
from img2nes import NES, png, resize

LOOP, LIFE, PART, FAR = 54, 108, 27, 29                      # pictures in the ring; frames of a star, done in four parts; the lower half is this much ahead
BANK, TEXT = 57, 59                                          # page 0 of the CHR: upper half, lower half, then the texts
STARS, INK = [0x0F, 0x00, 0x10, 0x31], [0x0F, 0x01, 0x11, 0x21]
FADE, FADE_STEP = 4, 7
RISE = [1247, 2234, 2963, 3951]                              # frames of the first step: up and down, up and down
STEPS, WAIT = 26, [3, 3, 4]                                  # of 4 lines; frames between them
RAMP, FULL, NONE, HALF = 258, 772, 1030, 2600                # stars born for each frame: more and more, one, none, one in two, none

def ways():
    """For each frame of a star: how far it is from the middle, as a multiplier for each axis, and its light"""
    n = np.arange(LIFE); age = 255 * (1 - n / (LIFE - 1)); t = 150 + 4 * age; m = np.where(n < 2 * PART, 256, np.where(n < 3 * PART, 128, 64))
    k = [np.minimum(255, np.round(f * 2 * s / t * m)).astype(int) for f, s in ((.8, 288), (.88, 216))]; return *k, np.where(age >= 180, 1, np.where(age >= 110, 2, 3))
class Stars:
    """ring: 352 squares of the upper half, the middle row first, for 54 pictures. A name: light, line, column"""
    def __init__(self): self.x, self.y, self.light = (v.tolist() for v in ways()); self.ring = np.zeros((352, LOOP), np.uint8); self.old = [None] * LIFE; self.rate = self.part = self.now = self.most = 0; self.seed = [0x1D, 0xA5]
    def random(self):
        for _ in range(8): v = (self.seed[0] | self.seed[1] << 8) << 1; self.seed = [v & 255 ^ (0x2D if v >> 16 else 0), v >> 8 & 255]
        return self.seed[0]
    def born(self):
        n = self.now
        if n < RAMP: self.rate += 65536 // RAMP; self.part += self.rate; b = self.part >> 16; self.part &= 0xFFFF; return b
        return n < FULL or NONE <= n < HALF and n & 1
    def frame(self):
        f = self.now; self.old[f % LIFE] = (self.random(), self.random(), self.random() & 1) if self.born() else None; steps = 0
        for k in range(4):
            s = self.old[(f - k * PART) % LIFE]
            if s: steps += self.add(k, (f + 2) % LOOP, *s)
        self.most = max(self.most, steps); self.now += 1
    def add(self, k, p, x, y, right):
        if k == 3:
            if x > 127 or y > 127: return 0
            x *= 2; y *= 2
        for i in range(PART):
            n = k * PART + i; a, b = y * self.y[n] >> (8 if k < 2 else 7), x * self.x[n] >> (8 if k < 2 else 7)
            if a >= 88 or b >= 128: break
            b = 128 + b if right else 127 - b; c = (a >> 3) * 32 + (b >> 3); v = self.light[n] << 6 | (a & 7) << 3 | b & 7
            if v > self.ring[c, p]: self.ring[c, p] = v
            p = (p + 1) % LOOP
        return i + 1
    def names(self, f):
        """22 x 32: what the picture of the frame f shows"""
        r = self.ring.reshape(11, 32, LOOP); return np.concatenate([r[::-1, :, f % LOOP], r[:, :, (f + FAR) % LOOP]])

def texts(path):
    """The two texts, 104 x 256 points, 0-3. 320 x 100 in the original, on the odd lines of 400"""
    b = np.concatenate([array(open(path).read(), 'texts_16')[0x40:], np.zeros(400, int)]).astype(np.uint8); out = []
    for at in (80, 101 * 80):
        p = np.unpackbits(b[at:at + 8000]).reshape(100, 2, 320); a = resize((p[:, 0] + 2. * p[:, 1])[..., None] / 3, 240, 100)[..., 0]; out.append(np.pad(np.digitize(a, (.22, .5, .78)), ((2, 2), (8, 8))))
    return out
def rows(text, s):
    """First row of the window that has text at the step s, and its lines moved by 0 or 4"""
    return 13 - (s + 1) // 2, text if s % 2 == 0 else np.concatenate([np.zeros((4, 256), int), text[:-4]])

def main(source, out):
    q = np.zeros((2, 256, 8, 8), int)
    for v in range(64, 256): q[0, v, 7 - (v >> 3 & 7), v & 7] = q[1, v, v >> 3 & 7, v & 7] = v >> 6
    T = texts(source); seen, tiles, names, banks = {}, [], [], []
    for t in T:
        for s in (0, 1):
            for c in rows(t, s)[1].reshape(13, 8, 32, 8).swapaxes(1, 2).reshape(-1, 8, 8):
                k = seen.setdefault(c.astype(np.uint8).tobytes(), len(tiles)) if c.any() else None
                if k == len(tiles): tiles.append(c)
                names.append(0 if k is None else k & 255); banks.append(0 if k is None else 0x40 | TEXT + (k >> 8))
    assert len(tiles) <= 4 * 256; x, y, light = ways(); cut = lambda v, n=32: [v[i:i + n] for i in range(0, len(v), n)]; X = np.arange(256); Y = np.arange(88); C = np.arange(32)
    open(out + '.chr', 'wb').write((bits(q).tobytes() + bits(np.array(tiles)).tobytes()).ljust(7 * 4096, b'\0'))          # banks 57 to 62, and 63, which src/main.s uses for part 04
    with open(out + '.inc', 'w') as f:
        f.write(f'; made by tools/stars.py\nLOOP = {LOOP}\nLIFE = {LIFE}\nPART = {PART}\nFAR = {FAR}\nSTARS_BANK = {BANK}\nSTEPS = {STEPS}\nFADE = {FADE}\nFADE_STEP = {FADE_STEP}\n')
        f.write(f'RAMP = {RAMP}\nFASTER = {65536 // RAMP}\nFULL = {FULL}\nNONE = {NONE}\nHALF = {HALF}\n.macro STARS_DATA\n')
        for n, v in dict(way_x=x, way_y=y, way_light=light << 6, x_low=(X & 0x18) << 3, x_high=X >> 5, x_dot=X & 7, y_bank=Y >> 5, y_high=0x80 | (Y >> 3 & 3) << 3, y_dot=(Y & 7) << 3,
                         col_low=(C & 3) << 6, col_high=C >> 2, col_code=C * 6 + 5, rise_lo=[r & 255 for r in RISE], rise_hi=[r >> 8 for r in RISE], waits=WAIT, fades=fade(np.array(STARS), 0., FADE).ravel(), ink=INK).items(): f.write(table(n, cut(v)))
        f.write('; the texts: the rows of the first, of the first 4 lines lower, of the second, of the second 4 lines lower; bank 0 = no text there\n' + table('text_names', cut(names)) + table('text_banks', cut(banks + [0] * 32)) + '.endmacro\n')
    png(out + '.png', NES[np.array(INK)[np.concatenate(T)]]); print(len(tiles), 'tiles for the texts')

if __name__ == '__main__': main(*sys.argv[1:3])
