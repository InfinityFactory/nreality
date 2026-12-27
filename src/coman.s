; Part 13, COMAN: a low flight over a field of sines, in real time
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; 33 rays, one for each edge of a column of squares, 25 points each, from the nearest. The height of the ground is F1(u) + F2(v). Only the even
; rays read it: an odd one has the mean of its neighbours. A point is seen if it is above those before it. Going up, each square of a ray gets a
; state (tools/coman.py): two lights, or the crest of a hill, or the edge of the sky. The states on the left and on the right of a square choose
; its tile. A picture lasts 5 frames. The names go to the hidden name table in 3 of them, then an IRQ in the black sky copies the ExRAM.
; The same IRQ puts the picture at its height: at the start the ground comes up from below, at the end it goes down again.
.export coman
.import wait, code, pal
.importzp vjob, vnext, bank8, irqv, gstep, pal_go, ctrl, ctrl_now, scrollx, morder, mplay

.macpack longbranch

COMAN_BANK = 114                    ; where cfg/mmc5.cfg puts this code. The table of the tiles is in the next one
KEYS   = $80 | 115
BLACK  = 32                         ; line of the IRQ when the ground is at its place: the sky has 104 lines
ST     = $0400                      ; states, 16 bytes for each ray
EVENA  = $01A8                      ; heights of two even rays, written with PHA: the nearest point last. The NMI goes on below them
EVENB  = $0148
NAMES  = $6000                      ; of the next picture, 16 for each column
ATTRS  = $6200
SEND   = $6400                      ; code made at the start: 5 rows of names, three times
COPY   = SEND + 3*1040              ; and all the ExRAM

.segment "ZP13": zeropage
which:   .res 1                     ; where the last even ray is: 0 = EVENA
ul:      .res 1                     ; the ray
uh:      .res 1
vl:      .res 1
vh:      .res 1
du:      .res 2
dv:      .res 2
u8:      .res 3                     ; 8 steps of the ray, and what two rays add
ub:      .res 3
v8:      .res 3
vb:      .res 3
xw:      .res 2                     ; where the camera is
yw:      .res 2
sum:     .res 1
stack:   .res 1
top:     .res 1                     ; highest line seen
under:   .res 1                     ; first line of the square k
k:       .res 1
light:   .res 1                     ; of the last point seen
was:     .res 1                     ; light on the lower side of the square
crest:   .res 1                     ; state for a hill that ends in this square
column:  .res 1
to:      .res 2
p:       .res 2                     ; table: names and attributes
q:       .res 2
num:     .res 2
from:    .res 2
; of the NMI and of the IRQ
run:     .res 1
clock:   .res 2
rise:    .res 1                     ; lines to go
part:    .res 1
due:     .res 1                     ; clock for the next picture
stage:   .res 1
full:    .res 1                     ; not 0 = NAMES and ATTRS are waiting
swap:    .res 1                     ; not 0 = the IRQ has to copy ATTRS
hide:    .res 1                     ; name table to write, 0 or 4

.segment "TILES2E"
    .incbin "build/coman.chr"
.segment "COMKEY"
    .incbin "build/coman.key"

.code
coman:
    lda #$80 | COMAN_BANK
    sta $5115
    jsr main
    lda #$80 | 125                  ; the usual data
    sta $5115
    rts

.segment "COMAN"
.include "build/coman.inc"
.assert ROWS = 15, error

; ---------------- the NMI and the IRQ ----------------
job:
    lda run
    bne :+
    rts
:   lda #$16                        ; no background until the IRQ. The sprites, none in sight, keep it going
    sta $2001
    inc clock
    bne :+
    inc clock+1
:   lda clock+1
    cmp #>LEAVE
    bcc @up
    bne @down
    lda clock
    cmp #<LEAVE
    bcs @down
@up:                                ; 70/60 lines
    lda rise
    beq @line
    lda part
    clc
    adc #SPEED
    sta part
    bcc :+
    dec rise
    beq @line
:   dec rise
    jmp @line
@down:
    lda rise
    cmp #RISE
    bcs @line
    lda part
    clc
    adc #SPEED
    sta part
    lda rise
    adc #1
    sta rise
@line:
    lda rise
    clc
    adc #BLACK
    sta $5203
    lda stage
    bne @more
    lda full
    beq @end
    lda clock
    sec
    sbc due
    bmi @end
    lda #1
    sta stage
    jmp SEND
