; Part 15, U2E: a ship flies through a city, then around the name of the group
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; The flight is a stream of pictures of 32x20 squares, one every 5 frames (tools/city.py). Each square has its own tile and palette. The tiles are
; mostly straight edges between two colours: from the squares around, the CPU guesses how each line goes on, and the stream says how many guesses are
; right and then what to do with the next square. The pictures are ready before their time: there is room for 4, so a hard one can take longer.
; Under the picture an IRQ comes at line 200. In three frames, with the video off, it writes the names in the hidden name table; in the frame of the
; change it writes the palettes and banks (ExRAM), and has until line 40 of the next frame, where the picture begins.
; At the start 16K of the stream are read from the CHR and go to the PRG-RAM. The four palettes hold for a set of pictures, that ends where the
; picture changes most.
.export city, city_load
.import wait, code, pal, music_init
.importzp bank8, irqv, gstep, pal_go, ctrl, ctrl_now, scrollx, morder, mplay, vjob, vnext

.macpack longbranch

CITY_BANK = 116                     ; where cfg/mmc5.cfg puts this code, after that of part 14
CELLS = 640
PAD   = 33                          ; squares before the first
SIZE  = 2*(PAD+CELLS)               ; a picture: names, palettes and banks
SLOTS = 4
LAST  = 40                          ; a run that goes on
FLAT  = 240                         ; from here on, tiles of one colour
LEARNED = $20                       ; this bit of the bank = no straight edge
TOP   = 5                           ; rows of squares above the picture
SYMBOLS = $6000                     ; bank 2 of the PRG-RAM: symbol for the next 8 bits, for each of the 9 codes
FIRST = SYMBOLS+9*256               ; then the pictures
ATTR_SYMBOLS = SYMBOLS+8*256
RIGHT = $0400                       ; number of the tile that goes on with a line on the right, below, and below on the left. In the space of `code`
BELOW = $0500
LEFT  = $0600
RUN_BITS = $0700                    ; for each symbol, where to begin in `take`. The three codes of the runs, then that of the attributes
ACT_BITS = $0320                    ; the five codes of the actions
.assert code+3 <= ACT_BITS .and code+1216 >= RUN_BITS+$B0, lderror, "no room for the tables of part 15"

.segment "ZP15": zeropage
src:     .res 2                     ; the stream
window:  .res 1                     ; its next 8 bits
more:    .res 1                     ; those after them, then a 1
jump:    .res 2                     ; into `take`
piece:   .res 1                     ; of the stream, from `pieces`
run_sym: .res 2                     ; codes in use
run_len: .res 2
act_sym: .res 2
act_len: .res 2
symbol:  .res 1
kind:    .res 1
run:     .res 1
place:   .res 1                     ; square, with `page`
page:    .res 1
pointers:
o:       .res 2                     ; names of this picture: here
o_l:     .res 2                     ; on the left
o_u:     .res 2                     ; above
o_ur:    .res 2                     ; above on the right
o_ul:    .res 2
oa:      .res 2                     ; its palettes and banks
oa_l:    .res 2
oa_u:    .res 2
oa_ur:   .res 2
q:       .res 2                     ; names of the picture before
q_l:     .res 2
q_u:     .res 2
q_ur:    .res 2
qa:      .res 2
POINTERS = (*-pointers)/2
def:     .res 1                     ; the guess, and the other one: name, attribute
def_a:   .res 1
alt:     .res 1
alt_a:   .res 1
below_n: .res 1
below_a: .res 1
right_n: .res 1
right_a: .res 1
from:    .res 2
left:    .res 2                     ; pictures to unpack
slot:    .res 1                     ; where the next one goes
tmp:     .res 2
; of the IRQ
ready:   .res 1                     ; pictures that wait
phase:   .res 1
rest:    .res 1                     ; frames since the change
begun:   .res 1
clean:   .res 1                     ; 1 = make the border black
count:   .res 1                     ; frames until the flight, when there is no music
show:    .res 1                     ; slot
in_set:  .res 1                     ; pictures left with these palettes
set:     .res 1
get:     .res 2
ZP_END:

.segment "TILES3D"
    .incbin "build/city.chr"
.segment "TILES3E"
    .incbin "build/city.ch2"
