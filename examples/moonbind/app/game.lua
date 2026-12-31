local physics = require("blood/physics")

print(physics.distance(1.0, 4.0))
print(physics.describe("a ball", 2.5))
print(physics.speed(10, 4))

local v, err = physics.speed(10, 0)
print(v, err.time)

local w = physics.World.new(9.81)
local ball = w:add(2.0)
for _ = 1, 60 do w:step(1 / 60) end
print(w:count(), w:height(ball), w:height(7))

print(pcall(physics.distance, "far", 1))
print(pcall(w.step, {}, 1))
