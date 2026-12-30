# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
-include local.mk
ORIG ?= ../second-reality
PY   ?= python3
ROM  := build/second-reality.nes

PORT ?= ../SecondRealityPlusPlus
CXX  ?= clang++
# New parts go last: the glenz vectors have no time to spare, and their code must not move
OBJ  := build/alku.o build/ships.o build/explosion.o build/glenz.o build/tunnel.o build/title.o build/music.o build/techno.o build/panic.o build/forest.o build/lens.o build/plasma.o build/dots.o build/water.o build/coman.o build/jelly.o build/city.o build/end.o build/credits.o build/scroller.o build/stars.o
DATA := build/title.chr build/alku.chr build/ships.chr build/explosion.chr build/glenz.chr build/tunnel.chr build/techno.chr build/panic.inc build/forest.chr build/lens.chr build/plasma.chr build/cube.chr build/dots.chr build/water.chr build/coman.chr build/jelly.chr build/music.bin build/city.chr build/end.chr build/credits.chr build/scroller.chr build/stars.chr

# The ROM to give away
dist/nreality.nes: $(ROM)
	mkdir -p dist
	cp $(ROM) $@

$(ROM): build/main.o $(OBJ) cfg/mmc5.cfg
	ld65 -C cfg/mmc5.cfg --dbgfile build/second-reality.dbg -m build/map.txt -Ln build/labels.txt -o $@ build/main.o $(OBJ)

build/%.o: src/%.s $(DATA)
	ca65 -g -I . -o $@ $<

build/alku.chr: $(ORIG)/ALKU/HOI.LBM $(ORIG)/ALKU/FONA.LBM tools/alku.py tools/img2nes.py tools/lbm.py tools/end.py
	mkdir -p build
	$(PY) tools/alku.py $(ORIG)/ALKU build/alku 4

