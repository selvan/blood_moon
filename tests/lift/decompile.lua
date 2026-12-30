-- Traps for `bloodmoon decompile`: each part prints what must stay the same. `run.py` also runs each part alone.

local log = {}
local function out(...)
  local t = { n = select("#", ...), ... }
  for i = 1, t.n do t[i] = tostring(t[i]) end
  log[#log + 1] = table.concat(t, " ")
end
local function call(n, ...) out("call", n) return n, ... end

-- The order of calls, also when a value waits for later.
do
  local a = call(1)
  local b = call(2)
  out(b, a, call(3), a + call(4) * call(5))
  local t = { call(6), x = call(7), call(8), [call(9)] = call(10) }
  t[call(11)] = call(12)
  out(#t, t.x, (call(13)), (call(14, 15)))
  local s = call("s") .. call("t") .. call("u")
  out(s)
end

-- A variable that is read before or after a call changes it.
do
  local n = 1
  local function up() n = n + 1 return n end
  out(n + up(), up() + n, n - up(), n .. up(), up() .. n)
  local before = n
  local after = up()
  out(before, after, n, before + up())
  local t = { n, up(), n, up() }
  out(t[1], t[2], t[3], t[4])
  out(n, up(), n)
  G = 1
  local function g() G = G + 1 return G end
  local old = G
  out(old, g(), G, old + g(), G)
  G = nil
end

-- Swapped variables.
do
  local a, b, c = 1, 2, 3
  a, b = b, a
  out(a, b)
  a, b, c = c, a, b
  out(a, b, c)
  local t, i = { 5, 6, 7 }, 1
  i, t[i] = i + 1, 20
  out(i, t[1], t[2])
  for j = 1, 5 do a, b, c = b, c, a end
  out(a, b, c)
end

-- Each round of a loop has its own variables.
do
  local fs = {}
  for i = 1, 3 do local i = i fs[#fs + 1] = function() i = i + 10 return i end end
  for _, v in ipairs { "a", "b" } do local v = v fs[#fs + 1] = function() v = v .. "x" return v end end
  local k = 0
  while k < 3 do
    k = k + 1
    local own = k
    fs[#fs + 1] = function() own = own + 100 return own end
    if k == 2 then own = 50 end
  end
  repeat
    local own = k
    k = k - 1
    fs[#fs + 1] = function() own = own * 2 return own, k end
  until own == 1
  local shared = 0
  for i = 1, 2 do fs[#fs + 1] = function() shared = shared + i return shared end end
  for _, f in ipairs(fs) do out(f(), (f())) end
end

-- `repeat` whose condition uses its own variables.
do
  local n = 0
  repeat local done = n > 2 n = n + 1 until done
  out(n)
  repeat
    local x = n
    local function f() x = x - 1 return x end
    n = f()
  until f() < 0 or x == 0
  out(n)
end

-- Loops with `break`, one inside the other.
do
  for i = 1, 4 do
    for j = 1, 4 do
      if j == 3 then break end
      if i == 2 then out("two") break end
      out(i, j)
    end
    if i == 3 then break end
  end
  for k in pairs { 1, 2, 3 } do if k == 2 then break end out(k) end
  local i = 0
  while true do i = i + 1 if i > 5 then break elseif i == 2 then out("i2") else out("i") end end
  while i > 0 do i = i - 1 while i > 3 do i = i - 1 end if i == 1 then break end end
  out(i)
  for i = 3, 1, -1 do out(i) end
  for x = 1, 2, 0.5 do out(x) end
  for i = math.maxinteger - 1, math.maxinteger do out(i) end
  for i = 1, 0 do out("never") end
end

-- Names that are no names for Lua, and numbers that are hard to write.
do
  local t = { ["end"] = 1, ["a b"] = 2, [""] = 3, ["goto"] = 4, _x9 = 5, ["9x"] = 6, ["\xe4"] = 7 }
  t["while"] = t["end"] + t["a b"]
  t["not"] = function(self, x) return self["while"] + x end
  out(t["end"], t["a b"], t[""], t["goto"], t._x9, t["9x"], t["\xe4"], t["while"], t["not"](t, 4))
  out(-0.0, 0.0, 1 / -0.0, 1e999, -1e999, 1 / (0 * -1.0), math.mininteger, math.maxinteger, -9223372036854775807 - 1)
  out(0.1, 1e15, 1e16, 1e100, 5e-324, 2 ^ 53, 1.7976931348623157e308, 3.0, -3.0, 123456789012)
  out(-2 ^ 2, (-2) ^ 2, 2 ^ -1, -(-3), - -3, tostring(not not nil), (2 ^ 3) ^ 2, 2 ^ 3 ^ 2, 7 // 2 * 2, 7 - (2 - 1))
  local m = math.mininteger
  out(m // -1, m % -1, 5 // 0.0, -5 // 0.0, 5.5 // 2, -5 % 3, 5 % -3, -5.5 % 3)
end

-- Texts with any bytes.
do
  local all = {}
  for i = 0, 255 do all[#all + 1] = string.char(i) end
  local text = "\0\1\2\7\8\9\10\11\12\13\27\31 !\"'\\\127\128\160\200\255\0001\xe2\x82\xac\xf0\x9f\x98\x80 \xed\xa0\x80 ]] -- %d"
  out(#text, (text:gsub(".", function(c) return c:byte() .. "," end)))
  out("a\
b", 'it\'s "quoted"', [[
long
  text]], "\u{7FFFFFFF}" == "\xFD\xBF\xBF\xBF\xBF\xBF")
end

-- Extra arguments and several results.
do
  local function count(...) return select("#", ...) end
  local function pass(...) return ... end
  local function one(...) return (...) end
  local function none() end
  out(count(), count(nil), count(nil, nil), count(pass(1, nil, nil)), count(one(1, 2)), count((pass(1, 2))), count(none()), count((none())))
  local a, b, c = pass(1, 2)
  out(a, b, tostring(c))
  local x, y = (pass(1, 2))
  out(x, tostring(y))
  local t = { pass(1, 2), pass(3, 4) }
  out(#t, #{ pass(1, 2, 3) }, #{ (pass(1, 2, 3)) }, count(table.unpack({}, 1, 3)))
  local function tail(n, ...) if n == 0 then return ... end return tail(n - 1, n, ...) end
  out(tail(3))
  local big = { 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30,
    31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, pass(52, 53) }
  out(#big, big[50], big[51], big[53])
end

-- A made-up name must not hide a global.
l1, l2, a1, a2 = "l1", "l2", "a1", "a2"
do
  local function f(x, y) local z = x + y return z, l1, l2, a1, a2 end
  out(f(1, 2))
  local function outer(p)
    return function(q) return function(r) p = p + 1 return p + q + r, a1, l1 end end
  end
  out(outer(1)(2)(3))
end

-- The same name twice, one hiding the other.
do
  local x = 1
  local f = function() return x end
  local x = x + 1
  local g = function() x = x + 1 return x end
  do local x = x * 10 out(x, f(), g()) end
  out(x, f())
  local function x(n) if n == 0 then return "end" end return x(n - 1) end
  out(x(3))
end

-- Methods, and statements that start with a bracket.
do
  local o = { n = 0, a = { b = {} } }
  function o:add(k) self.n = self.n + k return self end
  function o.a.b.f(x) return x * 2 end
  function o.a.b:g(x) return self == o.a.b, x end
  o:add(1):add(2):add(call(3))
  out(o.n, o.a.b.f(4), tostring((o.a.b:g(5))), ("x"):rep(3), #"abc", ({ 7, 8 })[2]);
  (function(x) out("called", x) end)(9);
  (o or {}).n = 5
  out(o.n)
  o["add"](o, 1)
  out(o.n, tostring(o.a == o["a"]))
end

-- Ways out in the middle, and code after them.
do
  local function f(x)
    if x == 1 then return "one" elseif x == 2 then return "two", 2 end
    if not x then return end
    while x > 5 do x = x - 1 if x == 7 then return "seven" end end
    for i = 1, x do if i == 4 then return i end end
    if x < 0 then if x < -5 then return "low" end else return "small" end
  end
  out(f(1), f(2), tostring((f())), f(9), f(6), f(4), f(3), f(-9), tostring((f(-1))))
  local function g(a, b, c)
    if a and (b or c) then return 1 end
    if not (a or b) and c then return 2 end
    if a and not b or b and not a then return 3 end
    if not (a and b) == c then return 4 end
    return 5
  end
  for i = 0, 7 do out(g(i & 1 > 0, i & 2 > 0, i & 4 > 0)) end
end

-- A table that is used while it is made.
do
  local t = { 1 }
  t.self = t
  t[2] = #t
  t = { t, #t, old = t }
  out(t[2], t.old[1], tostring(t.old == t[1] and t.old.self == t.old))
  local u = {}
  u.x = u
  u.y = u.x.x
  out(tostring(u.y == u))
  local v = { a = 1, a = 2, [1] = "x", "y" }
  out(v.a, v[1])
end

print(table.concat(log, "\n"))
