; Part 19, DDSTARS: the hidden part. SELECT held at power on or reset starts it, START goes back to the beginning of the demo
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; As in the original, the picture is a ring that never gets empty: 54 pictures of the upper half, which the lower half shows upside
; down and 29 frames later. Each star is added once to the pictures where it passes, and then comes back at each round.
; A picture is 352 squares, one byte each: the tile of a star, light 1-3, line and column. The nearest star wins a square.
; The ring is in three banks of PRG-RAM at $8000, 64 bytes for each square; a fourth bank at $6000 has the code that sends 22 rows
; of names, `lda square,x ; sta $2007` for all, made here. A square with text has `lda #name ; nop` instead. The rows where a text can be are there
; twice, one shown and one that is being made for the next step.
; No NMI: an IRQ under the picture turns the video off, sends the names, plays the music.
.export boot
.import music_init, music_start, music_tick, code, pal
.importzp frames, bank8, irqv, gstep, pal_go

STARS_CODE = 121                    ; where cfg/mmc5.cfg puts this code
.include "build/stars.inc"

TOP     = 4                         ; row of the name table where the picture begins
SCROLL  = 4                         ; lines
LAST    = (TOP + 22) * 8 - SCROLL   ; line of the IRQ that sends
CHASE   = 128                       ; line of the one that changes the banks of the text: the picture is ahead of it by some lines
WINDOW  = 5                         ; first row of the picture that can have text
WROWS   = 13
WAY     = 197                       ; code for a row

SEND    = $6000
JUMP    = SEND + WINDOW * WAY       ; jmp to one of the two copies
COPY_A  = JUMP + 3
COPY_B  = COPY_A + WROWS * WAY + 3
REST    = COPY_B + WROWS * WAY + 3

new_banks = code                    ; ExRAM of the 13 rows, for the next step
star_x  = code + WROWS * 32
star_y  = star_x + LIFE
star_s  = star_y + LIFE             ; 0 = no star; $80 right, $7F left
row_run = star_s + LIFE             ; code

.segment "ZP19": zeropage
now:     .res 2                     ; frame of the stars; it stops at $2000
seen:    .res 1
seed:    .res 2
rate:    .res 2
part:    .res 2
old:     .res 1                     ; place of the star of this frame, 0-107
slot:    .res 1                     ; next picture but one
place:   .res 1
k:       .res 1
n:       .res 1
p:       .res 1
left:    .res 1
sx:      .res 1
sy:      .res 1
side:    .res 1
dot:     .res 1
at:      .res 2
to:      .res 2
to_row:  .res 2
pad:     .res 1
; the text
event:   .res 1                     ; 0-3, next move; 4 = no more
moving:  .res 1
step:    .res 1                     ; the last one made
turn:    .res 1                     ; 0-2, for the waits
row:     .res 1                     ; next of the window to make, 13 = none
first:   .res 1
source:  .res 1                     ; row of the tables for the first row
line:    .res 1                     ; of the picture, 0-21
from:    .res 2
; for the IRQ
ready:   .res 1                     ; not 0 = a step waits for its time
flip:    .res 2                     ; this
chase:   .res 1                     ; not 0 = the next IRQ is that of the banks
copy:    .res 1                     ; 0 = A shows, 1 = B
upper:   .res 1                     ; pictures to show
lower:   .res 1

.code
; Instead of music_init in src/main.s
boot:
    jsr music_init
    jsr read_pad
    and #$20
    beq :+
    lda #$80 | STARS_CODE
    sta $5115
    jmp main
:   rts

; A = the buttons, A B select start up down left right. Twice, because the drums can spoil a reading
read_pad:
    jsr @once
    sta pad
    jsr @once
    cmp pad
    bne read_pad
    rts
@once:
    lda #1
    sta $4016
    lsr
    sta $4016
    ldx #8
    ldy #0
:   lda $4016
    and #3
    cmp #1
    tya
    rol
    tay
    dex
    bne :-
    rts

.segment "STARS"
STARS_DATA

irq:
    pha
    lda $5204
    txa
    pha
    tya
    pha
    lda chase
    beq :+
    jmp banks
