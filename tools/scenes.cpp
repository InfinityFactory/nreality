// Runs a 3D scene of the C++ port with no window and writes its frames to stdout: 256 colours of
// 4 bytes (B, G, R, 0), then 320x200 pixels. The scene decides when to draw, one frame is 1/70 s.
// The parts from techno on follow the music: its place in the second song goes on with the frames.
// The city follows the first song: it waits for order 13, 3.84 s after the start of its order 12.
// The final picture stays until 5.04 s after its start (order 1A row 49).
// The fake crash starts from the last picture of techno, which runs before it without writing.
// Usage: scenes ships|explosion|glenz|tunnel|techno|panic|forest|lens|plasma|dots|water|coman|jelly|city|end|credits|scroller|stars|citypolys
// scroller writes 640x350 pixels for each frame, all the text and the beginning of the next round; stars 320x400, only one frame in two (even lines: stars, odd lines: only the texts).
// citypolys writes the polygons that the city draws, not its pixels: see write_polygons.
// Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
#include "Parts/Common.h"
#include "Parts/VISU/VISU.h"
#include <cstdio>
#include <cstring>

namespace U2A { void main(); }
namespace OUTTA { void main(); }
namespace Glenz { void main(); }
namespace Tunneli { void main(); }
namespace KOE { void main(); }
namespace Shutdown { void main(); }
namespace Forest { void main(); }
namespace Lens { void main(); }
namespace PLZ { void main(); }
namespace Dots { void main(); }
namespace Water { void main(); }
namespace Coman { void main(); }
namespace JPLogo { void main(); }
namespace U2E { void main(); }
namespace End { void main(); }
namespace Credits { void main(); }
namespace EndScrl { void main(); }
namespace DDStars { void main(); }

static int demo_frames, height = 200, most = 4100;
static bool techno, quiet, dots, city, polygons, last, scroller, stars;        // last: the final picture and the credits
void demo_changemode(int, int h, float) { height = h; }
bool demo_wantstoquit() { return !last && demo_frames > (techno || scroller || stars ? most : 2900); }
int demo_vsync(bool) { return 1; }
static void write_frame();
void demo_blit() {                       // the fade of the dots waits for two frames at each step
    if (dots && demo_frames < 130) demo_frames++, write_frame();
    demo_frames++; if (!quiet) write_frame();
}
namespace Visu {
void calc_rotate(int, vlist *, vlist *, rmatrix *);
void calc_nrotate(int, nlist *, nlist *, rmatrix *);
int calc_project(int, pvlist *, vlist *);
}
// The polygons of a picture of the city from the first drawn to the last, as 32-bit numbers, after the palette. The picture: -1, frame of 1/70 s. A polygon: object,
// 1 = it is shaded, colour, vertices; for each vertex its number in the object, x, y, z from the camera, x, y on the screen.
static void write_polygons() {
    using namespace Visu;
    auto put = [](int v) { fwrite(&v, 4, 1, stdout); };
    static bool first = true;
    if (!currframe) return;
    if (first) fwrite(Shim::palette, 4, 256, stdout), first = false;
    put(-1); put(demo_frames);
    for (int i = 0; i < ordernum; i++) {
        object *o = co[order[i]].o; int nearest = 0, z = 0x7FFFFFFF;
        if (!(o->flags & 1) || o->vf) continue;
        calc_rotate(o->vnum, o->v, o->v0, o->r);                                // the copies of an object, as the trees, share their points: put it back in its place
        calc_nrotate(o->flags & 0x1000 ? o->nnum : o->nnum1, o->n, o->n0, o->r); calc_project(o->vnum, o->pv, o->v);
        for (int b = 1; b < o->plnum; b++) if (int d = o->v[o->pl[b][1]].z; d < z) z = d, nearest = b;
        for (unsigned short *l = (unsigned short *)o->pl[nearest] + 2; *l; l++) {
            unsigned short *p = (unsigned short *)(o->pd + *l); int sides = p[0] & 255, flags = p[0] & (o->flags | 0xF00);
            if (p[1] == 0xFFFF) continue;
            nlist &n = o->n[p[2]]; vlist &v = o->v[p[3]];
            if (!(flags & 0x200) && (int64_t)n.x * v.x + (int64_t)n.y * v.y + (int64_t)n.z * v.z >= 0) continue;
            int light = 0;                                                  // as VISU.cpp shades a flat face
            if (flags & 0xC00) light = int(((int64_t)n.x * 12118 + (int64_t)n.y * 10603 + (int64_t)n.z * 3030) >> 21) + 128,
                light = light < 0 ? 0 : light > 255 ? 255 : light, light >>= 6 - ((flags & 0xC00) >> 10), light = light < 1 ? 1 : light > 30 ? 30 : light;
            put(order[i]); put((flags & 0x1000) != 0); put((p[1] + light) & 255); put(sides);
            for (int k = 0; k < sides; k++) { int q = p[3 + k]; vlist &w = o->v[q]; put(q); put(w.x); put(w.y); put(w.z); put(o->pv[q].x); put(o->pv[q].y); }
        }
    }
}
static void write_frame() {
    if (stars && demo_frames & 1) return;
    if (polygons) return write_polygons();
    fwrite(Shim::palette, 4, 256, stdout);
    if (scroller) { fwrite(Shim::vram + Shim::startpixel, 1, 640 * 350, stdout); return; }
    if (last || stars) fwrite(Shim::vram, 1, 128000, stdout);                    // 320x400
    else if (height == 200 || !techno) fwrite(Shim::vram, 1, 64000, stdout);
    else for (int y = 0; y < 200; y++) fwrite(Shim::vram + Shim::startpixel + y * 640, 1, 320, stdout);     // a line in two
}

