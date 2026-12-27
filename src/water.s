; Part 12, WATER: the mirror balls, and the sword that runs in front of them
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; The sword is a texture of 64 rows in the PRG-RAM (tools/water.py). Each row is a ring of 128 columns, written twice, so that code can read 128
; columns from any place with an index. A step brings one new column. For each of the squares that the sword can reach there is code, made at the start:
; it reads the shades of the four quarters and the palette, and finds the tile. With nothing there, the square shows the sea.
; The result goes to the screen in this order: half of the names, in the name table that is not seen; the ExRAM, under the squares already drawn;
; the other half of the names, and the two name tables change place. So all the squares change in the same frame. Up to 23 pictures in a second.
.export water
.import wait, code, pal
.importzp vjob, vnext, bank8, irqv, pal_go, ctrl, scrollx, gstep, morder, mrow, mplay

WATER_BANK = 111                    ; where cfg/mmc5.cfg puts this code. The two banks of the data follow
HOME   = $80 | WATER_BANK
DATA   = $80 | 112
CODES  = 2                          ; banks of the PRG-RAM: 0 and 1 the texture, 2 and 3 the code of the squares
SPLIT  = 160                        ; squares in the first one
LENGTH = 51                         ; bytes of code for each
LINE   = 206                        ; the ExRAM is written from here on, 21 lines
SCREEN = $8000 + ROOM - $2000       ; in the second bank
LOWERS = 49

.segment "ZP12": zeropage
ptr:     .res 2                     ; next byte of the texture, and its bank
bank:    .res 1
from:    .res 2
to:      .res 2
to2:     .res 2
square:  .res 2
byte:    .res 1
step:    .res 2
times7:  .res 21                    ; of each value of the texture: its shade * 7, its shade, its palette
times1:  .res 21
palettes: .res 21
mix:     .res 1                     ; palette of the square
; of the NMI and of the IRQ
window:  .res 1                     ; bank at $A000
run:     .res 1                     ; not 0 = the sword moves
part:    .res 2                     ; fraction of a step
due:     .res 1                     ; steps to make
state:   .res 1                     ; 1 = a picture is ready, 2 = half of its names are written, 3 = the ExRAM too. 0 = shown
hidden:  .res 1                     ; 4 or 0: high byte of the name table that is not seen
era:     .res 1                     ; changes of palette done
fade:    .res 1                     ; palette in use, and last one to reach
fade_to: .res 1
fade_t:  .res 1                     ; frames to the next, and between two
fade_n:  .res 1
last_zp:

.segment "TILES2D"
    .incbin "build/water.chr"
.segment "WATDAT"
    .incbin "build/water.dat"
    .incbin "build/water.geo"

.code
water:
    lda #HOME
    sta $5115
    jsr main
    lda #$80 | 125                  ; the usual data
    sta $5115
    rts

.segment "WATER"
.include "build/water.inc"
.include "build/water.out"

; These run in the RAM, because the code of the squares takes the place of this bank
stubs:
    lda #HOME                       ; in every NMI
    sta $5115
    jsr job
    lda window
    sta $5115
    rts
irq_stub:
    pha
    lda #HOME
    sta $5115
    jsr under
    lda window
    sta $5115
    pla
    rti
draw_stub:                          ; Y = step mod 128
    lda #CODES
    sta window
    sta $5115
    clc
    jsr $A000
    lda #CODES + 1
    sta window
    sta $5115
    jsr $A000
    lda #HOME
    sta window
    sta $5115
    rts
stubs_end:
IRQ    = code + (irq_stub - stubs)
draw   = code + (draw_stub - stubs)
lower_banks = code + (stubs_end - stubs)
lower_names = lower_banks + LOWERS
NAMES  = lower_names + LOWERS       ; of the squares
BANKS  = NAMES + SQUARES
    .assert BANKS + SQUARES <= code + 1216, error, "too many squares"

under:                              ; IRQ
    lda $5204
    lda state
    cmp #2
    bne :+
    jsr banks
    inc state
:   lda fade
    cmp fade_to
    beq @end                        ; the fade is made here: with half of the names there is no time for it in the vblank
    txa
    pha
    tya
    pha
    dec fade_t
    bne @same
    lda fade_n
    sta fade_t
    lda fade
    cmp fade_to
    bcs :+
    inc fade
    bne :++
:   dec fade
:   lda fade
    asl
    asl
    asl
    asl
    ldx era
    beq :+
    adc #fadel - fades              ; C = 0
:   tax
    ldy #0
:   lda fades,x
    sta pal,y
    inx
    iny
    cpy #16
    bne :-
    inc pal_go
@same:
    pla
    tay
    pla
    tax
@end:
    rts

job:
    lda state
    beq @time
    cmp #1
    bne :+
    jsr names0
    inc state
    bne @time
