# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""S3M module -> stream of sound chip commands, one packet for each NTSC frame.
The module is played tick by tick, its voices are arranged for 4 pulses, triangle, noise
and DPCM, and only the registers that change are written. src/music.s reads the stream.
Usage: music.py build/original output_prefix MUSIC0.S3M MUSIC1.S3M"""
import math, sys
import numpy as np
import pieces
from s3m import Module

FPS, CPU, BANK = 60.0988, 1789772.7, 8192
HOLES = {35: (448, BANK), 43: (5184, BANK), 83: (1984, BANK), 85: (5120, BANK), 100: (1856, 6272), 103: (6208, BANK), 104: (6144, BANK), 111: (5888, BANK), 125: (5440, BANK)}
# room left in banks of the graphics: bank, where it begins and ends; the same in cfg/mmc5.cfg
DMC_RATES = [CPU / x for x in (428,380,340,320,286,254,226,214,190,160,142,128,106,84,72,54)]
NOISE = [CPU / x for x in (4,8,16,32,64,96,128,160,202,254,380,508,762,1016,2034,4068)]

P, T, N, D = 'pulse', 'triangle', 'noise', 'dpcm'

CHORD = .5                                      # how much the notes of a chord after the first count, when there are not enough pulses

class Song:
    """How a module is played on the NES.
    parts: role, pitch in Hz of the sample at C-4 (pulses, triangle) or its brightness (noise), duty, gain
    a tuple of (Hz, strength) in the place of the pitch: the notes that are heard in the sample, a chord
    segments: orders where the demo starts the song; silent: start order -> first order heard
    drums: DPCM samples as (instrument, speed at which it is recorded, seconds, (peak, highest Hz) of the loud and of the soft one, or their loudness: these are
      as loud as the channel can play, and distorted. They are only for the place below, elsewhere the instrument is among the hits)
    liked: (first (order, row), first after it) of a place that already sounds right: nothing changes there
    clear: instrument -> Hz at C-4 outside that place, an octave higher: lower, a pulse is only a buzz, often on the same note as the triangle
    beat: instrument -> (Hz at C-4, frames): outside that place, its notes also start with a short bass, where no other one plays
    goes_on: start order -> order where the song goes on when the segment ends, in the segment of order 12; until: start order -> first order left out
    fade: seconds in which a noise fades; under: its loudest level against the melody
    bass: instruments that also go to the triangle, the first ones win: (instrument, Hz at C-4)
    recorded: (first order, last, speed of the DPCM, gain) that are played as a recording (tools/pieces.py); once: those with a voice; aloud: the gain of that voice
    voices: (order, first row, last row + 1, gain) recorded with only the drums and the instruments in voice, while the other channels go on
    loud, lift: volume of the pulses = (loud * strength) to the power lift; below 1, quiet voices come forward
    hold, stay: how much stronger a voice must be to take the place of another on the 4 pulses, and on the 2 internal ones
    plain: rules for places where the loudest voices, changing at each row, are only confusion: there each pulse of the console keeps its own line.
      (segment, first (order, row), first after it, lines of the pulses, lines of the triangle); the first lines that play win
      a line: (instruments, channels or None = all, Hz at C-4, duty, gain, frames of its decay or None); on the triangle, instead of the last three, how many frames it lasts or None = as long as its sample
    hits: each drum with a sample of its own: encoded at 33.1 kHz with the best bits in the plain places, at 16.9 elsewhere. Instrument -> (peak, highest Hz, seconds)"""
    loud, lift, hold, stay = 1.4, 1, 1.5, 1.15
    under, silent, fade, same, noise, bass, attack, goes_on, until = .4, {}, {}, {}, 1, [], .3, {}, {}
    stab = {}                                    # instrument -> (first (order, row), first after it, its chord there), in the place of the pitch in parts
    drone, lead = None, 0
    recorded, once, aloud, voices, voice, plain, hits = [], (), 260, [], (), [], {}
    liked, clear, beat = ((0xFF, 0), (0xFF, 0)), {}, {}

class Song0(Song):
    segments = [0x02, 0x12, 0x46]
    # The module jumps from its last order to 21, for ever, and from the end of the hidden part to 19
    goes_on, until = {0x12: 0x21, 0x46: 0x19}, {0x46: 0x19}
    # The opening swells for 38 seconds with hardly a note: on the NES it is a recording that
    # goes round (`drone`), and the voices stay silent, but keep their time, until order 5. It also sounds better without any noise
    silent, noise = {0x02: 5}, 0
    drone = 0x02, 28.3, 32.75, (49, 49, 49, 36, 36, 23), 38
    hit = 4 * 64 + 28, (35,), 4, 1, 4     # the deep hit before the music, recorded: its row, frames, first piece of the loop at the start, pieces that it takes the place of and that comes after
    lead = 128                                # rows of the orders 0 and 1, with only that sound, on a black screen: they come before the first segment
    @staticmethod
    def opening(frames):
        """The first music comes in over the low sound, that ends only with the first drum: so no triangle under it,
        only a soft cymbal. The last frame stays as it is: the packets after it count on its registers"""
        at = {g['r']: k for k, g in enumerate(frames) if g['r']}; music = at[5, 0]
        for k, g in enumerate(frames[:-1]):
            g['t'] = None
            if 0 <= (n := k - music) < 110: g['n'] = (1 if n < 15 or n >= 75 else 2) << 4 | 4
    parts = {
        1: (P, 464.3, 0, .60),  5: (P, 462.4, 0, .75), 12: (P, 232.0, 0, .80), 13: (P, 464.5, 1, .90),
        4: (P, 928.0, 0, .70), 14: (P, 232.2, 0, .80),
        9: (P, ((341., 1), (230., .8), (459., .5)), 2, .22), 17: (P, ((341., 1), (230., .8), (459., .5)), 2, .22),
        8: (T, 314.0, 0, .60), 16: (T, 314.0, 0, .60), 2: (T, 115.2, 0, 1.0),
        6: (D, 282, 0, .8), 10: (D, 211, 0, .8), 18: (D, 211, 0, .8), 11: (D, 1649, 0, .8),
    }
    drums = [(6, 1, .33, ((36, 2400), (20, 2400))), (10, 1, .30, ((36, 2600), (20, 2600))), (11, 1, .20, ((32, 3000), (20, 3000)))]
    same = {18: 10}
    # Before, 4 to 7 voices took turns on the 2 pulses, and the bass was an octave too high
    lines = [
        ((5,), (0, 6), 462.4, 0, .85, None), ((12,), None, 232., 2, .75, None), ((13,), None, 464.5, 1, .75, None), ((4,), None, 928., 0, .5, 12),
        ((1,), None, 464.3, 1, .75, None), ((14,), None, 232.2, 1, .8, None), ((9, 17), None, 460., 1, .35, None), ((5,), None, 462.4, 0, .6, None)]
    # The horn on a pulse is an octave higher than on the triangle: at 230 Hz the two held the same low note
    # From order 2C the bass holds long chords, and there it is the octave above that is heard
    horn = (9, 17), None, 230., None
    plain = [(1, (0x12, 0), (0x2C, 0), lines, [((2,), None, 57.6, None), horn]), (1, (0x2C, 0), (0x37, 0), lines, [((2,), None, 115.2, None), horn]),
             (1, (0x37, 0), (0xFF, 0), lines, [((2,), None, 57.6, None), horn])]
    hits = {6: (36, 2700, .33), 10: (36, 3000, .30), 11: (30, 3200, .16)}

class Song1(Song):
    hold, stay = 1.2, 1.35
    segments, place = [0x00], 0x19           # its place in a page: part 04 has no time to spare, and lost a frame when the stream crossed pages elsewhere
    parts = {
        25: (P, 462.4, 0, .95), 33: (P, 259.7, 0, 1.0), 32: (P, 261.6, 0, .50), 51: (P, 96.6, 0, .75),
        5: (P, 32.1, 0, .62), 48: (P, ((308.4, 1), (154.3, .9), (463., .7)), 2, .40),
        46: (P, ((388., 1), (259., .9), (308.4, .8)), 2, .40), 47: (P, ((463., 1), (232., .9), (308.4, .9)), 2, .40),
        27: (P, 196.0, 2, .45), 19: (P, ((243., 1), (164., 1)), 1, .16), **{i: (P, 173.4, 0, .45) for i in range(35, 45)},
        8: (T, 43.3, 0, 1), 9: (T, 43.3, 0, 1), 24: (T, 57.6, 0, 1),
        28: (N, 5790, 0, .5),
        11: (D, 573, 0, 0), 12: (D, 291, 0, 0), 3: (D, 2000, 0, 0), 1: (D, 1624, 0, 0), 7: (D, 749, 0, 0),
    }
    bass = [(8, 43.3), (9, 43.3), (51, 48.3), (24, 57.6)]
    drums = [(11, 2, .20, ((36, 3000),)), (12, 2, .30, ((36, 3000),)), (3, 2, .14, ((32, 3500), (20, 3500))), (1, 2.53, .35, (1, .5)), (7, 1.5, .35, (1, .5))]
    liked = (0x3E, 0), (0x44, 13)            # the plasma
    clear, beat = {5: 64.2, **{i: 346.8 for i in range(35, 45)}}, {5: (32.1, 5)}
    # The orchestra hit after the first break: a console only plays the first note of the chord, and the highest one alone was a beep.
    # The strongest note of the sample is the octave below
    stab = {48: ((0x0F, 0), (0x11, 0), ((154.3, .75), (308.4, .6), (463., .5)))}
    fade, under, attack = {28: .02}, .3, 0
    # "I am not an atomic playboy", alone, then the riff of the guitars: with only two pulses it was the part farthest from the original
    # At 4:21 the two guitars again, faster than the pulses can follow
    # The riff was a recording too, but there the noise of the DPCM, above 2500 Hz, was as loud as the music
    recorded, once = [(0x34, 0x34, 15, 200)], (0x34,)
    plain = [
        # The two guitars of the riff, an octave higher where the pulses are clear, and under them the low one on the triangle
        (3, (0x35, 0), (0x3D, 0), [((51,), (0,), 193.2, 1, .80, None), ((5,), (7,), 64.2, 2, .50, None)], [((5,), (7,), 32.1, 5)]),
        (3, (0x44, 13), (0x4F, 0), [((5,), (7,), 64.2, 1, .75, 14), ((51,), (2,), 193.2, 2, .70, 20), ((5,), (5,), 64.2, 1, .75, 14)], [((8, 9), None, 43.3, None), ((51,), (2,), 48.3, 12)]),
        (3, (0x4F, 0), (0x58, 0), [((51,), (2,), 193.2, 1, .80, 14), ((5,), (7,), 64.2, 2, .50, None)], [((5,), (7,), 32.1, 5)])]
    hits = {1: (40, 3500, .30), 3: (32, 5000, .14), 7: (38, 3500, .35), 11: (36, 3500, .20), 12: (36, 3500, .30)}
    # "Get down" at 1:19, a voice at 5:03 and its end again at 5:10, and a shout, or a hit, in the last minutes
    voice = 49, 54, 4
    voices = [(0x1A, 16, 32, 200), (0x58, 16, 29, 260), (0x59, 16, 24, 260), (0x4D, 48, 55, 200), (0x4E, 48, 55, 200), *((o, 56, 64, 200) for o in (0x4F, 0x50, 0x53, 0x54)),
              *((o, 58, 64, 200) for o in (0x5D, 0x5E, 0x5F)), (0x60, 58, 62, 200)]

PERIODS = [1712,1616,1524,1440,1356,1280,1208,1140,1076,1016,960,907]

class Voice:
    def __init__(self):
        self.ins = self.vol = self.mem = self.vibpos = self.vib = self.serial = self.info = self.cmd = self.retrig = 0
        self.per = self.base = self.target = self.pos = 0.; self.c2 = 8363; self.arp = 0; self.on = False; self.delay = None

def simulate(m, start):
    """Yields (seconds, order, row or None, voices) for each tick."""
    v = [Voice() for _ in range(32)]; speed, tempo = m.speed, m.tempo
    o, row, now, seen = start, 0, 0., set()
    trig_offset = lambda c: (c.info or c.mem) * 256
    def note(c, x):
        if x.ins and x.ins < len(m.samples):
            c.ins = x.ins; c.vol = m.samples[x.ins].volume; c.c2 = m.samples[x.ins].c2spd or 8363
        if x.vol is not None: c.vol = min(x.vol, 64)
        if x.note == 254: c.on = False
        elif x.note is not None:
            per = 8363 * 16 * (PERIODS[x.note % 12] / 2 ** (x.note // 12)) / c.c2
            if x.cmd in (7, 12) and c.on: c.target = per
            else:
                c.per = c.target = per; c.pos = 0.; c.vibpos = 0; c.serial += 1; c.on = True; c.retrig = 0
        if x.cmd == 15: c.pos = float(trig_offset(c))
    while True:
        while o < len(m.orders) and m.orders[o] == 254: o += 1
        if o >= len(m.orders) or m.orders[o] == 255 or (o, row) in seen: return
        seen.add((o, row)); cells = m.patterns[m.orders[o]][row]; jump = brk = None
        for c, x in zip(v, cells):
            c.cmd, c.info, c.delay, c.vib, c.arp = x.cmd, x.arg, None, 0, 0
            if x.arg: c.mem = x.arg
            if x.cmd == 1 and x.arg: speed = x.arg
            elif x.cmd == 20 and x.arg >= 32: tempo = x.arg
            elif x.cmd == 2: jump = x.arg
            elif x.cmd == 3: brk = (x.arg >> 4) * 10 + (x.arg & 15)
            if x.cmd == 19 and x.arg >> 4 == 13: c.delay = x.arg & 15, x
            else: note(c, x)
        for tick in range(speed):
            for c in v:
                a, hi, lo = c.mem, c.mem >> 4, c.mem & 15
                if c.delay and c.delay[0] == tick: note(c, c.delay[1])
                if c.cmd in (4, 11, 12):                                # volume slide
                    if lo == 15 and hi: dv = hi if tick == 0 else 0
                    elif hi == 15 and lo: dv = -lo if tick == 0 else 0
                    else: dv = -lo if lo else hi                         # 1.300 modules slide on tick 0 too
                    c.vol = max(0, min(64, c.vol + dv))
                if c.cmd in (5, 6):                                     # pitch slide
                    s = 1 if c.cmd == 5 else -1
                    if a >= 0xF0: c.per += s * lo * 4 if tick == 0 else 0
                    elif a >= 0xE0: c.per += s * lo if tick == 0 else 0
                    elif tick: c.per += s * a * 4
                    if c.per < 64: c.per = 64.
                    c.target = c.per
                if c.cmd in (7, 12) and tick and c.target:              # slide to note
                    st = (c.porta if c.cmd == 12 and hasattr(c, 'porta') else a) * 4
                    if c.cmd == 7: c.porta = a
                    c.per = min(c.target, c.per + st) if c.per < c.target else max(c.target, c.per - st)
                if c.cmd in (8, 11, 21):                                # vibrato
                    if c.cmd != 11: c.vs, c.vd = hi or getattr(c, 'vs', 0), lo or getattr(c, 'vd', 0)
                    c.vib = math.sin(c.vibpos * math.pi / 32) * getattr(c, 'vd', 0) * 8 / (4 if c.cmd == 21 else 1)
                    if tick: c.vibpos = (c.vibpos + getattr(c, 'vs', 0)) & 63
                if c.cmd == 10: c.arp = (0, hi, lo)[tick % 3]
                if c.cmd == 17 and lo:                                  # retrigger
                    c.retrig += 1
                    if c.retrig >= lo:
                        c.retrig = 0; c.pos = 0.; c.serial += 1
                        c.vol = max(0, min(64, [c.vol, c.vol-1, c.vol-2, c.vol-4, c.vol-8, c.vol-16, c.vol*2//3, c.vol//2,
                                                c.vol, c.vol+1, c.vol+2, c.vol+4, c.vol+8, c.vol+16, c.vol*3//2, c.vol*2][hi]))
                if c.cmd == 19 and c.info >> 4 == 12 and tick == c.info & 15: c.on = False
            yield now, o, row if tick == 0 else None, v
            dt = 2.5 / tempo; now += dt
            for c in v:
                if c.on and c.per > 0: c.pos += hertz(c) * dt
        if jump is not None or brk is not None: o, row = (o + 1 if jump is None else jump), brk or 0
        else:
            row += 1
            if row == 64: o, row = o + 1, 0

def hertz(c):
    """Speed at which the sample is played."""
    return 14317056 / max(c.per + c.vib, 32) * 2 ** (c.arp / 12)

class Loudness:
    """Loudness of a sample over time, 0 to 1."""
    def __init__(self, s):
        self.s, self.step = s, 256; x = np.frombuffer(s.data, np.uint8).astype(float) - 128
        n = max(1, len(x) // self.step); w = max(1024, int(s.c2spd / 30))
        e = [np.sqrt((x[max(0, i*self.step + 128 - w//2):i*self.step + 128 + w//2] ** 2).mean()) for i in range(n)]
        self.env = np.array(e) / max(max(e), 1)
    def at(self, pos):
        s = self.s
        if s.loop and pos >= s.end: pos = s.begin + (pos - s.begin) % (s.end - s.begin)
        i = int(pos) // self.step
        return float(self.env[i]) if i < len(self.env) else 0. if pos >= s.length else float(self.env[-1])

def rough_dpcm(s, level, speed, seconds):
    """The drums as they were: the waves are too loud and too steep for the bits, that go up and down one after the other"""
    x = np.frombuffer(s.data, np.uint8).astype(float) - 128; x -= x.mean()
    n = int(len(x) / s.c2spd / speed * DMC_RATES[12]); y = np.interp(np.arange(n) * len(x) / n, np.arange(len(x)), x)
    y = y[:int(seconds * DMC_RATES[12])]; n = len(y)
    y *= level * 60 / abs(y).max(); y *= np.minimum(1, (n - np.arange(n)) / (n * .15))
    n = min((n // 8 // 16 * 16 + 1) * 8, 4081 * 8); y = np.resize(np.append(y, np.zeros(max(0, n - len(y)))), n)
    out, lev = [], 0.
    for t in y: b = t > lev; out.append(b); lev = max(-62, min(62, lev + (2 if b else -2)))
    return np.packbits(np.array(out), bitorder='little').tobytes()

def struck(voices, hits, state):
    """The drums that start in this frame, at most the two loudest: (instrument, semitones above C-4, volume). Each note starts one only once"""
    drums = []
    for i, c in enumerate(voices[:8]):
        if c.on and c.ins in hits and state['hits'].get(i) != c.serial:
            state['hits'][i] = c.serial
            if c.vol >= 12 and c.pos < 3000: drums.append((c.ins, round(12 * math.log2(hertz(c) / 8363)), min((20, 36, 64), key=lambda v: abs(v - c.vol))))
    best = sorted({(-d[2], *d) for d in drums})[:2]; best = [d for d in best if d[0] <= best[0][0] * .7]
    return tuple(sorted(d[1:] for d in best)) or None

def plain(rule, voices, m, env, song, state, k):
    """The packet of a frame in a plain place. A line comes in only with a new note, and keeps its pulse until it is silent"""
    _, _, _, lines, low = rule; born, slots, found = state['born'], state['slots'], []
    def play(ins, channels):
        for i, c in enumerate(voices[:8]):
            if c.on and c.ins in ins and (channels is None or i in channels) and m.samples[c.ins] and m.samples[c.ins].data:
                yield (i, c.ins), k - born.setdefault((i, c.serial), k), c, hertz(c) / m.samples[c.ins].c2spd, c.vol / 64 * env[c.ins].at(c.pos) ** .7
    for i, c in enumerate(voices[:8]): born.setdefault((i, c.serial), k)
    for n, (ins, channels, tone, duty, gain, decay) in enumerate(lines):
        notes = []
        for key, age, c, hz, amp in play(ins, channels):
            amp *= gain * (.35 + .65 * math.exp(-age / decay) if decay else 1); f = tone * hz
            while f < 90: f *= 2
            while f > 3000: f /= 2
            if amp > (.05 if key in slots else .12) and (key in slots or age < 4): notes.append((key, amp, f, duty))
        found += [(n if i == 0 else n + 20, *x) for i, x in enumerate(sorted(notes, key=lambda x: -x[2]))]
    kept = []
    for x in sorted(found, key=lambda x: x[0]):
        if len(kept) < 2 and all(x[1] != y[1] and abs(math.log2(x[3] / y[3])) > .03 for y in kept): kept.append(x)
    keys = {x[1]: x for x in kept}; slots[:] = [s if s in keys else None for s in slots]
    for x in kept:
        if x[1] not in slots: slots[slots.index(None)] = x[1]
    g = {j: (0, 0, None) for j in range(4)}
    for j, s in enumerate(slots):
        if s: _, _, amp, f, duty = keys[s]; g[j] = duty, max(1, min(15, round(min(1, amp * song.loud) * 15))), round(CPU / 16 / f - 1)
    g['t'] = None
    for ins, channels, tone, long in low:
        for key, age, c, hz, amp in play(ins, channels):
            f = tone * hz
            while f < 50: f *= 2
            if g['t'] is None and (age < long if long else amp > .3): g['t'] = round(CPU / 32 / f - 1)
    g['n'] = 0; g['d'] = struck(voices, song.hits, state); return g

def arrange(m, song, number, start, env, first_sample):
    """One dictionary for each frame: packet of registers, and the (order, row) that starts in it."""
    ticks, frames = iter(simulate(m, start)), []; PARTS = song.parts
    ids, n = {}, first_sample                    # drum -> number of its first sample, levels, speed
    for ins, speed, _, levels in song.drums: ids[ins] = n, len(levels), speed; n += len(levels)
    apart = {ins for ins, _, _, levels in song.drums if type(levels[0]) is not tuple}
    order = {ins: i for i, (ins, _) in enumerate(song.bass)}; low = dict(song.bass); busy = deep = -99
    slots = [None] * 4; hits = {}; born = {}; cur = next(ticks, None); nxt = next(ticks, None); k = 0; at, state = (start, 0), {'slots': [None, None], 'born': {}, 'hits': {}}
    while cur:
        rows = []
        def look(t):
            nonlocal at
            if t[2] is not None: rows.append((t[1], t[2])); at = rows[-1]
        if k == 0: look(cur)
        while nxt and nxt[0] <= k / FPS: cur = nxt; look(cur); nxt = next(ticks, None)
        voices = cur[3]; pul, noi, tri, dmc, bass, beat = [], (0, 0), None, None, None, None; liked = song.liked[0] <= at < song.liked[1]
        for i, c in enumerate(voices):
            part = PARTS.get(c.ins)
            if cur[1] < song.silent.get(start, 0) or not part or not c.on or c.ins >= len(m.samples) or not m.samples[c.ins].data: continue
            role, tone, duty, gain = part; hz = hertz(c) / m.samples[c.ins].c2spd
            amp = c.vol / 64 * env[c.ins].at(c.pos) ** .7 * gain; key = i, c.serial
            if not liked: tone = song.clear.get(c.ins, tone)
            if c.ins in song.stab and song.stab[c.ins][0] <= at < song.stab[c.ins][1]: tone = song.stab[c.ins][2]
            if role == P and amp > .02:
                for n, (tone, part) in enumerate(tone if type(tone) is tuple else ((tone, 1),)):
                    f = tone * hz
                    while f < 56: f *= 2
                    while f > 6000: f /= 2
                    pul.append([amp * part, f, duty, (*key, n), amp * part * (CHORD if n else 1)])
            if c.ins in song.beat and not liked and k - born.setdefault(key, k) < song.beat[c.ins][1] and amp > .2 and (beat is None or amp > beat[0]):
                beat = amp, max(1, 2 ** math.ceil(math.log2(40 / song.beat[c.ins][0] / hz))) * song.beat[c.ins][0] * hz
            if c.ins in order and c.vol * env[c.ins].at(c.pos) > 9:
                f = low[c.ins] * hz
                while f < 40: f *= 2
                if bass is None or (order[c.ins], -amp) < bass[:2]: bass = order[c.ins], -amp, f
            elif role == T and c.vol * env[c.ins].at(c.pos) > 9:
                f = tone * hz
                while f < 40: f *= 2
                if tri is None or amp > tri[0]: tri = amp, f
            elif role in (N, D):
                if role == D and hits.get(i) != c.serial and c.pos < 3000:
                    hits[i] = c.serial; num, levels, speed = ids[song.same.get(c.ins, c.ins)]; r = DMC_RATES[12] * hz / speed
                    if c.vol >= 12 and (liked or c.ins not in apart) and (dmc is None or c.vol > dmc[0]):
                        dmc = c.vol, min(range(16), key=lambda q: abs(math.log(DMC_RATES[q] / r))), \
                              num + (levels > 1 and c.vol < 40), None if liked or c.ins not in song.hits else (c.ins, round(12 * math.log2(hertz(c) / 8363)), c.vol)
                if role == D: amp *= song.attack   # a little noise gives the drums an attack
                first = born.setdefault(key, k)
                if c.ins in song.fade: amp *= math.exp((first - k) / FPS / song.fade[c.ins])
                if amp > noi[0] and amp > .03:
                    q = min(range(16), key=lambda q: abs(math.log(NOISE[q] / (tone * hz * 6)))); noi = amp, q
        if bass:                                                 # the last bass waits for the others to end
            if bass[0] < len(order) - 1: busy = k
            if bass[0] < len(order) - 1 or k - busy > 20: tri = 1, bass[2]
        if tri: deep = k
        elif beat and k - deep > 20: tri = beat
        pul.sort(key=lambda p: -p[4]); kept = []                 # voices in unison count once
        for p in pul:
            if all(abs(math.log2(p[1] / q[1])) > .03 for q in kept): kept.append(p)
        hold = {s for s in slots if s}
        kept = sorted(kept, key=lambda p: -p[4] * (song.hold if p[3] in hold else 1))[:4]
        # A western NES (and jsnes) only plays pulses 0 and 1: the strongest voices go there, the others to the MMC5
        keys = {p[3]: p for p in kept}; slots = [s if s in keys else None for s in slots]; inside = set(slots[:2])
        front = {p[3] for p in sorted(kept, key=lambda p: -p[4] * (song.stay if p[3] in inside else 1))[:2]}
        for j in (0, 1):
            if slots[j] not in front: slots[j] = None
        slots[2:] = [None if s in front else s for s in slots[2:]]
        for p in kept:
            if p[3] not in slots: free = [j for j in range(4) if slots[j] is None and (j < 2) == (p[3] in front)]; slots[free[0]] = p[3]
        rule = next((r for r in song.plain if r[0] == number and r[1] <= at < r[2]), None)
        if rule:
            frames.append(plain(rule, voices, m, env, song, state, k) | {'r': rows[-1] if rows else None}); slots = [None] * 4; k += 1
            if nxt: continue
            break
        g = {}
        for j, s in enumerate(slots):
            if s: amp, f, duty, *_ = keys[s]; g[j] = duty, max(1, min(15, round(min(1, amp * song.loud) ** song.lift * 15))), max(8, min(2047, round(CPU / 16 / f - 1)))
            else: g[j] = 0, 0, None
        g['t'] = max(2, min(2047, round(CPU / 32 / tri[1] - 1))) if tri else None
        top = max(g[j][1] for j in range(4)); n = min(round(noi[0] * song.noise * 15), max(2, int(top * song.under)))
        g['n'] = n << 4 | noi[1] if n else 0
        alone = struck(voices, apart, state) if not liked else None
        g['d'] = alone if alone and (not dmc or alone[0][2] >= dmc[0]) else dmc[1] << 4 | dmc[2] if dmc else None
        g['note'] = dmc[3] if dmc else None; g['r'] = rows[-1] if rows else None
        frames.append(g); k += 1
        if not nxt: break
    return frames

def encode(frames, again=()):
    """Packets, each with the command before it (the place in the song, when it is not the next row), and for the tests the registers expected
    after each frame. again: frames that write everything, the song can come there from elsewhere"""
    last = {}; order = row = None; packs, trace = [], bytearray(); reg = [0x30, 0, 0] * 4 + [0x80, 0, 0, 0x30, 0]
    for k, g in enumerate(frames):
        mask, b, move = 0, bytearray(), b''
        if k in again: last, order = {'t': 0, 'n': -1}, None; g = {j: (*g[j][:2], g[j][2] or 8) if j in range(4) else g[j] for j in g}
        for j in range(4):
            duty, vol, t = g[j]; lo = hi = False
            if t is not None:
                lo, hi = last.get((j, 'lo')) != t & 255, last.get((j, 'hi')) != t >> 8
            lo |= hi; c = duty << 6 | (0 if hi else 0x10 if lo else 0x30) | vol
            if duty << 6 | vol != last.get((j, 'c')) or lo:
                mask |= 1 << j; b.append(c); reg[j*3] = c | 0x30
                if hi: b.append(t >> 8 | 8); last[j, 'hi'] = t >> 8; reg[j*3+2] = t >> 8 | 8
                if lo: b.append(t & 255); last[j, 'lo'] = reg[j*3+1] = t & 255
                last[j, 'c'] = duty << 6 | vol
        t = g['t']
        if t != last.get('t', None):
            mask |= 16
            if t is None: b.append(0); reg[12] = 0x80
            else:
                lo, hi = last.get('tl') != t & 255, last.get('th') != t >> 8
                b.append(0x80 | lo << 6 | hi << 5); reg[12] = 0xFF
                if lo: b.append(t & 255); last['tl'] = reg[13] = t & 255
                if hi: b.append(t >> 8 | 8); last['th'] = t >> 8; reg[14] = t >> 8 | 8
            last['t'] = t
        if g['n'] != last.get('n', 0): mask |= 32; b += bytes([g['n'] >> 4 | 0x30, g['n'] & 15]); last['n'] = g['n']; reg[15] = g['n'] >> 4 | 0x30; reg[16] = g['n'] & 15
        if g['d'] is not None: mask |= 64; b += bytes(g['d'] if type(g['d']) is tuple else [g['d']])
        if g['r']:
            mask |= 128; o, r = g['r']
            if (o, r - 1) != (order, row): move = bytes([0x10, r + 1, o])
            order, row = o, r
        packs.append((move, bytes([mask]) + bytes(b))); trace += bytes(reg) + bytes([255 if g['d'] is None or type(g['d']) is tuple else g['d']])
    return packs, trace

class Stream:
    """The packets of all the songs. Frames that are already there are not written again: a command plays them from their place.
    Only frames written in full can be played again, and without a new place in the song among them"""
    CALL = 5                                                     # bytes of the command
    def __init__(self): self.data, self.runs, self.index, self.moves, self.played = bytearray(), [[]], {}, {}, {}
    def here(self): return bytes([len(self.data) & 255, 0x80 | len(self.data) % BANK >> 8, len(self.data) // BANK])
    def write(self, b):
        if len(self.data) % BANK + len(b) > BANK - 2: self.data += b'\x10\x41'; self.data += bytes(-len(self.data) % BANK)   # $41 = next bank
        at = self.here(); self.data += b; return at
    def longest(self, packs, k, end):
        best = 0, None, []
        for run, i in self.index.get(tuple(p for _, p in packs[k:k+2]), ()):
            n = 0
            while k + n < end and i + n < len(run) and n < 255 and run[i+n][0] == packs[k+n][1]: n += 1
            if n > best[0]: best = n, run[i][1], run[i:i+n]
        return best
    def add(self, packs, stops):
        """stops: frames where the song can come from elsewhere. Returns the place of the stops"""
        place, k = {}, 0; ends = sorted({k for k, p in enumerate(packs) if p[0]} | set(stops) | {len(packs)}); gain = lambda n, k: sum(len(p) for _, p in packs[k:k+n])
        while k < len(packs):
            if packs[k][0] or k in stops: self.runs.append([])
            if k in stops: place[k] = self.write(packs[k][0])
            elif packs[k][0]: self.moves[k] = len(self.data); self.write(packs[k][0])
            end = next(e for e in ends if e > k); n, at, there = self.longest(packs, k, end)
            if n and gain(n, k) > self.CALL + 1: self.write(bytes([0x10, at[1] - 0x20, n, at[0], at[2]])); self.runs.append([]); self.played |= {bytes(p): len(b) for b, p in there}; k += n; continue
            run = self.runs[-1]; run.append((packs[k][1], self.write(packs[k][1]))); k += 1
            if len(run) > 1: self.index.setdefault(tuple(p for p, _ in run[-2:]), []).append((run, len(run) - 2))
        self.runs.append([]); return place
    def replace(self, packs, begin, end):
        """Other packets for the first frames of the song, written at the end of the stream and played from there: nothing after them moves, and the
        parts with no time to spare find the music where it was. begin: where the song starts, end: where the frame after these is. Returns the new start"""
        ends = [k for k, p in enumerate(packs) if p[0]] + [len(packs)]; assert ends[0] == 0
        blocks = [(k, min(125, b - k)) for a, b in zip(ends, ends[1:]) for k in range(a, b, 125)]; start = end - 5 * len(blocks) - sum(len(p[0]) for p in packs)
        used = [0] * end                                         # what was there before is played no more, but for the frames that later calls want
        for p in range(begin, end):
            n = self.played.get(bytes([p & 255, 0x80 | p % BANK >> 8, p // BANK]), 0); used[p:p + n] = [1] * n
        assert begin <= start and end <= BANK and not any(used[start:]), 'a later frame is played from here'
        gaps, p, calls = [], begin, {}
        while p < start:
            q = p
            while q < start and not used[q]: q += 1
            if q > p: gaps.append([p, q])
            p = q + 1
        bytes_of = {k: b''.join(p for _, p in packs[k:k+n]) for k, n in blocks}
        for k, n in sorted(blocks, key=lambda x: -len(bytes_of[x[0]])):          # the longest first, each in the tightest gap
            b = bytes_of[k]; g = min((g for g in gaps if g[1] - g[0] >= len(b)), key=lambda g: g[1] - g[0], default=None)
            if g: at = bytes([g[0] & 255, 0x80 | g[0] >> 8, 0]); self.data[g[0]:g[0] + len(b)] = b; g[0] += len(b)
            else: at = self.write(b)
            calls[k] = packs[k][0] + bytes([0x10, at[1] - 0x20, n, at[0], at[2]])
        calls = b''.join(calls[k] for k, _ in blocks); assert len(calls) == end - start
        self.data[start:end] = calls; return start

SONGS = [Song0, Song1]

def pack(found, rooms, fixed={}, late=()):
    """rooms: [bytes, how many they can be], and more if they are not enough. fixed: piece -> its room. late: pieces for the room that the others leave. Returns the room, address and length of each piece"""
    place = {}
    for i in sorted(range(len(found)), key=lambda i: (i not in fixed, i in late, -len(found[i]))):
        d = found[i]; fits = [n for n, (b, most) in enumerate(rooms) if fixed.get(i, n) == n and len(b) + -len(b) % 64 + len(d) <= most]
        if not fits: fits = [len(rooms)]; rooms.append([bytearray(), BANK])
        b = rooms[fits[0]][0]; b += bytes(-len(b) % 64); place[i] = fits[0], len(b) // 64, len(d) // 16; b += d
    return place

def hits(m, song, frames):
    """The drums that arrange() left in the frames as tuples of (instrument, semitones, volume), and those of the bank that the next one would cut:
    the channel would stay where it is, away from the middle, and the next drums would not fit"""
    every = [k for k, g in enumerate(frames) if g['d'] is not None]; long = {ins: seconds for ins, _, seconds, _ in song.drums}
    for k, z in zip(every, every[1:]):
        note, d = frames[k].get('note'), frames[k]['d']
        if type(d) is int and note and z - k <= long[note[0]] * DMC_RATES[12] / DMC_RATES[d >> 4] * FPS: frames[k]['d'] = ((*note[:2], min((20, 36, 64), key=lambda v: abs(v - note[2]))),)
    at = [k for k, g in enumerate(frames) if type(g['d']) is tuple and type(g['d'][0]) is tuple]; uses = {}
    every = [k for k, g in enumerate(frames) if g['d'] is not None] + [len(frames)]
    after = dict(zip(every, every[1:]))
    for k in at:                                                # one that is cut by the next is made shorter, with its own end: cut halfway it clicks
        key = frames[k]['d']; whole = math.ceil(max(song.hits[ins][2] for ins, _, _ in key) * FPS); room = after[k] - k - 1
        sound = key, whole if room >= whole else max(2, room // 2 * 2 if room < 8 else room // 4 * 4), 12 if 'note' in frames[k] else 15; uses.setdefault(sound, len(uses)); frames[k]['d'] = sound
    jobs = [([(m.samples[ins], 8363 * 2 ** (n / 12), vol / 64, *song.hits[ins]) for ins, n, vol in key], size, speed) for key, size, speed in uses]
    return pieces.drums(jobs), {k: (uses[frames[k]['d']], frames[k]['d'][2]) for k in at}

def play_pieces(player, source, m, song, frames):
    """Puts the recorded orders in the frames, instead of the other channels, and the voices, instead of the drums. Returns the pieces, and frame -> (piece, speed)"""
    begin = {g['r']: k for k, g in reversed(list(enumerate(frames))) if g['r']}; when = {}
    for now, o, row, _ in simulate(m, song.segments[0]):
        if row is not None: when.setdefault((o, row), now)
    after = lambda o, row: min(k for p, k in begin.items() if p >= (o, row))
    spans = [(when[o, x], o, x, y, begin[o, x], after(o, y), gain) for o, x, y, gain in song.voices]
    original = pieces.render(player, source, max(s[0] for s in spans) + 3); found, at = [], {}
    for a, z, speed, gain in song.recorded:
        end = after(z + 1, 0); some, there = pieces.record(original, m, [(t, *p, begin[p]) for p, t in when.items() if p[1] % 8 == 0 and a <= p[0] <= z], end, song.once, (gain, song.aloud), speed)
        at.update({k: (i + len(found), speed) for k, i in there.items()}); found += some
        for k in range(min(there), end): frames[k].update({j: (0, 0, None) for j in range(4)}, t=None, n=0, d=None)
    others, there = pieces.voices(original, m, spans, [*song.voice, *(i for i in song.parts if song.parts[i][0] == D)])
    for s in spans:
        for k in range(s[4], s[5]): frames[k]['d'] = None
    print(f'    pieces: {len(found)}, {sum(map(len, found))} bytes; voices: {len(others)}, {sum(map(len, others))} bytes')
    at.update({k: (i + len(found), 15) for k, i in there.items()}); return found + others, at

def main(player, out, *sources):
    songs, found, opening, until, lead, smp, table = [], [], {}, 0, 0, bytearray(), []               # first all the frames and all the sounds, then the stream
    for number, (song, src) in enumerate(zip(SONGS, sources)):
        m = Module(src); env = [Loudness(s) if s and s.data else None for s in m.samples]
        bank, first, segments = bytearray(), len(table), []       # one bank of drums for each song
        jobs = [(m.samples[ins], level, speed, seconds) for ins, speed, seconds, levels in song.drums for level in levels]
        clean = iter(pieces.drums([([(x, x.c2spd * speed, 1, *level, seconds)], 99, 12) for x, level, speed, seconds in jobs if type(level) is tuple]))
        for x, level, speed, seconds in jobs:
            d = next(clean) if type(level) is tuple else rough_dpcm(x, level, speed, seconds)
            bank += bytes(-len(bank) % 64); table.append((len(bank) // 64, len(d) // 16)); bank += d
        print(f'song {number}: drums {len(bank)} bytes'); assert len(bank) <= BANK, 'the drums do not fit in a bank'
        for start in song.segments:
            frames = arrange(m, song, sum(len(s[3]) for s in songs) + len(segments), start, env, first); at, sounds = {}, {}
            for k, g in enumerate(frames):
                if g['r']: at.setdefault(g['r'][0], k)
            frames = frames[:at.get(song.until.get(start), len(frames))]
            if song.recorded: more, there = play_pieces(player, src, m, song, frames); sounds |= {k: (i + len(found), speed) for k, (i, speed) in there.items()}; found += more
            more, there = hits(m, song, frames); sounds |= {k: (i + len(found), speed) for k, (i, speed) in there.items()}; found += more
            if more: print(f'    drums with their own end: {len(more)}, {sum(map(len, more))} bytes')
            if song.drone and song.drone[0] == start:           # before the first drum, the low sound of the opening
                opening = {}; n = len(song.drone[3]); (row, sizes, first, old, new) = song.hit; more = pieces.drone(pieces.render(player, src, 45), *song.drone[1:], (row * .12 - 5 / FPS, sizes, old, new)); i = first; k = 0; lead = int(song.lead * .12 * FPS); stop = lead + min(k for k, g in enumerate(frames) if g['d'] is not None)
                while k < stop:
                    if k == lead + math.ceil((row - song.lead) * .12 * FPS) - 5:       # the hit, 5 frames after its piece begins
                        assert i == old; i = new
                        for j, size in enumerate(sizes): opening[k] = len(found) + n + j; k += size
                    opening[k] = i + len(found); k += song.drone[3][i]; i = (i + 1) % n
                assert len(set(opening.values())) == len(more)
                print(f'    drone: {sum(map(len, more))} bytes, frames 0 to {min(k, stop)}, first drum {stop}, order 5 at {lead + at[5]}'); found += more; until = at[6]
            segments.append((start, frames, at, sounds))
        songs.append((number, song, bank, segments))
    first = {}; same = [first.setdefault(d, len(first)) for d in found]; found = list(first)   # the same sound in two places is there once
    for *_, segments in songs:
        for *_, sounds in segments: sounds.update({k: (same[i], speed) for k, (i, speed) in sounds.items()})
    opening = {k: same[i] for k, i in opening.items()}; late = {i for i in opening.values() if list(opening.values()).count(i) == 1}; assert len(table) <= 15; begin = 1
    while True:                                                 # the sounds go after the music, whose length is known only at the end
        holes = {b: bytearray(k) for b, (k, _) in HOLES.items()}
        rooms = [*([h, HOLES[b][1]] for b, h in holes.items()), [songs[0][2][:], BANK], [songs[1][2][:], BANK]]; old = len(rooms); place = pack(found, rooms, {opening[max(opening)]: old - 2}, late); banks = *holes, 126, 124, *range(begin, 32)
        assert begin + len(rooms) - old <= 29, 'the music does not fit: the city is in banks 29 to 31'
        stream, starts, drums, plays, text, total = Stream(), [], [], [], '', 0; data = stream.data
        for number, song, bank, segments in songs:
            if number: data += bytes((song.place - len(data)) % 256)
            where, frame, stream.moves = {}, {}, {}
            for start, frames, at, sounds in segments:
                away, frames = False, [dict(g) for g in frames]  # the first drum after a sound takes the bank of the drums back
                for k, g in enumerate(frames):
                    if k in sounds: i, speed = sounds[k]; n, adr, size = place[i]; g['d'] = speed << 4 | 15, 0x80 | banks[n], adr, size; plays.append((len(starts), k, *g['d'])); away = True
                    elif g['d'] is not None and away: g['d'] = g['d'] & 0xF0 | 15, 0x80 | 126 - 2 * number, *table[g['d'] & 15]; plays.append((len(starts), k, *g['d'])); away = False
                loops = {at[o] for o in song.goes_on.values() if start == 0x12}; packs, tr = encode(frames, loops); total += len(frames)
                text += f'song {number} order {start:02X}: segment {len(starts)}, {len(frames)} frames, {len(frames)/FPS:.1f} s\n'
                open(f'{out}.{len(starts)}.trace', 'wb').write(tr)
                starts.append((len(data) // BANK, len(data) % BANK)); drums.append(number)
                for k, p in stream.add(packs, loops).items(): n = next(o for o in at if at[o] == k); where[n] = p; frame[n] = k
                if len(starts) == 1: until_at = stream.moves[until]
                if start in song.goes_on: n = song.goes_on[start]; stream.write(b'\x10\x42' + where[n]); text += f'    goes on at order {n:02X}, frame {frame[n]}\n'
                else: stream.write(b'\x10\x44')                 # the end of the segment
        frames = [dict(g) for g in songs[0][3][0][1][:until]]; songs[0][1].opening(frames)
        rows = {lead + math.ceil((n - songs[0][1].lead) * .12 * FPS): divmod(n, 64) for n in range(songs[0][1].lead)}; frames = [frames[1] | {'r': rows.get(k), 'd': None} for k in range(lead)] + frames
        for n, k, *p in plays:
            if n == 0 and k < until: frames[lead + k]['d'] = tuple(p)
        plays = [(n, k + lead * (n == 0), *p) for n, k, *p in plays]
        for k, i in opening.items(): n, adr, size = place[i]; frames[k]['d'] = (0xEF if i in late else 0xFF), 0x80 | banks[n], adr, size; plays.append((0, k, *frames[k]['d']))
        assert banks[n] == 126                                  # the last piece leaves the bank of the drums there
        packs, tr = encode(frames); starts[0] = (0, stream.replace(packs, 0, until_at)); plays.sort()
        with open(f'{out}.0.trace', 'r+b') as f: rest = f.read()[until * len(tr) // len(frames):]; f.seek(0); f.write(tr + rest)
        text = text.replace('\n', f'; before it, {lead} frames of the orders 0 and 1\n', 1)
        size = len(data); used = -(-size // BANK)
        if used == begin: break
        begin = used
    songs[0][2][:], songs[1][2][:] = rooms[old - 2][0], rooms[old - 1][0]
    for _, _, bank, _ in songs: smp += bank + bytes(BANK - len(bank))
    sounds = b''.join(bytes(b) + bytes(BANK - len(b)) for b, _ in rooms[old:]); data += bytes(begin * BANK - size) + sounds; data += b'\xFF' * (32 * BANK - len(data))
    print(text, end='')
    open(out + '.pieces', 'w').write(''.join(' '.join(map(str, p)) + '\n' for p in plays))   # for the tests: segment, frame, rate and 15, bank, address, length
    open(out + '.bin', 'wb').write(data); open(out + '.dmc', 'wb').write(smp)
    for b, h in holes.items(): open(f'{out}.{b}.hole', 'wb').write(h)
    with open(out + '.inc', 'w') as f:
        f.write('; made by tools/music.py\n')
        for name, col in (('seg_bank', [b for b, _ in starts]), ('seg_lo', [a & 255 for _, a in starts]), ('seg_hi', [0x80 | a >> 8 for _, a in starts]),
                          ('seg_dmc', drums), ('smp_addr', [a for a, _ in table]), ('smp_len', [n for _, n in table])):
            f.write(f'{name}: .byte {", ".join(map(str, col))}\n')
    first = begin + len(rooms) - old
    print(f'{size} bytes in {begin} banks, {size/total:.1f} per frame; {len(rooms) - old} banks of sounds; banks {first} to 31 are free')

if __name__ == '__main__': main(*sys.argv[1:])
