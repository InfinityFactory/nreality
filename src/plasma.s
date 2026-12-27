; Part 10, PLZPART: the plasma and the cube
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; Both are drawn by the CPU for squares of 8x8, each with a dithered slope: 24 levels, 8 slopes to the
; right and 8 downwards, 4 palettes (tools/plasma.py). The plasma finds the waves of the original in
; 32x20 squares, 15 pictures per second. The cube has up to 32x28, 7 to 20 pictures per second: first
; the edges, square by square, then the faces, then the squares that the edges cut (tools/cube.py). At the
; border of the cube these are tiles with black. Between two faces the background has one of them and
; sprites with its shades cover it with the other. In a square with more edges black sprites cut again.
; No NMI: an IRQ under the picture sends half of the names to the hidden name table in each of two
; frames, then another one copies the ExRAM bytes behind the beam. There are two pictures, one
; for each bank of PRG-RAM, so the CPU goes on with the next while one is sent. The code that takes most of the time
; is made in the same RAM: a copy for each column of the plasma, the loops that send, the line of the cube.
.export plasma
.import wait, pal, music_tick
.importzp frames, vjob, vnext, bank8, irqv, gstep, pal_go, ctrl, ctrl_now, scrollx, morder, mrow, mplay

PLASMA_BANK = $80 | 105             ; where cfg/mmc5.cfg puts this code
DATA  = $80 | 106                   ; the tables of the plasma
WAY   = $80 | 107                   ; and the pictures of the cube, 2 banks
YS    = 7                           ; the first row of the name tables is out of the screen
UNDER = 232 - YS                    ; the line under the picture
BEHIND_PLASMA = 180                 ; from here the ExRAM bytes can be copied: no row comes before the beam,
BEHIND_CUBE   = 161                 ; and the last one is there before the vblank
COLS  = 33                          ; of the plasma. The first is out of the screen, as the first row
GROUP = 84                          ; the plasma has 4 columns together: 21 rows of 4 bytes
NAME4 = $6000
ATTR4 = $6300
NAME  = $6000                       ; the cube, 28 rows of 32
ATTR  = $6400
COLOR = $6380                       ; palettes of the cube
RUN   = $6800                       ; code
SENDS = $7400                       ; loops that send, SEND_SIZE bytes each
SEND_SIZE = 212
LUM   = $7E00                       ; brightness and hue of this plasma
HUE   = $7F00
LOWC  = $7E00                       ; the cube: first and last column of each face in a row
HIGHC = $7E80
EL    = $7F00                       ; edges: the face on the left and on the right, direction, special squares at the start (3 between two faces: no sprites)
ER    = $7F10
ET    = $7F20
EF    = $7F30
HLO   = $7000                       ; squares cut by the edges: address, distance, edge (+ $80: special)
HHI   = $7100
HS    = $7200
HE    = $7300
OAMS  = $0400                       ; sprites of the two pictures: black ones from the start, those of a face from the end
THIN  = 48                          ; as in tools/cube.py

.segment "ZP10": zeropage
clock:   .res 2                     ; frames
made:    .res 1                     ; pictures drawn and sent
sent:    .res 1
stage:   .res 1                     ; of the picture that is being sent. 3 = the picture that falls comes, 4 = only music
due:     .res 4                     ; when each of the two is sent
step2:   .res 4                     ; its number, for the tests
cubic:   .res 1                     ; 2 = the cube
drop:    .res 1                     ; not 0 = it falls
fallen:  .res 1
sy:      .res 1
draw_b:  .res 1                     ; bank of PRG-RAM of the CPU
t_irq:   .res 1
fade_row: .res 1                    ; palettes: the last, how many to come, frames for each
fade_n:  .res 1
fade_len: .res 1
fade_t:  .res 1
at:      .res 2                     ; when the next picture is due
num:     .res 2
p1:      .res 2
p2:      .res 2
t:       .res 1
h:       .res 1
r:       .res 1
c:       .res 1
scene:   .res 1
phase:   .res 24
way:     .res 2                     ; the cube
nf:      .res 1
ne:      .res 1
nn:      .res 1
fc:      .res 1                     ; face
bend:    .res 2
u0:      .res 2
v0:      .res 2
uy:      .res 2
vy:      .res 2
ux:      .res 2
vx:      .res 2
uxy:     .res 1
vxy:     .res 1
u:       .res 2
v:       .res 2
s:       .res 1
last:    .res 1
idx:     .res 1
hits:    .res 1
tcol:    .res 4
up:      .res 34
show:    .res 1                     ; $2001: no sprites, sprites
limit:   .res 1                     ; of the edge between two faces that is too flat for sprites

ea    = u0                          ; walk along an edge
eb    = u0+1
half  = v0
turn  = v0+1
left  = uy
idl   = uy+1
idr   = vy
steps = vy+1
inner = ux                          ; $80: sprites draw it
from  = ux+1                        ; its first square, how many are special
starts = vx
ends  = vx+1
tile  = u0                          ; squares cut: of a sprite, or of an edge without them
attrs = u0+1
p3    = v0                          ; the square beside
ink   = uy
inkp  = uy+1
beside = vy                         ; how far it is
own   = ux                          ; palette of the face, and its first bank
near  = ux+1
front = vx                          ; places of the next sprites
back  = vx+1
oam   = u
under = v                           ; tile of the background
flip  = v+1                         ; $87: the face is on the left
color = uxy

.segment "TILES3C"
    .incbin "build/plasma.chr"
    .incbin "build/cube.chr", 0, $4000
.segment "TILES3F"
    .incbin "build/cube.chr", $4000

