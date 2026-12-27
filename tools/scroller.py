# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Data of part 18 (ENDSCRL): the text of the original in rows of 32 squares, and the tiles of its letters.
The font is the one of the original, 25 lines high and up to 25 points wide, made 16 lines high and .4 times as wide: no line needs to be cut.
Usage: scroller.py ENDSCRL_MAIN_Data.cpp ENDSCROL.TXT output_prefix"""
import sys
import numpy as np
from end import array, bits, table
from img2nes import NES, png, resize

ORDER = "ABCDEFGHIJKLMNOPQRSTUVWXabcdefghijklmnopqrstuvwxyz0123456789!?,.:\x8F\x8F()+-*='Z\x84\x94Y/&"     # as in the program
TALL, WIDE, GAIN, STEPS = 25, .4, 1.25, (.2, .5, .8)        # lines of a letter; a small stroke needs more light
BANKS, NOTHING = range(54, 63), 63                           # of the third page; the last one is empty
LEAD, RATE = 4, .75                                          # rows before the text (the original writes 51 lines under the screen); points per frame

def lines(path):
    """The text up to the line with the %, which the original shows as an empty one: each line, or the height of a gap"""
    out = []
    for l in open(path, 'rb').read().decode('latin1').replace('\r', '').split('\n'):
        if l[:1] == '%': return out + ['']
        out.append((ord(l[1]) - 48) * 10 + ord((l + '\r')[2]) - 48 if l[:1] == '[' else l)          # with one digit it takes the end of the line too: [8 = 45
def gap(height): return round(height * 16 / TALL / 8)       # in rows
def glyphs(font):
    """Letter -> 25 x n, 0-3. The original leaves a hole for the quotes, which its font does not have: here they are two of its apostrophes"""
    ink, out, x = font.any(0), {}, 0
    for c in ORDER:
        while not ink[x]: x += 1
        b = x
        while ink[x]: x += 1
        out[c] = font[:, b:x]
    out[' '] = np.zeros((TALL, 16), int); q = out["'"]; out['"'] = np.concatenate([q, q[:, :2] * 0, q], 1); return out
def small(g):
    a = resize(g[..., None] / 3., max(1, round(g.shape[1] * WIDE)), 16)[..., 0]; return np.digitize(np.minimum(a * GAIN, 1), STEPS)
def draw(font, text):
    """16 x 256 points, 0-3, in the middle"""
    out = np.zeros((16, 256), int); p = [np.pad(font[c], ((0, 0), (0, 1))) for c in text if c in font]
    if p: a = np.concatenate(p, 1)[:, :-1]; w = a.shape[1]; assert w <= 240; x = 128 - w // 2; out[:, x:x + w] = a
    return out

def main(source, path, out):
    font = {c: small(g) for c, g in glyphs(array(open(source).read(), 'endscrl_font').reshape(TALL, -1)).items()}; text = lines(path)
    words = [l for l in dict.fromkeys(text) if isinstance(l, str) and l.strip()]; seen, squares, names, nibbles, heads = {b'\0' * 64: None}, [], [], [], []
    for l in words:
        s = draw(font, l).reshape(2, 8, 32, 8).swapaxes(1, 2); c = np.where(s.any((0, 2, 3)))[0]; x, w = c[0], c[-1] + 1 - c[0]; w += w & 1; heads.append((x, w, len(names)))
        for t in s[:, x:x + w].reshape(-1, 8, 8):
            k = seen.setdefault(t.astype(np.uint8).tobytes(), len(squares))
            if k == len(squares): squares.append(t)
            names.append(0 if k is None else k & 255); nibbles.append(len(BANKS) if k is None else k >> 8)
    assert len(squares) <= len(BANKS) * 256 and len(words) < 254 and x + w <= 32
    rows, seq = [], []                                       # of seq: 0 = an empty line, 1 = a gap of one row, or a text
    for l in text:
        if isinstance(l, int): n = gap(l); seq += [1] * n; rows += [np.zeros((8, 256), int)] * n
        else: seq.append(words.index(l) + 2 if l.strip() else 0); rows += [*draw(font, l).reshape(2, 8, 256)]
    open(out + '.chr', 'wb').write(bits(np.array(squares)).tobytes()); packed = [a | b << 4 for a, b in zip(nibbles[::2], nibbles[1::2])]
    cut = lambda v: [v[i:i + 32] for i in range(0, len(v), 32)]
    with open(out + '.inc', 'w') as f:
        f.write(f'; made by tools/scroller.py\nBANK0 = {BANKS[0]}\nNOTHING = {NOTHING}\nLEAD = {LEAD}\nLINES = {len(seq)}\n')
        f.write('.macro SCROLLER_DATA\n; each line: 0 = nothing, 1 = a gap of one row, or its text + 2\n' + table('seq', cut(seq)))
        f.write('; of each text: first column, columns, where its names are\n' + table('head_x', cut([h[0] for h in heads])) + table('head_w', cut([h[1] for h in heads])))
        f.write(table('head_lo', cut([h[2] & 255 for h in heads])) + table('head_hi', cut([h[2] >> 8 for h in heads])) + table('names', cut(names)) + '.endmacro\n')
        f.write('.macro SCROLLER_BANKS\n; bank of each name, two in a byte\n' + table('banks', cut(packed)) + '.endmacro\n')
    np.savez(out + '.npz', rows=np.array(rows, np.uint8))
    print(f'{len(text)} lines, {len(words)} different texts, {len(rows)} rows = {len(rows) * 8 / RATE / 60.0988:.1f} s; {len(squares)} tiles; {len(names)} + {len(packed)} + {len(seq) + 4 * len(heads)} bytes; widest', max(h[1] for h in heads))

if __name__ == '__main__': main(*sys.argv[1:4])
