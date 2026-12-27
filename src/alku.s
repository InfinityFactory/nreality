; Part 00, ALKU: the opening texts, then the horizon moving under the credits
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; The horizon is still in the name tables and the scroll moves it, one pixel every 9.6 frames.
; The texts must not move: each has 8 sets of tiles, shifted by 0-7 pixels, and every 8 pixels its
; squares go one column to the right. The changes of a step are written as code in RAM, which the
; NMI then runs: the fastest way to have them all in the same vblank.
.export alku, alku_load, sync
.exportzp cur                       ; for the tests
.import wait
.importzp frames, vjob, ctrl, scrollx, morder, mrow, pal_go
.import code, pal

SPEED = 6785                        ; pixels per frame * 65536: 256 in 9*320 frames at 70 Hz

.zeropage
px:      .res 2                     ; position of the horizon, 0-256
frac:    .res 2
moving:  .res 1
cur:     .res 1                     ; text on the screen, $FF = none
want:    .res 1                     ; text that should be there
gp:      .res 2                     ; where the generated code goes
tp:      .res 2                     ; runs of the text
pp:      .res 2                     ; data of the picture, low byte always 0
coarse:  .res 1                     ; column of the left edge
shown:   .res 1                     ; column when the text was last written
row:     .res 1
col:     .res 1                     ; 0-63 over both screens
count:   .res 1
left:    .res 1
exbyte:  .res 1
hi:      .res 1
lo:      .res 1
plev:    .res 1                     ; fade steps of picture and text
tlev:    .res 1
delay:   .res 1

.segment "RODATA"
.align 256
alku_nam: .incbin "build/alku.nam"  ; two screens of 1024 bytes, as in video memory
alku_exr: .incbin "build/alku.exr"
.include "build/alku.inc"
; places in the music: 0-7 the texts, 8 a credit without text, 9 the ships, 10 the explosion, 11 the title
sync_order: .byte $02, $03, $03, $04, $05, $06, $07, $08, $09, $0B, $0D, $0E
sync_row:   .byte $00, $00, $2F, $2F, $2F, $2F, $2F, $2F, $2F, $2F, $00, $00

.code
.macro EMIT value                   ; Y = offset from gp
    lda value
    sta (gp),y
    iny
.endmacro

; gp += Y
advance:
    tya
    clc
    adc gp
    sta gp
    bcc :+
    inc gp+1
:   rts

; Offset of row, col in a screen -> hi, lo; hi has the second screen too
address:
    lda row
    lsr
    lsr
    lsr
    sta hi
    lda col
    and #32
    lsr
    lsr
    lsr
    ora hi
    sta hi
    lda row
    asl
    asl
    asl
    asl
    asl
    sta lo
    lda col
    and #31
    ora lo
    sta lo
    rts

; Code that sets the video address of row, col
emit_address:
    jsr address
    EMIT #$A9                       ; lda #high
    lda hi
    ora #$20
    sta (gp),y
    iny
    EMIT #$8D                       ; sta $2006
    EMIT #$06
    EMIT #$20
    EMIT #$A9                       ; lda #low
    EMIT lo
    EMIT #$8D                       ; sta $2006
    EMIT #$06
    EMIT #$20
    rts

; sta $5C00 + row, col
emit_ex:
    EMIT #$8D
    EMIT lo
    lda hi
    and #3
    ora #$5C
    sta (gp),y
    iny
    rts

; lda #byte of the picture: A = high byte of its address
emit_picture:
    sta pp+1
    EMIT #$A9
    tya
    tax
    ldy lo
    lda (pp),y
    pha
    txa
    tay
    pla
    sta (gp),y
    iny
    rts

; Puts the picture back in count squares from row, col
restore:
    lda col
    pha
    lda count
    sta left
    ldy #0
@names:
    jsr emit_address
