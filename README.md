# NReality

[![tests](https://github.com/InfinityFactory/nreality/actions/workflows/tests.yml/badge.svg)](https://github.com/InfinityFactory/nreality/actions/workflows/tests.yml)

*Second Reality*, the 1993 PC demo by Future Crew, on the NES: a real 6502 ROM for
the MMC5 mapper, made from the original source code and data that Future Crew
[released into the public domain](https://github.com/mtuomi/SecondReality).

NReality is short for NES Reality. This is an unofficial port: it is not made or endorsed by Future Crew.

<img src="docs/pictures/title.png" width="256" alt="The title screen"> <img src="docs/pictures/glenz.png" width="256" alt="A blue solid inside a red one"> <img src="docs/pictures/circles.png" width="256" alt="Crossing circles">
<img src="docs/pictures/mountains.png" width="256" alt="A text that runs over the mountains, behind the leaves"> <img src="docs/pictures/lens.png" width="256" alt="A lens over a face"> <img src="docs/pictures/rotozoomer.png" width="256" alt="The same face, turning and zooming">
<img src="docs/pictures/plasma.png" width="256" alt="The plasma"> <img src="docs/pictures/cube.png" width="256" alt="The cube with moving faces"> <img src="docs/pictures/mirrors.png" width="256" alt="A sword reflected by mirror balls">
<img src="docs/pictures/jelly.png" width="256" alt="The picture that shakes like jelly"> <img src="docs/pictures/city.png" width="256" alt="The flight through the 3D city"> <img src="docs/pictures/rings.png" width="256" alt="The two rings with the name of Future Crew">

Every picture on this page comes from the ROM, in an emulator.

## Why

In the summer of 1993, in Finland, Future Crew won the PC demo competition of the
Assembly party with *Second Reality*: tunnels, plasma, a lens, a flight through a
3D city, all in time with the music, at a time when few demos did that. There was
no 3D card to help, only the processor and a plain VGA card. In 1999 the readers of
Slashdot put it among the "Top 10 Hacks of All Time", and in 2013, for its 20th
birthday, its authors gave the source code to everyone.

It took a PC and made it do what it was not built for. The best thank you we could
think of was to do the same to a machine ten years older: the hardware of the NES
is from 1983. It gets to the party 33 years late.

## Watch it

Download [`nreality.nes`](https://github.com/InfinityFactory/nreality/releases/latest)
from the latest release, or take it from `dist/` in this repository, and open it in
an emulator that supports the MMC5 (mapper 5), such as
[Mesen 2](https://github.com/SourMesen/Mesen2). There is nothing to play: sit back
and turn the sound up.

The demo stops for a moment in the middle and looks as if it had crashed. The
original did that too.

There is also a **hidden part**, as in the original: a flight through the stars with
its own music. Hold SELECT while you turn the console on or press reset. START then
goes back to the beginning of the demo.

The ROM was tested in emulators only, not on a real console. If you try it on one,
please [tell us](https://github.com/InfinityFactory/nreality/issues/new/choose) how it goes.

## How it works

The cartridge has 1 MB of program and data, 1 MB of tiles and 32 KB of RAM. The
processor is that of the console, at its normal speed, 1.79 MHz. The MMC5 adds a
multiplier, scanline interrupts, and a tile and a palette of its own for each square of
8 x 8 points.

All the parts of the demo are there. Where the 6502 can do it, the pictures are
calculated while you watch:

| Part | Calculated in real time | Pictures per second |
|---|---|---|
| Tunnel | 45 rings of 64 dots | 12 |
| Circles and bars | 128 x 56 and 64 x 56 points | 30 |
| Rotozoomer | 64 x 56 points | 20 |
| Plasma | 32 x 20 squares, each with a dithered slope | 15 |
| Cube | up to 32 x 28 squares | 7 to 20 |
| Bouncing balls | 512 balls | 12 to 15 |
| Field of sines | 33 rays of 25 points | 12 |
| Hidden part | up to 704 stars | 60 |

Where it cannot, the pictures are prepared and the processor unpacks them or puts
them together:

- **Glenz vectors**: about 45,000 different tiles, replaced by the 4,096 that serve best.
- **3D city**: 622 pictures of about 170 bytes each, from a decoder that guesses how
  each line goes on.
- **Mountains, mirror balls**: a few tiles for each square, chosen as the text or the sword goes by.
- **Jelly picture**: 7 prepared widths; the height is stretched line by line, at each frame.

The two songs, of 8 channels each, are arranged for the sound channels of the NES by a
converter that plays the original modules tick by tick. The two strongest voices are always
on the pulses of the console. The others go to the two of the MMC5, which some emulators do
not play, and an unmodified western console does not either. The voice that says "I am not
an atomic playboy" is there too.

Each part is simpler than the original in some way: fewer colours, larger points, fewer
pictures per second. The [plan](docs/PLAN.md) lists all the differences, part by part.

## Build

You need [cc65](https://cc65.github.io/), Python 3 with `numpy`, a C++ compiler, and
next to this folder the original sources and their
[C++ port](https://github.com/XorJS/SecondRealityPlusPlus), which draws the 3D
scenes and holds the data of many parts in a form that is easy to read:

```sh
git clone https://github.com/mtuomi/SecondReality.git ../second-reality
git clone --branch v1.0 https://github.com/XorJS/SecondRealityPlusPlus.git ../SecondRealityPlusPlus
make -j4
```

The ROM is `dist/nreality.nes`. If the sources are elsewhere, use
`make ORIG=path PORT=path`.

| Path | Contents |
|---|---|
| `src/` | The program, in 6502 assembly: one file for each part, and `music.s` for the player |
| `tools/` | The converters from the original data, and the tests |
| `cfg/` | The map of the cartridge |
| `docs/PLAN.md` | How each part is made, and how it differs from the original |

## Test

- `make -j4 test JSNES=path/to/jsnes.min.js` runs the ROM in
  [jsnes](https://github.com/bfirsh/jsnes) 3.1.0, and needs Node.js. It compares the
  frames of every part with a separate drawing of them, and the sound registers with the
  converted songs.
- `make test-mesen` checks the opening and the title in Mesen 2, which is stricter:
  random RAM at power on, and no video writes outside the vblank. The other parts, the
  title apart, have run in jsnes only.
- `make fidelity` and `make ear` measure how near pictures and music are to the original.

## Contact

- Bugs, questions and ideas: [open an issue](https://github.com/InfinityFactory/nreality/issues/new/choose).
- Security problems: see [SECURITY.md](SECURITY.md).
- This and the other projects of Infinity Factory: [infinityfactory.dev](https://infinityfactory.dev).

## Thank you

To Future Crew, for the demo, for its source code, and for everyone who saw it and
decided to learn how computers work. Next time, please invite us.

Thanks also to XorJS for [Second Reality++](https://github.com/XorJS/SecondRealityPlusPlus),
the C++ port that our build uses to draw the 3D scenes and to read much of the
original data, and to Gargaj / Conspiracy for the Windows port it comes from. None of
its code runs on the NES, but without it this ROM could not be built.

## License

Copyright (c) 2026 Infinity Factory. The code of this port is free software,
released under the [GNU General Public License, version 3 only](LICENSE).

The original demo, with its graphics and music, is by Future Crew and is in the
public domain. This project claims no rights to it, nor to its name.
[LICENSING.md](LICENSING.md) has the details. Bug reports and ideas are welcome; pull
requests and patches are not accepted: see [CONTRIBUTING.md](CONTRIBUTING.md). What
changed in each version is in [CHANGELOG.md](CHANGELOG.md).

NES is a trademark of Nintendo. This project is not affiliated with or endorsed by
Nintendo.