:   cmp #3
    bne @time
    jsr names1
    lda #0
    sta state
    lda hidden
    eor #4
    sta hidden
    lda ctrl
    eor #1
    sta ctrl
    lda step
    sta gstep
    lda step+1
    sta gstep+1
    ldx era
    cpx #2
    beq @time
    lda gstep
    cmp eras,x
    lda gstep+1
    sbc #0
    bcc @time
    inc era
    inc pal_go
    txa
    bne :+
    lda fadel5+13                   ; from hot fire to green stones
    sta pal+13
    lda fadel5+14
    sta pal+14
    lda fadel5+15
    sta pal+15
    bne @time
:   lda fadel5+5                    ; from red to brown
    sta pal+5
@time:
    lda run
    beq :+
    lda part
    clc
    adc #<STEP
    sta part
    lda part+1
    adc #>STEP
    sta part+1
    bcc :+
    inc due
:   rts
eras: .byte COOL, BROWN

; A = palette to reach, X = frames to the first change, Y = between two
start_fade:
    stx fade_t
    sty fade_n
    sta fade_to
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

; One step: a new column for the 64 rows
feed:
    lda bank
    sta bank8
    sta $5114
    lda #0
    sta $5113
    lda step
    and #127
    sta to
    ora #128
    sta to2
    inc step
    bne :+
    inc step+1
:   ldx #1                          ; two halves, 32 rows in each bank
    stx square
@half:
    lda #$60
    sta to+1
    sta to2+1
    ldy #0
@run:
    lda (ptr),y
    inc ptr
    bne :+
    inc ptr+1
    ldx ptr+1
    cpx #$A0
    bne :+
    ldx #$80
    stx ptr+1
    ldx #DATA + 1
    stx bank
    stx bank8
    stx $5114
:   cmp #$FF
    beq @rest
    sta byte
    lsr
    lsr
    lsr
    lsr
    lsr
    tax
    lda byte
    and #31
:   sta (to),y
    sta (to2),y
    inc to+1
    inc to2+1
    dex
    bpl :-
    bit to+1                        ; $80 = the end of the bank
    bpl @run
@done:
    lda #1
    sta $5113
    dec square
    bpl @half
    lda #0                          ; the texture in its place, from $6000 to $9FFF
    sta $5113
    lda #1
    sta bank8
    sta $5114
    rts
@rest:
    lda #0
:   sta (to),y
    sta (to2),y
    inc to+1
    inc to2+1
    bit to+1
    bpl :-
    bmi @done

; The code of a square. The places of the texture, the addresses of the results and the tile of the sea are filled in
model:
    ldx $6000,y                     ; palette
    lda palettes,x
    sta mix
    ldx $6000,y                     ; lower quarters
    lda times7,x
    ldx $6000,y
    adc times1,x
    tax
    lda lower_banks,x
    ora mix
    sta BANKS
    lda lower_names,x
    ldx $6000,y                     ; upper quarters
    adc times7,x
    ldx $6000,y
    adc times1,x
    bne :+
    lda #0                          ; nothing: the sea
    sta BANKS
    lda #0
:   sta NAMES
    .assert * - model = LENGTH, error, "code of a square"
spots: .byte 29, 34, 7, 12, 0       ; where the 5 places go

next:
    ldy #0
    lda (from),y
    inc from
    bne :+
    inc from+1
:   tay
    rts

compile:
    lda #<(SCREEN + 1600)
    sta from
    lda #>(SCREEN + 1600)
    sta from+1
    lda #CODES
    sta $5113
    lda #0
    sta square
    sta square+1
    sta to
    lda #$60
    sta to+1
@square:
    ldy #LENGTH - 1
:   lda model,y
    sta (to),y
    dey
    bpl :-
    ldx #0
@look:
    jsr next
    sta byte
    jsr next
    beq @none
    ldy spots,x
    iny
    iny
    sta (to),y
    dey
    lda byte
    sta (to),y
    jmp @more
@none:                              ; the sword never comes here: ldx #0, nop
    ldy spots,x
    lda #$A2
    sta (to),y
    iny
    lda #0
    sta (to),y
    iny
    lda #$EA
    sta (to),y
@more:
    inx
    cpx #5
    bne @look
    jsr next
    ldy #42
    sta (to),y
    jsr next
    ldy #47
    sta (to),y
    lda #<BANKS
    clc
    adc square
    ldy #24
    sta (to),y
    ldy #44
    sta (to),y
    lda #>BANKS
    adc square+1
    ldy #25
    sta (to),y
    ldy #45
    sta (to),y
    lda #<NAMES
    clc
    adc square
    ldy #49
    sta (to),y
    lda #>NAMES
    adc square+1
    iny
    sta (to),y
    lda to
    clc
    adc #LENGTH
    sta to
    bcc :+
    inc to+1
:   ldy #0
    lda #$60                        ; rts, if it is the last
    sta (to),y
    inc square
    bne :+
    inc square+1
