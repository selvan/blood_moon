local function fib(n) if n < 2 then return n end return fib(n - 1) + fib(n - 2) end
local Point = {}
Point.__index = Point
function Point.sum(self, k) return self.x + self.y * k end
local p, t = setmetatable({ x = 1, y = 2 }, Point), 0
for i = 0, 4999999 do t = t + p:sum(i) end
print(fib(32), t)
