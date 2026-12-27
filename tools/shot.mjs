// Runs the ROM in jsnes and saves the frames asked for as PNG files.
// Usage: JSNES=path/to/jsnes.min.js node tools/shot.mjs rom.nes output_folder 20 60 200
// Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
import fs from 'fs'; import zlib from 'zlib'; import { createRequire } from 'module';
const lib = process.env.JSNES;
if (!lib) { console.error('Set JSNES to the path of jsnes.min.js (npm package jsnes 3.1.0)'); process.exit(2); }
// Inside its npm package, Node takes the file for a module: then it leaves jsnes in globalThis
const jsnes = createRequire(import.meta.url)(lib), { NES } = jsnes.NES ? jsnes : globalThis.jsnes;
const [rom, out, ...list] = process.argv.slice(2), want = new Set(list.map(Number));
let fb; const nes = new NES({ onFrame: b => fb = b, emulateSound: false });
nes.loadROM(fs.readFileSync(rom).toString('latin1'));
nes.ppu.clipToTvSize = false;   // show the 8 pixels of border too
const crc = b => { let c = -1; for (const v of b) { c ^= v; for (let k = 0; k < 8; k++) c = c >>> 1 ^ (c & 1 ? 0xEDB88320 : 0); } return ~c >>> 0; };
const chunk = (t, d) => { const b = Buffer.concat([Buffer.from(t), d]), n = Buffer.alloc(4), c = Buffer.alloc(4);
  n.writeUInt32BE(d.length); c.writeUInt32BE(crc(b)); return Buffer.concat([n, b, c]); };
for (let f = 1; f <= Math.max(...want); f++) {
  nes.frame(); if (!want.has(f)) continue;
  const raw = Buffer.alloc(240 * 769);
  for (let y = 0; y < 240; y++) for (let x = 0; x < 256; x++) { const v = fb[y*256+x], o = y*769+1+x*3;
    raw[o] = v & 255; raw[o+1] = v >> 8 & 255; raw[o+2] = v >> 16 & 255; }
  const h = Buffer.alloc(13); h.writeUInt32BE(256); h.writeUInt32BE(240, 4); h[8] = 8; h[9] = 2;
  fs.writeFileSync(`${out}/f${f}.png`, Buffer.concat([Buffer.from('\x89PNG\r\n\x1a\n', 'latin1'), chunk('IHDR', h), chunk('IDAT', zlib.deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]));
}
