; Part 09, LENS: the face, the lens that moves over it and the rotozoomer
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; The lens: its edge and its lights are 8x16 sprites that move in every frame. The squares under it show tiles of a
; larger picture; they are chosen again 20 times per second, sent to the hidden name table in two vblanks, and shown in the
; third together with the bytes of the ExRAM that change.
; The rotozoomer: 64x56 points of a texture of 128x128, 20 pictures per second. The texture is in the PRG-RAM, from
; $6000 to $9FFF, two lines to a page. 64 pointers in the zero page have the place of each column from the start of a line;
; for each line of points only their high bytes change, by code written in RAM for each picture. As in part 06 there is
; no NMI then: an IRQ under the picture sends a third of it to the hidden name table.
.export lens
.import wait, code, pal, music_tick
.importzp frames, vjob, vnext, bank8, irqv, gstep, pal_go, ctrl, ctrl_now, scrollx, morder, mrow, mplay

LENS_BANK = 101                     ; where cfg/mmc5.cfg puts this code
NAMES_BANK = $80 | 102              ; names and ExRAM of the face, names of the glass, order of the wipe
TEX_BANK   = $80 | 103              ; path of the lens, texture
WAY_BANK   = $80 | 104              ; path of the rotozoomer
OAM    = $0200
LIST   = code + 3                   ; code that writes to the ExRAM: 5 bytes for each square
NAME   = $6000                      ; the screen as it will be: names, ExRAM; and the ExRAM as it is
ATTR   = $6400
CUR    = $6800
BUF    = $7000                      ; names to send: 14 columns of up to 20 rows, 32 bytes each
; of the rotozoomer
SCR    = $0400                      ; 28 rows of names, then 64 attributes
GEN0   = $0200                      ; code that changes the high bytes, 32 columns each
GEN1   = $0310
TINTS  = $02B0                      ; attributes of the picture in the making
TOP    = $03C0                      ; upper half of a row of tiles
IRQ_LINE = 224

.segment "ZP09": zeropage
pt:      .res 128                   ; the pointers of the columns. The lens has its variables here
u:       .res 2                     ; start of a line in the texture, 8.8 bits
v:       .res 2
xa:      .res 2                     ; from a line to the next
ya:      .res 2
cu:      .res 2                     ; a column
cv:      .res 2
hh:      .res 1
base:    .res 1
row:     .res 1
third:   .res 1                     ; of a picture, for the IRQ: to send

; the lens
p1     = pt
p2     = pt+2
p3     = pt+4
lp     = pt+6                       ; end of the list
t      = pt+8                       ; frame
i      = pt+10
j      = pt+11
k      = pt+12
r      = pt+13
n      = pt+14
col    = pt+15
ub     = pt+16
vb     = pt+17
phase  = pt+18
have   = pt+19
ylo    = pt+20
yhi    = pt+21
c_old  = pt+22                      ; first column and row of the glass: in the squares ready, in those before, and now
r_old  = pt+23
c_mid  = pt+24
r_mid  = pt+25
c_hid  = pt+42
r_hid  = pt+43
c0     = pt+26                      ; what is sent
r0     = pt+27
rows   = pt+28
val    = pt+29
xpos   = pt+30
sq     = pt+31
; of the NMI
dma    = pt+32
send   = pt+33                      ; 1, 2 = half of the rows
list   = pt+34
flip   = pt+35
gnext  = pt+36
nrows  = pt+38
nhi    = pt+39
nlo    = pt+40
nx     = pt+41

; in RAM, for the rotozoomer
made   = $07C0
sent   = $07C1
clock  = $07C2                      ; 2 bytes: frames from the start
due    = $07C4                      ; frame of this picture
pic    = $07C6                      ; its number
way    = $07C8                      ; 2 bytes
hid    = $07CA
new    = $07CB                      ; its number + 1001, 2 bytes, when it is shown
f_start = $07CD
du     = $02F0
dv     = $02F2
by     = $02F4
at     = $02F5
fade   = $02F6
fade_t = $02F7
idle   = $07CE

.segment "TILES3A"
    .incbin "build/lens.chr"
.segment "LENSDAT"
face_names: .incbin "build/lens.dat"
face_attr  = face_names + 960
glass      = face_names + 1920
wipe_lo    = glass + MAP_WIDE * MAP_HIGH
wipe_hi    = wipe_lo + WIPE_SQUARES
.segment "LENSWAY"
    .incbin "build/lens.way"

