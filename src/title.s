; Part 03, BEG: the title comes out of white
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
.export title
.exportzp fade
.import wait, pal, code
.importzp vjob, pal_go, ctrl, scrollx

.zeropage
tmp:     .res 1
fade:    .res 1             ; offset of the palette in use (step*16)

.segment "RODATA"
title_exr: .incbin "build/title.exr"
title_pal: .incbin "build/title.pal"

.code
title:
    ; white first, then the video goes off in the vblank: no flash of other colours
    lda #0
    sta fade
    jsr colours
    jsr wait
    lda #$06                ; off, but without the clipping on the left: jsnes shows it in black
    sta $2001
    lda #0
    sta $5130               ; first page of CHR
    sta $5105               ; all name tables on CIRAM page 0
    sta $5127
    sta $512B               ; first tiles of row 0 do not use ExAttr
    lda #2
    sta $5104               ; ExRAM open to the CPU

    ; ExRAM: palette and CHR bank of each tile
    ldx #0
:   lda title_exr,x
    sta $5C00,x
    lda title_exr+$100,x
    sta $5D00,x
    lda title_exr+$200,x
    sta $5E00,x
    lda title_exr+$2C0,x    ; last 256 of the 960 bytes
    sta $5EC0,x
    inx
    bne :-
    lda #1
    sta $5104               ; ExAttr mode

    ; name table: tile numbers 0..255, repeated
    lda #$20
    sta $2006
    stx $2006
    ldy #4
:   stx $2007
    inx
    bne :-
    dey
    bne :-

    ; those first tiles take their palette from the normal attributes
    lda #$23
    sta $2006
    lda #$C0
    sta $2006
    lda title_exr+2         ; tile 2 -> bits 2-3
    and #$C0
    lsr
    lsr
    sta tmp
    lda title_exr           ; tiles 0 and 1 -> bits 0-1
    and #$C0
    lsr
    lsr
    lsr
    lsr
    ora tmp
    lsr
    lsr
    sta $2007

    lda #$60                ; rts: nothing more to write
    sta code
    lda #$80
    sta ctrl
    stx scrollx             ; 0
    inc vjob
    jsr wait
    lda #$0E                ; bit 2: no clipping on the left (jsnes applies it to the background too)
    sta $2001               ; background on, all white

    ; fade from white: 8 steps in about 1.8 s, like the 128 frames at 70 Hz
@step:
    ldy #14
:   jsr wait
    dey
    bne :-
    lda fade
    clc
    adc #16
    sta fade
    pha
    jsr colours
    pla
    cmp #128
    bne @step
    rts

colours:
    ldy fade
    ldx #0
:   lda title_pal,y
    sta pal,x
    iny
    inx
    cpx #16
    bne :-
    inc pal_go
    rts
