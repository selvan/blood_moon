-- Loads damaged bytecode and runs it if `load` takes it. An error is fine, but nothing may end the program.
--   bloodmoon run tests/damaged_bytecode.lua [seed] [count]
--   bloodmoon run --read . tests/damaged_bytecode.lua [seed] [count] [file.luac ...]   also with these files
local seed, count = tonumber(arg[1] or 1), tonumber(arg[2] or 3000)

local source = [[
local t, s = { 1, 2, 3, x = { y = "z" } }, 0
local function va(...) local n, a, b = select("#", ...), ... return n, a, b, ... end
for i = 1, 5 do s = s + i * 2 - 1 // 1 if s > 7 then t[#t + 1] = s .. "a" .. i end end
for k, v in pairs(t) do s = s + (tonumber(k) or 1) end
for i, v in ipairs(t) do t[i] = v end
local mt = setmetatable({}, { __index = function(a, b) return b end, __add = function(a, b) return 1 end,
  __close = function() s = s + 1 end, __call = function(self, ...) return ... end })
do local c <close> = mt local function up() s = s + 1 return s, c end up() end
local r = { va(1, 2, 3) }
r[4], r.z, r[5] = mt + 1, mt.foo, mt(1, 2)
while s < 100 do s = s * 2 if s == 50 then break end end
local co = coroutine.wrap(function(a) local b = coroutine.yield(a + 1) return b & 3 | 4 end)
co(1) co(2)
local ok, e = pcall(function() local q q.x = 1 end)
return va(s, string.format("%d", 3) .. tostring(not ok), e)
]]

local f = assert(load(source, "@m"))
local whole = { string.dump(f), string.dump(f, true) }
for i = 3, #arg do
  local h = assert(io.open(arg[i], "rb"))
  whole[#whole + 1] = h:read("a")
  h:close()
end
for _, chunk in ipairs(whole) do assert(load(chunk, "whole", "b")) end

local random = math.random
math.randomseed(seed)

local function damage(s)
  for _ = 1, random(3) do
    local p, how = random(7, #s), random(4)
    local new
    if how == 1 then new = string.char(random(0, 255))
    elseif how == 2 then new = string.char(s:byte(p) ~ 1 << random(0, 7))
    elseif how == 3 then new = string.pack("<I4", random(0, 0xffffffff))
    else local q = random(7, #s - 4) new = s:sub(q, q + 3) end
    s = s:sub(1, p - 1) .. new .. s:sub(p + #new)
  end
  return s
end

local hidden = { os = true, io = true, load = true, dofile = true, loadfile = true, debug = true, require = true, package = true, _G = true, print = true }
local env = setmetatable({}, { __index = function(_, k) if not hidden[k] then return _G[k] end end })
local refused, ran = 0, 0
for _ = 1, count do
  local g = load(damage(whole[random(#whole)]), "damaged", "b", env)
  if g then
    ran = ran + 1
    coroutine.resume(coroutine.create(function()
      debug.sethook(function() error("too long") end, "", 20000)
      pcall(g)
      debug.sethook()
      debug.getinfo(g, "nSlutfL")
      for i = 1, 5 do debug.getlocal(g, i) end
      string.dump(g)
    end))
  else
    refused = refused + 1
  end
end
print("damaged bytecode: " .. refused .. " refused, " .. ran .. " ran, nothing ended the program")
