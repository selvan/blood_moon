-- Tables, metatables and calls: each result is checked against a slow way to get the same, and a
-- checksum of all of them is printed. C Lua 5.5 prints the same number.
local sum, count = 0, 0
local function note(v)
    local s = math.type(v) == "float" and string.format("%.17g", v) or tostring(v)
    for i = 1, #s do sum = (sum * 31 + s:byte(i)) % 1000000007 end
    count = count + 1
end
local function same(a, b, what)
    if not rawequal(a, b) and a == a then error((what or "") .. ": " .. tostring(a) .. " is not " .. tostring(b), 2) end
    note(type(a) == "table" and "table" or type(a) == "function" and "function" or a)
end

local seed = 7
local function rnd(n) seed = (seed * 1103515245 + 12345) % 2147483648; return seed // 65536 % n + 1 end

-- Keys of every kind. `log` holds what the table should have, found by comparing one after another.
local obj, fn, co = {}, function() end, coroutine.create(function() end)
local keys = { 1, 2, 3, 4, 0, -1, 5, 9, 1.5, -0.5, 1e300, 2^53, 1 << 62, math.mininteger, "x", "y", "z", "", "1",
    "a long string that is more than forty bytes long", true, false, obj, fn, co, print, 1/0, -1/0 }
for i = 1, 40 do keys[#keys + 1] = "k" .. i end
local function find(log, k) for i = 1, #log do if log[i][1] == k then return log[i] end end end
for round = 1, 60 do
    local t, log = {}, {}
    for step = 1, 120 do
        local k = keys[rnd(#keys)]
        local what = rnd(5)
        local v = what == 1 and nil or what == 2 and {} or what == 3 and "s" .. step or what == 4 and step / 4 or step
        if what == 1 then v = nil end
        t[k] = v
        local e = find(log, k)
        if e then e[2] = v else log[#log + 1] = { k, v } end
        local probe = keys[rnd(#keys)]
        local p = find(log, probe)
        same(t[probe], p and p[2], "read")
        if step % 40 == 0 then collectgarbage() end
    end
    local n, live = 0, 0
    -- Not in the checksum: the order is not defined.
    for k, v in pairs(t) do n = n + 1; assert(v == find(log, k)[2]) end
    for i = 1, #log do if log[i][2] ~= nil then live = live + 1 end end
    same(n, live, "count")
end

-- A float that is a whole number is the integer key.
do
    local t = { 10, 20, 30 }
    same(t[2.0], 20); t[3.0] = 33; same(t[3], 33); t[4.0] = 44; same(#t, 4)
    t[2^53] = "big"; same(t[1 << 53], "big")
    t[-0.0] = "zero"; same(t[0], "zero"); same(t[0.0], "zero")
    same(math.type(next({ [7.0] = 1 })), "integer")
    same(t["2"], nil)
end

-- Bad keys.
do
    local t = {}
    local function why(f, ...) local ok, e = pcall(f, ...); same(ok, false); note((e:gsub("^[^ ]*:%d+: ", ""))) end
    why(function() t[nil] = 1 end)
    why(function() t[0/0] = 1 end)
    why(function() local k; t[k] = nil end)
    same(t[nil], nil); same(t[0/0], nil)
    why(function() local u; return u.x end)
    why(function() local u; u.x = 1 end)
    why(function() local u = {}; return u.x.y end)
    why(function() local u = {}; u.x.y = 1 end)
    why(function() local u = {}; u:nothing() end)
    why(function() local u = 5; return u[1] end)
    why(function() local u = true; u[1] = 1 end)
    why(function() return #5 end)
    why(function() return undefined_name.x end)
    why(function() return ("x").y.z end)
    why(next, {}, "missing")
end

-- Lists: growing, shrinking, holes, keys that come backwards.
do
    local t = {}
    for i = 1, 300 do t[#t + 1] = i * 2; same(#t, i) end
    for i = 300, 151, -1 do t[i] = nil; same(#t, i - 1) end
    for i = 1, 150 do same(t[i], i * 2) end
    same(t[151], nil); same(t[0], nil); same(t[-1], nil)
    same(t[math.maxinteger], nil); same(t[math.mininteger], nil)
    t[math.maxinteger] = 1; t[math.mininteger] = 2
    same(t[math.maxinteger], 1); same(t[math.mininteger], 2)
    local b = {}
    for i = 64, 1, -1 do b[i] = i end
    same(#b, 64)
    for i = 1, 64 do same(b[i], i) end
    local h = { 1, 2, nil, 4 }
    same(h[3], nil); same(h[4], 4); h[3] = 3; same(#h, 4)
    local m = {}
    m.x = 1; for i = 1, 20 do m[i] = i end
    same(#m, 20); same(m.x, 1)
    for i = 1, 20 do same(m[i], i) end
    local g = { 1, 2, 3 }; g[2] = nil; same(g[2], nil); g[2] = "again"; same(g[2], "again"); same(#g, 3)
end

-- Constructors.
do
    local function many() return 1, 2, 3 end
    local t = { x = 1, y = 2, 10, 20, ["a b"] = 3, [30] = 4, many() }
    same(t.x, 1); same(t.y, 2); same(#t, 5); same(t["a b"], 3); same(t[30], 4); same(t[5], 3)
    same(#{ many(), many() }, 4); same(#{ (many()) }, 1); same(#{ n = 1 }, 0)
    local dup = { x = 1, x = 2, x = nil }; same(dup.x, nil); same(next(dup), nil)
    for i = 1, 50 do
        local p = { x = i, y = -i }
        same(p.x + p.y, 0); p.z = i; same(p.z, i); p.x = nil; same(p.x, nil); same(p.y, -i)
    end
end

-- Metatables: when `__index` and `__newindex` are asked, and when not.
do
    local calls = 0
    local mt = {
        __index = function(t, k) calls = calls + 1; if k ~= "none" then return tostring(k) .. "!" end end,
        __newindex = function(t, k, v) calls = calls + 1; rawset(t, k, v) end,
    }
    local t = setmetatable({ x = 1, 5 }, mt)
    same(t.x, 1); same(t[1], 5); same(calls, 0)
    same(t.y, "y!"); same(t[2], "2!"); same(t.none, nil); same(calls, 3)
    t.x = 2; t[1] = 6; same(calls, 3)
    t.y = 3; same(calls, 4); t.y = 4; same(calls, 4)
    t[2] = 7; same(calls, 5); t[2] = 8; same(calls, 5); same(#t, 2)
    t.x = nil; same(calls, 5); t.x = 9; same(calls, 6); same(rawget(t, "x"), 9)
    t[2] = nil; same(t[2], "2!"); t[2] = 1; same(calls, 8)
    -- Handlers that come, change and go.
    local m, u = {}, nil
    u = setmetatable({}, m)
    same(u.a, nil); m.__index = { a = 1 }; same(u.a, 1)
    m.__index = nil; same(u.a, nil)
    m.__index = function() return "f" end; same(u.a, "f"); same(u[1], "f")
    m.__index = { a = false }; same(u.a, false)
    u.b = 1; m.__newindex = {}; u.c = 2; same(rawget(u, "c"), nil); same(m.__newindex.c, 2)
    u.b = 3; same(rawget(u, "b"), 3)
    m.__newindex = nil; u.c = 5; same(rawget(u, "c"), 5)
    same(#u, 0); m.__len = function() return 42 end; same(#u, 42)
    local list = setmetatable({ 1, 2 }, m); same(#list, 42); m.__len = nil; same(#list, 2)
    setmetatable(u, nil); same(u.a, nil)
    local bad = setmetatable({}, { __index = 5 })
    same(pcall(function() return bad.x end), false)
end

-- Classes, several levels deep, and calls of their methods.
do
    local Base = {}; Base.__index = Base
    function Base.new(x) return setmetatable({ x = x }, Base) end
    function Base:get() return self.x end
    function Base:add(n, ...) self.x = self.x + n; return self, ... end
    function Base:name() return "base" end
    local prev, classes = Base, {}
    for i = 1, 6 do
        local parent = prev
        local C = setmetatable({}, { __index = parent }); C.__index = C
        C["only" .. i] = function(self) return self.x * i end
        if i % 2 == 0 then function C:name() return "c" .. i .. "," .. parent.name(self) end end
        classes[i] = C; prev = C
    end
    for i = 1, 6 do
        local o = setmetatable({ x = i }, classes[i])
        same(o:get(), i); same(o:name(), o.name(o)); same(o["only" .. i](o), i * i); same(o.only7, nil)
        same(select("#", o:add(1, nil, nil)), 3); same(o:get(), i + 1)
        o.get = function() return "own" end; same(o:get(), "own"); o.get = nil; same(o:get(), i + 1)
        o = o:add(1):add(2); same(o.x, i + 4)
        local a, b, c = o:add(0, "p"); same(a, o); same(b, "p"); same(c, nil)
    end
    function Base:get() return "changed" end
    same(setmetatable({}, classes[6]):get(), "changed")
    same(("abc"):upper(), "ABC"); same(("x"):rep(3), "xxx"); same(#("abc"):rep(2), 6)
    -- The object, the method or both in the register that gets the result.
    local s = Base.new(3); s = s.x; same(s, 3)
    local loop = setmetatable({}, {}); getmetatable(loop).__index = loop
    same(pcall(function() return loop.x end), false)
end

-- Handlers that pause the coroutine.
do
    local slow = setmetatable({}, {
        __index = function(t, k) return coroutine.yield(k) end,
        __newindex = function(t, k, v) rawset(t, k, coroutine.yield(v)) end,
        __len = function() return coroutine.yield("len") end,
    })
    local f = coroutine.wrap(function() local a = slow.p; slow.q = 5; local m = slow:method(1); return a, slow.q, #slow, m end)
    same(f(), "p"); same(f("A"), 5); same(f("B"), "method")
    same(f(function(self, n) return self == slow and n end), "len")
    local a, q, l, m = f(9); same(a, "A"); same(q, "B"); same(l, 9); same(m, 1)
end

-- A full collection in the middle of a method lookup.
do
    local clean = setmetatable({}, { __index = function(t, k) collectgarbage(); return function(self, n) return self == t and n end end })
    same(clean:method(2), 2)
    local function tail() return clean:other(3) end
    same(tail(), 3)
    local wait = setmetatable({}, { __index = function(t, k) return coroutine.yield(k) end })
    local f = coroutine.wrap(function() return wait:method(1) end)
    same(f(), "method"); collectgarbage()
    same(f(function(self, n) return self == wait and n end), 1)
end

-- Results of functions: fewer or more than the caller wants, and variables captured or to be closed.
do
    local function none() end
    local function one(a) return a end
    local function three(a) return a, a + 1, a + 2 end
    local function all(...) return ... end
    local function hold(a) local function g() a = a + 1; return a end; g(); return a, g end
    local closed = 0
    local function close(a) local c <close> = setmetatable({}, { __close = function() closed = closed + 1 end }); return a, closed end
    for i = 1, 30 do
        local a, b = none(); same(a, nil); same(b, nil)
        a, b = one(i); same(a, i); same(b, nil)
        a, b = three(i); same(b, i + 1)
        same((three(i)), i); same(select("#", three(i)), 3); same(select("#", none()), 0); same(select("#", all(nil, nil)), 2)
        local c, d, e, g = all(three(i)); same(e, i + 2); same(g, nil)
        local v, h = hold(i); same(v, i + 1); same(h(), i + 2); same(h(), i + 3)
        local x, y = close(i); same(x, i); same(y, i - 1); same(closed, i)
        same(#{ three(i), three(i) }, 4)
    end
    local up = { n = 0 }
    local function bump() up.n = up.n + 1; up[up.n] = up.n; return up end
    for i = 1, 40 do same(bump().n, i); same(#up, i) end
    counter_of_this_test = 0
    for i = 1, 40 do counter_of_this_test = counter_of_this_test + i end
    same(counter_of_this_test, 820); counter_of_this_test = nil; same(counter_of_this_test, nil)
end

-- Objects that only an old table holds have to outlive collections of young ones.
do
    local old = { list = {}, named = {} }
    collectgarbage(); collectgarbage()
    for i = 1, 3000 do
        old.list[i] = { i }
        old.named["n" .. i % 50] = { v = i }
        old.last = function() return i end
        local waste = { i, { i } }
        if i % 1000 == 0 then collectgarbage("step") end
    end
    for i = 1, 3000, 7 do same(old.list[i][1], i) end
    for i = 0, 49 do same(old.named["n" .. i].v % 50, i) end
    same(old.last(), 3000)
    for i = 1, 3000 do old.list[i] = { -i } end
    collectgarbage()
    for i = 1, 3000, 7 do same(old.list[i][1], -i) end
    local weak = setmetatable({}, { __mode = "v" })
    local kept = {}
    for i = 1, 20 do weak[i] = i == 3 and kept or {}; weak["k" .. i] = {} end
    collectgarbage()
    local n = 0; for _ in pairs(weak) do n = n + 1 end
    same(n, 1); same(weak[3], kept); weak.k1 = 5; same(weak.k1, 5)
end

-- Changing values during a traversal.
do
    local t = {}
    for i = 1, 30 do t[i] = i; t["s" .. i] = i end
    local total = 0
    for k, v in pairs(t) do total = total + v; t[k] = nil end
    same(total, 930); same(next(t), nil)
    for i = 1, 10 do t["s" .. i] = i end
    total = 0; for k, v in pairs(t) do t[k] = v * 2 end
    for _, v in pairs(t) do total = total + v end
    same(total, 110)
end

print("tables ok", count, sum)
