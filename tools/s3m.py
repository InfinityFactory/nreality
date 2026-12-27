# Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
"""Minimal reader of Scream Tracker 3 modules."""
import struct

class Cell:
    __slots__ = ('note', 'ins', 'vol', 'cmd', 'arg')     # note: semitones from C-0, 254 = cut, None = none
    def __init__(self): self.note = self.vol = None; self.ins = self.cmd = self.arg = 0

class Sample: pass

class Module:
    def __init__(self, path):
        d = open(path, 'rb').read()
        assert d[44:48] == b'SCRM', 'not an S3M module'
        no, ni, np = struct.unpack_from('<HHH', d, 32)
        self.volume, self.speed, self.tempo = d[48], d[49], d[50]
        self.orders = list(d[96:96+no])
        ptr = struct.unpack_from(f'<{ni+np}H', d, 96 + no)
        self.samples = [None]                            # instruments count from 1
        for p in ptr[:ni]:
            p *= 16; s = Sample()
            s.name = d[p+48:p+76].split(b'\0')[0].decode('cp437')
            s.length, s.begin, s.end, s.volume = struct.unpack_from('<IIIB', d, p+16)
            s.loop = bool(d[p+31] & 1); s.c2spd = struct.unpack_from('<I', d, p+32)[0]
            seg = (d[p+13] << 16 | struct.unpack_from('<H', d, p+14)[0]) * 16
            s.data = d[seg:seg+s.length] if d[p] == 1 else b''
            self.samples.append(s)
        self.patterns = [self._pattern(d, p * 16) for p in ptr[ni:]]

    @staticmethod
    def _pattern(d, p):
        rows = [[Cell() for _ in range(32)] for _ in range(64)]
        if not p: return rows
        n = struct.unpack_from('<H', d, p)[0]
        # Second Reality scrambles its patterns: each byte is XORed with its position
        d, p = bytes(b ^ (i + 2 ^ (i + 2) * 4) & 255 for i, b in enumerate(d[p+2:p+2+n])) + bytes(64), 0
        for row in rows:
            while d[p]:
                b = d[p]; p += 1; c = row[b & 31]
                if b & 32:
                    n = d[p]
                    c.note = None if n == 255 else 254 if n == 254 else (n >> 4) * 12 + (n & 15)
                    c.ins = d[p+1]; p += 2
                if b & 64: c.vol = d[p]; p += 1
                if b & 128: c.cmd, c.arg = d[p], d[p+1]; p += 2
            p += 1
        return rows
