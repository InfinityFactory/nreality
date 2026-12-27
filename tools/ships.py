# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Part 01, U2A: the ships over the horizon, as an animation of tiles at 20 frames per second.
Usage: ships.py scenes_program alku_prefix output_prefix
Two name tables take turns: while one is on the screen the other gets its new tile numbers, in 3
vblanks. The attributes are one set for both, so they change at the last moment, below the ships.
.chr is the second 256K page of CHR: the horizon is there too, in the same banks as in the first.
.bin is a stream in banks of 8K for $A000. Runs are: length, high, low address, bytes; 0 ends a
packet, $FF sends to the next bank. First the packets that copy the horizon, then for each frame 3
packets for the video memory and one for the attributes."""
import re, subprocess, sys
import numpy as np
from img2nes import NES, png, resize
from alku import LOOK, PALETTES, THRESHOLD, bits, dither, mixture, tune

STEP, TOP, END, BANK = 3, 3, 15, 10                          # NES frames, rows of the ships, first CHR bank
HULL, FIGHTER = PALETTES[0], np.array([0x0F, 0x00, 0x31, 0x15])   # palette 2 is for the fighters too, this one has their red
SHIPS = [HULL, PALETTES[1], PALETTES[2], FIGHTER]
def behind(others):
    """The colours of the ground (palettes 0 and 1) with each palette [new palette, old palette, colour]: the purple of the glow is only in its own"""
    t = np.array([[[0, 1, 2, 3]] * 2, *([o] * 2 for o in others)]); t[:, 1, 3] = 0; t[1, 1] = range(4); return t
BEHIND = behind([[0, 1, 2, 2], [0, 1, 1, 3], [0, 1, 1, 2]])
FINE = (np.argsort(np.argsort(THRESHOLD[:4, :4].ravel())).reshape(4, 4) + .5) / 16
BUDGET = 1500                                                # cycles of a vblank for the names

def horizon(prefix):
    c = np.frombuffer(open(prefix + '.chr', 'rb').read(), np.uint8); first = int(re.search(r'FIRST_BANK = (\d+)', open(prefix + '.inc').read())[1])
    b = np.unpackbits(c.reshape(-1, 256, 2, 8)[..., None], axis=-1); tiles = b[:, :, 0] + 2 * b[:, :, 1]
    nam = np.frombuffer(open(prefix + '.nam', 'rb').read(), np.uint8).reshape(2, 1024)[:, :960].reshape(2, 30, 32)
    ex = np.frombuffer(open(prefix + '.exr', 'rb').read(), np.uint8)[:960].reshape(30, 32); n = int((ex & 63).max()) - first + 1
    return first, c[:n * 4096].tobytes(), nam, ex, tiles[(ex & 63) - first, nam[1]].swapaxes(1, 2).reshape(240, 256)

def convert(frame, back, attr, sky):
    """One frame of the original -> pixels of the ships' rows, palette of each square, squares touched"""
    pal = frame[:1024].reshape(256, 4)[:, 2::-1].astype(float); im = frame[1024:].reshape(200, 320)[25:175]; hit = im != sky
    n = (END - TOP) * 8; cover = resize(hit[..., None], 256, 180)[:n, :, 0]; a = resize(pal[im] * hit[..., None], 256, 180)[:n] / np.maximum(cover, 1e-6)[..., None]
    square = lambda v: v.reshape(END - TOP, 8, 32, 8, *v.shape[2:]).swapaxes(1, 2)
    m, t, under = square(cover >= .5), square(a), square(back[TOP*8:END*8]); touched = m.any((2, 3)); m, t, old = m[touched], t[touched], attr[touched][:, None, None]
    got = [mixture(t, p) for p in SHIPS]; e = np.stack([(g[0] * m).sum((1, 2)) for g in got]); e[1, old[:, 0, 0] != 1] = 1e9; pick = e.argmin(0); th = np.tile(FINE, (len(t), 2, 2))
    pix = np.choose(pick[:, None, None], [np.where(m, dither(g, th), s[old, under[touched]]) for g, s in zip(got, BEHIND)])
    out, lab = under.copy(), np.zeros(touched.shape, int); out[touched] = pix; lab[touched] = pick
    return out.swapaxes(1, 2).reshape(n, 256), lab, touched

def runs(row_col, values, base):
    """Sorted positions and their bytes -> runs. Short gaps cost less than a new run."""
    out = []
    for p, v in zip(row_col, values):
        if out and p == out[-1][0] + len(out[-1][1]) and len(out[-1][1]) < 64: out[-1][1].append(v)
        else: out.append([p, [v]])
    return [(base + p, v) for p, v in out]

