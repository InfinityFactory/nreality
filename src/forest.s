; Part 08, FOREST: the text that runs over the mountains, behind the leaves
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; The name table never changes. Each square where the text can pass has its own few tiles, with the same number in different
; banks: a byte of the ExRAM chooses one. To know which, the CPU keeps a window of the text, 237x31 points, in the PRG-RAM and looks
; at 0 to 6 points of it for each square (code and tables made by tools/forest.py). A picture is a step of one column, 23 in a second.
.export forest
.import wait, code, pal
.importzp vjob, vnext, bank8, pal_go, ctrl, scrollx, gstep, morder, mrow, mplay

FOREST_BANK = 96                    ; where cfg/mmc5.cfg puts this code. The code that looks at the points follows
LOOK_BANK = $80 | 97
SCREEN = $8000 + $2000 - 1920       ; the screen without text, at the end of its last bank
RING   = $6000                      ; a page of 512 bytes for two rows of points, in bits 7 and 6. The window starts at `step` mod 256
BUF    = $0400                      ; new bytes for the ExRAM, in the space of `code`
WIDE   = 237
LEFT   = 104                        ; empty columns at the start

.segment "ZP07": zeropage
key:     .res 1                     ; points of a square
step:    .res 2
text:    .res 2                     ; next column
left:    .res 2                     ; columns before the last
i:       .res 1
ptr:     .res 2
; of the NMI
run:     .res 1                     ; not 0 = the text moves
part:    .res 2                     ; fraction of a step
due:     .res 1                     ; steps to make
low:     .res 1                     ; not 0 = the last two rows are to be written
fade:    .res 1                     ; palette in use, and last one to reach
fade_to: .res 1
fade_t:  .res 1                     ; frames to the next, and between two
fade_n:  .res 1

.segment "TILES3B"
    .incbin "build/forest.chr"
.segment "FORSCR"
    .incbin "build/forest.scr"

.code
forest:
    lda #$80 | FOREST_BANK
    sta $5115
    jsr main
    lda #$80 | 125                  ; the usual data
    sta $5115
    rts

.include "build/forest.s"

.segment "FOREST"
.include "build/forest.inc"
columns: .incbin "build/forest.txt"
nothing: .byte 0, 0, 0, 0

; In every NMI
job:
    lda low
    bne :+
    jmp @move
:   LOW_ROWS
    lda #0
    sta low
    inc gstep
    bne @move
    inc gstep+1
@move:
    lda run
    beq :+
    lda part
    clc
    adc #<STEP
    sta part
    lda part+1
    adc #>STEP
    sta part+1
    bcc :+
    inc due
:   lda fade
    cmp fade_to
    beq @end
    dec fade_t
    bne @end
    lda fade_n
    sta fade_t
    inc fade
    jsr colours
    inc pal_go
@end:
    rts

colours:                            ; palette `fade`
    lda fade
    asl
    asl
    asl
    asl
    tax
    .repeat 16, k
        lda fades+k,x
        sta pal+k
    .endrepeat
    rts

; A = palette to reach, X = frames to the first change, Y = between two
start_fade:
    stx fade_t
    sty fade_n
    sta fade_to
    rts

; The next column of text at X in the ring, and 256 further on
.macro FEED group
    .repeat 4, k
        sta RING + (group * 4 + k) * 512,x
        sta RING + (group * 4 + k) * 512 + 256,x
        .if k < 3
            asl
            asl
        .endif
    .endrepeat
.endmacro
feed:
    ldy #0
    lda (text),y
    FEED 0
    iny
    lda (text),y
    FEED 1
    iny
    lda (text),y
    FEED 2
    iny
    lda (text),y
    FEED 3
    rts
next_column:
    lda left                        ; the last one is repeated, as in the original
    ora left+1
    beq @end
    lda left
    bne :+
    dec left+1
:   dec left
    lda text
    clc
    adc #4
    sta text
    bcc @end
    inc text+1
@end:
    rts