@name:
    jsr address
    lda hi
    clc
    adc #>alku_nam
    jsr emit_picture
    EMIT #$8D                       ; sta $2007
    EMIT #$07
    EMIT #$20
    inc col
    dec left
    beq :+
    lda col
    and #31
    bne @name
    beq @names                      ; goes on in the other screen
:   jsr advance                     ; both halves together may not fit in Y
    ldy #0
    pla
    sta col
    lda count
    sta left
:   jsr address
    lda hi
    and #3
    clc
    adc #>alku_exr
    jsr emit_picture
    jsr emit_ex
    inc col
    dec left
    bne :-
    jmp advance

; X = text -> tp at its first run, exbyte
open_text:
    lda text_lo,x
    sta tp
    lda text_hi,x
    sta tp+1
    ldy #0
    lda px
    and #7
    clc
    adc (tp),y
    ora #$C0                        ; palette 3
    sta exbyte
    inc tp
    bne :+
    inc tp+1
:   rts

; Next run -> row, col, count. A = column of the left edge. Z set = no more runs
next_run:
    sta col
    ldy #0
    lda (tp),y
    beq @end
    sta row
    iny
    lda (tp),y
    clc
    adc col
    sta col
    iny
    lda (tp),y
    sta count
    lda tp
    clc
    adc #3
    sta tp
    bcc :+
    inc tp+1
:   lda #1
@end:
    rts

begin:
    lda #<code
    sta gp
    lda #>code
    sta gp+1
    rts

; The text leaves: the picture again under all of it. It is black by now, so a large one can take
; more than a frame
gen_hide:
    ldx cur
    jsr open_text
@run:
    lda shown
    jsr next_run
    beq @end
    jsr restore
    lda gp+1
    cmp #>(code + 512)
    bcc @run
    ldy #0
    EMIT #$60                       ; rts
    inc vjob
    jsr wait
    jsr begin
    jmp @run
@end:
    rts

; The column left behind by each run
gen_trail:
    ldx cur
    jsr open_text
@run:
    lda shown
    jsr next_run
    beq @end
    lda #1
    sta count
    jsr restore
    jmp @run
@end:
    rts

; The numbers of the text's tiles
gen_names:
    ldx cur
    jsr open_text
    ldy #0
    EMIT #$A2                       ; ldx #0
    EMIT #$00
    jsr advance
@run:
    lda coarse
    jsr next_run
    beq @end
    ldy #0
@address:
    jsr emit_address
@tile:
    EMIT #$8E                       ; stx $2007
    EMIT #$07
    EMIT #$20
    EMIT #$E8                       ; inx
    inc col
    dec count
    beq :+
    lda col
    and #31
    bne @tile
    beq @address
:   jsr advance
    jmp @run
@end:
    rts

; Their bank, which depends on the last 3 bits of the scroll
gen_banks:
    ldx cur
    jsr open_text
    ldy #0
    EMIT #$A9                       ; lda #exbyte
    EMIT exbyte
    jsr advance
@run:
    lda coarse
    jsr next_run
    beq @end
    jsr address
    ldy #0
:   jsr emit_ex
    inc col
    lda lo                          ; next square, round the end of the row
    and #$E0
    sta lo
    lda col
    and #31
    ora lo
    sta lo
    dec count
    bne :-
    jsr advance
    jmp @run
@end:
    rts

; One frame: moves the horizon if it is time to, and changes the text if asked
tick:
    jsr wait
    lda #0
    sta delay                       ; 1 = there is something new to show
    lda moving
    beq @text
    lda frac
    clc
    adc #<SPEED
    sta frac
    lda frac+1
    adc #>SPEED
    sta frac+1
    bcc @text
    inc delay
    inc px
    bne @text
    inc px+1
    lda #0
    sta moving                      ; end of the picture
@text:
    lda px+1
    lsr                             ; carry = 256
    lda px
    ror
    lsr
    lsr
    sta coarse
    jsr begin
    lda want
    cmp cur
    beq @same
    inc delay
    lda cur
    bmi :+
    jsr gen_hide