:   lda #6                          ; and not 0: jsnes would cut 8 points on the left
    sta $2001
    lda $2002
    lda #$20 | (TOP >> 3)
    sta $2006
    lda #(TOP << 5) & $FF
    sta $2006
    ldx upper
    ldy lower
    jsr SEND
    lda pal_go
    beq :++
    lda #$3F
    sta $2006
    ldx #0
    stx $2006
:   lda pal,x
    sta $2007
    inx
    cpx #4
    bne :-
    lda #0
    sta pal_go
:   lda #0
    sta $2006
    sta $2006
    sta $2000
    sta $2005
    lda #SCROLL
    sta $2005
    lda #$0E
    sta $2001
    ldx upper
    inx
    cpx #LOOP
    bne :+
    ldx #0
:   stx upper
    ldx lower
    inx
    cpx #LOOP
    bne :+
    ldx #0
:   stx lower
    inc gstep
    bne :+
    inc gstep+1
:   lda ready
    beq :+
    lda gstep
    cmp flip
    lda gstep+1
    sbc flip+1
    bmi :+
    lda #CHASE
    sta $5203
    sta chase
:   jsr music_tick
    lda bank8
    sta $5114
    inc frames
return:
    pla
    tay
    pla
    tax
    pla
    rti

; The picture has just shown the rows of the text: their new banks, for the names that go at the end of this frame
banks:
    lda #0
    sta chase
    .repeat WROWS, i
    ldx #31
:   lda new_banks + i * 32,x
    sta $5C00 + (TOP + WINDOW + i) * 32,x
    dex
    bpl :-
    .endrepeat
    ldx #<COPY_A
    ldy #>COPY_A
    lda copy
    eor #1
    sta copy
    beq :+
    ldx #<COPY_B
    ldy #>COPY_B
:   stx JUMP+1
    sty JUMP+2
    lda #0
    sta ready
    lda #LAST
    sta $5203
    jmp return

; Copied to row_run: a row of names, the text where its bank is not 0, else the stars
row_code:
    ldy #31
r_col:
    ldx col_code,y
r_bank: lda text_banks,y
    beq r_star
r_new1: sta new_banks,y
    lda #$A9                        ; lda #name ; nop: as long as the other
r_op1: sta SEND,x
r_name: lda text_names,y
r_lo1: sta SEND+1,x
    lda #$EA
r_hi1: sta SEND+2,x
    dey
    bpl r_col
    rts
r_star:
r_half: lda #STARS_BANK
r_new2: sta new_banks,y
r_index: lda #$BD                   ; lda square,x or ,y
r_op2: sta SEND,x
    lda col_low,y
r_lo2: sta SEND+1,x
    lda col_high,y
r_row: ora #0
r_hi2: sta SEND+2,x
    dey
    bpl r_col
    rts
row_end:
.define RUN(label) row_run + label - row_code

; X = row of the picture, A = row of the text tables (52 = no text), `to` = its code, `at` = its place in new_banks
make_row:
    stx line
    sta from
    lda #0
    sta from+1
    ldx #5
:   asl from
    rol from+1
    dex
    bne :-
    lda from
    clc
    adc #<text_banks
    sta RUN(r_bank) + 1
    lda from+1
    adc #>text_banks
    sta RUN(r_bank) + 2
    lda from
    clc
    adc #<text_names
    sta RUN(r_name) + 1
    lda from+1
    adc #>text_names
    sta RUN(r_name) + 2
    lda at
    sta RUN(r_new1) + 1
    sta RUN(r_new2) + 1
    lda at+1
    sta RUN(r_new1) + 2
    sta RUN(r_new2) + 2
    ldx to
    ldy to+1
    stx RUN(r_op1) + 1
    sty RUN(r_op1) + 2
    stx RUN(r_op2) + 1
    sty RUN(r_op2) + 2
    inx
    bne :+
    iny
:   stx RUN(r_lo1) + 1
    sty RUN(r_lo1) + 2
    stx RUN(r_lo2) + 1
    sty RUN(r_lo2) + 2
    inx
    bne :+
    iny
