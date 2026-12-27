; Part 02, OUTTA: the explosion and its shock wave, 45 steps of 4/70 s
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; The name table never changes: each step only changes the attributes, that is the bank where each
; square finds its tile. They are written while the picture is being drawn, just behind the beam:
; each row after it has been drawn, the last one before the picture ends. So the next frame shows
; the new step whole. See tools/explosion.py.
.export explosion
.exportzp boomf                     ; for the tests
.import wait, code, pal, sync
.importzp vjob, pal_go, ctrl

BOOM_BANK = 40                      ; where cfg/mmc5.cfg puts them
FIRST_LINE = 110                    ; a row takes 550 cycles to write and 909 to draw

.zeropage
from:    .res 2
to:      .res 2
rows:    .res 1
part:    .res 1                     ; fraction of a frame, in 256ths
left:    .res 1                     ; pictures left in this bank
bank:    .res 1
boomf:   .res 1                     ; step on the screen + 1, 0 = none

.segment "BOOM"
pictures: .incbin "build/explosion.bin"

.segment "RODATA"
boom_nam: .incbin "build/explosion.nam"

.code
.include "build/explosion.inc"
boom_pal: .incbin "build/explosion.pal"     ; here, because $A000 shows the pictures

; A row of the name table -> video memory. Called by the NMI
row:
    lda to+1
    sta $2006
    lda to
    sta $2006
    ldy #0
:   lda (from),y
    sta $2007
    iny
    cpy #32
    bne :-
    ; both go to the next row
next:
    lda from
    clc
    adc #32
    sta from
    bcc :+
    inc from+1
    clc
:   lda to
    adc #32
    sta to
    bcc :+
    inc to+1
:   rts

explosion:
    lda #$4C                        ; code = jmp row
    sta code
    lda #<row
    sta code+1
    lda #>row
    sta code+2
    lda #<boom_nam
    sta from
    lda #>boom_nam
    sta from+1
    lda ctrl                        ; the hidden name table
    and #1
    eor #1
    asl
    asl
    ora #$20
    sta to+1
    lda #0
    sta to
    sta part
    lda #30
    sta rows
:   inc vjob
    jsr wait
    dec rows
    bne :-
    lda #$60
    sta code
    ldx #10
    jsr sync                        ; before open: its table is at $A000 too
    lda #$80 | BOOM_BANK
    sta bank
    jsr open

@step:
    lda boomf
    cmp #BOOM_PICTURES
    bcs @palette                    ; the last ones only turn white
    lda left
    bne :+
    inc bank
    jsr open
:   dec left
    jsr picture
@palette:
    lda boomf                       ; step * 16
    asl
    asl
    asl
    asl
    clc
    adc #<boom_pal
    sta to
    lda boomf
    php
    lsr
    lsr
    lsr
    lsr
    plp
    adc #>boom_pal
    sta to+1
    ldy #15
:   lda (to),y
    sta pal,y
    dey
    bpl :-
    lda boomf
    bne :+
    lda ctrl                        ; the first step also shows the other name table
    eor #1
    sta ctrl
    inc vjob
:   inc pal_go
    inc boomf
    jsr wait
    lda part                        ; 4/70 s = 3 frames and 111/256
    clc
    adc #111
    sta part
    ldx #2
    bcc :+
    inx
:   jsr wait
    dex
    bne :-
    lda boomf
    cmp #BOOM_STEPS
    bne @step
    lda #$80 | 125                   ; the usual data. The screen stays white
    sta $5115
    rts

open:
    lda bank
    sta $5115
    lda #<$A000
    sta from
    lda #>$A000
    sta from+1
    lda #BOOM_PER_BANK
    sta left
    rts

picture:
    lda #<($5C00 + 3*32)
    sta to
    lda #>($5C00 + 3*32)
    sta to+1
    lda #BOOM_ROWS
    sta rows
    lda $5204                       ; forget the last line found
    lda #FIRST_LINE
    sta $5203
:   bit $5204
    bpl :-
@row:
    ldy #31
:   lda (from),y
    sta (to),y
    dey
    bpl :-
    jsr next
    dec rows
    bne @row
    rts