:   lda want
    sta cur
    bmi @commit
    bpl @all
@same:
    lda delay
    beq @done
    lda cur
    bmi @commit
    lda coarse
    cmp shown
    beq @banks
    jsr gen_trail
@all:
    jsr gen_names
@banks:
    jsr gen_banks
@commit:
    ldy #0
    EMIT #$60                       ; rts
    lda coarse
    sta shown
    lda px
    sta scrollx
    lda px+1
    ora #$80
    sta ctrl
    inc vjob
@done:
    rts

; Palettes for the fade steps plev, tlev
colours:
    lda plev
    asl
    asl
    asl
    adc plev
    tay
    ldx #0
:   lda #$0F
    sta pal,x
    lda pic_pal,y
    sta pal+1,x
    lda pic_pal+1,y
    sta pal+2,x
    lda pic_pal+2,y
    sta pal+3,x
    iny
    iny
    iny
    txa
    clc
    adc #4
    tax
    cpx #12
    bne :-
    lda #$0F
    sta pal+12
    lda tlev
    asl
    adc tlev
    tay
    lda txt_pal,y
    sta pal+13
    lda txt_pal+1,y
    sta pal+14
    lda txt_pal+2,y
    sta pal+15
    inc pal_go
    rts

; X frames
pause:
    txa
    pha
    jsr tick
    pla
    tax
    dex
    bne pause
    rts

; Until the music gets to place X of the table
sync:
    txa
    pha
    jsr tick
    pla
    tax
    lda morder
    cmp sync_order,x
    bcc sync
    bne :+
    lda mrow
    cmp sync_row,x
    bcc sync
:   rts

; X = text: comes, stays, goes
show:
    stx want
    lda #0
    sta tlev
@in:
    inc tlev
    jsr colours
    ldx #7                          ; 64 frames at 70 Hz for the 8 steps
    jsr pause
    lda tlev
    cmp #8
    bne @in
    ldx #250                        ; 300 frames at 70 Hz, less one step
    lda moving
    beq :+
    ldx #225                        ; 30 pixels of the original
:   jsr pause
@out:
    dec tlev
    jsr colours
    ldx #7
    jsr pause
    lda tlev
    bne @out
    lda #$FF
    sta want
    jmp tick

; The horizon in both screens, still black. Takes more than a frame: video and NMI are off
alku_load:
    lda #$44
    sta $5105                       ; two name tables side by side
    lda #FIRST_BANK / 2
    sta $5127                       ; for the first tiles of row 0
    sta $512B
    lda #2
    sta $5104
    lda #$20
    sta $2006
    lda #0
    sta $2006
    sta pp
    lda #>alku_nam
    sta pp+1
    ldy #0
    ldx #8
:   lda (pp),y
    sta $2007
    iny
    bne :-
    inc pp+1
    dex
    bne :-
:   lda alku_exr,x
    sta $5C00,x
    lda alku_exr+$100,x
    sta $5D00,x
    lda alku_exr+$200,x
    sta $5E00,x
    lda alku_exr+$300,x
    sta $5F00,x
    inx
    bne :-
    lda #1
    sta $5104
    lda #$FF
    sta cur
    sta want
    jmp colours

alku:
    ldx #0
    jsr sync
    ldx #0
    jsr show                        ; A Future Crew Production
    ldx #1
    jsr sync
    ldx #1
    jsr show                        ; First Presented
    ldx #2
    jsr sync
    ldx #2
    jsr show
    ldx #3
    jsr sync
    inc moving
@horizon:
    inc plev
    jsr colours
    ldx #14                         ; 128 frames at 70 Hz for the 8 steps
    jsr pause
    lda plev
    cmp #8
    bne @horizon

    lda #4                          ; the credits
:   pha
    tax
    jsr sync
    pla
    pha
    tax
    dex
    jsr show
    pla
    clc
    adc #1
    cmp #8
    bne :-

    rts
