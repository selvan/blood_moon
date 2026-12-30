-- Ways to hand the table of globals, or a library, to code that is not followed. Marks as in plain.lua.

(function(...) local e = ... e.os.exit() end)(_ENV)    --! gives the table of globals to
local function f(_ENV) return os.exit end f(_G)        --! gives the table of globals to f()
print(pcall(error, _G))                                --! gives the table of globals to pcall
_G[arg and "os" or "io"].x()                           --! reads a global whose name is only known while it runs
local x <const> = os                                   --! uses os
xpcall(load, print, "x=1")                             --! uses load
e2 = _G                                                --! puts the table of globals into a global that other code can change
e2.os.exit()
local w = coroutine.wrap(function(g) g.os.exit() end)
w(_G)                                                  --! gives the table of globals to unknown code
string.gsub("os", "%w+", _G)                           --! gives the table of globals to string.gsub
local o = setmetatable({}, { __add = function(a) a.os.exit() end })
local _ = _G + o                                       --! uses the table of globals in a way that cannot be followed
local t = {}
t[_G] = 1                                              --! stores the table of globals in a table
for k in pairs(t) do k.os.exit() end
local g
function setg() g = _G end                             --! puts the table of globals into a variable that can hold other things too
setg()
g.os.exit()
local k = {}
k.n = "print"
setmetatable(k, { __newindex = 1 })
_G[k.n] = 1                                            --! writes a global whose name is only known while it runs
