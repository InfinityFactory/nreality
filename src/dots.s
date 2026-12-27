; Part 11, DOTS: the 512 balls
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; All the balls of the original and half of their shadows, 15 pictures per second. A ball stays at its radius and angle,
; so its place and its depth come from a table (48 radii, made at the start in 3 banks of PRG-RAM), and
; its height is a parabola from a table; the MMC5 multiplies height and depth. Only when gravity goes away
; each ball has a height and a speed. A square of the screen has a tile with up to 5 or 6 balls:
; a table says which tile follows when one is added (tools/dots.py). ExRAM never changes, so
; a picture is only 800 names: the IRQ under the picture sends them in 3 frames to the hidden name table.
.export dots
.import wait, pal, music_tick
.importzp frames, vjob, vnext, bank8, irqv, gstep, pal_go, ctrl, ctrl_now, scrollx, morder, mrow, mplay

DOTS_BANK = $80 | 109               ; where cfg/mmc5.cfg puts this code
DATA  = $80 | 110                   ; tables, launches and the code that runs in RAM
STATE = 3                           ; bank of PRG-RAM with the pictures and the balls, at $8000. 0-2 are the tables of the places
CHR   = 32
UNDER = 225                         ; the line under the picture
START = 111                         ; frames before the first picture: the fade of the original
FREE  = 1920                        ; gravity goes away
LAST_LAUNCH = 2359

BUF   = $8000                       ; two pictures, $400 bytes each
S_T   = $8800                       ; time of the apex. Free: low byte of the speed
S_H   = $8A00                       ; height
S_A   = $8C00                       ; angle
S_R   = $8E00                       ; page of the table for the radius
S_B   = $9000                       ; and its bank
S_Y   = $9200                       ; free: low byte of the height
S_V   = $9400                       ; and high byte of the speed
T_K   = $9600                       ; by depth: scale and first line
T_TOP = $9700
T_HI  = $9800                       ; by line: page of the square in each picture
T_LO  = $9A00                       ; low byte of its address
T_POS = $9B00                       ; page of AFTER
T_COL = $9C00                       ; by place in the line: column, place in the square
T_X   = $9C80
S_LO  = $9D00                       ; the same for shadows, by depth
S_HI  = $9E00
S_POS = $8700                       ; behind the pictures there is room
T_X6  = $8380

.segment "ZP11": zeropage
clock:   .res 2                     ; frames
due:     .res 2                     ; when the next picture is seen
made:    .res 1                     ; pictures drawn and sent
sent:    .res 1
stage:   .res 1                     ; thirds of the picture that were sent
num:     .res 2                     ; its number, for the tests
frame:   .res 2                     ; of the demo
part:    .res 2                     ; and what is left of it
goal:    .res 2
buf:     .res 1                     ; page of the picture that is drawn
stay:    .res 1                     ; frames for a picture, and for each of the two
stays:   .res 2
change:  .res 1
lit:     .res 1                     ; steps of the floor that appears
free:    .res 1
pull:    .res 1
fade:    .res 1
wait239: .res 1                     ; the IRQ of the music is still to come
p:       .res 2
p1:      .res 2
p2:      .res 2
n:       .res 2
xx:      .res 1                     ; place of a ball in its line
d:       .res 1
ball:    .res 1
c:       .res 1
q:       .res 2
w:       .res 2
slot:    .res 1
turn:    .res 2
ang:     .res 2                     ; of the next launch; without gravity of no use there
r2:      .res 1
sign:    .res 1

.segment "TILES2C"
    .incbin "build/dots.chr"

