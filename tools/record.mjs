// Runs the ROM in jsnes and writes one frame in `step` as 61440 colour numbers of the NES (0-63), for tools/fidelity.py.
// On the error output, for each frame, the frame number if the picture is not the one before: it gives the rate of the pictures.
// Usage: JSNES=path/to/jsnes.min.js node tools/record.mjs rom.nes count step [first]   (HOLD=select: as in frames.mjs)
// Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
import fs from 'fs'; import { createRequire } from 'module';
// Inside its npm package, Node takes the file for a module: then it leaves jsnes in globalThis
const jsnes = createRequire(import.meta.url)(process.env.JSNES), { NES } = jsnes.NES ? jsnes : globalThis.jsnes, [rom, count, step, first = 0] = process.argv.slice(2);
let fb; const nes = new NES({ onFrame: b => fb = b, emulateSound: false }); nes.loadROM(fs.readFileSync(rom).toString('latin1')); nes.ppu.clipToTvSize = false;
if (process.env.HOLD) nes.buttonDown(1, 2);
const out = Buffer.alloc(61440), old = new Int32Array(61440); let map, changed = [];
for (let f = 0; f < +count; f++) {
  if (f === 60) nes.buttonUp(1, 2);
  nes.frame(); if (f < +first) continue;
  if (!map) { map = new Map(); const t = nes.ppu.palTable.curTable; for (let i = 63; i >= 0; i--) map.set(t[i] & 0xFFFFFF, i); }
  let n = 0; for (let i = 0; i < 61440; i++) if (fb[i] !== old[i]) old[i] = fb[i], n++;
  if (n) changed.push(f);
  if ((f - +first) % +step === 0) { for (let i = 0; i < 61440; i++) out[i] = map.get(fb[i] & 0xFFFFFF) ?? 15; fs.writeSync(1, out); }
}
fs.writeSync(2, changed.join('\n') + '\n');