.segment "CITY3"                    ; after the names of part 14
ways: .incbin "build/city.nxt"
code_len: .incbin "build/city.len"  ; bits of each code: the 3 of the runs, the 5 of the actions, that of the attributes
.segment "CITY0"
    .incbin "build/city.str", 0, $8000
.segment "CITY1"
    .incbin "build/city.str", $8000, $8000
.segment "CITY2"
    .incbin "build/city.str", $10000, $2000
.segment "CITY4"
    .incbin "build/city.str", $12000, $4000
.segment "CITY5"
    .incbin "build/city.str", $16000

.code
city_load:                          ; without music: it takes some frames
    ldx #$80 | CITY_BANK
    stx $5115
    jsr load
    jmp usual
city:
    lda #$80 | CITY_BANK
    sta $5115
    jsr main
usual:
    lda #$80 | 125                  ; the usual data
    sta $5115
    rts

.segment "CITY"
.include "build/city.inc"
pieces: .byte 0, 1, $80|36, $80|37, $80|38, $80|39, $80|44, $80|45, $80|46, $80|47, $80|118, $80|122, $80|123, $80|29, $80|30, $80|31, $80|31

RUN_SYMBOLS = LAST+1
ACTIONS = 38
; What to do with a square
.define DO turn-1, turn-1, turn-1, turn-1, turn-1, turn-1, turn-1, turn-1, turn-1, turn-1, other-1, from_right-1
.define DO2 stays-1, copy-1, copy-1, copy-1, copy-1, copy-1, copy-1, copy-1, copy-1, copy-1, copy-1, copy-1
.define DO3 copy-1, copy-1, copy-1, copy-1, copy-1, copy-1, copy-1, copy-1, copy-1, copy_here-1, copy_here-1, new-1, same_look-1, other_look-1
do_lo: .lobytes DO
    .lobytes DO2
    .lobytes DO3
do_hi: .hibytes DO
    .hibytes DO2
    .hibytes DO3
kinds: .byte 0,0,0,0,0,0,0,0,0,0, 1,1, 2,2,2,2,2,2,2,2,2, 3,3,3,3,3,3,3,3,3,3,3,3,3,3, 4,4,4   ; of the action -> codes of the next one
act_page: .repeat 5, k
    .byte >SYMBOLS+3+k
    .endrepeat
act_at: .repeat 5, k
    .byte <ACT_BITS+k*ACTIONS
    .endrepeat
run_page: .byte >SYMBOLS, >SYMBOLS, >SYMBOLS+1, >SYMBOLS+1, >SYMBOLS+2
run_at: .byte 0, 0, RUN_SYMBOLS, RUN_SYMBOLS, 2*RUN_SYMBOLS
turns: .byte 1, <-1, 2, <-2, 10, <-10, 11, 9, <-9, <-11
.define COPIES 0, 1, -1, 32, -32, 33, 31, -31, -33, 0, 0, 0, 0, 1, 1, -1, -1, 32, 32, -32, -32, -30, -29
copy_lo: .lobytes COPIES
copy_hi: .hibytes COPIES
copy_add: .byte 0,0,0,0,0,0,0,0,0, 1, <-1, 2, <-2, 1, <-1, 1, <-1, 1, <-1, 1, <-1, 0, 0
slot_lo: .repeat SLOTS, k
    .byte <(FIRST+k*SIZE)
    .endrepeat
slot_hi: .repeat SLOTS, k
    .byte >(FIRST+k*SIZE)
    .endrepeat
offset_lo: .byte PAD, PAD-1, PAD-32, PAD-31, PAD-33, <(CELLS+2*PAD), <(CELLS+2*PAD-1), <(CELLS+2*PAD-32), <(CELLS+2*PAD-31), PAD, PAD-1, PAD-32, PAD-31, <(CELLS+2*PAD)
offset_hi: .byte 0, 0, 0, 0, 0, >(CELLS+2*PAD), >(CELLS+2*PAD-1), >(CELLS+2*PAD-32), >(CELLS+2*PAD-31), 0, 0, 0, 0, >(CELLS+2*PAD)

