-- 40,000 small structs stay in use, so the collector waits longer. Then come 20,000 large ones, 3.2 GB together.
local physics = require("blood/physics")
local kept = {}
for i = 1, 40000 do kept[i] = physics.World.new(i); kept[i]:add(i) end
for i = 1, 20000 do physics.World.new(i):fill(10000) end
local wrong = 0
for i, w in ipairs(kept) do if w:height(0) ~= i + 0.0 then wrong = wrong + 1 end end
print(#kept .. " kept, " .. wrong .. " wrong")
