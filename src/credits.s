; Part 17, CREDITS: 21 screens, each with a picture that comes from the right and goes to the left, and a text that comes from below and goes back
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; The picture is in the upper half of the second name table, the text in the lower half of the first; the other two halves are always empty.
; So the scroll of the frame moves the picture, and an IRQ at the split line shows the text from its first line. Under the picture and above
; the text there are at least 8 black lines: the exact place of the IRQ in its line does not show.
; A square of the two name tables has one bank and one palette (ExAttr): the tile 255 is empty in all the banks that are used here.
; With 310 frames for 361 of the original, the last frame of a screen and the first two of the next one are black: there the next one is loaded.
.export credits
.import wait, code, pal, scroller
.importzp vjob, vnext, irqv, gstep, pal_go, ctrl, scrollx

CRED_CODE = 119                     ; where cfg/mmc5.cfg puts this code

.segment "ZP17": zeropage
screen:  .res 1
now:     .res 1                     ; frame of the screen, less the still ones
still:   .res 1                     ; still frames to wait
split:   .res 1                     ; line of the text, 240 = none
gap:     .res 1                     ; not 0 = the IRQ under the picture comes first
from:    .res 2
to:      .res 2
bank:    .res 1
bits:    .res 1
wide:    .res 1
rows:    .res 1
place:   .res 1                     ; line of text, 0-3
tile:    .res 1
line:    .res 1                     ; row of squares, from 16
column:  .res 1
at:      .res 1

.code
credits:
    lda #$80 | CRED_CODE
    sta $5115
    jsr main
    jmp scroller                    ; part 18, called from here: a line more in src/main.s would move the code of part 04

.segment "ENDING"
.include "build/credits.inc"

; Lines after the picture: first line of the text half of the second name table, empty, then of the first
irq:
    pha
    lda $5204
    lda gap
    beq @text
    lda #4                          ; $2400, row 15
    sta $2006
    lda #120
    sta $2005
    lda #0
    sta $2005
    sta gap
    lda #<((15*32) & 255)
    sta $2006
    lda split
    cmp #240
    bcs @off
    sta $5203
    pla
    rti
@text:
    lda #0
    sta $2006
    lda #120
    sta $2005
    lda #0
    sta $2005
    lda #<((15*32) & 255)
    sta $2006
@off:
    lda #0
    sta $5204
    pla
    rti

; The place of the frame `now`, in the next one
move:
    ldx now
    lda way_scroll,x
    sta scrollx
    lda way_page,x
    ora #$80
    sta ctrl
    inc vjob
    jsr wait
    lda #$0E
    sta $2001
    ldx now
    lda way_split,x
    sta split
    ldy #0
    cmp #120+9                      ; near the picture, the text itself has those black lines
    bcc :+
    iny
    lda #120
:   sty gap
    sta $5203
    lda $5204                       ; forget the last one
    lda #$80
    sta $5204
    inc gstep
    bne :+
    inc gstep+1
:   rts

; Names, banks and palettes of the picture `screen`, and the colours. `from` = its palettes, 60 bytes. The video is off
picture:
    lda screen
    asl
    asl
    tax
    lda #$24                        ; second name table
    sta $2006
    lda #8
    sta $2006
    lda #0
    sta at
    lda cred_tiles+1,x
    sta tile
@name:                              ; 15 rows of 16 names
    ldy #16
:   lda tile
    sta $2007
    inc tile
    dey
    bne :-
    inc at
    lda at
    cmp #15
    beq @attributes
    cmp #8
    bne :+
    lda cred_tiles+3,x
    sta tile
    lda at
:   tay                             ; the next row
    lsr
    lsr
    lsr
    ora #$24
    sta $2006
    tya
    asl
    asl
    asl
    asl
    asl
    ora #8
    sta $2006
    jmp @name
@attributes:
    lda cred_tiles,x
    sta bank
    lda #<($5C00+8)
    sta to
    lda #>$5C00
    sta to+1
    lda #0
    sta at
@row:
    lda #0
    sta column
    ldx #4
@four:
    ldy #0
    lda (from),y
    sta bits
    inc from
    bne :+
    inc from+1
:
.repeat 4
    lda #0
    lsr bits
    ror
    lsr bits
    ror
    ora bank
    ldy column
    sta (to),y
    inc column
