-- Lua functions that Blood calls.
local calls = require("blood/calls")
local Tree = calls.Tree

local function fails(want, f, ...)
    local ok, err = pcall(f, ...)
    assert(not ok, "worked, but wanted: " .. want)
    assert(tostring(err):find(want, 1, true), tostring(err) .. " / wanted: " .. want)
    return err
end
local function tree(name, ...)
    local t = Tree.new(name)
    for _, n in ipairs { ... } do t:add(n) end
    return t
end

-- --- Direct ---
local seen, outside = 0, 10
assert(calls.sum(4, function(i) seen = seen + 1; return i * outside end) == 100 and seen == 4)
assert(calls.sum(3, math.abs) == 6, "one that isn't written in Lua")
assert(calls.describe({ x = 1, y = 2 }, function(p, s, b, f, more) return ("%d %d %s %s %s %s"):format(p.x, p.y, s, b, f, more) end) == "1 2 text true 1.5 nil")
assert(select("#", calls.nothing(function() return 1, 2 end)) == 0)
assert(select("#", calls.nothing_or(function() end)) == 0)
assert(calls.some(function(s) return s and #s end) == 103)
assert(calls.order(function(a, b) return a < b and "Before" or "After" end) == "Before")
assert(calls.point(function(s) return { x = #s, y = 7 } end) == 17)
assert(calls.view_of("abc", string.upper) == "ABC" and calls.small(function(n) return n + 55 end) == 255)
assert(calls.first(5, function(i) return i == 3 end) == 3)
assert(select(2, calls.first(5, function(i) return false end)).n == 5 and select(2, calls.first(0, print)).kind == "None")
assert(calls.all(5, function(i) return i < 5 end) and not calls.all(5, function(i) return i < 4 end))
assert(calls.all_inline(5, function(i) return i < 5 end) and not calls.all_inline(5, function(i) return i < 4 end))
assert(calls.half(10, function(i) return i + 1 end) == 6)
fails("calls.half requires n < 100", calls.half, 100, print)
assert(calls.sum(3, function(i) return calls.sum(i, function(k) return k end) end) == 10, "one inside the other")

-- Wrong functions and wrong results
fails("bad argument #2 to 'blood/calls.sum' (function expected, got no value)", calls.sum, 1)
fails("(function expected, got table)", calls.sum, 1, setmetatable({}, { __call = print }))
fails("bad result of function 'f' in 'blood/calls.sum' (number expected, got nil)", calls.sum, 1, function() end)
fails("in 'blood/calls.small' (256 doesn't fit u8)", calls.small, function() return 256 end)
fails("'Left' is no calls.Order (Before, Same, After)", calls.order, function() return "Left" end)
fails("field 'y': number expected, got nil", calls.point, function() return { x = 1 } end)
fails("boolean expected, got nil", calls.all, 1, function() end)

-- Errors: the same value, the same position, and no further call
local mine = {}
for _, f in ipairs { calls.sum, calls.first, calls.all, calls.all_inline } do
    local n = 0
    local ok, err = pcall(f, 5, function() n = n + 1; error(mine) end)
    assert(not ok and err == mine and n == 1)
end
local point = { x = 0, y = 0 }
seen = 0
assert(fails("calls.lua:" .. 54, calls.count_calls, 5, point, function(i) seen = seen + 1; error("stop") end) == "calls.lua:" .. 54 .. ": stop")
assert(seen == 1)
assert(fails("plain", calls.nothing, function() error("plain", 0) end) == "plain")
assert(select(2, pcall(calls.nothing, function() error(nil) end)) == select(2, pcall(function() error(nil) end)))

-- As in table.sort
fails("attempt to yield across a C-call boundary", coroutine.wrap(function() calls.nothing(coroutine.yield) end))
fails("attempt to wait for 'calls.Tree.new' across a C-call boundary", calls.nothing, function() tree("no") end)
local running
assert(calls.sum(1, function() running = coroutine.running(); return 1 end) == 1 and running == coroutine.running())
local function deep(n) return n == 0 and 0 or calls.sum(1, function() return 1 + deep(n - 1) end) end
assert(deep(100) == 100)
fails("stack overflow", deep, 100000)
assert(deep(100) == 100)

-- --- Host calls ---
local t = tree("t", 1, 2, 3)
local list = {}
t:for_each(function(v) list[#list + 1] = v * outside end)
assert(table.concat(list, " ") == "10 20 30")
assert(t:find(function(v) return v > 1 end) == 2 and select(2, t:find(function() return false end)).kind == "None")
t:change(function(v) return v * 2 end)
assert(t:find(function(v) return v == 6 end) == 6)
local other = tree("other", 10, 20, 30)
assert(t:with(other, function(a, b) return a * b end) == 20 + 80 + 180)
fails("bad argument 'b' to 'blood/calls/Tree.with' (the same as 'a')", t.with, t, t, print)
assert(calls.made(3, function(i) return i end):len() == 3)
assert(calls.made(2, function(i) return calls.sum(2, function(k) return k + i end) end):find(function(v) return v == 5 end) == 5)

-- With handles of its own
assert(t:look(function(copy, p) copy:add(1); return copy:name() .. copy:len() .. p.y end) == "t43" and t:len() == 3)
local kept
t:give(function(all) kept = all end)
kept:add(1)
assert(kept:len() == 4 and t:len() == 3)
t:for_each(function(v) other:add(v); tree("new", v):for_each(function(w) assert(v == w) end) end)
assert(other:len() == 6 and t:len() == 3)

-- The struct itself is in use, and is back afterwards.
fails("calls.Tree was given to a function that keeps it, or is in use", t.for_each, t, function() t:len() end)
assert(t:len() == 3)
assert(select(2, pcall(t.for_each, t, function() error(mine) end)) == mine and t:len() == 3)
local new = t:into(function(name) return name .. "2" end)
assert(new:name() == "t2" and new:len() == 3)
fails("was given", t.len, t)
t = new

-- Errors
for _, f in ipairs { t.for_each, t.find, t.change, t.change_or } do
    local n = 0
    local ok, err = pcall(f, t, function() n = n + 1; error(mine) end)
    assert(not ok and err == mine and n == 1 and t:len() == 3)
end
-- Blood can stop `change_or` at the error, and not `change`: that one goes on with 0.
local left = tree("left", 7, 8)
pcall(left.change_or, left, function(v) if v == 8 then error("no") end; return v + 1 end)
assert(left:find(function(v) return v ~= 8 end) == nil)
pcall(left.change, left, function(v) error("no") end)
assert(left:find(function(v) return v ~= 0 end) == nil)
t:change(function() return 6 end)
assert(select(2, pcall(t.for_each, t, function() error("text") end)) == "calls.lua:" .. 114 .. ": text")
assert(select(2, pcall(t.for_each, t, function() error("plain", 0) end)) == "plain")
fails("bad result of function 'f' in 'blood/calls/Tree.find' (boolean expected, got number)", t.find, t, function() return 1 end)
fails("bad argument 'f' to 'blood/calls/Tree.for_each' (function expected, got no value)", t.for_each, t)
assert(t:len() == 3 and t:find(function(v) return v ~= 6 end) == nil)
local ok, err = pcall(function() t:find(5) end)
assert(err:find("^calls.lua:%d+: bad argument 'f' to 'blood/calls/Tree.find' %(function expected, got number%)$"), err)
ok, err = pcall(t.for_each, t, function(v) other:for_each(function() error(mine) end) end)
assert(not ok and err == mine and t:len() == 3 and other:len() == 6)
t:for_each(function() assert(select(2, pcall(other.for_each, other, function() error(mine) end)) == mine) end)

-- Yields, coroutines and tasks
fails("attempt to yield across a C-call boundary", t.for_each, t, function() coroutine.yield() end)
fails("attempt to yield across a C-call boundary", t.for_each, t, coroutine.yield)
task.scope(function(scope) scope:spawn(function() fails("attempt to yield across a C-call boundary", t.for_each, t, task.yield) end) end)
assert(t:len() == 3)
t:for_each(function(v)
    local gen = coroutine.wrap(function() for i = 1, 3 do other:len(); coroutine.yield(i * v) end end)
    assert(gen() == v and gen() == 2 * v)
end)
local co = coroutine.wrap(function() t:for_each(function() other:len() end); coroutine.yield("one"); t:for_each(print and function() end); return "two" end)
assert(co() == "one" and co() == "two")
local sum = 0
task.scope(function(scope)
    for i = 1, 200 do
        scope:spawn(function()
            if i % 3 == 0 then task.yield() end
            local mine = tree("task", 1, 2, i)
            mine:for_each(function(v) sum = sum + v; other:len(); if v % 5 == 0 then collectgarbage() end end)
            assert(mine:len() == 3)
        end)
    end
end)
assert(sum == 200 * 3 + 20100)
t:for_each(function()
    task.scope(function(scope) for i = 1, 3 do scope:spawn(function() task.yield(); sum = other:len() + sum end) end end)
end)
assert(sum == 20700 + 3 * 3 * 6)
-- A function that waits for a task that has yet to call Blood, and one that waits for itself.
task.scope(function(scope)
    local late = scope:spawn(function() local mine = tree("late", 5); local n; mine:for_each(function(v) n = v + other:len() end); return n end)
    local got
    t:for_each(function() got = late:await() end)
    assert(got == 11)
end)
task.scope(function(scope)
    local me
    me = scope:spawn(function() return pcall(t.for_each, t, function() me:await() end) end)
    local ok, err = me:await()
    assert(not ok and t:len() == 3, err)
end)
fails("attempt to wait for 'calls.Tree.for_each' across a C-call boundary", table.sort, { 2, 1 }, function() t:for_each(print) end)

-- One inside the other, up to a limit
local function nest(n)
    if n == 0 then return 0 end
    local out
    tree("n", n):for_each(function() out = 1 + nest(n - 1) end)
    return out
end
assert(nest(8) == 8)
fails("stack overflow (too many Blood functions that call Lua inside each other)", nest, 10000)
assert(nest(8) == 8)

-- Garbage
for i = 1, 3 do
    tree("g", 1, 2, 3):for_each(function() local x = {}; for k = 1, 1000 do x[k] = { k } end; collectgarbage() end)
end
local freed = tree("freed", 1, 2)
freed:for_each(function() if freed then mem.free(freed); freed = nil end; for i = 1, 100 do assert(tree("x", i):len() == 1) end end)
for i = 1, 100 do assert(tree("x", i):len() == 1) end
-- With @inline: the same, and an error stops these, too
assert(calls.until_inline(function(i) return i == 3 end) == 3 and calls.until_inline_or(true, function(i) return i == 4 end) == 4)
assert(select(2, calls.until_inline_or(false, print)).kind == "None" and select("#", calls.nothing_inline(function() end)) == 0)
for _, f in ipairs { calls.until_inline, function(g) return calls.until_inline_or(true, g) end, calls.nothing_inline, function(g) return t:until_inline(g) end } do
    local n = 0
    local ok, err = pcall(f, function() n = n + 1; error(mine) end)
    assert(not ok and err == mine and n == 1)
end
left = tree("left", 7, 8, 9)
assert(left:until_inline(function(n) return n == 5 end) == 5)
assert(select(2, pcall(left.change_inline, left, function(v) if v == 8 then error(mine) end; return v + 1 end)) == mine)
assert(left:look(function(copy) return tostring(copy:find(function(v) return v == 9 end) and copy:find(function(v) return v == 8 end)) end) == "8", "8, 8, 9: nothing after the error has changed")
assert(left:find(function(v) return v == 0 end) == nil)

collectgarbage()
assert(calls.made(1, print and function() return 1 end):len() == 1)
assert(not pcall(require, "moonbind") and _G["moonbind.next"] == nil, "scripts can't have what moonbind uses itself")
print("ok")
