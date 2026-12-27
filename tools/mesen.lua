-- Test in Mesen 2: frames as PNG (hexadecimal) and video writes outside the vblank.
-- Started by tools/mesen.py
-- Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
local WANT = { [15]=1, [50]=1, [80]=1, [200]=1 }
local F, ren, late = 0, false, 0
emu.addMemoryCallback(function(a, v) ren = (v & 0x18) ~= 0 end, emu.callbackType.write, 0x2001)
local function vw(a)
  local l = emu.getState()["ppu.scanline"]
  if ren and l < 240 then late = late + 1 end
end
emu.addMemoryCallback(vw, emu.callbackType.write, 0x2006, 0x2007)
emu.addEventCallback(function()
  F = F + 1
  if WANT[F] then
    local p, t = emu.takeScreenshot(), {}
    for i = 1, #p do t[i] = string.format("%02x", p:byte(i)) end
    print("PNG " .. F .. " " .. table.concat(t))
  end
  if F == 200 then
    local s = {}
    for i = 0, 959 do s[#s+1] = string.format("%02x%02x", emu.read(i, emu.memType.nesNametableRam), emu.read(i, emu.memType.nesMapperRam)) end
    print("MAP " .. table.concat(s)); print("LATE " .. late); emu.stop(0)
  end
end, emu.eventType.endFrame)