:   stx RUN(r_hi1) + 1
    sty RUN(r_hi1) + 2
    stx RUN(r_hi2) + 1
    sty RUN(r_hi2) + 2
    lda line
    sec
    sbc #11
    ldx #STARS_BANK + 1             ; the lower half goes down from the middle
    ldy #$B9
    bcs :+
    eor #$FF
    ldx #STARS_BANK
    ldy #$BD
:   stx RUN(r_half) + 1
    sty RUN(r_index) + 1
    and #3
    asl
    asl
    asl
    ora #$80
    sta RUN(r_row) + 1
    jmp row_run

; What never changes in the code of a row: its bank, and all the sta $2007
make_frame:
    ldy #0
    lda #$A9
    sta (to),y
    iny
    lda line
    sec
    sbc #11
    bcs :+
    eor #$FF
:   lsr
    lsr
    sta (to),y
    iny
    lda #$8D
    sta (to),y
    iny
    lda #$14
    sta (to),y
    iny
    lda #$51
    sta (to),y
    ldx #32
:   iny
    iny
    iny
    iny
    lda #$8D
    sta (to),y
    iny
    lda #$07
    sta (to),y
    iny
    lda #$20
    sta (to),y
    dex
    bne :-
    rts

; Rows from `line` on, X of them, without text, and `to` goes on
make_rows:
    stx left
@row:
    jsr make_frame
    ldx line
    lda #52
    jsr make_row
    lda to
    clc
    adc #WAY
    sta to
    bcc :+
    inc to+1
:   inc line
    dec left
    bne @row
    rts
; jmp XY at `to`
make_jump:
    lda #$4C
    sty left
    ldy #0
    sta (to),y
    iny
    txa
    sta (to),y
    iny
    lda left
    sta (to),y
    lda to
    clc
    adc #3
    sta to
    bcc :+
    inc to+1
:   rts

main:
    ldx #0
    stx $2000
    lda #2                          ; PRG-RAM open
    sta $5102
    sta $5104                       ; ExRAM too, for now
    lda #1
    sta $5103
    sta $5101                       ; 4K banks: the first squares of the picture can come from this one
    lda #STARS_BANK                 ; its tile 0 is empty
    sta $5127
    sta $512B
    stx $5130
    stx $5105
    lda #$20
    sta $2006
    stx $2006
    txa
    ldy #4
:   sta $2007
    inx
    bne :-
    dey
    bne :-
    lda #STARS_BANK
:   sta $5C00,x
    sta $5D00,x
    sta $5F00,x
    inx
    bne :-
:   sta $5E00,x                     ; rows 16 to 23
    inx
    bne :-
    lda #STARS_BANK + 1
    ldx #(TOP + 22 - 15) * 32 - 256
:   sta $5DE0 + 255,x
    dex
    bne :-
:   sta $5DE0,x
    inx
    bne :-
    lda #$3F
    sta $2006
    stx $2006
:   lda #$0F
    cpx #4
    bcc :+
    lda ink - 4,x
:   sta $2007
    inx
    cpx #8
    bne :--
    ldx #0
    lda #1                          ; from here on the ExRAM is written while the picture shows
    sta $5104
    lda #2
    sta bank8
@bank:                              ; the ring, empty
    lda bank8
    sta $5114
    ldx #$80
    stx to+1
    lda #0
    sta to
    tay
:   sta (to),y
    iny
    bne :-
    inc to+1
    ldx to+1
    cpx #$A0
    bne :-
    dec bank8
    bpl @bank
    inc bank8
    ldx #LIFE - 1
:   sta star_s,x
    dex
    bpl :-
    ldx #row_end - row_code - 1
