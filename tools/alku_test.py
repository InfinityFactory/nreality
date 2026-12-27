# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Draws the opening, the ships and the explosion again from their data and compares every frame of jsnes with it.
Usage: alku_test.py rom.nes labels.txt frames"""
import re, subprocess, sys
import numpy as np

B = 'build/alku'
chr_ = np.frombuffer(open(B + '.chr', 'rb').read(), np.uint8).reshape(-1, 256, 2, 8)
bits = np.unpackbits(chr_[..., None], axis=-1); tiles = bits[:, :, 0] + 2 * bits[:, :, 1]
nam = np.frombuffer(open(B + '.nam', 'rb').read(), np.uint8).reshape(2, 1024)[:, :960].reshape(2, 30, 32)
exr = np.frombuffer(open(B + '.exr', 'rb').read(), np.uint8)[:960].reshape(30, 32)
inc = open(B + '.inc').read(); first = int(re.search(r'FIRST_BANK = (\d+)', inc)[1])
texts = [[int(x) for x in t.split(',')] for t in re.findall(r'^text\d: .byte (.*)$', inc, re.M)]
def table(n): return {tuple(int(x, 16) for x in re.findall(r'\$(..)', l)) for l in re.search(n + r':\n((?:    .*\n)+)', inc)[1].splitlines()}
pics, txts = table('pic_pal'), table('txt_pal')

ex = np.tile(exr, 2); names = np.concatenate(list(nam), 1)
square = tiles[(ex & 63) - first, names] + 4 * (ex >> 6)[..., None, None].astype(int)
world = square.swapaxes(1, 2).reshape(240, 512); world = np.concatenate([world, world], 1)

ship = np.load('build/ships.npz'); fighter = tuple(int(x, 16) for x in re.findall(r'\$(..)', open('build/ships.inc').read()))

boom = np.load('build/explosion.npz')

def draw(px, cur, shipf=0, boomf=0):
    if boomf:                                           # rows 3-25, the last pictures only change colours
        k = min(boomf, len(boom['full'])) - 1; a = world[:, 256:512].copy(); a[24:208] = boom['full'][k] + 4 * np.kron(boom['attr'][k], np.ones((8, 8), int)); return a
    if shipf:                                           # the horizon stands still, the ships are in rows 3-14
        a = world[:, 256:512].copy(); a[24:120] = ship['full'][shipf-1] + 4 * np.kron(ship['attr'][shipf-1][3:15] >> 6, np.ones((8, 8), int)); return a
    a = world[:, px:px+256].copy()
    if cur < 128:                                       # the text does not move, its tiles do
        t, fine, n = texts[cur], px & 7, 0
        for i in range(1, len(t) - 1, 3):
            r, x, k = t[i:i+3]
            for c in range(k):
                l = (x + c) * 8 - fine; v = tiles[t[0] - first + fine, n]; n += 1
                if l < 256: a[r*8:r*8+8, l:l+8] = v[:, :256 - l] + 12
    return a

def main(rom, labels, count):
    run = subprocess.Popen(['node', '--no-warnings', 'tools/frames.mjs', rom, labels, str(count)], stdout=subprocess.PIPE)
    size, colours, bad, f, state, log, steps, booms, lasts, start = 27 + 61440, {}, 0, 0, None, [], [], {}, {}, None
    checked = latest = 0; lut = np.full(64, 255)
    while len(b := run.stdout.read(size)) == size:
        f += 1; b = np.frombuffer(b, np.uint8); now, b = b, np.r_[b[:2], last[2], b[3:23], last[23:25], b[25:]] if f > 1 else b; last = now
        # jsnes ends its frame after the vblank, so cur may already be that of the next one
        px, cur, pal, screen = int(b[0]) + 256 * int(b[1]), int(b[2]), b[6:22], b[27:]
        if f < 45: continue                                 # starting
        if b[3] >= 0x0E: break                              # the title
        latest = max(latest, int(b[22]))
        shipf, boomf = int(b[23]), int(b[24]); booms[boomf] = booms.get(boomf, 0) + 1; lasts[shipf] = lasts.get(shipf, 0) + 1
        q = draw(px, cur, shipf, boomf).ravel(); want = np.where(q % 4, pal[q], pal[0])
        gone = cur < 128 and (pal[13:] == 0x0F).all()    # a black text may be half removed already
        other = np.where((q := draw(px, 255).ravel()) % 4, pal[q], pal[0]) if gone else want
        for c in np.unique(want):
            v, n = np.unique(screen[want == c], return_counts=True); m = colours.setdefault(int(c), int(v[n.argmax()]))
            lut[c] = m
        wrong = int(((screen != lut[want]) & (screen != lut[other])).sum())
        p = [int(x) for x in pal]
        if boomf: wrong += p != boom['pal'][boomf-1].tolist()
        elif (tuple(p[1:4] + p[5:8] + p[9:12]) not in pics or tuple(p[13:]) not in txts | {fighter}): wrong += 1
        checked += 1; bad += wrong > 0
        if wrong and bad < 6: print('frame', f, 'px', px, 'text', cur, 'ships', shipf, 'explosion', boomf, 'wrong pixels', wrong)
        if cur != state: log.append(f'{f/60.0988:.1f}s ' + ('-' if cur > 127 else f'text {cur}') + f' (order {b[3]:02X} row {b[4]:02X}, pixel {px})'); state = cur
        if shipf == 1 and lasts[1] == 1: log.append(f'{f/60.0988:.1f}s ships (order {b[3]:02X} row {b[4]:02X})')
        if boomf == 1 and booms[1] == 1: start = (int(b[3]), int(b[4])); log.append(f'{f/60.0988:.1f}s explosion (order {b[3]:02X} row {b[4]:02X})')
        if lasts.get(1): continue
        if steps == [] or steps[-1][1] != px: steps.append((f, px))
    run.stdout.close(); run.terminate()
    gaps = np.diff([s[0] for s in steps[1:]]); jumps = np.diff([s[1] for s in steps])
    print('\n'.join(log)); print(f'{checked} frames, {bad} wrong; {len(steps) - 1} steps of the scroll, every {gaps.min()}-{gaps.max()} frames, to {steps[-1][1]}; title at frame {f}; video writes end at line {latest} of 20')
    n = len(ship['full']); steady = all(lasts.get(i) == 3 for i in range(1, n)); print(f'{max(lasts)} of {n} frames of the ships, each lasts 3: {steady}')
    m = len(boom['pal']); even = all(booms.get(i) in (3, 4) for i in range(1, m)); print(f'{max(booms)} of {m} steps of the explosion, each lasts 3 or 4: {even}, {sum(booms.get(i, 0) for i in range(1, m))} frames in all')
    merged = len(colours) - len(set(colours.values()))
    sys.exit(bool(bad or merged or not steady or max(lasts) != n or not even or start != (0x0D, 0) or max(booms) != m or latest > 19 or checked < min(count, 5000) - 60 or (jumps != 1).any() or gaps.max() > 11))

if __name__ == '__main__': main(sys.argv[1], sys.argv[2], int(sys.argv[3]))
