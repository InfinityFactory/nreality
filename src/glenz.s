; Part 04, GLENZ: transparent solids, from 12 to 20 pictures per second
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; Each picture is unpacked in the PRG-RAM. Its names go to the hidden name table, 7 rows in each
; vblank; its attributes are copied behind the beam in the last frame, then the name tables take
; turns. tools/glenz.py makes the stream and gives each picture the frames it needs.
.export glenz
.import wait, code, pal
.importzp frames, vjob, gstep, pal_go, ctrl, scrollx, morder, mrow

GLENZ_BANK = 48                     ; where cfg/mmc5.cfg puts the stream
NAMES = $6000                       ; the picture, in PRG-RAM: names and attributes
ATTRS = $6400
BLANK = $80 | 63                    ; full tiles in the first page of CHR, empty ones in the others; the third palette, black in the title
ROWS  = 7                           ; in a vblank
FEWER = 4                           ; the same, when the palettes change too

.zeropage
src:     .res 2
dn:      .res 2                     ; into NAMES and ATTRS
da:      .res 2
gbank:   .res 1
due:     .res 1                     ; frame that shows the picture
first:   .res 1
count:   .res 1
rowsnow: .res 1                     ; for the NMI
rownow:  .res 1
n:       .res 1
per:     .res 1                     ; rows in a vblank, for this picture
name:    .res 1
top:     .res 1                     ; shutters
low:     .res 1
vec:     .res 2

.segment "GLENZ"
pictures: .incbin "build/glenz.bin"

.segment "CODE3"                    ; after all the rest: the code of the pictures must not move
closing:                            ; the last frame of the shutters: all the colours black, for the empty tiles that follow
    lda n
    cmp #SHUTTER - 1
    bne :++
    lda #$0F
    ldx #15
:   sta pal,x
    dex
    bpl :-
    inc pal_go
:   jmp wait

.code
.include "build/glenz.inc"

; Copies `rows` rows of 32 bytes from X (offset in the page), one routine for each page
.macro COPY label, from, to, rows, fixed
    .local done
    .repeat 4, q
    .ident(.concat(label, .string(q))):
        .repeat 32, i
            lda from+q*256+i,x
            .if fixed
            sta to
            .else
            sta to+q*256+i,x
            .endif
        .endrepeat
        dec rows
        beq :+
        txa
        clc
        adc #32
        tax
        bcs :++
        jmp .ident(.concat(label, .string(q)))
:       jmp done
:
    .endrepeat
done:
    rts
.endmacro

    COPY "names", NAMES, $2007, rowsnow, 1
    COPY "attrs", ATTRS, $5C00, rowsnow, 0

names_lo: .byte <names0, <names1, <names2, <names3
names_hi: .byte >names0, >names1, >names2, >names3
attrs_lo: .byte <attrs0, <attrs1, <attrs2, <attrs3
attrs_hi: .byte >attrs0, >attrs1, >attrs2, >attrs3

; Called by the NMI: rowsnow rows from rownow -> the name table in `low`
upload:
    lda rownow
    lsr
    lsr
    lsr
    tay
    ora low
    sta $2006
    lda rownow
    asl
    asl
    asl
    asl
    asl
    sta $2006
    tax
    jmp (vec)

; Called by the NMI: rows of the title turn black, up to `top` and from `low`
shutters:
    lda #BLANK
    ldy first
    cpy top
    bcs :+
    jsr blank
    inc first
    bne shutters
:   ldy count
    cpy low
    beq :+
    dey
    sty count
    jsr blank
    jmp shutters
:   rts

blank:                              ; row Y
    tya
    lsr
    lsr
    lsr
    ora #$5C
    sta da+1
    tya
    asl
    asl
    asl
    asl
    asl
    sta da
    ldy #31
    lda #BLANK
:   sta (da),y
    dey
    bpl :-
    rts

glenz:
:   lda morder                      ; order 2, row 45 of the second song
    cmp #2
    bcc :-
    bne :+
    lda mrow
    cmp #45
    bcc :-
:   lda #$4C                        ; code = jmp shutters
    sta code
    lda #<shutters
    sta code+1
    lda #>shutters
    sta code+2
    lda #0
    sta n
    sta first
    sta scrollx
    lda #30
    sta count
@shut:
    ldx n
    lda shut_top,x
    sta top
    lda shut_low,x
    sta low
    txa                             ; the colours change every 8 frames, 4 times
    and #7
    bne @same
    cpx #32
    bcs @same
    txa
    asl
    tay
    ldx #0
:   lda grey_pal,y
    sta pal,x
    iny
    inx
    cpx #16
    bne :-
    inc pal_go
@same:
    inc vjob
    jsr closing                     ; `wait`, but black for all the colours in the last frame
    inc n
    lda n
    cmp #SHUTTER
    bne @shut

    ; all black: other tiles, two name tables, the PRG-RAM
    lda #2
    sta $5130                       ; third page of CHR
    sta $5102
    lda #1
    sta $5103                       ; PRG-RAM open to writes
    lda #$44
    sta $5105
    lda #0
    sta $5113
    tax
