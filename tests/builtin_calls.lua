-- Calls built-in functions with all sorts of arguments. A call in the usual form can take a direct way in the
-- VM, and has to do the same as one through `pcall`, which doesn't. With any argument it prints each result,
-- so that the output can be compared with that of C Lua 5.5.

local function locked() return setmetatable({1, 2}, {__index = function(_, k) return k end, __len = function() return 7 end, __metatable = "locked"}) end
local fns = {
  type = type, tonumber = tonumber, assert = assert, select = select, ipairs = ipairs, next = next, rawget = rawget, rawset = rawset,
  rawequal = rawequal, rawlen = rawlen, setmetatable = setmetatable, getmetatable = getmetatable, abs = math.abs, floor = math.floor,
  ceil = math.ceil, sqrt = math.sqrt, sin = math.sin, cos = math.cos, min = math.min, max = math.max, tointeger = math.tointeger,
  mathtype = math.type, random = math.random, len = string.len, byte = string.byte, sub = string.sub, insert = table.insert,
  remove = table.remove, unpack = table.unpack, char = string.char, upper = string.upper,
}
local names = {}
local verbose = ...
for k in pairs(fns) do names[#names + 1] = k end
table.sort(names)
local values = {
  function() return nil end, function() return false end, function() return 0 end, function() return 1 end, function() return 2 end, function() return -1 end,
  function() return -4 end, function() return 9 end, function() return 2.5 end, function() return -0.0 end, function() return 0 / 0 end, function() return 1 / 0 end,
  function() return math.mininteger end, function() return math.maxinteger end, function() return "#" end, function() return "#x" end, function() return "" end,
  function() return "hello" end, function() return "0x10" end, function() return "\xff\0b" end, function() return {10, 20, 30} end, function() return {} end,
  function() return {x = 1} end, locked, function() return print end,
}
local function show(v, inner)
  if v ~= v then return "nan" end
  if type(v) == "table" then
    local out = {}
    for i = 1, 5 do local e = rawget(v, i) out[i] = type(e) == "table" and (inner and "..." or show(e, true)) or tostring(e):gsub(": .*", "") end
    return "{" .. table.concat(out, ",") .. ";" .. tostring(rawget(v, "x")) .. ";" .. tostring(getmetatable(v) ~= nil) .. "}"
  end
  if type(v) == "function" then return "function" end
  return math.type(v) == "float" and string.format("%.14g f", v) or string.format("%q", v)
end
local function line(ok, ...)
  local n, out = select("#", ...), {tostring(ok)}
  if not ok and type((...)) ~= "string" then return "false " .. show((...)) end
  if not ok then return "false " .. tostring((...)):gsub("^[^ ]*:%d+: ", ""):gsub("to '[^']*'", "to F"):gsub(" %(.- '.-'%)$", ""):sub(1) end
  for i = 1, n do out[#out + 1] = show((select(i, ...))) end
  return table.concat(out, " ")
end
local count = 0
local function check(name, n, x, y, z)
  local f = fns[name]
  local function args()
    local a, b, c = x and x(), y and y(), z and z()
    return a, b, c
  end
  local function seed() if name == "random" then math.randomseed(5) end end
  local a, b, c = args()
  local list = {a, b, c}
  seed()
  local slow
  if n == 0 then slow = line(pcall(f)) elseif n == 1 then slow = line(pcall(f, a)) elseif n == 2 then slow = line(pcall(f, a, b)) else slow = line(pcall(f, a, b, c)) end
  slow = slow .. " | " .. show(a)
  local function same(how, got)
    got = got .. " | " .. show(a)
    if got ~= slow then error(name .. " " .. n .. " " .. how .. ": " .. got .. " instead of " .. slow, 0) end
  end
  a, b, c = args() seed()
  same("list", line(pcall(function()
    local r
    if n == 0 then r = table.pack(f()) elseif n == 1 then r = table.pack(f(a)) elseif n == 2 then r = table.pack(f(a, b)) else r = table.pack(f(a, b, c)) end
    return table.unpack(r, 1, r.n)
  end)))
  a, b, c = args() seed()
  same("tail", line(pcall(function()
    if n == 0 then return f() elseif n == 1 then return f(a) elseif n == 2 then return f(a, b) else return f(a, b, c) end
  end)))
  a, b, c = args() list = {a, b, c} seed()
  same("open", line(pcall(function() return f(table.unpack(list, 1, n)) end)))
  a, b, c = args() seed()
  local p, q, r, s, t = 1, 2, 3, 4, 5
  local ok = pcall(function()
    if n == 0 then p, q, r = f() elseif n == 1 then p, q, r = f(a) elseif n == 2 then p, q, r = f(a, b) else p, q, r = f(a, b, c) end
  end)
  if s ~= 4 or t ~= 5 then error("lost a variable") end
  if ok then
    a, b, c = args() seed()
    local r1 = table.pack(f(table.unpack({a, b, c}, 1, n)))
    if show(p) ~= show(r1[1]) or show(q) ~= show(r1[2]) or show(r) ~= show(r1[3]) then error(name .. ": three results") end
  end
  count = count + 1
  if verbose then print(name, n, slow) end
end
for _, name in ipairs(names) do
  check(name, 0)
  for _, x in ipairs(values) do
    check(name, 1, x)
    for _, y in ipairs(values) do
      check(name, 2, x, y)
      if name == "sub" or name == "rawset" or name == "byte" or name == "select" or name == "max" or name == "random" or name == "insert" then
        for _, z in ipairs(values) do check(name, 3, x, y, z) end
      end
    end
  end
end
print("ALL CALLS OF BUILT-IN FUNCTIONS AGREE:", count)