def packets(rs, n=None):
    """Runs shared among packets that fit in a vblank."""
    out, room = [[]], BUDGET
    for a, v in rs:
        while v:
            k = min(len(v), (room - 80) // 16)
            if k < min(4, len(v)): out.append([]); room = BUDGET; continue
            out[-1].append((a, v[:k])); room -= 80 + 16 * k; a, v = a + k, v[k:]
    assert n is None or len(out) <= n, len(out)
    return out + [[]] * ((n or 0) - len(out))

def pack(rs): return b''.join(bytes([len(v), a >> 8, a & 255]) + bytes(v) for a, v in rs) + b'\0'

def main(program, alku, out):
    raw = np.frombuffer(subprocess.run([program, 'ships'], stdout=subprocess.PIPE, check=True).stdout, np.uint8).reshape(-1, 65024)
    first, base, nam, ex, back = horizon(alku); tune(*LOOK); sky = raw[0, 1024:].reshape(200, 320)[25:175]
    count = int(len(raw) * 60.0988 / 70 / STEP) + 1; ids, frames, shots = {}, [], []
    for k in range(count + 1):                               # the last one is the empty horizon again
        names, attr = nam[1].copy().astype(int), ex.copy().astype(int); full = back[TOP*8:END*8].copy()
        if k < count:
            full, lab, touched = convert(raw[min(round(k * STEP * 70 / 60.0988), len(raw) - 1)], back, ex[TOP:END] >> 6, sky)
            t = bits(full.reshape(END - TOP, 8, 32, 8).swapaxes(1, 2)).reshape(END - TOP, 32, 16)
            for r, c in zip(*np.where(touched)):
                i = ids.setdefault(t[r, c].tobytes(), len(ids)); names[TOP + r, c] = i & 255; attr[TOP + r, c] = BANK + (i >> 8) | lab[r, c] << 6
        frames.append((names, attr)); shots.append(full)
    banks = (len(ids) + 255) // 256; assert BANK + banks <= 64
    open(out + '.chr', 'wb').write(base.rjust(first * 4096 + len(base), b'\0').ljust(BANK * 4096, b'\0') + b''.join(ids))
    screen, now = [nam[0].astype(int), nam[1].astype(int)], ex.astype(int)
    def names_to(s, want):
        old, new = screen[s].ravel(), want.ravel(); d = old != new
        for p in range(1, 959):                              # fill gaps of up to 4 in a row
            if not d[p] and d[p-1] and p % 32 and d[p+1:p+5].any(): d[p] = True
        p = np.where(d)[0]; screen[s] = want; return runs(p.tolist(), new[p].tolist(), 0x2000 + 0x400 * s)
    intro = packets(names_to(0, nam[1].astype(int))); chunks, most = [b''.join(map(pack, [q])) for q in intro], [0, 0]
    for k, (names, attr) in enumerate(frames):
        rs = names_to(k & 1, names); p = np.where((now != attr).ravel())[0]; now = attr
        e = runs(p.tolist(), attr.ravel()[p].tolist(), 0x5C00); most = [max(most[0], sum(len(v) for _, v in rs)), max(most[1], sum(len(v) * 20 + 100 for _, v in e))]
        chunks += [pack(q) for q in packets(rs, STEP)] + [pack(e)]
    assert most[1] < 11000, most                             # cycles between the ships and the end of the picture
    data = bytearray()
    for c in chunks:
        if len(data) % 8192 + len(c) + 1 > 8192: data += b'\xff'; data += bytes(-len(data) % 8192)
        data += c
    open(out + '.bin', 'wb').write(data)
    np.savez_compressed(out + '.npz', full=np.array(shots, np.uint8), attr=np.array([a for _, a in frames], np.uint8))      # for the tests
    open(out + '.inc', 'w').write(f'; made by tools/ships.py\nSHIP_INTRO = {len(intro)}\nSHIP_FRAMES = {len(frames)}\nSHIP_STEP = {STEP}\n'
                                  'ship_pal: .byte ' + ', '.join(f'${int(x):02X}' for x in FIGHTER[1:]) + '\n')
    print(out, len(frames), 'frames,', len(ids), 'tiles in', banks, 'banks,', len(data), 'bytes, most names and attribute cycles', most, 'intro', len(intro))
    four = np.array(SHIPS); sheet = []
    for k in (20, 45, 58, 80, 82, 86):
        w = back.copy(); w[TOP*8:END*8] = shots[k]; sheet.append(NES[four[np.kron(frames[k][1] >> 6, np.ones((8, 8), int)), w]])
    png(out + '.png', np.concatenate([np.concatenate(sheet[i:i+3], 1) for i in (0, 3)]))

if __name__ == '__main__': main(*sys.argv[1:4])
