-- Arrays start at 0 here. An empty array gives -1.
local function last_index(list)
    local n = #list
    if n == 0 and list[0] == nil then return -1 end
    return n
end

local Acc = {}

-- g(x: int): int, returns ok, value; fails with E
local function g(x)
    if x < 0 then
        return false, "bad " .. tostring(x)
    end
    return true, x + 1
end

-- sub(a: int, b: int): int, returns ok, value; fails with E
local function sub(a, b)
    if a > 100 then
        return false, "big"
    end
    return true, a - b
end

-- check(x: int): int, returns ok, value; fails with Err
local function check(x)
    if x < 10 then
        return false, { kind = "Low", by = 10 - x }
    end
    if x > 99 then
        return false, { kind = "Named", name = "max", code = x }
    end
    return true, x
end

-- nothing(ok: bool), returns ok, value; fails with E
local function nothing(ok)
    if not ok then
        return false, "no"
    end
    return true
end

-- Acc.take(self: Acc, n: int): int, returns ok, value; fails with E
function Acc.take(self, n)
    if n > self.v then
        return false, "poor"
    end
    self.v = self.v - n
    return true, self.v
end

-- args()
local function args()
    local ok, value = sub(10, 1)
    if not ok then
        return
    end
    local ok, value_2 = sub(10, 4)
    if not ok then
        return
    end
    local ok, value_3 = sub(10, 4)
    if not ok then
        return
    end
    print(value, value_2, value_3)
end

-- values()
local function values()
    local a = { v = 5 }
    local ok, p = Acc.take(a, 2)
    if not ok then
        print("no")
        p = nil
    end
    local ok, q = Acc.take(a, 9)
    if not ok then
        print("caught", q)
        q = nil
    end
    print(p, q, a.v)
    local ok, r = (function()
        local ok, value = g(1)
        if not ok then return false, value end
        local ok, value_2 = g(value)
        if not ok then return false, value_2 end
        return true, value_2
    end)()
    if not ok then
        return
    end
    local ok, s = (function()
        local ok, value = g(-1)
        if not ok then return false, value end
        local ok, value_2 = g(value)
        if not ok then return false, value_2 end
        return true, value_2
    end)()
    if not ok then
        print("inner", s)
        s = nil
    end
    local ok, t = (function()
        local ok, value = g(-5)
        if not ok then return false, value end
        local ok, value_2 = g(value + 1)
        if not ok then return false, value_2 end
        local ok, value_3 = g(value_2 + 1)
        if not ok then return false, value_3 end
        return true, value_3
    end)()
    if not ok then
        print("deep", t)
        t = nil
    end
    print(r, s, t)
    local keep = {}
    local list = { [0] = -1, -2 }
    for i = 0, last_index(list) do
        local n = list[i]
        local ok, u = g(n)
        if not ok then
            local e = u
            keep[-n] = function() return e end
            u = nil
        end
    end
    print(keep[1](), (keep[2]()))
end

-- kinds(x: int): string
local function kinds(x)
    local ok, v = check(x)
    if not ok then
        local value
        if v.kind == "Low" and v.by > 5 then
            local by = v.by
            value = "far below"
        elseif v.kind == "Low" then
            local by = v.by
            value = "below by " .. tostring(by)
        elseif v.kind == "Named" then
            local n = v.name
            local c = v.code
            value = n .. " " .. tostring(c)
        end
        return value
    end
    return "ok " .. tostring(v)
end

-- pass(x: int): int, returns ok, value; fails with E
local function pass(x)
    local t = 1
    local ok, value = g(x)
    if not ok then return false, value end
    t = t + value
    local list = { [0] = 1, 2 }
    for i = 0, last_index(list) do
        local n = list[i]
        local tmp = { a = n, b = t }
        local ok, value_2 = g(tmp.a + tmp.b)
        if not ok then return false, value_2 end
        local ok, value_3 = g(0)
        if not ok then return false, value_3 end
        t = value_2 + value_3
    end
    local ok, value_2 = nothing(x < 5)
    if not ok then return false, value_2 end
    local ok, value_3 = g(5)
    if not ok then return false, value_3 end
    local ok, value_4 = g(value_3)
    if not ok then return false, value_4 end
    return true, t + value_4
end

-- nested()
local function nested()
    local ok, v = g(-1)
    if not ok then
        local ok, w = g(-2)
        if not ok then
            print(v, w)
            w = nil
        end
        print(w)
        v = nil
    end
    local ok, value = nothing(false)
    if not ok then
        print("void", value)
    end
    local ok, value_2 = nothing(true)
    if not ok then
        print("wrong")
    end
end

args()
values()
print(kinds(1), kinds(8), kinds(50), kinds(100))
local list = { [0] = 1, 9, -3 }
for i = 0, last_index(list) do
    local n = list[i]
    local ok, v = pass(n)
    if not ok then
        print("pass", v)
        v = nil
    end
    print(v)
end
nested()
