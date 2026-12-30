; NReality - startup, vblank, order of the parts
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
; Music to start with, a segment of tools/music.py. The tests build other ROMs with -D SEGMENT=n
.ifndef SEGMENT
SEGMENT = 0
.endif

; Part to start with. 3 = only the title, 4 = the title without music, then part 04,
; 5 = parts from 05, without music (to try them quickly)
.ifndef PART
PART = 0
.endif

.import music_power, boot, music_start, music_tick
.importzp morder
.import alku, alku_load, ships, explosion, sync, title, glenz, tunnel, techno, panic, forest, lens, plasma, dots, water, coman, jelly, city, city_load, end, credits
.export wait, code, pal
.exportzp frames, vjob, vnext, bank8, irqv, gstep, pal_go, ctrl, scrollx, ctrl_now, scrollx_now

.segment "HEADER"
    .byte "NES", $1A
    .byte 64, 128           ; 64*16K PRG, 128*8K CHR
    .byte $50, $08          ; mapper 5, NES 2.0 format
    .byte 0, 0, $09, 0      ; 32K of PRG-RAM
    .byte 0, 0, 0, 0        ; NTSC

.zeropage
frames:  .res 1             ; frame counter, incremented by the NMI
pal_go:  .res 1             ; not 0 = the NMI loads pal
vjob:    .res 1             ; not 0 = the NMI runs code, then moves the screen
vnext:   .res 1             ; vjob after that: not 0 = code runs in every NMI
bank8:   .res 1             ; bank at $8000 for the parts (the music takes its own in the NMI)
irqv:    .res 2             ; where the scanline IRQ goes, for the parts that turn it on
gstep:   .res 2             ; picture on the screen + 1, 0 = none (for the tests)
ctrl:    .res 1             ; $2000 and horizontal scroll for that moment
scrollx: .res 1
ctrl_now: .res 1            ; those in use
scrollx_now: .res 1

.bss
pal:     .res 16
code:    .res 1216          ; writes to the video memory, prepared by the parts

.segment "MUSIC"
    .incbin "build/music.bin", 0, $3A000  ; banks 0-25: the rest of the file is empty

.segment "VOICE35"              ; recorded voices, in the room left by the graphics: HOLES of tools/music.py
    .incbin "build/music.35.hole", 448
.segment "VOICE43"
    .incbin "build/music.43.hole", 5184
.segment "VOICE83"
    .incbin "build/music.83.hole", 1984
.segment "VOICE85"
    .incbin "build/music.85.hole", 5120
.segment "VOICE100"
    .incbin "build/music.100.hole", 1856
.segment "VOICE103"
    .incbin "build/music.103.hole", 6208
.segment "VOICE104"
    .incbin "build/music.104.hole", 6144
.segment "VOICE111"
    .incbin "build/music.111.hole", 5888
.segment "VOICE125"
    .incbin "build/music.125.hole", 5440

.segment "SAMPLES"
    .incbin "build/music.dmc", 0, $2000

.segment "SAMPLES2"
    .incbin "build/music.dmc", $2000, $2000

.segment "TILES"
    .incbin "build/title.chr"
    .incbin "build/credits.chr", 0, 53 * 4096     ; the opening, the final picture and the credits
    .incbin "build/stars.chr", 0, 6 * 4096        ; from bank 57 on
    .repeat 256                     ; bank 63: full tiles of colour 1, the shutters of part 04
        .res 8, $FF
        .res 8, 0
    .endrepeat

.segment "TILES1"               ; second page of 256K, $5130 = 1
    .incbin "build/explosion.chr"   ; with the tiles of the ships

.segment "TILES2"               ; third page
    .incbin "build/glenz.chr"
.segment "TILES2B"              ; its bank 16
    .incbin "build/tunnel.chr"
.segment "TILES2G"              ; its bank 54
    .incbin "build/scroller.chr"

.code
reset:
    sei
    cld
    ldx #$40
    stx $4017               ; no IRQ from the frame counter
    ldx #$FF
    txs
    inx
    stx $2000
    stx $2001
    stx $4010
    stx $4015
    stx $5204               ; no scanline IRQ
    bit $2002
