-- Ordinary code. The report must have nothing for it.

local floor, insert, unpack = math.floor, table.insert, table.unpack
local M = { version = "1.0", list = {} }
M.__index = M

function M.new(name) return setmetatable({ name = name, items = {} }, M) end
function M:add(x) insert(self.items, x) return self end
function M:each(f) for i, x in ipairs(self.items) do f(i, x) end end
function M:total()
  local n = 0
  for _, x in pairs(self.items) do n = n + (tonumber(x) or 0) end
  return n
end
setmetatable(M, { __call = function(_, ...) return M.new(...) end })

local colors = { red = { 255, 0, 0 }, green = { 0, 255, 0 } }
local handlers = {}
function handlers.key(k) return colors[k] end
function handlers.mouse(x, y) return x + y end
local function send(name, ...)
  local h = handlers[name]
  if h then return h(...) end
end

local co = coroutine.wrap(function(a) while true do a = coroutine.yield(a * 2) end end)
local text = ("%s has %d"):format("list", 3):upper():gsub("%s+", "_")
local ok, err = pcall(error, { code = 1 })
local m = M("a"):add(1):add("2")
m:each(function(i, x) print(i, x) end)
print(m:total(), send("key", "red")[1], co(4), text, ok, err.code, floor(3.7), unpack({ 1, 2 }))

state = { score = 0 }
function update(dt) state.score = state.score + dt end
for i = 1, 100 do update(1 / 60) end
if type(state.score) == "number" and next(state) then print(string.rep("-", 20)) end
local long = {}
for i = 1, 10000 do long[#long + 1] = i end
local mt = getmetatable(m)
print(mt == M, #long, select("#", 1, 2), tostring(nil), math.huge > 1, utf8 and utf8.char(228))
return M
