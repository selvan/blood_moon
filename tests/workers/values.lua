-- What goes to a compute task and comes back. Raises an error if anything is wrong.
local function go(f, ...)
    local args = table.pack(...)
    return pcall(task.scope, function(s)
        return s:spawn({ kind = "compute" }, f, table.unpack(args, 1, args.n)):await()
    end)
end

local function gives(want, f, ...)
    local got = table.pack(go(f, ...))
    assert(got[1], got[2])
    assert(got.n == want.n + 1, "number of results")
    for i = 1, want.n do
        assert(rawequal(got[i + 1], want[i]) or got[i + 1] == want[i], tostring(got[i + 1]) .. " instead of " .. tostring(want[i]))
        assert(math.type(got[i + 1]) == math.type(want[i]))
    end
end

local function fails(text, f, ...)
    local ok, err = go(f, ...)
    assert(not ok and tostring(err):find(text, 1, true), tostring(err) .. " instead of " .. text)
end

-- Captured variables and functions
local k = 5
local function twice(n) return n * 2 end
local function fib(n) if n < 2 then return n end return fib(n - 1) + fib(n - 2) end
local floor = math.floor
gives(table.pack(6), function(n) return n + k end, 1)
gives(table.pack(3), function(n) return twice(n) + floor(1.5) end, 1)
gives(table.pack(610), fib, 15)
local count = 0
local function add() count = count + 1 end
gives(table.pack(2), function() add() add() return count end)
assert(count == 0, "a task changed a variable outside")
local ok, step = go(function(n) return function() n = n + 1 return n end end, 4)
assert(ok and step() == 5 and step() == 6)

-- Plain values
gives(table.pack()  , function() end)
gives(table.pack(nil, 2, nil), function(...) return ... end, nil, 2, nil)
gives(table.pack(1 / 0, -1 / 0, math.mininteger, 1.0, 1, true, false), function(...) return ... end, 1 / 0, -1 / 0, math.mininteger, 1.0, 1, true, false)
gives(table.pack("\xff\0\u{e9}", 4), function(s) return s, #s end, "\xff\0\u{e9}")
local _, nan = go(function() return 0 / 0 end)
assert(nan ~= nan)

-- Tables
local _, t = go(function(t) t.x = t.x + 1 t[#t + 1] = "z" return t end, { 10, 20, x = 1, sub = { a = { 1 } } })
assert(#t == 3 and t[3] == "z" and t.x == 2 and t.sub.a[1] == 1)
local ring = {}
ring.me, ring[ring] = ring, 1
local _, r, same = go(function(t) return t, t.me == t and t[t] == 1 end, ring)
assert(same and r ~= ring and r.me == r and r[r] == 1)
local one = {}
local _, pair = go(function(a, b) return a[1] == b, a end, { one }, one)
assert(pair, "a table that was passed twice became two")

-- Globals are those of each VM.
gives(table.pack(true, 3), function(g) x = 3 return g == _G, _G.x end, _G)
assert(rawget(_G, "x") == nil)

-- What can't be copied
fails("a table with a metatable can't be copied to a compute task (argument 2)", twice, 1, setmetatable({}, {}))
fails("a coroutine can't be copied to a compute task (argument 1)", twice, coroutine.create(print))
fails("a userdata value can't be copied to a compute task (argument 1)", twice, { { { io.stdout } } })
local thread = coroutine.create(print)
fails("a coroutine can't be copied to a compute task (variable 'thread')", function() return thread end)
fails("a coroutine can't be copied from a compute task (result 2)", function() return 1, coroutine.create(function() end) end)
fails("a function that isn't written in Lua can't be copied from", function() return coroutine.wrap(function() end) end)
local open = io.open
fails("a built-in function can't be copied to a VM that doesn't have it (variable 'open')", function() return open("x") end)

-- Errors
fails("values.lua:74: bad", function() error("bad") end)
fails("attempt to index a nil value (local 'x')", function() local x return x.y end)
local _, err = go(function() error({ code = 7 }) end)
assert(err.code == 7)

-- Random numbers differ between tasks.
local pick = function() return math.random(0) end
assert(select(2, go(pick)) ~= select(2, go(pick)))

-- What `mem.scope` frees isn't what a task gave.
local kept
mem.scope(function() kept = select(2, go(function() return { { 1 } } end)) end)
mem.scope(function() for _ = 1, 100 do local _ = { {} } end end)
assert(kept[1][1] == 1)

-- Random tables, there and back
local function random_key()
    local k = math.random(4)
    if k == 1 then return math.random(-5, 20) elseif k == 2 then return math.random() elseif k == 3 then return math.random(2) == 1 end
    return string.char(math.random(0, 255), math.random(0, 255))
end
local function random_table(depth, all)
    local t = {}
    all[#all + 1] = t
    for _ = 1, math.random(0, 6) do
        local kind, v = math.random(4), nil
        if kind == 1 and depth > 0 then v = random_table(depth - 1, all)
        elseif kind == 2 then v = all[math.random(#all)]
        else v = random_key() end
        t[random_key()] = v
    end
    for i = 1, math.random(0, 6) do t[i] = random_key() end
    return t
end
local function equal(a, b, seen)
    if type(a) ~= "table" then return math.type(a) == math.type(b) and a == b end
    if type(b) ~= "table" then return false end
    if seen[a] then return seen[a] == b end
    seen[a] = b
    for k, v in pairs(a) do if not equal(v, b[k], seen) then return false end end
    for k in pairs(b) do if a[k] == nil then return false end end
    return #a == #b
end
for i = 1, 300 do
    local t = random_table(4, {})
    local ok, back, size = go(function(t) return t, #t end, t)
    assert(ok, back)
    assert(size == #t and equal(t, back, {}), "table " .. i .. " changed")
end
print("values: OK")
