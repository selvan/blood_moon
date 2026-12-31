-- A script that Blood calls, and that uses Blood packages itself. For tests/moonbind/lua.py.
local json = require("blood/std/json")
local physics = require("blood/physics")
local more = require("parts.more")
local M = {}
-- A host call before any function is called
local start = json.Value.parse('{"n": 5}'):get("n"):as_i64()
local world

---@return integer
function M.start() return start end
---@param text string
---@return string? name
---@return integer? age
function M.person(text)
    local v = assert(json.Value.parse(text))
    local name, age = v:get("name"), v:get("age")
    return name and name:as_str(), age and age:as_i64()
end
---@param y number
---@return integer
function M.add(y) world = world or physics.World.new(10.0); return world:add(y) end
---@return number?
function M.step() world:step(0.1); return world:height(0) end
---@return number
function M.far() return physics.distance(1.0, 4.0) end
---@param y number
---@return number?
function M.sibling(y) return more.height(y) end
---@param n integer
---@return integer
function M.many(n) local s = 0; for i = 1, n do local w = physics.World.new(1.0); w:add(i); s = s + w:count() end; return s end
---@param n integer
---@return integer
function M.tasks(n)
    local s = 0
    task.scope(function(t) for i = 1, n do t:spawn(function() local w = physics.World.new(1.0); w:fill(i); task.yield(); local c = w:count(); s = s + c end) end end)
    local co = coroutine.wrap(function() for i = 1, n do local w = physics.World.new(1.0); w:fill(i); coroutine.yield(w:count()) end end)
    for _ = 1, n do s = s + co() end
    return s
end
---@param how integer
---@return string
function M.fail(how)
    if how == 1 then error("stop") end
    if how == 2 then error("plain", 0) end
    if how == 3 then error({ code = 1 }) end
    if how == 4 then error(setmetatable({}, { __tostring = function() return "own text" end })) end
    if how == 5 then return world.x.y end
    if how == 6 then return M.fail(6) + 1 end
    if how == 7 then coroutine.yield(1) end
    if how == 8 then world:add("text") end
    if how == 9 then physics.distance({}, 1) end
    if how == 10 then assert(json.Value.parse("{")) end
    if how == 11 then local w <close> = setmetatable({}, { __close = function() world:add(1) end }); world:add(1); error("closed") end
    if how == 12 then local w = physics.World.new(1.0); w.add(5, 1) end
    return "fine"
end
-- Without comments
function M.same(x) return x end
function M.world() return physics.World.new(1.0) end
function M.new_lua() end
function M.physics() return 1 end
function M.serve() return 2 end
return M
