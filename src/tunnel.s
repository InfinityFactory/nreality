; Part 05, TUNNELI: the tunnel of dots, drawn in real time, 12 pictures per second
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; The screen is a map of 128x84 points, a bit each: 8 in the name of a square, 4 in its ExRAM byte
; (tools/tunnel.py has the tiles). Row r of the picture is the page $60+r of the PRG-RAM: names
; from $20, ExRAM bytes from $A0. Around them there is room for the points out of the screen.
; While the CPU draws a picture, the one before goes to the hidden name table by columns, in 5
; vblanks; in the last frame an IRQ copies the ExRAM bytes behind the beam.
.export tunnel
.import wait, code, pal
.importzp frames, vjob, vnext, bank8, irqv, gstep, pal_go, ctrl, scrollx, morder

TUNNEL_BANK = 84                    ; where cfg/mmc5.cfg puts this code
PAGES = $60
BASE  = $10                         ; ExRAM byte of an empty square: bank 16
IRQ_LINE = 154                      ; the last row is copied just after it has been drawn
COLUMNS = 7                         ; in a vblank, at most
CENTRE_X = 64
CENTRE_Y = 42+40                    ; + 40 = first entry of rowp, rowq, mod3

.segment "ZP05": zeropage
px:      .res 2                     ; path of the tunnel, at the ring 0
py:      .res 2
ref_x:   .res 1                     ; where the eye is
ref_y:   .res 1
dx:      .res 2                     ; the ring
dy:      .res 2
pp:      .res 2                     ; points: rows below the centre, names and ExRAM bytes
pa:      .res 2
qp:      .res 2                     ; rows above
qa:      .res 2
rp0:     .res 2                     ; page of each row, from the centre down, and one row more
rp1:     .res 2
rq0:     .res 2                     ; up
rq1:     .res 2
k:       .res 1
ring:    .res 1
shift:   .res 1
t:       .res 2
buf:     .res 1                     ; buffer for the CPU, bank of PRG-RAM
upbuf:   .res 1                     ; the one going to the screen
ready:   .res 1                     ; buf is complete
phase:   .res 1                     ; vblanks to go, 0 = no picture to upload
column:  .res 1
left:    .res 1
table:   .res 1
picture: .res 1
when:    .res 2                     ; original frame
discs:   .res 1                     ; bands of light
row:     .res 1
xl:      .res 1
xr:      .res 1
now:     .res 1
shades:  .res 10                    ; around each disc, then in the last one
disc_x:  .res 9
disc_y:  .res 9
disc_z:  .res 9
fa:      .res 2
fb:      .res 2

.segment "TUNDATA"
    .incbin "build/tunnel.bin"

.segment "TUNNEL"
.include "build/tunnel.inc"

; A dot and its mirror, Y = column. sub: 0, 1 = rows of the name, 2 = ExRAM
.macro DOT side, sp, sq, s
    .local xc, xm
    .if .xmatch(side, l)            ; column of centre - dx, mask
        ldy col_l+3-s,x
    .else
        ldy col_r+s,x
    .endif
    .if sp <> 9
        .if sp = 2
            lda (pa),y
        .else
            lda (pp),y
        .endif
        MASK side, sp, s
        .if sp = 2
            sta (pa),y
        .else
            sta (pp),y
        .endif
    .endif
    .if sq <> 9
        .if sq = 2
            lda (qa),y
        .else
            lda (qp),y
        .endif
        MASK side, sq, s
        .if sq = 2
            sta (qa),y
        .else
            sta (qp),y
        .endif
    .endif
.endmacro

.macro MASK side, sub, s
    .if .xmatch(side, l)
        .if sub = 1
            ora high_l+4-s,x
        .else
            ora low_l+4-s,x
        .endif
    .else
        .if sub = 1
            ora high_r+s,x
        .else
            ora low_r+s,x
        .endif
    .endif
.endmacro

; The entries of a ring with dy % 3 = g, for a centre with x % 4 = s and y % 3 = c
.macro GROUP s, c, g
    .local next, both, onlyp, nop, end, sp, sq
    sp = (c + g) .mod 3
    sq = (c + 3 - g) .mod 3
    jmp next
both:
    .if sq = 2
        sta qa+1
    .else
        sta qp+1
    .endif
    DOT l, sp, sq, s
    DOT r, sp, sq, s
    inc k
next:
    ldy k
    lda (dx),y
    tax
    lda (dy),y
    bmi end
    tay
    .if c + g >= 3
        lda (rp1),y
    .else
        lda (rp0),y
    .endif
    beq nop
    .if sp = 2
        sta pa+1
    .else
        sta pp+1
    .endif
    .if c < g
        lda (rq1),y
    .else
        lda (rq0),y
    .endif
    bne both
onlyp:
    DOT l, sp, 9, s
    DOT r, sp, 9, s
    inc k
    bne next
nop:
    .if c < g
        lda (rq1),y
    .else
        lda (rq0),y
    .endif
    beq :+
    .if sq = 2
        sta qa+1
    .else
        sta qp+1
    .endif
    DOT l, 9, sq, s
    DOT r, 9, sq, s
