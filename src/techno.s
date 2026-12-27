; Part 06, TECHNO: circles, curtains, bars and the troll
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; The crossing circles and the bars are drawn by the CPU, 30 pictures per second. A picture is a
; map of names: a square is 4x2 points of a bit for the circles, 2x2 points with 4 shades for the
; bars. There is no NMI then: an IRQ under the picture turns the video off, sends half of the names to
; the hidden name table and turns the video on again before the next frame. For that the picture is
; YS lines from the top minus 8, and not in the middle. While a half goes on the screen, the CPU draws the next.
.export techno
.import wait, code, pal, music_tick
.importzp frames, vjob, vnext, bank8, irqv, gstep, pal_go, ctrl, scrollx, morder, mrow, mplay

TECHNO_BANK = 86                    ; where cfg/mmc5.cfg puts this code
PAT_A  = $80 | 87                   ; a bank for each shift of 0-3 points
PAT_B  = $80 | 91
SENDER = $80 | 93                   ; code for the IRQ
DATA   = $80 | 94
WAYS   = $80 | 95                   ; code of the bars
YS     = 7                          ; vertical scroll of the pictures sent by the IRQ
IRQ_LINE = 232 - YS                 ; the first line after them
BUF    = $0400                      ; the names, in the space of `code`
ROWS   = $0100                      ; under the stack: 14 rows of the crossing circles, 8 bytes each
LAYERS = $6000                      ; the last 7 pictures of the bars, 28 rows of 32, one every $400
STRIP  = $7C00                      ; a section of the bars: 4 pages, with two squares in each byte
COLS   = $6380                      ; pointers of the columns, for the second half

.segment "ZP06": zeropage
bank_a:  .res 1                     ; bank at $A000
made:    .res 1                     ; halves of a picture: drawn
sent:    .res 1                     ; and sent
go:      .res 1                     ; 0 = the IRQ sends nothing
mode:    .res 1                     ; colours by the IRQ. 1 = as pnext says, 2 = bars, with the beats
mode_n:  .res 1                     ; from the next picture
pnext:   .res 1
slide:   .res 1                     ; columns of black at the left
slide_n: .res 1
shown:   .res 1                     ; those that the first row has
gpend:   .res 1                     ; the next frame is a new step for the tests
hidden:  .res 1                     ; address of the hidden name table
lastrow: .res 1
beat:    .res 1
irqx:    .res 1

n:       .res 2                     ; picture
t:       .res 2
p1:      .res 2                     ; pointers
p2:      .res 2
p3:      .res 2
p4:      .res 2
i:       .res 1
half:    .res 1
; circles
phase:   .res 2
a_ang:   .res 2
b_ang:   .res 2
w_ang:   .res 2
power:   .res 2
a_bank:  .res 1
a_ptr:   .res 2
bx:      .res 1
m:       .res 1
wi:      .res 1
mags:    .res 16
; bars
pos:     .res 3
step:    .res 3
acc:     .res 2
thick:   .res 2
ea:      .res 2
eb:      .res 2
stop:    .res 1
endi:    .res 1
endc:    .res 2
ca:      .res 2                     ; codes of a square, of the next, of both
cb:      .res 2
cf:      .res 2
last:    .res 1                     ; last column
layer:   .res 1
across:  .res 1
lump:    .res 2
start:   .res 1
place:   .res 1

.segment "TILES3"
    .incbin "build/techno.chr"
.segment "TECPAT"
    .incbin "build/techno.pat", 0, $C000
.segment "TECPAT2"                  ; and some code after it
    .incbin "build/techno.pat", $C000
.segment "TECDATA"
    .incbin "build/techno.dat"

.code
techno:
    lda #$80 | TECHNO_BANK
    sta bank_a
    sta $5115
    jsr main
    lda #$80 | 125                  ; the usual data
    sta $5115
    rts

irq:
    pha
    txa
    pha
    tya
    pha
    lda #$80 | TECHNO_BANK
    sta $5115
    lda #SENDER
    sta $5114
    jsr send
    jsr music_tick
    lda bank8
    sta $5114
    lda bank_a
    sta $5115
    inc frames
    pla
    tay
    pla
    tax
    pla
    rti