.code
lens:
    lda #$80 | LENS_BANK
    sta $5115
    jsr main
    lda #$80 | 125                  ; the usual data
    sta $5115
    rts

.segment "LENS"
    .res 256, 0                     ; the texture goes on here after its last line: black
pages:                              ; and starts again
    .repeat 128, q
        .byte $60 + (q & 63)
    .endrepeat
.include "build/lens.inc"
.segment "LENS"
row_lo: .repeat 30, q
        .byte <(q * 32)
    .endrepeat
row_hi: .repeat 30, q
        .byte >(q * 32)
    .endrepeat
map_lo: .repeat MAP_HIGH, q
        .byte <(glass + q * MAP_WIDE)
    .endrepeat
map_hi: .repeat MAP_HIGH, q
        .byte >(glass + q * MAP_WIDE)
    .endrepeat

; ---------------- in every NMI of the lens ----------------
job:
    lda dma
    beq :+
    lda #0
    sta $2003
    sta dma
    lda #>OAM
    sta $4014
:   lda send
    beq @list
    lda #0
    sta send
    ldx nx
@row:
    lda nhi
    sta $2006
    lda nlo
    sta $2006
    clc
    adc #32
    sta nlo
    bcc :+
    inc nhi
:
    .repeat 14, q
        lda BUF+q*32,x
        sta $2007
    .endrepeat
    inx
    dec nrows
    bne @row
@list:
    lda list
    beq :+
    lda #0
    sta list
    jsr LIST
:   lda flip
    beq :+
    lda #0
    sta flip
    lda ctrl
    eor #1
    sta ctrl
:   lda gnext
    sta gstep
    lda gnext+1
    sta gstep+1
    rts

; ---------------- lists for the ExRAM ----------------
start_list:
    lda #<LIST
    sta lp
    lda #>LIST
    sta lp+1
    rts
; A = byte, X and Y = low and high part of its place in the screen
emit:
    sta val
    sty sq
    ldy #0
    lda #$A9
    sta (lp),y
    iny
    lda val
    sta (lp),y
    iny
    lda #$8D
    sta (lp),y
    iny
    txa
    sta (lp),y
    iny
    lda sq
    clc
    adc #$5C
    sta (lp),y
    lda lp
    clc
    adc #5
    sta lp
    bcc end_list
    inc lp+1
end_list:
    ldy #0
    lda #$60
    sta (lp),y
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

colours:                            ; palette A
    ldx #0
    stx p1+1
    asl
    asl
    rol p1+1
    asl
    rol p1+1
    asl
    rol p1+1
    clc
    adc #<fades
    sta p1
    lda p1+1
    adc #>fades
    sta p1+1
    ldy #15
:   lda (p1),y
    sta pal,y
    dey
    bpl :-
    inc pal_go
    rts

; ---------------- the face ----------------
main:
    lda #0                          ; the screen is black
    sta $2001
    sta $5113
    ldx #127
:   sta pt,x
    dex
    bpl :-
    sta gstep
    sta gstep+1
    sta scrollx
    lda #3
    sta $5130
    lda #1                          ; banks of 4K: the sprites are in one
    sta $5101
    lda #LIGHTS
    sta $5123
    sta $5127
    lda #NAMES_BANK
    sta bank8
    sta $5114
    lda #2
    sta $5104
    ldx #0
@copy:                              ; black squares have their byte at once, the others show an empty bank
    .repeat 4, q
        lda face_names+q*$100,x
        sta NAME+q*$100,x
        .if q < 3
            tay
            lda face_attr+q*$100,x
            sta ATTR+q*$100,x
            sta CUR+q*$100,x
            cpy #0
            bne :+
            pha
            and #63
            tay
            pla
            cpy #0
            beq :++
:           lda #63
:           sta $5C00+q*$100,x
        .endif
    .endrepeat
    inx
    beq :+
    jmp @copy
:
@last:
    lda face_attr+$300,x
    sta ATTR+$300,x
    sta CUR+$300,x
    ldy face_names+$300,x
    bne :+
    tay
    and #63
    beq :++