.segment "DOTDAT"
d_rx:    .incbin "build/dots.dat", 0, 256
d_k:     .incbin "build/dots.dat", 256, 256
d_top:   .incbin "build/dots.dat", 512, 256
d_shade: .incbin "build/dots.dat", 768, 256
d_sin:   .incbin "build/dots.dat", 1024, 320
run1:    .incbin "build/dots.dat", 1344, 1500 ; radius, angle, height: 500 each
run1_t:  .incbin "build/dots.dat", 2844, 64
run3:    .incbin "build/dots.dat", 2908, 800
run4:    .incbin "build/dots.dat", 3708, 1980
turns:   .incbin "build/dots.dat", 5688         ; angles, then 16 colours for each step: the floor that appears, the end

; ---------------- the code that runs in RAM ----------------
; The place on the screen of the ball X. C = 0, its height is in $5205. The operand at `rot` is the turn - 1
.macro PLACE shadow, r_op, b_op, a_op, rot, hi_op, sh_op
    .local skip
r_op: ldy S_R,x
    sty p1+1
    iny
    sty p2+1
b_op: lda S_B,x
    sta $5113
a_op: lda S_A,x
rot: sbc #0
    stx ball
    tay
    lda (p1),y
    tax                             ; X = place in the line
    lda (p2),y
    tay                             ; Y = depth
.if shadow
sh_op: lda S_HI,y
    sta p+1
    lda S_POS,y
    sta n+1
    lda S_LO,y
    ora T_COL,x
    sty d
    sta c
    tay
    lda (p),y
    cmp #64                         ; less than this: only shadows
    bcs skip
    ora T_X6,x
    tay
    lda (n),y
    ldy c
    sta (p),y
skip:
    ldy d
.endif
    lda T_K,y
    sta $5206
    lda $5206
    clc
    adc T_TOP,y
    tay                             ; Y = line
hi_op: lda T_HI,y
    sta p+1
    lda T_POS,y
    ora T_X,x
    sta n+1
    lda T_LO,y
    ora T_COL,x
    tay
    lda (p),y
    sty c
    tay
    lda (n),y
    ldy c
    sta (p),y
    ldx ball
.endmacro

.segment "DOTRUN"
sender:                             ; 256 names
    .repeat 16, i
    lda BUF+i,x
    sta $2007
    .endrep
    txa
    clc
    adc #16
    tax
    bne sender
    rts
SENDER_SIZE = * - sender

; While there is gravity
.macro HEIGHT redo, done, t_op, s_op, h_op, h2, s2, s3, h3
redo:
t_op: lda #0
    sec
s_op: sbc S_T,x
    tay
    lda FALL,y
    clc
h_op: adc S_H,x
    bcc done
h2: ldy S_H,x                       ; it bounces: the next parabola
s2: lda S_T,x
    clc
    adc LATER,y
s3: sta S_T,x
    lda UP,y
h3: sta S_H,x
    jmp redo
done:
    sta $5205
.endmacro
heavy:                              ; X = 255
    HEIGHT h_a, h_b, t1, o1, o2, o3, o4, o5, o6
    PLACE 0, o7, o8, o9, a1, i1, i2
    dex
    HEIGHT h_c, h_d, t2, o10, o11, o12, o13, o14, o15
    PLACE 1, o16, o17, o18, a2, i3, i4
    dex
    cpx #$FF
    beq :+
    jmp heavy
:   rts

.segment "DOTRUNB"
    .res SENDER_SIZE                ; the same code stays there
; Without gravity, or with a weak one
.macro SPEEDS g_op, v1, v2, v3, l1, l2, l3, h1, v4, h2, v5, v6
    .local ok, high, lost, store, keep
    jmp ok                          ; the rare cases first
lost:
    jsr rest
    beq store
high:
v4: ldy S_V,x
    bmi store
    jsr bounce
    lda #$FF
    bne store
ok:
v1: lda S_T,x
    clc
g_op: adc #0
v2: sta S_T,x
    bcc keep
v3: inc S_V,x
keep:
l1: lda S_Y,x
    clc
l3: adc S_T,x
l2: sta S_Y,x
h1: lda S_H,x
v5: adc S_V,x
    bcs high