:   inc k
    bne next
end:
    inc k
.endmacro

.repeat 4, s
    .repeat 3, c
        .ident(.concat("ring", .string(s), .string(c))):
        GROUP s, c, 0
        GROUP s, c, 1
        GROUP s, c, 2
        jmp ring_done
    .endrepeat
.endrepeat

routines_lo: .byte <ring00, <ring01, <ring02, 0, <ring10, <ring11, <ring12, 0, <ring20, <ring21, <ring22, 0, <ring30, <ring31, <ring32
routines_hi: .byte >ring00, >ring01, >ring02, 0, >ring10, >ring11, >ring12, 0, >ring20, >ring21, >ring22, 0, >ring30, >ring31, >ring32

; Called by the NMI in every frame: some columns of names
upload:
    lda phase
    bne @go
    lda ready
    bne :+
    rts
:
    lda buf                         ; a new picture
    sta upbuf
    lda #0
    sta ready
    sta column
    lda #5
    sta phase
@go:
    ldx phase
    lda columns-1,x
    sta left
    lda upbuf
    sta $5113
    lda ctrl
    ora #4                          ; down the columns
    sta $2000
    and #1
    eor #1
    asl
    asl
    ora #$20                        ; the hidden name table, from row 1
    sta table
    ldx column
@column:
    lda table
    sta $2006
    txa
    ora #$20
    sta $2006
    .repeat 28, r
        lda PAGES*256+r*256+$20,x
        sta $2007
    .endrepeat
    inx
    dec left
    beq :+
    jmp @column
:   stx column
    lda buf
    sta $5113
    dec phase
    beq @flip
    lda phase
    cmp #1
    bne @end
    bit $5204                       ; the next frame copies the ExRAM bytes
    lda #IRQ_LINE
    sta $5203
    lda #$80
    sta $5204
@end:
    rts
@flip:
    lda ctrl
    eor #1
    sta ctrl
    inc gstep
    bne :+
    inc gstep+1
:   rts
columns: .byte 6, 6, 6, 7, 7

; Scanline IRQ: 4 rows at a time, then 3, then the last one: each after the beam has drawn it
copy:
    pha
    txa
    pha
    lda #0
    sta $5204
    lda upbuf
    sta $5113
    .repeat 8, g
        ldx #31
:
        .repeat 4, r
            .if (g < 6) .or (g = 6 .and r < 3) .or (r = 0)
                n .set g * 4 + r
                .if g = 7
                    n .set 27
                .endif
                lda PAGES*256+n*256+$A0,x
                sta $5C20+n*32,x
            .endif
        .endrepeat
        dex
        bpl :-
    .endrepeat
    lda buf
    sta $5113
    bit $5204
    pla
    tax
    pla
    rti

.code
tunnel:
    lda #$80 | TUNNEL_BANK
    sta $5115
    jsr main
    lda #$80 | 125                  ; the usual data
    sta $5115
    rts

.segment "TUNNEL"
main:
    lda #0
    sta phase
    sta ready
    sta picture
    sta scrollx
    sta pp
    sta buf
    lda #$80 | TUNNEL_BANK+1
    sta bank8
    lda #<copy
    sta irqv
    lda #>copy
    sta irqv+1
    lda #$4C                        ; code = jmp upload
    sta code
    lda #<upload
    sta code+1
    lda #>upload
    sta code+2
    lda #>rowtab
    sta rp0+1
    sta rp1+1
    sta rq0+1
    sta rq1+1
:   lda morder                      ; order 0F of the second song
    cmp #$0F
    bcc :-
    lda #0
    sta gstep
    sta gstep+1
    ldx #15                         ; all is black: the colours can change now
:   lda tunnel_pal,x
    sta pal,x
    dex
    bpl :-
    inc pal_go
    jsr wait
    lda #1
    sta vnext
    sta vjob
    cli
@picture:
    lda buf                         ; the other buffer: free since the upload of this one began
    eor #1
    sta buf
    sta $5113
    ldx picture
    lda when_lo,x
    sta when
    lda when_hi,x
    sta when+1
    jsr light
    jsr draw
    lda #1
    sta ready
:   lda ready
    bne :-
    inc picture
    lda picture
    cmp #PICTURES
    bne @picture
:   lda phase                       ; the last one, black
    bne :-
    sei
    sta vnext
    jsr wait
    lda #0
    sta vjob
    sta $5204
    rts

; Clears the names; fills the ExRAM bytes with the palettes, darker inside some rings
light:
    ldx #31
    lda #0