until:                              ; order X, row Y. At once without music
    lda mplay
    beq @end
    cpx morder
    bcc @end
    bne until
    cpy mrow
    beq @end
    bcs until
@end:
    rts

main:
    lda #0                          ; the screen is black
    sta $2001
    sta run
    sta part
    sta part+1
    sta due
    sta low
    sta fade
    sta fade_to
    sta step
    sta step+1
    sta gstep
    sta gstep+1
    sta scrollx
    sta $5113
    lda #3
    sta $5130
    ldx #LOOK_BANK + LOOKS - 1
    stx bank8
    stx $5114
    ldx #0
    lda #2
    sta $5104
:   lda SCREEN+960,x
    sta $5C00,x
    lda SCREEN+960+$100,x
    sta $5D00,x
    lda SCREEN+960+$200,x
    sta $5E00,x
    lda SCREEN+960+$2C0,x
    sta $5EC0,x
    inx
    bne :-
    lda #1
    sta $5104
    lda #<SCREEN
    sta ptr
    lda #>SCREEN
    sta ptr+1
    lda #30
    sta i
    jsr wait                        ; the NMI must not come between the writes to $2006 and to $2007
    lda #$20
    sta $2006
    stx $2006
    ldx #0
@names:                             ; about half a frame
    ldy #0
:   lda (ptr),y
    sta $2007
    iny
    cpy #32
    bne :-
    lda ptr
    clc
    adc #32
    sta ptr
    bcc :+
    inc ptr+1
:   dec i
    bne @names

    ; the window: 104 empty columns, then 133 of text
    lda #<nothing
    sta text
    lda #>nothing
    sta text+1
    ldx #0
:   jsr feed
    inx
    cpx #LEFT
    bne :-
    lda #<columns
    sta text
    lda #>columns
    sta text+1
    lda #<639
    sta left
    lda #>639
    sta left+1
:   jsr feed
    jsr next_column
    inx
    cpx #WIDE
    bne :-

    lda #$4C                        ; code = jmp job
    sta code
    lda #<job
    sta code+1
    lda #>job
    sta code+2
    lda #$80
    sta ctrl
    lda #1
    sta vnext
    sta vjob
    jsr wait
    lda #$0E
    sta $2001

    ldx #$2A
    ldy #0
    jsr until
    lda #5                          ; the leaves, in 64/70 s
    ldx #6
    ldy #11
    jsr start_fade
    ldy mplay
    bne :+
    ldx #60                         ; without music
@pause:
    jsr wait
    dex
    bne @pause
:   ldx #$2A
    ldy #32
    jsr until
    lda #10                         ; the ground and the text, in 126/70 s
    ldx #11
    ldy #21
    jsr start_fade
    lda #1
    sta run
@step:
    inc step
    bne :+
    inc step+1
:   lda step
    clc
    adc #WIDE-1
    tax
    jsr feed
    jsr next_column
    ldx #LOOK_BANK
@look:
    stx bank8
    stx $5114
    txa
    pha
    ldx step
    jsr $8000
    pla
    tax
    inx
    cpx #LOOK_BANK + LOOKS
    bne @look
@due:
    lda fade
    cmp #15
    bne :+
    jmp @end
:   lda due
    beq @due
    dec due
    lda $5204                       ; forget the last line found
    lda #FIRST_LINE
    sta $5203
:   bit $5204
    bpl :-
    HIGH_ROWS
    lda #1
    sta low
    lda fade_to
    cmp #15
    beq @step_far
    lda step+1                      ; the end: order 2D row 53, or the last step without music
    cmp #>LAST_STEP
    bcc :+
    lda step
    cmp #<LAST_STEP
    bcs @out
:   lda morder
    cmp #$2D
    bne @step_far
    lda mrow
    cmp #53
    bcc @step_far
@out:
    lda #15
    ldx #6
    ldy #11
    jsr start_fade
@step_far:
    jmp @step
@end:
    jsr wait
    lda #0
    sta vnext
    jsr wait
    lda #0
    sta vjob
    rts