v6: ldy S_V,x
    bmi lost
store:
h2: sta S_H,x
    sta $5205
    clc
.endmacro
light:
    SPEEDS g1, b1, b2, b3, b4, b5, b6, b7, b8, b9, b10, b35
    PLACE 0, b11, b12, b13, a3, i5, i6
    dex
    SPEEDS g2, b14, b15, b16, b17, b18, b19, b20, b21, b22, b23, b36
    PLACE 1, b24, b25, b26, a4, i7, i8
    dex
    cpx #$FF
    beq :+
    jmp light
:   rts
rest:                               ; over the top: it stays there
    lda #0
b27: sta S_T,x
b28: sta S_Y,x
b29: sta S_V,x
    rts
bounce:                             ; speed * -13/16
b30: lda S_T,x
    sta w
b31: lda S_V,x
    sta w+1
    lsr
    sta ang+1
    lda w
    ror
    lsr ang+1
    ror
    sta ang                           ; v / 4
    lda ang+1
    lsr
    sta turn+1
    lda ang
    ror
    lsr turn+1
    ror
    sta turn                        ; v / 16
    lda ang                           ; v / 4 - v / 16 - v
    sec
    sbc turn
    sta ang
    lda ang+1
    sbc turn+1
    sta ang+1
    lda ang
    sec
    sbc w
b32: sta S_T,x
    lda ang+1
    sbc w+1
b33: sta S_V,x
    lda #$FF
b34: sta S_Y,x
    rts

.code
dots:
    lda #DOTS_BANK
    sta $5115
    jsr main
    lda #$80 | 125                  ; the usual data
    sta $5115
    rts

.segment "DOTS"
AFTER:   .incbin "build/dots.nxt", 0, 4096      ; [place][tile]: the tile with a ball more
AFTER_S: .incbin "build/dots.nxt", 4096, 1024   ; [line in the square][column, tile]: with a shadow more
FALL:    .incbin "build/dots.nxt", 5120, 256
UP:      .incbin "build/dots.nxt", 5376, 256
LATER:   .incbin "build/dots.nxt", 5632, 256
.include "build/dots.inc"
dawn    = turns + PICTURES
fade_to = dawn + 16*DAWNS

; ---------------- the IRQ ----------------
irq:
    pha
    txa
    pha
    tya
    pha
    bit $5204
    lda wait239
    beq :+
    jmp @music
:   ldx stage
    bne @send
    lda pal_go                      ; between two pictures: the colours
    beq @new
    jsr video_off
    ldx #2                          ; to the vblank
    ldy #125
    jsr delay
    jsr load_pal
    jmp @on
@new:
    lda sent                        ; is there one, and is it time?
    cmp made
    beq @no
    lda clock
    cmp due
    lda clock+1
    sbc due+1
    bmi @no
    jmp @send
@no:                                ; nothing: only the music, at the end of the frame as always
    lda #239
    sta $5203
    sta wait239
    jmp @out
@music:
    lda #UNDER
    sta $5203
    lda #0
    sta wait239
    ldx #1
    ldy #60
    jsr delay
    jmp @tick
@send:
    jsr video_off
    lda #STATE
    sta $5114
    lda ctrl
    and #1
    eor #1
    asl
    asl
    ora #$20
    clc
    adc stage
    sta $2006
    lda #$60
    sta $2006
    lda sent
    and #1
    asl
    asl
    adc #>BUF
    adc stage
    jsr third
    inc stage
    lda stage
    cmp #3
    bcc @on
    ldx #0                          ; the last 32
    lda sent
    lsr
    bcs @odd
:   lda BUF+$300,x
    sta $2007
    inx
    cpx #32
    bne :-
    beq :++
@odd:
:   lda BUF+$700,x
    sta $2007
    inx
    cpx #32
    bne :-
