-- Uses a Blood package in a script that another one gets with `require`.
local physics = require("blood/physics")
return { height = function(y) local w = physics.World.new(1.0); w:add(y); return w:height(0) end }
