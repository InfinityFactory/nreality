# What each licence covers

| Part | Licence |
|---|---|
| Code of this port: `src/`, `cfg/`, `tools/`, `Makefile`, `.github/` | [GNU GPL, version 3 only](LICENSE) |
| Documentation (`*.md`) | GNU GPL, version 3 only |
| The original *Second Reality*: source code, graphics, music and texts | Public domain, by Future Crew: [Unlicense](third-party/SecondReality-UNLICENSE) |
| The ROM, `dist/nreality.nes`, and the pictures of it in `docs/pictures/` | Our code under the GNU GPL, version 3 only; the original material in the public domain |
| The name "Second Reality" | Not ours: see [TRADEMARKS.md](TRADEMARKS.md) |

Copyright (c) 2026 Infinity Factory, for the code and the documentation of this
port.

## The original material

This repository does not contain the original files, only what the ROM in `dist/` and
the pictures in `docs/pictures/` show of them, converted to the NES. The build reads them from a
copy of <https://github.com/mtuomi/SecondReality>. Future Crew released them into
the public domain in 2013.

The build also uses Second Reality++, the C++ port by XorJS at
<https://github.com/XorJS/SecondRealityPlusPlus>, based on the Windows port by
Gargaj / Conspiracy. It draws the 3D scenes, and the original data of many parts
(the tunnel, the forest, the lens, the plasma, the credits and others) is read from its
files. It is in the public domain too (Unlicense). Its files are not in this repository
either, and none of its code is in the ROM.

Converting a picture or a tune to the NES does not make it ours. We claim no
rights to the pictures, the music and the texts that the tools take from the
original, in any format: use them as freely as the originals.

## The ROM as a whole

The ROM holds both our code and the original material. You may share it, changed
or not, also for money, under the terms of the GPL: include the source code of
your version, or an offer of it as the licence says.
