-- 20,000 structs of about 160 KB each, 3.2 GB together. One is in use at a time.
local physics = require("blood/physics")
for i = 1, 20000 do
    local w = physics.World.new(i)
    w:fill(10000)
end
print("done")