:   ldy #63
:   tya
    sta $5F00,x
    inx
    cpx #192
    bne @last
    lda #1
    sta $5104
    jsr wait                        ; the NMI must not come between the writes to $2006 and to $2007
    lda #$20
    jsr names
    jsr wait
    lda #$24
    jsr names
    jsr wait
    lda #$3F                        ; colours of the sprites
    sta $2006
    lda #$11
    sta $2006
    ldx #0
:   lda sprite_pal,x
    sta $2007
    inx
    cpx #3
    bne :-
    lda #$F8
    ldx #0
:   sta OAM,x
    inx
    bne :-
    ldx #0                          ; numbers of the sprites, after the empty tile
    ldy #1
:   tya
    asl
    sta OAM+1,x
    lda #0
    sta OAM+2,x
    txa
    clc
    adc #4
    tax
    iny
    cpy #SPRITES + 1
    bne :-
    lda #FACE_COLOURS
    jsr colours
    lda #$4C                        ; code = jmp job
    sta code
    lda #<job
    sta code+1
    lda #>job
    sta code+2
    lda #$A0                        ; sprites of 8x16
    sta ctrl
    lda #1
    sta vnext
    sta vjob
    sta dma
    jsr wait
    lda #$1E
    sta $2001

    ldx #$2D
    ldy #58
    jsr until
    lda #<wipe_lo
    sta p1
    lda #>wipe_lo
    sta p1+1
    lda #<wipe_hi
    sta p2
    lda #>wipe_hi
    sta p2+1
@wipe:
    jsr start_list
    jsr end_list
    ldx t
    lda wipe_count,x
    sta n
    beq @step
@square:
    ldy #0
    lda (p2),y
    sta k
    lda (p1),y
    sta i
    tay
    lda k
    clc
    adc #>ATTR
    sta p3+1
    lda #0
    sta p3
    lda (p3),y
    ldx i
    ldy k
    jsr emit
    inc p1
    bne :+
    inc p1+1
:   inc p2
    bne :+
    inc p2+1
:   dec n
    bne @square
@step:
    inc t
    lda t
    sta gnext
    lda #1
    sta list
    jsr wait
    lda t
    cmp #WIPE_STEPS
    bne @wipe

; ---------------- the lens ----------------
    ldx #60                         ; without music
    ldy mplay
    beq :+
    ldx #$30
    ldy #44
    jsr until
    ldx #1
:   jsr wait
    dex
    bne :-
    lda #0
    sta t
    sta phase
    sta have
    lda #100
    sta c_old                       ; nothing to put back
    sta c_mid
@frame:
    lda #TEX_BANK
    sta bank8
    sta $5114
    lda t
    ldy t+1
    jsr position
    jsr ring
    lda t
    clc
    adc #100                        ; the step on the screen after this NMI
    sta gnext
    lda t+1
    adc #0
    sta gnext+1
    ldx phase
    beq @draw
    dex
    beq @collect
    lda #2                          ; the lower half
    jsr half
    lda #0
    sta phase
    beq @end
@collect:
    jsr collect
    lda #1
    jsr half
    lda #1
    sta have
    lda #2
    sta phase
    bne @end
@draw:
    lda have
    sta list                        ; what was sent in the last two frames
    sta flip
    lda t
    clc
    adc #4                          ; it will be shown for 3 frames, this is the middle one
    ldy t+1
    bcc :+
    iny
:   jsr position
    jsr draw
    lda #1
    sta phase
@end:
    lda #1
    sta dma
    jsr wait
    inc t
    bne :+
    inc t+1
:   lda t+1
    cmp #>(LENS_GONE + 12)
    bcc @frame
    lda t
    cmp #<(LENS_GONE + 12)
    bcc @frame
    jmp turn

names:                              ; A = high part of the name table: all black
    sta $2006
    ldx #0
    stx $2006
    .repeat 4, q
:       lda NAME+q*$100,x
        sta $2007
        inx
        .if q = 3
            cpx #192
        .endif
        bne :-
    .endrepeat
    txa
    lda #0
    ldx #64
:   sta $2007
    dex
    bne :-
    rts

; Frame Y:A -> middle of the lens: xpos, yhi:ylo (64 more)
position:
    cpy #>(LENS_FRAMES - 1)
    bcc @ok
    bne @late
    cmp #<(LENS_FRAMES - 1)
    bcc @ok