.segment "PLZDAT"
P:    .incbin "build/plasma.dat", 0, 512
LUMS: .incbin "build/plasma.dat", 512, 768
HUES: .incbin "build/plasma.dat", 1280, 768
NIB:  .incbin "build/plasma.dat", 2048, 256
.include "build/plasma.inc"
falls: .incbin "build/plasma.dat", 2304 + 2*WAVE + 19*16, 55
W1:   .incbin "build/plasma.dat", 2304, WAVE
W2:   .incbin "build/plasma.dat", 2304 + WAVE, WAVE
fades: .incbin "build/plasma.dat", 2304 + 2*WAVE, 19*16
.assert (<P | <NIB) = 0, error

.segment "PLASMA"
QX:   .incbin "build/plasma.sel", 0, 256
QY:   .incbin "build/plasma.sel", 256, 256      ; for the difference - 1
LOW:  .incbin "build/plasma.sel", 512, 256
BANK: .incbin "build/plasma.sel", 768, 256
TURN: .incbin "build/cube.dat", 0, 256
GLOW: .incbin "build/cube.dat", 256, 256
DOWN: .incbin "build/cube.dat", 512, 256        ; for the difference - 1
OFF:  .incbin "build/cube.dat", 768, 256
AS:   .incbin "build/cube.dat", 1024, 256
BS:   .incbin "build/cube.dat", 1280, 256
BEND: .incbin "build/cube.dat", 1536, 384
SHADE: .incbin "build/cube.dat", 1920, 24
INK:  .incbin "build/cube.dat", 1944, 24        ; tile and palette of a sprite
INKP: .incbin "build/cube.dat", 1968, 24
lights: .incbin "build/cube.dat", 1992, 72
tail:
    .incbin "build/cube.way", $4000

.code
plasma:
    lda #PLASMA_BANK
    sta $5115
    jsr main
    lda #$80 | 125                  ; the usual data
    sta $5115
    rts

.segment "PLASMA"
; ---------------- the IRQ ----------------
.macro SENDER n
    jsr SENDS + (n)*SEND_SIZE
.endmacro
irq:
    pha
    txa
    pha
    tya
    pha
    bit $5204
    ldx stage
    beq @new
    dex
    beq @second
    dex
    bne :+
    jmp copy
:   dex
    bne @late
    lda #$0E                        ; the picture that falls comes
    sta $2001
    stx stage
    lda #UNDER
    sta $5203
    jmp leave
@second:
    jsr video_off                   ; in the middle of a line without sprites: elsewhere a real NES damages them
    ldy cubic
    iny
    jsr names
    inc stage
    lda #BEHIND_PLASMA
    ldx cubic
    beq :+
    lda #BEHIND_CUBE
:   sta $5203
    jmp on
@new:
    lda drop
    beq :+
    jmp falling
:   lda sent
    cmp made
    beq @idle
    and #1                          ; is it time?
    tax
    lda clock
    cmp due,x
    lda clock+1
    sbc due+2,x
    bmi @idle
    ldx #15                         ; the middle of the next line, as above
:   dex
    bne :-
    jsr video_off
    ldy cubic
    jsr names
    inc stage
    jmp on
@idle:                              ; the music after the picture, as in the other frames
    lda #239
    sta $5203
    lda #4
    sta stage
    jmp leave
@late:
    lda #UNDER
    sta $5203
    lda #0
    sta stage
    ldx #1
    ldy #60
    jsr delay
    lda pal_go
    beq tick
    jsr video_off
    jsr load_pal
on: lda show
on_a:                               ; before the first line of the next frame, which takes the scroll
    pha
    lda ctrl
    sta $2000
    lda #0
    sta $2005
    lda sy
    sta $2005
    pla
    sta $2001
tick:
    inc clock
    bne :+
    inc clock+1
:   jsr music_tick
    lda bank8
    sta $5114
    inc frames
    jsr fading
    jsr cue
leave:
    pla
    tay
    pla
    tax
    pla
    rti

video_off:
    lda #6                          ; the bits of the left edge stay: jsnes looks at them later
    sta $2001
    bit $2002
    rts
delay:                              ; to the vblank: $2002 could miss it
:   dey
    bne :-
    dex
    bne :-
    rts
load_pal:
    lda #$3F
    sta $2006
    lda #0
    sta $2006
    sta pal_go
    tax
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

; The ExRAM bytes, behind the beam. Then the picture is seen
copy:
    lda sent
    and #1
    sta $5113
    ldx #0
    lda cubic
    beq :+
    stx t_irq
    SENDER 5
    SENDER 6
    SENDER 7
    lda #128
    sta t_irq
    SENDER 8
    jmp @there
:   ldx #4
    ldy #0
    lda #36
    sta t_irq
    SENDER 9
    lda #68
    sta t_irq
    SENDER 10
    lda #84
    sta t_irq
    SENDER 11
@there:
    ldx #1
    ldy #110
    jsr delay
    jsr video_off
    lda cubic
    bne :+
    lda pal_go
    beq @flip
    jsr load_pal
    jmp @flip
:   lda #$3F
    sta $2006
    ldx #0
    stx $2006
:   lda COLOR,x
    sta $2007
    inx
    cpx #16
    bne :-
    ldx #0                          ; the sprites have the same, and black
:   lda COLOR,x
    sta $2007
    inx
    cpx #12
    bne :-
    lda #$0F
    .repeat 4
        sta $2007
    .endrepeat
    jsr pal_end
    sta $2003
    lda sent
    and #1
    ora #>OAMS
    sta $4014
