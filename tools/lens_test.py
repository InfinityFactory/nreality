# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Draws part 09 again from the tiles, the path of the lens and that of the rotozoomer, and compares every frame of jsnes with it.
Usage: lens_test.py rom.nes labels.txt lens [first frame to look at]"""
import subprocess, sys
import numpy as np
from lens import AX, AY, BANK, GLASS, HIGH, LEFT, LIGHTS, POINTS, SCREEN, SPRITE_PAL, WIDE

D = np.load(sys.argv[3] + '.npz'); CELLS = np.load(sys.argv[3] + '.cells.npy'); CHR, AT, FADES, SHADE, KIND, WAY = (D[k] for k in ('chr', 'at', 'fades', 'shade', 'kind', 'way'))
WIPE, FRAMES, ROTO = int(D['when'][D['when'] < 255].max()) + 1, len(AT), 1000                              # steps of the tests: 1.., 100.., 1001..
join = lambda t: t.reshape(-1, 32, 8, 8).swapaxes(1, 2).reshape(-1, 256)
def paint(tiles, kind): return join(SCREEN[kind.ravel()][np.arange(960)[:, None], tiles.reshape(960, 64)])
def wiped(step): return paint(np.where((D['when'] < step)[:, None, None], CHR[D['attr'] & 63, D['name'] & 255], 0), D['attr'] >> 6)
def lens(t):
    """The face, the glass where the lens was some frames before, and the sprites of now"""
    tiles, kind = CHR[D['attr'] & 63, D['name'] & 255].copy(), (D['attr'] >> 6).copy()
    if t >= 3:
        x, y = AT[min(t // 3 * 3 + 1, FRAMES - 1)]; i, j = (x + 2) // 4, (y + 2) // 4
        for _, _, a, b, u, v in CELLS[(CELLS[:, 0] == i % 2) & (CELLS[:, 1] == j % 2)]:
            c, r, u, v = (i + a - 1) // 2, (j + b - 1) // 2, (5 * i >> 2) + u - LEFT, (5 * j >> 2) + v
            if 0 <= r < 30 and 0 <= c < 32:
                there = 0 <= u < WIDE and 0 <= v < HIGH; p = r * 32 + c; kind[p] = 3
                tiles[p] = CHR[GLASS + D['band'][v], D['glass'][v, u]] if there else CHR[GLASS, 0]
    out = np.pad(paint(tiles, kind), ((0, 400), (0, 16))); x, y = AT[min(t, FRAMES - 1)]
    for (dx, dy), q in zip(D['sprites'], D['tiles']):
        if 0 < y + dy < 240: s = out[y + dy:][:16, x + dx:x + dx + 8]; s[q > 0] = np.array([0, *SPRITE_PAL])[q[q > 0]]
    return out[:240, :256]
def turned(k):
    """64x56 points of picture k -> tiles and colours"""
    u0, v0, xa, ya = (int(q) for q in WAY[k]); xa, ya = ((q + 32768) % 65536 - 32768 for q in (xa, ya)); step = lambda q: q + (q >> 2)
    line, col = np.arange(56)[:, None], np.arange(64)[None]
    u = (((u0 + xa * line) >> 8) & 127) + ((step(ya) * col >> 8) & 127); v = (((v0 + ya * line) >> 8) & 127) + ((step(-xa) * col >> 8) & 127)      # each is cut to a whole point
    v += u >> 7; s = SHADE[v & 127, u & 127]; c = KIND[(v & 127) >> 2, (u & 127) >> 2][2::4, 2::4]; c = np.repeat(np.repeat(c, 2, 0), 2, 1)
    a, b, c1, d = s[::2, ::2], s[::2, 1::2], s[1::2, ::2], s[1::2, 1::2]; n = sum((q >> 1) << 4 + p | (q & 1) << p for q, p in ((a, 3), (b, 2), (c1, 1), (d, 0)))
    n, c = (np.pad(q, ((0, 2), (0, 0))) for q in (n, c)); return n, c
def roto(k):
    """Numbers of the palette 0-15, 0 for black"""
    n, c = turned(k); t = CHR[POINTS, n.ravel()]; return join(np.where(t > 0, t + 4 * c.reshape(960, 1, 1), 0))

if __name__ == '__main__':
    first = int(sys.argv[4]) if len(sys.argv) > 4 else 0; music = 'part5' not in sys.argv[1]
    run = subprocess.Popen(['node', '--no-warnings', 'tools/frames.mjs', *sys.argv[1:3], str(first + 3300), str(first)], stdout=subprocess.PIPE)
    size, f, bad, latest, colours, seen, marks, drawn, start, shown, fade, fast = 27 + 61440, first, {}, 0, {}, 0, {}, None, False, {}, 0, []
    while len(b := run.stdout.read(size)) == size:
        f += 1; b = np.frombuffer(b, np.uint8); now = int(b[25]) + 256 * int(b[26]); place = '%02X:%d' % (b[3], b[4])
        start = start or now == 1                                                # the part before has steps too
        if not start: continue
        s = b[27:]; latest = max(latest, int(b[22])); pal = b[6:22].astype(int) & 63
        if now == 0: marks['end' if (pal == 0x30).all() and len(np.unique(b[27:])) == 1 else 'end, not white'] = f, place; break
        name = 'wipe' if now <= WIPE else 'lens' if now < ROTO else 'roto'
        if name not in marks and (name != 'lens' or now >= 100): marks[name] = f, place
        shown[now] = shown.get(now, 0) + 1
        if name == 'roto':
            while fade < len(FADES) - 2 and (pal != FADES[fade]).any(): fade += 1; marks.setdefault('normal' if fade == 7 else 'to white' if fade == 8 else 'fade', (f, place))
            if fade > 7 and (pal == 0x30).all(): marks.setdefault('white', (f, place))
            if drawn != now: numbers = roto(now - ROTO - 1)
            want = FADES[fade][numbers].ravel()
            fast.append(f - marks['roto'][0] - 3 * (now - ROTO - 1))
        elif (pal == 0x30).all(): want = np.full(61440, 0x30); marks.setdefault('flash', (f, place))
        elif drawn != now: want = (wiped(now) if name == 'wipe' else lens(now - 100)).ravel()
        drawn = now; wrong = 0 if name == 'roto' or (pal == 0x30).all() or (pal == FADES[-1]).all() else 1        # the colours too
        for c in np.unique(want):
            v, n = np.unique(s[want == c], return_counts=True); m = colours.setdefault(int(c), int(v[n.argmax()])); wrong += int(n[v != m].sum())
        if wrong and len(bad) < 12: print('frame', f, 'step', now, name, 'wrong pixels', wrong, 'first line', int(np.nonzero(s != np.vectorize(colours.get)(want))[0][0]) // 256)
        if wrong: bad[f] = wrong
        seen += 1
    run.stdout.close(); run.terminate(); pictures = [g for g in shown if g > ROTO]; slow = sum(shown[g] > 3 for g in pictures[:-1])
    print(f'{seen} frames, {len(bad)} wrong; ' + ', '.join(f'{k} {v[0]} ({v[1]})' for k, v in marks.items()))
    print(f'rotozoomer: {len(pictures)} pictures of {len(WAY)}, {slow} for 4 frames, at most {max(fast)} frames late; video writes end at line {latest} of 20; {len(colours)} colours')
    if '-v' in sys.argv: print({hex(k): v for k, v in colours.items()})
    lost = [t for t in range(100, 100 + 580) if t not in shown]
    if lost: print('frames of the lens that are lost', lost[:10])
    def cue(name, order, low, high): o, r = marks[name][1].split(':'); return int(o, 16) == order and low <= int(r) <= high
    ok = {'wipe', 'lens', 'flash', 'roto', 'normal', 'to white', 'white', 'end'} <= set(marks) and (not music or cue('wipe', 0x2D, 58, 63) and cue('lens', 0x30, 44, 44) and cue('roto', 0x34, 60, 63) | cue('roto', 0x35, 0, 3) and cue('end', 0x3C, 40, 58))
    sys.exit(bool(bad or lost or not ok or latest > 19 or max(fast) > 6 or len(pictures) < .95 * len(WAY) or len(set(colours.values())) != len(colours)))
