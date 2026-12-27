# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Data of part 17 (CREDITS): 21 pictures of 16 x 15 squares, 12 lines of text, and the way of a screen.
The tiles take what the opening leaves in the first page of the CHR: its last banks, and the end of the banks of its texts.
Usage: credits.py CREDITS_MAIN_Data.cpp CREDITS_MAIN.cpp alku_prefix end_prefix output_prefix   (.chr is all the first page after the title)"""
import re, sys
import numpy as np
from clean import convert
from end import BANK, array, bits, pack, table
from img2nes import NES, png, resize

FIRST, EMPTY = BANK + 4, 255                                 # first free bank; the tile 255 is empty in each bank
HZ, FPS, LONG = 70, 60.0988, 310                             # a screen: 361 frames of the original
GREY = [0x0F, 0x00, 0x10, 0x30]                              # the text, and the picture can use it too
# How each picture is drawn (`convert` of tools/clean.py), chosen by eye
TITLE = dict(colours=(0x00, 0x0C, 0x10, 0x21, 0x22, 0x30, 0x32), black=False, fixed=((0x21, 0x30, 0x32), (0x0C, 0x30, 0x32), (0x0C, 0x21, 0x32)))
LOOK = dict(pic1=dict(gain=1.6, lift=.92, vivid=1.4), pic2=dict(gain=1.6, lift=.92, vivid=1.4, leave=(0x15, 0x25)), pic3=dict(gain=1.4, vivid=1.4), pic4=dict(gain=1.4, vivid=1.2, **TITLE),
            pic5=dict(price=.4, gain=1.6, vivid=2, limit=2), pic5b=dict(gain=1.4, lift=.95), pic6=dict(price=.25, gain=1.3, vivid=1.4), pic7=dict(price=.4, gain=1.2, vivid=1.3),
            pic8=dict(price=.2, gain=2, lift=.95, vivid=1.2, fixed=((0x07, 0x17, 0x37),)), pic9=dict(gain=1.4, lift=.96, vivid=1.3), pic10=dict(price=.35, gain=1.7, lift=.95, vivid=1.4),
            pic10b=dict(price=.25, gain=1.5, lift=.95, vivid=1.4), pic11=dict(gain=1.4, leave=(0x0C,)), pic12=dict(gain=1.3, vivid=1.2, leave=(0x02, 0x03)), pic13=dict(gain=1.5, lift=.95, vivid=1.4),
            pic14=dict(price=.2, gain=1.4, lift=.97, vivid=1.2), pic14b=dict(price=.2, gain=1.3, vivid=1.2, leave=(0x02,)), pic15=dict(price=.25, gain=1.3, vivid=1.3), pic16=dict(price=.4, gain=1, vivid=1.4),
            pic17=dict(price=.35, gain=1.5, lift=.95, vivid=1.4), pic18=dict(gain=1.3, lift=.93))
TEXT_ROW, TEXT_LINE = 15, 10                                 # the text begins 10 lines under the split, a line of text each 24

def screens(path):
    """Picture and lines of text of each screen; an empty line is a line lower"""
    out = []
    for name, text in re.findall(r'screenin\(Data::credits_(pic\w+),(.*?)\);', re.sub(r'//[^\n]*', '', open(path).read()), re.S):
        t = ''.join(re.findall(r'"([^"]*)"', text)).split('\\0'); assert t[-1] == ''; out.append((name, t[:-1]))
    return out
def pictures(src, names):
    out = []
    for n in names:
        b = array(src, 'credits_' + n); pal = np.zeros((272, 3)); pal[16:] = b[16:784].reshape(256, 3) * 255 // 63; out.append(pal[b[784:16784] + 16].reshape(100, 160, 3))
    return out
def glyphs(src):
    g = array(src, 'credits_font').reshape(-1, 1500)[:32] / 9; ink, out, x = g.any(0), {}, 0
    for ch in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789/?!:,."()+-':
        while not ink[x]: x += 1
        b = x
        while ink[x]: x += 1
        out[ch] = g[:, b:x]
    out[' '] = np.zeros((32, 8)); return out
def line(font, text):
    """32 lines of 320 points -> first column, 3 rows of squares of 0-3"""
    p = np.concatenate([np.pad(font[c], ((0, 0), (0, 2))) for c in text], 1); w = p.shape[1]; a = np.zeros((40, 320)); a[TEXT_LINE % 8 * 5 // 3 + 1:][:32, 160 - w // 2:160 - w // 2 + w] = p[:, :]
    a = resize(a[..., None], 256, 24)[..., 0]; g = np.digitize(a, [.12, .38, .72]); c = np.where(g.any(0))[0]; x, e = c[0] // 8, c[-1] // 8 + 1; return x, g[:, x * 8:e * 8]
def way():
    """Of each frame of a screen: scroll (the picture stands at 256), line of the split"""
    y, k = [25600], 0
    while (n := y[-1] * 12 // 13) > 0: y.append(n)
    down = [-v for v in y] + [0] * 200; v = p = 0
    while p < 25600: down.append(p); p += v; v += 15
    assert len(down) == 361; out = []
    for n in range(LONG): d = down[round(n * 361 / LONG)]; out.append((round(256 + int(d / 80) * .8), round(120 + abs(d) // 128 * .6)))
    return out

def main(data, code, alku, end, out):
    src = open(data).read(); parts = screens(code); ims = pictures(src, [p for p, _ in parts]); font = glyphs(src); lines = sorted({t for _, ts in parts for t in ts if t})
    page = bytearray(open(alku + '.chr', 'rb').read()); assert len(page) == (BANK - 4) * 4096; page += open(end + '.chr', 'rb').read(); page = page.ljust(60 * 4096, b'\0'); free = {b: 0 for b in range(FIRST, 64)}; alku_inc = open(alku + '.inc').read(); texts = [int(b) for b in re.findall(r'text\d+: \.byte (\d+)', alku_inc)]
    for bank, runs in re.findall(r'text\d+: \.byte (\d+)(.*), 0\n', alku_inc):          # the opening never shows the other tiles of these banks
        n = sum([int(x) for x in runs.split(',')[1:]][2::3])
        last = next((b for b in texts if b > int(bank)), BANK)
        for b in range(int(bank), last): free[b] = n
    def put(tiles):                                          # one after the other, where the room left is the smallest
        n = len(tiles); b = min((b for b in free if free[b] + n <= EMPTY), key=lambda b: EMPTY - free[b]); a = free[b]; at = (b - 4) * 4096 + a * 16
        assert not any(page[at:at + n * 16]); page[at:at + n * 16] = tiles.tobytes(); free[b] += n; return b, a
    rows, pals, colours, shots, keep = [], [], [], [], {'lab': [], 'pal': [], 'pix': []}
    for (name, _), im in zip(parts, ims):
        im = resize(im, 128, 120); total, lab, pal, pix, shot = convert(im, **{**LOOK[name], 'fixed': (GREY[1:], *LOOK[name].get('fixed', ()))}); rows.append([*put(bits(pix[:128])), *put(bits(pix[128:]))]); pals += pack(lab).reshape(-1, 20).tolist(); colours.append(pal.ravel()); shots.append(np.concatenate([im, shot]))
        for k, v in zip(('lab', 'pal', 'pix'), (lab, pal, pix)): keep[k].append(v)
        print(name, 'error %.2f' % total, [' '.join('%02X' % x for x in p) for p in pal[1:]])
    text, look = [], {}
    for t in lines: x, g = line(font, t); w = g.shape[1] // 8; look[t] = (x, g); text.append([x, w, *put(bits(g.reshape(3, 8, w, 8).swapaxes(1, 2)))])
    ways = way(); still = [i for i, w in enumerate(ways) if w == (256, 120)]; first, last = still[0], still[-1] + 1; moves = ways[:first] + ways[last:] + ways[first:first + 1]
    open(out + '.chr', 'wb').write(page); png(out + '.png', np.concatenate([np.concatenate(shots[i:i + 7], 1) for i in (0, 7, 14)]))
    with open(out + '.inc', 'w') as f:
        f.write(f'; made by tools/credits.py\nSCREENS = {len(parts)}\nLONG = {LONG}\nWAY_IN = {first}\nWAY_OUT = {last}\nWAY_STILL = {len(moves) - 1}\nEMPTY = {EMPTY}\nEMPTY_BANK = {FIRST - 1}\n')
        f.write('; bank and first tile of 8 rows, then of 7\n' + table('cred_tiles', rows) + table('cred_colours', colours) + table('cred_pals', pals))
        f.write('; line of text of each of the 4 places, + 1\n' + table('cred_lines', [[lines.index(t) + 1 if t else 0 for t in (ts + [''] * 4)[:4]] for _, ts in parts]))
        f.write('; ' + ', '.join(lines) + '\n; column, columns, bank, first tile\n' + table('cred_text', text))
        for n, v in (('way_scroll', [s & 255 for s, _ in moves]), ('way_page', [s >> 8 & 1 for s, _ in moves]), ('way_split', [l for _, l in moves])): f.write(table(n, [v[i:i + 16] for i in range(0, len(v), 16)]))
    np.savez(out + '.npz', way=ways, **{k: np.array(v) for k, v in keep.items()}, **{'text%d' % i: look[t][1] for i, t in enumerate(lines)}, x=[look[t][0] for t in lines], lines=[[lines.index(t) if t else -1 for t in (ts + [''] * 4)[:4]] for _, ts in parts])
    print('in for', first, 'frames, out from', last, '; free tiles left in the page:', sum(EMPTY - n for n in free.values()), '; empty banks', [b for b in free if not free[b]], 'widest text', max(w for _, w, _, _ in text), 'squares')

if __name__ == '__main__': main(*sys.argv[1:6])