@flip:
    lda draw_b
    sta $5113
    lda sent
    and #1
    tax
    lda step2,x
    sta gstep
    lda step2+2,x
    sta gstep+1
    lda ctrl
    eor #1
    sta ctrl
    lda #0
    sta stage
    lda #UNDER
    sta $5203
    inc sent
    jmp on

; Half of the names to the hidden name table. Y = 0, 1: the plasma, 2, 3: the cube
names:
    lda sent
    and #1
    sta $5113
    lda ctrl
    and #1
    eor #1
    asl
    asl
    ora half_hi,y
    sta $2006
    lda half_lo,y
    sta $2006
    ldx half_from,y
    lda half_to,y
    sta t_irq
    dey
    bmi @plasma
    beq @plasma
    dey
    bne :+
    SENDER 1
    lda #192
    sta t_irq
    SENDER 2
    jmp @end
:   SENDER 2
    SENDER 3
    lda #128
    sta t_irq
    SENDER 4
    jmp @end
@plasma:
    SENDER 0
@end:
    lda draw_b
    sta $5113
    rts
half_hi: .byte >$20C0, >$2200, >$2020, >$21E0
half_lo: .byte <$20C0, <$2200, <$2020, <$21E0
half_from: .byte 4, 44, 0, 192
half_to: .byte 44, 84, 0, 0

; The picture falls: the background is off until the line where it is now
falling:
    ldx #2
    ldy #120
    jsr delay
    lda #$16                        ; the sprites, none in sight, keep the IRQ going
    sta $2001
    bit $2002
    ldx fallen
    inc fallen
    lda #YS
    sec
    sbc falls,x
    bcs :+
    adc #240
:   sta sy
    cpx #54
    bcs @end
    lda falls,x
    beq @high
    clc
    adc #34
    cmp #UNDER
    bcs @under
    sta $5203
    lda #3
    sta stage
@under:
    lda #$16
    jmp on_a
@high:
    jmp on
@end:                               ; black
    lda #6
    sta $2001
    ldx #15
    lda #$0F
:   sta pal,x
    dex
    bpl :-
    jsr load_pal
    lda #YS
    sta sy
    lda #0
    sta drop
    sta gstep
    sta gstep+1
    sta clock
    sta clock+1
    jmp on

fading:
    lda fade_n
    beq @end
    dec fade_t
    bne @end
    lda fade_len
    sta fade_t
    dec fade_n
    inc fade_row
    lda #0
    sta t_irq
    lda fade_row
    asl
    asl
    asl
    rol t_irq
    asl
    rol t_irq
    tax
    ldy #0
    lda t_irq
    bne @far
:   lda fades,x
    sta pal,y
    inx
    iny
    cpy #16
    bne :-
    inc pal_go
@end:
    rts
@far:
:   lda fades+256,x
    sta pal,y
    inx
    iny
    cpy #16
    bne :-
    inc pal_go
    rts

cue:                                ; does the music make it fall?
    lda cubic
    ora drop
    bne @no
    ldx scene
    cpx #3
    bcs @no
    lda mplay
    beq @bare
    lda morder
    cmp cue_order,x
    bcc @no
    bne @yes
    lda mrow
    cmp #57
    bcc @no
@yes:
    lda #0
    sta fallen
    lda #1
    sta drop
@no:
    rts
@bare:                              ; no music
    lda clock+1
    cmp #2
    bcs @yes
    rts
cue_order: .byte $3F, $41, $42

; ---------------- the start ----------------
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

main:                               ; the screen is white
    lda #6
    sta $2001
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
    lda #YS
    sta sy
    lda #$0E
    sta show
    lda ctrl
    ora #$80
    sta ctrl_now
    jsr wait                        ; to the vblank
    lda ctrl                        ; from now on no NMI
    and #1
    sta ctrl
    sta $2000
    lda #0
    sta $2003
    tax
    lda #$FF                        ; no sprites in sight
:   sta $0200,x
    inx
    bne :-
    lda #2
    sta $4014
    sta $5104
    ldx #0                          ; empty: the last CHR bank
    lda #63
:   sta $5C00,x
    sta $5D00,x
    sta $5E00,x
    sta $5F00,x
    inx
    bne :-
    lda #1
    sta $5104
    lda #$20
    sta $2006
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
    lda #UNDER
    sta $5203
    bit $5204
    lda #$80
    sta $5204
    ldx #8                          ; until the first IRQ
    ldy #0
    jsr delay
    lda #$0E
    jsr first_on
    cli
    lda #1
    jsr make_code
    lda #0
    jsr make_code

    ldx #0
@scene:
    stx scene
    lda scene_row,x
    sta fade_row
    jsr set_scene
    jsr plasma_picture
    lda scene
    bne @after
    ldx #$3E
    ldy #0
    jsr until
    jmp @go
@after:
:   lda drop
    bne :-
@go:
    jsr begin
    ldx scene
    lda scene_len,x
    sta fade_len
    lda #1
    sta fade_t
    lda scene_fades,x
    sta fade_n
@loop:
    jsr advance
    lda at
    clc
    adc #4
    sta at
    bcc :+
    inc at+1
:   jsr free
    bcs @fall
    jsr plasma_picture
    lda drop
    bne @fall
    jsr ready
    jmp @loop
@fall:
:   lda stage
    bne :-
    lda sent                        ; no more pictures of this one
    sta made
    ldx scene
    inx
    cpx #3
    bne @scene
    stx scene
:   lda drop
    bne :-

