-- `mem.scope` frees all that is made inside, and nothing else.
-- Run with: bloodmoon run tests/scopes.lua

-- The table for the result is made beforehand, as it counts too.
local function counts(out)
  mem.collect()
  local s = mem.stats()
  for _, kind in ipairs { "tables", "closures", "upvalues", "scoped", "arrays" } do out[kind] = s[kind] end
end

-- Leaves free places, which new objects get before the end of the list grows.
local function make_holes()
  local t = {}
  for i = 1, 5000 do t[i] = { function() return i end, simd.f32(1) } end
end

local cases = {
  tables = function() local q = {} for j = 1, 10 do q[j] = {} end end,
  functions = function() local q = {} for j = 1, 10 do q[j] = function() return q end end end,
  variables = function() local q = {} for j = 1, 10 do local k = j q[j] = function() k = k + 1 return k end end end,
  arrays = function() local q = { simd.f32(10), simd.mat4() } end,
  nested = function()
    local q = {}
    mem.scope(function() q[1] = { {}, {} } end)
    q[2] = { {} }
    pcall(mem.scope, function() q[3] = { {} } error("x") end)
  end,
  coroutine = function()
    local co = coroutine.wrap(function() local t = { {}, {} } coroutine.yield(#t) end)
    assert(co() == 2)
  end,
  ["error"] = function() local q = { {}, {} } error("stop") end,
  -- Far more than are in use at once
  ["short-lived"] = function() local keep = { {} } for j = 1, 5000 do local t = { j } end assert(#keep[1] == 0) end,
}
for name, body in pairs(cases) do
  local before, after = {}, {}
  make_holes()
  counts(before)
  counts(after)
  pcall(mem.scope, body)
  counts(before)
  for _ = 1, 50 do pcall(mem.scope, body) end
  counts(after)
  for kind, n in pairs(before) do
    if after[kind] ~= n then error(("%s: %d %s left over"):format(name, after[kind] - n, kind)) end
  end
end

-- What is from outside stays, also if a scope is the first to capture it.
for round = 1, 2 do
  local k = 1
  local a = function() return k end
  local first = 1
  local list = { {} }
  mem.scope(function()
    local f = function() k = k + 1 first = first + 10 list[1].x = k end
    f()
  end)
  local b = function() first = first + 1 return first end
  assert(a() == 2 and k == 2 and b() == 12 and first == 12 and list[1].x == 2)
  local s = 0
  for i = 1, 3 do
    local n = i
    mem.scope(function() for j = 1, 3 do local f = function() n = n + j end f() end end)
    s = s + n
  end
  assert(s == 24)
  assert(select("#", mem.scope(function() return 1, nil, "a", nil end)) == 4)
  local ok, e = pcall(mem.scope, function() error("text", 0) end)
  assert(not ok and e == "text")
  make_holes()
  mem.collect()
end
print("scopes: OK")