:    lda #0
    sta stage
    jsr pal_end
    lda ctrl                        ; seen from the next frame
    eor #1
    sta ctrl
    inc sent
    inc num
    bne :+
    inc num+1
:   lda num
    sta gstep
    lda num+1
    sta gstep+1
    lda sent                        ; one more now, so this is the other
    and #1
    eor #1
    tax
    lda due
    clc
    adc stays,x
    sta due
    bcc :+
    inc due+1
:   ldx fade                        ; new colours with this picture
    lda fade_at,x
    cmp num
    lda fade_at+1,x
    sbc num+1
    bcs @on
    lda #DATA                       ; the tick puts the other bank back
    sta $5114
    txa
    asl
    asl
    asl
    tax
    ldy #0
:   lda fade_to,x
    sta pal,y
    inx
    iny
    cpy #16
    bne :-
    inc fade
    inc fade
    inc pal_go
@on:
    lda ctrl
    sta $2000
    lda #0
    sta $2005
    sta $2005
    lda #$0E
    sta $2001
@tick:
    inc clock
    bne :+
    inc clock+1
:   jsr music_tick
    lda bank8
    sta $5114
    inc frames
@out:
    pla
    tay
    pla
    tax
    pla
    rti

third:                              ; A = page of the names to send
    .repeat 16, i
    sta sender + 6*i + 2
    .endrep
    ldx #0
    jmp sender
video_off:
    lda #6                          ; the bits of the left edge stay: jsnes looks at them later
    sta $2001
    bit $2002
    rts
delay:
:   dey
    bne :-
    dex
    bne :-
    rts
load_pal:
    lda #$3F
    sta $2006
    ldx #0
    stx $2006
    stx pal_go
:   lda pal,x
    sta $2007
    inx
    cpx #16
    bne :-
pal_end:                            ; the address goes away from the palette
    lda #0
    sta $2006
    sta $2006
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

; ---------------- the start ----------------
main:                               ; the screen is black
    ldx #0
    stx vnext
    stx vjob
    stx gstep
    stx gstep+1
    stx scrollx
    txa
    ldx #$8F
:   sta $6F,x
    dex
    bne :-
    sta $FF
    lda #DATA
    sta bank8
    sta $5114
    jsr wait                        ; to the vblank. From now on no NMI
    lda #6
    sta $2001
    lda ctrl
    and #1
    sta ctrl
    sta $2000
    lda #2                          ; page of 256K of the tiles
    sta $5130
    sta $5104
    ldx #0                          ; bank and palette of each row
    stx w
    lda #$5C
    sta w+1
@ex:
    lda look,x
    ldy #31
:   sta (w),y
    dey
    bpl :-
    lda w
    clc
    adc #32
    sta w
    bcc :+
    inc w+1
:   inx
    cpx #32
    bne @ex
    lda #1
    sta $5104
    lda #$20
    sta $2006
    ldx #0
    stx $2006
    txa
    ldy #8
:   sta $2007
    inx
    bne :-
    dey
    bne :-
    jsr pal_end
    lda #<irq
    sta irqv
    lda #>irq
    sta irqv+1
    lda #<START
    sta due
    lda #UNDER
    sta $5203
    bit $5204
    lda #$80
    sta $5204
    ldx #4                          ; until the first IRQ
    ldy #0
    jsr delay
    lda ctrl
    sta $2000
    lda #0
    sta $2005
    sta $2005
    lda #$0E
    sta $2001
    ldx #$4B
    ldy #60
    jsr until
    sei
    lda #0
    sta clock
    sta clock+1
    cli
    lda #4
    sta stay
    jsr tables
    jsr heavy_code
@picture:
    ldx lit
    cpx #DAWNS
    bcs :+
    lda clock                       ; the floor appears
    cmp dawn_at,x
    bcc :+
    inc lit
    jsr colours
:   lda made                        ; is there a place?
    sec
    sbc sent
    cmp #2
    bcs @picture
    jsr one
    inc made
    inc part
    bne :+
    inc part+1
