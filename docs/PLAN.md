# Plan of the port

## Basic choices

- **NTSC, 60 Hz.** The original runs at 70 Hz: durations are converted by 6/7.
- **MMC5 mapper** (as in Castlevania III): up to 1 MB of PRG and 1 MB of CHR, tiles
  and palette chosen for each 8x8 square (full screens with no limit of 256 tiles),
  a hardware 8x8 multiplier for 3D, scanline IRQs, 2 more pulse channels.
- **Synchronised to the music**, as in the original: each part reads order and row.
- Computed in real time where the 6502 can do it, prepared animation where it can't.

## Parts, in the order of the demo

| # | Part | Planned technique | Type |
|---|---|---|---|
| 00 | Opening texts and horizon | scrolling background, texts in tiles shifted by 0-7 pixels | **done** |
| 01 | Flying ships | tile animation, 20 frames per second | **done** |
| 02 | Explosion | animation of CHR banks, the whole screen in one frame | **done** |
| 03 | Title | ExAttr screen, fade from white | **done** |
| 04 | Glenz vectors | tile animation, 12 to 20 pictures per second | **done** |
| 05 | Dot tunnel | real time: a map of 128x84 points, 4x3 in each tile, 12 pictures per second | **done** |
| 06 | Techno | real time, 30 pictures per second: the CPU writes maps of 128x56 or 64x56 points; the troll is a picture | **done** |
| 07 | Fake crash | real time: the video address changes at each line, a line and a dot of tiles | **done** |
| 08 | Mountains with scroller | tiles made for each square, chosen by the CPU from the points of the text | **done** |
| 09 | Lens and rotozoomer | lens: sprites over tiles of a larger picture; rotozoomer: real time, 64x56 points, 20 pictures per second | **done** |
| 10 | Plasma and cube | real time, dithered slopes for squares of 8x8: plasma 32x20 squares, 15 pictures per second; cube up to 32x28, 7 to 20 | **done** |
| 11 | Mini vector balls | real time, MMC5 multiplier; 512 balls, each added to the tile of its square with a table; 12 to 15 pictures per second | **done** |
| 12 | Mirror balls | prepared: up to 9 tiles for each of 308 squares, chosen with the ExRAM; 23 steps per second | **done** |
| 13 | 3D sine field | real time, MMC5 multiplier: 33 rays of 25 points; tiles chosen in a table from the light on the two sides of each square; 12 pictures per second | **done** |
| 14 | Jelly picture | height in real time, line by line, at each frame; width from 7 prepared pictures, up to 7 tiles for each square | **done** |
| 15 | 3D city | 622 prepared pictures of 32x20 squares, 12 per second, 170 bytes each: tiles with a straight edge, and a decoder that guesses how each line goes on | **done** |
| 16 | Final picture | ExAttr screen of 960 tiles, three colours mixed in each point pattern; fades with the palette | **done** |
| 17 | Credits | ExAttr: 21 pictures of 16x15 squares, moved by the scroll, and texts under a split line | **done** |
| 18 | End scroller | one name table that goes up behind a hidden row; font of 4 shades in tiles made for each place | **done** |
| 19 | Hidden part (stars) | real time, 60 pictures per second: a ring of 54 pictures in PRG-RAM, one byte for each square, where each star is added once; MMC5 multiplier | **done** |

## Music

Two S3M modules with 8 channels. `tools/music.py` plays them tick by tick, arranges
the voices and writes a stream with the registers that change on each frame; the NES
only reads it, which leaves the CPU to the effects. The voices are arranged for 2 pulses, triangle, noise, DPCM and the 2 pulses of the MMC5. An
unmodified western NES does not play those last two, and neither does jsnes, so on each
frame the two strongest voices go to the internal pulses and the others to the MMC5. A voice
must be 1.15 to 1.35 times as strong (`stay`) to take the place of one that is already there.

`make ear` tells how near the music is to the original, section by section. The original is played
by st3play, a replayer of Scream Tracker 3, one channel at a time (`tools/original.cpp`), and
`tools/ear.py` looks for its notes, melody, bass, chords and attacks in the sound of the NES, as heard with 2 pulses and with 4.
That sound is calculated from the registers. It was checked against the recording of the ROM in jsnes:
the numbers of the opening are the same within one point.

A sample can hold a chord: its part then lists the notes that are heard in it, the strongest first. The first one
counts as any other voice, the others take the pulses that are left.