; Bits of the stream go away: as many as those left of this code, from the place in `jump`. After the bits of `more` there is a 1: when only
; that was left, a new byte comes
.align 128
take:
    .repeat 8
        asl more
        bne :+
        jsr refill
    :   rol window
    .endrepeat
taken:
    rts
TAKE_BIT = (taken-take)/8
.assert >take = >taken, error, "the code of `take` must stay in a page"
refill:
    ldx #0
    lda (src,x)
    inc src
    bne :+
    jsr next_source
:   sec
    rol
    sta more                        ; C = its first bit
    rts
next_source:                        ; keeps A
    pha
    inc src+1
    lda src+1
    cmp #$A0
    bne :+
    inc piece
    ldx piece
    lda pieces,x
    sta bank8
    sta $5114
    lda #$80
    sta src+1
:   pla
    rts
take_it:
    jmp (jump)

; Y = 0 again: the pointers go to the next 256 squares
next_page:
    .repeat POINTERS, k
        inc pointers+2*k+1
    .endrepeat
    inc page
    rts

; `run` squares as guessed, from Y. The guess: if the squares on the left, above and above on the right are the same as in the picture before, this one
; is too. If not, a line goes on from above, from the left, or from above on the right. If not, the square is like the one above when
; the one on the left is like the one above it, or else like the one on the left
squares:
    lda (o_l),y
    cmp (q_l),y
    bne @guess
    lda (o_u),y
    cmp (q_u),y
    bne @guess
    ldx run
@still:                             ; the first two are the same as before. X = run
    lda (o_ur),y
    cmp (q_ur),y
    bne @moves
    lda (qa),y
    sta (oa),y
    lda (q),y
    sta (o),y
    iny
    beq @turn
    dex
    bne @still
    rts
@turn:
    jsr next_page
    dex
    bne @still
    rts
@moves:
    stx run
@guess:                            ; the tables leave the tiles of one colour as they are
    lda (o_u),y
    tax
    lda BELOW,x
    cmp #FLAT
    bcs :+
    sta tmp
    lda (oa_u),y
    tax
    and #LEARNED
    beq @line
:   lda (o_l),y
    tax
    lda RIGHT,x
    cmp #FLAT
    bcs :+
    sta tmp
    lda (oa_l),y
    tax
    and #LEARNED
    beq @line
:   lda (o_ur),y
    tax
    lda LEFT,x
    cmp #FLAT
    bcs :+
    sta tmp
    lda (oa_ur),y
    tax
    and #LEARNED
    beq @line
:   lda (o_l),y
    cmp (o_ul),y
    bne @right
    lda (oa_u),y
    tax
    lda (o_u),y
    cmp #FLAT
    bcs @put
    sta tmp
    txa
    and #LEARNED
    bne @line
    sty place
    ldy tmp
    lda BELOW,y
    ldy place
    jmp @put
@line:
    lda tmp
@put:
    sta (o),y
    txa
    sta (oa),y
    iny
    beq @page
    dec run
    jne squares
    rts
@right:
    lda (oa_l),y
    tax
    lda (o_l),y
    cmp #FLAT
    bcs @put
    sta tmp
    txa
    and #LEARNED
    bne @line
    sty place
    ldy tmp
    lda RIGHT,y
    ldy place
    jmp @put
@page:
    jsr next_page
    dec run
    jne squares
    rts

; Both guesses, in def and alt
both:
    ldy place
    ldx #0
    stx tmp
    lda (oa_l),y
    sta right_a
    lda (o_l),y
    sta right_n
    lda right_a
    and #LEARNED
    bne @below
    ldx right_n
    lda RIGHT,x
    sta right_n
    cpx #FLAT
    bcs @below
    cmp #FLAT
    ror tmp                         ; bit 7 off: the line goes on
    lda tmp
    eor #$80
    sta tmp
@below:
    lda (o_u),y
    sta below_n
    lda (oa_u),y
    sta below_a
    and #LEARNED
    bne @no
    ldx below_n
    lda BELOW,x
    sta below_n
    cpx #FLAT
    bcs @no
    cmp #FLAT
    bcc @down