:   lda part
    cmp #<PICTURES
    bne @picture
    lda part+1
    cmp #>PICTURES
    bne @picture
:   lda sent
    cmp made
    bne :-
    lda due                         ; the last has its time too: a picture is seen 3 frames after it is sent
    clc
    adc #3
    sta due
    bcc :+
    inc due+1
:   lda clock
    cmp due
    lda clock+1
    sbc due+1
    bmi :-
:   lda pal_go
    bne :-
    sei
    lda #0
    sta $5204
    sta $5113
    sta gstep
    sta gstep+1
    lda ctrl                        ; the NMI again
    ora #$80
    sta ctrl
    sta ctrl_now
    bit $2002
    sta $2000
    jmp wait

colours:                            ; X = step
    lda #DATA
    sta bank8                       ; for the music, first
    sta $5114
    txa
    asl
    asl
    asl
    asl
    tax
    ldy #0
:   lda dawn,x
    sta pal,y
    inx
    iny
    cpy #16
    bne :-
    lda #STATE
    sta bank8
    sta $5114
    inc pal_go
    rts

; Tables of the places: for each radius and angle the place in the line and the depth
radii: .byte 0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32
    .byte 34,36,38,40,42,45,48,50,52,55,57,62,67,72,75
tables:
    ldx #47
@radius:
    stx slot
    txa
    lsr
    lsr
    lsr
    lsr
    sta $5113
    lda radius_page,x
    sta p1+1
    ora #1
    sta p2+1
    lda radii,x
    sta p
    asl
    sta r2
    ldy #0
@angle:
    lda p                           ; depth = 141 + r * sine
    sta $5205
    lda d_sin,y
    sta $5206
    lda $5205
    asl                             ; half up
    lda $5206
    adc #0
    cpy #128
    bcs :+
    adc #141
    bne :++
:   eor #$FF
    clc
    adc #142
:   sta (p2),y
    tax
    lda r2                          ; far from the middle
    sta $5205
    lda d_sin+64,y
    sta $5206
    lda $5205
    asl
    lda $5206
    adc #0
    sta $5205
    lda d_rx,x
    sta $5206
    lda $5205
    asl
    lda $5206
    adc #0
    sta w
    tya                             ; the cosine is negative from 64 to 191
    clc
    adc #64
    bmi :+
    clc
    lda w
    adc #64
    jmp :++
:   lda #64
    sec
    sbc w
:   bpl :+
    lda #0                          ; out of the screen
    sta (p2),y
:   sta (p1),y
    iny
    bne @angle
    ldx slot
    dex
    bmi :+
    jmp @radius
:

    ldx #0                          ; the others go to RAM
    stx p
    stx p1
    stx p2
    stx n
    lda #STATE
    sta $5113
:   lda d_k,x
    sta T_K-$2000,x
    lda d_top,x
    sta T_TOP-$2000,x
    lda d_shade,x
    sta S_LO-$2000,x
    inx
    bne :-
    lda #STATE
    sta bank8
    sta $5114
@line:                              ; X = line in steps of 2 dots, 100 and more = square 800, which is not sent
    lda #<800
    ldy #>800
    cpx #100
    bcs :+
    txa
    lsr
    lsr
    lsr
    lsr
    lsr
    tay
    txa
    and #$FC
    asl
    asl
    asl
:   sta T_LO,x
    tya
    ora #>BUF
    sta T_HI,x
    ora #4
    sta T_HI+$100,x
    txa
    and #3
    asl
    asl
    adc #>AFTER
    sta T_POS,x
    inx
    bne @line
    ldx #127
:   txa
    lsr
    lsr
    sta T_COL,x
    txa
    and #3
    sta T_X,x
    lsr
    ror
    ror
    sta T_X6,x
    dex
    bpl :-
    ldx #0                          ; shadows