Most voices use the thinnest wave (12.5%): it has the overtones of the guitars and brass of the original. Each change of wave,
volume and pitch was tried alone, and kept only if the numbers of `make ear` went up. In both songs the triangle, which has no volume,
still makes the bass 3 to 4 dB too strong on 2 pulses.

Order 34 of the second song, the voice that says "I am not an atomic playboy", is a recording of all the channels of the original together, on the DPCM channel
at its highest speed, 33 kHz (`tools/pieces.py`). The riffs after it and at 4:21 were recordings too, but over 2500 Hz the error of the DPCM was as loud as the music: a constant hiss.

In the places that are full of voices (`plain` of `tools/music.py`: orders 35 to 3C and 44 to 57 of the second song, from order 12 on in the first) the loudest voices do not take
turns on the pulses. Each pulse has a line, chosen by instrument and channel; a note comes in only when it starts, and keeps its pulse until it is silent. Fewer notes of the original are there, but they are clear.
`make ear` counts notes, so its numbers go down there.

All the drums are softer than the DPCM could play, and without the highest frequencies: louder, the bits cannot follow the wave. Those of the bank (`drums`) are at 16.9 kHz.
Those of the `plain` places, and those that the next drum would cut, are sounds of their own (`hits`), with their own end: cut halfway they click, and the channel stays away from the middle, so the next ones clip.
The plasma (`liked`) keeps the old drums and voices: it sounds right that way. Outside it, `clear` moves up the instruments that would be a buzz under 135 Hz, and `beat` gives a short bass to the riff.

The other voices come while the music plays: "get down" at 1:19, one at 5:03 and 5:10, and a shout, or a hit, in the last minutes. There only the voice and the drums are recorded,
for the DPCM channel plays one sound at a time, and the other channels go on. These are 23 KB. The end of banks that were not full takes some of the pieces (`HOLES` of `tools/music.py`, `VOICE..` in `cfg/mmc5.cfg`).

The opening is a low sound alone, on a black screen and then under the texts. It is a recording that goes round on the DPCM channel (`drone`): 242 frames in 6 pieces, joined where the wave
crosses the middle. The place was chosen because it is even and has no hit in it, which would come back every 4 seconds. As in the original, it goes on under the first melody until the first drum. The deep hit 4 seconds
before the melody is recorded too. All this is 18 KB, and nearly fills the room for the sounds.
Part 04 needs the music to stay at its place in the banks: the new packets of the opening go in the room of the old ones and at the end of the stream (`Stream.replace`).

The player has to be fast, because part 04 has no time to spare: a pulse that only changes its volume takes the short way.

The stream does not write the same frames twice: a command of 5 bytes plays up to 255 frames from another place, then the player comes back.
The songs repeat themselves, so it takes a quarter less.

## Order of work

1. Startup and title, checked in emulators. **Done.**
2. Music engine and S3M converter, with a first arrangement of both songs. **Done.** The
   first song uses no noise channel, but for a soft cymbal when its melody comes in, and only a
   recording plays during its opening swell. Finer work on the arrangements comes after the graphics.
3. The parts in the order of the demo, starting from the first: the opening decides whether
   people keep watching. **All done.**
   What is left: the judgement on the new arrangement of the music, and a try on a real console.
4. A jump to any part for tests (now: `-D PART=3` shows only the title, `-D PART=4` the title and part 04,
   `-D PART=5` everything from part 05 without music).

## Differences from the original in part 00

- The low sound of the first 46 seconds is a recording of 4 seconds that goes round: it does not swell or change as in the original. In the 15 seconds of black it is
  about 5 dB too loud, and it does not get softer when the melody comes in.
- The credits are a little higher, over the sky only: a text replaces whole 8x8 squares.
- The slate blue of the ground, which the NES does not have, is a mix of points of black, dark blue and grey; the glow behind the
  mountains is made of scattered purple points on black.

## Differences from the original in part 01

- 20 frames per second instead of 70: each frame gets its new tile numbers in 3 vblanks.
- Each 8x8 square has one of four palettes: two for the fighters (blues; grey, light blue and red), the greys of the large ship, the glow.
  Dithering in place of the smooth shading.

## Differences from the original in part 02

- The wave has the colours of the ground (dark blue, two greys, black), the ball of fire two palettes of browns, orange and grey.
- Where the wave passes in front of the ground, the ground is no longer seen through it.
- The fade to white has the few brightness levels of the NES.

