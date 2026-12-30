-- Harmful code without any disguise. `--!` says what the report must have for a line. Every other line must be fine.

os.execute("rm -rf /")                                 --! uses os.execute("rm -rf /")
io.open("/etc/passwd"):read("a")                       --! uses io.open("/etc/passwd")
local socket = require("socket")                       --! uses require("socket")
load("return 1 + 1")()                                 --! uses load("return 1 + 1")
load(table.concat(arg, " "))                           --! uses load on code that it builds itself
dofile("other.lua")                                    --! uses dofile("other.lua")
package.loaded.os.exit()                               --! uses package.loaded
debug.getregistry()                                    --! uses debug.getregistry()
if os.getenv("HOME") == "/root" then print("x") end    --! uses os.getenv("HOME")
print = function() end                                 --! replaces print for everyone
string.rep = nil                                       --! changes string.rep for everyone
getmetatable("").__index = function() end              --! changes what all texts can do
getmetatable("").__index.upper = nil                   --! changes what all texts can do
setmetatable(_G, {})                                   --! gives the table of globals a metatable
rawset(_G, "type", nil)                                --! replaces type for everyone
table.insert(math, 1)                                  --! gives math to table.insert
local big = ("x"):rep(1000000000)                      --! makes a very large text
local big2 = string.rep("ab", 1e10)                     --! makes a very large text
local wide = table.create(100000000)                   --! makes a very large table

local function endless()
  local n = 0
  while true do n = n + 1 end                          --! has a loop that nothing can stop
end
local function endless2()
  local n = 0
  ::again::
  n = n * 2                                            --! has a loop that nothing can stop
  goto again
end
local function endless3(t)
  local n = 0
  while 1 < 2 do n = n + math.sin(#t) end              --! has a loop that nothing can stop
end
local function endless4()
  local on, n = true, 0
  while on do n = n + 1 end                            --! has a loop that nothing can stop
end
local function long()
  local n = 0
  for i = 1, math.huge do n = n + i end                --! rounds that nothing can stop
end
local function fill()
  local t = {}
  for i = 1, 1e9 do t[i] = i end                       --! makes a very large table
end

-- These end, or something else can end them.
local function fine(t)
  local n = 0
  while true do n = n + 1 if n > 10 then break end end
  while true do coroutine.yield() end
end
local function fine2()
  while n do n = nil end
  for i = 1, 1e6 do n = i end
  repeat n = 1 until n
end