@more:
    cmp #2
    beq @third
    inc stage
    jmp SEND + 1040
@third:
    lda #0
    sta stage
    inc swap
    lda due
    clc
    adc #HOLD
    sta due
    lda hide
    lsr
    lsr
    ora #$80
    sta ctrl
    inc gstep
    bne :+
    inc gstep+1
:   jmp SEND + 2080
@end:
    rts

irq:
    pha
    bit $5204
    bit $2002
    lda ctrl_now                    ; line 32 of the picture is here
    and #1
    asl
    asl
    sta $2006
    lda #$80
    sta $2006
    lda #$0E
    sta $2001
    lda swap
    beq @end
    jsr COPY
    lda #0
    sta swap
    sta full
    lda hide
    eor #4
    sta hide
@end:
    pla
    rti

; ---------------- a ray ----------------
; Heights of the next points of an even one
.macro STEPS_OF count
    .repeat count
        clc
        lda ul
        adc du
        sta ul
        lda uh
        adc du+1
        sta uh
        tax
        clc
        lda vl
        adc dv
        sta vl
        lda vh
        adc dv+1
        sta vh
        tay
        lda F1,x
        clc
        adc F2,y
        pha
    .endrepeat
.endmacro

; first point = place + 4 steps of 8; minus half a step, which the loop adds
.macro START_OF lo, hi, place, step, d
    lda step+1
    sta d
    lda step+2
    sta d+1
    asl d
    rol a
    asl d
    rol a
    tay
    lda d
    clc
    adc place                       ; low byte of the place, then the high one
    sta lo
    tya
    adc place+1
    sta hi
    lda step+2                      ; half
    cmp #$80
    ror a
    sta d+1
    lda step+1
    ror a
    sta d
    lda lo
    sec
    sbc d
    sta lo
    lda hi
    sbc d+1
    sta hi
.endmacro

sample:
    START_OF ul, uh, xw, u8, du
    START_OF vl, vh, yw, v8, dv
    tsx
    stx stack
    ldx #<EVENB + DEPTHS - 1
    lda which
    eor #1
    sta which
    bne :+
    ldx #<EVENA + DEPTHS - 1
:   txs
    lda #NEAR / 3
    sta sum
@near:
    STEPS_OF 3
    dec sum
    jne @near
    lda u8+1
    sta du
    lda u8+2
    sta du+1
    lda v8+1
    sta dv
    lda v8+2
    sta dv+1
    lda #(DEPTHS - NEAR) / 4
    sta sum
@far:
    STEPS_OF 4
    dec sum
    jne @far
    ldx stack
    txs
    lda u8                          ; for the ray after the next
    clc
    adc ub
    sta u8
    lda u8+1
    adc ub+1
    sta u8+1
    lda u8+2
    adc ub+2
    sta u8+2
    lda v8
    clc
    adc vb
    sta v8
    lda v8+1
    adc vb+1
    sta v8+1
    lda v8+2
    adc vb+2
    sta v8+2
    rts

; A = height -> A = line on the screen, Y = height; carry clear if it is seen. The tables begin with the farthest point
.macro LINE_OF
    sta $5205
    ldy SCALE,x
    sty $5206
    tay
    lda BASE,x
    sbc $5206
    cmp top
.endmacro

.macro MARCH height, dirty          ; dirty: height changes the carry
    .local first, hidden, again, square, next, near, rest, none, crested, lit, seen
    ldx #DEPTHS-1
first:                              ; until a point is on the screen
    height
    sec
    LINE_OF
    bcc near
    dex
    bpl first
near:
    sta top
    tya
    clc
    adc LIGHT,x
    sta light
    tay
    lda LOW,y
    sta was
    jmp square
hidden:
    dex
    jmi rest
    height
    .if dirty
        sec
    .endif
    LINE_OF
    bcs hidden
    pha                             ; a hill behind a crest
    tya
    clc
    adc LIGHT,x
    tay
    lda top
    and #7
    beq none
    lsr
    asl
    asl
    asl
    asl
    ora IN_HIGH,y
    ldy light
    ora IN_LOW,y
    tay
    lda INNER,y
    sta crest
none:
    pla
    sta top
    height
    clc
    adc LIGHT,x
    sta light
    jmp square