:   bit $2002
    bpl :-
    txa
:   sta $00,x
    sta $0100,x
    sta $0300,x
    sta $0400,x
    sta $0500,x
    sta $0600,x
    sta $0700,x
    inx
    bne :-
:   bit $2002
    bpl :-

    ; --- MMC5 ---
    lda #3
    sta $5100               ; PRG: four 8K windows
    lda #$80|125
    sta $5115               ; $A000 = bank 125 (data)
    lda #$80|126
    sta $5116               ; $C000 = bank 126 (DPCM samples)
    lda #0
    sta $5101
    sta $5130
    sta $5200               ; no vertical split

    jsr music_power
    jsr boot                ; music_init, or part 19 if SELECT is held
.if PART < 3
    jsr alku_load
.endif
    lda #$80
    sta ctrl_now
    sta $2000               ; NMI on
.if PART < 3
    ldx #40                 ; a moment of black, for the television
:   jsr wait
    dex
    bne :-
    lda #$0E                ; bit 2: no clipping on the left (jsnes applies it to the background too)
    sta $2001
.endif
    .if PART < 4
    lda #SEGMENT
    jsr music_start
    .endif
.if PART < 3
    jsr alku
    ldx #9
    jsr sync
    jsr ships
    jsr explosion
    ldx #11
    jsr sync
.endif
.if PART = 5
    jsr bare
    jsr tunnel
    jsr techno
    jsr panic
    jsr forest
    jsr lens
    jsr plasma
    jsr dots
    jsr water
    jsr coman
    jsr jelly
    jsr city_load
    jsr city
    jsr end
    jsr credits                     ; and part 18, which never ends
.else
    jsr title
.endif
.if PART < 3 .or PART = 4
    lda #3                  ; the second song
    jsr music_start
    jsr glenz
    jsr tunnel
    jsr techno
    jsr panic
    jsr forest
    jsr lens
    jsr plasma
    jsr dots
    jsr water
    jsr coman
    jsr jelly
.endif
.if PART < 3
    jsr city_load
    lda #1                  ; the first song again, from order 12
    jsr music_start
    jsr city
    jsr end
    jsr credits                     ; and part 18, which never ends
.endif
forever:
    jmp forever

.if PART = 5                        ; what the parts before would leave: a black screen
bare:
    lda #2
    sta $5130
    sta $5102
    sta $5104
    lda #1
    sta $5103
    lda #$44
    sta $5105
    lda #$0E
    sta $2001
    ldx #0
    lda #63
:   sta $5C00,x
    sta $5D00,x
    sta $5E00,x
    sta $5F00,x
    inx
    bne :-
    lda #1
    sta $5104
    lda #$80
    sta ctrl
    lda #$0F
    sta morder
    rts
.endif

; Until the next frame
wait:
    lda frames
:   cmp frames
    beq :-
    rts

nmi:
    pha
    txa
    pha
    tya
    pha
    bit $2002
    lda vjob
    beq @palette
    lda #2                  ; ExRAM open to the CPU
    sta $5104
    jsr code
    lda #1                  ; ExAttr mode
    sta $5104
    lda vnext
    sta vjob
    lda ctrl
    sta ctrl_now
    lda scrollx
    sta scrollx_now
@palette:
    lda pal_go
    beq @scroll
    lda #$3F
    sta $2006
    ldx #0
    stx $2006
:   lda pal,x
    sta $2007
    inx
    cpx #16
    bne :-
    lda #0
    sta pal_go
@scroll:
    lda #0
    sta $2006
    sta $2006
    lda ctrl_now
    sta $2000
    lda scrollx_now
    sta $2005
    lda #0
    sta $2005
    jsr music_tick
    lda bank8
    sta $5114
    inc frames
    pla
    tay
    pla
    tax
    pla
    rti

irq:
    jmp (irqv)

.segment "VECTORS"
    .word nmi, reset, irq