@no:
    lda tmp
    bmi @across
    lda (oa_ur),y
    and #LEARNED
    bne :+
    lda (o_ur),y
    tax
    cpx #FLAT
    bcs :+
    lda LEFT,x
    cmp #FLAT
    bcs :+
    sta def
    lda (oa_ur),y
    sta def_a
    jmp @alt_below
:   lda (o_l),y
    cmp (o_ul),y
    beq @down
@across:
    lda right_n
    sta def
    lda right_a
    sta def_a
@alt_below:
    lda below_n
    sta alt
    lda below_a
    sta alt_a
    jmp @before
@down:
    lda below_n
    sta def
    lda below_a
    sta def_a
    lda right_n
    sta alt
    lda right_a
    sta alt_a
@before:
    lda (o_l),y
    cmp (q_l),y
    bne @end
    lda (o_u),y
    cmp (q_u),y
    bne @end
    lda (o_ur),y
    cmp (q_ur),y
    bne @end
    lda def
    sta alt
    lda def_a
    sta alt_a
    lda (q),y
    sta def
    lda (qa),y
    sta def_a
@end:
    rts

; Unpacks a picture
picture:
    lda slot
    tax
    clc
    adc #SLOTS-1
    and #SLOTS-1
    tay                             ; the one before
    sty tmp
    ldy #0
@pointers:
    tya
    lsr
    cmp #9
    bne :+
    ldx tmp
:   sty run
    tay
    lda slot_lo,x
    clc
    adc offset_lo,y
    pha
    lda slot_hi,x
    adc offset_hi,y
    ldy run
    sta pointers+1,y
    pla
    sta pointers,y
    iny
    iny
    cpy #2*POINTERS
    bne @pointers
    lda slot
    adc #0                          ; C is on
    and #SLOTS-1
    sta slot
    lda #0
    sta page
    ldx #2                          ; the first codes are those after a copy from the picture before
    jsr codes
    ldy #0
.macro SET_CODES                    ; X = kind of the last action
    stx kind
    lda act_page,x
    sta act_sym+1
    lda act_at,x
    sta act_len
    lda run_page,x
    sta run_sym+1
    lda run_at,x
    sta run_len
.endmacro
next:
    cpy #<CELLS
    bne :+
    lda page
    cmp #>CELLS
    beq picture_end
:   sty place
@run:
    ldy window
    lda (run_sym),y
    sta symbol
    tay
    lda (run_len),y
    sta jump
    jsr take_it
    ldy place
    lda symbol
    beq @end
    sta run
    jsr squares
    sty place
    lda symbol
    cmp #LAST
    beq @run
@end:
    cpy #<CELLS
    bne act
    lda page
    cmp #>CELLS
    bne act
picture_end:
    rts
act:
    ldy window
    lda (act_sym),y
    sta symbol
    tay
    lda (act_len),y
    sta jump
    jsr take_it
    ldy symbol
    ldx kinds,y
    cpx kind
    beq :+
    SET_CODES
:   lda do_hi,y
    pha
    lda do_lo,y
    pha
    rts

codes:
    SET_CODES
    rts

put_def:
    ldx def_a
put:                                ; A = name, X = palette and bank
    ldy place
    sta (o),y
    txa
    sta (oa),y
    iny
    jne next
    jsr next_page
    jmp next

turn:                               ; another angle or place
    jsr both
    lda def
    cmp #FLAT
    bcc :+
    eor #1                          ; the other colour
    bne put_def
:   ldx symbol
    ldy turns,x
    bmi @back
    adc turns,x                     ; C is off
    cmp #FLAT
    bcc put_def
    sbc #FLAT
    jmp put_def
@back:
    adc turns,x
    bcs put_def
    sbc #256-FLAT-1
    jmp put_def

other:
    jsr both
    lda alt
    ldx alt_a
    jmp put

from_right:
    ldy place
    lda (o_ur),y
    sta tmp
    lda (oa_ur),y
    tax
    and #LEARNED
    beq :+
    lda tmp
    jmp put
:   ldy tmp
    lda LEFT,y
    jmp put