; The moving rings go to the PRG-RAM, all of it
copy_rings:
    ldx #3
@bank:
    stx $5113
    txa
    clc
    adc #PAT_A
    sta $5115
    lda #0
    sta p1
    sta p2
    lda #$A0
    sta p1+1
    lda #$60
    sta p2+1
    ldy #0
:   lda (p1),y
    sta (p2),y
    iny
    lda (p1),y
    sta (p2),y
    iny
    bne :-
    inc p1+1
    inc p2+1
    bpl :-
    dex
    bpl @bank
    lda bank_a
    sta $5115
    rts

; 14 rows of the crossing circles, from the table in ROWS
draw_rows:
    lda a_bank
    sta $5113
    ldx #0
@row:
    lda ROWS+0,x
    sta p1
    lda ROWS+1,x
    sta p1+1
    lda ROWS+2,x
    sta p2
    lda ROWS+3,x
    sta p2+1
    lda ROWS+4,x
    sta p3
    lda ROWS+5,x
    sta p3+1
    lda ROWS+6,x
    sta bank8
    sta $5114
    lda ROWS+7,x
    sta bank_a
    sta $5115
    ldy #31
:   .repeat 4
        lda (p1),y
        eor (p2),y
        eor (p3),y
        sta (p4),y
        dey
    .endrepeat
    bpl :-
    lda p4
    clc
    adc #32
    sta p4
    bcc :+
    inc p4+1
:   txa
    clc
    adc #8
    tax
    cpx #14*8
    bne @row
    lda #$80 | TECHNO_BANK
    sta bank_a
    sta $5115
    rts

.segment "TECHNO"
.include "build/techno.inc"

; ---------------- the IRQ under the picture ----------------
.macro SEND from, count              ; from + count is the end of a page, or X goes on up to count
    .local loop
loop:
    .repeat 64, k
        lda BUF+(from & $FF00)+k,x
        sta $2007
    .endrepeat
    txa
    clc
    adc #64
    tax
    .if (from + count) .mod 256 = 0
        beq :+
    .else
        cpx #<(from + count)
        beq :+
    .endif
    jmp loop
:
.endmacro
.macro COLOURS
    lda #$3F
    sta $2006
    lda #0
    sta $2006
    .repeat 4, k
        lda pal+k
        sta $2007
    .endrepeat
.endmacro

; From the NMI to the IRQ. A = bank of tiles for the squares. The screen is of a single colour
irq_on:
    pha
    lda pal                         ; also in the palettes that the ExRAM hides
    ldx #15
:   sta pal,x
    dex
    bpl :-
    inc pal_go
    lda #0
    sta vnext
    jsr wait
    lda #0
    sta vjob
    sta ctrl
    sta go
    sta mode
    sta mode_n
    sta made
    sta sent
    sta gpend
    sta $2000                       ; no NMI
    sta slide
    sta slide_n
    sta shown
    lda #$24
    sta hidden
    lda #<irq
    sta irqv
    lda #>irq
    sta irqv+1
    lda #IRQ_LINE
    sta $5203
    bit $5204
    lda #$80
    sta $5204
    cli
    pla
; A = bank of tiles for the rows 1-28
tiles:
    ldx #2
    stx $5104
    ldx #0
:   sta $5C00,x
    sta $5D00,x
    sta $5E00,x
    sta $5EA0,x
    inx
    bne :-
    lda #63                         ; an empty one
    ldx #31
:   sta $5C00,x
    sta $5FA0,x
    dex
    bpl :-
    lda #1
    sta $5104
    rts

irq_off:
    jsr wait
    sei
    lda #0
    sta $5204
    bit $2002                       ; the vblank may be still on: no NMI for it
    lda #$80
    sta ctrl
    sta $2000
    lda #$0F                        ; all black: with the video off the screen has the last colour written
    ldx #15
:   sta pal,x
    dex
    bpl :-
    inc pal_go
    jmp wait

