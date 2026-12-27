; Part 14, JPLOGO: a picture falls from above and shakes like jelly
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; The height is made while the beam draws: for each line, the line of the picture to show. The width is prepared (tools/jelly.py): the picture
; with 7 bulges, two of them in the name tables. A square has always the same bank and palette, so only the names change. At the start
; the CPU makes, for each bulge, the code that writes its names; the hidden name table takes a third of them in each frame.
; Above and under the picture there is the fill mode of the MMC5, with the empty tile.
.export jelly
.import wait, code, pal
.importzp vjob, vnext, bank8, irqv, gstep, pal_go, ctrl, ctrl_now, scrollx, morder, mrow, mplay

.macpack longbranch

JELLY_BANK = 116                    ; where cfg/mmc5.cfg puts this code. The names are in the next one
BULGES = 7
ROW_SIZE = 12 + 5*WIDE              ; bytes of code for a row
WRITE  = $6000                      ; code of two bulges in each bank of the PRG-RAM

.segment "ZP14": zeropage
ys:      .res 2                     ; line of the picture, in 256ths
add:     .res 2
end:     .res 1
shown:   .res 1                     ; name table on the screen, 0 or 4
hide:    .res 1                     ; the other one
todo:    .res 1                     ; work for the NMI, from way_act
now:     .res 2                     ; frame
at:      .res 2                     ; table to read, for this page of frames
to:      .res 2
from:    .res 2
bulge:   .res 1
third:   .res 1
row:     .res 1
place:   .res 1                     ; name in the third
start:   .res 1
waiting: .res 1
left:    .res 2

.segment "TILES2F"
    .incbin "build/jelly.chr"
.segment "JELNAM"
    .incbin "build/jelly.nam"

.code
jelly:
    lda #$80 | JELLY_BANK
    sta $5115
    jsr main
    lda #$80 | 125                  ; the usual data
    sta $5115
    rts

.segment "JELLY"
.include "build/jelly.inc"

; In the NMI
job:
    lda todo
    and #$7F
    bne :+
    rts
:   sec
    sbc #1
    pha
    lsr
    lsr
    lsr
    sta $5113
    pla
    and #7
    tax
    lda write_hi,x
    pha
    lda write_lo,x
    pha
    rts
.define WRITES WRITE-1, WRITE+9*ROW_SIZE, WRITE+17*ROW_SIZE+1, 0, WRITE+$0FFF, WRITE+$1000+9*ROW_SIZE, WRITE+$1000+17*ROW_SIZE+1
write_lo: .lobytes WRITES
write_hi: .hibytes WRITES

; From line X+1 to line `end`, one line of the picture in `add`/256, as in part 07 (src/panic.s). A line lasts 113 2/3 cycles: each pass
; waits for the MMC5 to say that a line starts, and the last write must fall between points 257 and 320 of that line. When a sample of the
; music is read during a BIT $5204, the CPU reads it twice and the answer is lost: so the first line comes with an IRQ, and for the
; others the CPU asks 4 times and then goes on, a few cycles late for that line only
irq:
    pha
    lda $5204
    lda #0
    sta $5204
    sta waiting
    pla
    rti
raster:
    dex                             ; the IRQ one line before
    stx $5203
    inx
    lda $5204
    lda #$80
    sta waiting
    sta $5204
    cli
:   lda waiting
    bne :-
    sei
    stx $5203
    ldy #8
:   dey
    bne :-
    jmp @line
.align 128                          ; no branch across a page
@line:
    .repeat 4
        bit $5204
        bmi @go
    .endrepeat
@go:
    lda ys+1
    and #$F8
    asl
    asl
    tay
    lda shown
    sta $2006
    lda ys+1
    sta $2005                       ; line
    lda #0
    sta $2005                       ; column
    lda ys
    clc
    adc add
    sta ys
    lda ys+1
    adc add+1
    sta ys+1
    .repeat 13
        nop
    .endrepeat
    inx
    stx $5203                       ; the next one
    sty $2006
    cpx end
    bcc @line                       ; then the fill mode again
    .repeat 4
        bit $5204
        bmi @last
    .endrepeat
@last:
    ldy #10
:   dey
    bne :-
    .repeat 8
        nop
    .endrepeat
    bit ys
    lda #8
    sta $2006
    sty $2005
    sty $2005
    sty $2006
    rts

; The code that writes the names of all the bulges, one row at a time, in the frames of the fall
.macro PUT
    sta (to),y
    iny
.endmacro
first_row:
    lda #0
    sta from
    sta bulge
    lda #$80
    sta from+1
first_of_bulge:
    lda bulge
    lsr
    sta $5113
    lda #<WRITE
    sta to
    lda #>WRITE
    bcc :+
    adc #$0F                        ; C is on
:   sta to+1
    lda #0
    sta row
    sta third
    sta place
    rts
make_row:
    lda bulge
    cmp #BULGES
    jcs done
    ldx place
    ldy #0
    lda #$A9
    PUT
    lda row
    lsr
    lsr
    lsr
    ora #$20
    PUT
    lda #$05
    PUT
    lda #hide
    PUT
    jsr address
    lda #$A9
    PUT
    lda row
    asl
    asl
    asl
    asl
    asl
    ora #LEFT
    PUT
    jsr address
@name:
    lda #$A9
    PUT
    sty left
    txa
    tay
    inx
    lda (from),y
    ldy left
    PUT
    lda #$8D
    PUT
    lda #$07
    PUT
    lda #$20
    PUT
    cpy #ROW_SIZE
    bne @name
    tya
    clc
    adc to
    sta to
    bcc :+
    inc to+1