.macro COPY_FROM attributes         ; from there + the place of the copy: palette and bank, then the name
    ldx symbol
    lda copy_lo-12,x
    clc
    adc attributes
    sta from
    lda copy_hi-12,x
    adc attributes+1
    sta from+1
    ldy place
    lda (from),y
    sta (oa),y
    lda from
    sec
    sbc #<(PAD+CELLS)
    sta from
    lda from+1
    sbc #>(PAD+CELLS)
    sta from+1
    lda (from),y
    clc
    adc copy_add-12,x
    sta (o),y
    iny
    jne next
    jsr next_page
    jmp next
.endmacro
copy:
    COPY_FROM qa
copy_here:                          ; from this picture
    COPY_FROM oa

stays:                              ; the same as in the picture before
    ldy place
    lda (qa),y
    sta (oa),y
    lda (q),y
    sta (o),y
    iny
    jne next
    jsr next_page
    jmp next

new:
    ldy window
    ldx ATTR_SYMBOLS,y
    lda attrs,x
    sta def_a
    lda RUN_BITS+3*RUN_SYMBOLS,x
    sta jump
    jsr take_it
new_name:                           ; a whole byte of the stream: the next one, not in line with the bits
    ldx #0
    lda (src,x)
    inc src
    jne put_def
    jsr next_source
    jmp put_def
same_look:
    jsr both
    jmp new_name
other_look:
    jsr both
    lda alt_a
    sta def_a
    jmp new_name

; ---- the screen ----
.macro COPY_PAGE from, to, n
    .local loop
    ldy #0
loop:
    .repeat 8
        lda (from),y
        sta to,y
        iny
    .endrepeat
    .if n < 256
        cpy #n
    .endif
    bne loop
.endmacro
video_on:
    lda #$0E
    sta $2001
    rts
irq:
    pha
    txa
    pha
    tya
    pha
    lda $5204
    inc rest
    lda count
    beq :+
    dec count
:   lda clean
    beq irq_phase
    lda #2                          ; the border, black for the whole flight
    sta $5104
    ldx #32*TOP
    lda #63
:   sta $5BFF,x
    sta $5BFF+32*(TOP+20),x
    dex
    bne :-
    lda #1
    sta $5104
    dec clean
    jmp irq_end
irq_phase:
    lda ready
    beq irq_end
    ldy phase
    cpy #3
    beq irq_change
    lda #6                          ; 256 names, 128 the last time, to the hidden name table
    sta $2001
    bit $2002
    lda ctrl_now
    and #1
    eor #1
    asl
    asl
    adc phase                       ; C is off
    adc #>($2000+32*TOP)
    sta $2006
    lda #<($2000+32*TOP)
    sta $2006
    ldx show
    lda slot_lo,x
    clc
    adc #PAD
    sta get
    lda slot_hi,x
    adc phase
    sta get+1
    ldx #32
    cpy #2
    bne :+
    ldx #16
:   ldy #0
irq_names:
    .repeat 8
        lda (get),y
        sta $2007
        iny
    .endrepeat
    dex
    bne irq_names
    inc vjob                        ; the NMI turns the video on: in the picture it would leave some pixels
    inc phase
irq_end:
    pla
    tay
    pla
    tax
    pla
    rti
irq_change:
    lda begun
    bne irq_time
    lda mplay                       ; the flight begins with order 13
    beq :+
    lda morder
    cmp #$13
    bcc irq_end
    bcs irq_begin
:   lda count
    bne irq_end
irq_begin:
    inc begun
    lda #FRAMES
    sta rest
irq_time:
    lda rest
    sec
    sbc #FRAMES
    bcc irq_end
    sta rest                        ; what is left counts for the next one
    lda #2
    sta $5104
    lda ctrl_now
    eor #1
    sta ctrl_now
    sta ctrl
    dec in_set
    bne irq_looks
    ldx set
    lda set_len,x
    sta in_set
    inc set
    .repeat 16, k
        .if k .mod 4
            lda .ident(.sprintf("colours%d", k)),x
            sta pal+k
        .endif
    .endrepeat
    inc pal_go
irq_looks:
    ldx show
    lda slot_lo,x
    clc
    adc #<(CELLS+2*PAD)
    sta get
    lda slot_hi,x
    adc #>(CELLS+2*PAD)
    sta get+1
    COPY_PAGE get, $5C00+32*TOP, 256
    inc get+1
    COPY_PAGE get, $5D00+32*TOP, 256
    inc get+1
    COPY_PAGE get, $5E00+32*TOP, 128
    lda #1
    sta $5104
    lda show
    clc
    adc #1
    and #SLOTS-1
    sta show
    dec ready
    inc gstep                       ; the NMI has come: the new picture begins now
    bne :+
    inc gstep+1