:   lda square
    cmp #SPLIT
    bne :+
    lda square+1
    bne :+
    lda #CODES + 1
    sta $5113
    sty to
    lda #$60
    sta to+1
:   lda square
    cmp #<SQUARES
    lda square+1
    sbc #>SQUARES
    bcs :+
    jmp @square
:   rts

screen_names:                       ; A = high byte of the name table
    sta byte
    jsr wait                        ; the NMI must not come between the writes to $2006 and to $2007
    lda byte
    ldx #0
    sta $2006
    stx $2006
    ldy #96
    jsr zeros
:   lda SCREEN,x
    sta $2007
    inx
    bne :-
:   lda SCREEN+$100,x
    sta $2007
    inx
    bne :-
:   lda SCREEN+$200,x
    sta $2007
    inx
    bne :-
:   lda SCREEN+$300,x
    sta $2007
    inx
    cpx #<800
    bne :-
    ldy #64
zeros:
    lda #0
:   sta $2007
    dey
    bne :-
    rts

main:
    lda #0                          ; the screen is black
    sta $2001
    ldx #<(last_zp - ptr - 1)
:   sta ptr,x
    dex
    bpl :-
    sta gstep
    sta gstep+1
    sta scrollx
    lda #2                          ; page of 256K of the tiles
    sta $5130
    sta $5104
    lda #DATA + 1
    sta bank8
    sta $5114
    ldx #0
:   lda #63                         ; around the picture: the last bank, empty
    sta $5C00,x
    sta $5F00,x
    inx
    bne :-
:   lda SCREEN+800,x
    sta $5C60,x
    lda SCREEN+800+$100,x
    sta $5D60,x
    lda SCREEN+800+$200,x
    sta $5E60,x
    inx
    bne :-
:   lda SCREEN+800+$300,x
    sta $5F60,x
    inx
    cpx #<800
    bne :-
    lda #1
    sta $5104
    lda #$20
    jsr screen_names
    lda #$24
    jsr screen_names
    ldx #20
:   lda shade7,x
    sta times7,x
    lda shade1,x
    sta times1,x
    lda palette,x
    sta palettes,x
    dex
    bpl :-
    ldx #stubs_end - stubs - 1
:   lda stubs,x
    sta code,x
    dex
    bpl :-
    ldx #LOWERS - 1
:   lda lower_bank,x
    sta lower_banks,x
    lda lower_name,x
    sta lower_names,x
    dex
    bpl :-
    lda #HOME
    sta window
    lda #4
    sta hidden
    lda #<IRQ
    sta irqv
    lda #>IRQ
    sta irqv+1
    lda #$80
    sta ctrl
    lda #1
    sta vnext
    sta vjob
    jsr wait
    lda #$0E
    sta $2001
    lda #LINE
    sta $5203
    lda $5204
    lda #$80
    sta $5204
    cli

    ldx #$58
    ldy #0
    jsr until
    lda #5                          ; from black, in 126/70 s
    ldx #11
    ldy #21
    jsr start_fade
    jsr compile                     ; there is time for this now
    ldx #1                          ; the texture is empty
@bank:
    stx $5113
    lda #0
    sta to
    lda #$60
    sta to+1
    ldy #0
    tya
:   sta (to),y
    iny
    bne :-
    inc to+1
    bit to+1
    bpl :-
    dex
    bpl @bank
    lda #DATA
    sta bank
    lda #>$8000
    sta ptr+1
    ldy mplay
    bne :+
    ldx #120                        ; without music
@pause:
    jsr wait
    dex
    bne @pause
:   ldx #$59
    ldy #16
    jsr until
    lda #1
    sta run
@step:
    jsr ending
    jsr last
    bcs @step                       ; nothing moves any more
    lda due
    beq @step
    lda state                       ; the picture before must be out
    bne @step
@feed:
    dec due
    jsr feed
    jsr last
    bcs :+
    lda due                         ; late: two steps in a picture
    bne @feed
:   lda step
    and #127
    tay
    jsr draw
    inc state
    bne @step

last:                               ; C = 1 after the last step
    lda step
    cmp #<(STEPS-1)
    lda step+1
    sbc #>(STEPS-1)
    rts

ending:                             ; order 5B row 53, or the last step without music
    lda fade_to
    beq @black
    lda mplay
    bne @music
    jsr last
    bcs @out
    rts
@music:
    ldx morder
    cpx #$5B
    bcc @end
    bne @out
    lda mrow
    cmp #53
    bcc @end
@out:
    lda #0                          ; to black, in 64/70 s
    ldx #6
    ldy #11
    jmp start_fade
@black:
    lda fade
    bne @end
    pla                             ; out of the loop
    pla
    sei
    lda #0
    sta $5204
    lda #$80                        ; the next part starts from the first name table
    sta ctrl
    jsr wait
    lda #0
    sta vnext
    jsr wait
    lda #0
    sta vjob
@end:
    rts
