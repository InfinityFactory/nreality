; Part 16, END: the final picture comes out of white, stays until the music is near order 1C, and goes to black
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
.export end
.import wait, code, pal
.importzp vjob, vnext, gstep, pal_go, ctrl, scrollx, morder, mrow, mplay

END_CODE = 119                      ; where cfg/mmc5.cfg puts this code
STEP     = 7                        ; frames for each step of the fades: 128 and 64 frames of 1/70 s
WAIT     = 25                       ; white: 32 frames of 1/70 s, with those that the picture takes to load
STAY     = 303-WAIT-4-END_WHITE*STEP ; without music

.code
end:
    lda #$80 | END_CODE
    sta $5115
    jsr main
    lda #$80 | 125                  ; the usual data
    sta $5115
    rts

.segment "ENDING"
.include "build/end.inc"
end_attrs: .incbin "build/end.exr"

; The palette that starts X bytes after end_white or end_black, in the next vblank
.macro COLOURS table
    .local @one
    ldy #0
@one:
    lda table,x
    sta pal,y
    inx
    iny
    cpy #16
    bne @one
    inc pal_go
.endmacro

main:
    ldx #0
    stx vnext
    stx vjob
    stx gstep
    stx gstep+1
    stx scrollx
    lda #$60                        ; rts: nothing more for the NMI
    sta code
    lda #$80
    sta ctrl
    inc vjob
    jsr wait                        ; the video is white, so it can go off
    lda #6                          ; off, but no black column on the left (jsnes)
    sta $2001
    ldx #0
    stx $5130                       ; first page of CHR
    stx $5105                       ; one name table
    lda #1                          ; 4K banks: the first squares of a line can come from this one, where the tile 255 is empty
    sta $5101
    lda #END_BANK+3
    sta $5127
    sta $512B
    lda #2
    sta $5104
    lda #$20                        ; names: 0-255 again and again, but the first row is empty
    sta $2006
    stx $2006
    lda #255
    ldx #32
:   sta $2007
    dex
    bne :-
    ldx #32
    ldy #4
:   stx $2007
    inx
    bne :-
    dey
    bne :-
    lda #$23                        ; and the attributes, that the first squares use
    sta $2006
    lda #$C0
    sta $2006
    ldx #64
    lda #0
:   sta $2007
    dex
    bne :-
    ldx #0                          ; palette and bank of each square
:   lda end_attrs,x
    sta $5C00,x
    lda end_attrs+$100,x
    sta $5D00,x
    lda end_attrs+$200,x
    sta $5E00,x
    lda end_attrs+$2C0,x            ; the last 256 of 960
    sta $5EC0,x
    inx
    bne :-
    lda #1
    sta $5104
    jsr wait
    lda #$0E
    sta $2001
    inc gstep
    ldx #WAIT
    jsr frames_x
    ldx #0                          ; out of white: 16 steps, 256 bytes
@white:
    COLOURS end_white
    inc gstep
    jsr step
    bne @white
    lda mplay                       ; until order 1A row 49, 16 rows before the part after the separator
    bne @music
    ldx #STAY
    jsr frames_x
    beq @out
@music:
    jsr wait
    lda morder
    cmp #$1A
    bcc @music
    bne @out
    lda mrow
    cmp #49
    bcc @music
@out:
    ldx #16
@black:
    COLOURS end_black
    inc gstep
    jsr step
    cpx #(END_BLACK+1)*16
    bne @black
    rts

step:                               ; keeps X
    ldy #STEP
:   jsr wait
    dey
    bne :-
    cpx #0
    rts
frames_x:
    jsr wait
    dex
    bne frames_x
    rts
