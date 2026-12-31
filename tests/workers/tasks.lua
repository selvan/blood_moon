-- How compute tasks run, wait and stop. Raises an error if anything is wrong.
local compute = { kind = "compute" }
local function loop() while true do end end
local function count(n) local s = 0 for i = 1, n do s = s + i % 7 end return s end
local function quick(seconds, f, ...)
    local start = os.time()
    local got = table.pack(f(...))
    assert(os.time() - start <= seconds, "took too long")
    return table.unpack(got, 1, got.n)
end

-- Several at once, in any order
local want = count(1e6)
local sum = task.scope(function(s)
    local jobs = {}
    for i = 1, 4 do jobs[i] = s:spawn(compute, count, 1e6) end
    local sum = 0
    for i = 4, 1, -1 do sum = sum + jobs[i]:await() end
    assert(jobs[2]:await() == want, "awaited twice")
    return sum
end)
assert(sum == 4 * want)

-- Tasks that take turns go on while a compute task runs.
local turns = 0
task.scope(function(s)
    local slow = s:spawn(compute, count, 1e7)
    local done = false
    s:spawn(function() while not done do turns = turns + 1 task.yield() end end)
    s:spawn(function() slow:await() done = true end)
end)
assert(turns > 10, "the others waited")

-- The end of a scope waits for its tasks, also if nobody asks for the result.
local handle
task.scope(function(s) handle = s:spawn(compute, count, 1e6) end)
assert(handle:await() == want)

-- An endless task ends with `cancel`, with an error, or if the scope's coroutine is closed.
local endless = {
    loop,
    function() for _ = 1, math.huge do end end,
    function() for i = 1.0, math.huge do local _ = i end end,
    function() repeat until false end,
    function() ::again:: goto again end,
    function() for _ in function() return 1 end do end end,
    function() local function f() return f() end f() end,
    function() while true do pcall(loop) end end,
    function() while true do pcall(error, "x") end end,
    function() table.sort({ 1, 2, 3 }, loop) end,
    function() coroutine.wrap(loop)() end,
    function() while true do string.rep("x", 1000) end end,
    function() local t <const> = {} while true do t[#t % 100 + 1] = {} end end,
}
quick(5, function()
    for i, f in ipairs(endless) do
        task.scope(function(s)
            local h = s:spawn(compute, f)
            for _ = 1, 1000 do task.scope(function() end) end
            assert(h:cancel() == true)
            assert(select("#", h:await()) == 0)
        end)
        local ok, err = pcall(task.scope, function(s) s:spawn(compute, f) error("stop " .. i, 0) end)
        assert(not ok and err == "stop " .. i)
    end
    for _ = 1, 10 do
        local co = coroutine.create(function() task.scope(function(s) s:spawn(compute, loop) coroutine.yield() end) end)
        assert(coroutine.resume(co))
        assert(coroutine.close(co))
    end
end)
-- All workers are free again.
assert(quick(3, task.scope, function(s) return s:spawn(compute, count, 1e6):await() end) == want)

-- `cancel_all`, and `cancel` after the end
task.scope(function(s)
    for _ = 1, 4 do s:spawn(compute, loop) end
    s:cancel_all()
end)
task.scope(function(s)
    local h = s:spawn(compute, count, 10)
    local n = h:await()
    h:cancel()
    assert(h:await() == n)
end)

-- An error comes at `await`. The other tasks of the scope still end.
local ok, err = pcall(task.scope, function(s)
    s:spawn(compute, loop)
    s:spawn(compute, function(n) error("bad " .. n) end, 1):await()
end)
assert(not ok and err:find("tasks.lua:%d+: bad 1$"), err)

-- Deep calls end with an error, as in the program.
ok, err = pcall(task.scope, function(s)
    return s:spawn(compute, function() local function f() return 1 + f() end return f() end):await()
end)
assert(not ok and err:find("stack overflow"), err)
local deep = function(n)
    local function f(n) return n == 0 and 0 or 1 + select(2, pcall(f, n - 1)) end
    return f(n)
end
assert(task.scope(function(s) return s:spawn(compute, deep, 150):await() end) == deep(150))
local nest = function() local t = {} t[1] = t local function f() return (string.gsub("a", "a", f)) end return pcall(f) end
ok, err = task.scope(function(s) return s:spawn(compute, nest):await() end)
assert(not ok and err:find("stack overflow"), err)

-- A limit for each scope
ok, err = pcall(task.scope, function(s) for _ = 1, 5 do s:spawn(compute, count, 1) end end)
assert(not ok and err:find("worker limit exceeded"), err)

-- Scopes in scopes, and more tasks than workers
local total = 0
task.scope(function(s)
    for i = 1, 20 do
        s:spawn(function()
            task.scope(function(inner)
                local a, b = inner:spawn(compute, count, 1000 * i), inner:spawn(compute, function(t) return #t end, { i, i })
                assert(a:await() == count(1000 * i))
                total = total + b:await()
            end)
        end)
    end
end)
assert(total == 40)

-- Many short ones, with garbage collection meanwhile
for i = 1, 500 do
    local a, b = task.scope(function(s)
        local x, y = s:spawn(compute, function(t) return t end, { i }), s:spawn(compute, function(n) return { n, { n } } end, i)
        local _ = { {}, {}, {} }
        if i % 100 == 0 then collectgarbage() end
        return x:await(), y:await()
    end)
    assert(a[1] == i and b[1] == i and b[2][1] == i)
end
print("tasks: OK")