@late:
    ldy #>(LENS_FRAMES - 1)
    lda #<(LENS_FRAMES - 1)
@ok:
    sta sq
    sty val
    lda #0
    sta p1
    lda #>lens_x                    ; lens_x is at the start of a page
    clc
    adc val
    sta p1+1
    ldy sq
    lda (p1),y
    sta xpos
    lda #<lens_y
    sta p1
    lda #>lens_y
    adc val
    sta p1+1
    lda (p1),y
    sta ylo
    lda #<lens_yh
    sta p1
    lda #>lens_yh
    adc val
    sta p1+1
    lda (p1),y
    sta yhi
    rts

ring:                               ; the sprites
    ldx #0
    ldy #0
@sprite:
    lda ring_y,x
    clc
    adc ylo
    sta val
    lda yhi
    adc #0
    sta sq
    lda val
    sec
    sbc #128
    sta val
    lda sq
    sbc #0
    bne @out
    lda val
    cmp #239
    bcc :+
@out:
    lda #$F8
:   sta OAM,y
    lda ring_x,x
    clc
    adc xpos
    sta OAM+3,y
    iny
    iny
    iny
    iny
    inx
    cpx #SPRITES
    bne @sprite
    rts

; Puts the face back where the glass was, then the glass in its new place, in NAME and ATTR
draw:
    lda #NAMES_BANK
    sta bank8
    sta $5114
    lda c_old
    cmp #32
    bcs @new
    lda #15
    sta n
    lda r_old
    sta r
@back:
    ldx r
    cpx #30
    bcs @next
    lda row_lo,x
    clc
    adc c_old
    sta p1
    sta p2
    lda row_hi,x
    adc #>NAME
    sta p2+1
    adc #>(face_names - NAME)
    sta p1+1
    ldy #11
:   lda (p1),y
    sta (p2),y
    dey
    bpl :-
    lda p1                          ; 960 bytes on
    clc
    adc #<960
    sta p1
    lda p1+1
    adc #>960
    sta p1+1
    lda p2+1
    clc
    adc #>(ATTR - NAME)
    sta p2+1
    ldy #11
:   lda (p1),y
    sta (p2),y
    dey
    bpl :-
@next:
    inc r
    dec n
    bne @back
@new:
    lda xpos
    clc
    adc #2
    lsr
    lsr
    sta i
    lsr
    lsr
    clc
    adc i
    sta ub
    lda i
    sec
    sbc #12
    lsr
    tax                             ; first column
    lda ylo                         ; j = middle / 4 + 16
    clc
    adc #2
    sta j
    lda yhi
    adc #0
    lsr
    ror j
    lsr
    ror j
    lda j
    lsr
    lsr
    clc
    adc j
    sec
    sbc #20
    sta vb
    lda j
    clc
    adc #1
    lsr
    sec
    sbc #16
    tay                             ; first row
    lda c_mid
    sta c_hid                       ; in the name table that is hidden now
    lda r_mid
    sta r_hid
    lda c_old
    sta c_mid
    lda r_old
    sta r_mid
    stx c_old
    sty r_old

    lda i                           ; which of the four lists
    and #1
    sta k
    lda j
    and #1
    asl
    ora k
    asl
    tay
    lda class,y
    sta p1
    lda class+1,y
    sta p1+1
    lsr i
    lda j
    lsr
    sec
    sbc #8
    sta j
    ldy #0
    lda (p1),y
    sta n                           ; rows
    ldy #1
@row:
    lda (p1),y
    clc
    adc j
    sta r
    iny
    lda (p1),y
    clc
    adc i
    sta col
    iny
    lda (p1),y
    sta k                           ; squares
    iny
    tya
    clc
    adc p1
    sta p1
    bcc :+
    inc p1+1
:   ldx r
    cpx #30
    bcs @skip
    lda row_lo,x
    adc col
    sta p2
    sta p3
    lda row_hi,x
    adc #>NAME
    sta p2+1
    adc #>(ATTR - NAME)
    sta p3+1
    lda k
    sta rows
    ldy #0
@square:
    sty sq
    lda (p1),y                      ; across
    clc
    adc ub
    sta val
    tya
    clc
    adc k
    tay
    lda (p1),y                      ; down
    clc
    adc vb
    tax
    cpx #MAP_HIGH
    bcs @empty
    lda map_lo,x
    sta lp
    lda map_hi,x
    sta lp+1
    lda band,x
    ldy sq
    sta (p3),y
    ldy val
    cpy #MAP_WIDE
    bcs @empty2
    lda (lp),y
    ldy sq
    sta (p2),y
    iny
    dec rows
    bne @square
    beq @skip