; ---------------- the cube ----------------
    lda #WAY
    sta bank8
    sta $5114
    lda #0
    sta way
    sta num
    sta num+1
    lda #$80
    sta way+1
    lda #2
    sta cubic
    lda #$1E
    sta show
    lda #3                          ; banks of 1K for the sprites: a quarter of four shades
    sta $5101
    ldx #7
:   txa
    and #3
    tay
    lda sprite_banks,y
    sta $5120,x
    dex
    bpl :-
    lda #1
    jsr set_bank
    jsr copy_line
    lda #0
    jsr set_bank
    jsr copy_line
    lda made
    and #1
    jsr set_bank
    jsr cube_picture
    ldx #$44
    ldy #13
    jsr until
    jsr begin
@next:
    ldy #0
    lda (way),y
    cmp #2
    bcs @draw
    lsr
    bcs @end
    inc bank8                       ; go on in the next bank
    lda #<$8000
    sta way
    lda #>$8000
    sta way+1
    lda bank8
    sta $5114
    cmp #WAY+2
    bcc @next
    lda #<tail
    sta way
    lda #>tail
    sta way+1
    bne @next
@draw:
    jsr free
    jsr cube_picture
    jsr ready
    lda at                          ; the frames that it stays
    clc
    adc last
    sta at
    bcc @next
    inc at+1
    jmp @next
@end:
:   lda sent
    cmp made
    bne :-
    lda clock                       ; the last has its time too
    cmp at
    lda clock+1
    sbc at+1
    bmi :-
    ldx #15                         ; black
    lda #$0F
:   sta pal,x
    dex
    bpl :-
    lda #$0E
    sta show
    inc pal_go
:   lda pal_go
    bne :-
    sei
    lda #0
    sta $5204
    sta $5113
    sta gstep
    sta gstep+1
    bit $2002
    lda ctrl                        ; the NMI again
    ora #$80
    sta ctrl
    sta ctrl_now
    sta $2000
    lda #1
    sta $5101
    jsr wait
    lda #0
    sta $2003
    lda #2
    sta $4014
    rts

sprite_banks: .byte 18*4, 19*4, 20*4, 61*4
scene_row:   .byte 0, 9, 14
scene_len:   .byte 14, 7, 7
scene_fades: .byte 8, 4, 4

first_on:
    pha
    lda ctrl
    sta $2000
    lda #0
    sta $2005
    lda sy
    sta $2005
    pla
    sta $2001
    rts
set_bank:
    sta draw_b
    sta $5113
    rts
begin:                              ; the picture just made is the first: it goes now
    sei
    lda #0
    sta clock
    sta clock+1
    cli
    sta at
    sta at+1
    jsr ready
    lda cubic
    beq :+
    lda last
    sta at
:   rts
ready:                              ; the picture is made
    lda draw_b
    tax
    lda at
    sta due,x
    lda at+1
    sta due+2,x
    inc num
    bne :+
    inc num+1
:   lda num
    sta step2,x
    lda scene
    asl
    asl
    asl
    asl
    ora num+1
    sta step2+2,x
    inc made
    rts
free:                               ; waits for a place for the next. C = 1: the plasma falls
    lda drop
    cmp #1
    bcs @end
    lda made
    sec
    sbc sent
    cmp #2
    bcs free
    lda made
    and #1
    jsr set_bank
    clc
@end:
    rts

; ---------------- the plasma ----------------
set_scene:                          ; parameters and tables of the scene
    lda #0
    sta num
    sta num+1
    lda scene
    asl
    adc scene                       ; 24 bytes each
    asl
    asl
    asl
    tax
    ldy #0
:   lda first0,x
    sta phase,y
    inx
    iny
    cpy #24
    bne :-
    lda #1
    jsr @tables
    lda #0
    jsr @tables
    lda made
    and #1
    jmp set_bank
@tables:
    jsr set_bank
    lda scene
    clc
    adc #>LUMS
    sta p1+1
    adc #3
    sta p2+1
    lda #0
    sta p1
    sta p2
    tay
:   lda (p1),y
    sta LUM,y
    lda (p2),y
    sta HUE,y
    iny
    bne :-
    rts
.assert <LUMS = 0 .and <HUES = 0, error

advance:                            ; the waves move
    ldx #0
@next:
    clc
    .repeat 3, q
        lda phase+q,x
        adc add0+q,x
        sta phase+q,x
    .endrepeat
    txa
    lsr
    bcc :+                          ; the odd ones are places of a table
    lda phase+1,x
    cmp #<AROUND
    lda phase+2,x
    sbc #>AROUND
    bcc :+
    sta phase+2,x
    lda phase+1,x
    sbc #<AROUND
    sta phase+1,x
:   inx
    inx
    inx
    cpx #24
    bne @next
    rts

; What a square costs. The copies of this in RAM have the numbers of their column
point:
    ldy W1,x
    lda P,y
    ldy W2,x
    adc P,y
    tay
    and #$F0
    sta h
    lda LUM,y
    sta t
p_second:
    ldy W1,x
    lda P,y
    ldy W2,x
    adc P,y
    tay
    lda NIB,y
    ora h
    sta h
    lda LUM,y
    adc t
p_first_end:
    tay                             ; the brightness
p_up1:
    sbc up
p_up2:
    sty up
    tax
    lda QY,x
    ora LOW,y
    sta t
    tya
    sec
p_up3:
    sbc up
    tax
    lda QX,x
    ora t
    ldx r
p_name:
    sta NAME4,x
    lda BANK,y
    ldy h
    ora HUE,y
p_attr:
    sta ATTR4,x
    clc
point_end:
POINT = point_end - point
FIRST_POINT = p_first_end - point + 2       ; sta up