; Until order X, row Y of the song. At once if there is no music
until:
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

; Four pictures of names already in BUF: all of it at once, in two frames
both:
    inc made
    inc made
    lda #1
    sta go
    rts

; ---------------- the circles alone ----------------
step_vblank:                        ; in the NMI
    inc gstep
    bne :+
    inc gstep+1
:   rts

circles:
    jsr wait
    lda #0
    sta $2001
    lda frames
    sta start
    lda #$0F
    ldx #15
:   sta pal,x
    dex
    bpl :-
    inc pal_go
    jsr wait
    lda #3                          ; last page of tiles
    sta $5130
    ldx #$20                        ; names 0-127 in the first name table, 128-255 in the other
    ldy #0
    jsr names128
    jsr wait
    ldx #$24
    ldy #$80
    jsr names128
    lda #2                          ; ExRAM: a bank for 4 rows
    sta $5104
    lda #0
    sta p1
    lda #$5C
    sta p1+1
    ldx #0
    lda #63
    sta t
    ldy #0
@row:
    lda t
:   sta (p1),y
    iny
    tya
    and #31
    php
    lda t
    plp
    bne :-
    tya
    bne :+
    inc p1+1
:   inx
    txa                             ; row X: bank (X-1) / 4
    sec
    sbc #1
    lsr
    lsr
    clc
    adc #FIRST_CHR
    cpx #29
    bcc :+
    lda #63
:   sta t
    cpx #30
    bne @row
    lda #1
    sta $5104
    jsr copy_rings
    lda #$4C
    sta code
    lda #<step_vblank
    sta code+1
    lda #>step_vblank
    sta code+2
    lda #$0E
    jsr wait
    lda #$0E
    sta $2001
    lda #0
    sta phase
    sta place
    lda frames
    sec
    sbc start
    sta n
    sta gstep                       ; the steps for the tests start here
    tax
    lda #0
    sta gstep+1
:   jsr next_place                  ; where it would be by now
    dex
    bne :-
@frame:
    lda n
    lsr
    lsr
    tax
    lda ground_pal,x
    sta pal
    sta pal+1
    sta pal+2
    sta pal+3
    lda place
    lsr
    tay
    lda ring_pal,x
    sta pal+1,y
    lda place
    and #1
    ora #$80
    sta ctrl
    inc pal_go
    lda #1
    sta vnext
    sta vjob
    jsr next_place
    jsr wait
    inc n
    lda n
    cmp #RING_FRAMES
    bne @frame
    rts

next_place:                         ; 52.5 places per second
    lda phase
    clc
    adc #224
    sta phase
    lda place
    adc #0
    cmp #6
    bne :+
    lda #0
:   sta place
    rts

names128:                           ; X = name table, Y = $00 or $80: 28 rows from row 1
    stx $2006
    lda #$20
    sta $2006
    sty t
    ldx #7
@bank:
    ldy #0
:   tya
    ora t
    sta $2007
    iny
    bpl :-
    dex
    bne @bank
    rts

; ---------------- the crossing circles ----------------
.macro ADD8 var, speed              ; 8.8 bits
    lda var
    clc
    adc #<(speed)
    sta var
    lda var+1
    adc #>(speed)
    sta var+1
.endmacro

crossing:
    ldx #7
:   lda cross_start,x               ; and all the angles
    sta phase,x
    dex
    bpl :-
    lda #0
    sta n
    sta n+1
    sta power
    sta power+1
    lda #1
    sta mode_n
@picture:
    ; the moving rings
    ldx a_ang+1
    lda sin_x,x
    tay
    and #3
    sta a_bank
    tya
    lsr
    lsr
    sta t
    lda phase+1
    and #1
    beq :+
    lda #$10
