-- Methods, metatables and many small tables
local P = {}; P.__index = P
function P.new(x) return setmetatable({ x = x }, P) end
function P:add(o) return P.new(self.x + o.x) end
local one, sum = P.new(1), P.new(0)
for _ = 1, 2000000 do sum = sum:add(one) end
print(sum.x)