:   lda #0
    sta phase
    jmp irq_end

; ---- the start ----
load:
    jsr wait
    jsr music_init                  ; no sound: a drum would spoil the reads of $2007
    lda #0
    sta $2000                       ; no NMI
    sta vjob
    sta vnext
    ldx #ZP_END-src-1
:   sta src,x
    dex
    bpl :-
    sta scrollx
    sta gstep
    sta gstep+1
    sta from
    lda #6
    sta $2001
    lda #2
    sta $5104
    lda #0
    sta $5101
    sta $5130
    ldx #0
@stream:                            ; two banks of 8K, from the CHR to the PRG-RAM
    stx $5113
    txa
    clc
    adc #STREAM_CHR
    sta $5127
    sta $512B
    lda #0
    sta $2006
    sta $2006
    lda $2007                       ; the first read is late by one
    lda #$60
    sta from+1
    ldy #0
@page:
    .repeat 2
        lda $2007
        sta (from),y
        iny
    .endrepeat
    bne @page
    inc from+1
    bpl @page
    inx
    cpx #2
    bne @stream
    lda #1                          ; while the CPU writes the ExRAM, the border has the empty tiles of the last bank
    sta $5101
    lda #255
    sta $5123
    sta $5127
    sta $512B
    lda #3
    sta $5130
    lda #2
    sta $5113
    lda #$80 | (CITY_BANK+1)
    sta $5114
    ldx #0
:   lda ways,x
    sta RIGHT,x
    lda ways+256,x
    sta BELOW,x
    lda ways+512,x
    sta LEFT,x
    inx
    bne :-
; the symbol for each value of 8 bits: the codes are in order of length, then of symbol
    lda #<code_len
    sta from
    lda #>code_len
    sta from+1
    lda #>SYMBOLS
    sta o+1
    ldx #0
    stx o
@code:
    lda #0
    sta place                       ; where the next one goes
    lda #1
    sta run                         ; length
    lda #128
    sta page                        ; values for a code
@length:
    ldy #0
@symbol:
    lda (from),y
    cmp run
    bne @not
    sty symbol
    ldx page
    ldy place
    lda symbol
:   sta (o),y
    iny
    dex
    bne :-
    sty place
    tay
@not:
    iny
    tya
    ldx o+1
    cmp code_size-(>SYMBOLS),x
    bne @symbol
    inc run
    lsr page
    bne @length
    clc
    adc from
    sta from
    bcc :+
    inc from+1
:   inc o+1
    lda o+1
    cmp #>FIRST
    bne @code
    ldx #0
:   lda code_len,x
    jsr @bits
    sta RUN_BITS,x
    lda code_len+3*RUN_SYMBOLS,x
    jsr @bits
    sta ACT_BITS,x
    inx
    cpx #5*ACTIONS
    bne :-
    ldx #ATTRS-1
:   lda code_len+3*RUN_SYMBOLS+5*ACTIONS,x
    jsr @bits
    sta RUN_BITS+3*RUN_SYMBOLS,x
    dex
    bpl :-
    lda #>RUN_BITS
    sta run_len+1
    lda #>ACT_BITS
    sta act_len+1
    lda #>take
    sta jump+1
; the pictures before the first: empty
    ldx #SLOTS-1
@slot:
    lda slot_lo,x
    sta o
    lda slot_hi,x
    sta o+1
    lda #FLAT+1
    jsr @fill
    lda attrs
    jsr @fill
    dex
    bpl @slot
; the screen: a block as wide as the picture of part 14, the band of the flight, and the corners
    lda #$20
    sta $2006
    lda #0
    sta $2006
    ldy #8
    ldx #0
    lda #FLAT
:   sta $2007
    inx
    bne :-
    dey
    bne :-
    sty o
    lda #$5C
    sta o+1
    ldx #0
@row:
    ldy #0
