; Part 18, ENDSCRL: all the text of the original goes up over black, and begins again when it ends
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; One name table of 30 rows, seen from the line `scrolly` on and again from its first line. Only 29 rows show: an IRQ turns the video
; off under line 231, and the row that is hidden gets the next squares in the vblank, both the names and their banks (ExAttr).
; Three points each four frames: 45 points per second of 240 lines, as the 70 of 350 of the original. The original never ends: this neither.
.export scroller, music_end
.import wait, code, pal, music_init, music_packet, music_tick
.importzp vjob, vnext, bank8, irqv, gstep, pal_go, frames, mptr, mbank

SCROLLER_CODE = 119                 ; where cfg/mmc5.cfg puts this code, and its data
SCROLLER_DATA_BANK = 120
VISIBLE = 232                       ; lines

.segment "ZP18": zeropage
scrolly: .res 1                     ; first line that shows
where:   .res 1                     ; quarters of a point
row:     .res 1                     ; next row of the name table
send:    .res 1                     ; not 0 = the NMI sends the row: high byte of its address
send_lo: .res 1
to:      .res 2                     ; the same in the ExRAM
line:    .res 2                     ; line of the text
half:    .res 1                     ; not 0 = its second row comes next
lead:    .res 1
from:    .res 2
from2:   .res 2
word:    .res 1
count:   .res 1

.code
scroller:
    lda #$80 | SCROLLER_CODE
    sta $5115
    jmp main

; From src/music.s, X = what ends the stream: $42 = the song goes on from the place that follows. Else silence
music_end:
    cpx #$42
    beq :+
    jmp music_init
:   lda (mptr),y
    pha
    iny
    lda (mptr),y
    tax
    iny
    lda (mptr),y
    sta mbank
    stx mptr+1
    pla
    sta mptr
    jmp music_packet

.segment "ENDING"
.include "build/scroller.inc"
SCROLLER_BANKS

; Under the last line: the rest of the line passes before the video goes off (6 and not 0: jsnes then cuts 8 points on the left)
irq:
    pha
    txa
    pha
    lda $5204
    ldx #11
:   dex
    bne :-
    nop
    lda #6
    sta $2001
    pla
    tax
    pla
    rti

; In each NMI, called with the ExRAM open. It also does the rest of the NMI of src/main.s, whose scroll is only horizontal: one more
; cycle there, and part 04 loses a frame
nmi:
    lda #$0E
    sta $2001
    lda send
    beq @done
    sta $2006
    lda send_lo
    sta $2006
    ldx #0
:   lda new_names,x
    sta $2007
    inx
    cpx #32
    bne :-
    ldy #31
:   lda new_banks,y
    sta (to),y
    dey
    bpl :-
    lda #0
    sta send
@done:
    lda #1
    sta $5104
    lda pal_go
    beq @scroll
    lda #$3F
    sta $2006
    ldx #0
    stx $2006
:   lda pal,x
    sta $2007
    inx
    cpx #16
    bne :-
    lda #0
    sta pal_go
@scroll:
    lda #0
    sta $2006
    sta $2006
    lda #$80
    sta $2000
    lda #0
    sta $2005
    lda scrolly
    sta $2005
    jsr music_tick
    lda bank8
    sta $5114
    inc frames
    pla                             ; the return to the NMI of src/main.s
    pla
    pla
    tay
    pla
    tax
    pla
    rti

new_names = code + 16
new_banks = code + 48

; The next row of the text in new_names and new_banks
next:
    ldx #31
    lda #0
:   sta new_names,x
    dex
    bpl :-
    ldx #31
    lda #NOTHING
:   sta new_banks,x
    dex
    bpl :-
    lda lead
    beq :+
    dec lead
    rts
:   lda line
    clc
    adc #<seq
    sta from
    lda line+1
    adc #>seq
    sta from+1
    ldy #0
    lda (from),y
    bne :+
    jmp @blank
:   cmp #1
    bne :+
    jmp @last
