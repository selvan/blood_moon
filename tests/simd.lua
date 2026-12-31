-- The `simd` library, compared with plain loops over tables.
-- Run with: bloodmoon run tests/simd.lua

local checks = 0

local function same(a, b)
  return a == b and (a ~= 0 or 1 / a == 1 / b) or (a ~= a and b ~= b)
end

local function round32(x) return (string.unpack("<f", string.pack("<f", x))) end
local function round64(x) return x end

local function expect(what, got, want)
  checks = checks + 1
  if not same(got, want) then
    error(("%s: got %s, expected %s"):format(what, tostring(got), tostring(want)), 2)
  end
end

local function near(what, got, want, limit)
  checks = checks + 1
  if math.abs(got - want) > (limit or 1e-9) then
    error(("%s: got %.17g, expected %.17g"):format(what, got, want), 2)
  end
end

local function fails(want, f, ...)
  checks = checks + 1
  local ok, msg = pcall(f, ...)
  if ok then error("no error, expected: " .. want, 2) end
  if not tostring(msg):find(want, 1, true) then
    error(("wrong error: %s\nexpected: %s"):format(tostring(msg), want), 2)
  end
end

math.randomseed(7)
local inf = math.huge
local odd = { 0.0, -0.0, 1.0, -1.0, inf, -inf, 0 / 0, 1e-40, -1e-320, 1e300, 0.1, 2 ^ 53, 2.5, -2.5 }