@square:
    cpx #TOP
    bcc @out
    cpx #TOP+20
    bcs @out
    lda #$80 | EDGE_BANK            ; beside the block: third palette
    cpy #BLOCK
    bcc @set
    cpy #BLOCK_END
    bcs @set
    lda #EDGE_BANK
    bcc @set
@out:
    lda #63
    cpy #BLOCK
    bcc @set
    cpy #BLOCK_END
    bcs @set
    lda #$40 | EDGE_BANK
@set:
    sta (o),y
    iny
    cpy #32
    bne @square
    tya
    clc
    adc o
    sta o
    bcc :+
    inc o+1
:   inx
    cpx #30
    bne @row
    lda #1
    sta $5104
    sta in_set
    ldx #0                          ; the stream
    stx piece
    stx src
    lda pieces
    sta bank8
    sta $5114
    lda #$80
    sta src+1
    lda (src,x)
    sta window
    inc src
    lda (src,x)
    lda #$80
    sta more
    ldx #15
    lda #$0F
:   sta pal,x
    dex
    bpl :-
    lda #$80
    sta ctrl
    sta ctrl_now
    lda #<PICTURES
    sta left
    lda #>PICTURES
    sta left+1
    lda #$4C                        ; code = jmp video_on
    sta code
    lda #<video_on
    sta code+1
    lda #>video_on
    sta code+2
    lda #<irq
    sta irqv
    lda #>irq
    sta irqv+1
    bit $2002
    lda #$80
    sta $2000
    jsr wait
    lda #$0E
    sta $2001
    rts
@bits:                              ; length of a code -> its place in `take`
    sta tmp
    lda #<taken
    sec
:   sbc #TAKE_BIT
    dec tmp
    bne :-
    rts
@fill:
    pha
    lda #>(PAD+CELLS)
    sta run
    pla
    ldy #0
:   sta (o),y
    iny
    bne :-
    inc o+1
    dec run
    bne :-
:   sta (o),y
    iny
    cpy #<(PAD+CELLS)
    bne :-
    pha
    tya
    clc
    adc o
    sta o
    bcc :+
    inc o+1
:   pla
    rts
STREAM_CHR = (3*64+EDGE_BANK+EDGES)/2
.assert (EDGE_BANK+EDGES) .mod 2 = 0, error, "the stream must start in an even bank of the CHR"
BLOCK = 7                           ; columns of the picture of part 14, about
BLOCK_END = 25
code_size: .byte RUN_SYMBOLS, RUN_SYMBOLS, RUN_SYMBOLS, ACTIONS, ACTIONS, ACTIONS, ACTIONS, ACTIONS, ATTRS

; ---- the part ----
greys: .byte $0F, $00, $10, $30
frames_x:                           ; X frames
    jsr wait
    dex
    bne frames_x
    rts

main:
    ldy #1                          ; the block becomes white: 33 frames of 1/70 s
@white:
    lda greys,y
    sta pal+1
    sta pal+5
    inc pal_go
    ldx #9
    jsr frames_x
    iny
    cpy #4
    bne @white
    ldx #29
    jsr frames_x
    ldy #1                          ; then it is a band
@band:
    lda greys,y
    sta pal+9
    tya
    eor #3
    tax
    lda greys,x
    sta pal+5
    inc pal_go
    ldx #9
    jsr frames_x
    iny
    cpy #4
    bne @band
    lda #230-84                     ; the flight begins after 3.84 s
    sta count
    inc clean
    lda #8*(TOP+20)
    sta $5203
    lda $5204
    lda #$80
    sta $5204
    cli
@picture:
    lda ready
    cmp #SLOTS-1
    bcs @picture
    jsr picture
    inc ready
    lda left
    bne :+
    dec left+1
:   dec left
    lda left
    ora left+1
    bne @picture
:   lda ready
    bne :-
    ldx #FRAMES-1
    jsr frames_x
    ldy #0                          ; 16 frames of 1/70 s to white
@end:
    ldx #0
:   lda fade,y
    sta pal,x
    iny
    inx
    cpx #16
    bne :-
    inc pal_go
    ldx #4
    jsr frames_x
    cpy #64
    bne @end
    sei
    lda #0
    sta $5204
    sta $5101
    sta $5113
    lda #$80
    sta ctrl
    rts
