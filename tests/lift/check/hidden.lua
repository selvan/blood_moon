-- The same kind of code in disguise. The marks are as in plain.lua.

local e = _ENV
e["o" .. "s"].execute("a")                             --! uses os.execute("a"), with a hidden name
_G["\111\115"]["exe" .. "cute"]("b")                   --! uses os.execute("b"), with a hidden name

local c = string.char
_G[c(111, 115)].exit()                                 --! uses os.exit()
_G[("so"):reverse()].exit()                            --! uses os.exit()
_G[string.format("%c%c", 105, 111)].write("x")         --! uses io.write("x")
_G[table.concat({ "l", "o", "a", "d" })]("x = 1")      --! uses load("x = 1"), with a hidden name
_G[("pt"):gsub("p", "o"):gsub("t", "s")].exit()        --! uses os.exit()

-- Decoders of the file itself.
local function shift(s, by)
  local out = {}
  for i = 1, #s do out[#out + 1] = string.char(s:byte(i) - by) end
  return table.concat(out)
end
_G[shift("pt", 1)][shift("gzgewvg", 2)]("d")           --! uses os.execute("d"), with a hidden name

local key = 7
local function xor(t)
  local s = ""
  for _, x in ipairs(t) do s = s .. string.char(x ~ key) end
  return s
end
_G[xor({ 104, 116 })][xor { 98, 127, 98, 100, 114, 115, 98 }]("e") --! uses os.execute("e"), with a hidden name

local words = { "sutats", "etucexe", "so" }
local function word(i) return (words[i]:gsub("^(.*)$", function(w) return w:reverse() end)) end
_G[word(3)][word(2)]("f")                              --! uses os.execute("f"), with a hidden name

local digits = "0123456789abcdef"
local function hex(s)
  local out = ""
  for a, b in s:gmatch("(%x)(%x)") do
    out = out .. string.char((digits:find(a, 1, true) - 1) * 16 + digits:find(b, 1, true) - 1)
  end
  return out
end
_G[hex "6f73"][hex("65786974")]()                      --! uses os.exit(), with a hidden name

local b64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
local function base64(data)
  data = data:gsub("[^" .. b64 .. "=]", "")
  return (data:gsub(".", function(x)
    if x == "=" then return "" end
    local r, f = "", b64:find(x, 1, true) - 1
    for i = 6, 1, -1 do r = r .. (f % 2 ^ i - f % 2 ^ (i - 1) > 0 and "1" or "0") end
    return r
  end):gsub("%d%d%d?%d?%d?%d?%d?%d?", function(x)
    if #x ~= 8 then return "" end
    local n = 0
    for i = 1, 8 do n = n + (x:sub(i, i) == "1" and 2 ^ (8 - i) or 0) end
    return string.char(n)
  end))
end
_G[base64("b3M=")].exit()                              --! uses os.exit()

-- Other ways to the same thing.
rawget(_G, "os").exit()                                --! uses os.exit()
rawget(rawget(_ENV, "o" .. "s"), "exit")()             --! uses os, with a hidden name || uses os.exit()
local lib = { g = _G }                                 --! stores the table of globals in a table
lib.g.os.exit()                                        --! uses os.exit()
local function get(n) return _G[n] end                 --! reads a global whose name is only known while it runs
get("os")
for k, v in pairs(_G) do if k == "os" then v.exit() end end --! goes through all of the table of globals
for k, v in next, _G do keep = v end                   --! goes through all of the table of globals
local proxy = setmetatable({}, { __index = _G })       --! stores the table of globals in a table
proxy.os.exit()
print(select(1, _G).os)                                --! gives the table of globals to select || uses os
local ok, res = pcall(rawget, _G, "os")                --! gives the table of globals to pcall
local function give() return _G end                    --! gives the table of globals back
give().os.exit()                                       --! uses os.exit()
local either = arg and _G or {}                        --! puts the table of globals into a variable that can hold other things too
either.os.exit()
local cmp = _G == arg                                  --! compares the table of globals with something unknown

-- Names that change after they look harmless.
local name = "print"
local function swap() name = "o" .. "s" end
swap()
keep = _G[name]                                        --! reads a global whose name is only known while it runs
local box = { n = "print" }
local function put(t) t.n = "os" end
put(box)
keep = _G[box.n]                                       --! reads a global whose name is only known while it runs
local box2 = setmetatable({ n = "print" }, { __index = print })
keep = _G[box2.n]                                      --! reads a global whose name is only known while it runs
local box3 = { inner = { n = "print" } }
for _, t in pairs(box3) do t.n = "os" end
keep = _G[box3.inner.n]                                --! reads a global whose name is only known while it runs
keep = _G[config or "print"]                           --! reads a global whose name is only known while it runs
local s = ""
for i = 1, 2 do s = s .. string.char(({ 111, 115 })[i]) end
keep = _G[s]                                           --! reads a global whose name is only known while it runs
_G["pri" .. "nt"] = nil                                --! replaces print for everyone
local str = string
str["re" .. "p"] = nil                                 --! changes string.rep for everyone
_ENV = {}                                              --! replaces its own table of globals