:   inc row
    stx place
    ldy third
    lda row
    cmp chunk_row+1,y
    bne done
    ldy #0
    sty place
    lda #$60                        ; rts
    sta (to),y
    inc to
    bne :+
    inc to+1
:   inc from+1
    inc third
    lda third
    cmp #3
    bne done
    inc bulge
    jmp first_of_bulge
done:
    rts
address:
    lda #$8D
    PUT
    lda #$06
    PUT
    lda #$20
    PUT
    rts

; Y = low byte of the frame -> A = its value in a table
.macro FRAME table
    lda #<table
    sta at
    lda #>table
    clc
    adc now+1
    sta at+1
    lda (at),y
.endmacro

; Reads the lines of the frame `now`
load:
ldy now
    FRAME way_ys_lo
    sta ys
    FRAME way_ys_hi
    sta ys+1
    FRAME way_add_lo
    sta add
    FRAME way_add_hi
    sta add+1
    FRAME way_end
    sta end
    FRAME way_from
    sta start
    rts

; Shows that frame, which needs the work of its NMI in `todo`
show:
    jsr wait
    lda todo
    bpl :+
    lda shown
    sta hide
    eor #4
    sta shown
:   ldx start
    inc gstep
    bne :+
    inc gstep+1
:   cpx end
    bcs :+
    jsr raster
:   lda #0
    sta todo
    jmp load                        ; the same frame again, if there is no other
next:                               ; the next one, until the last that changes
    lda now
    cmp #<(LENGTH-1)
    lda now+1
    sbc #>(LENGTH-1)
    bcs @end
    inc now
    bne :+
    inc now+1
:   ldy now
    FRAME way_act
    sta todo
    jmp load
@end:
    rts

main:
    lda #0
    sta $2001
    ldx #left+1-ys
:   sta ys,x
    dex
    bpl :-
    sta gstep
    sta gstep+1
    sta scrollx
    lda #$80 | (JELLY_BANK+1)
    sta bank8
    sta $5114
    lda #2                          ; page of 256K of the tiles
    sta $5130
    sta $5104
    lda #$F4                        ; third and fourth name table: the fill mode
    sta $5105
    lda #0
    sta $5106
    sta $5107
    lda #<first
    sta from
    lda #>first
    sta from+1
    lda #63
    ldx #0
:   sta $5C00,x
    sta $5D00,x
    sta $5E00,x
    sta $5F00,x
    inx
    bne :-
    lda #LEFT
    sta to
    lda #$5C
    sta to+1
    ldx #ROWS
@attrs:
    ldy #WIDE-1
:   lda (from),y
    sta (to),y
    dey
    bpl :-
    lda from
    clc
    adc #WIDE
    sta from
    bcc :+
    inc from+1
:   lda to
    clc
    adc #32
    sta to
    bcc :+
    inc to+1
:   dex
    bne @attrs
    lda #1
    sta $5104
    jsr wait                        ; the NMI must not come between the writes to $2006 and to $2007
    lda #$20
    ldx #0
    sta $2006
    stx $2006
    txa
    ldy #8                          ; the two name tables
:   sta $2007
    inx
    bne :-
    dey
    bne :-
    jsr wait
    lda #$80+2*3                    ; the picture as it is (bulge 2) in the first one
    sta from+1
    lda #0
    sta from
    sta row
    sta third
    tay
@names:
    lda row
    asl
    asl
    asl
    asl
    asl
    ora #LEFT
    tax
    lda row
    lsr
    lsr
    lsr
    ora #$20
    sta $2006
    stx $2006
    ldx #WIDE
:   lda (from),y
    sta $2007
    iny
    dex
    bne :-
    inc row
    lda row
    ldx third
    cmp chunk_row+1,x
    bne @names
    ldy #0
    inc from+1
    inc third
    cmp #ROWS
    bne @names
    jsr first_row
    jsr load
    lda #4
    sta hide
    lda #$4C                        ; code = jmp job
    sta code
    lda #<job
    sta code+1
    lda #>job
    sta code+2
    lda #<irq
    sta irqv
    lda #>irq
    sta irqv+1
    lda #$82                        ; the empty name table until the first line
    sta ctrl
    lda #1
    sta vnext
    sta vjob
    ldx #15
:   lda colours,x
    sta pal,x
    dex
    bpl :-
    inc pal_go
    jsr wait
    lda #$0A
    sta $2001
@fall:
    jsr show
    lda now
    cmp #FALL-1
    beq @stay
    lda #240                        ; time for a row in 22 lines
    sec
    sbc end
:   sbc #22
    bcc :+
    pha
    jsr make_row
    pla
    sec
    bcs :-
:   jsr next
    jmp @fall
@stay:                              ; until order 62 row 4
    lda mplay
    beq @shake
    lda morder
    cmp #$62
    bcc :+
    lda mrow
    cmp #4
    bcs @shake
:   jsr show
    jmp @stay
@shake:
    lda #<END
    sta left
    lda #>END
    sta left+1
@frame:
    jsr next
    jsr show
    lda left
    bne :+
    dec left+1
:   dec left
    lda left
    ora left+1
    bne @frame
    ldx #15
    lda #$0F
:   sta pal,x
    dex
    bpl :-
    inc pal_go
    jsr wait
    lda #0
    sta vnext
    sta vjob
    lda #$80
    sta ctrl
    lda #$44
    sta $5105
    jsr wait
    lda #0
    sta $5113
    lda #$0E
    sta $2001
    rts
