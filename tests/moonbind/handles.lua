-- What a script can do wrong with a handle. Each must be a Lua error or do no harm.
local physics = require("blood/physics")
local World = require("blood/physics/World")
assert(World == physics.World and package.loaded["blood/physics"] == physics)
assert(rawget(_G, "physics") == nil and rawget(_G, "physics.World") == nil)

local function fails(want, f, ...)
    local ok, err = pcall(f, ...)
    assert(not ok and tostring(err):find(want, 1, true), tostring(err))
end

local w = World.new(10)
w:add(5)
fails("physics.World expected, got no value", World.count)
fails("physics.World expected, got table", World.count, {})
fails("physics.World expected, got number", World.count, 1)
fails("physics.World expected", World.count, setmetatable({}, { __index = World }))
fails("number expected, got string", World.new, "x")
fails("negative", w.height, w, -1)
fails("no integer", w.height, w, 0.5)
fails("not UTF-8", physics.describe, "\xff", 1)
fails("protected metatable", setmetatable, w, {})
assert(getmetatable(w) == false)
assert(physics.describe("ä€😀", 1) == "ä€😀 moves at 1.0 m/s")

-- Fields of its own don't matter, also without the checks of the metatable.
w.count, w[1] = "mine", 7
assert(World.count(w) == 1)

-- A freed handle, and a new one in its place.
local old = World.new(1)
mem.free(old)
fails("expected", World.count, old)
local new = {}
for i = 1, 5000 do new[i] = World.new(i); new[i]:add(i) end
fails("expected", World.count, old)
for i = 1, 5000 do assert(new[i]:height(0) == i) end

-- Handles in several coroutines and tasks at once, with collections in between.
local sum = 0
task.scope(function(s)
    for i = 1, 50 do
        s:spawn(function()
            local mine = World.new(i)
            for k = 1, 20 do
                mine:add(k)
                if k % 10 == 0 then collectgarbage() end
                task.yield()
            end
            assert(mine:count() == 20 and mine:height(4) == 5.0)
            sum = sum + i
        end)
    end
end)
assert(sum == 1275)

-- One that only a waiting call holds.
assert((function() local x = World.new(1); return x end)():add(3) == 0)
print("ok")