:
    sec
    sbc #2
    tax
    stx word
    lda head_lo,x                   ; the second row follows the first
    clc
    ldy half
    beq :+
    adc head_w,x
:   sta from
    lda head_hi,x
    adc #0
    pha
    lsr                             ; two banks in a byte; both the start and the length are even
    sta from2+1
    lda from
    ror
    clc
    adc #<banks
    sta from2
    lda from2+1
    adc #>banks
    sta from2+1
    pla
    clc
    adc #>names
    sta from+1
    lda from
    clc
    adc #<names
    sta from
    bcc :+
    inc from+1
:   lda head_w,x
    sta count
    lda head_x,x
    tax
    ldy #0
@name:
    lda (from),y
    sta new_names,x
    inx
    iny
    cpy count
    bne @name
    ldx word
    lda head_x,x
    tax
    lsr count
    ldy #0
@bank:
    lda (from2),y
    pha
    and #15
    clc
    adc #BANK0
    sta new_banks,x
    pla
    lsr
    lsr
    lsr
    lsr
    clc
    adc #BANK0
    sta new_banks+1,x
    inx
    inx
    iny
    cpy count
    bne @bank
@blank:                             ; a text or an empty line: two rows
    lda half
    eor #1
    sta half
    bne @same
@last:
    inc line
    bne :+
    inc line+1
:   lda line
    cmp #<LINES
    bne @same
    lda line+1
    cmp #>LINES
    bne @same
    lda #0                          ; from the beginning, as the original
    sta line
    sta line+1
@same:
    rts

main:
    lda #0
    sta vnext
    sta gstep
    sta gstep+1
    sta where
    sta send
    sta line
    sta line+1
    sta half
    sta scrolly
    lda #LEAD
    sta lead
    lda #<irq
    sta irqv
    lda #>irq
    sta irqv+1
    lda #$80 | SCROLLER_DATA_BANK
    sta bank8
    jsr wait                        ; all black: the credits end so
    lda #0
    sta $2001
    lda #2
    sta $5104
    sta $5130                       ; third page of the CHR
    lda #1
    sta $5101                       ; 4K banks: the first squares of the picture can come from this one
    lda #NOTHING
    sta $5127
    sta $512B
    ldx #0
:   sta $5C00,x
    sta $5D00,x
    sta $5E00,x
    sta $5F00,x
    inx
    bne :-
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
    ldx #15
:   lda colours,x
    sta pal,x
    dex
    bpl :-
    lda #$4C                        ; jmp nmi
    sta code
    lda #<nmi
    sta code+1
    lda #>nmi
    sta code+2
    lda #29
    sta row
    jsr prepare                     ; row 29 is hidden when the scroll is 0
    jsr wait                        ; far from the next NMI
    inc pal_go
    lda #1
    sta vjob
    sta vnext
    lda #VISIBLE - 1
    sta $5203
    lda $5204
    lda #$80
    sta $5204
    cli
@frame:                             ; what follows ends long before the next NMI, which takes all of it together
    jsr wait
    inc gstep
    bne :+
    inc gstep+1
:   lda where
    clc
    adc #3
    cmp #4
    bcs :+
    sta where
    bcc @frame
:   sbc #4
    sta where
    ldx scrolly
    inx
    cpx #240
    bcc :+
    ldx #0
:   stx scrolly
    txa
    and #7
    bne @frame
    jsr prepare                     ; the row that hides at this step
    jmp @frame

; The row `row`, for the next NMI
prepare:
    jsr next
    lda row
    asl
    asl
    asl
    asl
    asl
    sta send_lo
    sta to
    lda row
    lsr
    lsr
    lsr
    tay
    ora #$5C
    sta to+1
    ldx row
    inx
    cpx #30
    bne :+
    ldx #0
:   stx row
    tya
    ora #$20
    sta send
    rts
colours:
    .byte $0F, $00, $10, $30, $0F, $00, $10, $30, $0F, $00, $10, $30, $0F, $00, $10, $30

.segment "SCROLL"
SCROLLER_DATA