// The second song from where a scene starts: a tick is 2.5/130 s, a row is 3 ticks, or 6 in orders 2A to 2D, 3E to 42 and from 58 on.
// Most orders have 64 rows; 13, 19, 1B, 26, 29, 2E, 31, 3D, 43, 4C, 57, 5C and 61 are separators.
namespace Music {
static int first_order = 0x14, first_row = 8;
static int ticks() { return int(demo_frames / 70. * 52); }
static int rows(int o) { return o == 0x1A || o == 0x28 || o == 0x34 ? 32 : 64; }
static int speed(int o) { return o >= 0x2A && o < 0x2F || o >= 0x3E && o < 0x44 || o >= 0x58 ? 6 : 3; }
static bool separator(int o) { return o == 0x13 || o == 0x19 || o == 0x1B || o == 0x26 || o == 0x29 || o == 0x2E || o == 0x31 || o == 0x3D || o == 0x43 || o == 0x4C || o == 0x57 || o == 0x5C || o == 0x61; }
static void place(int &order, int &row) {
    int t = ticks() + first_row * speed(order = first_order);
    for (int n; t >= (n = rows(order) * speed(order)); ) { t -= n; do order++; while (separator(order)); }
    row = t / speed(order);
}
void start(Song, int) {}
void end() {}
int sync() { return 99; }
int getRow() { int o, r; if (!techno) return 63; place(o, r); return r; }
int getOrder() { int o, r; if (city) return demo_frames < 269 ? 0x12 : 0x13; if (!techno) return 99; place(o, r); return o; }
int getPlusFlags() {
    int o, r; if (last) return demo_frames < 353 ? -17 : -15; if (!techno) return 0; place(o, r);
    bool last = separator(o + 1), first = separator(o - 1);
    return last ? (first ? r - 64 : r < 32 ? -32 : r - 64) : first && r < 32 ? r : -32;
}
static int zero;                         // some parts wait for frames of the music; techno counts ticks
static int now() { return techno ? ticks() : demo_frames; }
void setFrame(int) { zero = now(); }
int getFrame() { return now() - zero; }
}
namespace AudioPlayer {
uint32_t getSamplePosition() { return 0; }
void Update(bool wait) { if (wait) demo_blit(); }        // the same picture for a frame more
}

int main(int argc, char **argv) {
    if (argc > 1 && !strcmp(argv[1], "ships")) U2A::main();
    else if (argc > 1 && !strcmp(argv[1], "explosion")) OUTTA::main();
    else if (argc > 1 && !strcmp(argv[1], "glenz")) Glenz::main();
    else if (argc > 1 && !strcmp(argv[1], "tunnel")) Tunneli::main();
    else if (argc > 1 && !strcmp(argv[1], "techno")) techno = true, KOE::main();
    else if (argc > 1 && !strcmp(argv[1], "panic")) techno = quiet = true, KOE::main(), quiet = false, height = 400, Shutdown::main();
    else if (argc > 1 && !strcmp(argv[1], "forest")) techno = true, Music::first_order = 0x2A, Music::first_row = 0, Forest::main();
    else if (argc > 1 && !strcmp(argv[1], "lens")) techno = true, Music::first_order = 0x2D, Music::first_row = 55, Lens::main();
    else if (argc > 1 && !strcmp(argv[1], "plasma")) techno = true, most = 5000, Music::first_order = 0x3C, Music::first_row = 60, Shim::finishedDemoFirstPart(), PLZ::main();
    else if (argc > 1 && !strcmp(argv[1], "dots")) techno = dots = true, Music::first_order = 0x4B, Music::first_row = 60, Dots::main();
    else if (argc > 1 && !strcmp(argv[1], "water")) techno = true, Music::first_order = 0x56, Music::first_row = 60, Shim::finishedDemoFirstPart(), Water::main();
    else if (argc > 1 && !strcmp(argv[1], "coman")) techno = true, Music::first_order = 0x5B, Music::first_row = 62, Shim::finishedDemoFirstPart(), Coman::main();
    else if (argc > 1 && !strcmp(argv[1], "jelly")) techno = true, height = 400, Music::first_order = 0x60, Music::first_row = 56, Shim::finishedDemoFirstPart(), JPLogo::main();
    else if (argc > 1 && !strcmp(argv[1], "city")) techno = city = true, height = 400, Shim::finishedDemoFirstPart(), U2E::main();
    else if (argc > 1 && !strcmp(argv[1], "end")) last = true, height = 400, End::main();
    else if (argc > 1 && !strcmp(argv[1], "credits")) last = true, height = 400, Credits::main();
    else if (argc > 1 && !strcmp(argv[1], "scroller")) scroller = true, most = 11900, height = 350, EndScrl::main();
    else if (argc > 1 && !strcmp(argv[1], "stars")) stars = true, most = 6000, height = 400, DDStars::main();
    else if (argc > 1 && !strcmp(argv[1], "citypolys")) techno = city = polygons = true, Shim::finishedDemoFirstPart(), U2E::main();
    else return fprintf(stderr, "usage: scenes ships|explosion|glenz|tunnel|techno|panic|forest|lens|plasma|dots|water|coman|jelly|city|end|credits|scroller|stars|citypolys\n"), 2;
}