; In bank A of the PRG-RAM: the row of the plasma and the loops that send
make_code:
    jsr set_bank
    lda #<RUN
    sta p1
    lda #>RUN
    sta p1+1
    ldy #0                          ; the column out of the screen
:   lda point,y
    sta (p1),y
    iny
    cpy #p_first_end - point
    bne :-
    lda #$85
    sta (p1),y
    iny
    lda #up
    sta (p1),y
    lda #0
    sta c
    lda #<NAME4
    sta p2
    lda #>NAME4
    sta p2+1
    lda #FIRST_POINT
@column:
    clc
    adc p1
    sta p1
    bcc :+
    inc p1+1
:   ldy #POINT-1
:   lda point,y
    sta (p1),y
    dey
    bpl :-
    lda c
    clc
    adc #up
    ldy #p_up3+1-point
    sta (p1),y
    adc #1
    ldy #p_up1+1-point
    sta (p1),y
    ldy #p_up2+1-point
    sta (p1),y
    ldy #p_name+1-point
    lda p2
    sta (p1),y
    iny
    lda p2+1
    sta (p1),y
    ldy #p_attr+1-point
    lda p2
    sta (p1),y
    iny
    lda p2+1
    adc #>(ATTR4-NAME4)
    sta (p1),y
    inc c
    ldx #1                          ; 1, 1, 1, 81
    lda c
    and #3
    bne :+
    ldx #GROUP-3
:   txa
    clc
    adc p2
    sta p2
    bcc :+
    inc p2+1
:   lda c
    cmp #COLS-1
    beq :+
    lda #POINT
    bne @column
:   lda p1
    clc
    adc #POINT
    sta p1
    bcc :+
    inc p1+1
:   ldy #row_end_size-1
:   lda row_end,y
    sta (p1),y
    dey
    bpl :-

    lda #<SENDS                     ; the loops
    sta p1
    lda #>SENDS
    sta p1+1
    ldx #0
@send:
    stx c
    .repeat 5, q
        lda sends+q,x
        sta u0+q
    .endrepeat
    ldx #32
    ldy #0
@byte:
    lda #$BD                        ; lda src,x
    sta (p1),y
    iny
    lda u0
    sta (p1),y
    iny
    lda u0+1
    sta (p1),y
    iny
    lda u0+2                        ; sta
    sta (p1),y
    iny
    lda u0+3
    sta (p1),y
    iny
    lda u0+4
    sta (p1),y
    iny
    lda u0+2
    cmp #$8D
    beq :+
    inc u0+3
:   inc u0
    bne :+
    inc u0+1
:   lda c                           ; groups of the plasma
    beq :+
    cmp #9*5
    bcc :++
:   txa
    and #3
    cmp #1
    bne :+
    lda u0
    clc
    adc #GROUP-4
    sta u0
    bcc :+
    inc u0+1
:   dex
    bne @byte
    lda c
    beq :+
    cmp #9*5
    bcc :++
:   ldx #send_end4-send_end
:
@tail:
    lda send_end,x
    sta (p1),y
    inx
    iny
    cpy #SEND_SIZE
    bcc @tail
    ldy #6*32+10                    ; its jump. That of the plasma is 5 bytes later
    lda c
    beq :+
    cmp #9*5
    bcc :++
:   ldy #6*32+15
:   lda p1
    sta (p1),y
    iny
    lda p1+1
    sta (p1),y
    lda p1
    clc
    adc #SEND_SIZE
    sta p1
    bcc :+
    inc p1+1
:   lda c
    clc
    adc #5
    tax
    cpx #12*5
    beq :+
    jmp @send
:   rts

row_end:
    lda r
    adc #4
    cmp #GROUP
    beq :+
    sta r
    tax
    clc
    jmp RUN
:   rts
row_end_size = * - row_end

send_end:                           ; from row X to t_irq
    txa
    clc
    adc #32
    tax
    cpx t_irq
    beq :+
    jmp SENDS
:   rts
send_end4:                          ; the same for the plasma, with the place in Y
    tya
    clc
    adc #32
    tay
    txa
    clc
    adc #4
    tax
    cpx t_irq
    beq :+
    jmp SENDS
:   rts
    .res 6

.macro SENDS_OF src, op, dst
    .byte <(src), >(src), op, <(dst), >(dst)
.endmacro
sends:
    SENDS_OF NAME4, $8D, $2007
    .repeat 4, q
        SENDS_OF NAME+q*$100, $8D, $2007
    .endrepeat
    .repeat 4, q
        SENDS_OF ATTR+q*$100, $9D, $5C20+q*$100
    .endrepeat
    .repeat 3, q
        SENDS_OF ATTR4, $99, $5CC0+q*$100
    .endrepeat

; A picture: the operands of the first two waves, then of the others, then all the rows
.macro PLACE4 to, col, ph           ; a place of W1 or W2
    ldy #to
    lda .ident(.concat(col, "_lo")),x
    clc
    adc phase+ph+1
    sta (p1),y
    iny
    lda .ident(.concat(col, "_hi")),x
    adc phase+ph+2
    sta (p1),y
.endmacro
.macro NUMBER to, col, ph           ; a number of P
    ldy #to
    lda .ident(col),x
    clc
    adc phase+ph+1
    sta (p1),y
.endmacro
plasma_picture:
    lda #<RUN
    sta p1
    lda #>RUN
    sta p1+1
    ldx #0