:   lda row_code,x
    sta row_run,x
    dex
    bpl :-
    lda #<new_banks                 ; not used yet: the first step makes them again
    sta at
    lda #>new_banks
    sta at+1
    lda #3
    sta $5113
    lda #<SEND
    sta to
    lda #>SEND
    sta to+1
    lda #0
    sta line
    ldx #WINDOW
    jsr make_rows
    ldx #<COPY_A
    ldy #>COPY_A
    jsr make_jump
    ldx #WROWS
    jsr make_rows
    ldx #<REST
    ldy #>REST
    jsr make_jump
    lda #WINDOW
    sta line
    ldx #WROWS
    jsr make_rows
    ldx #<REST
    ldy #>REST
    jsr make_jump
    ldx #22 - WINDOW - WROWS
    jsr make_rows
    lda #$60
    ldy #0
    sta (to),y

    lda #$1D
    sta seed
    lda #$A5
    sta seed+1
    lda #WROWS
    sta row
    lda #2
    sta slot
    lda #FAR
    sta lower
    lda #<irq
    sta irqv
    lda #>irq
    sta irqv+1
    lda #2                          ; order 46
    jsr music_start
    lda #LAST
    sta $5203
:   bit $2002
    bpl :-
    lda #0
    sta $2006
    sta $2006
    sta $2005
    lda #SCROLL
    sta $2005
    lda #$0E
    sta $2001
    lda $5204
    lda #$80
    sta $5204
    cli

frame:
    jsr birth
    jsr stars
    jsr text
    ldx now+1
    cpx #$20
    bcs :+
    inc now
    bne :+
    inc now+1
:   ldx old
    inx
    cpx #LIFE
    bne :+
    ldx #0
:   stx old
    ldx slot
    inx
    cpx #LOOP
    bne :+
    ldx #0
:   stx slot
    jsr read_pad
    and #$10
    beq @rest
    sei                             ; as with the button of the console
    lda #0
    sta $5204
    jmp ($FFFC)
@rest:                              ; what is left of the frame is for the text
    lda seen
    cmp frames
    bne :+
    jsr next_row
    jmp @rest
:   inc seen
    jmp frame

; A star of this frame, or none
birth:
    ldx old
    lda #0
    sta star_s,x
    lda now
    cmp #<RAMP
    lda now+1
    sbc #>RAMP
    bcs :+
    lda rate
    adc #FASTER
    sta rate
    bcc @add
    inc rate+1
    clc
@add:
    lda part
    adc rate
    sta part
    lda part+1
    adc rate+1
    sta part+1
    bcs @yes
    rts
:   lda now
    cmp #<FULL
    lda now+1
    sbc #>FULL
    bcc @yes
    lda now
    cmp #<NONE
    lda now+1
    sbc #>NONE
    bcc @no
    lda now
    cmp #<HALF
    lda now+1
    sbc #>HALF
    bcs @no
    lda now
    lsr
    bcs @yes
@no:
    rts
@yes:
    jsr random
    sta star_x,x
    jsr random
    sta star_y,x
    jsr random
    lsr
    lda #$7F
    adc #0
    sta star_s,x
    rts

random:
    ldy #8
    lda seed
:   asl
    rol seed+1
    bcc :+
    eor #$2D
:   dey
    bne :--
    sta seed
    rts

; The steps of a star, from `n` on, in the pictures from `p` on. wide = the products are for 7 bits and not 8
.macro WALK wide
    .local step, skip, same, out
step:
    ldy n
    lda sy
    sta $5205
    lda way_y,y
    sta $5206
.if wide
    lda $5205
    asl
    lda $5206
    rol
    bcs out
    tax
.else
    ldx $5206
.endif
    cpx #88
    bcs out
    lda sx
    sta $5205
    lda way_x,y
    sta $5206
.if wide
    lda $5205
    asl
    lda $5206
    rol
    bcs out
.else
    lda $5206
.endif
    bmi out
    eor side
    sta place
    lda y_bank,x
    sta bank8                       ; before the bank itself: the IRQ puts this one back
    sta $5114
    lda y_dot,x
    ora way_light,y
    sta dot
    lda y_high,x
    ldx place
    ora x_high,x
    sta to+1
    lda x_low,x
    sta to
    lda x_dot,x
    ora dot
    ldy p
    cmp (to),y
    bcc skip
    sta (to),y