:   ldy S_LO,x
    lda T_LO,y
    sta S_LO,x
    lda T_HI,y
    sta S_HI,x
    ora #4
    sta S_HI+$100,x
    tya
    and #3
    ora #>AFTER_S
    sta S_POS,x
    inx
    bne :-
    txa                             ; pictures and balls: all fall together in the middle
:   sta BUF,x
    sta BUF+$100,x
    sta BUF+$200,x
    sta BUF+$400,x
    sta BUF+$500,x
    sta BUF+$600,x
    .repeat 14, i
    sta S_T+$100*i,x
    .endrep
    inx
    bne :-
:   lda #41
    sta S_H,x
    sta S_H+$100,x
    lda #$60
    sta S_R,x
    sta S_R+$100,x
    inx
    bne :-
    lda #<run1
    sta q
    lda #>run1
    sta q+1
    rts

heavy_code:
    lda #DATA
    sta bank8                       ; for the music, first
    sta $5114
    ldx #0
:   lda __DOTRUN_LOAD__,x
    sta __DOTRUN_RUN__,x
    lda __DOTRUN_LOAD__+$100,x
    sta __DOTRUN_RUN__+$100,x
    inx
    bne :-
    lda #STATE
    sta bank8
    sta $5114
    rts
light_code:
    lda #DATA
    sta bank8
    sta $5114
    ldx #0
:   lda __DOTRUNB_LOAD__+SENDER_SIZE,x
    sta light,x
    lda __DOTRUNB_LOAD__+SENDER_SIZE+$100,x
    sta light+$100,x
    lda __DOTRUNB_LOAD__+SENDER_SIZE+$200,x
    sta light+$200,x
    inx
    bne :-
    lda #STATE
    sta bank8
    sta $5114
    rts
.import __DOTRUN_LOAD__, __DOTRUN_RUN__, __DOTRUNB_LOAD__

; ---------------- one picture ----------------
rate_lo: .byte <(4*RATE & $FFFF), <(5*RATE & $FFFF)
rate_hi: .byte >(4*RATE & $FFFF), >(5*RATE & $FFFF)
one:
    lda goal                        ; 4.66 or 5.82 frames of the demo later
    clc
    ldx stay
    adc rate_lo-4,x
    sta goal
    lda goal+1
    adc rate_hi-4,x
    sta goal+1
    lda stay
    adc #0
    sta slot
    ldx change                      ; does this picture stay longer?
    lda stay_at,x
    cmp part
    bne :+
    lda stay_at+1,x
    cmp part+1
    bne :+
    inx
    inx
    stx change
    lda stay
    eor #1
    sta stay
:   lda made
    and #1
    tax
    lda stay
    sta stays,x
    lda slot
    ldx part
    bne :+
    ldx part+1
    bne :+
    stx goal                        ; the first is frame 1
    stx goal+1
    lda #1
:   sta slot
@launch:
    inc frame
    bne :+
    inc frame+1
:   jsr launch
    dec slot
    bne @launch
    lda made                        ; an empty picture
    and #1
    asl
    asl
    ora #>BUF
    sta buf
    ldx #31
    lda #0
    ldy buf
    cpy #>BUF
    bne @odd
:   .repeat 25, i
    sta BUF+32*i,x
    .endrep
    dex
    bmi @clean
    jmp :-
@odd:
:   .repeat 25, i
    sta BUF+$400+32*i,x
    .endrep
    dex
    bmi @clean
    jmp :-
@clean:
    lda #DATA
    sta bank8
    sta $5114
    lda part                        ; the angle
    sta w
    lda part+1
    clc
    adc #>turns
    sta w+1
    ldy #<turns
    lda (w),y
    sec
    sbc #1
    sta turn
    lda #STATE
    sta bank8
    sta $5114
    lda frame                       ; how strong is gravity?
    cmp #<FREE
    lda frame+1
    sbc #>FREE
    bcs @light
    lda frame
    sta t1+1
    sta t2+1
    lda turn
    sta a1+1
    sta a2+1
    lda buf
    lsr
    lsr
    and #1
    sta w
    ora #>T_HI
    sta i1+2
    sta i3+2
    lda w
    ora #>S_HI
    sta i4+2
    ldx #$FF
    jsr heavy
    ldx #heavy_n-1
    jsr other_half
    jsr heavy
    ldx #heavy_n-1
    jmp other_half
