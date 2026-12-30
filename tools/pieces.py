# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Orders of a song that the NES plays as a recording, all channels together, on the DPCM channel: for tools/music.py.
The recording is cut in pieces of 8 rows, and the pieces with the same notes are kept once. A piece starts on a frame, so the one before
is cut after 27 or 28 frames: there the sound goes to the middle level for less than a millisecond, and nothing clicks.
The bits are the best ones, not the nearest at each step: all the 64 levels of the channel are followed together (Viterbi)."""
import os, subprocess, tempfile
from multiprocessing import Pool
import numpy as np

CYCLES, FRAME, CPU, RATE = {15: 54, 14: 72, 12: 106}, 29780.5, 1789772.7, 44200     # speeds of the DPCM: 33.1, 24.9 and 16.9 kHz

def encode(y, w):
    """y: the sound, 0 is the middle level; w: how much each sample counts. The bits, 1 = up by 2"""
    levels = np.arange(64) * 2 - 64.; cost = np.full(64, 1e18); cost[32] = 0; back = np.zeros((len(y), 64), bool); end = np.full(1, 1e18)
    for i in range(len(y)):
        up, down = np.concatenate((end, cost[:-1])), np.concatenate((cost[1:], end))
        back[i] = up < down; cost = np.where(back[i], up, down) + w[i] * (levels - y[i]) ** 2
    s, bits = int(cost.argmin()), np.zeros(len(y), np.uint8)
    for i in range(len(y) - 1, -1, -1): bits[i] = back[i, s]; s += -1 if back[i, s] else 1
    return np.packbits(bits, bitorder='little').tobytes()

def piece(job):
    """x: the sound at RATE, with .05 s more before and after; lengths: after how many frames it can be cut; gain; speed"""
    x, lengths, gain, speed = job; cycles = CYCLES[speed]; fs = CPU / cycles; size = min(255, int(np.ceil((max(lengths) * FRAME / cycles / 8 - 1) / 16))) * 16 + 1; n = size * 8
    f = np.fft.rfftfreq(len(x), 1 / RATE) + 1e-6; x = np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (70 / f) ** 4) / np.sqrt(1 + (f / 9000) ** 8), len(x))
    y = np.interp((.05 + np.arange(n) / fs) * RATE, np.arange(len(x)), x) * gain; w = np.ones(n); y *= np.clip(np.arange(n) / fs / .0003, 0, 1)
    for k in lengths: d = abs(np.arange(n) - k * FRAME / cycles) / fs; y *= np.clip((d - .0004) / .0005, 0, 1); w[d < .0004] = 30
    return encode(60 * np.tanh(y / 60), w)

def render(player, source, seconds):
    """The original: 8 channels at RATE, and which instrument each one plays"""
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run([player, source, '0', str(seconds), f'{folder}/x', str(RATE)], check=True)
        sound, ticks = np.fromfile(f'{folder}/x.pcm', '<i2').reshape(-1, 8), np.fromfile(f'{folder}/x.ticks', '<i4').reshape(-1, 34)
    return sound, ticks

def cutter(original, keep=None):
    """A function (seconds, frames) -> that sound, with .05 s more before and after. keep: only these instruments"""
    sound, ticks = original
    def cut(t, frames):
        a, b = int((t - .05) * RATE), int((t + frames / 60.0988 + .05) * RATE); x = sound[a:b].astype(np.float32) / 32768
        if keep: x *= np.isin(ticks[np.searchsorted(ticks[:, 0], np.arange(a, b), 'right') - 1][:, 2::4], keep)
        return x.sum(1)
    return cut

def split(cut, t, frames):
    """The longest piece is 59 frames: a longer sound is cut in two where it is quietest. Returns (first frame, frames) of each"""
    if frames <= 59: return [(0, frames)]
    assert frames <= 118, 'more than two pieces'
    k = min(range(frames - 59, 60), key=lambda k: np.abs(cut(t + k / 60.0988, 0)[int(.049 * RATE):int(.051 * RATE)]).mean())
    return [(0, k), (k, frames - k)]

def notes(m, o, rows, keep=None):
    """What makes two places sound the same; C, the jump to the next order, makes no sound"""
    return tuple((r - rows[0], x.note, x.ins, x.vol, x.cmd * (x.cmd != 3), x.arg * (x.cmd != 3)) for r in rows for x in m.patterns[m.orders[o]][r][:8] if not keep or x.ins in keep)

def encoded(jobs, function=piece):
    with Pool(min(8, os.cpu_count())) as p: return p.map(function, jobs, 1)

def drum(job):
    """Drums that start together, for at most these frames, at a speed of the DPCM: (sample, Hz, volume, peak, highest frequency, seconds) of each one.
    Softer and without the highest frequencies the bits can follow the wave: as loud as the channel can play they could not, and the drum was only distortion"""
    mix, frames, rate = job; fs = CPU / CYCLES[rate]; size = min(255, int(min(max(d[5] for d in mix), frames / 60.0988) * fs / 8 / 16)); n = (size * 16 + 1) * 8; y = np.zeros(n)
    for s, hz, volume, peak, top, seconds in mix:
        x = np.frombuffer(s.data, np.uint8).astype(float) - 128; x = np.append(x - x.mean(), np.zeros(4096)); f = np.fft.rfftfreq(len(x), 1 / hz) + 1e-6
        x = np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (35 / f) ** 4) / np.sqrt(1 + (f / top) ** 6), len(x)); long = min(n, int(seconds * fs))
        x = np.interp(np.arange(long) * hz / fs, np.arange(len(x)), x, right=0) * np.minimum(1, (long - np.arange(long)) / (long * .4)); y[:long] += x * peak * volume / max(abs(x).max(), 1e-9)
    if len(mix) > 1: y *= min(1, max(d[3] * d[2] for d in mix) * 1.15 / abs(y).max())
    y *= np.clip((n - 8 - np.arange(n)) / fs / .008, 0, 1); w = np.ones(n); w[-8:] = 30; return encode(y, w)

def drums(jobs): return encoded(jobs, drum) if jobs else []

def record(original, m, starts, end, once, gains, speed):
    """starts: (seconds, order, row, frame) of each piece; end: frame where the song goes on as usual.
    speed: of the DPCM; once: orders with a sound that must not be cut each 8 rows. Returns the pieces, and frame -> piece"""
    cut, jobs, at, ids = cutter(original), [], {}, {}
    alone = [s for s in starts if s[1] in once]; starts = [s for s in starts if s[1] not in once]
    if alone:
        t, _, _, a = alone[0]
        for k, length in split(cut, t, (starts[0][3] if starts else end) - a): at[a + k] = len(jobs); jobs.append((cut(t + k / 60.0988, 60), {length}, gains[1], speed))
    for (t, o, r, frame), after in zip(starts, [s[3] for s in starts[1:]] + [end]):
        key = notes(m, o, range(r, r + 8))
        if key not in ids: ids[key] = len(jobs); jobs.append((cut(t, 29), set(), gains[0], speed))
        jobs[ids[key]][1].add(after - frame); at[frame] = ids[key]
    return encoded(jobs), at

def voices(original, m, spans, keep):
    """A voice over the music: only the drums are recorded with it, the other channels go on.
    spans: (seconds, order, first row, last row + 1, frame, frame of the end, gain). Returns the pieces, and frame -> piece"""
    cut, jobs, at, ids = cutter(original, keep), [], {}, {}
    for t, o, a, b, frame, end, gain in spans:
        key = notes(m, o, range(a, b), keep)
        if key not in ids:
            parts = split(cut, t, end - frame); ids[key] = [(k, len(jobs) + i) for i, (k, _) in enumerate(parts)]
            jobs += [(cut(t + k / 60.0988, 60), {length}, gain, 15) for k, length in parts]
        else: jobs[ids[key][-1][1]][1].add(end - frame - ids[key][-1][0])
        at.update({frame + k: i for k, i in ids[key]})
    return encoded(jobs), at

def loop(cut, begin, end, frames):
    """The most even place of the song between begin and end (seconds) that can go round after these frames, and the sound there, for 1 round at RATE.
    The end fades into what comes before the beginning: two different sounds, so the sum of the squares of the two volumes stays 1"""
    x = cut(begin, round((end - begin) * 60.0988))[int(.05 * RATE):]; long, mix = round(frames / 60.0988 * RATE), int(.3 * RATE); f = np.fft.rfftfreq(len(x), 1 / RATE) + 1e-6
    x = np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (22 / f) ** 6) / np.sqrt(1 + (f / 2500) ** 6), len(x)); best = None
    high = np.fft.irfft(np.fft.rfft(x) * (f > 600), len(x)); hit = np.sqrt((high[:len(high) // 441 * 441].reshape(-1, 441) ** 2).mean(1))         # a hit would come back at each round
    for s in range(mix, len(x) - long, RATE // 50):
        a, b = x[s - mix:s:8], x[s + long - mix:s + long:8]; level = np.sqrt((x[s:s + long] ** 2).reshape(-1, long // 8)[:8].mean(1)) if long % 8 == 0 else np.array([np.sqrt((q ** 2).mean()) for q in np.array_split(x[s:s + long], 8)])
        worst = ((a - b) ** 2).mean() / ((a ** 2).mean() + (b ** 2).mean()) + 2 * level.std() / level.mean() + .15 * hit[(s - mix) // 441:(s + long) // 441].max() / np.median(hit)
        if best is None or worst < best[0]: best = worst, s
    soft = np.sqrt(np.convolve(high ** 2, np.hanning(RATE // 10) / (RATE // 20), 'same')); x -= high * (1 - np.minimum(1, 1.1 * np.median(soft) / soft))      # what swells would beat time
    s = best[1]; y = x[s:s + long].copy(); u = np.linspace(0, np.pi / 2, mix); y[-mix:] = y[-mix:] * np.cos(u) + x[s - mix:s] * np.sin(u); return y, begin + s / RATE

def background(job):
    """A piece of a sound that goes on in the next one: it ends by itself just before the frame, at the middle level, where the next one starts"""
    y, size = job; w = np.ones(len(y)); w[-3:] = 300; return encode(y, w)

def drone(original, begin, end, lengths, peak, hit=None):
    """A low sound that goes round, in pieces of these frames. The time is bent by some thousandths of a second, so the wave crosses the middle where the pieces meet.
    hit: (seconds, its lengths, piece it comes in place of, piece after it): the sound of that moment, that fades from the loop and back to it, at the speed 14: there is no room for more"""
    y, place = loop(cutter(original), begin, end, sum(lengths)); gain = peak / abs(y).max(); y *= gain; long = len(y); zero = np.flatnonzero((y >= 0) != (np.roll(y, -1) >= 0))
    joints = np.cumsum([0, *lengths]) / 60.0988 * RATE; near = [zero[abs(zero - j).argmin()] for j in joints[:-1]]
    if joints[0] - near[0] == 0 or abs(near[0]) > 900: near[0] = zero[0]
    near = np.array([*near, near[0] + long], float); jobs = []; t = np.arange(-long, 2 * long); wave = np.tile(y, 3)
    def job(k, a, b, wave, t, cycles=CYCLES[15]):
        size = int((k * FRAME - 8 * cycles - 150) // (128 * cycles)); n = (size * 16 + 1) * 8; assert size <= 255
        at = a + (b - a) * np.arange(1, n + 1) / n; jobs.append((np.interp(at, t, wave), n))
    for k, a, b in zip(lengths, near, near[1:]): job(k, a, b, wave, t)
    print(f'    drone: from {place:.2f} s, joints moved by at most {abs(near - joints).max() / RATE * 1000:.1f} ms, cycles left {[round(k * FRAME - j[1] * CYCLES[15]) for k, j in zip(lengths, jobs)]}')
    if hit:
        when, sizes, old, new = hit; n = round(sum(sizes) / 60.0988 * RATE); edge = int(.05 * RATE); x = cutter(original)(when, sum(sizes)); f = np.fft.rfftfreq(len(x), 1 / RATE) + 1e-6
        x = np.fft.irfft(np.fft.rfft(x) / np.sqrt(1 + (22 / f) ** 6) / np.sqrt(1 + (f / 2500) ** 6), len(x))[edge:edge + n] * gain
        u = np.arange(n) / RATE; come, go = np.clip(u / .06, 0, 1), np.clip((u[-1] - u) / .15, 0, 1); i = np.arange(n)
        x = x * np.sin(come * np.pi / 2) * np.sin(go * np.pi / 2) + np.interp(near[old] + i, t, wave) * np.cos(come * np.pi / 2) + np.interp(near[new] + i - n, t, wave) * np.cos(go * np.pi / 2)
        top = abs(x).max(); x = np.where(abs(x) > 40, np.sign(x) * (40 + 20 * np.tanh((abs(x) - 40) / 20)), x); x[0] = x[-1] = 0; zero = np.flatnonzero((x[:-1] >= 0) != (x[1:] >= 0))
        meet = [0, *(zero[abs(zero - j).argmin()] for j in np.cumsum(sizes)[:-1] / 60.0988 * RATE), n - 1]
        for k, a, b in zip(sizes, meet, meet[1:]): job(k, a, b, x, i, CYCLES[14])
        print(f'    hit: peak {top:.0f} of 62 before it is made softer')
    return encoded(jobs, background)
