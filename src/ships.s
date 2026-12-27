; Part 01, U2A: the ships fly over the horizon, 20 frames per second
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; Two name tables take turns. While one is on the screen, the other gets its new tile numbers in 3
; vblanks. The attributes are one set for both: they change just before the turn, when the picture
; is being drawn below the ships. tools/ships.py makes the stream and keeps each part in its time.
.export ships
.exportzp shipf                     ; for the tests
.import wait, code, pal
.importzp vjob, pal_go, ctrl, scrollx

BELOW = 122                         ; first line under the ships, plus some margin

.zeropage
np:      .res 2                     ; stream, at $A000
bank:    .res 1
shipf:   .res 1                     ; frame on the screen + 1, 0 = none
steps:   .res 1
to:      .res 2

.segment "SHIPS"
stream: .incbin "build/ships.bin"

.code
.include "build/ships.inc"

; Runs of the next packet -> video memory. Called by the NMI
names:
    ldy #0
    lda (np),y
    beq @end
    tax
    iny
    lda (np),y
    sta $2006
    iny
    lda (np),y
    sta $2006
    iny
:   lda (np),y
    sta $2007
    iny
    dex
    bne :-
    jsr skip
    jmp names
@end:
    iny
skip:                               ; np += Y
    tya
    clc
    adc np
    sta np
    bcc :+
    inc np+1
:   rts

; Runs of the next packet -> attributes
attributes:
    ldy #0
    lda (np),y
    beq @end
    tax
    iny
    lda (np),y
    sta to+1
    iny
    lda (np),y                      ; Y starts from 3
    sec
    sbc #3
    sta to
    bcs :+
    dec to+1
:   iny
:   lda (np),y
    sta (to),y
    iny
    dex
    bne :-
    jsr skip
    jmp attributes
@end:
    iny
    jmp skip

; Goes on in the next bank if this one is over
check:
    ldy #0
    lda (np),y
    cmp #$FF
    bne :+
    inc bank
    lda bank
    sta $5115
    lda #<$A000
    sta np
    lda #>$A000
    sta np+1
:   rts

; The next packet of names, in the next vblank
packet:
    jsr check
    inc vjob
    jmp wait

ships:
    lda #<$A000
    sta np
    lda #>$A000
    sta np+1
    lda #$80 | 32                   ; first bank of the segment
    sta bank
    sta $5115
    lda #$4C                        ; code = jmp names
    sta code
    lda #<names
    sta code+1
    lda #>names
    sta code+2
    ldx #2
:   lda ship_pal,x
    sta pal+13,x
    dex
    bpl :-
    inc pal_go
    jsr wait
    lda #1                          ; this page has the same horizon in the same banks
    sta $5130

    lda #SHIP_INTRO                 ; the horizon in the hidden name table too
    sta steps
:   jsr packet
    dec steps
    bne :-

@frame:
    lda #SHIP_STEP
    sta steps
:   jsr packet                      ; the first vblank also shows the frame before
    dec steps
    bne :-
    lda $5204                       ; forget the last line found
    lda #BELOW
    sta $5203
:   bit $5204
    bpl :-
    jsr check
    jsr attributes
    lda ctrl                        ; the other name table
    eor #1
    sta ctrl
    inc shipf
    lda shipf
    cmp #SHIP_FRAMES
    bne @frame

    lda #$60                        ; shows the last one: the horizon alone
    sta code
    inc vjob
    jsr wait
    lda #$80 | 125                   ; the usual data
    sta $5115
    rts
