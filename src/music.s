; Music player: reads the stream made by tools/music.py, one packet for each frame.
; Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
;
; A packet is a mask, then for each bit that is set, from bit 0:
;   0-3  pulse (1, 2, MMC5 1, MMC5 2): %DDffVVVV duty, volume; ff: 3 = same period, 1 = its low byte follows, 0 = high and low byte follow
;   4    triangle: %1LH00000 on, low and high period follow; 0 = off
;   5    noise: volume + $30, then period
;   6    DPCM: rate, sample; sample 15 = a piece of a recording: bank, address, length follow
; Bit 7 = the next row begins. A mask of $10 and a byte from 1 to $7F are a command, and the packet of the frame comes after it:
;   1-$40  row + 1, order follows: the place in the song, when it is not the next row
;   $41  next bank, $42 = the song goes on somewhere else: low, high, bank follow, $44 = end of the segment
;   $60-$7F  the same frames as somewhere else: this + $20 = high, how many, low, bank follow
.export music_power, music_init, music_start, music_tick, music_packet
.exportzp morder, mrow, mplay, mptr, mbank
.import music_end

.zeropage
mptr:    .res 2
mbank:   .res 1
mmask:   .res 1
mplay:   .res 1             ; 1 = playing
morder:  .res 1             ; position in the song, for the parts that follow the music
mrow:    .res 1
mcount:  .res 1             ; frames that still come from somewhere else, then back to
mback:   .res 3

.code
.include "build/music.inc"

dmc_bank: .byte $80|126, $80|124

music_init:
    lda #$30
    sta $4000
    sta $4004
    sta $400C
    sta $5000
    sta $5004
    lda #$08
    sta $4001               ; no sweep
    sta $4005
    lda #$80
    sta $4008
    lda #$0F
    sta $4015
    lda #$03
    sta $5015
    lda #$08
    sta $400F
    lda #0
    sta mplay
    rts

; Once at power on: takes the DPCM level to the middle slowly, a single step is a loud click
music_power:
    ldx #0
@level:
    stx $4011
    ldy #0
:   dey
    bne :-
    inx
    cpx #$41
    bne @level
    rts

; A = segment
music_start:
    tax
    lda #0
    sta mplay
    sta mcount
    sta morder              ; not the place of the song before
    sta mrow
    lda seg_lo,x
    sta mptr
    lda seg_hi,x
    sta mptr+1
    lda seg_bank,x
    sta mbank
    ldy seg_dmc,x
    lda dmc_bank,y
    sta $5116               ; $C000 = drums of this song
    inc mplay
    rts

.macro PULSE base, low, both
    .local next
    lsr mmask
    bcc next
    lda (mptr),y
    iny
    tax
    and #$30
    cmp #$10
    beq low
    bcc both
    stx base                ; most of the times only the volume changes: this is the short way
next:
.endmacro

; A new period, only the low byte or both. Near its PULSE, and back to the end of it
.macro PERIOD base, low, both, back
both:
    lda (mptr),y
    iny
    sta base+3
low:
    lda (mptr),y
    iny
    sta base+2
    txa
    ora #$30                ; constant volume, no length counter
    sta base
    jmp back
.endmacro

PERIOD $4000, low0, both0, end0
PERIOD $4004, low1, both1, end1

; Once per frame, from the NMI. Uses the window at $8000.
music_tick:
    lda mplay
    bne music_packet
    rts
music_packet:
    lda mbank
    ora #$80
    sta $5114
    ldy #0
    lda (mptr),y
    sta mmask
    iny
    PULSE $4000, low0, both0
end0:
    PULSE $4004, low1, both1
end1:
    PULSE $5000, low2, both2
end2:
    PULSE $5004, low3, both3
end3:

    lsr mmask
    bcc noise
    lda (mptr),y
    iny
    tax
    bmi :+
    bne command
    lda #$80
    sta $4008
    bne noise

PERIOD $5000, low2, both2, end2
PERIOD $5004, low3, both3, end3

command:
    jmp commands

:   lda #$FF
    sta $4008
    txa
    and #$40
    beq :+
    lda (mptr),y
    iny
    sta $400A
:   txa
    and #$20
    beq noise
    lda (mptr),y
    iny
    sta $400B
noise:
    lsr mmask
    bcc @dpcm
    lda (mptr),y
    iny
    sta $400C
    lda (mptr),y
    iny
    sta $400E
@dpcm:
    lsr mmask
    bcc @row
    lda #$0F
    sta $4015
    lda (mptr),y
    iny
    pha
    and #$0F
    cmp #$0F
    beq @piece
    tax
    pla
    lsr
    lsr
    lsr
    lsr
    sta $4010
    lda smp_addr,x
    sta $4012
    lda smp_len,x
    sta $4013
    lda #$1F
    sta $4015
    jmp @row
@piece:
    pla
    lsr
    lsr
    lsr
    lsr
    sta $4010
    lda (mptr),y
    iny
    sta $5116
    lda (mptr),y
    iny
    sta $4012
    lda (mptr),y
    iny
    sta $4013
    lda #$40                ; each piece starts from the middle level
    sta $4011
    lda #$1F
    sta $4015
@row:
    lsr mmask
    bcc @done
    inc mrow
@done:
    tya
    clc
    adc mptr
    sta mptr
    bcc :+
    inc mptr+1
:   lda mcount
    bne @again
    rts
@again:
    jmp repeat
    .res 28                 ; the code of the parts comes next: it must not move

; Here the time does not matter so much
.segment "CODE2"
repeat:
    dec mcount
    bne :+
    lda mback               ; the end of the repeated frames
    sta mptr
    lda mback+1
    sta mptr+1
    lda mback+2
    sta mbank
:   rts

; X = the command, Y = 2: what follows it
commands:
    cpx #$41
    bcs :+
    dex                     ; the row before: the packet that comes adds one
    dex
    stx mrow
    lda (mptr),y
    sta morder
    lda mptr
    clc
    adc #3
    sta mptr
    bcc @packet
    inc mptr+1
@packet:
    jmp music_packet
:   bne :+
    inc mbank
    lda #0
    sta mptr
    lda #$80
    sta mptr+1
    jmp music_packet
:   cpx #$60
    bcs :+
    jmp music_end           ; in src/scroller.s
:   lda mptr
    clc
    adc #5
    sta mback
    lda mptr+1
    adc #0
    sta mback+1
    lda mbank
    sta mback+2
    lda (mptr),y
    sta mcount
    iny
    lda (mptr),y
    pha
    iny
    lda (mptr),y
    sta mbank
    pla
    sta mptr
    txa
    eor #$E0                ; $60-$7F: $80-$9F
    sta mptr+1
    jmp music_packet
