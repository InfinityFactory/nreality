# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Part 09: the face, the lens that moves over it and the rotozoomer.
Usage: lens.py LENS_MAIN_Data.cpp output_prefix

The lens shows tiles of a second picture, larger and in the colours of the glass, which has a tile every 4 pixels.
Each square under the lens takes the tile whose middle is the point that the glass of the original shows there. Its
edge and its lights are sprites. The rotozoomer has 64x56 points, each with one of 4 shades; a tile is 2x2 of them.
.chr  11 banks: 2 for the face, 7 for the glass, one for the sprites and more glass, one for the points; .dat  bank with the names;
.tex  the picture to rotate, 128x128 with 2 bits for a point, then 32x32 for its colours; .way  the path of the rotozoomer;
.inc  constants and tables; .npz  for the test"""
import re, struct, sys
import numpy as np
import end
from alku import bits
from img2nes import IDS, NES, W, resize

FPS, HZ = 60.0988, 70
BANK = 192                                                   # 4K banks from the first of the last page of 256K
GLASS, LIGHTS, POINTS = 2, 9, 10                              # which of them. The glass goes on after the sprites, in their bank
SCREEN = np.array([[0x0F, 0x06, 0x17, 0x10], [0x0F, 0x17, 0x10, 0x36], [0x0F, 0x06, 0x27, 0x28], [0x0F, 0x0C, 0x00, 0x35]])   # the face: dark and light skin, eyes, glass and stones
PAL = np.array([[0x0F, 0x06, 0x17, 0x36], [0x0F, 0x06, 0x17, 0x36], [0x0F, 0x06, 0x27, 0x28], [0x0F, 0x0C, 0x00, 0x10]])      # the rotozoomer: skin (one palette: two browns side by side look like patches), not used, eyes, stones
SHADES = np.array([[8, 0, 0, 0], [5, 2, 1, 0], [0, 2, 5, 1], [0, 0, 4, 4]]) / 8       # how much of each colour there is in its 4 shades
SPRITE_PAL = [0x01, 0x12, 0x22]
AX, AY = 47, 62                                              # the lens, half of its size
LARGE = 1.25                                                 # the picture seen through it
LEFT, WIDE, HIGH = 6, 68, 74                                 # part of it that is kept, in steps of 4 pixels
WIPE, LENS, ROTO = 0, 509, 1224                              # frames of the original where the three scenes start
LENS_LAST, ROTO_LAST = 714, 1999

def array(src, name):
    a = src.index('{', re.search(r'\b' + name + r'\[', src).start()) + 1
    return np.array([int(x, 0) for x in re.findall(r'0x[0-9a-fA-F]+|\d+', src[a:src.index('}', a)])], np.uint8)

class Lens:
    def __init__(self, path):
        src = open(path).read(); b = array(src, 'lensexbBase'); self.pal = b[16:208].reshape(64, 3).astype(int); self.back = b[784:784 + 64000].reshape(200, 320) & 63
        p = array(src, 'lensexp').view('<i2').astype(int); self.path, self.turn = p[2:2 + p[1]].reshape(-1, 2), p[2 + p[1]:][:8000].reshape(-1, 4)
        self.rgb = self.pal[self.back] * 255 / 63; self.map = np.full((116, 152, 2), np.nan)       # place in the lens -> place that it shows, both from its middle
        raw = array(src, 'lensex1').tobytes(); self.light = np.zeros((116, 152), int)
        for y in range(116):
            at, n = struct.unpack_from('<Hh', raw, y * 4)
            if n < 4: continue
            first, = struct.unpack_from('<h', raw, at); q = first + np.array(struct.unpack_from(f'<{n}h', raw, at + 2)); x = (q + 100) % 320 - 100
            self.map[y, first:first + n] = np.stack([x - 76, y + (q - x) // 320 - 58], 1)
        for k in (2, 3):
            raw = array(src, f'lensex{k}').tobytes()
            for y in range(116):
                at, n = struct.unpack_from('<Hh', raw, y * 4)
                if n: first, = struct.unpack_from('<h', raw, at); self.light[y, [first + struct.unpack_from('<h', raw, at + 2 + 4 * i)[0] for i in range(n)]] = k - 1
    def shows(self, dx, dy):
        """The same in the pixels of the NES"""
        x, y = self.map[int(np.clip(round(dy / 1.2 + 58), 8, 110)), int(np.clip(round(dx * 1.25 + 76), 19, 135))]; return x / 1.25, y * 1.2
    def place(self, t):
        """Middle of the lens, t frames of the NES after its start"""
        x, y = self.path[min(int(t * HZ / FPS), LENS_LAST)]; return int(np.floor(x / 1.25 + .5)), int(np.floor(y * 1.2 + .5))
    def square(self):
        """The picture that turns: 256x256 points of the original"""
        a = np.arange(256) * 10 // 11 - 18; a[(a < 0) | (a > 199)] = 0; return self.rgb[a][:, 32:288]

def mixes(i, j, k, parts, *_):
    """As in end.py, but points of the same light side by side cost little even if their colours differ: brown and grey make the skin"""
    w = np.array([(parts - b - c, b, c) for b in range(parts + 1) for c in range(parts + 1 - b)], np.float32) / parts; s = end.SEEN[[i, j, k]]
    return w, end.seen(w @ end.EYE[[i, j, k]]).astype(np.float32), ((w @ s ** 2 - (w @ s) ** 2) @ [.1, .01, .01]).astype(np.float32)
end.mixes = mixes
in_used = lambda pal: np.array([[end.USED.tolist().index(c) for c in p] for p in pal])
def soft(a, size):
    k = np.exp(-(np.arange(-12, 13) / size) ** 2 / 2); k /= k.sum(); across = lambda a: sum(np.pad(a, ((0, 0), (12, 12), (0, 0)), 'edge')[:, n:n + a.shape[1]] * k[n] for n in range(25)); return across(across(a).swapaxes(0, 1)).swapaxes(0, 1)
def clear(im, amount):
    """The differences from what is around, larger: few colours lose the small ones, as the sign on the forehead"""
    lit = (im.max(-1, keepdims=True) > 12) * 1.; return np.clip(im + lit * amount * (im - soft(im * lit, 4) / np.maximum(soft(lit, 4), 1e-3)), 0, 255)

# ---- the face ----
def face(l):
    _, kind, _, pix, _ = end.convert(clear(resize(l.rgb, 256, 240), .5), in_used(SCREEN[:, 1:]), tries=1); pix = pix.astype(np.uint8)
    shapes, name = np.unique(np.concatenate([np.zeros((1, 64), np.uint8), pix]), axis=0, return_inverse=True); name = name.ravel()[1:]
    assert not shapes[0].any() and len(shapes) <= 512; return shapes.reshape(-1, 8, 8), name, kind << 6 | name >> 8

def wipe(l, name):
    """The frame of the NES where each square is seen: two edges leave the middle, each line at its own speed"""
    b = ((np.arange(30) * 8 + 4) / 1.2).astype(int); right = (19 + b // 5 + 4) & ~7; left = (19 + (199 - b) // 5 + 4) & ~7; start = 170 * 64 + (100 - b) * 50
    x = (np.arange(32) * 8 + 4) * 1.25 * 64; s = start[:, None]; f = np.where(x > s, (x - s) / right[:, None], (s - x) / left[:, None]) / 6
    return np.where(name.reshape(30, 32) > 0, (f * FPS / HZ).astype(int), 255).ravel()

# ---- the glass ----
def inside(a, b): return (4 * a / (AX - 2.5)) ** 2 + (4 * b / (AY - 2.5)) ** 2 < 1
def squares(l, i, j):
    """For a lens with its middle at 4i, 4j: the squares, as distance from it in steps of 4 pixels, and what to add to 5i/4, 5j/4"""
    out = []
    for b in range(-15, 16):
        for a in range(-12, 13):
            if (a + i) % 2 == 1 and (b + j) % 2 == 1 and inside(a, b): x, y = l.shows(4 * a, 4 * b); out.append((a, b, int(np.floor(LARGE * x / 4 - .625 + .5)), int(np.floor(LARGE * y / 4 - .625 + .5))))
    return out
def glass(l, sprites):
    im = np.pad(resize(l.rgb, 320, 300), ((0, 4), (0, 0), (0, 0))); im = np.minimum(clear(soft(im, .7) * (im.max(-1, keepdims=True) > 6), 1.2) + (0, 20, 60), 255)     # the glass adds this blue
    old, end.THRESHOLD = end.THRESHOLD, np.tile((end.bayer(4) + .5) / 16, (2, 2)); pix = end.join(end.dither(end.cut(im), np.zeros(1520, int), in_used(SCREEN[3:])), 40); end.THRESHOLD = old      # also right 4 points on
    empty = pix[-8:, :8]; assert not im[-8:, :8, 0].any()
    used = np.zeros((HIGH, WIDE), int); cells = {(i, j): squares(l, i, j) for i in (0, 1) for j in (0, 1)}
    for t in range(int((LENS_LAST + 1) * FPS / HZ)):
        x, y = l.place(t); i, j = (x + 2) // 4, (y + 2) // 4
        for a, b, u, v in cells[i % 2, j % 2]:
            u += (5 * i >> 2) - LEFT; v += 5 * j >> 2
            if 0 <= v < HIGH and 0 <= u < WIDE and 0 <= (j + b - 1) // 2 < 30: used[v, u] += 1
    # tiles that look like all the others: each band of rows has a bank
    v, u = np.nonzero(used); tiles = np.stack([pix[y * 4:y * 4 + 8, (x + LEFT) * 4:(x + LEFT) * 4 + 8] for y, x in zip(v, u)]).astype(np.uint8); lit = (tiles != empty).any((1, 2))
    room = [255] * (LIGHTS - GLASS) + [254 - 2 * sprites]; code = np.unique(tiles.reshape(-1, 64), axis=0, return_inverse=True)[1].ravel(); own = [set(code[lit & (v == y)].tolist()) for y in range(HIGH)]
    best = {0: (0, [])}                                                  # where each band ends: the fewest tiles too many
    for n in room:
        new = {}
        for start, (e, ends) in best.items():
            s = set()
            for stop in range(start, HIGH + 1):
                if stop > start: s |= own[stop - 1]
                c = e + max(len(s) - n, 0) ** 2
                if c < new.get(stop, (1e9,))[0]: new[stop] = c, ends + [stop]
        best = new
    band = np.searchsorted(best[HIGH][1], np.arange(HIGH), 'right')
    names, chr_ = np.zeros((HIGH, WIDE), int), np.tile(empty.astype(np.uint8), (len(room), 256, 1, 1)); worst = []
    for k, n in enumerate(room):
        s = np.nonzero(lit & (band[v] == k))[0]; shapes, own = np.unique(tiles[s].reshape(-1, 64), axis=0, return_inverse=True); own = own.ravel(); weight = np.bincount(own, used[v[s], u[s]])
        rep = group(shapes.reshape(-1, 8, 8), weight, n); keep, number = np.unique(rep, return_inverse=True); chr_[k, 256 - n:256 - n + len(keep)] = shapes[keep].reshape(-1, 8, 8); names[v[s], u[s]] = number[own] + 256 - n; worst.append(len(shapes))
    print('glass: tiles', worst, 'in', room); return chr_, names, band, cells
def group(t, weight, count):
    """Which tile replaces each one: the one in the middle of its group"""
    if len(t) <= count: return np.arange(len(t))
    c = end.eye(NES[SCREEN[3]])[t]; c = np.pad(c, ((0, 0), (1, 1), (1, 1), (0, 0)), 'edge'); c = (c[:, :-2] + 2 * c[:, 1:-1] + c[:, 2:]) / 4; c = (c[:, :, :-2] + 2 * c[:, :, 1:-1] + c[:, :, 2:]) / 4
    x = end.seen(c).reshape(len(t), -1); w = np.minimum(weight, 40.); m = x[np.random.default_rng(1).choice(len(x), count, replace=False, p=w / w.sum())]
    for turn in range(15):
        d = (x ** 2).sum(1)[:, None] + (m ** 2).sum(1) - 2 * x @ m.T; a = d.argmin(1); far = np.argsort(-d.min(1) * w)
        for k in range(count):
            q = a == k
            if q.any(): m[k] = (x[q] * w[q, None]).sum(0) / w[q].sum()
            else: m[k] = x[far[0]]; far = far[1:]
    d = (x ** 2).sum(1)[:, None] + (m ** 2).sum(1) - 2 * x @ m.T; return d.argmin(0)[d.argmin(1)]

def lights(l):
    """Edge and lights of the lens -> sprites of 8x16: places from the middle, and tiles"""
    y, x = np.mgrid[-AY:AY, -AX:AX] + .5; e = np.hypot(x / AX, y / AY); deep = (1 - e) * np.hypot(x, y) / np.maximum(e, .01); on = e < 1; im = np.zeros(e.shape, int)
    k = l.light[np.clip(np.round(y / 1.2 + 58).astype(int), 0, 115), np.clip(np.round(x * 1.25 + 76).astype(int), 0, 151)]; check = (np.floor(x) + np.floor(y)) % 2 == 0
    im[on & (k == 1) & check] = 2; im[on & (k == 2) & check] = 3; im[on & (deep < 4) & check] = 1; im[on & (deep < 1)] = 1       # one point in two: glass
    out, tiles = [], []
    for top in range(0, 2 * AY, 16):
        r = np.zeros((16, 2 * AX + 8), int); part = im[top:top + 16]; r[:len(part), :2 * AX] = part; col = r.any(0); best = None
        first = int(np.argmax(col))
        for start in range(max(0, first - 7), first + 1):                # where the row has fewer sprites, never left of the lens
            c, p = [], start
            while p < 2 * AX:
                q = col[max(p, 0):p + 8]
                if q.any(): c.append(p)
                p += 8
            if best is None or len(c) < len(best): best = c
        assert len(best) <= 8, len(best)
        for p in best:
            t = np.zeros((16, 8), np.uint8); a = max(p, 0); t[:, a - p:] = r[:, a:p + 8]; out.append((p - AX, top - AY)); tiles.append(t)
    assert len(out) <= 64; print('sprites', len(out)); return out, np.array(tiles), im

# ---- the rotozoomer ----
def texture(l):
    """128x128 shades 0-3, and which colours they have in each square of 4x4: the best ones for it and a little for those around it"""
    cut = lambda a: a.reshape(32, 4, 32, 4, -1).swapaxes(1, 2).reshape(1024, 16, -1)
    c = cut(resize(l.square(), 128, 128)); most = c.max(-1); lit = most > 14; eye = (c[..., 0] > 140) & (c[..., 2] < c[..., 1] * .45); x = end.seen(end.eye(c)); e = []
    for ids in in_used(PAL): s = end.SEEN[ids]; noise = (SHADES @ s ** 2 - (SHADES @ s) ** 2) @ [.15, .04, .04]; e.append(((x[:, :, None] - end.seen(SHADES @ end.EYE[ids])) ** 2).sum(-1) + noise)
    e = np.array(e); some = lit.any(1); cost = ((e.min(-1) * (np.where(lit, 1, .3) + 5 * eye)).sum(-1) * some).reshape(4, 32, 32)
    kind = sum(np.roll(cost, (a, b), (1, 2)) * (1 if a == b == 0 else .25) for a in (-1, 0, 1) for b in (-1, 0, 1)).argmin(0).ravel()
    v, u = np.divmod(np.arange(1024), 32); near = lambda a, b: np.abs((a - b + 16) % 32 - 16); full = np.nonzero(some)[0]
    for k in np.nonzero(~some)[0]: kind[k] = kind[full[(near(v[full], v[k]) ** 2 + near(u[full], u[k]) ** 2).argmin()]]       # black takes the colours of what is near
    kind[:32] = 0; shade = np.where(most > 6, e[kind, np.arange(1024)].argmin(-1), 0).reshape(32, 32, 4, 4).swapaxes(1, 2).reshape(128, 128)
    assert not shade[:4].any(); return shade, kind.reshape(32, 32)      # the first lines are black: zeros do for them and their colours after the last ones
def points():
    """The 256 tiles: bits 7 and 3 are the shade at the top left, 6 and 2 top right, 5 and 1 bottom left, 4 and 0 bottom right.
    Between two shades the points are mixed. The points of a shade do not move with the picture, so they do not sparkle"""
    n = np.arange(256); a, b, c, d = (SHADES[(n >> k + 4 & 1) * 2 + (n >> k & 1)][:, None, None] for k in (3, 2, 1, 0))
    f = np.array([0, 0, 0, .25, .75, 1, 1, 1]); x, y = f[None, None, :, None], f[None, :, None, None]
    v = (a * (1 - x) + b * x) * (1 - y) + (c * (1 - x) + d * x) * y; return (np.tile((end.bayer(4) + .5) / 16, (2, 2))[..., None] > v.cumsum(-1)[..., :3] - 1e-6).sum(-1).astype(np.uint8)
PICTURES = int((ROTO_LAST + 1) * FPS / HZ / 3)
def turns(l):
    """For each picture: the point of the texture at the top left and the step to the next line, in 1/256. The step to the next column is
    5/4 of it, turned by 90 degrees"""
    out = []
    for k in range(PICTURES):
        x, y, xa, ya = l.turn[min(int(k * 3 * HZ / FPS), ROTO_LAST)] / (1, 1, 1024, 1024); col, line = 1.75, 2 / 1.2 / 2 + .5
        u = x + ya * col + xa * 1.2 * line; v = y - xa * col + ya * 1.2 * line
        out.append([int(np.floor(q * 128 + .5)) & 0x7FFF for q in (u, v)] + [int(np.floor(q * 256 + .5)) & 0xFFFF for q in (xa, ya)])
    return np.array(out)

def fades():
    """Palettes: from white, 7 steps of 2 frames; the normal one; to white, 15 steps; that of the face"""
    near = lambda c: int(np.r_[0x30, IDS][(((c - NES[np.r_[0x30, IDS]]) * W) ** 2).sum(-1).argmin()])
    into = [[near(np.minimum(NES[c] + (1 - s / 7) * 303, 255)) for c in PAL.ravel()] for s in range(7)]
    away = [[near(NES[c] * (1 - s / 15) + 255 * s / 15) for c in PAL.ravel()] for s in range(1, 16)]
    return [[0x30] * 16] + into[1:] + [PAL.ravel().tolist()] + away + [SCREEN.ravel().tolist()]

def main(src, out):
    l = Lens(src); shapes, name, attr = face(l); when = wipe(l, name); sprites, tiles, im = lights(l); chr_g, names, band, cells = glass(l, len(sprites)); shade, kind = texture(l); way = turns(l)
    chr_ = np.zeros((11, 256, 8, 8), np.uint8); chr_.reshape(-1, 8, 8)[:len(shapes)] = shapes; chr_[GLASS:LIGHTS + 1] = chr_g; chr_[POINTS] = points(); chr_[LIGHTS, 2:2 * len(tiles) + 2] = tiles.reshape(-1, 8, 8)
    order = [p for p in np.argsort(when, kind='stable') if when[p] < 255]; steps = max(when[p] for p in order) + 1
    dat = bytes((name & 255).tolist()) + bytes(attr.tolist()) + names.astype(np.uint8).tobytes() + bytes(int(p) & 255 for p in order) + bytes(int(p) >> 8 for p in order); assert len(dat) <= 8192, len(dat)
    tex = np.zeros((128, 32), int)
    for k in range(4): tex |= shade[:, k::4] << 2 * k
    small = sum(kind[:, k::4] << 2 * k for k in range(4)); open(out + '.dat', 'wb').write(dat); open(out + '.tex', 'wb').write(bytes(tex.ravel().tolist()) + bytes(small.ravel().tolist()))
    open(out + '.way', 'wb').write(way.astype('<u2').tobytes()); open(out + '.chr', 'wb').write(bits(chr_).tobytes())
    frames = int((LENS_LAST + 1) * FPS / HZ); at = [l.place(t) for t in range(frames)]
    line = lambda n, v: f'{n}: .byte ' + ', '.join(str(int(x) & 255) for x in v) + '\n'
    s = f'; made by tools/lens.py\nFIRST_CHR = {BANK}\nGLASS = {GLASS}\nPOINTS = {BANK + POINTS}\nLIGHTS = {BANK + LIGHTS}\nMAP_WIDE = {WIDE}\nMAP_HIGH = {HIGH}\nWIPE_SQUARES = {len(order)}\nWIPE_STEPS = {steps}\n'
    s += f'LENS_FRAMES = {frames}\nLENS_GONE = {next(t for t in range(frames) if at[t][1] - AY >= 240)}\nLENS_TO_ROTO = {round((ROTO - LENS) * FPS / HZ)}\nPICTURES = {PICTURES}\nFADE_AT = {round((2000 - 128) * FPS / HZ)}\nSPRITES = {len(sprites)}\nFACE_COLOURS = {len(fades()) - 1}\n'
    s += '.segment "LENS"\n' + line('wipe_count', np.bincount(when[order], minlength=steps)) + line('ring_x', [p[0] for p in sprites]) + line('ring_y', [p[1] + 63 for p in sprites]) + line('sprite_pal', SPRITE_PAL)
    s += line('fades', [c for f in fades() for c in f]) + line('band', [BANK % 64 + GLASS + k | 0xC0 for k in band])
    s += 'class: .word ' + ', '.join(f'class{k}' for k in range(4)) + '\n'
    for j in (0, 1):
        for i in (0, 1):                                                 # rows, then for each: row, first column, count, where to look (across, then down)
            q = cells[i, j]; rows = sorted({b for _, b, _, _ in q}); v = [len(rows)]
            for b in rows: r = [c for c in q if c[1] == b]; v += [(b - 1 + j) // 2 & 255, (r[0][0] - 1 + i) // 2 & 255, len(r)] + [c[2] - LEFT & 255 for c in r] + [c[3] & 255 for c in r]
            s += line(f'class{i + 2 * j}', v)
    s += '.segment "LENSTEX"\n' + line('lens_x', [p[0] for p in at]) + line('lens_y', [p[1] + 64 for p in at]) + line('lens_yh', [p[1] + 64 >> 8 for p in at]) + 'texture_bits: .incbin "' + out + '.tex"\n'; open(out + '.inc', 'w').write(s)
    np.savez(out + '.npz', chr=chr_, name=name, attr=attr, when=when, glass=names, band=band, at=np.array(at), sprites=np.array(sprites), tiles=tiles, shade=shade, kind=kind, way=way, fades=np.array(fades()))
    np.save(out + '.cells.npy', np.array([[i, j, *c] for (i, j), q in cells.items() for c in q]))
    print(len(shapes), 'tiles for the face, wipe', len(order), 'squares in', steps, 'most', np.bincount(when[order]).max(), 'pictures', PICTURES, 'lens frames', frames, 'y', min(p[1] for p in at), max(p[1] for p in at), 'data', len(dat))

if __name__ == '__main__': main(*sys.argv[1:3])