:   ora #$60
    sta t+1
    txa
    clc
    adc #64
    tax
    ldy sin_y,x
    lda awide_lo,y
    clc
    adc t
    sta a_ptr
    lda awide_hi,y
    adc t+1
    sta a_ptr+1
    ; the others and their wave
    ldx b_ang+1
    lda sin_x,x
    clc
    adc #13
    sta bx
    txa
    clc
    adc #64
    tax
    lda sin_y,x
    sec
    sbc #BH-1                       ; from the centre
    sta m
    lda w_ang+1
    lsr
    lsr
    lsr
    sta wi
    lda w_ang+1
    and #7
    tay
    ldx #0
@mag:                               ; power * step / 256
    lda power+1
    sta t
    lda wave_step,y
    sta t+1
    lda #0
    .repeat 4
        lsr t
        bcc :+
        clc
        adc t+1
    :   ror
    .endrepeat
    lsr
    lsr
    lsr
    lsr
    sta mags,x
    tya
    clc
    adc #8
    tay
    inx
    cpx #16
    bne @mag
    lda #<BUF
    sta p4
    lda #>BUF
    sta p4+1
    lda #0
    sta half
@half:
    jsr prepare
:   lda made                        ; until this half is on the screen
    sec
    sbc sent
    cmp #2
    beq :-
    jsr draw_rows
    lda half
    bne :+
    lda phase+1
    and #2
    asl
    sta pnext
:   inc made
    lda made                        ; the IRQ starts from a whole picture
    cmp #2
    bne :+
    lda #1
    sta go
:   inc half
    lda half
    cmp #2
    bne @half
    ADD8 phase, 298
    ADD8 a_ang, 745
    ADD8 b_ang, 1044
    ADD8 w_ang, 1044
    lda n+1
    bne @more
    lda n
    cmp #150                        ; 5 seconds
    bcc @flat
@more:
    lda power+1
    cmp #15
    beq @flat
    ADD8 power, 37
@flat:
    inc n
    bne :+
    inc n+1
:   lda n
    cmp #<CROSSINGS
    lda n+1
    sbc #>CROSSINGS
    bcs :+
    jmp @picture
:   lda sent
    cmp made
    bne :-
    jsr wait
    lda #0                          ; its colours, then white in four steps
    sta mode
    lda pnext
    beq :+
    lda #16
:   ora #0
    tax
    ldy #4
@fade:
    .repeat 4, k
        lda cross_fade+k,x
        sta pal+k
    .endrepeat
    inc gpend
    jsr wait
    inx
    inx
    inx
    inx
    dey
    bne @fade
    jmp wait

prepare:                            ; table of 14 rows
    lda #14
    sta i
    ldx #0
@row:
    lda a_ptr
    sta ROWS+0,x
    clc
    adc #2*AW
    sta a_ptr
    lda a_ptr+1
    sta ROWS+1,x
    adc #0
    sta a_ptr+1
    .repeat 2, k
        lda wi
        and #15
        tay
        lda wi
        and #16
        bne :+
        lda bx
        clc
        adc mags,y
        jmp :++
    :   lda bx
        sec
        sbc mags,y
    :   sta t
        lsr
        lsr
        sta t+1                     ; column
        lda m
        bpl :+
        eor #$FF
        clc
        adc #1
    :   tay
        lda t+1
        clc
        adc mul_lo,y                ; never more than 255 + carry
        sta t+1
        lda mul_hi,y
        adc #0
        sta p1                      ; free here
        lda t
        and #3
        asl
        ora #k
        tay
        lda block_lo,y
        clc
        adc t+1
        sta ROWS+2+k*2,x
        lda block_hi,y
        adc p1
        .if k = 0
            sec
            sbc #$20                ; seen at $8000
        .endif
        sta ROWS+3+k*2,x
        lda block_bank,y
        clc
        adc #PAT_B
        sta ROWS+6+k,x
        inc m
        inc wi
    .endrepeat
    txa
    clc
    adc #8
    tax
    dec i
    beq :+
    jmp @row
:   rts

; ---------------- the curtains ----------------
curtains:
    lda #0
    sta mode_n
    lda #FIRST_CHR+8
    jsr tiles
    ldx #0
    lda #$FF