crested:
    ldy #0
    sty crest
    beq lit
again:
    sta top
    tya
    adc LIGHT,x                     ; the carry is clear
    sta light
square:                             ; squares that this point closes
    lda under
    cmp top
    bcc seen
next:
    lda crest
    bne crested
    ldy light
    lda HIGH,y
    ora was
    tay
    lda SMOOTH,y
lit:
    ldy k
    sta (to),y
    dey
    sty k
    ldy light
    lda LOW,y
    sta was
    sec
    lda under
    sbc #8
    sta under
    cmp top
    bcs next
seen:                               ; the point before was seen
    dex
    bmi rest
    height
    sec
    LINE_OF
    bcc again
    jmp hidden
rest:
.endmacro

.macro EVEN0
    lda EVENA,x
.endmacro
.macro EVEN1
    lda EVENB,x
.endmacro
.macro ODD
    lda EVENA,x
    clc
    adc EVENB,x
    ror
.endmacro

.macro BEGIN_RAY
    lda #120
    sta top
    lda #112
    sta under
    lda #ROWS-1
    sta k
    lda #0
    sta crest
.endmacro

; The sky over the last point, and the next ray
end_ray:
    lda top
    sec
    sbc under
    ldy k
    cmp #8
    bcs @sky
    asl
    asl
    asl
    ldy light
    ora SKY_LIGHT,y
    tay
    lda SKIES,y
    ldy k
    sta (to),y
    dey
    bmi @next
@sky:
    lda #SKY
:   sta (to),y
    dey
    bpl :-
@next:
    lda to
    clc
    adc #16
    sta to
    bcc :+
    inc to+1
:   rts

even:
    BEGIN_RAY
    lda which
    beq :+
    jmp even1
:   MARCH EVEN0, 0
    jmp end_ray
even1:
    MARCH EVEN1, 0
    jmp end_ray
odd:
    BEGIN_RAY
    MARCH ODD, 1
    jmp end_ray

; ---------------- a picture ----------------
.macro WORD_OF table_lo, table_hi, var          ; X = angle
    lda table_lo,x
    sta var
    lda table_hi,x
    sta var+1
.endmacro
picture:                            ; states of the picture num
    lda #<angles
    sta from
    lda num+1
    clc
    adc #>angles
    sta from+1
    ldy num
    lda (from),y
    tax
    .repeat 4, i
        lda #<(.ident(.sprintf("way%d", i)))
        sta from
        lda num+1
        clc
        adc #>(.ident(.sprintf("way%d", i)))
        sta from+1
        lda (from),y
        sta xw+i
    .endrepeat
    lda #0
    sta u8
    sta v8
    WORD_OF ua_lo, ua_hi, u8+1
    WORD_OF ub_lo, ub_hi, ub
    WORD_OF va_lo, va_hi, v8+1
    WORD_OF vb_lo, vb_hi, vb
    ldy #0
    lda ub+1
    bpl :+
    dey
:   sty ub+2
    ldy #0
    lda vb+1
    bpl :+
    dey
:   sty vb+2
    lda #1
    sta which
    lda #<ST
    sta to
    lda #>ST
    sta to+1
    jsr sample
    jsr even
    lda #16
    sta column
:   jsr sample
    jsr odd
    jsr even
    dec column
    bne :-
    inc num
    bne :+
    inc num+1
:   rts

.macro SQUARE at                    ; X = 16 * column + row
    ldy ST+at,x
    lda PAGE,y
    sta p+1
    sta q+1
    lda HALF,y
    ora ST+16+at,x
    tay
    lda (p),y
    sta NAMES+at,x
    lda (q),y
    sta ATTRS+at,x
.endmacro
.macro HALF_SCREEN at
    .local next
    ldx #0
next:
    SQUARE at
    SQUARE at+1
    SQUARE at+2
    txa
    clc
    adc #3
    tax
    and #15
    cmp #15
    jne next
    inx
    jne next
.endmacro
paint:                              ; names and attributes, when the last ones are gone
    lda full
    bne paint
    HALF_SCREEN 0
    HALF_SCREEN $100
    inc full
    rts

; ---------------- the start ----------------
put:                                ; a byte of code
    ldy #0
    sta (to),y
    inc to
    bne :+
    inc to+1