@empty:
    lda band
    ldy sq
    sta (p3),y
@empty2:
    lda #0
    ldy sq
    sta (p2),y
    iny
    dec rows
    bne @square
@skip:
    lda k
    asl
    adc p1
    sta p1
    bcc :+
    inc p1+1
:   ldy #0
    dec n
    beq :+
    jmp @row
:   rts

; The rows and columns that change: names in BUF, and the list for the ExRAM. They are those of the last three places
.macro ALSO c, r
    .local none, more
    lda c
    cmp #32
    bcs none
    cmp c0
    bcs :+
    sta c0
:   lda r
    clc
    adc #16
    cmp r0
    bcs :+
    sta r0
:   cmp rows
    bcc none
    sta rows
none:
.endmacro
collect:
    lda #18                         ; 14 columns
    sta c0
    lda #0
    sta rows
    lda #$FF
    sta r0
    ALSO c_old, r_old
    ALSO c_mid, r_mid
    ALSO c_hid, r_hid
    lda rows
    sec
    sbc r0
    clc
    adc #15
    cmp #21
    bcc :+
    lda #20
:   sta rows
    lda r0
    sec
    sbc #16
    sta r0
lda r0
    bpl :+
    clc                             ; from the first row of the screen
    adc rows
    sta rows
    lda #0
    sta r0
    bcs :+
    sta rows
:   lda #30
    sec
    sbc r0
    bcs :+
    lda #0
:   cmp rows
    bcs :+
    sta rows
:   jsr start_list
    jsr end_list
    lda #0
    sta n
@row:
    lda n
    cmp rows
    bcc :+
    rts
:   clc
    adc r0
    tax
    lda row_lo,x
    clc
    adc c0
    sta p1
    sta p2
    sta p3
    lda row_hi,x
    adc #>NAME
    sta p1+1
    adc #>(ATTR - NAME)
    sta p2+1
    adc #>(CUR - ATTR)
    sta p3+1
    ldx n
    .repeat 14, q
        ldy #q
        lda (p1),y
        sta BUF+q*32,x
    .endrepeat
    ldy #13
@attr:
    lda (p2),y
    cmp (p3),y
    beq @same
    sta (p3),y
    sty col
    pha
    tya
    clc
    adc p3
    tax
    lda p3+1
    adc #0
    sec
    sbc #>CUR
    tay
    pla
    jsr emit
    ldy col
@same:
    dey
    bpl @attr
    inc n
    jmp @row

half:                               ; A = 1 rows 0-9, 2 the others
    tax
    lda r0
    ldy #0
    dex
    beq :+
    clc
    adc #10
    ldy #10
:   sty nx
    cpx #0
    bne @low
    ldy rows
    cpy #11
    bcc @go
    ldy #10
    bne @go
@low:
    pha
    lda rows
    sec
    sbc #10
    tay
    pla
    bcs @go
    ldy #0
@go:
    sty nrows
    cpy #0
    beq @none
    tay
    lda row_lo,y
    clc
    adc c0
    sta nlo
    lda ctrl                        ; the hidden one
    and #1
    eor #1
    asl
    asl
    ora #$20
    adc row_hi,y
    sta nhi
    lda #1
    sta send
@none:
    rts

; ---------------- the rotozoomer ----------------
; The texture and its colours in the PRG-RAM: 2 bits of a point -> bits 4 and 0, or the 4 pairs of the byte
shades: .byte $00, $01, $10, $11
tints:  .byte $00, $55, $AA, $FF
unpack:
    lda #TEX_BANK
    sta bank8
    sta $5114
    lda #<texture_bits
    sta p1
    lda #>texture_bits
    sta p1+1
    lda #0
    sta k                           ; bank of PRG-RAM
@bank:
    lda k
    sta $5113
    lda #0
    sta p2
    lda #$60
    sta p2+1
@byte:
    ldy #0
    lda (p1),y
    sta val
    ldy #0
:   lda val
    and #3
    tax
    lda shades,x
    sta (p2),y
    lsr val
    lsr val
    iny
    cpy #4
    bne :-
    inc p1
    bne :+
    inc p1+1