:   sta BUF,x
    sta BUF+$100,x
    sta BUF+$200,x
    sta BUF+$280,x
    inx
    bne :-
    jsr both
    ldx #$18
    ldy #63
    jsr until
    lda #0
    sta half                        ; which quarter
@curtain:
    jsr wait
    lda #0
    sta n                           ; frame
@frame:
    lda n
    cmp #8
    bcs :+
    asl
    tax
    lda curtain_pal,x
    sta pal
    lda curtain_pal+1,x             ; the points of the brightest shade have all the other colours
    sta pal+1
    sta pal+2
    sta pal+3
:   lda n
    lsr
    bcs @same
    tax
    lda drop,x
    jsr fall
    jsr both
@same:
    inc gpend
    jsr wait
    inc n
    lda n
    cmp #DROPS*2
    bne @frame
    ldx half
    ldy curtain_row,x
    ldx #$1A
    jsr until
    ldx #0
@flash:
    lda curtain_fade,x
    sta pal
    lda curtain_fade+3,x
    sta pal+1
    sta pal+2
    sta pal+3
    inc gpend
    jsr wait
    inx
    inx
    inx
    inx
    cpx #16
    bne @flash
    inc half
    lda half
    cmp #4
    bne @curtain
    rts
curtain_row: .byte 7, 15, 23, 31

; A = rows of points that are black in the quarter `half`
fall:
    sta i
    lda half
    asl
    asl
    asl
    clc
    adc #<BUF
    sta p1
    lda #>BUF
    adc #0
    sta p1+1
@row:
    lda i
    beq @end
    cmp #1
    beq :+
    lda #0
    dec i
    dec i
    jmp :++
:   dec i
    lda #$F0                        ; the upper points only
:   ldy #7
:   sta (p1),y
    dey
    bpl :-
    lda p1
    clc
    adc #32
    sta p1
    bcc @row
    inc p1+1
    bne @row
@end:
    rts

; ---------------- the bars ----------------
; P = pointer in the strip for the next line of points, from page `page`
.macro LINE name, ptr, page
name:
    lda pos+2
    bmi @before
    lda pos+1
    cmp endc
    lda pos+2
    sbc endc+1
    bcs @after
    lda pos+2
    lsr
    lda pos+1
    ror
    sta ptr
    lda #page
    adc #0                          ; odd places: next page
    bne @store
@before:
    lda #0
    beq :+
@after:
    lda endi
:   sta ptr
    lda #page
@store:
    sta ptr+1
    lda pos
    clc
    adc step
    sta pos
    lda pos+1
    adc step+1
    sta pos+1
    lda pos+2
    adc step+2
    sta pos+2
    rts
.endmacro
    LINE line1, p1, >STRIP
    LINE line2, p2, >STRIP+2

.macro BY_ROW new, old, older, r
    .local loop, none
    jsr line1
    jsr line2
    ldy last
    bmi none
    clc
loop:
    lda (p1),y
    ora (p2),y
    sta new+(r)*32,y
    adc old+(r)*32,y
    adc older+(r)*32,y
    sta BUF+(r)*32,y
    dey
    bpl loop
none:
.endmacro
.macro BY_ROWS new, old, older, from
    .repeat 14, r
        BY_ROW new, old, older, from+r
    .endrepeat
    rts
.endmacro

.macro BY_COLUMNS new, old, older, from
    .local column
    ldx #0
column:
    cpx last
    beq :+
    bcc :+
    rts
:   .if from = 0
        jsr line1
        jsr line2
        lda p1
        sta COLS,x
        lda p1+1
        sta COLS+32,x
        lda p2
        sta COLS+64,x
        lda p2+1
        sta COLS+96,x
        ldy #0
    .else
        lda COLS,x
        sta p1
        lda COLS+32,x
        sta p1+1
        lda COLS+64,x
        sta p2
        lda COLS+96,x
        sta p2+1
        ldy #14
    .endif
    clc
    .repeat 14, r
        lda (p1),y
        ora (p2),y
        sta new+(from+r)*32,x
        adc old+(from+r)*32,x
        adc older+(from+r)*32,x
        sta BUF+(from+r)*32,x
        iny
    .endrepeat
    inx
    jmp column
