-- A million handles, of which few are in use at a time.
local physics = require("blood/physics")
local kept, key = {}, {}
for i = 1, 1000000 do
    local w = physics.World.new(i)
    w:add(i)
    if i % 10000 == 0 then kept[#kept + 1] = w; key[w] = i end
end
local wrong = 0
for i, w in ipairs(kept) do if w:count() ~= 1 or w:height(0) ~= i * 10000.0 or key[w] ~= i * 10000 then wrong = wrong + 1 end end
print(#kept .. " kept, " .. wrong .. " wrong")
