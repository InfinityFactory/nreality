// Plays the ROM in jsnes, checks that the sound chips get the registers that tools/music.py
// planned for each frame, and saves what is heard as a WAV file.
// Usage: JSNES=path/to/jsnes.min.js node tools/listen.mjs rom.nes song.trace out.wav [frame]
// frame: where the song goes on when it ends; then one round more is checked. segment:frame if that is in another segment; then 1000 frames more
// HOLD=select: with this button down from the power on
// Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
import fs from 'fs'; import { createRequire } from 'module';
if (!process.env.JSNES) { console.error('Set JSNES to the path of jsnes.min.js (npm package jsnes 3.1.0)'); process.exit(2); }
// Inside its npm package, Node takes the file for a module: then it leaves jsnes in globalThis
const jsnes = createRequire(import.meta.url)(process.env.JSNES), { NES } = jsnes.NES ? jsnes : globalThis.jsnes;
const [rom, traceFile, out, again] = process.argv.slice(2), W = 18, file = x => traceFile.replace(/\.\d+\.trace$/, x);
// What is played: from a frame to another of a segment, and then the next line
const own = traceFile.split('.').at(-2), size = n => fs.statSync(file(`.${n}.trace`)).size / W, [to, segment = own] = (again ?? '').split(':').reverse(), lines = [[own, 0, size(own)]];
if (again) lines.push(...segment === own ? [[own, +to, size(own)], [own, +to, +to + 600]] : [[segment, +to, +to + 1000]]);
const trace = Buffer.concat(lines.map(([n, a, z]) => fs.readFileSync(file(`.${n}.trace`)).subarray(a * W, z * W))), N = trace.length / W;
const pcm = []; const nes = new NES({ onFrame() {}, onAudioSample(l, r) { pcm.push((l + r) / 2); }, sampleRate: 44100 });
nes.loadROM(fs.readFileSync(rom).toString('latin1'));
if (process.env.HOLD === 'select') nes.buttonDown(1, 2);          // part 19
const at = Object.fromEntries(fs.readFileSync(rom.replace(/[^/]*$/, 'labels.txt'), 'utf8').trim().split('\n').map(l => { const a = l.split(' '); return [a[2].slice(1), parseInt(a[1], 16)]; }));
const reg = {}, dmc = ['']; let writes = 0;
const slot = { 0x4000: 0, 0x4002: 1, 0x4003: 2, 0x4004: 3, 0x4006: 4, 0x4007: 5, 0x5000: 6, 0x5002: 7, 0x5003: 8, 0x5004: 9, 0x5006: 10, 0x5007: 11, 0x4008: 12, 0x400A: 13, 0x400B: 14, 0x400C: 15, 0x400E: 16 };
const write = nes.mmap.write.bind(nes.mmap), inc = fs.readFileSync(file('.inc'), 'utf8');
const table = n => JSON.parse('[' + new RegExp(n + ': .byte (.*)').exec(inc)[1] + ']'), addr = table('smp_addr'), len = table('smp_len');
nes.mmap.write = (a, v) => { if (a in slot) { reg[slot[a]] = v; writes++; } if (a === 0x4010) dmc[0] = `rate ${v}`; if (a === 0x5116 && dmc[0] || a === 0x4012 || a === 0x4013) dmc[0] += ` ${v}`; return write(a, v); };
const piece = {}, sounds = fs.readFileSync(file('.pieces'), 'utf8').trim().split('\n').map(l => l.split(' ')); let first = 0;
for (const [n, a, z] of lines) { for (const l of sounds) if (l[0] === n && +l[1] >= a && +l[1] < z) piece[first + +l[1] - a] = `rate ${l[2] >> 4} ${l.slice(3).join(' ')}`; first += z - a; }
let t = -1, bad = 0, start = 0, from = 0;
const ram = a => nes.cpu.mem[a];
for (let f = 0; f < N + 400 && t < N - 1; f++) {
  const before = ram(at.frames), playing = ram(at.mplay) === 1 || t >= 0; from = pcm.length; dmc[0] = ''; nes.frame();
  const step = ram(at.frames) - before & 255; if (!step) continue;
  if (!playing) continue;                   // the RAM is being cleared at startup
  if (step > 1) { console.log('frame', f, 'had', step, 'NMIs'); bad++; }
  t += step; start ||= from;
  const want = trace.subarray(t * W, t * W + W), diff = [];      // the period of the triangle does not matter when it is off
  for (let i = 0; i < 17; i++) if (!((i === 13 || i === 14) && want[12] === 0x80) && (reg[i] ?? 0) !== want[i] && (i in reg || want[i] !== 0)) diff.push(`${i}:${reg[i]}/${want[i]}`);
  const d = want[17], drum = piece[t] ?? (d === 255 ? '' : `rate ${d >> 4} ${addr[d & 15]} ${len[d & 15]}`);
  if (dmc[0] !== drum) diff.push(`dpcm:${dmc[0]}/${drum}`);
  if (diff.length && ++bad < 6) console.log('music frame', t, diff.join(' '));
}
// jsnes starts with its output filter off balance: leave that thump out of the recording
for (let i = 0; i < 22050 && i < pcm.length; i++) pcm[i] = 0;
const n = pcm.length, b = Buffer.alloc(44 + n * 2); let mean = 0, peak = 0;
for (const v of pcm) peak = Math.max(peak, Math.abs(v));
b.write('RIFF'); b.writeUInt32LE(36 + n * 2, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22);
b.writeUInt32LE(44100, 24); b.writeUInt32LE(88200, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write('data', 36); b.writeUInt32LE(n * 2, 40);
pcm.forEach((v, i) => b.writeInt16LE(Math.round(v / Math.max(peak, 1e-6) * 30000), 44 + i * 2));
fs.writeFileSync(out, b);
console.log(`${t + 1} of ${N} music frames, ${bad} wrong, ${writes} writes, ${(n / 44100).toFixed(1)} s of sound, order ${ram(at.morder)} row ${ram(at.mrow)}; starts at sample ${start}, peak ${peak.toFixed(4)}`);
process.exit(bad || t < N - 1 ? 1 : 0);