.endmacro

; What the CPU writes for the layer k: a picture is this layer and those of 3 and 6 pictures before,
; as the original has the bars of 8, 16 and 24 frames before. For its last group, 4, 8 and 12, see the end of @picture
.macro WAY k
    .local r0, r1, c0, c1
    .word r0-1, r1-1, c0-1, c1-1
r0: BY_ROWS LAYERS+k*$400, LAYERS+((k+4) .mod 7)*$400, LAYERS+((k+1) .mod 7)*$400, 0
r1: BY_ROWS LAYERS+k*$400, LAYERS+((k+4) .mod 7)*$400, LAYERS+((k+1) .mod 7)*$400, 14
c0: BY_COLUMNS LAYERS+k*$400, LAYERS+((k+4) .mod 7)*$400, LAYERS+((k+1) .mod 7)*$400, 0
c1: BY_COLUMNS LAYERS+k*$400, LAYERS+((k+4) .mod 7)*$400, LAYERS+((k+1) .mod 7)*$400, 14
.endmacro
.segment "TECWAYS"
way0: WAY 0
way1: WAY 1
way2: WAY 2
way3: WAY 3
way4: WAY 4
.segment "TECHNO"
way5: WAY 5
way6: WAY 6

.segment "TECPAT2"
; The IRQ under the picture
send:
    lda #6                          ; off. The bits of the left edge stay: jsnes looks at them later
    sta $2001
    bit $2002
    bit $5204
    lda go
    beq :+
    lda sent
    cmp made
    bne :++
:   jmp nothing
:   lsr
    bcc :+
    jmp second_half
:
    lda slide_n
    sta slide
    lda hidden
    sta $2006
    lda #$20
    ora slide
    sta $2006
    ldx #0
    SEND 0, 256
    COLOURS                         ; in the vblank by now
    ldx hidden
    inx                             ; row 9
    stx $2006
    lda #$20
    ora slide
    sta $2006
    ldx #0
    SEND 256, 192
    jmp sent_it
second_half:
    ldx hidden
    inx                             ; row 15
    stx $2006
    lda #$E0
    ora slide
    sta $2006
    ldx #$C0
    SEND 448, 64
    ldx #0
    SEND 512, 256
    COLOURS
    ldx hidden                      ; row 25
    inx
    inx
    inx
    stx $2006
    lda #$20
    ora slide
    sta $2006
    ldx #0
    SEND 768, 128
    lda slide
    cmp shown
    beq still
    ldx #2                          ; more black on the left: in the first row, the others have it
    stx $5104
    ldx shown
    sta shown
    lda #63
:   sta $5C20,x
    inx
    cpx shown
    bcc :-
    lda #1
    sta $5104
still:
    lda ctrl
    eor #1
    sta ctrl
    lda hidden
    eor #4
    sta hidden
sent_it:
    jsr video_on
    lda sent
    inc sent
    lsr
    bcs @flip
    lda mode_n                      ; the colours of this picture, for the next vblank
    sta mode
    cmp #1
    bne beats
    ldx pnext
    .repeat 4, k
        lda cross_pal+k,x
        sta pal+k
    .endrepeat
    rts
@flip:
    lda mode
    beq steps
    lda #1
    sta gpend
    bne beats
nothing:                            ; to the vblank, line 242. $2002 could miss it
    ldx #2
    ldy #144
:   dey
    bne :-
    dex
    bne :-
    COLOURS
    jsr video_on
beats:
    lda mode
    cmp #2
    bne steps
    lda mrow
    cmp lastrow
    beq :+
    sta lastrow
    and #7
    cmp #7
    bne :+
    lda #FLASH
    sta beat
:   ldx beat
    lda flash1,x
    sta pal+1
    lda flash2,x
    sta pal+2
    lda flash3,x
    sta pal+3
    lda #$0F
    sta pal
    dex
    bmi steps
    stx beat
steps:
    lda gpend
    beq :+
    lda #0
    sta gpend
    inc gstep
    bne :+
    inc gstep+1