:   lda p2
    clc
    adc #4
    sta p2
    bcc @byte
    inc p2+1
    lda p2+1
    cmp #$80
    bne @byte
    inc k
    lda k
    cmp #2
    bne @bank
@colour:                            ; 4x4 points for each: 8 rows of 32 in 16 pages... 4 lines are 2 pages
    lda k
    sta $5113
    lda #0
    sta p2
    lda #$60
    sta p2+1
@line4:
    lda #8
    sta n
@group:
    ldy #0
    lda (p1),y
    sta val
    lda #4
    sta r
@point:
    lda val
    and #3
    tax
    lda p2+1
    sta p3+1
    lda tints,x
    ldx p2
    stx p3
    ldy #3
:   sta (p3),y
    dey
    bpl :-
    ldy #131
:   sta (p3),y
    dey
    cpy #127
    bne :-
    inc p3+1
    ldy #3
:   sta (p3),y
    dey
    bpl :-
    ldy #131
:   sta (p3),y
    dey
    cpy #127
    bne :-
    lsr val
    lsr val
    lda p2
    clc
    adc #4
    sta p2
    dec r
    bne @point
    inc p1
    bne :+
    inc p1+1
:   dec n
    bne @group
    lda #0
    sta p2
    inc p2+1
    inc p2+1
    lda p2+1
    cmp #$80
    bne @line4
    inc k
    lda k
    cmp #4
    bne @colour
    rts

turn:
    lda frames
    sta f_start
    jsr unpack
    lda #0                          ; no more sprites and writes: their memory is for this scene
    sta vnext
    jsr wait
    lda #0
    sta vjob
    lda #$0E
    sta $2001
    lda #0
    ldx #$0F
:   sta made,x
    dex
    bpl :-
    sta third
    sta fade
        lda #>face_names                ; the banks of $8000 start there
    sta way+1
    lda #2
    sta fade_t
    jsr picture                     ; the first picture, while the face is still there
:   lda frames
    sec
    sbc f_start
    cmp #<(LENS_TO_ROTO - LENS_GONE - 12 - 4)
    bcc :-

    lda #0                          ; white. From the NMI to the IRQ
    jsr shade
    inc pal_go
    jsr wait
    jsr wait
    lda #2                          ; the colours of the attributes, not of the ExRAM
    sta $5104
    lda #POINTS
    sta $512B
    lda ctrl
    and #1
    ora #$20                        ; no NMI
    sta ctrl
    sta $2000
    lda #$23
    jsr last_rows
    lda #$27
    jsr last_rows
    lda #0
    sta $2006
    sta $2006
    sta $2005
    sta $2005
    lda ctrl
    sta $2000
    lda #<under
    sta irqv
    lda #>under
    sta irqv+1
    lda #IRQ_LINE
    sta $5203
    bit $5204
    lda #$80
    sta $5204
    lda #0
    sta clock
    sta clock+1
    cli
@next:
    inc pic
    bne :+
    inc pic+1
:   lda way
    clc
    adc #8
    sta way
    bcc :+
    inc way+1
:   lda due
    clc
    adc #3
    sta due
    bcc :+
    inc due+1
:   lda pic
    cmp #<PICTURES
    lda pic+1
    sbc #>PICTURES
    bcs @end
    lda due                         ; too late for this one?
    cmp clock
    lda due+1
    sbc clock+1
    bcc @next
    jsr picture
    jmp @next
@end:
    lda sent
    cmp made
    bne @end
:   lda fade                        ; all white
    cmp #22
    bne :-
    jsr wait
    jsr wait
    jsr wait
    sei
    lda #0
    sta $5204
    bit $2002                       ; the vblank may be still on: no NMI for it
    lda ctrl
    ora #$80
    and #$81
    sta ctrl
    sta ctrl_now
    sta $2000
    lda #1
    sta $5104
    lda #0
    sta gstep
    sta gstep+1
    jmp wait

last_rows:                          ; under the picture: black
    sta $2006
    lda #$80
    sta $2006
    lda #0
    ldx #64
:   sta $2007
    dex
    bne :-
    rts

shade:                              ; palette A in pal
    sta fade
    asl
    asl
    asl
    asl
    tax
    ldy #0
    lda fade
    cmp #16
    bcs @far