## Differences from the original in part 03

- The letters have three tones, as in the original, but the bevel and the face are fine chequers of two colours. The demon is a drawing in four blues: its
  contours are stronger than in the original, so that the face can be read.

## Differences from the original in part 04

- The animation is prepared. About 45000 different tiles are replaced by the 4096 that serve best, each with any of 4 palettes.
- 20 pictures per second while the objects are small, about 12 with the big red solid.
- The faces are flat: one colour, a chequer of two near ones, or for the darkest a quarter of points on black, with 4 palettes at a time. The light faces are
  neutral grey instead of slightly pink. The floor has two plain tints, without its grain.
- Inside the big red solid the blue one shows only its own faces, a little brighter: the red is not seen through them, for it would break them in small pieces.

## Differences from the original in part 05

- 12 pictures per second instead of 70. The path of the tunnel, the size of the rings and the moment of each picture are the same.
- 45 rings of 64 dots instead of 77: one in two is left out in the distance, and the last ones, almost black, are missing.
- The dots are on a grid of 128x84 places, and have 4 greys, one for each 8x8 square.

## Differences from the original in part 06

- Crossing circles: 128x56 points instead of 320x200, 30 pictures per second instead of 70. Each group of 4x2 points is a tile learned from
  the original, in pale lilac, grey and black instead of 8 lilac greys. The paths, the wave and the speed of the rings are the same.
- Bars: 64x56 squares with 4 shades, mixed from 3 colours, instead of 320x200 with 5. A picture is the bars of now and those of 7 and
  14 frames before (about 5 and 9 in the last group); the original has those of 8, 16 and 24 (4, 8 and 12 in the last group).
- In these two scenes 224 lines are used, 7 lines higher than in the other parts: the video is off under them, to send half a picture in each frame.
- At the end the bars slide out by steps of 8 pixels. The troll has 10 colours besides black, mixed by points, and its white flash has 6 steps instead of 16.
- The skin of the troll is a drawing, not a mix by points: `drawn` in `tools/techno.py` makes what differs from its surroundings stronger, and lets only two near browns meet.
  The head is 35 points wide, and the usual mixes hid the face. On squares of 2x2 points the head's error of shape goes from .68 to .44; the price is a skin a bit more orange (hue 12 to 16).
- The circles alone move by 6 places for each ring instead of 8. The colours of the flashes are the nearest of the NES.
- Start: 0.3 s after the end of the tunnel, while the screen is still black, the CPU copies the rings to its RAM.

## Differences from the original in part 07

- The picture has 16 colours, and so has its way to white. Its black points stay black.
- 13 squashed pictures, 40 lines and 52 dots, one in each frame: the times are those of the original (1.75 s against 1.73).
- The dot blinks with 4 greys instead of 31.
- It follows the sources of 1993. The C++ port shows the whole picture for two frames where these squash it to a half and to a quarter.

## Differences from the original in part 08

- 7 colours with the black: dark blue, grey and light blue for the ground, grey and pale lilac for the text, green and grey for the leaves,
  dithered. The darkest navy of the sky is black with a few blue points.
- The text moves at the same speed, a column at a time, about 23 in a second. The original changes a third of its points in each frame,
  here all change together.
- 374 squares can have text. Each has 1 to 14 pictures, 3145 tiles in all, and shows the one that is most like the original, so the edges of the
  letters move by small jumps. 97% of the places that the text
  changes are more like the original with it than without it.
- The fades have 5 steps instead of 63, but go as in the original: from black to grey and then to the colour, and at the end the blue is the
  last. The leaves go black at once.
- A square with leaves has one palette for all its pictures, and their points never change: the text passes behind them, as in the original.

## Differences from the original in part 09

- The face has 10 colours with the black, dithered: 4 for the skin (3 in each 8x8 square), 2 more for the eyes, 3 for the stones, which share
  them with the glass. Its small details are a little stronger than in the original, to survive the few colours.
- The edge and the lights of the lens are 46 sprites, one point in two, so the glass is seen through them, and move in every frame. The picture inside it changes 20 times per second and is
  made of squares of 8x8, so for a frame or two it can lag behind the edge by up to 6 pixels. The middle of each square is
  the point that the original shows there; inside a square the face is always 1.25 times as large. The glass has 4 colours with the black,
  greys and a pale pink over dark blue; similar squares share a tile, so the sign on the forehead is only partly seen through it, and the eyes are not yellow there.
