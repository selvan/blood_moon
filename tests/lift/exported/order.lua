local n, trail

-- bump(): int
local function bump()
    n = n + 10
    return n
end

-- mark(s: string, v: int): int
local function mark(s, v)
    trail = trail .. s
    return v
end

-- three(a: int, b: int, c: int): string
local function three(a, b, c)
    return tostring(a) .. " " .. tostring(b) .. " " .. tostring(c)
end

-- risky(v: int): int, returns ok, value; fails with E
local function risky(v)
    n = n + 1
    if v < 0 then
        return false, "neg"
    end
    return true, v
end

-- inner()
local function inner()
    local m = 1
    local up = function()
        m = m + 10
        return m
    end
    local value = m
    local value_5 = value + up()
    local value_6 = up() + m
    local value_2 = m
    local value_7 = value_2 - up()
    local value_3 = m
    local value_8 = value_3 < up()
    local value_4 = m
    print(value_5, value_6, value_7, value_8, value_4 == up())
    local value_9 = m
    m = value_9 + up()
    print(m)
    print(three(m, up(), m))
    local list = { [0] = 0, 0, 0 }
    local i = 0
    local step = function()
        i = i + 1
        return i
    end
    local value_10 = i
    list[value_10] = step()
    local key = i
    list[key] = list[key] + step()
    print(list[0], list[1], list[2], i)
    local t = { v = 1 }
    local twice = function()
        t.v = t.v * 2
        return t.v
    end
    t.v = t.v + twice()
    print(t.v)
end

-- outer()
local function outer()
    local value = n
    print(value + bump(), bump() + n, three(n, bump(), n))
    local l = { [0] = 1, 2, 3 }
    l[mark("k", 1)] = mark("v", 5)
    local key = mark("K", 1)
    l[key] = l[key] + mark("V", 5)
    print(trail, l[1], ({ [0] = mark("a", 1), mark("b", 2) })[mark("c", 1)], trail)
    local value_3 = n
    local ok, value_2 = risky(5)
    if not ok then
        return
    end
    print(value_3 + value_2, n)
    local value_5 = mark("1", 1)
    local value_6 = mark("2", 2)
    local value_4 = n
    local o = { a = value_5, b = value_6, c = value_4 + bump() }
    print(trail, o.c)
end

n = 1
trail = ""
outer()
inner()
