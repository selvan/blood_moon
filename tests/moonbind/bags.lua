-- Handles in all ways that a function can take or return them, right and wrong.
local bags = require("blood/bags")
local Bag, Rule = bags.Bag, bags.Rule

local function fails(want, f, ...)
    local ok, err = pcall(f, ...)
    assert(not ok, "worked, but wanted: " .. want)
    assert(tostring(err):find(want, 1, true), tostring(err) .. " / wanted: " .. want)
end
local function bag(name, ...)
    local b = Bag.new(name)
    for _, n in ipairs { ... } do b:add(n) end
    return b
end

local a = bag("a", 1, 2, 3)
assert(a:len() == 3 and a:sum() == 6 and a:title() == "a" and a:title_if(true) == "a" and a:title_if(false) == nil)
assert(tostring(a):find("^bags.Bag: ") and a.name == nil and getmetatable(a) == false)

-- What a view shows is a copy.
local copy = a:itself()
copy:add(4)
assert(copy:len() == 4 and a:len() == 3 and copy ~= a and a:itself_if(false) == nil and a:itself_if(true):len() == 3)

-- Together with tables
local s = a:size()
assert(s.items == 3 and s.sum == 6)
copy:fill_in(s)
assert(s.items == 4 and s.sum == 10)

-- Several of one type, also twice the same
local b = bag("b", 10)
assert(a:same(a) and a:same(bag("c", 6)) and not a:same(b))
a:pour(b)
assert(a:len() == 4 and b:len() == 1)
a:swap(b)
assert(a:len() == 1 and b:len() == 4 and a:title() == "a")
assert(a:pour_all(b, b) == 9)
fails("bad argument 'b' to 'blood/bags/Bag.pour' (the same as 'a')", a.pour, a, a)
fails("the same as 'a'", a.swap, a, a)
fails("the same as 'a'", a.pour_all, a, b, a)
fails("the same as 'a'", a.both, a, a)
assert(a:len() == 9 and b:len() == 4, "nothing is lost by an error")

-- Given away
local both = a:both(b)
assert(both:len() == 13 and both:title() == "a")
for _, gone in ipairs { a, b } do
    fails("bags.Bag was given to a function that keeps it", gone.len, gone)
    fails("bags.Bag was given to a function that keeps it", both.pour, both, gone)
end
fails("number expected, got string", both.at_most, both, "x")
local x, y = bag("x", 1), bag("y", 2)
fails("bad argument 'b' to 'blood/bags/Bag.both' (bags.Bag expected, got number)", x.both, x, 5)
assert(x:len() == 1, "still there after an error in another argument")
assert(x:eat(y) == 2)
local empty = bag("empty")
local r, err = x:eat(empty)
assert(r == nil and err.kind == "Empty" and x:len() == 2, "what the call only changes is back after a failure")
fails("was given", empty.len, empty)
assert(x["end"](x) == 2)
fails("was given", x["end"], x)

-- Failures
assert(select(2, bag("e"):first()).kind == "Empty" and bag("e", 7):first() == 7)
local big = bag("big", 1, 2, 3, 4)
r, err = big:half(3)
assert(r == nil and err.kind == "Large" and err.most == 3 and err.name == "big")
assert(big:half(4):len() == 2 and big:len() == 2)
assert(big:at_most(2) and not big:at_most(1))
fails("bags.Bag.at_most requires n < 100", big.at_most, big, 100)
fails("bad argument 'n' to 'blood/bags/Bag.at_most' (-1 doesn't fit u64)", big.at_most, big, -1)
fails("bad argument 'b' to 'blood/bags/Bag.len' (bags.Bag expected, got no value)", Bag.len)

-- Other types
local below, all = Rule.below(2), Rule.all()
assert(below:holds(1) and not below:holds(2) and all:holds(99))
assert(below:count(big) == 1 and all:count(big) == 2)
below:keep(big)
assert(big:len() == 1)
fails("bags.Bag expected, got bags.Rule", below.count, below, all)
fails("bags.Rule expected, got bags.Bag", Rule.count, big, big)
local named = Rule.named(big, "inside")
assert(named:holds(0) and not named:holds(1))
fails("was given", big.len, big)
local k = bags.key(5)
both:add_key(k)
assert(k:value() == 5 and both:len() == 14 and k.n == nil)
local st = bags.State.new(3)
assert(st:get(199) == 3)
fails("requires i < 200", st.get, st, 200)

-- Freed by hand, and a new one in its place
local old = bag("old", 1)
mem.free(old)
fails("expected", Bag.len, old)
for i = 1, 100 do assert(bag("n", i):sum() == i) end
fails("expected", Bag.len, old)

-- Many tasks and coroutines, with collections in between
local sum = 0
task.scope(function(scope)
    for i = 1, 50 do
        scope:spawn(function()
            local mine = bag("t" .. i)
            for n = 1, 20 do
                mine:add(n)
                if n % 10 == 0 then collectgarbage() end
                task.yield()
            end
            assert(mine:len() == 20 and mine:sum() == 210 and mine:title() == "t" .. i)
            sum = sum + i
        end)
    end
end)
assert(sum == 1275)
local co = coroutine.wrap(function(b) while true do b:add(1); b = coroutine.yield(b:len()) end end)
local c = bag("co")
assert(co(c) == 1 and co(c) == 2)

-- Host calls don't work in there, direct ones do.
fails("attempt to wait for 'bags.Bag.new'", mem.scope, function() return bag("no") end)
print("ok")