- The rotozoomer has 64x56 points with 4 shades instead of 160x100 with 64 colours; each shade is a fixed mix of points of up to 3 colours.
  There is one set of colours for each 16x16 square: near the eyes and the stones the colours have square edges. The path is the original one. It is drawn 20 times per second instead of 70, and about 1 picture in 60 is skipped.
- It uses 224 lines, as the first scenes of part 06.
- The picture that turns has 128x128 points instead of 256x256, for the same area.
- It starts 3 rows of the music (0.35 s) after the place of the original, when part 08 has ended.
- The two edges that open the face move by whole squares. The fades have 6 and 15 steps instead of 16 and 128.

## Differences from the original in part 10

- The plasma and the cube are calculated for each square of 8x8 instead of each point. The tile of a square is a dithered slope: 24 levels of
  brightness that grow to the right and downwards as in the original. The sine tables, speeds and starting places are those of the original.
- The plasma has 4 palettes of 3 colours for each picture, instead of 192 colours, chosen for whole squares from a table of the two waves.
  Palettes side by side share colours, so most borders are soft; a few still have steps. The original draws the even and the odd columns
  with two different waves, and the eye mixes them; here the two are mixed, so its orange is yellow-green.
- The plasma has 15 pictures per second instead of 70. It stops while it falls. The fades have 8 and 4 steps instead of 128 and 32.
- There are three palettes, as in the C++ port and as the music allows. The source of 1993 has a fourth one.
- The cube has 7 to 20 pictures per second, 10 on average: the larger it is, the fewer. Its path, faces, light and the movement on the faces are
  those of the original; the picture on a face follows the screen with a formula that is wrong by 1 point of 256 in most places.
- Each colour of the cube has 8 lights and 3 shades; the strongest yellow is a little darker than the original. The edges are straight, in 32 directions;
  between two faces sprites draw one side with 4 shades. In 24 of the 302 pictures an edge is too flat for 8 sprites in a line: there it has two flat colours
  on one side and one on the other. When the light is low, parts of a face are black.
- The cube uses 224 lines.

## Differences from the original in part 11

- There are 15 pictures per second instead of 70, and 12 in the two crowded stretches (the full ring, and the end of the rain).
- All 512 balls are calculated, but only 256 have a shadow, wider than in the original. The balls are in steps of 2 points or a little
  more, and all have the same size. Their light goes with the row of the screen (3 pairs of colours), not with the depth of each ball:
  the original has 16 lights. The C++ port shows them all with the darkest one, by a mistake: `ASM.ASM` of 1993 was followed.
- A square of 8x8 shows one of 256 prepared tiles. Where many balls are in one square, some are missing or a little out of place.
- The floor goes from black to dark grey in 3 dithers (1, 2 and 4 points of 16) instead of a smooth slope, and it appears in 2 steps, the near half first.
- The launches, the turning and the bounces follow the formulas of the original. The rain uses other random numbers. In the last 8 seconds
  gravity is added once for each picture, so the heights after some bounces are not the same.
- The final fades to white and to black have 8 steps.

## Differences from the original in part 12

- The sword moves one column at a time, at the speed of the original, in all its reflections. It is drawn with quarters of 4x4 points in 6 shades, so its
  edges have small steps, and the thin reflections and the splinters are coarser. A square of 8x8 that has a piece of the sword has black, not the sea, around it.
- There are four palettes of 3 colours instead of 256 colours: one blue scale for the sea and the balls, greys for the blade, red to orange for the fire and
  brown for the coil and the handle, yellow for the hot fire and then green for the stones. The splinters are grey, with a little brown.
- The fade from black has 5 steps instead of 63, and so has the one to black.

## Differences from the original in part 13

- 12 pictures per second instead of up to 70; the ground still comes up and goes down at each frame. The path is the one of the original.
- 33 rays instead of 160, with 25 points each instead of 128, and every other ray is the mean of its neighbours. The hills keep their
  shape: nine columns out of ten have the edge against the sky within one line of the original. A small far top can disappear for a moment.
- The colours are dithered from four palettes of 3 colours: two purples and a blue in the valleys, three blues on the slopes, light blue on the
  tops. Only the valleys have black points among the others. A square of 8x8 has one
  of 1024 tiles, chosen from 64 states for each side, so the light changes in small steps.