@light:
    lda free
    bne :+
    inc free
    jsr light_code
    jsr speeds
:   ldx #0
    lda frame+1
    cmp #>1984+1
    bcs @none
    lda frame
    cmp #<1984
    bcs @none
    ldx #PULL
    lda frame+1
    cmp #>1952
    bne @two
    lda frame
    cmp #<1952
    bcs @none
@two:
    ldx #2*PULL
@none:
    stx g1+1
    stx g2+1
    lda turn
    sta a3+1
    sta a4+1
    lda buf
    lsr
    lsr
    and #1
    sta w
    ora #>T_HI
    sta i5+2
    sta i7+2
    lda w
    ora #>S_HI
    sta i8+2
    ldx #$FF
    jsr light
    ldx #light_n-1
    jsr other_half
    jsr light
    ldx #light_n-1
other_half:                         ; the code goes to the other 256 balls, and back
    lda free
    bne @light
:   lda heavy_lo,x
    sta w
    lda heavy_hi,x
    sta w+1
    ldy #2
    lda (w),y
    eor #1
    sta (w),y
    dex
    bpl :-
    rts
@light:
:   lda light_lo,x
    sta w
    lda light_hi,x
    sta w+1
    ldy #2
    lda (w),y
    eor #1
    sta (w),y
    dex
    bpl :-
    rts
.define HEAVY1 o1, o2, o3, o4, o5, o6, o7, o8, o9
.define HEAVY2 o10, o11, o12, o13, o14, o15, o16, o17, o18
heavy_lo: .lobytes HEAVY1, HEAVY2
heavy_n = * - heavy_lo
heavy_hi: .hibytes HEAVY1, HEAVY2
.define LIGHT1 b1, b2, b3, b4, b5, b6, b7, b8, b9, b10, b11, b12, b13, b14, b15, b16, b17
.define LIGHT2 b18, b19, b20, b21, b22, b23, b24, b25, b26, b27, b28, b29, b30, b31, b32, b33, b34, b35, b36
light_lo: .lobytes LIGHT1, LIGHT2
light_n = * - light_lo
light_hi: .hibytes LIGHT1, LIGHT2

; From the parabola to a height and a speed
speeds:
    ldx #0
:   jsr ball1
    jsr ball2
    inx
    bne :-
    rts
.macro TOSPEED off
    .local down, up, floor, done, set
    lda frame
    sec
    sbc S_T+off,x
    tay
    lda FALL,y
    clc
    adc S_H+off,x
    bcs floor
    sta S_H+off,x
    lda #SPEED
    sta $5205
    tya
    cmp #144
    bcs up
    sta $5206
    lda $5205
    sta S_T+off,x
    lda $5206
    sta S_V+off,x
    rts
floor:
    lda #$FF
    sta S_H+off,x
    lda #0
    beq set
up: eor #$FF
    adc #0                          ; C = 1
    sta $5206
    lda #0
    sec
    sbc $5205
    sta S_T+off,x
    lda #0
    sbc $5206
    sta S_V+off,x
    rts
set:
    sta S_T+off,x
    sta S_V+off,x
    rts
.endmacro
ball1: TOSPEED 0
ball2: TOSPEED $100

; ---------------- a ball is launched ----------------
FAR1 = 500
FAR4 = 660
.macro FROM far                     ; the byte that comes `far` after the last
    lda w
    clc
    adc #<(far)
    sta w
    lda w+1
    adc #>(far)
    sta w+1
    lda (w),y