:   rts
; lda from, sta $YYXX, then from + 16
.macro PUT v
    lda v
    jsr put
.endmacro
load:
    PUT #$AD
    PUT from
    PUT from+1
    PUT #$8D
    lda from
    clc
    adc #16
    sta from
    bcc :+
    inc from+1
:   rts
make_code:
    lda #0
    sta k                           ; row
@row:
    lda k
    ldx #>SEND
    ldy #<SEND
    cmp #0
    beq @place
    ldx #>(SEND + 1040)
    ldy #<(SEND + 1040)
    cmp #5
    beq @place
    ldx #>(SEND + 2080)
    ldy #<(SEND + 2080)
    cmp #10
    bne @names
@place:
    stx to+1
    sty to
@names:
    lda k                           ; address of the row: 32 * (TOP + k)
    clc
    adc #TOP
    sta sum
    PUT #$A9
    lda sum
    lsr
    lsr
    lsr
    ora #$20
    jsr put
    PUT #$05
    PUT #hide
    jsr @address
    PUT #$A9
    lda sum
    asl
    asl
    asl
    asl
    asl
    jsr put
    jsr @address
    lda k
    sta from
    lda #>NAMES
    sta from+1
    lda #32
    sta column
:   jsr load
    PUT #$07
    PUT #$20
    dec column
    bne :-
    PUT #$60                        ; rts, or the next row over it
    lda to
    bne :+
    dec to+1
:   dec to
    inc k
    lda k
    cmp #ROWS
    jne @row
    lda #<COPY
    sta to
    lda #>COPY
    sta to+1
    lda #0
    sta k
@attrs:
    lda k
    sta from
    lda #>ATTRS
    sta from+1
    lda k
    clc
    adc #TOP
    sta sum
    ldx #0
:   stx column
    jsr load
    lda sum
    asl
    asl
    asl
    asl
    asl
    ora column
    jsr put
    lda sum
    lsr
    lsr
    lsr
    ora #$5C
    jsr put
    ldx column
    inx
    cpx #32
    bne :-
    inc k
    lda k
    cmp #ROWS
    bne @attrs
    lda #$60
    jmp put
@address:
    PUT #$8D
    PUT #$06
    lda #$20
    jmp put

main:
    lda #0                          ; the screen is black
    sta $2001
    ldx #<(hide - which)
:   sta which,x
    dex
    bpl :-
    sta gstep
    sta gstep+1
    sta scrollx
    sta $5113
    lda #2                          ; page of 256K of the tiles
    sta $5130
    sta $5104
    lda #KEYS
    sta bank8
    sta $5114
    lda #64
    sta q
    lda #63                         ; the last bank, empty
    ldx #0
:   sta $5C00,x
    sta $5D00,x
    sta $5E00,x
    sta $5F00,x
    inx
    bne :-
    lda #1
    sta $5104
    jsr make_code
    lda #$FF                        ; the sprites under the screen
    ldx #0
:   sta ST,x
    inx
    bne :-
    jsr wait
    stx $2003
    lda #>ST
    sta $4014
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
    lda #4
    sta hide
    lda #RISE
    sta rise
    lda #FIRST-2
    sta due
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
    lda #$80
    sta ctrl
    lda #1
    sta vnext
    sta vjob
    jsr wait
    lda #$0E
    sta $2001
    jsr picture
    jsr paint
    lda mplay                       ; order 5D
    beq :++
:   lda morder
    cmp #$5D
    bcc :-
:   ldx #15
:   lda colours,x
    sta pal,x
    dex
    bpl :-
    inc pal_go
    jsr wait
    inc run
    jsr wait
    bit $5204
    lda #$80
    sta $5204
    cli
@next:
    jsr picture
    jsr paint
    lda num
    cmp #<COUNT
    lda num+1
    sbc #>COUNT
    bcc @next
:   lda clock
    cmp #<END
    lda clock+1
    sbc #>END
    bcc :-
    lda #$0F                        ; the ground is under the screen
    ldx #15
:   sta pal,x
    dex
    bpl :-
    inc pal_go
    lda #0
    sta run
    sta vnext
    jsr wait
    sei
    lda #0
    sta $5204
    sta vjob
    lda #$0E
    sta $2001
    lda #$80
    sta ctrl
    sta ctrl_now
    rts