:   rts

video_on:
    lda ctrl
    sta $2000
    lda #0
    sta $2005
    lda #YS
    sta $2005
    lda #$0E
    sta $2001
    rts

.segment "TECHNO"
way_lo: .byte <way0, <way1, <way2, <way3, <way4, <way5, <way6
way_hi: .byte >way0, >way1, >way2, >way3, >way4, >way5, >way6

; Squares from ea to eb of the strip, seen in pairs from place `odd`
.macro FILL strip
    .local loop, whole, end
    lda ea+1
    lsr
    lda ea
    ror
    tax
    bcc whole
    lda strip,x
    ora cb
    sta strip,x
    lda strip+$200,x
    ora cb+1
    sta strip+$200,x
    inx
whole:
    lda eb+1
    lsr
    lda eb
    ror
    sta stop
    cpx stop
    bcs end
loop:
    lda cf
    sta strip,x
    lda cf+1
    sta strip+$200,x
    inx
    cpx stop
    bne loop
end:
    lda eb
    lsr
    bcc :+
    ldx stop
    lda strip,x
    ora ca
    sta strip,x
    lda strip+$200,x
    ora ca+1
    sta strip+$200,x
:
.endmacro

.macro EDGE to                      ; to = acc / 64, acc += thick
    lda #0
    sta to+1
    lda acc+1
    sta to
    lda acc
    asl
    rol to
    rol to+1
    asl
    rol to
    rol to+1
    lda acc
    clc
    adc thick
    sta acc
    lda acc+1
    adc thick+1
    sta acc+1
.endmacro

strips:
    ldx endi                        ; clears the one before
    lda #0
:   .repeat 4, k
        sta STRIP+k*$100,x
        sta STRIP+k*$100-1,x
    .endrepeat
    dex
    dex
    cpx #30
    bcs :-
    lda #<(64*64+32)
    sta acc
    lda #>(64*64+32)
    sta acc+1
    lda #11
    sta i
each_bar:
    EDGE ea
    EDGE eb
    lda ea
    cmp eb
    bne :+
    jmp next_bar
:
    FILL STRIP
    lda ea
    bne :+
    dec ea+1
:   dec ea
    lda eb
    bne :+
    dec eb+1
:   dec eb
    FILL STRIP+$100
next_bar:
    dec i
    beq :+
    jmp each_bar
:   lda eb+1                        ; from here on it is empty
    lsr
    lda eb
    ror
    clc
    adc #2
    sta endi
    asl
    sta endc
    lda #0
    rol
    sta endc+1
    rts

bars:
    lda #0
    sta $5113
    sta n
    sta n+1
    sta layer
    sta beat
    sta lump
    tax
:   .repeat 32, k                   ; layers and strips
        sta $6000+k*$100,x
    .endrepeat
    inx
    bne :-
    dex
    stx lastrow
    lda #200
    sta endi
    lda #$80
    sta lump+1
    lda #DATA
    sta bank8
    sta $5114
    lda #2
    sta mode_n
@picture:
    ldy #1
    lda (lump),y
    sta thick
    iny
    lda (lump),y
    sta thick+1
    iny
    lda (lump),y
    sta pos+1
    iny
    lda (lump),y
    sta pos+2
    iny
    lda (lump),y
    sta pos
    iny
    lda (lump),y
    sta step+1
    ldx #0
    asl
    bcc :+
    dex
:   stx step+2
    iny
    lda (lump),y
    sta step
    ldy #0
    lda (lump),y
    asl
    lda #0
    rol
    sta across
    tax
    .repeat 2, k
        lda codes+k*2,x
        sta ca+k
        lda codes+4+k*2,x
        sta cb+k
        lda codes+8+k*2,x
        sta cf+k
    .endrepeat
    lda (lump),y
    and #$3F
    sta t
    lda #31
    sec
    sbc t
    sta last
    jsr strips
    lda #0
    sta half
