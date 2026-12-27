# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Checks the opening in Mesen 2: writes outside the vblank, and some frames against the data.
Usage: alku_mesen.py rom.nes labels.txt output_folder"""
import os, subprocess, sys
import numpy as np
from alku_test import draw
from compare import read

here = os.path.dirname(os.path.abspath(__file__)); rom, labels, out = map(os.path.abspath, sys.argv[1:4]); os.makedirs(out, exist_ok=True)
exe = os.environ.get('MESEN') or os.path.expanduser('~/Applications/Mesen.app/Contents/MacOS/Mesen')
at = {l.split()[2][1:]: int(l.split()[1], 16) for l in open(labels)}
lua = f'{out}/alku.lua'
open(lua, 'w').write(f"SX, CT, CUR, SHIPS, BOOM = {at['scrollx_now']}, {at['ctrl_now']}, {at['cur']}, {at['shipf']}, {at['boomf']}\n" + open(here + '/alku.lua').read())
for _ in range(2):                          # the first run after installing Mesen prints nothing
    r = subprocess.run([exe, '--testRunner', '--nes.ramPowerOnState=Random', '--nes.randomizeMapperPowerOnState=true',
                        '--nes.randomizeCpuPpuAlignment=true', lua, rom], capture_output=True, text=True, errors='replace', timeout=120)
    if 'LATE ' in r.stdout: break
else: sys.exit('Mesen printed no results: ' + (r.stdout + r.stderr)[-1500:])
bad, seen, frames = 0, {}, 0
for l in r.stdout.splitlines():
    if 'PNG ' in l:
        _, n, px, cur, pal, h = l[l.index('PNG '):].split(); path = f'{out}/a{n}.png'; open(path, 'wb').write(bytes.fromhex(h))
        a = draw(int(px), int(cur)); p = np.frombuffer(bytes.fromhex(pal), np.uint8); want, g, wrong = np.where(a % 4, p[a], p[0]), read(path), 0
        b = draw(int(px), 255); half = np.where(b % 4, p[b], p[0]) if int(cur) < 128 and (p[13:] == 0x0F).all() else want     # a black text may be half removed already
        lut = np.zeros(64, np.int64)
        for c in np.unique(want):
            v, k = np.unique(g[want == c], return_counts=True); m = seen.setdefault(int(c), int(v[k.argmax()])); lut[c] = m
        wrong = int(((g != lut[want]) & (g != lut[half])).sum()); frames += 1; bad += wrong > 0
        if wrong: print('frame', n, 'scroll', px, 'text', cur, 'wrong pixels', wrong)
    elif 'LATE ' in l: late, last, where = l[l.index('LATE ')+5:].split(' ', 2)
print(f'Mesen: {frames} frames, {bad} wrong, {late} video writes outside the vblank (the last at line {last}, {where}; the limit is 260)')
sys.exit(bool(bad or int(late) or frames < 10 or len(seen) != len(set(seen.values()))))