.endmacro
launch:
    lda #DATA
    sta bank8
    sta $5114
    jsr what
    lda #STATE
    sta bank8
    sta $5114
    bcs store
    rts

.segment "DOTDAT"                   ; with the tables
what:                               ; C = 0: nothing more
    lda q
    sta w
    lda q+1
    sta w+1
    ldy #0
    lda frame+1
    cmp #>1700
    bcc @not4
    bne @four
    lda frame
    cmp #<1700
    bcs @four
    lda frame+1
@not4:
    cmp #>900
    bcc @not3
    bne :+
    lda frame
    cmp #<900
    bcc @not3
:   jmp @three
@not3:
    lda frame+1
    beq @one
    cmp #>500
    bne :+
    lda frame
    cmp #<500
    bcc @one
:   jmp @two
@one:
    lda (w),y
    sta d
    FROM FAR1
    sta c
    FROM FAR1
    sta xx
    ldx #$FF
    lda frame+1
    bne :+
    ldy frame
    cpy #65
    bcs :+
    ldx run1_t-1,y
:   jmp @store
@four:
    lda frame+1
    cmp #>(LAST_LAUNCH+1)
    bcc :+
    lda frame
    cmp #<(LAST_LAUNCH+1)
    bcc :+
    clc
    rts
:   lda q                           ; the first?
    cmp #<(run3+800)
    bne :+
    lda q+1
    cmp #>(run3+800)
    bne :+
    lda #<run4
    sta q
    sta w
    lda #>run4
    sta q+1
    sta w+1
:   lda (w),y
    sta d
    FROM FAR4
    sta c
    FROM FAR4
    sta xx
    ldx #$FF
    jmp @store
@two:
    lda #<(run3-1)                  ; for the next
    sta q
    lda #>(run3-1)
    sta q+1
    lda #42
    sta d
    lda #135
    sta xx
    ldx #86
    lda #15
    bne @turn
@three:
    lda frame                       ; frame 900
    cmp #<900
    bne :+
    lda frame+1
    cmp #>900
    bne :+
    lda #<(66*400 & 1023)
    sta ang
    lda #>(66*400 & 1023)
    sta ang+1
:       lda (w),y
    and #$7F
    sta d
    lda (w),y
    and #$80
    sta c
    lda #137
    sta xx
    ldx #99
    lda #66
@turn:                              ; the angle, in 1024ths
    pha
    lda ang+1
    lsr
    lda ang
    ror
    sta w                           ; bits 1-8 of 10
    lda ang+1
    lsr
    lsr
    lda w
    ror
    ldy frame+1
    cpy #>900
    beq :+
    bcs @sign
    bcc @plain
:   ldy frame
    cpy #<900
    bcc @plain
@sign:
    eor c
@plain:
    sta c
    pla
    clc
    adc ang
    sta ang
    lda ang+1
    adc #0
    and #3
    sta ang+1
@store:                             ; d, c, xx, X = radius, angle, height, time
    inc q
    bne :+
    inc q+1
:   sec
    rts

.segment "DOTS"
store:
    lda free
    beq :+
    lda #0
    beq @t
:   txa
    clc
    adc frame
@t: sta p1
    lda #0
    sta w
    lda frame+1
    and #1
    ora #>S_T
    sta w+1
    ldy frame
    lda p1
    sta (w),y
    jsr @page
    lda xx
    sta (w),y
    jsr @page
    lda c
    sta (w),y
    jsr @page
    ldx d
    lda radius_page,x
    sta (w),y
    jsr @page
    lda d
    lsr
    lsr
    lsr
    lsr
    sta (w),y
    lda free
    beq :+
    jsr @page
    lda #0
    sta (w),y
    jsr @page
    lda #0
    sta (w),y
:   lda #0
    sta p1
    rts
@page:
    inc w+1
    inc w+1
    rts
