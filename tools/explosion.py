# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Part 02, OUTTA: the flash, the ball of fire and the shock wave that covers the screen.
Usage: explosion.py scenes_program alku_prefix ships_prefix output_prefix
The tile numbers never change: each square of the screen has its own, shared with two more squares.
Only the attributes change, that is the bank of 4K where each square finds its tile, so a whole
screen takes 736 bytes and no video memory.
Adds its tiles to the free banks of ships.chr, the second 256K page -> .chr. .bin has the attributes of rows 3-25 for
each step, 11 steps in each bank of 8K. .nam is the name table, .pal the 45 palettes."""
import subprocess, sys
import numpy as np
import end
from img2nes import NES, png, resize
from alku import LOOK, PALETTES, THRESHOLD, bits, dither, mixture, tune
from ships import behind, horizon

TOP, END, PER_BANK = 3, 26, 11                               # rows, steps in a bank of 8K
# the ground's is the best one for the wave too; ground and glow; two for the fire, in the squares near its centre
PALETTES = np.array([*PALETTES[:2], [0x0F, 0x0C, 0x07, 0x17], [0x0F, 0x07, 0x17, 0x10]])
BEHIND = behind([[0, 1, 2, 2], [0, 1, 1, 1], [0, 0, 3, 3]])
H = (END - TOP) * 8
FINE = np.tile((THRESHOLD + .5) / 64, (END - TOP, 32, 1, 1))
# the colours that each one may go through on its way to white: the nearest of all would be green for black
LIGHTER = {0x0F: [0x00, 0x10], 0x00: [0x10, 0x21, 0x31], 0x10: [0x31], 0x0C: [0x21, 0x31], 0x04: [0x14, 0x24, 0x34], 0x07: [0x17, 0x27, 0x37], 0x17: [0x27, 0x37]}
LUMA = NES @ [.3, .59, .11]

def square(v): return v.reshape(END - TOP, 8, 32, 8, *v.shape[2:]).swapaxes(1, 2)
def whole(v): return v.swapaxes(1, 2).reshape(H, 256, *v.shape[4:])
def blow(v): return np.kron(v, np.ones((8, 8), int))

def convert(im, rgb, sky, under, attr):
    """One picture of the original -> colour numbers, palette of each square"""
    hit = (im != sky)[..., None].astype(float); pad = lambda v: np.pad(v, ((0, H - 180),) + ((0, 0),) * (v.ndim - 1))
    cover = resize(hit, 256, 180); t = square(pad(resize(rgb[im] * hit, 256, 180) / np.maximum(cover, 1e-6))); m = square(pad(cover[..., 0]) >= .5); under = square(under)
    y, x = np.mgrid[:END - TOP, :32] * 8 + 4; far = np.hypot(y - 90, x - 128) > 28; got = [mixture(t, p) for p in PALETTES]
    e = np.stack([(g[0] * m).sum((2, 3)) + (attr != p) * .02 * (~m).sum((2, 3)) for p, g in enumerate(got)]); e[1, attr != 1] = 1e9
    warm = np.where(far, 0, (m & (t[..., 0] > t[..., 2] + 15)).sum((2, 3))); e[2:, warm < 3] = 1e9; e[0, warm > 6] = 1e9      # no grey squares in the fire, no brown points out of it
    pick = np.where(m.sum((2, 3)) > np.where(far, 8, 0), e.argmin(0), attr); p = pick[..., None, None]
    return whole(np.choose(p, [np.where(m, dither(g, FINE), s[attr[..., None, None], under]) for g, s in zip(got, BEHIND)])), pick

def whiten(w, full, pick, rgb):
    """The palettes w of the way to white: those that make the picture most like the original's, square of 4x4 by square"""
    if w > .95: return np.full((4, 4), 0x30)
    if w < .02: return PALETTES
    cut = lambda v: v.reshape(H // 4, 4, 64, 4, *v.shape[2:]).swapaxes(1, 2).reshape(-1, 16, *v.shape[2:])
    share = (cut(full + 4 * blow(pick))[..., None] == np.arange(16)).mean(1); want = end.seen(end.eye(cut(rgb + (252 - rgb) * w)).mean(1))
    pal = PALETTES.ravel(); light = end.eye(NES)
    def cost(p):
        if LUMA[p].min() < LUMA[p[0]]: return 1e9            # the sky stays the darkest
        s = end.seen(light[p]); mix = end.seen(share @ light[p])
        return ((mix - want) ** 2).sum() + end.NOISE * (share @ (s ** 2).sum(1) - ((share @ s) ** 2).sum(1)).sum()
    for _ in range(6):
        for i in (*(i for i in range(16) if i % 4), 0):
            def to(c): q = pal.copy(); q[[0, 4, 8, 12] if i == 0 else i] = c; return q
            first = int(PALETTES.flat[i]); goal = LUMA[first] + (252 - LUMA[first]) * w; may = [first, *LIGHTER[first], *([0x37] if i == 15 else []), 0x30]
            pal = min((to(c) for c in may if abs(LUMA[c] - goal) <= max(45 if i else 62, min(abs(LUMA[may] - goal)))), key=cost)
    return pal.reshape(4, 4)

def main(program, alku, ships, out):
    raw = np.frombuffer(subprocess.run([program, 'explosion'], stdout=subprocess.PIPE, check=True).stdout, np.uint8).reshape(-1, 65024)
    white = raw[:, 0] / 252; clear = raw[int(np.argmin(white)), :1024].reshape(256, 4)[:, 2::-1].astype(float)
    pics = raw[:, 1024:].reshape(-1, 200, 320)[:, 25:175]; count = len(pics)
    while (pics[count-2] == pics[-1]).all(): count -= 1      # the last ones only turn white
    sky = pics[0].copy(); sky[69:81, 153:167] = 0            # the first one without its ball
    start, _, nam, ex, back = horizon(alku); under = back[TOP*8:END*8]; tune(*LOOK)
    attr = ex[TOP:END] >> 6; full, pick = map(np.array, zip(*(convert(p, clear, sky, under, attr) for p in pics[:count])))
    t = bits(full.reshape(count, END - TOP, 8, 32, 8).swapaxes(2, 3)).reshape(count, -1, 16)
    # a number for each square, so that all the numbers need as many banks
    need = [list(dict.fromkeys(x.tobytes() for x in t[:, s])) for s in range(t.shape[1])]; slots = [{} for _ in range(256)]; number = np.zeros(len(need), int)
    for s in sorted(range(len(need)), key=lambda s: -len(need[s])):
        n = number[s] = min(range(256), key=lambda n: len(slots[n].keys() | need[s]))
        for b in need[s]: slots[n].setdefault(b, len(slots[n]))
    chr_ = bytearray(open(ships + '.chr', 'rb').read()); used = -(-len(chr_) // 4096); chr_ = chr_.ljust(64 * 4096, b'\0'); banks = max(map(len, slots))
    free = [b for b in range(64) if b < start or b >= used]; assert banks <= len(free), (banks, len(free))
    for n, slot in enumerate(slots):
        for b, k in slot.items(): chr_[free[k]*4096+n*16:free[k]*4096+n*16+16] = b
    open(out + '.chr', 'wb').write(chr_)
    data = bytearray(); codes = np.zeros(pick.shape, np.uint8)
    for k in range(count):
        if k and k % PER_BANK == 0: data += bytes(-len(data) % 8192)
        codes[k] = np.array([free[slots[number[s]][t[k, s].tobytes()]] for s in range(len(need))]).reshape(END - TOP, 32) | pick[k] << 6
        data += codes[k].tobytes()
    open(out + '.bin', 'wb').write(data)
    names = nam[1].copy(); names[TOP:END] = number.reshape(END - TOP, 32); open(out + '.nam', 'wb').write(names.astype(np.uint8).tobytes())
    at = [min(k, count - 1) for k in range(len(raw))]; seen = [np.pad(resize(clear[pics[k]], 256, 180), ((0, H - 180), (0, 0), (0, 0))) for k in at]
    pals = np.array([whiten(w, full[k], pick[k], a) for w, k, a in zip(white, at, seen)]).reshape(-1, 16); open(out + '.pal', 'wb').write(pals.astype(np.uint8).tobytes())
    open(out + '.inc', 'w').write(f'; made by tools/explosion.py\nBOOM_STEPS = {len(raw)}\nBOOM_PICTURES = {count}\nBOOM_PER_BANK = {PER_BANK}\nBOOM_ROWS = {END - TOP}\n')
    np.savez_compressed(out + '.npz', full=full.astype(np.uint8), attr=pick.astype(np.uint8), pal=pals.astype(np.uint8))      # for the tests
    print(out, len(raw), 'steps,', count, 'pictures,', sum(map(len, slots)), 'tiles in', banks, 'banks of', len(free), 'free,', len(data), 'bytes')
    sheet = [NES[pals[k].reshape(4, 4)[blow(pick[min(k, count-1)]), full[min(k, count-1)]]] for k in (0, 3, 12, 20, 28, 31, 34, 36, 38)]
    png(out + '.png', np.concatenate([np.concatenate(sheet[i:i+3], 1) for i in (0, 3, 6)]).astype(np.uint8))

if __name__ == '__main__': main(*sys.argv[1:5])