## Differences from the original in part 14

- The height changes at each frame as in the original. The width of the middle has 7 values instead of 16: in one frame out of
  five each edge is 1 or 2 points off, and in 13 frames 3 to 5.
- The picture has 147x200 points instead of 184x400, dithered from four palettes: greys, the blond of the hair, two browns for the skin; the grey
  sky is a checker of two greys.
- While it shakes, some squares use the tile of the nearest bulge, so small details can jump by a point. At rest all the squares are their own.

## Differences from the original in part 15

- 12 pictures per second instead of 35, all at their time. The flight has the length of the original, and the picture keeps its shape: 256x160 points
  instead of 320x150.
- Each square of 8x8 has 3 colours and black, from four palettes that change 63 times, where the scene changes most. Most walls are a fine
  chequer of a grey and a colour, or of two greys: the pinks and lavenders are mostly neutral greys, and a wall can still change its tint a
  little when the palettes change.
- A square shows one of 7x240 straight edges or one of 610 other tiles: long edges have small steps, the ship loses
  its small details, and some small windows come and go.
- The name of the group at the end has four flat tones, always the same: black, grey, light grey and pink, with a chequer of black and grey for the large
  shadows. Its lavender greys are neutral, and its pink is stronger than the original.
- Before the flight the white block and then the white band are those of the 1993 program; the C++ port clears the band.

## Differences from the original in part 16

- The picture has 256x240 points instead of 320x400, dithered from four palettes of three colours and black. The slate blue of the metal is a mix of
  blue, grey and black points.
- The fades have 16 and 8 steps instead of 128 and 64, in the same time, and the black behind passes through two greys.

## Differences from the original in part 17

- The pictures have 128x120 points instead of 160x100 on lines drawn twice, with four palettes each; one of the four is the grey of the text. They are
  drawn with near colours and a little more contrast and colour than the original (`tools/clean.py`), so that shapes stay firm; the darkest colours become sparse points on black.
- The text is 0.8 times as wide and 0.6 times as high, as the screen. The lines are 24 points apart instead of 25.2.
- The texts are those of the C++ port, whose authors took them from the final release: the sources of 1993 are of a version a little older, with
  other credits on six screens.
- Each screen lasts 310 frames of 1/60 s for 361 of 1/70 s. As in the original, nothing waits for the music: the part starts before order 1C and ends in order 2B.

## Differences from the original in part 18

- The text is the file of 1993, `MAIN/DATA/ENDSCROL.TXT`, complete, with its mistakes; the C++ port has the same bytes. `ENDSCRL/ENDSCROL.TXT` in the
  sources is only a draft that the demo did not use.
- The letters are those of the original, 0.4 times as wide and 16 lines high instead of 25, with 4 shades. No line had to be broken,
  and all are centred as in the original.
- The font has no quotation marks, so the original leaves a hole in `John "Ricochet" Smith`. Here they are drawn with its apostrophes.
- The text moves by 3 points every 4 frames, 45 per second on 240 lines for the 70 on 350 of the original. The empty spaces are multiples of 8 lines,
  so a line can come 0.7 s earlier or later than its time, at most.
- 232 lines show; the row under them is black, and it is where the next one is written.
- The original goes on until a key is pressed: the text begins again after its last line, and the song goes back from order 3F to 21. Here it is the same.

## Differences from the original in part 19

- It starts with SELECT held at power on or reset. On the PC it had its own command. The original ends when a key is pressed and leaves the demo; here
  START goes back to the beginning.
- The method is that of the original: a ring of pictures that is never cleared, where each new star is added to all the pictures it passes through, so the sky
  gets fuller at each round; the lower half is the upper one upside down, taken from another moment of the ring. The ring has 54 pictures instead of 64, for
  the same time, 0.9 s. The stars move once per frame, with the perspective, the speeds and the three lights of the original.
- A square of 8x8 can show one star, the nearest one, so there are at most 704 on 256x176 points. In the original the number never stops growing:
  2600 after 17 s, 40,000 of 64,000 points after 80 s, when the sky is almost noise. Here it stays a field of stars.
- The two texts are at the same moments and places, 0.75 times as wide. They move by 4 lines each 3 or 4 frames instead of 1 line at each frame, and the
  squares with letters have no stars: the original shows the stars on the lines between those of the text.
- The music is that of the original, order 46, and then goes on with the rest of the song from order 19, round and round.
