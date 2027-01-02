local s = 0
for i = 1, 200000 do s = s + i % 7 end
local function fib(n) if n < 2 then return n end return fib(n - 1) + fib(n - 2) end
local acc = 0
for i = 1, 5000 do local t = { i, x = i }; acc = acc + t[1] + t.x end
print(s, fib(25), acc)
