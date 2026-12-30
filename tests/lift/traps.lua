-- Each line that creates something in a loop says what the report must say about it:
-- `yes` for avoidable, `no` for has to stay.

local keep, kept_by, sum = {}, nil, 0

local function store(t) kept_by = t end
local function store_deep(t) store(t) end
local function change(t) t.x = t.x + 1 end
local function read(t) return t.x end
local function read_deep(t, n) if n > 0 then return read_deep(t, n - 1) end return read(t) end
local function pass(t) return t end
local function rest(...) return select("#", ...) end

for i = 1, 3 do
  local a = { x = i, y = 2 }                           --> yes
  sum = sum + a.x + a.y
  local b = { x = 1 }                                  --> yes
  b.x = b.x + i
  b.z = i
  sum = sum + b.x + b.z
  if i == 2 then b.w = 1 end
  sum = sum + (b.w or 0)

  -- Kept somewhere.
  local c = { x = i }                                  --> no
  keep[i] = c
  local d = { x = i }                                  --> no
  store(d)
  local e = { x = i }                                  --> no
  store_deep(e)
  local f = { x = i }                                  --> no
  G = f
  local g = { x = i }                                  --> no
  local h = { inner = g }                              --> yes
  sum = sum + h.inner.x
  local j = { x = i }                                  --> no
  local k = j
  keep[k] = true
  local l = { x = i }                                  --> no
  sum = sum + (l == kept_by and 1 or 0)
  local m = { x = i }                                  --> no
  sum = sum + pass(m).x
  local n = { x = i }                                  --> no
  unknown_function = unknown_function or function() end --> no
  unknown_function(n)

  -- More than its fields.
  local o = setmetatable({}, { __index = keep })       --> no --> no
  sum = sum + (o.zzz or 0)
  local p = { 1, 2, 3 }                                --> yes
  for _, v in ipairs(p) do sum = sum + v end
  local q = { 1, 2, i }                                --> no
  for _, v in ipairs(q) do sum = sum + v end
  local r = { 10, 20, 30 }                             --> yes
  sum = sum + r[i]
  local s = { 10, 20, 30 }                             --> no
  s[i] = 5
  sum = sum + s[i]
  local t = { 3, 1, 2 }                                --> no
  table.sort(t)
  sum = sum + t[1]
  local u = { 3, 1, 2 }                                --> yes
  sum = sum + #u + read({ x = 1 })                     --> yes
  local v = { x = 1 }                                  --> no
  change(v)
  sum = sum + v.x
  local w = { x = 1 }                                  --> yes
  sum = sum + read_deep(w, 3)
  local x = { rest(1, 2) }                             --> no
  sum = sum + #x
  local y
  if i == 1 then y = { x = 1 } else y = { x = i } end  --> yes --> no
  sum = sum + y.x

  -- Functions.
  local n1 = function(z) return z + 1 end              --> yes
  sum = sum + n1(i)
  local n2 = function(z) return z + sum end            --> yes
  sum = sum + n2(i)
  local n3 = function() return i end                   --> no
  sum = sum + n3()
  keep.f = function() return 1 end                     --> no
  pcall(function() error("x") end)                     --> yes
  local text = "a" .. i                                --> no
  local text2 = tostring(i)                            --> no
end

-- A table that lives longer than one round.
local last = { x = 0 }
for i = 1, 3 do
  sum = sum + last.x
  last = { x = i }                                     --> no
end

-- An error in the loop can still see the table.
for i = 1, 3 do
  local ok = pcall(error, { code = i })                --> no
end

-- Nothing here is in a loop.
local one = { x = 1 }
do local two = function() return one end two() end
print(sum)