:   .repeat 28, r
        sta PAGES*256+r*256+$20,x
    .endrepeat
    dex
    bpl :-
    ; path + 128 + when - 101 + ring
    lda when
    clc
    adc #<(PATH_X+ZEROS-101)
    sta px
    sta py
    lda when+1
    adc #>(PATH_X+ZEROS-101)
    sta px+1
    clc
    adc #>(PATH_Y-PATH_X)
    sta py+1
    ldy #5
    lda (px),y
    sta ref_x
    lda (py),y
    sta ref_y
    ; the light changes at the rings z with (when - 99 + z) % 8 = 0
    ldx #0
    lda when
    clc
    adc #<(NEAR-99)
    jsr shade_of                    ; around the first disc
    lda when
    clc
    adc #<(NEAR-99)
    eor #7
    and #7
    clc
    adc #NEAR+1
    sta t                           ; the first ring after NEAR with a new light
@disc:
    ldy t
    lda (px),y
    sec
    sbc ref_x
    clc
    adc #CENTRE_X+2
    lsr
    lsr
    sta disc_x,x
    lda (py),y
    sec
    sbc ref_y
    clc
    adc #CENTRE_Y+1
    tay
    lda rowp,y
    sec
    sbc #64
    sta disc_y,x
    lda t
    sec
    sbc #NEAR
    sta disc_z,x
    inx
    lda when
    clc
    adc t
    sec
    sbc #99
    jsr shade_of
    lda t
    clc
    adc #8
    sta t
    cmp #FAR+1
    bcc @disc
    stx discs

    lda #$A0
    sta fa
    sta fb
    ldx #0
@row:                               ; two rows at a time
    stx row
    txa
    ora #PAGES
    sta fa+1
    ora #1
    sta fb+1
    lda #0
    sta xl
    lda #31
    sta xr
    ldx #0
    lda shades
    sta now
@ring:
    lda row                         ; distance from the centre
    sec
    sbc disc_y,x
    bpl :+
    eor #$FF
:   ldy disc_z,x
    cmp wide_n,y
    bcs @next
    sta t
    lda wide_lo,y
    adc t                           ; no carry here
    sta dx
    lda wide_hi,y
    sta dx+1
    ldy #0
    lda disc_x,x                    ; its edges are never out of the screen on the other side
    clc
    adc (dx),y
    sta t+1
    lda disc_x,x
    sec
    sbc (dx),y
    bmi @right
    cmp xl
    bcc @right
    beq @right
    cmp xr
    bcc :+
    beq :+
    lda xr
    adc #0                          ; + 1
:   sta t
    ldy xl
    cpy t
    beq @right
    lda now
:   sta (fa),y
    sta (fb),y
    iny
    cpy t
    bne :-
    sty xl
@right:
    lda t+1
    cmp xl
    bcs :+
    lda xl
    sbc #0                          ; - 1
:   cmp xr
    beq @inside
    bpl @inside                     ; $FF = -1 is before xr
    sta t
    lda now
    ldy xr
:   sta (fa),y
    sta (fb),y
    dey
    cpy t
    bne :-
    sty xr
@inside:
    lda shades+1,x
    sta now
@next:
    inx
    cpx discs
    bne @ring
    ldy xl                          ; in the last disc
    cpy xr
    beq :+
    bcs @full
:   lda now
:   sta (fa),y
    sta (fb),y
    iny
    cpy xr
    bcc :-
    beq :-
@full:
    ldx row
    inx
    inx
    cpx #28
    beq :+
    jmp @row
:   rts

; A = age of a ring, t = ring or, the first time, anything: light -> shades,x
shade_of:
    and #8
    beq :+
    lda #80
:   cpx #0
    beq :+
    clc
    adc t
    bcc :++
:   clc
    adc #NEAR
:   clc
    adc #3                          ; as the middle of its 8 rings
    tay
    lda shade_a,y
    asl
    asl
    asl
    asl
    asl
    asl
    ora #BASE
    sta shades,x
    rts

draw:
    lda #RINGS
    sta ring
ring_done:
    dec ring
    bpl :+
    rts
:   ldx ring
    ; its age, when - 99 + z, must be from 1 to 958
    lda ring_z,x
    tay
    clc
    adc when
    sta t
    lda when+1
    adc #0
    sta t+1
    lda t
    cmp #<100
    lda t+1
    sbc #>100
    bcc ring_done
    lda t
    cmp #<(958+99+1)
    lda t+1
    sbc #>(958+99+1)
    bcs ring_done
    lda (px),y
    sec
    sbc ref_x
    clc
    adc #CENTRE_X
    sta t
    and #3
    asl
    asl
    sta shift
    lda t
    lsr
    lsr
    clc
    adc #7                          ; $20 - the first of col_l
    sta pp
    sta qp
    ora #$80
    sta pa
    sta qa
    lda (py),y
    sec
    sbc ref_y
    clc
    adc #CENTRE_Y
    tay
    lda rowp,y
    sta rp0
    clc
    adc #1
    sta rp1
    lda rowq,y
    sta rq0
    adc #1
    sta rq1
    lda dx_lo,x
    sta dx
    lda dx_hi,x
    sta dx+1
    lda dy_lo,x
    sta dy
    lda dy_hi,x
    sta dy+1
    lda mod3,y
    ora shift
    tax
    lda routines_lo,x
    sta t
    lda routines_hi,x
    sta t+1
    lda #0
    sta k
    jmp (t)
