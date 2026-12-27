# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Runs the ROM in Mesen 2 with no window and random RAM.  Usage: mesen.py rom.nes output_folder
Fails on wrong tiles or attributes, and on video writes outside the vblank."""
import os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
exe = os.environ.get('MESEN') or os.path.expanduser('~/Applications/Mesen.app/Contents/MacOS/Mesen')
rom, out = map(os.path.abspath, sys.argv[1:3])
os.makedirs(out, exist_ok=True)
cmd = [exe, '--testRunner', '--nes.ramPowerOnState=Random', '--nes.randomizeMapperPowerOnState=true',
       '--nes.randomizeCpuPpuAlignment=true', os.path.join(here, 'mesen.lua'), rom]
for _ in range(2):                          # the first run after installing Mesen prints nothing
    r = subprocess.run(cmd, capture_output=True, text=True, errors='replace', timeout=60)
    if 'LATE ' in r.stdout: break
else: sys.exit('Mesen printed no results: ' + (r.stdout + r.stderr)[-1500:])
exr = open(os.path.join(os.path.dirname(rom), 'title.exr'), 'rb').read()
bad = {}
for l in r.stdout.splitlines():
    if 'PNG ' in l:
        _, n, h = l[l.index('PNG '):].split(); open(f'{out}/f{n}.png', 'wb').write(bytes.fromhex(h))
    elif 'MAP ' in l:
        b = bytes.fromhex(l.split()[-1])
        bad['wrong tiles'] = sum(b[2*i] != i & 255 for i in range(960))
        bad['wrong attributes'] = sum(b[2*i+1] != exr[i] for i in range(960))
    elif 'LATE ' in l: bad['video writes outside the vblank'] = int(l.split()[-1])
print('Mesen:', ', '.join(f'{v} {k}' for k, v in bad.items()))
sys.exit(len(bad) < 3 or any(bad.values()))
