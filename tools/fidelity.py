# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""How near the ROM is to the original, part by part, measured on the pixels of the original and not on our own converted data.
Both pictures are cut in squares of 4x4 points of the NES, mixed as light, and compared in CIELAB: `tone` is the error of the light, `hue` the one of
the two colours, `shape` how much of the local contrast is not alike (0 = the same, 1 = nothing in common), `rate` the new pictures per second.
The place in time and the size of the original on the screen are searched, so a part does not lose for a delay or for a different margin.
Usage: fidelity.py build/scenes rom.nes folder [part ...]
The folder gets large files, kept for the next time: delete rom.* there when the ROM changes. SHEET=n: n pictures of each part, original over ROM"""
import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import Pool
import numpy as np
from img2nes import NES, png, resize
from lbm import load

STEP, HZ, FPS = 4, 70, 60.0988                               # one frame of the ROM in STEP is kept, one in 2 of the original
LAST = 39023
# part: scene, first and last frame of the ROM, about which frame of the original is the first one, how far it can be
PARTS = {
    'opening': ('alku', 4223, 4423, 1300, 1200), 'ships': ('ships', 5483, 5923, 0, 80), 'explosion': ('explosion', 6058, 6223, 0, 40), 'title': ('title', 6623, 6823, 0, 0),
    'glenz': ('glenz', 6933, 9053, 59, 120), 'tunnel': ('tunnel', 9113, 10003, 11, 40), 'circles': ('techno', 10053, 11203, 0, 90), 'bars': ('techno', 11217, 12883, 1370, 120), 'troll': ('techno', 13003, 13403, 3400, 200),
    'panic': ('panic', 13409, 13511, 0, 20), 'forest': ('forest', 13823, 15453, 0, 150), 'lens': ('lens', 15583, 16523, 0, 120), 'rotozoom': ('lens', 16563, 18143, 1224, 90),
    'plasma': ('plasma', 18373, 20563, 40, 90), 'cube': ('plasma', 20593, 22273, 2653, 90), 'dots': ('dots', 22413, 24453, 133, 40), 'water': ('water', 24573, 26223, 40, 150),
    'coman': ('coman', 26443, 27873, 180, 150), 'jelly': ('jelly', 28043, 28703, 0, 90), 'city': ('city', 28963, 32063, 270, 90),
    'end': ('end', 32223, 32378, 130, 0), 'credits': ('credits', 32483, 38948, 40, 60)}
SIZES = [(h, y) for h in (160, 180, 200, 212, 224, 232, 240, 256) for y in range(-24, 241 - h + 24, 4) if abs(y - (240 - h) / 2) <= 32]

FIXED = {'opening': (240, 24), 'ships': (240, -6), 'explosion': (240, -6)}     # height and place are known: the horizon has 180 lines from 24

def light(rgb): v = np.asarray(rgb, np.float32) / 255; return np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4).astype(np.float32)
def cielab(a):
    x = a @ np.float32([[.4124, .2126, .0193], [.3576, .7152, .1192], [.1805, .0722, .9505]]) / np.float32([.9505, 1, 1.089])
    f = np.where(x > .008856, np.cbrt(np.maximum(x, 1e-9)), 7.787 * x + 16 / 116); return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)
RGB = light(NES)

def rom_cells(folder, rom, first, last):
    """The frames of the ROM as squares of 4x4 points: n x 60 x 64 x light"""
    path = os.path.join(folder, 'rom.raw')
    if not os.path.exists(path):
        with open(path, 'wb') as a, open(path[:-3] + 'chg', 'wb') as b: subprocess.run(['node', '--no-warnings', 'tools/record.mjs', rom, str(LAST), str(STEP)], stdout=a, stderr=b, check=True)
    raw = np.memmap(path, np.uint8, 'r').reshape(-1, 240, 256); return np.stack([RGB[raw[f // STEP]].reshape(60, 4, 64, 4, 3).mean((1, 3)) for f in range(first, last, STEP)])

def original(folder, scenes, scene):
    """The frames of the original: function(number) -> 200 lines x 320 (or 400 lines) x RGB, how many there are, and one in how many"""
    here = os.path.dirname(os.path.dirname(os.path.abspath(scenes)))
    if scene == 'alku':                                      # 640 columns that go by, one every 9 frames
        a = load(os.path.join(os.environ.get('ORIG', os.path.join(here, '../second-reality')), 'ALKU', 'HOI.LBM')); return (lambda i: a[:, i:i + 320]), 321, 9
    if scene == 'title':
        a = load(os.path.join(os.environ.get('ORIG', os.path.join(here, '../second-reality')), 'BEG', 'SRTITLE.LBM'))
        return (lambda i: a), 1, 1
    high, step = (400 if scene in ('end', 'credits') else 200), {'credits': 10, 'explosion': 1}.get(scene, 2); path, size = os.path.join(folder, scene + '.raw'), 1024 + 320 * high
    if not os.path.exists(path):
        run = subprocess.Popen([scenes, scene], stdout=subprocess.PIPE); i = 0
        with open(path, 'wb') as f:
            while len(b := run.stdout.read(size)) == size:
                if i % step == 0: f.write(b)
                i += 1
    raw = np.memmap(path, np.uint8, 'r'); raw = raw[:len(raw) // size * size].reshape(-1, size)
    return (lambda i: raw[i][:1024].reshape(256, 4)[:, 2::-1][raw[i][1024:].reshape(high, 320)]), len(raw), 4 if scene == 'explosion' else step         # its pictures are steps of 4 frames

def lines(high, h, y):
    """How much of each line of the original goes in each row of 4 lines of the ROM"""
    a = (np.arange(61) * 4 - y) / h * high; i = np.arange(high); return np.clip(np.minimum(a[1:, None], i + 1) - np.maximum(a[:-1, None], i), 0, None).astype(np.float32) / (4 / h * high)
def high_pass(l):
    p = np.pad(l, ((0, 0), (2, 2), (2, 2)), 'edge'); c = np.pad(p, ((0, 0), (1, 0), (1, 0))).cumsum(1).cumsum(2); return l - (c[:, 5:, 5:] - c[:, :-5, 5:] - c[:, 5:, :-5] + c[:, :-5, :-5]) / 25
def errors(a, b):
    """a, b: light, n x 60 x 64 x 3 -> tone, hue, shape"""
    a, b = cielab(a), cielab(b); u, v = high_pass(a[..., 0]), high_pass(b[..., 0]); return np.abs(a - b)[..., 0].mean(), np.sqrt(((a - b)[..., 1:] ** 2).sum(-1)).mean(), ((u - v) ** 2).sum() / ((u ** 2).sum() + (v ** 2).sum() + 1e-6)

def measure(name, scenes, rom, folder, sheet=0):
    scene, first, last, start, far = PARTS[name]; r = rom_cells(folder, rom, first, last); frame, count, step = original(folder, scenes, scene); n = len(r); cols = {}
    def col(i):                                              # light of 5 points of a line at a time; a picture of another width keeps its proportions
        i = min(max(i, 0), count - 1)
        if i not in cols: a = light(frame(i)); cols[i] = resize(a, 64, a.shape[0]).astype(np.float32) if a.shape[1] != 320 else a.reshape(a.shape[0], 64, 5, 3).mean(2)
        return cols[i]
    at = lambda f, o: int(round((start + o + f * STEP * HZ / FPS) / step)) if count > 1 else 0
    def shown(fs, o, m): return np.stack([np.tensordot(m, col(at(f, o)), 1) for f in fs])
    high = frame(0).shape[0]; pick = range(n // 24, n, max(n // 12, 1)); best = (1e9,)
    def cost(o, g):
        a, b = shown(pick, o, lines(high, *g)), r[list(pick)]
        if name in ('circles', 'bars'): return errors(a, b)[2]              # fine patterns with the same light at any time: only the shape knows the place
        return np.abs(cielab(a) - cielab(b))[..., 0].mean()
    g, o = FIXED.get(name, (240, 0)), 0
    for turn in range(3):
        o = min(range(o - far, o + far + 1, 2 if name in ('circles', 'bars') else 8) if turn == 0 else range(o - 8, o + 9, step), key=lambda v: cost(v, g)) if far else 0
        g = FIXED.get(name) or min(SIZES, key=lambda v: cost(o, v))
    m = lines(high, *g); e = np.array([errors(shown(k, o, m), r[k]) for k in np.array_split(np.arange(n), max(n // 50, 1))]).mean(0)
    changed = np.loadtxt(os.path.join(folder, 'rom.chg'), int); rate = ((changed >= first) & (changed < last)).sum() / (last - first) * FPS
    if sheet:
        raw = np.memmap(os.path.join(folder, 'rom.raw'), np.uint8, 'r').reshape(-1, 240, 256); rows = []
        for f in [int((k + .5) * n / sheet) for k in range(sheet)]:
            a = frame(min(max(at(f, o), 0), count - 1)); a = resize(a, 256, a.shape[0]); y = np.clip(((np.arange(240) + .5 - g[1]) / g[0] * high), -1, high).astype(int); a = np.concatenate([a, a[:1] * 0])[np.where((y < 0) | (y >= high), high, y)]
            rows.append(np.concatenate([a, a[:4] * 0 + 90, NES[raw[(first + f * STEP) // STEP]]]))
        png(os.path.join(folder, name + '.png'), np.concatenate(rows, 1))
    print('%-10s tone %5.2f  hue %5.2f  shape %.3f  rate %4.1f   original +%d, %d lines from %d' % (name, *e, rate, start + o, *g), flush=True); return e

if __name__ == '__main__':
    scenes, rom, folder = sys.argv[1:4]; os.makedirs(folder, exist_ok=True); names = sys.argv[4:] or list(PARTS); np.seterr(all='ignore')
    rom_cells(folder, rom, 0, STEP)                          # the recordings first, each one once, then the parts together
    with ThreadPoolExecutor(5) as pool: list(pool.map(lambda s: original(folder, scenes, s), {PARTS[n][0] for n in names}))
    with Pool(5) as pool: pool.starmap(measure, [(n, scenes, rom, folder, int(os.environ.get('SHEET', 0))) for n in names], 1)