:   sta NAMES,x
    sta NAMES+$100,x
    sta NAMES+$200,x
    sta NAMES+$300,x
    sta ATTRS,x
    sta ATTRS+$100,x
    sta ATTRS+$200,x
    sta ATTRS+$300,x
    inx
    bne :-
    lda #<upload
    sta code+1
    lda #>upload
    sta code+2
    lda #$80 | GLENZ_BANK
    sta gbank
    jsr open
    lda frames
    sta due

@picture:
    ldy #0
    lda (src),y
    bne :+
    lda #$80 | 125                  ; the end: the usual data
    sta $5115
    rts
:   cmp #$FF
    bne :+
    inc gbank
    jsr open
    jmp @picture
:   clc
    adc due
    sta due
    iny
    lda (src),y
    sta first
    iny
    lda (src),y
    sta count
    iny
    lda (src),y
    sta top                         ; palettes
    ldx #ROWS
    tay
    bmi :+
    ldx #FEWER
:   stx per
    lda #4
    jsr skip
    jsr unpack
    lda count
    beq @still
    lda first
    sta rownow
@part:
    lda ctrl                        ; the hidden name table
    and #1
    eor #1
    asl
    asl
    ora #$20
    sta low
    lda per
    cmp count
    bcs @last
    sta rowsnow
    jsr names_vector
    inc vjob
    jsr wait
    lda rownow
    clc
    adc per
    sta rownow
    lda count
    sec
    sbc per
    sta count
    jmp @part
@last:
    jsr until
    jsr attributes
    lda count
    sta rowsnow
    jsr names_vector
    jsr palettes
    lda ctrl
    eor #1
    sta ctrl
    inc vjob
    bne @shown
@still:
    jsr until
    jsr palettes
@shown:
    inc gstep
    bne :+
    inc gstep+1
:   jsr wait
    jmp @picture

; Until the frame before `due`
until:
    lda due
    sec
    sbc frames
    cmp #2
    bcc :+
    bpl until                       ; negative = late
:   rts

names_vector:
    lda rownow
    lsr
    lsr
    lsr
    tay
    lda names_lo,y
    sta vec
    lda names_hi,y
    sta vec+1
    rts

palettes:
    lda top                         ; 0, 1 or $FF = no change
    bmi @end
    asl
    asl
    asl
    asl
    tay
    ldx #0
:   lda glenz_pal,y
    sta pal,x
    iny
    inx
    cpx #16
    bne :-
    inc pal_go
@end:
    rts

; The rows of this picture -> attributes. A row takes 2.7 lines to copy and 8 to draw: starts
; when the last row will be copied just after it has been drawn
attributes:
    lda rownow                      ; rows from first to rownow+count-1
    clc
    adc count
    sta n                           ; the row after the last
    sec
    sbc first
    sta rowsnow
    lsr
    lsr
    sta name
    lda rowsnow
    asl
    adc rowsnow                     ; 3 * rows - rows / 4
    sec
    sbc name
    sta name
    lda n
    asl
    asl
    asl
    clc
    adc #6
    sec
    sbc name
    sta name
    lda first                       ; but not before the first one has been drawn
    asl
    asl
    asl
    clc
    adc #10
    cmp name
    bcs :+
    lda name
:   ldx $5204                       ; forget the last line found
    sta $5203
    lda first
    lsr
    lsr
    lsr
    tay
    lda attrs_lo,y
    sta vec
    lda attrs_hi,y
    sta vec+1
    lda first
    asl
    asl
    asl
    asl
    asl
    tax
:   bit $5204
    bpl :-
    jmp (vec)

open:
    lda gbank
    sta $5115
    lda #<$A000
    sta src
    lda #>$A000
    sta src+1
    rts

skip:                               ; src += A
    clc
    adc src
    sta src
    bcc :+
    inc src+1
:   rts

; Differences -> NAMES, ATTRS
unpack:
    lda #0
    sta dn
    sta da
    lda #>NAMES
    sta dn+1
    lda #>ATTRS
    sta da+1
@token:
    ldy #0
    lda (src),y
    beq @end
    bmi @data
    sta n                           ; skip
    lda #1
@next:                              ; src += A, places += n
    jsr skip
    lda dn
    clc
    adc n
    sta dn
    sta da
    bcc @token
    inc dn+1
    inc da+1
    bne @token
@data:
    and #$7F
    cmp #$40
    bcs @each
    sta n                           ; n times the same
    iny
    lda (src),y
    sta name
    iny
    lda (src),y
    ldy n
    dey
:   sta (da),y
    dey
    bpl :-
    ldy n
    dey
    lda name
:   sta (dn),y
    dey
    bpl :-
    lda #3
    bne @next
@each:
    and #$3F
    sta n
    lda #1
    jsr skip
    ldy n
    dey
:   lda (src),y
    sta (dn),y
    dey
    bpl :-
    lda n
    jsr skip
    ldy n
    dey
:   lda (src),y
    sta (da),y
    dey
    bpl :-
    lda n
    bne @next
@end:
    lda #1
    jmp skip
