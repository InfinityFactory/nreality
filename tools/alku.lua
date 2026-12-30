-- Runs the opening in Mesen 2 and prints writes to the video memory outside the vblank, the
-- last cycle the NMI needs for them, and the frames asked for. Started by tools/alku_mesen.py
-- Copyright (c) 2026 Infinity Factory. SPDX-License-Identifier: GPL-3.0-only. More in LICENSING.md
local WANT, F, ren, late, last, where = {}, 0, false, 0, 0, ""
for f in string.gmatch("1073 1623 2023 2423 2912 2913 2914 2915 3223 4223 4418 4419 4420 4421 4673 4823 5123", "%d+") do WANT[tonumber(f)] = 1 end
emu.addMemoryCallback(function(a, v) ren = (v & 0x18) ~= 0 end, emu.callbackType.write, 0x2001)
-- The ships and the explosion change the attributes ($5C00) while the picture is drawn: the MMC5 allows it
local function vw(a)
  if a >= 0x5C00 and emu.read(SHIPS, emu.memType.nesInternalRam) + emu.read(BOOM, emu.memType.nesInternalRam) > 0 then return end
  local l = emu.getState()["ppu.scanline"]
  if ren and l >= 0 and l < 240 then late = late + 1 end
  if ren and l > last then last = l; where = "frame " .. F end
end
emu.addMemoryCallback(vw, emu.callbackType.write, 0x2005, 0x2007)
emu.addMemoryCallback(vw, emu.callbackType.write, 0x5C00, 0x5FFF)
-- The state at the start of this frame and of the one before, which is the one in the screenshot
local now, before = "", ""
emu.addEventCallback(function()
  local s = {}
  for i = 0, 15 do s[#s+1] = string.format("%02x", emu.read(i, emu.memType.nesPaletteRam)) end
  local ram = emu.memType.nesInternalRam
  before = now
  now = string.format("%d %d %s", emu.read(SX, ram) + 256 * (emu.read(CT, ram) & 1), emu.read(CUR, ram), table.concat(s))
end, emu.eventType.startFrame)
emu.addEventCallback(function()
  F = F + 1
  if WANT[F] then
    local p, t = emu.takeScreenshot(), {}
    for i = 1, #p do t[i] = string.format("%02x", p:byte(i)) end
    print("PNG " .. F .. " " .. before .. " " .. table.concat(t))
  end
  if F == 6343 then print("LATE " .. late .. " " .. last .. " " .. where); emu.stop(0) end
end, emu.eventType.endFrame)