# The 3D scenes are drawn by the C++ port of the demo
build/scenes: tools/scenes.cpp
	mkdir -p build
	$(CXX) -std=c++20 -O1 -w -I$(PORT) -o $@ $< $(wildcard $(PORT)/Blob/*.cpp $(PORT)/Parts/INTRO3D/*.cpp $(PORT)/Parts/PAM/*.cpp $(PORT)/Parts/GLENZ/*.cpp $(PORT)/Parts/TUNNELI/*.cpp $(PORT)/Parts/TECHNO/*.cpp $(PORT)/Parts/PANIC/*.cpp $(PORT)/Parts/FOREST/*.cpp $(PORT)/Parts/LENS/*.cpp $(PORT)/Parts/PLZPART/*.cpp $(PORT)/Parts/DOTS/*.cpp $(PORT)/Parts/WATER/*.cpp $(PORT)/Parts/COMAN/*.cpp $(PORT)/Parts/JPLOGO/*.cpp $(PORT)/Parts/VISU/*.cpp $(PORT)/Parts/CITY/*.cpp $(PORT)/Parts/END/*.cpp $(PORT)/Parts/CREDITS/*.cpp $(PORT)/Parts/ENDSCRL/*.cpp $(PORT)/Parts/DDSTARS/*.cpp) $(PORT)/Parts/Common.cpp $(PORT)/Graphics/shims.cpp

build/ships.chr: build/scenes build/alku.chr tools/ships.py tools/alku.py tools/img2nes.py tools/end.py
	$(PY) tools/ships.py build/scenes build/alku build/ships

build/explosion.chr: build/scenes build/ships.chr tools/explosion.py tools/ships.py tools/alku.py tools/end.py tools/img2nes.py
	$(PY) tools/explosion.py build/scenes build/alku build/ships build/explosion

build/glenz.chr: build/scenes build/title.chr tools/glenz.py tools/alku.py tools/img2nes.py
	$(PY) tools/glenz.py build/scenes build/title.pal build/glenz

build/tunnel.chr: $(PORT)/Parts/TUNNELI/Tunneli_Data.cpp tools/tunnel.py tools/alku.py
	mkdir -p build
	$(PY) tools/tunnel.py $< build/tunnel

build/techno.chr: $(PORT)/Parts/TECHNO/KOE_Data.cpp $(ORIG)/TECHNO/TROLL.UP tools/techno.py tools/alku.py tools/end.py tools/fidelity.py tools/img2nes.py
	mkdir -p build
	$(PY) tools/techno.py $(PORT)/Parts/TECHNO/KOE_Data.cpp $(ORIG)/TECHNO/TROLL.UP build/techno

build/panic.inc: build/techno.chr tools/panic.py
	$(PY) tools/panic.py build/techno.inc $@

build/forest.chr: $(PORT)/Parts/FOREST/Forest_Data.cpp tools/forest.py tools/end.py tools/alku.py tools/img2nes.py
	mkdir -p build
	$(PY) tools/forest.py $< build/forest

build/lens.chr: $(PORT)/Parts/LENS/LENS_MAIN_Data.cpp tools/lens.py tools/end.py tools/alku.py tools/img2nes.py
	mkdir -p build
	$(PY) tools/lens.py $< build/lens

build/plasma.chr: tools/plasma.py tools/img2nes.py
	mkdir -p build
	$(PY) tools/plasma.py build/plasma

build/cube.chr: $(PORT)/Parts/PLZPART/PLZ_Data.cpp tools/cube.py tools/plasma.py tools/img2nes.py
	mkdir -p build
	$(PY) tools/cube.py $< build/cube

build/dots.chr: tools/dots.py tools/img2nes.py
	mkdir -p build
	$(PY) tools/dots.py build/dots

build/water.chr: $(PORT)/Parts/WATER/Water_Data.cpp tools/water.py tools/end.py tools/forest.py tools/alku.py tools/img2nes.py
	$(PY) tools/water.py $< build/water

build/coman.chr: build/scenes $(PORT)/Parts/COMAN/COMAN_Data.cpp tools/coman.py tools/water.py tools/forest.py tools/end.py tools/alku.py tools/img2nes.py
	$(PY) tools/coman.py build/scenes $(PORT)/Parts/COMAN/COMAN_Data.cpp $(PORT)/Parts/Common.cpp build/coman

build/jelly.chr: $(PORT)/Parts/JPLOGO/JP_Data.cpp tools/jelly.py tools/water.py tools/end.py tools/forest.py tools/alku.py tools/img2nes.py
	$(PY) tools/jelly.py $< $(PORT)/Parts/Common.cpp build/jelly

build/citycode: tools/citycode.cpp
	mkdir -p build
	$(CXX) -std=c++17 -O3 -ffast-math -w -o $@ $<

build/city.chr: build/scenes build/citycode tools/city.py tools/end.py tools/alku.py tools/img2nes.py
	$(PY) tools/city.py build/scenes build/citycode build/city

build/end.chr: $(PORT)/Parts/END/END_Data.cpp tools/end.py tools/img2nes.py
	mkdir -p build
	$(PY) tools/end.py $< build/end

# The first page of the CHR after the title: the opening, the final picture, and the credits where there is room
build/credits.chr: $(PORT)/Parts/CREDITS/CREDITS_MAIN_Data.cpp $(PORT)/Parts/CREDITS/CREDITS_MAIN.cpp build/alku.chr build/end.chr tools/credits.py tools/clean.py tools/end.py tools/img2nes.py
	$(PY) tools/credits.py $< $(PORT)/Parts/CREDITS/CREDITS_MAIN.cpp build/alku build/end build/credits

build/stars.chr: $(PORT)/Parts/DDSTARS/DDStars_Data.cpp tools/stars.py tools/end.py tools/img2nes.py
	mkdir -p build
	$(PY) tools/stars.py $< build/stars

build/scroller.chr: $(PORT)/Parts/ENDSCRL/ENDSCRL_MAIN_Data.cpp $(ORIG)/MAIN/DATA/ENDSCROL.TXT tools/scroller.py tools/end.py tools/img2nes.py
	mkdir -p build
	$(PY) tools/scroller.py $< $(ORIG)/MAIN/DATA/ENDSCROL.TXT build/scroller

build/title.chr: $(ORIG)/BEG/SRTITLE.LBM tools/title.py tools/clean.py tools/end.py tools/img2nes.py tools/lbm.py
	mkdir -p build
	$(PY) tools/title.py $< build/title

build/music.bin: $(ORIG)/MAIN/MUSIC0.S3M $(ORIG)/MAIN/MUSIC1.S3M tools/music.py tools/pieces.py tools/s3m.py build/original
	mkdir -p build
	$(PY) tools/music.py build/original build/music $(ORIG)/MAIN/MUSIC0.S3M $(ORIG)/MAIN/MUSIC1.S3M > build/music.txt
	cat build/music.txt

# The same ROM: only the title with the first song, or the title and part 04 with the second
build/title.nes: $(ROM)
	ca65 -g -I . -D PART=3 -o build/start3.o src/main.s
	ld65 -C cfg/mmc5.cfg -o $@ build/start3.o $(OBJ)

build/song1.nes: $(ROM)
	ca65 -g -I . -D PART=4 -o build/song1.o src/main.s
	ld65 -C cfg/mmc5.cfg -o $@ build/song1.o $(OBJ)

# Only the title, with the music of the last parts
build/loop.nes: $(ROM)
	ca65 -g -I . -D PART=3 -D SEGMENT=1 -o build/loop.o src/main.s
	ld65 -C cfg/mmc5.cfg -o $@ build/loop.o $(OBJ)

# From part 05 on, without music and without a wait: for quick tries
build/part5.nes: $(ROM)
	ca65 -g -I . -D PART=5 -o build/part5.o src/main.s
	ld65 -C cfg/mmc5.cfg -Ln build/part5.txt -o $@ build/part5.o $(OBJ)

# Needs jsnes: make test JSNES=path/to/jsnes.min.js (or set it in local.mk). make -j4 is faster
test: test-opening test-title test-song0 test-song1 test-glenz test-tunnel test-techno test-panic test-forest test-lens test-plasma test-dots test-water test-coman test-jelly test-city test-end test-credits test-scroller test-loop test-stars test-song2

test-opening: $(ROM)
	JSNES="$(JSNES)" $(PY) tools/alku_test.py $(ROM) build/labels.txt 6923

test-title: build/title.nes
	mkdir -p build/jsnes
	JSNES="$(JSNES)" node --no-warnings tools/shot.mjs $< build/jsnes 15 50 80 200
	$(PY) tools/compare.py build/title.png build/jsnes/f200.png

test-glenz: $(ROM)
	JSNES="$(JSNES)" $(PY) tools/glenz_test.py $< build/labels.txt

test-tunnel: $(ROM)
	JSNES="$(JSNES)" $(PY) tools/tunnel_test.py $< build/labels.txt $(PORT)/Parts/TUNNELI/Tunneli_Data.cpp 8423

test-techno: $(ROM)
	JSNES="$(JSNES)" $(PY) tools/techno_test.py $< build/labels.txt build/techno.inc $(PORT)/Parts/TECHNO/KOE_Data.cpp $(ORIG)/TECHNO/TROLL.UP 9923

test-panic: $(ROM)
	JSNES="$(JSNES)" $(PY) tools/panic_test.py $< build/labels.txt $(ORIG)/TECHNO/TROLL.UP 13323

test-forest: $(ROM)
	JSNES="$(JSNES)" $(PY) tools/forest_test.py $< build/labels.txt $(PORT)/Parts/FOREST/Forest_Data.cpp build/forest.npz 13723

test-lens: $(ROM)
	JSNES="$(JSNES)" $(PY) tools/lens_test.py $< build/labels.txt build/lens 15423

test-plasma: $(ROM)
	JSNES="$(JSNES)" $(PY) tools/plasma_test.py $< build/labels.txt $(PORT)/Parts/PLZPART/PLZ_Data.cpp 18223

test-dots: $(ROM)
	JSNES="$(JSNES)" $(PY) tools/dots_test.py $< build/labels.txt build/dots.npz 22223

test-water: $(ROM)
	JSNES="$(JSNES)" $(PY) tools/water_test.py $< build/labels.txt build/water.npz 24423

test-coman: $(ROM)
	JSNES="$(JSNES)" $(PY) tools/coman_test.py $< build/labels.txt $(PORT)/Parts/COMAN/COMAN_Data.cpp $(PORT)/Parts/Common.cpp build/coman.npz 26223

test-jelly: $(ROM)
	JSNES="$(JSNES)" $(PY) tools/jelly_test.py $< build/labels.txt build/jelly.npz 27923

test-city: $(ROM)
	JSNES="$(JSNES)" $(PY) tools/city_test.py $< build/labels.txt build/city.npz 28623

test-end: $(ROM)
	JSNES="$(JSNES)" $(PY) tools/end_test.py $< build/labels.txt build/end.npz 32023

test-credits: $(ROM)
	JSNES="$(JSNES)" $(PY) tools/credits_test.py $< build/labels.txt build/credits.npz 32323

test-scroller: $(ROM) build/scenes
	JSNES="$(JSNES)" $(PY) tools/scroller_test.py $< build/labels.txt build/scroller.npz build/scenes $(ORIG)/MAIN/DATA/ENDSCROL.TXT 38823 14000

# The end of the first song, which goes on from its order 21 (its frame is in build/music.txt), and a round more
test-loop: build/loop.nes
	JSNES="$(JSNES)" node --no-warnings tools/listen.mjs $< build/music.1.trace build/music2.wav `sed -n 's/.*order 21, frame //p' build/music.txt`

# The hidden part, and its music: the end of the segment 2 goes on in the segment 1
test-stars: $(ROM) build/scenes
	JSNES="$(JSNES)" $(PY) tools/stars_test.py $< build/labels.txt build/scenes $(PORT)/Parts/DDSTARS/DDStars_Data.cpp

test-song2: $(ROM)
	HOLD=select JSNES="$(JSNES)" node --no-warnings tools/listen.mjs $< build/music.2.trace build/music3.wav 1:`sed -n 's/.*order 19, frame //p' build/music.txt`

test-song0: build/title.nes
	JSNES="$(JSNES)" node --no-warnings tools/listen.mjs $< build/music.0.trace build/music0.wav

test-song1: build/song1.nes
	JSNES="$(JSNES)" node --no-warnings tools/listen.mjs $< build/music.3.trace build/music1.wav

# Stricter, needs Mesen 2: MESEN=path/to/Mesen if it is not in ~/Applications
test-mesen: $(ROM) build/title.nes
	MESEN="$(MESEN)" $(PY) tools/mesen.py build/title.nes build/mesen
	$(PY) tools/compare.py build/title.png build/mesen/f200.png
	MESEN="$(MESEN)" $(PY) tools/alku_mesen.py $(ROM) build/labels.txt build/mesen

# How near each part is to the original: needs about 1.8 GB in $(FIDELITY)
FIDELITY ?= build/fidelity
fidelity: $(ROM) build/scenes
	rm -f $(FIDELITY)/rom.*
	ORIG="$(ORIG)" JSNES="$(JSNES)" $(PY) -W ignore tools/fidelity.py build/scenes $(ROM) $(FIDELITY)

# How near the music is to the original, section by section: about a minute the first time, then seconds. The arrangement can be tried without the ROM
EAR ?= build/ear
build/original: tools/original.cpp $(wildcard $(PORT)/Music/st3play.*)
	mkdir -p build
	$(CXX) -std=c++20 -O2 -w -include string -I$(PORT) -o $@ $<
ear: build/original build/music.bin
	for s in 0 1 3; do $(PY) tools/ear.py build/original $(ORIG)/MAIN/MUSIC$$((s / 3)).S3M build/music $$s $(EAR) > build/ear.$$s.txt & done; wait
	cat build/ear.0.txt build/ear.1.txt build/ear.3.txt

clean:
	rm -rf build
.PHONY: test test-opening test-title test-song0 test-song1 test-glenz test-tunnel test-techno test-panic test-forest test-lens test-plasma test-dots test-water test-coman test-jelly test-city test-end test-credits test-scroller test-loop test-stars test-song2 test-mesen fidelity ear clean
