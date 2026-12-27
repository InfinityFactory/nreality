# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Runs part 10 in jsnes and compares every frame with a drawing made here from the tables and the path, and the music with the cues.
Usage: plasma_test.py rom.nes labels.txt PLZ_Data.cpp [first frame]   (part5.nes has no music: then the cues are not checked)"""
import subprocess, sys
import numpy as np
import cube, plasma

BLACK = 0x0F
def image(tiles, names, attrs, top, sprites=()):
    """Colours 0-15 of the screen: the tile and palette of each square, from line `top`, then the sprites, the first in front. tiles: by CHR bank"""
    names, attrs = names.astype(int), attrs.astype(int); h, w = names.shape; out = np.zeros((240, 256), np.uint8)
    t = tiles[attrs & 63, names]; t = np.where(t, t + ((attrs >> 6) * 4)[..., None, None], 0); out[top:top + h * 8] = t.transpose(0, 2, 1, 3).reshape(h * 8, w * 8)
    for y, tile, attr, x in sprites[::-1]:
        if y >= 240: continue
        t = tiles[cube.MASKS[1 + (tile >> 6)], tile & 63][::-1 if attr & 128 else 1, ::-1 if attr & 64 else 1]; out[y + 1:y + 9, x:x + 8] = np.where(t, t + attr % 4 * 4 if attr % 4 < 3 else 0, out[y + 1:y + 9, x:x + 8])
    return out

if __name__ == '__main__':
    first = int(sys.argv[4]) if len(sys.argv) > 4 else 0; music = 'part5' not in sys.argv[1]
    tiles = np.zeros((64, 256, 8, 8), np.uint8); tiles[plasma.FIRST:cube.CUTS] = plasma.slopes().reshape(-1, 256, 8, 8); tiles[cube.MASKS] = cube.masks().reshape(-1, 256, 8, 8)
    pt, ct, lights, fades, falls = plasma.tables(), cube.tables(), cube.light_palettes(), plasma.fades(), plasma.fall()
    path = cube.path(sys.argv[3]); stays = [q[1] for q in path]
    def drawing(scene, k):
        if scene < 3: return image(tiles, *plasma.plasma(pt, scene, k), 41), None
        at, _, pic = path[k]; name, attr, sprites = cube.draw(ct, pic, cube.wave_at(round(at * plasma.RATE) + 1)); rows = np.bincount(sprites[sprites[:, 0] < 240, 0] // 8, minlength=1)
        assert rows.max() <= 8, f'picture {k}: {rows.max()} sprites in a row'
        return image(tiles, name, attr, 1, sprites), cube.colours(pic, lights).ravel()
    moving = int((falls > 0).argmax())                                                  # the first frames of a fall do not move
    run = subprocess.Popen(['node', '--no-warnings', 'tools/frames.mjs', *sys.argv[1:3], str(first + 6500), str(first)], stdout=subprocess.PIPE)
    size, f, bad, latest, colours, seen, marks, start, shown, last, fade, fallen, over = 27 + 61440, first, {}, 0, {}, 0, {}, False, {}, None, -1, 0, 0
    def mark(name): marks.setdefault(name, (f, place))
    while len(b := run.stdout.read(size)) == size:
        f += 1; b = np.frombuffer(b, np.uint8); now = int(b[25]) + 256 * int(b[26]); place = '%02X:%d' % (b[3], b[4]); scene, k = now >> 12, (now & 0xFFF) - 1
        pal = b[6:22].astype(int) & 63; s = b[27:]
        if not start:                                                                   # the part before has steps too
            start = now == 1 and (b[3] >= 0x3E or not music)
            if not start: continue
        latest = max(latest, int(b[22])); why = ''; seen += 1
        if now:
            if now != last:
                if last is not None and now != last + 1 and k: why += ' number after %X' % last
                last = now; picture, wanted = drawing(scene, k); shown[now] = 0; mark(('plasma 1', 'plasma 2', 'plasma 3', 'cube')[scene])
                if k == 0: fallen = 0; fade = (0, 9, 14, 0)[scene]
            shown[now] += 1; img = pal[picture]
            if scene < 3:
                end = (8, 13, 18)[scene]
                while fade < end and (pal != fades[fade]).any(): fade += 1
                wanted = fades[fade]
                if fade == end: mark(f'colours {scene + 1}')
                if fallen == 0 and fade == end and shown[now] > 4 and len(np.unique(s.reshape(240, 256)[41])) == 1 and len(np.unique(img[41])) > 1: fallen = moving; mark(f'fall {scene + 1}')
                if fallen:                                                              # it falls: lower in each frame
                    d = falls[fallen]; img = np.concatenate([np.full((d, 256), BLACK), img[:240 - d]]); fallen += 1
            if (pal != wanted).any(): why += ' palette'
        else:
            mark('black' if scene == 0 and 'cube' not in marks else 'end'); img = np.full((240, 256), BLACK)
            if (pal != BLACK).any(): why += ' not black'
            over += 'cube' in marks
        want = img.ravel()
        for c in np.unique(want):
            v, n = np.unique(s[want == c], return_counts=True); m = colours.setdefault(int(c), int(v[n.argmax()])); wrong = int(n[v != m].sum())
            if wrong: why += f' {wrong} pixels of {c:02X}'
        if why and len(bad) < 12: print('frame', f, place, 'picture', '%X' % now, why[:150])
        if why: bad[f] = why
        if over > 5: break
    run.stdout.close(); run.terminate()
    print(f'{seen} frames, {len(bad)} wrong; ' + ', '.join(f'{k} {v[0]} ({v[1]})' for k, v in marks.items()))
    for n in range(3):
        q = [v for k, v in shown.items() if k >> 12 == n]; print(f'plasma {n + 1}: {len(q)} pictures, by frames', np.bincount(q)[:12])
    q = [shown.get(0x3000 + i + 1, 0) for i in range(len(path))]; late = np.cumsum(q) - np.cumsum(stays)
    print(f'cube: {sum(v > 0 for v in q)} pictures of {len(path)}, at most {late.max()} frames late; video writes end at line {latest} of 20; {len(colours)} colours')
    if '-v' in sys.argv: print(q, late.tolist())
    def cue(name, order, low, high): o, r = marks[name][1].split(':'); return int(o, 16) == order and low <= int(r) <= high
    ok = {'plasma 1', 'fall 1', 'plasma 2', 'fall 2', 'plasma 3', 'fall 3', 'cube', 'end'} <= set(marks) and (not music or cue('plasma 1', 0x3E, 0, 1) and cue('fall 1', 0x3F, 57, 58)
        and cue('fall 2', 0x41, 57, 58) and cue('fall 3', 0x42, 57, 58) and cue('cube', 0x44, 13, 14) and cue('end', 0x4B, 59, 61))
    slow = sum(v > 4 for k, v in shown.items() if k >> 12 < 3 and k + 1 in shown)
    sys.exit(bool(bad or not ok or latest > 19 or slow or not all(q) or late.max() > 3 or len(set(colours.values())) != len(colours)))