@column:
    PLACE4 1, "col_b", 3
    NUMBER 4, "col_a", 0
    PLACE4 7, "col_d", 9
    NUMBER 10, "col_c", 6
    PLACE4 p_second-point+1, "col_b", 15
    NUMBER p_second-point+4, "col_a", 12
    PLACE4 p_second-point+7, "col_d", 21
    NUMBER p_second-point+10, "col_c", 18
    lda #POINT
    inx
    cpx #1
    bne :+
    lda #FIRST_POINT
:   clc
    adc p1
    sta p1
    bcc :+
    inc p1+1
:   cpx #COLS
    beq :+
    jmp @column
:   ldx #0
    stx r
    clc
    jmp RUN

; ---------------- a picture of the cube ----------------
; For a row of a face: from column X. In RAM, with the numbers in place. C = 0
line:
    lda u
l_ux:
    adc #0
    sta u
    lda u+1
l_ux1:
    adc #0
    sta u+1
    clc
    lda v
l_vx:
    adc #0
    sta v
    lda v+1
l_vx1:
    adc #0
    sta v+1
    tay                             ; the picture of the face
l_bend:
    lda BEND,y
    clc
    adc u+1
    tay
    lda TURN,y
    clc
    adc v+1
    tay
    lda GLOW,y
    sta s                           ; the brightness
    clc
    sbc up,x
    tay
    lda DOWN,y
    sta t
    lda s
    sta up,x
    sec
    sbc up-1,x                      ; of the square on the left
    tay
    lda QX,y
    ora t
    ldy s
    ora LOW,y
l_name:
    sta NAME,x
    lda BANK,y
l_color:
    ora #0
l_attr:
    sta ATTR,x
    inx
l_last:
    cpx #0
    bne line
    rts
line_end:
.define L(p) RUN + (p) - line + 1

copy_line:
    ldx #line_end-line-1
:   lda line,x
    sta RUN,x
    dex
    bpl :-
    ldx #31                         ; nothing over and under the picture
    lda #63
:   sta ATTR-32,x
    sta ATTR+28*32,x
    dex
    bpl :-
    rts

.macro READ to                      ; A = byte Y of the picture
    lda (way),y
    iny
    .ifnblank to
        sta to
    .endif
.endmacro
.macro SKIP n
    lda way
    clc
    adc #n
    sta way
    bcc :+
    inc way+1
:
.endmacro
cube_picture:
    ldx #127
    lda #63
:   .repeat 7, q
        sta ATTR+q*$80,x
    .endrepeat
    dex
    bpl :-
    ldx #95
:   lda #255
    sta LOWC,x
    lda #0
    sta HIGHC,x
    dex
    bpl :-
    sta hits
    sta fc
    ldx #15
    lda #$0F
:   sta COLOR,x
    dex
    bpl :-
    ldy #0
    READ
    tax
    and #3
    sta nf
    txa
    lsr
    lsr
    and #15
    sta ne
    txa
    asl
    rol
    rol
    and #3
    clc
    adc #3
    sta nn
    READ
    cmp #$80                        ; 4 more
    bcc :+
    and #$7F
    inc nn
    inc nn
    inc nn
    inc nn
    clc
:   adc #<BEND
    sta bend
    sta L l_bend
    lda #>BEND
    adc #0
    sta bend+1
    sta 1 + L l_bend
    SKIP 2
    lda #0
    sta idx                         ; edge
    lda ne
    bne @edge
    jmp faces
@edge:
    ldy #0
    READ
    pha
    and #31
    sta c
    pla
    asl
    php                             ; 1 of the special squares at the start
    lsr
    lsr
    lsr
    lsr
    lsr
    lsr
    ldx idx
    sta EL,x
    lda (way),y
    and #$7F
    sta idr                         ; row + 32 * face
    lsr
    lsr
    lsr
    lsr
    lsr
    sta ER,x
    lda (way),y                     ; and 2 of them
    asl
    lda #0
    rol
    plp
    rol
    sta EF,x
    sta starts
    lda EL,x
    asl
    asl
    asl
    asl
    asl
    sta idl
    lda (way),y
    iny
    and #31
    pha
    ora idl
    sta idl
    pla
    lsr                             ; its address
    ror p1
    lsr
    ror p1
    lsr
    ror p1
    ora #>ATTR
    sta p1+1
    lda p1
    and #$E0
    ora c
    sta p1
    READ s
    READ
    pha
    and #$3F
    sta steps
    pla
    asl
    rol
    rol
    and #3
    sta ends
    READ
    sta ET,x
    tax
    lda AS,x
    sta ea
    lda BS,x
    sta eb
    beq @right
    bmi @right
    sec
    sbc ea
    ldy #1
    bne :+
@right:
    clc
    adc ea
    ldy #0
:   sty left
    cmp #$80
    ror
    sta half
    ldx idx
    lda EL,x                        ; between two faces?
    cmp #3
    beq @outer
    lda ER,x
    cmp #3
    beq @outer
    lda EF,x
    cmp #3
    lda #$80
    bcc @kind
    ldy #5
    .repeat 3, q                    ; no sprites: its colours, and from where the second is used
        lda (way),y
        sta COLOR+13+q
        iny
    .endrepeat
    lda (way),y
    sta limit
    lda #4
    clc
    adc way
    sta way
    bcc :+
    inc way+1
:   lda #0
    sta starts                      ; no special squares
    beq @kind
@outer:
    lda #0
@kind:
    sta inner
    lda hits
    sta from
    SKIP 5
@square:
    ldx hits
    inc hits
    lda p1
    sta HLO,x
    lda p1+1
    sta HHI,x
    lda idx
    sta HE,x
    lda s
    sta HS,x
    bit inner
    bpl @full
    clc                             ; less than a point of one of the faces?
    adc #THIN
    cmp #2*THIN
    bcc @full
    ldy s
    bmi :+                          ; C = 1: to the left of the next column
    clc