@half:
:   lda made
    sec
    sbc sent
    cmp #2
    beq :-
    ldx layer
    lda way_lo,x
    sta t
    lda way_hi,x
    sta t+1
    lda #WAYS
    sta bank8
    sta $5114
    lda across
    asl
    ora half
    asl
    tay
    jsr @way
    lda #DATA
    sta bank8
    sta $5114
    jsr black
    lda half
    bne :+
    lda #31
    sec
    sbc last
    sta slide_n
:   inc made
    lda made
    cmp #2
    bne :+
    lda #1
    sta go
:   lda half
    eor #1
    sta half
    bne @half
    ldy #0                          ; bit 6: the last group. Five layers on instead of one, so the old bars
    lda (lump),y                    ; are those of 2 and 4 pictures before, not of 3 and 6
    asl
    asl
    lda #1
    bcc :+
    lda #5
    clc
:   adc layer
    cmp #7
    bcc :+
    sbc #7
:   sta layer
    lda lump
    clc
    adc #LUMP
    sta lump
    bcc :+
    inc lump+1
:   inc n
    bne :+
    inc n+1
:   lda n
    cmp #<BAR_PICTURES
    bne :+
    lda n+1
    cmp #>BAR_PICTURES
    beq :++
:   jmp @picture
:   lda sent
    cmp made
    bne :-
    jsr wait
    lda #0
    sta mode
    lda #$0F
    sta pal
    sta pal+1
    sta pal+2
    sta pal+3
    inc gpend
    jmp wait
@way:
    iny
    lda (t),y
    pha
    dey
    lda (t),y
    pha
    rts
codes: .byte 1, 1, 16, 4,   4, 16, 64, 64,   5, 17, 80, 68

; The columns that go out of the screen on the right come back as black on the left
black:
    ldx #31
@column:
    cpx last
    beq @end
    lda #0
    ldy half
    bne @second
    .repeat 14, r
        sta BUF+r*32,x
    .endrepeat
    dex
    bpl @column
@end:
    rts
@second:
    .repeat 14, r
        sta BUF+(14+r)*32,x
    .endrepeat
    dex
    bpl @column
    rts

; ---------------- the troll ----------------
troll:
    lda #0
    sta $2001
    lda #DATA
    sta bank8
    sta $5114
    lda #2
    sta $5104
    ldx #0
:   lda TROLL_EX,x
    sta $5C00,x
    lda TROLL_EX+$100,x
    sta $5D00,x
    lda TROLL_EX+$200,x
    sta $5E00,x
    lda TROLL_EX+$2C0,x
    sta $5EC0,x
    inx
    bne :-
    lda #1
    sta $5104
    jsr wait
    lda #$20                        ; names 0-254, over and over
    sta $2006
    stx $2006
    ldy #4
    ldx #0
:   stx $2007
    inx
    cpx #255
    bne :-
    ldx #0
    dey
    bne :-
    jsr wait
    lda #$24                        ; the other: tile 255, empty
    sta $2006
    sty $2006
    lda #255
    ldx #4
:   sta $2007
    iny
    bne :-
    dex
    bne :-
    stx n
    ldx #$23
    ldy #49
    jsr until
    lda #1
    sta vnext
    jsr move
    jsr wait                        ; in place, still black
    lda #$0E
    sta $2001
@frame:
    jsr move
    inc pal_go
    jsr wait
    inc n
    lda n
    cmp #MOVES
    bne @frame
    ldx #$25
    ldy #58
    jsr until
    lda #0                          ; the troll stays: part 07 starts from it
    sta vnext
    jsr wait
    lda #0
    sta vjob
    rts

move:                               ; scroll and colours of frame n
    ldx n
    ldy move_pal,x
    .repeat 16, k
        lda troll_pal+k,y
        sta pal+k
    .endrepeat
    lda move_lo,x
    sta scrollx
    lda move_hi,x
    and #1
    ora #$80
    sta ctrl
    lda #1
    sta vjob
    rts

main:
    lda #0
    sta scrollx
    jsr circles
    lda #FIRST_CHR+7
    jsr irq_on
    jsr crossing
    jsr curtains
    jsr bars
    jsr irq_off
    jmp troll
