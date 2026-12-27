; Part 07, PANIC: the fake crash. The picture of the troll closes like the screen of a television that is turned off
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; The troll stays where part 06 put it, in the first name table. The second one is empty and is what the screen shows,
; except for the lines of the squashed picture: at the end of each line the video address goes to the line of the
; troll that comes next, some lines further on. After that, a line and a dot in the empty name table.
.export panic
.import wait, code, pal
.importzp vjob, pal_go, ctrl, gstep, irqv

FOREST_BANK = 96                    ; the same bank as part 08, see cfg/mmc5.cfg
BUF    = $0400                      ; names of the line, in the space of `code`
LINE_ROW = 15                       ; the line is the first of this row
FULL   = 224                        ; tiles made by tools/techno.py
MIRROR = 232
DOT    = 240
EMPTY  = 255
LINE_BANK = 44                      ; their bank

.segment "ZP07": zeropage
n:       .res 1
end:     .res 1
ys:      .res 2                     ; line of the troll, and what to add each time
add:     .res 2
edge:    .res 1
waiting: .res 1

.code
panic:
    lda #$80 | FOREST_BANK
    sta $5115
    jsr main
    lda #$80 | 125                  ; the usual data
    sta $5115
    rts

.segment "FOREST"
.include "build/panic.inc"

main:
    lda #$60                        ; code = rts
    sta code
    lda #$81
    sta ctrl
    lda #0
    sta n

@squash:
    lda n
    asl
    asl
    asl
    asl
    tax
    ldy #0
:   lda sq_pal,x
    sta pal,y
    inx
    iny
    cpy #16
    bne :-
    ldx n
    lda sq_lo,x
    sta add
    lda sq_hi,x
    sta add+1
    lda sq_top,x
    clc
    adc sq_high,x
    sta end
    dec end
    lda #1
    sta vjob
    sta pal_go
    jsr wait
    ldx n
    ldy n
    iny
    sty gstep                       ; the steps for the tests start here
    lda #0
    sta gstep+1
    lda sq_top,x
    tax
    dex
    jsr raster
    inc n
    lda n
    cmp #SQUASHES
    bne @squash

    ; the line, white
    lda #$4C                        ; code = jmp send
    sta code
    lda #<send
    sta code+1
    lda #>send
    sta code+2
    lda #$30
    sta pal+1
    lda #0
    sta n
@line:
    ldx n
    lda line_end,x
    sta edge
    jsr line
    jsr show
    inc n
    lda n
    cmp #LINES
    bne @line

    ldx #31
    lda #EMPTY
:   sta BUF,x
    dex
    bpl :-
    lda #DOT
    sta BUF+16
    lda #0
    sta n
@dot:
    ldx n
    lda dot_pal,x
    sta pal+1
    jsr show
    inc n
    lda n
    cmp #DOTS
    bne @dot
    lda #EMPTY
    sta BUF+16
    ldx #15
    lda #$0F
:   sta pal,x
    dex
    bpl :-
show:
    lda #1
    sta vjob
    sta pal_go
    jsr wait
    inc gstep
    rts

; Names of a line from point `edge` to point 255-edge. edge < 128
line:
    ldx #0
    ldy #31
@column:
    lda edge
    cmp #8
    bcs @empty
    adc #FULL
    sta BUF,x
    adc #MIRROR-FULL
    sta BUF,y
    lda #0
    beq @next
@empty:
    lda #EMPTY
    sta BUF,x
    sta BUF,y
    lda edge
    sbc #8                          ; C is on
@next:
    sta edge
    inx
    dey
    cpx #16
    bne @column
    rts

; In the NMI
send:
    lda #$24 + LINE_ROW / 8
    sta $2006
    lda #<(LINE_ROW * 32)
    sta $2006
    ldx #0
:   lda BUF,x
    sta $2007
    inx
    cpx #32
    bne :-
    lda #LINE_BANK
:   dex
    sta $5C00+LINE_ROW*32,x
    bne :-
    rts

; From line X+1 to line `end` the troll, one line in `add`/256. A line lasts 113 2/3 cycles: each pass waits for
; the MMC5 to say that a line starts, and the last write must fall between points 257 and 320 of that line,
; 86 to 106 cycles later. When a sample of the music is read during a BIT $5204, the CPU reads it twice and the answer is lost: so, as in
; part 14, the first line comes with an IRQ, and for the others the CPU asks 4 times and then goes on
irq:
    pha
    lda $5204
    lda #0
    sta $5204
    sta waiting
    pla
    rti
raster:
    lda #0
    sta ys
    sta ys+1
    dex                             ; the IRQ one line before
    stx $5203
    inx
    lda $5204                       ; forget the last line found
    lda #<irq
    sta irqv
    lda #>irq
    sta irqv+1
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
    lda #0                          ; first name table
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
    bcc @line                       ; then the empty name table again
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
    lda #4
    sta $2006
    sty $2005
    sty $2005
    sty $2006
    rts