:   lda c
    adc #0
    beq @full
    ldy idr
    cmp LOWC,y
    bcs :+
    sta LOWC,y
:   ldy idl
    cmp HIGHC,y
    bcc :+
    sta HIGHC,y
:   lda idx
    ora #$80
    sta HE,x
    bne @next
@full:
    lda c
    ldy idr
    cmp LOWC,y
    bcs :+
    sta LOWC,y
:   ldy idl
    cmp HIGHC,y
    bcc :+
    adc #0
    sta HIGHC,y
:
@next:
    dec steps
    beq @edge_end
    lda left
    beq @go_right
    lda s
    clc
    adc half
    bmi @down
    dec c
    dec p1
    lda s
    sec
    sbc ea
    sta s
    jmp @square
@go_right:
    lda s
    clc
    adc half
    bpl @down
    inc c
    inc p1
    lda s
    clc
    adc ea
    sta s
    jmp @square
@down:
    lda s
    clc
    adc eb
    sta s
    inc idl
    inc idr
    lda p1
    clc
    adc #32
    sta p1
    bcc :+
    inc p1+1
:   jmp @square
@edge_end:                          ; the special squares
    lda starts
    beq @last
    tay
    ldx from
:   lda HE,x
    ora #$80
    sta HE,x
    inx
    dey
    bne :-
@last:
    ldy ends
    beq @done
    ldx hits
:   dex
    lda HE,x
    ora #$80
    sta HE,x
    dey
    bne :-
@done:
    inc idx
    dec ne
    beq faces
    jmp @edge

faces:
    lda nf
    bne :+
    jmp cuts
:   ldx #33
    lda #0
:   sta up,x
    dex
    bpl :-
    ldy #0
    READ
    tax
    and #31
    sta r                           ; row
    txa
    lsr
    lsr
    lsr
    lsr
    lsr
    ldx fc
    sta tcol,x
    sta h
    lda (way),y
    lsr
    lsr
    lsr
    lsr
    lsr
    sta t                           ; light
    lda (way),y
    iny
    and #31
    sec
    sbc r
    sta ne                          ; rows
    lda h
    asl
    asl
    asl
    ora t
    sta u
    asl
    adc u
    tax
    lda h                           ; its palette
    asl
    asl
    sty t
    tay
    .repeat 3, q
        lda lights+q,x
        sta COLOR+1+q,y
    .endrepeat
    lda h
    lsr
    ror
    ror
    sta L l_color
    ldy t
    READ u0
    READ u0+1
    READ uy
    READ uy+1
    READ ux
    READ ux+1
    READ uxy
    READ v0
    READ v0+1
    READ vy
    READ vy+1
    READ vx
    READ vx+1
    READ vxy
    SKIP 16
    lda fc
    asl
    asl
    asl
    asl
    asl
    ora r
    sta idx                         ; in LOWC, HIGHC
    lda r                           ; the row in the screen, minus a column
    lsr
    ror p1
    lsr
    ror p1
    lsr
    ror p1
    ora #>NAME
    sta p1+1
    lda p1
    and #$E0
    sec
    sbc #1
    sta p1
    bcs @row
    dec p1+1
@row:
    ldy idx
    ldx HIGHC,y
    bne :+
    ldx #32
:   stx last
    ldx LOWC,y
    cpx #255
    bne :+
    ldx #0
:   stx c
    cpx last
    beq :+
    bcc :+
    jmp @row_end
:   lda ux                          ; from the first column
    sta L l_ux
    sta $5205
    stx $5206
    lda $5205
    clc
    adc u0
    sta u
    lda $5206
    adc u0+1
    sta u+1
    lda ux+1
    sta L l_ux1
    sta $5205
    stx $5206
    lda $5205
    clc
    adc u+1
    sta u+1
    lda vx
    sta L l_vx
    sta $5205
    stx $5206
    lda $5205
    clc
    adc v0
    sta v
    lda $5206
    adc v0+1
    sta v+1
    lda vx+1
    sta L l_vx1
    sta $5205
    stx $5206
    lda $5205
    clc
    adc v+1
    sta v+1
    tay
    lda (bend),y
    clc
    adc u+1
    tay
    lda TURN,y
    clc
    adc v+1
    tay
    lda GLOW,y
    sta up,x
    inx
    cpx last
    beq :+
    bcs @row_end
:   inc last
    lda last
    sta L l_last
    lda p1
    sta L l_name
    sta L l_attr
    lda p1+1
    sta 1 + L l_name
    clc
    adc #>(ATTR-NAME)
    sta 1 + L l_attr
    clc
    jsr RUN
@row_end:
    dec ne
    beq @face_end
    inc idx
    lda p1
    clc
    adc #32
    sta p1
    bcc :+
    inc p1+1
    clc
:   lda u0
    adc uy
    sta u0
    lda u0+1
    adc uy+1
    sta u0+1
    clc
    lda v0
    adc vy
    sta v0
    lda v0+1
    adc vy+1
    sta v0+1
    clc
    lda uxy
    bpl :+
    dec ux+1
:   adc ux
    sta ux
    bcc :+
    inc ux+1
    clc
:   lda vxy
    bpl :+
    dec vx+1
:   adc vx
    sta vx
    bcc :+
    inc vx+1
:   jmp @row
@face_end:
    inc fc
    dec nf
    jmp faces