:   lda fades,x
    sta pal,y
    inx
    iny
    cpy #16
    bne :-
    rts
@far:
:   lda fades+256,x
    sta pal,y
    inx
    iny
    cpy #16
    bne :-
    rts

; ---------------- the IRQ under the picture ----------------
.segment "LENSWAY"
.repeat 4, p
.ident(.sprintf("send%d", p)):
    .repeat 64, q
        lda SCR+p*$100+q,x
        sta $2007
    .endrepeat
    rts
.endrepeat
.segment "LENS"
.macro PART p, from
    ldx #from
    jsr .ident(.sprintf("send%d", p))
.endmacro
.macro PLACE to                     ; in the hidden name table
    lda ctrl
    and #1
    eor #1
    asl
    asl
    ora #>($2000 + to)
    sta $2006
    lda #<(to)
    sta $2006
.endmacro
under:
    pha
    txa
    pha
    tya
    pha
    lda #6                          ; off. The bits of the left edge stay: jsnes looks at them later
    sta $2001
    bit $2002
    bit $5204
    lda sent
    cmp made
    bne @send
    inc idle
    ldx #2                          ; to the vblank. $2002 could miss it
    ldy #160
:   dey
    bne :-
    dex
    bne :-
    jmp @colours
@send:
    inc sent
    lda #WAY_BANK
    sta $5114
    ldx third
    bne :+
    jmp @first
:   dex
    bne :+
    jmp @second
:   PLACE 640
    PART 2, 128
    PART 2, 192
    PART 3, 0
    PART 3, 64
    PLACE 960
    PART 3, 128
    lda #0
    sta third
    lda ctrl
    eor #1
    sta ctrl
    lda new
    sta gstep
    lda new+1
    sta gstep+1
    jmp @colours
@first:
    PLACE 0
    PART 0, 0
    PART 0, 64
    PART 0, 128
    PART 0, 192
    PART 1, 0
    inc third
    jmp @colours
@second:
    PLACE 320
    PART 1, 64
    PART 1, 128
    PART 1, 192
    PART 2, 0
    PART 2, 64
    inc third
@colours:                           ; in the vblank by now
    lda pal_go
    beq :+
    lda #$3F
    sta $2006
    lda #0
    sta $2006
    sta pal_go
    .repeat 16, q
        lda pal+q
        sta $2007
    .endrepeat
:   lda #0
    sta $2006
    sta $2006
    lda ctrl
    sta $2000
    lda #0
    sta $2005
    sta $2005
    lda #$0E
    sta $2001
    inc clock
    bne :+
    inc clock+1
:   jsr fading
    jsr music_tick
    lda bank8
    sta $5114
    inc frames
    pla
    tay
    pla
    tax
    pla
    rti

fading:
    lda fade
    cmp #7
    bcc @go                         ; from white, when there is a picture
    bne @go
    lda clock
    cmp #<FADE_AT
    lda clock+1
    sbc #>FADE_AT
    bcc @end
@go:
    cmp #22
    beq @end
    lda gstep+1
    cmp #3
    bcc @end
    dec fade_t
    bne @end
    ldy #2
    lda fade
    cmp #6
    bcc :+
    ldy #7
:   sty fade_t
    clc
    adc #1
    jsr shade
    inc pal_go
@end:
    rts

; ---------------- a picture ----------------
.macro COLUMNS gen, from            ; low bytes of the pointers, and the code for the high ones
    .local loop, same
    lda #$FF
    sta hh
    ldx #from
    ldy #0
loop:
    lda cv+1
    lsr                             ; carry = second line of a page
    lda cu+1
    and #127
    bcc :+
    ora #128
:   sta pt,x
    lda cv+1
    and #127
    lsr
    cmp hh
    beq same                        ; the column before has loaded it
    sta hh
    sta gen+1,y                     ; lda pages+hh,x
    lda #$BD
    sta gen,y
    lda #>pages
    sta gen+2,y
    iny
    iny
    iny
same:
    lda #$85                        ; sta pointer+1
    sta gen,y
    iny
    txa
    clc
    adc #pt+1
    sta gen,y
    iny
    lda cu
    clc
    adc du
    sta cu
    lda cu+1
    adc du+1
    sta cu+1
    lda cv
    clc
    adc dv
    sta cv
    lda cv+1
    adc dv+1
    sta cv+1
    inx
    inx
    cpx #from+64
    beq :+
    jmp loop