skip:
    iny
    cpy #LOOP
    bne same
    ldy #0
same:
    sty p
    inc n
    dec left
    beq out
    jmp step
out:
.endmacro

; The four stars that begin a quarter of their way now
stars:
    lda #0
    sta k
    sta n
    lda old
    sta place
s_star:
    ldx place
    lda star_s,x
    bne :+
    jmp s_next
:
    sta side
    lda star_x,x
    sta sx
    lda star_y,x
    sta sy
    lda slot
    sta p
    lda #PART
    sta left
    lda n
    pha
    lda place
    pha
    lda k
    cmp #2
    bcs s_far
    WALK 0
    jmp s_done
s_far:
    beq s_walk
    asl sx                          ; the last quarter: only those near the middle are still there
    bcs :+
    asl sy
    bcc s_walk
:   jmp s_done
s_walk:
    WALK 1
s_done:
    pla
    sta place
    pla
    sta n
s_next:
    lda n
    clc
    adc #PART
    sta n
    lda place
    sec
    sbc #PART
    bcs :+
    adc #LIFE
:   sta place
    inc k
    lda k
    cmp #4
    beq :+
    jmp s_star
:   rts

; The moves of the text, and the light at the beginning
text:
    lda now+1
    bne @moves
    ldx #FADE
:   cmp now                         ; A = the frame of each step
    beq @light
    clc
    adc #FADE_STEP
    dex
    bpl :-
    rts
@light:
    txa                             ; 4 = black
    eor #$FF
    clc
    adc #FADE + 1
    asl
    asl
    tay
    ldx #0
:   lda fades,y
    sta pal,x
    iny
    inx
    cpx #4
    bne :-
    stx pal_go
@out:
    rts
@moves:
    lda ready
    bne @out
    lda row
    cmp #WROWS
    bne @out
    lda moving
    bne @next
    ldx event
    cpx #4
    beq @out
    lda now                         ; some frames before
    clc
    adc #6
    sta dot
    lda now+1
    adc #0
    sta place
    lda dot
    cmp rise_lo,x
    lda place
    sbc rise_hi,x
    bcc @out
    lda rise_lo,x
    sta flip
    lda rise_hi,x
    sta flip+1
    lda #0
    sta turn
    inc moving
    bne @make
@next:
    lda step
    beq @end
    cmp #STEPS
    beq @end
@go_on:
    ldx turn
    lda waits,x
    clc
    adc flip
    sta flip
    bcc :+
    inc flip+1
:   inx
    cpx #3
    bne :+
    ldx #0
:   stx turn
@make:
    lda event
    lsr
    bcs :+
    inc step
    bcc @step
:   dec step
@step:
    lda step                        ; first row with text, and the tables with or without 4 lines
    lsr
    adc #0
    eor #$FF
    clc
    adc #WROWS + 1
    sta first
    lda step
    lsr
    lda event
    and #2
    rol                             ; 0, 1, 4, 5
    tax
    lda sets,x
    sta source
    lda #0
    sta row
    lda #<new_banks
    sta at
    lda #>new_banks
    sta at+1
    ldx #<COPY_B
    ldy #>COPY_B
    lda copy
    beq :+
    ldx #<COPY_A
    ldy #>COPY_A
:   stx to_row
    sty to_row+1
    rts
@end:
    lda #0
    sta moving
    inc event
    rts
sets:
    .byte 0, 13, 0, 0, 26, 39

; A row of the next step
next_row:
    lda row
    cmp #WROWS
    beq @out
    ldy to_row
    sty to
    ldy to_row+1
    sty to+1
    ldy #52
    sec
    sbc first
    bcc :+
    adc source                      ; carry set: 1 more, taken away here
    tay
    dey
:   lda row
    clc
    adc #WINDOW
    tax
    tya
    jsr make_row
    lda to_row
    clc
    adc #WAY
    sta to_row
    bcc :+
    inc to_row+1
:   lda at
    clc
    adc #32
    sta at
    bcc :+
    inc at+1
:   inc row
    lda row
    cmp #WROWS
    bne @out
    sta ready
@out:
    rts
