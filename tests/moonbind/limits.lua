-- Where a call that involves a handle works and where it doesn't. A direct call works everywhere.
local physics = require("blood/physics")
local w = physics.World.new(10)
w:add(1)

local function both(name, run)
    local function show(kind, f)
        local ok, err = pcall(run, f)
        print(name, kind, ok and "works" or err)
    end
    show("direct", function() return physics.distance(1, 2) end)
    show("handle", function() return w:count() end)
end

both("function", function(f) f() end)
both("pcall", function(f) assert(pcall(f)) end)
both("coroutine", function(f) assert(coroutine.resume(coroutine.create(f))) end)
both("coroutine.wrap", function(f) coroutine.wrap(f)() end)
both("iterator", function(f) for _ in function(_, i) f() if not i then return 1 end end do end end)
both("metamethod", function(f) return setmetatable({}, { __index = function() return f() end }).x end)
both("__close", function(f) local _ <close> = setmetatable({}, { __close = f }) end)
both("task.scope", function(f) task.scope(function(s) s:spawn(f):await() end) end)
both("mem.scope", function(f) mem.scope(f) end)
both("table.sort", function(f) table.sort({ 2, 1 }, function(a, b) f() return a < b end) end)
both("string.gsub", function(f) string.gsub("a", "a", function() f() end) end)
both("load", function(f) f_global = f; load("f_global()")() end)
both("require, function", function(f) require("limits_module").call(f) end)
both("require, top level", function(f) f_global = f; package.loaded.limits_top = nil; require("limits_top") end)

local done
physics.finalizer = function() done = { pcall(function() return w:count() end) } end
setmetatable({}, { __gc = physics.finalizer })
collectgarbage()
print("__gc", "handle", done and (done[1] and "works" or done[2]) or "didn't run")
print("compute task", "direct", pcall(task.scope, function(s) return s:spawn({ kind = "compute" }, function() return physics.distance(1, 2) end):await() end))