:
    lda #$60
    sta gen,y
.endmacro

.macro LINE                         ; the pointers for the line at u, v; Y = what to add to them. Then the next line
    lda v+1
    and #127
    lsr
    tax
    lda u+1
    and #127
    bcc :+
    ora #128
:   sta base
    jsr GEN0
    jsr GEN1
    ldy base
    lda u
    clc
    adc xa
    sta u
    lda u+1
    adc xa+1
    sta u+1
    lda v
    clc
    adc ya
    sta v
    lda v+1
    adc ya+1
    sta v+1
.endmacro

.macro QUARTER to, from             ; to = from + from / 4
    lda from+1
    cmp #$80
    ror
    sta to+1
    lda from
    ror
    sta to
    lda to+1
    cmp #$80
    ror to+1
    ror to
    lda to
    clc
    adc from
    sta to
    lda to+1
    adc from+1
    sta to+1
.endmacro

.macro LOWER p
    .repeat 32, q
        lda (pt+4*q),y
        asl
        ora (pt+4*q+2),y
        ora TOP+q
        sta SCR+p*$100+q,x
    .endrepeat
    jmp lower_done
.endmacro

picture:
    lda #WAY_BANK
    sta bank8
    sta $5114
    lda way
    sta cu
    lda way+1
    sta cu+1
    ldy #7
:   lda (cu),y
    sta u,y
    dey
    bpl :-
    lda #0
    sta $5113
    lda #1                          ; PRG-RAM
    sta bank8
    sta $5114
    QUARTER du, ya
    lda #0
    sec
    sbc xa
    sta cu
    lda #0
    sbc xa+1
    sta cu+1
    QUARTER dv, cu
    lda #0
    sta cu
    sta cu+1
    sta cv
    sta cv+1
    sta row
    COLUMNS GEN0, 0
    COLUMNS GEN1, 64
picture_row:
    lda row
    beq @space
    cmp #10
    beq @space
    cmp #20
    bne @upper
@space:                             ; until the third of the picture before has gone
    lda made
    sec
    sbc sent
    cmp #3
    bcs @space
@upper:
    LINE
    .repeat 32, q
        lda (pt+4*q),y
        asl
        ora (pt+4*q+2),y
        asl
        asl
        sta TOP+q
    .endrepeat
    lda row
    lsr
    bcc :+
    jsr tint
:   LINE
    lda row
    and #7
    asl
    asl
    asl
    asl
    asl
    tax
    lda row
    cmp #8
    bcc @page0
    cmp #16
    bcc @page1
    cmp #24
    bcc @page2
    jmp lower3
@page0:
    jmp lower0
@page1:
    jmp lower1
@page2:
    jmp lower2
lower0: LOWER 0
lower1: LOWER 1
lower2: LOWER 2
lower3: LOWER 3
lower_done:
    inc row
    lda row
    cmp #10
    beq @sent
    cmp #20
    beq @sent
    cmp #28
    beq @last
    jmp picture_row
@sent:
    inc made
    jmp picture_row
@last:
    ldx #55
:   lda TINTS,x
    sta SCR+896,x
    dex
    bpl :-
    lda #0
    ldx #7
:   sta SCR+952,x
    dex
    bpl :-
    lda pic
    clc
    adc #<1001
    sta new
    lda pic+1
    adc #>1001
    sta new+1
    inc made
    rts

; The colours of a row of squares of 16x16, from the point in their middle: the same pointers in the other two banks
.macro PAIR m1, m2, add
    .repeat 8, q
        lda (pt+2*(8*q+2)),y
        and #m1
        sta at
        lda (pt+2*(8*q+6)),y
        and #m2
        ora at
        .if add
            ora TINTS+q,x
        .endif
        sta TINTS+q,x
    .endrepeat
.endmacro
tint:
    lda #2
    sta $5113
    lda #3
    sta bank8
    sta $5114
    lda row
    asl
    and #$38
    tax
    lda row
    and #2
    beq :+
    jmp @lower
:   PAIR $03, $0C, 0
    jmp @done
@lower:
    PAIR $30, $C0, 1
@done:
    lda #0
    sta $5113
    lda #1
    sta bank8
    sta $5114
    rts