local function numbers(n)
  local t = {}
  for i = 1, n do
    t[i] = math.random(4) == 1 and odd[math.random(#odd)] or (math.random() - 0.5) * 100
  end
  return t
end

-- What each operation gives for one number. `r` rounds to the type of the array.
local two = {
  add = function(x, y) return x + y end,
  sub = function(x, y) return x - y end,
  mul = function(x, y) return x * y end,
  div = function(x, y) return x / y end,
  min = function(x, y) return y < x and y or x end,
  max = function(x, y) return y > x and y or x end,
}
local three = {
  add_scaled = function(x, y, k, r) return r(x + r(y * k)) end,
  lerp = function(x, y, k, r) return r(x + r(r(y - x) * k)) end,
}
local one = {
  neg = function(x) return -x end,
  abs = math.abs,
  sqrt = math.sqrt,
  floor = function(x) return (x ~= x or x == inf or x == -inf or x == 0) and x or x - x % 1 end,
}

local sizes = {}
for n = 0, 70 do sizes[#sizes + 1] = n end
sizes[#sizes + 1] = 1000
sizes[#sizes + 1] = 4099

for _, kind in ipairs { { simd.f32, round32, "f32" }, { simd.f64, round64, "f64" } } do
  local make, r, name = kind[1], kind[2], kind[3]
  for _, n in ipairs(sizes) do
    local x, y = numbers(n), numbers(n)
    for i = 1, n do x[i], y[i] = r(x[i]), r(y[i]) end
    local b = make(y)
    local k = r((math.random() - 0.5) * 4)
    local part = math.random(0, n)
    assert(#b == n)

    -- `f` gives the expected number for place i, up to `last`.
    local function compare(op, a, last, f)
      for i = 1, n do
        expect(("%s %s, number %d of %d"):format(name, op, i, n), a[i], i <= last and f(x[i], i) or x[i])
      end
      for i = 1, n do
        if not same(b[i], y[i]) then error(op .. " changed its operand") end
      end
    end

    for op, f in pairs(two) do
      local a = make(x)
      assert(rawequal(a[op](a, b), a))
      compare(op, a, n, function(v, i) return r(f(v, y[i])) end)
      a = make(x)
      a[op](a, k)
      compare(op .. " number", a, n, function(v) return r(f(v, k)) end)
      a = make(x)
      a[op](a, a)
      compare(op .. " itself", a, n, function(v) return r(f(v, v)) end)
      a = make(x)
      a[op](a, b, part)
      compare(op .. " part", a, part, function(v, i) return r(f(v, y[i])) end)
    end
    for op, f in pairs(three) do
      local a = make(x)
      a[op](a, b, k)
      compare(op, a, n, function(v, i) return f(v, y[i], k, r) end)
      a = make(x)
      a[op](a, 3, k, part)
      compare(op .. " number part", a, part, function(v) return f(v, 3.0, k, r) end)
      a = make(x)
      a[op](a, a, k)
      compare(op .. " itself", a, n, function(v) return f(v, v, k, r) end)
    end
    for op, f in pairs(one) do
      local a = make(x)
      a[op](a)
      compare(op, a, n, function(v) return r(f(v)) end)
      a = make(x)
      a[op](a, part)
      compare(op .. " part", a, part, function(v) return r(f(v)) end)
    end
    local a = make(x):clamp(-5, 7.5)
    compare("clamp", a, n, function(v) return v < -5 and -5.0 or v > 7.5 and 7.5 or v end)
    compare("fill", make(x):fill(2, part), part, function() return 2.0 end)
    compare("copy", make(x):copy(b, part), part, function(_, i) return y[i] end)

    -- Sums: whole numbers are exact in any order.
    local w, sum, dot = {}, 0, 0
    for i = 1, n do w[i] = math.random(-1000, 1000) end
    local v = make(w)
    for i = 1, n do sum, dot = sum + w[i], dot + w[i] * w[i] end
    expect("sum", v:sum(), sum + 0.0)
    expect("dot", v:dot(v), dot + 0.0)
    sum, dot = 0, 0
    for i = 1, part do sum, dot = sum + w[i], dot + w[i] * w[i] end
    expect("sum part", v:sum(part), sum + 0.0)
    expect("dot part", v:dot(make(v), part), dot + 0.0)
    if n > 0 then
      expect("lowest", v:lowest(), math.min(table.unpack(w)) + 0.0)
      expect("highest", v:highest(), math.max(table.unpack(w)) + 0.0)
    else
      assert(v:lowest() == nil and v:highest() == nil)
    end

    -- Back to Lua
    local t = b:to_table()
    assert(#t == n)
    for i = 1, n do expect("to_table", t[i], y[i]) end
    local seen = 0
    for i, got in ipairs(b) do seen = seen + 1 expect("ipairs", got, y[i]) end
    assert(seen == n)
  end
end

-- Reading, writing and types
local a = simd.f32 { 1, 2, 3 }
assert(a[0] == nil and a[4] == nil and a[-1] == nil and a[1.5] == nil and a.nothing == nil and a[true] == nil)
assert(math.type(a[1]) == "float" and a[2.0] == 2 and a[math.mininteger] == nil and a[2 ^ 80] == nil)
a[2] = 7
a[3.0] = 0.1
fails("is outside the array", function() a[math.mininteger] = 1 end)
assert(a[2] == 7 and a[3] == round32(0.1))
assert(simd.f64(a)[3] == round32(0.1) and simd.f64 { 0.1 }[1] == 0.1)
assert(simd.f32(3, 1.5):sum() == 4.5 and #simd.f32(0) == 0)
assert(type(a) == "userdata" and tostring(a):find("^simd%.f32: ") and getmetatable(a) == false)
fails("index 4 is outside the array (size 3)", function() a[4] = 1 end)
fails("index 0 is outside the array (size 3)", function() a[0] = 1 end)
fails("index a string value is outside", function() a.x = 1 end)
fails("attempt to store a nil value", function() a[1] = nil end)
fails("attempt to store a string value", function() a[1] = "1" end)
fails("array has 2 numbers, not 3", function() a:add(simd.f32(2)) end)
fails("array has 2 numbers, not 3", function() a:add(simd.f32(2), 3) end)
a:add(simd.f32(2), 2)
fails("simd.f32 expected, got simd.f64", function() a:add(simd.f64(3)) end)
fails("simd array expected, got simd.mat4", function() a:add(simd.mat4()) end)
fails("number or simd.f32 expected, got nil", function() a:add(nil) end)
fails("simd array expected, got table", function() a.add({}, 1) end)
fails("simd array expected, got number", function() a:copy(1) end)
fails("number expected, got simd.f32", function() a:fill(a) end)
fails("number expected, got no value", function() a:add_scaled(a) end)
fails("count must be from 0 to 3", function() a:neg(4) end)
fails("count must be from 0 to 3", function() a:neg(-1) end)
fails("must not be less than the lower limit", function() a:clamp(2, 1) end)
fails("must not be less than the lower limit", function() a:clamp(0, 0 / 0) end)
fails("size must not be negative", simd.f32, -1)
fails("at most 100000000 numbers", simd.f64, 1 << 40)
fails("number expected, got no value", simd.f32)
fails("string value at index 2 of the table", simd.f32, { 1, "2" })
fails("multiple of 4", function() a:transform(simd.mat4()) end)
fails("simd.mat4 expected, got simd.f32", function() simd.f32(4):transform(a) end)
fails("simd array expected, got FILE*", function() a.add(io.stdout, 1) end)
fails("FILE* expected, got simd.f32", function() io.stdout.write(a, "x") end)

-- Matrices, compared with plain loops
local function plain_mul(p, q)
  local out = {}
  for col = 0, 3 do
    for row = 1, 4 do
      local s = 0.0
      for i = 0, 3 do s = s + p[i * 4 + row] * q[col * 4 + i + 1] end
      out[col * 4 + row] = s
    end
  end
  return out
end
local function near_all(what, got, want, limit)
  for i = 1, 16 do near(what .. ", number " .. i, got[i], want[i], limit) end
end
local unit = { 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1 }
near_all("identity", simd.mat4(), unit, 0)
assert(#simd.mat4() == 16 and tostring(simd.mat4()):find("^simd%.mat4: "))
for _ = 1, 200 do
  local p, q = {}, {}
  for i = 1, 16 do p[i], q[i] = math.random() * 4 - 2, math.random() * 4 - 2 end
  local mp, mq, want = simd.mat4(p), simd.mat4(q), plain_mul(p, q)
  near_all("mul", simd.mat4():mul(mp, mq), want)
  near_all("mul to first", simd.mat4(mp):mul(mq), want)
  local m = simd.mat4(mq)
  near_all("mul to second", m:mul(mp, m), want)
  local inv = simd.mat4():invert(mp)
  if inv then
    local size = 0
    for i = 1, 16 do size = math.max(size, math.abs(inv[i])) end
    near_all("invert", simd.mat4():mul(mp, inv), unit, 1e-12 * size * size + 1e-9)
    near_all("invert itself", simd.mat4(mp):invert(), inv, 0)
  end
  for _, make in ipairs { simd.f32, simd.f64 } do
    local n = math.random(0, 9) * 4
    local pts = numbers(n)
    for i = 1, n do if pts[i] ~= pts[i] or math.abs(pts[i]) > 1e6 then pts[i] = 1.0 end end
    local got = make(pts):transform(mp)
    for i = 0, n - 4, 4 do
      for row = 1, 4 do
        local s = 0
        for c = 0, 3 do s = s + p[c * 4 + row] * pts[i + c + 1] end
        near("transform", got[i + row], s, 1e-3)
      end
    end
  end
end
local m = simd.mat4()
m[13] = 5
near_all("translate", simd.mat4():translate(5, 0, 0), m, 0)
local pt = simd.f64 { 1, 0, 0, 1 }
pt:transform(simd.mat4():translate(1, 2, 3):rotate(math.pi / 2, 0, 0, 5):scale(2))
near("moved x", pt[1], 1) near("moved y", pt[2], 4) near("moved z", pt[3], 3) near("moved w", pt[4], 1)
pt = simd.f64({ 1, 1, 1, 1 }):transform(simd.mat4():scale(2, 3, 4))
assert(pt[1] == 2 and pt[2] == 3 and pt[3] == 4)
pt = simd.f64({ 0, 0, -1, 1, 0, 0, -10, 1 }):transform(simd.mat4():perspective(1, 1.5, 1, 10))
near("near plane", pt[3] / pt[4], -1) near("far plane", pt[7] / pt[8], 1)
pt = simd.f64({ 10, 20, -1, 1, 30, 60, -9, 1 }):transform(simd.mat4():ortho(10, 30, 20, 60, 1, 9))
for i = 1, 3 do near("ortho low", pt[i], -1) near("ortho high", pt[i + 4], 1) end
pt = simd.f64({ 1, 2, 3, 1, 4, 6, 3, 1 }):transform(simd.mat4():look_at(1, 2, 3, 4, 6, 3))
for i = 1, 3 do near("eye", pt[i], 0) end
near("target x", pt[5], 0) near("target y", pt[6], 0) near("target z", pt[7], -5)
assert(simd.mat4():scale(0):invert() == nil)
fails("a matrix needs 16 numbers, not 2", simd.mat4, { 1, 2 })
fails("vector has no direction", function() simd.mat4():rotate(1, 0, 0, 0) end)
fails("vector has no direction", function() simd.mat4():look_at(1, 1, 1, 1, 1, 1) end)
fails("simd.mat4 expected, got simd.f64", function() simd.mat4():mul(pt) end)
fails("index 17 is outside the array (size 16)", function() m[17] = 1 end)
fails("must be greater than the near distance", function() m:perspective(1, 1, 5, 5) end)

-- Memory
if mem then
  local function live() mem.collect() return mem.stats().arrays end
  local before = live()
  local most = 0
  for i = 1, 200000 do
    local tmp = simd.f32(100, i)
    if i % 1000 == 0 then most = math.max(most, collectgarbage("count")) end
  end
  assert(most < 8000, "arrays pile up: " .. most .. " KB")
  assert(live() <= before + 1)

  -- In use only through a table, a captured variable, a coroutine, a weak key's value
  local held = { deep = { simd.f64(9, 1) } }
  local get
  do local own = simd.f64(9, 2) get = function() return own end end
  local co = coroutine.wrap(function() local own = simd.f64(9, 3) coroutine.yield() return own end)
  co()
  local weak = setmetatable({ simd.f32(5) }, { __mode = "v" })
  local keys = setmetatable({}, { __mode = "k" })
  local key = simd.f32(5)
  keys[key] = simd.f32(5, 4)
  keys[simd.f32(5)] = 1
  live()
  for _ = 1, 100 do local tmp = simd.f64(9, 9) end
  assert(held.deep[1]:sum() == 9 and get():sum() == 18 and co():sum() == 27 and keys[key]:sum() == 20)
  assert(#weak == 0)
  local left = 0
  for _ in pairs(keys) do left = left + 1 end
  assert(left == 1)

  -- `mem.scope` frees what is made inside, also after an error and with places used again
  live()
  local start = mem.stats().arrays
  for i = 1, 1000 do
    mem.scope(function()
      local x = simd.f32(100000, 1)
      local y <close> = simd.f32(10, 1)
      mem.scope(function() local z = simd.mat4() end)
      assert(x:sum() == 100000)
    end)
    pcall(mem.scope, function() local x = simd.f32(1000) error("x") end)
  end
  assert(mem.stats().arrays == start)
  local kept
  do
    local x <close> = simd.f32(1000)
    kept = x
  end
  assert(#kept == 0 and kept:sum() == 0 and #kept:to_table() == 0)
  local gone = simd.f32(3)
  assert(mem.free(gone) and not mem.free(gone))
  fails("simd array expected", simd.f32(1).add, gone, 1)

  -- No garbage from calculating
  local x, y = simd.f32(1000), simd.f32(1000, 1)
  live()
  local count = collectgarbage("count")
  for _ = 1, 1000 do x:add_scaled(y, 0.5):clamp(0, 9):mul(2):sum() end
  assert(collectgarbage("count") - count < 1)
end

-- Compute tasks get and return copies. What was one array is one array there, too.
if task then
  local x, mat = simd.f32(1000, 2), simd.mat4():translate(1, 2, 3)
  local function work(arr, same_arr, matrix, factor)
    assert(arr == same_arr)
    arr:mul(factor)
    return { arr = arr, moved = matrix:translate(1, 1, 1), sum = x:sum() }
  end
  task.scope(function(s)
    local t = s:spawn({ kind = "compute" }, work, x, x, mat, 3)
    local got = t:await()
    assert(got.arr:sum() == 6000 and got.sum == 6000 and x:sum() == 2000)
    assert(got.moved[13] == 2 and mat[13] == 1)
  end)
end

print("simd: " .. checks .. " checks OK")