.endrepeat
    dex
    bne @four
    inc at
    lda at
    cmp #15
    beq @colours
    cmp #8
    bne :+
    lda screen
    asl
    asl
    tax
    lda cred_tiles+2,x
    sta bank
:   lda to
    clc
    adc #32
    sta to
    bcc @row
    inc to+1
    bne @row
@colours:
    lda screen
    asl
    asl
    asl
    asl                             ; C = bit 8
    tax
    ldy #0
    bcs @high
:   lda cred_colours,x
    sta pal,y
    inx
    iny
    cpy #16
    bne :-
    inc pal_go
    rts
@high:
    lda cred_colours+$100,x
    sta pal,y
    inx
    iny
    cpy #16
    bne @high
    inc pal_go
    rts

; The text of the screen
text:
    lda #$21                        ; rows 15-29 of the first name table
    sta $2006
    lda #$E0
    sta $2006
    lda #EMPTY
    ldx #240
:   sta $2007
    sta $2007
    dex
    bne :-
    stx place
    stx line
@line:
    lda screen
    asl
    asl
    adc place
    tax
    lda cred_lines,x
    beq @next
    sec
    sbc #1
    asl
    asl
    tax
    lda cred_text,x
    sta column
    lda cred_text+1,x
    sta wide
    lda cred_text+2,x
    sta bank
    lda cred_text+3,x
    sta tile
    lda line
    sta at
    lda #3
    sta rows
@row:
    ldy at                          ; address of the row: $2200 and $5E00 + 32 for each
    lda row_hi,y
    sta $2006
    clc
    adc #$5E-$22
    sta to+1
    lda row_lo,y
    ora column
    sta $2006
    sta to
    ldy #0
@square:
    lda tile
    sta $2007
    inc tile
    lda bank
    sta (to),y
    iny
    cpy wide
    bne @square
    inc at
    dec rows
    bne @row
@next:
    inc line
    inc line
    inc line
    inc place
    lda place
    cmp #4
    bne @line
    rts
row_lo:
.repeat 12, I
    .byte <(I*32)
.endrepeat
row_hi:
.repeat 12, I
    .byte $22+(I >> 3)
.endrepeat

open:                               ; the video goes off, the ExRAM is open
    jsr wait
    lda #0
    sta $5204
    sta $2001
    lda #2
    sta $5104
    rts

main:
    lda #$60                        ; rts: nothing more for the NMI
    sta code
    lda #0
    sta vnext
    sta gstep
    sta gstep+1
    sta screen
    lda #<irq
    sta irqv
    lda #>irq
    sta irqv+1
    lda #<cred_pals
    sta from
    lda #>cred_pals
    sta from+1
    jsr open                        ; all black: the part before ends so
    lda #$44                        ; two name tables side by side
    sta $5105
    lda #1                          ; 4K banks: the first squares of a line can come from this one, where the tile 255 is empty
    sta $5101
    lda #EMPTY_BANK
    sta $5127
    sta $512B
    ldx #0
:   sta $5C00,x
    sta $5D00,x
    sta $5E00,x
    sta $5F00,x
    inx
    bne :-
    lda #$20
    sta $2006
    stx $2006
    lda #EMPTY
    ldy #4
:   sta $2007
    sta $2007
    inx
    bne :-
    dey
    bne :-
    cli
@screen:
    jsr open                        ; frame 0
    jsr picture
    jsr wait                        ; frame 1: a write to the video memory must not meet the NMI
    jsr text
    lda #1
    sta $5104
    lda #2
    sta now
@in:
    jsr move
    inc now
    lda now
    cmp #WAY_IN
    bne @in
    lda #WAY_STILL
    sta now
    lda #WAY_OUT-WAY_IN
    sta still
:   jsr move
    dec still
    bne :-
    lda #WAY_IN
    sta now
@out:
    jsr move
    inc now
    lda now
    cmp #WAY_STILL
    bne @out
    inc screen
    lda screen
    cmp #SCREENS
    bne @screen
    ldx #15                         ; all black for part 18, and only then without the IRQ: the text is still there
    lda #$0F
:   sta pal,x
    dex
    bpl :-
    inc pal_go
    jsr wait                        ; the last frame, empty
    jsr wait
    sei
    lda #0
    sta $5204
    sta $5101
    sta scrollx
    lda #$80
    sta ctrl
    inc vjob
    jmp wait
