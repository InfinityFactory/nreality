# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""How near the music of the ROM is to the original, section by section.
The original is played by st3play, the replayer of Scream Tracker 3 (tools/original.cpp), one channel at a time. The NES is the recording of the ROM
in jsnes (tools/listen.mjs) or, for quick tries, a sound chip calculated here from the trace of tools/music.py. jsnes does not play the two pulses
of the MMC5, and neither does a western console: `2` is what is heard there, `4` with the MMC5, added here from the trace.
For each section, 0 to 100:
  notes   the notes that are heard in the original (the peaks of each channel that the others do not cover) and are heard on the NES too, weighed by loudness
  lead    the same, only for the channel that comes forward most between 220 and 2500 Hz: the melody
  bass    the same, below 220 Hz
  chord   how much the 12 notes of the scale have the same weight, from 110 to 2500 Hz
  beat    how much the attacks are at the same places
  false   notes of the NES that are not in the original (the lower the better)
and in decibels: level, the mean error of the loudness of the notes that are heard; NES less original: low (below 180 Hz), mid (to 900), high (above), each against the whole; loud: against the mean of the song.
Usage: ear.py build/original MUSICn.S3M build/music segment folder [recording.wav first_sample peak, as tools/listen.mjs prints them]     MISSING=1: also the instruments that are lost"""
import os, subprocess, sys, wave
import numpy as np
from s3m import Module

RATE, FPS, CPU, HOP = 22100, 60.0988, 1789772.7, 1024
FIRST = {0: 0x02, 1: 0x12, 2: 0x46, 3: 0x00}                 # segment -> order where it starts
DMC = [CPU / x for x in (428,380,340,320,286,254,226,214,190,160,142,128,106,84,72,54)]
NOISE = [CPU / x for x in (4,8,16,32,64,96,128,160,202,254,380,508,762,1016,2034,4068)]
UNPITCHED = {0: {3, 6, 7, 10, 11, 15, 18, 19, 22, 23, 29}, 1: {1, 2, 3, 4, 7, 10, 11, 12, 26, 28, 29, 30, 34, 45, 49, 50, 53, 54}}   # drums, cymbals, rumbles: only the beat counts
NOTES = 27.5 * 2 ** (np.arange(0, 88) / 12)                  # centres of the semitones, from A0

def chip(prefix, trace, rate=RATE * 2, mmc5=(2, 3), internal=True):
    """The sound of a trace. Each sample is the exact mean of the wave in its time. The mixer is that of the NES; the pulses of the MMC5 are as loud as the others."""
    t = np.frombuffer(open(trace, 'rb').read(), np.uint8).reshape(-1, 18).astype(int); n = int(len(t) / FPS * rate)
    at = np.minimum((np.arange(n) / rate * FPS).astype(int), len(t) - 1)
    def wave_of(speed, area):                                # speed: turns each second in each frame; area: integral of the wave up to a phase
        step = speed[at] / rate; p = np.cumsum(step); return (area(p) - area(p - step)) / np.maximum(step, 1e-9)
    def pulse(j):
        c, per = t[:, j * 3], t[:, j * 3 + 1] | (t[:, j * 3 + 2] & 7) << 8; duty = np.array([.125, .25, .5, .75])[c >> 6][at]
        def area(p): whole = np.floor(p); return whole * duty + np.minimum(p - whole, duty)
        return wave_of(CPU / 16 / (per + 1), area) * np.where(per > 7, c & 15, 0)[at]
    def table_area(y): y = np.asarray(y, float); c = np.concatenate([[0], np.cumsum(y)]); return lambda p: np.floor(p) * c[-1] / len(y) + np.interp((p % 1) * len(y), np.arange(len(c)), c) / len(y)
    sq = lambda x: 95.52 / (8128 / np.maximum(x, 1e-9) + 100)
    ext = sum((sq(pulse(j)) for j in mmc5), np.zeros(n))
    if not internal: return ext
    out = sq(pulse(0) + pulse(1)) + ext
    per = t[:, 13] | (t[:, 14] & 7) << 8; tri = wave_of(np.where(t[:, 12] != 0x80, CPU / 32 / (per + 1), 1e-6), table_area([*range(15, -1, -1), *range(16)]))
    noise = 0
    if (t[:, 15] & 15).any():
        r = np.zeros(32767); s = 1
        for i in range(32767): r[i] = s & 1; s = s >> 1 | ((s ^ s >> 1) & 1) << 14
        noise = wave_of(np.array(NOISE)[t[:, 16] & 15] / 32767, table_area(r)) * (t[:, 15] & 15)[at]
    inc = open(prefix + '.inc').read(); table = lambda k: [int(x) for x in inc.split(k + ': .byte ')[1].split('\n')[0].split(',')]
    seg = int(trace.split('.')[-2]); bank = table('seg_dmc')[seg] if seg < 4 else 0; adr, size = table('smp_addr'), table('smp_len')
    data = open(prefix + '.dmc', 'rb').read()[bank * 8192:][:8192]; dmc, level = np.zeros(n), 64
    hits = {k: (t[k, 17] >> 4, data, adr[t[k, 17] & 15], size[t[k, 17] & 15], False) for k in np.flatnonzero(t[:, 17] != 255)}
    for p in open(prefix + '.pieces'):                       # the pieces of the recording, and the first drum after them
        s, k, r, b, q, z = map(int, p.split()); b &= 127; song = open(prefix + ('.dmc' if b in (124, 126) else '.bin' if b < 32 else f'.{b}.hole'), 'rb').read()
        if s == seg: hits[k] = r >> 4, song[(b if b < 32 else (126 - b) // 2 if b in (124, 126) else 0) * 8192:][:8192], q, z, True
    play, hits = hits, sorted(hits)
    dmc[:int(hits[0] / FPS * rate) if len(hits) else n] = level
    for i, k in enumerate(hits):
        a, b = int(k / FPS * rate), int((hits[i + 1] if i + 1 < len(hits) else len(t)) / FPS * rate); speed, data, q, z, reset = play[k]; level = 64 if reset else level
        bits = np.unpackbits(np.frombuffer(data[q * 64:][:z * 16 + 1], np.uint8), bitorder='little').astype(int) * 4 - 2
        w = np.minimum((np.arange(b - a) / rate * DMC[speed]).astype(int), len(bits) - 1); bits = bits[:w[-1] + 1]; y = level + np.cumsum(bits)
        if y.min() < 0 or y.max() > 127:                     # the counter stops at its limits
            for q, x in enumerate(bits.tolist()):
                if 0 <= level + x <= 127: level += x
                y[q] = level
        dmc[a:b] = y[w]; level = int(y[w[-1]])
    return out + 163.67 / (24329 / np.maximum(3 * tri + 2 * noise + dmc, 1e-9) + 100)

def half(x): return x[:len(x) // 2 * 2].reshape(-1, 2).mean(1)

def spectrum(x, rate, frames):
    """Energy in each semitone, ear weighted: long windows for the bass, short ones above."""
    out = np.zeros((frames, len(NOTES)), np.float32); f = NOTES
    A = (12194**2 * f**4 / ((f**2 + 20.6**2) * np.sqrt((f**2 + 107.7**2) * (f**2 + 737.9**2)) * (f**2 + 12194**2))) ** 1.2   # softer than the A curve: music is loud
    for size, lo, hi in ((8192, 0, 36), (4096, 36, 60), (2048, 60, 88)):
        w = np.hanning(size) / size * 2; pad = np.pad(x, (size // 2, size + HOP)); hz = np.arange(size // 2 + 1) * rate / size
        bins = [np.flatnonzero(abs(np.log2(np.maximum(hz, 1) / f[q])) <= 1 / 24) for q in range(lo, hi)]
        for a in range(0, frames, 256):
            k = np.arange(a, min(a + 256, frames)); s = abs(np.fft.rfft(pad[k[:, None] * HOP + np.arange(size)] * w)) ** 2
            for q, b in zip(range(lo, hi), bins):
                out[k, q] = s[:, b].max(1) if len(b) else s[:, int(round(f[q] / rate * size))]
    return out * A[None] ** 2

def flux(x, rate, frames):
    """Attacks in 4 bands, for each eighth of a hop"""
    hop, size = HOP // 4, 1024; n = frames * 4; pad = np.pad(x, (size // 2, size + hop)); hz = np.arange(size // 2 + 1) * rate / size; out = []
    for a in range(0, n, 2048):
        k = np.arange(a, min(a + 2048, n)); s = abs(np.fft.rfft(pad[np.minimum(k[:, None] * hop + np.arange(size), len(pad) - 1)] * np.hanning(size)))
        out.append(np.stack([np.sqrt((s[:, (hz >= lo) & (hz < hi)] ** 2).sum(1)) for lo, hi in ((20, 160), (160, 700), (700, 3000), (3000, 10000))], 1))
    e = np.log1p(np.concatenate(out) / np.mean(np.concatenate(out)) * 10); d = np.maximum(np.diff(e, axis=0, prepend=e[:1]), 0)
    g = np.exp(-.5 * (np.arange(-4, 5) / 1.5) ** 2); return np.stack([np.convolve(d[:, b], g, 'same') for b in range(4)], 1)

def loudness(s): return 10 * np.log10(np.maximum(s, 1e-12))
def peaks(s):
    p = np.pad(s, ((0, 0), (1, 1))); return (s >= p[:, :-2]) & (s >= p[:, 2:])

def load(path, first=0):
    w = wave.open(path); x = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(float) / 32768; return x[first:], w.getframerate()

def resample(x, a, b=RATE):
    n = int(len(x) * b / a); size = len(x); F = np.fft.rfft(x); m = min(len(F), n // 2 + 1); return np.fft.irfft(F[:m], n) * n / size

def original(player, song, seg, seconds, folder):
    out = f'{folder}/original.{seg}'
    if not os.path.exists(out + '.pcm'): subprocess.run([player, song, f'{FIRST[seg]:X}', str(seconds), out], check=True)
    x = np.fromfile(out + '.pcm', '<i2').reshape(-1, 8).astype(np.float32) / 32768; os.remove(out + '.pcm'); return x

class Reference:
    """What is heard in the original"""
    def __init__(self, player, song, seg, seconds, folder):
        self.m = Module(song); self.n = n = int(seconds * RATE / HOP)
        cache = f'{folder}/spectra.{seg}.npz'
        if os.path.exists(cache): z = np.load(cache); self.mix, self.ch, self.flux = z['mix'], z['ch'], z['flux']
        else:                                                # the sound of the 8 channels is big, and goes away once it is measured
            x = original(player, song, seg, seconds, folder); y = x.sum(1); self.mix, self.flux = spectrum(y, RATE, n), flux(y, RATE, n); self.ch = np.stack([spectrum(x[:, c], RATE, n) for c in range(8)])
            np.savez(cache, mix=self.mix, ch=self.ch, flux=self.flux)
        self.ticks = np.fromfile(f'{folder}/original.{seg}.ticks', '<i4').reshape(-1, 34)
        at = np.searchsorted(self.ticks[:, 0], np.arange(n) * HOP, 'right') - 1; self.order = self.ticks[at, 1] >> 8; self.ins = self.ticks[at][:, 2::4].T
        db = loudness(self.mix); self.top = top = np.maximum(np.maximum(db.max(1), np.convolve(db.max(1), np.ones(9) / 9, 'same')), db.max() - 45)[:, None]
        self.heard = []                                      # for each channel: loudness of each note that the other channels do not cover
        for c in range(8):
            tone = ~np.isin(self.ins[c], list(UNPITCHED[seg == 3]))[:, None]
            s = self.ch[c] * tone; d = loudness(s); ok = peaks(s) & (s > .4 * self.mix) & (d > d.max(1, keepdims=True) - 12) & (d > top - 22)
            w = np.where(ok, 10 ** ((d - top) / 20 * .6), 0)
            keep = np.sort(w, 1)[:, -4][:, None]; self.heard.append(np.where(w >= keep, w, 0))
        self.heard = np.stack(self.heard); mid = (NOTES > 220) & (NOTES < 2500)
        fore = np.where(mid, self.heard, 0).sum(2); g = np.ones(21) / 21; fore = np.stack([np.convolve(q, g, 'same') for q in fore])
        self.lead = np.where((np.arange(8)[:, None] == fore.argmax(0)) & (fore.max(0) > 0), 1, 0)[:, :, None] * np.where(mid, self.heard, 0)

    def sections(self, every=4):
        """(first frame, last frame, name): 4 orders each"""
        b = [0, *(np.flatnonzero(np.diff(self.order)) + 1)][::every]; b = [q for q in b if self.n - q > 60] + [self.n]
        return [(i, j, f'{self.order[i]:02X}-{self.order[j-1]:02X} {i*HOP/RATE:5.0f}s') for i, j in zip(b, b[1:])]

    def compare(self, y, silent=0):
        """One dictionary for each section, and the instruments that are lost. y at RATE; silent: frames without music on purpose"""
        n = self.n; s, fl = spectrum(y, RATE, n), flux(y, RATE, n); d = loudness(s)
        top = np.maximum(d.max(1), d.max() - 45)[:, None]; pk = peaks(s) & (d > top - 24); near = pk.copy(); lo = NOTES < 220
        big = pk & (d > top - 12) & (NOTES < 2500); wide = np.pad(self.mix, ((0, 0), (1, 1))); wide = np.maximum(wide[:, 1:-1], np.maximum(wide[:, :-2], wide[:, 2:]))
        wrong = np.where(big & (loudness(wide) < self.top - 26), 10 ** ((d - top) / 20 * .6), 0); right = np.where(big, 10 ** ((d - top) / 20 * .6), 0)
        got = self.heard * near; led = self.lead * near; out = []
        def chroma(q):
            band = (NOTES > 110) & (NOTES < 2500); v = np.zeros((n, 12))
            for k in np.flatnonzero(band): v[:, k % 12] += q[:, k]
            v = np.sqrt(v); return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
        cs = (chroma(self.mix) * chroma(s)).sum(1); lm, ls = loudness(self.mix.sum(1)), loudness(s.sum(1))
        use = np.arange(n) >= silent; bands = [NOTES < 180, (NOTES >= 180) & (NOTES < 900), NOTES >= 900]
        ref = [loudness(q[use].sum(1).mean()) for q in (self.mix, s)]
        def row(sel, name):
            w = 10 ** (lm / 20) * sel; pct = lambda a, b: 100 * a[:, sel].sum() / max(b[:, sel].sum(), 1e-9); f = np.repeat(sel, 4)
            a, b = self.flux[f], fl[f]; a, b = a - a.mean(0), b - b.mean(0)
            miss = (abs(np.maximum(d[sel] - top[sel], -24) - (loudness(self.mix[sel]) - self.top[sel]))[None] * self.heard[:, sel]).sum() / max(self.heard[:, sel].sum(), 1e-9)
            r = dict(name=name, notes=pct(got, self.heard), lead=pct(led, self.lead), bass=pct(got[:, :, lo], self.heard[:, :, lo]), chord=100 * (cs * w).sum() / w.sum(),
                     beat=100 * np.maximum((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum() + 1e-9), 0), false=100 * wrong[sel].sum() / max(right[sel].sum(), 1e-9), level=miss)
            for k, q in zip(('low', 'mid', 'high'), bands):
                r[k] = loudness(s[sel][:, q].sum() / s[sel].sum()) - loudness(self.mix[sel][:, q].sum() / self.mix[sel].sum())
            r['loud'] = loudness(s[sel].sum(1).mean()) - ref[1] - loudness(self.mix[sel].sum(1).mean()) + ref[0]; return r
        for i, j, name in self.sections():
            sel = use & (np.arange(n) >= i) & (np.arange(n) < j)
            if sel.sum() > 20: out.append(row(sel, name))
        out.append(row(use, 'whole song')); lost = {}
        for c in range(8):
            for q in set(self.ins[c]) - {0}:
                k = use & (self.ins[c] == q); a = lost.setdefault(int(q), [0., 0.]); a[0] += self.heard[c][k].sum(); a[1] += got[c][k].sum()
        return out, lost

COLS = ('notes', 'lead', 'bass', 'chord', 'beat', 'false', 'level', 'low', 'mid', 'high', 'loud')
def show(rows):
    print(' ' * 13 + ''.join(f'{c:>7}' for c in COLS))
    for r in rows: print(f'{r["name"]:13}' + ''.join(f'{r[c]:7.1f}' if i < 6 else f'{r[c]:+7.1f}' for i, c in enumerate(COLS)))

def main(player, song, prefix, seg, folder, wav=None, first=0, top=1):
    os.makedirs(folder, exist_ok=True); seg = int(seg); trace = f'{prefix}.{seg}.trace'; frames = os.path.getsize(trace) // 18
    ref = Reference(player, song, seg, frames / FPS, folder)
    t = np.frombuffer(open(trace, 'rb').read(), np.uint8).reshape(-1, 18); sound = ((t[:, [0, 3, 6, 9]] & 15).any(1)) | (t[:, 12] != 0x80) | (t[:, 17] != 255)
    silent = int(np.argmax(sound) / FPS * RATE / HOP) if seg == 0 else 0
    if wav:                                                  # the peak of the recording was brought to 30000 of 32768: `top` is what it was
        x, r = load(wav, int(first)); x = x * 32768 / 30000 * float(top); a = resample(x, r); b = chip(prefix, trace, r, internal=False); m = min(len(b), len(x))
        b = resample(x[:m] + b[:m], r)
    else: a = half(chip(prefix, trace, mmc5=())); b = a + half(chip(prefix, trace, internal=False))
    for name, y in (('2 pulses, as in jsnes and on a western NES', a), ('4 pulses, with the MMC5', b)):
        y = y - np.mean(y); rows, lost = ref.compare(y, silent); print(f'segment {seg}, {name}'); show(rows)
        if os.environ.get('MISSING'):
            for q, (h, g) in sorted(lost.items(), key=lambda z: z[1][1] - z[1][0]):
                if h > 1: print(f'   instrument {q:2} {ref.m.samples[q].name[:26]:26} weight {h:7.0f}, heard {100*g/h:3.0f}')

if __name__ == '__main__': main(*sys.argv[1:])