cuts:                               ; the squares that the edges cut
    lda nn
    sta last
    lda #0
    sta c
    sta front
    sta oam
    lda #252
    sta back
    lda draw_b
    ora #>OAMS
    sta oam+1
    lda hits
    bne @edge
    jmp @hide
@edge:
    ldx c
    lda HE,x
    and #$7F
    sta idx
    tay
    ldx #$87
    lda EL,y                        ; the first of its two faces. Is it on the left?
    cmp ER,y
    bcc :+
    ldx #0
    lda ER,y
:   stx flip
    tax
    lda tcol,x
    sta color
    lsr
    ror
    ror
    sta own
    ora #FIRST_CHR
    sta near
    lda ET,y
    lsr
    and #$78
    eor flip
    sta under
    lda #0
    sta ink
    lda EL,y
    cmp #3
    beq @outer
    lda ER,y
    cmp #3
    beq @outer
    jsr aside
    lda EF,y
    cmp #3
    beq @flat
    lda under
    jsr turned
    ora color
    sta attrs
    sta inkp
    jsr sprites
    jmp @more
@flat:
    lda ET,y
    and #$18
    ldx flip
    beq :+
    eor #$27
:   sta tile
    jsr flats
    jmp @more
@outer:
    lda under
    eor #$87
    jsr turned
    ora #3
    sta inkp
    jsr borders
@more:
    ldx c
    cpx hits
    beq @hide
    jmp @edge
@hide:
    lda back
    clc
    adc #4
    sta t
    ldy front                       ; the other sprites are out of sight
    lda #$FF
:   sta (oam),y
    iny
    iny
    iny
    iny
    cpy t
    bne :-
    rts

turned:                             ; the tile A of the background as a sprite, which has a quarter of the directions. Returns its attribute
    ldx #0
    cmp #$80
    bcc :+
    ldx #$C0
:   and #$7F
    cmp #$40
    bcc :+
    eor #$78
    sta tile
    txa
    eor #$80
    rts
:   sta tile
    txa
    rts
aside:                              ; where the squares of the first face are
    lda ET,y
    clc
    adc #64
    bmi @side
    lda ET,y
    eor flip
    bmi :+
    ldx #<-32
    lda #>-32
    bne @set
:   ldx #32
    lda #0
    beq @set
@side:
    ldx #1
    lda flip
    beq @set
    ldx #<-1
    lda #>-1
@set:
    stx beside
    sta beside+1
    rts
look:                               ; the brightness of the square beside, 0-23, to X. C = 1: it is of another face
    lda HLO,x
    clc
    adc beside
    sta p3
    lda HHI,x
    adc beside+1
    sta p3+1
    ldy #0
    lda (p3),y
    sec
    sbc near
    cmp #6
    bcs :+
    asl
    asl
    sta t
    lda p3+1
    sbc #>(ATTR-NAME) - 1           ; C = 0
    sta p3+1
    lda (p3),y
    asl
    rol
    rol
    and #3
    ora t
    tax
    clc
:   rts
mine:                               ; the same of the square X itself. C = 1: it is cut already
    lda HLO,x
    sta p1
    sta p2
    lda HHI,x
    sta p2+1
    sec
    sbc #>(ATTR-NAME)
    sta p1+1
    ldy #0
    lda (p2),y
    and #63
    sec
    sbc #FIRST_CHR
    cmp #6
    bcs :+
    asl
    asl
    sta t
    lda (p1),y
    asl
    rol
    rol
    and #3
    ora t
    tax
    clc
:   rts
put:                                ; the sprite A at Y, on the square X
    sta h
    lda HLO,x
    sta t
    asl
    asl
    asl
    sta s
    lda HHI,x
    lsr
    ror t
    lsr
    ror t
    lda t
    and #$F8
    sta (oam),y
    iny
    lda h
    sta (oam),y
    iny
    lda inkp
    sta (oam),y
    iny
    lda s
    sta (oam),y
    iny
    rts
again:                              ; is the next square of the same edge?
    inc c
    ldx c
    cpx hits
    beq :+
    lda HE,x
    and #$7F
    cmp idx
    rts
:   lda #1                          ; Z = 0
    rts

sprites:                            ; between two faces: the first on the squares of the other
    ldx c
    lda HE,x
    bmi @next
    jsr look
    bcs :+
    lda INK,x
    sta ink
    lda INKP,x
    ora attrs
    sta inkp
:   ldx c
    ldy HS,x
    lda OFF,y
    eor tile
    ora ink
    ldy back
    jsr put
    lda back
    sec
    sbc #4
    sta back
@next:
    jsr again
    beq sprites
    rts
borders:                            ; at the border of the cube: tiles with black, or black sprites
    ldx c
    lda HE,x
    bmi @black
    jsr mine
    bcs @black
    lda SHADE,x
    ora own
    sta (p2),y
    ldx c
    ldy HS,x
    lda OFF,y
    eor under
    ldy #0
    sta (p1),y
    beq @next
@black:
    ldx c
    ldy HS,x
    lda OFF,y
    eor tile
    ldy front
    jsr put
    sty front
@next:
    jsr again
    beq borders
    rts
flats:                              ; between two faces, too flat for the sprites
    ldx c
    jsr look
    bcs :+
    lda #0
    cpx limit
    bcc @ink
    lda #$40
@ink:
    sta ink
:   ldx c
    jsr mine
    bcs @next
    lda #$C0 | 62
    sta (p2),y
    ldx c
    ldy HS,x
    lda OFF,y
    eor tile
    ora ink
    ldy #0
    sta (p1),y
@next:
    jsr again
    beq flats
    rts

.segment "PLZWAY"
    .incbin "build/cube.way", 0, $4000
