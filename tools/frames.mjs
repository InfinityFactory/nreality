// Runs the ROM in jsnes and writes every frame to stdout, for the tests of the parts:
// scroll (2 bytes), cur, morder, mrow, frames, 16 palette bytes,
// the last line of the vblank in which the video memory was written (99 = outside it),
// shipf, boomf, gstep (2 bytes), then 61440 colours as small numbers.
// Usage: JSNES=path/to/jsnes.min.js node tools/frames.mjs rom.nes labels.txt count [first [ahead]]   (nothing is written before the frame `first`)
// ahead: the attributes are written in the picture before the line that shows them; only the test of the pixels can judge that.
// raster: the same, and the scroll is written in the picture too
// HOLD=select: the buttons that are down from the power on; PRESS=start:3000 one that goes down at the frame 3000, for 5 frames
// Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
import fs from 'fs'; import { createRequire } from 'module';
if (!process.env.JSNES) { console.error('Set JSNES to the path of jsnes.min.js (npm package jsnes 3.1.0)'); process.exit(2); }
// Inside its npm package, Node takes the file for a module: then it leaves jsnes in globalThis
const jsnes = createRequire(import.meta.url)(process.env.JSNES), { NES } = jsnes.NES ? jsnes : globalThis.jsnes;
const [rom, labels, count, first = 0, ahead] = process.argv.slice(2);
const at = Object.fromEntries(fs.readFileSync(labels, 'utf8').trim().split('\n').map(l => { const a = l.split(' '); return [a[2].slice(1), parseInt(a[1], 16)]; }));
let fb; const nes = new NES({ onFrame: b => fb = b, emulateSound: false }), seen = new Map();
nes.loadROM(fs.readFileSync(rom).toString('latin1')); nes.ppu.clipToTvSize = false;
const out = Buffer.alloc(27 + 61440), ram = a => nes.cpu.mem[a];
const button = (name, down) => nes[down ? 'buttonDown' : 'buttonUp'](1, { select: 2, start: 3 }[name]), [press, when] = (process.env.PRESS ?? ':-9').split(':');
if (process.env.HOLD) button(process.env.HOLD, true);
let last = 0, mode = 0; const write = nes.mmap.write.bind(nes.mmap);
nes.mmap.write = (a, v) => {              // the NMI comes at line 0 of jsnes, the picture at line 20
  if (a === 0x5104) mode = v;
  const line = nes.ppu.scanline, attribute = a >= 0x5C00 && a < 0x6000;
  if (attribute && mode === 1 && ahead) {}
  else if (attribute && mode === 1) { if (line < 20 + ((a - 0x5C00 >> 5) + 1) * 8 || line >= 20 + 239) last = 99; }    // only rows already drawn
  else if ((a >= (ahead === 'raster' ? 0x2007 : 0x2005) && a < 0x2008 || attribute) && nes.ppu.f_bgVisibility) last = Math.max(last, line < 20 ? line : 99);
  return write(a, v); };
for (let f = 0; f < count; f++) {
  if (f === +when || f === +when + 5) { if (process.env.HOLD) button(process.env.HOLD, false); button(press, f === +when); }
  last = 0; nes.frame(); if (f < first) continue; out[22] = last; out[23] = ram(at.shipf); out[24] = ram(at.boomf); out[25] = ram(at.gstep); out[26] = ram(at.gstep + 1);
  [ram(at.scrollx_now), ram(at.ctrl_now) & 1, ram(at.cur), ram(at.morder), ram(at.mrow), ram(at.frames)].forEach((v, i) => out[i] = v);
  for (let i = 0; i < 16; i++) out[6 + i] = nes.ppu.vramMem[0x3F00 + i];
  for (let i = 0; i < 61440; i++) { const c = fb[i] & 0xFFFFFF; let n = seen.get(c); if (n === undefined) seen.set(c, n = seen.size); out[27 + i] = n; }
  fs.writeSync(1, out);
}
