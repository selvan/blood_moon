-- Arrays start at 0 here. An empty array gives -1.
local function last_index(list)
    local n = #list
    if n == 0 and list[0] == nil then return -1 end
    return n
end

local V = {}
local top

-- V.sum(self: V): int
function V.sum(self)
    return self.x + self.y
end

-- V.me(self: V): V
function V.me(self)
    return self
end

-- add(a: V, b: V): V
local function add(a, b)
    return { x = a.x + b.x, y = a.y + b.y }
end

-- alias(): V
local function alias()
    local a = { x = 1, y = 2 }
    local b = a
    return b
end

-- pick(c: bool): V
local function pick(c)
    local a = { x = 3, y = 4 }
    local b = { x = 5, y = 6 }
    local l = { [0] = a, b }
    if c then
        return l[0]
    end
    return l[1]
end

-- coal(): V
local function coal()
    local a = { x = 7, y = 8 }
    local n
    local value = n
    if value == nil then value = a end
    return value
end

-- via(): V
local function via()
    local a = { x = 9, y = 10 }
    return V.me(a)
end

-- also(): V
local function also()
    local a = { x = 11, y = 12 }
    ;(function(v) return end)(a)
    return a
end

-- arm(n: int): V
local function arm(n)
    local a = { x = 13, y = 14 }
    local b = { x = 0, y = 0 }
    local value
    if n == 1 then
        value = a
    else
        value = b
    end
    return value
end

-- part(): Array<int>
local function part()
    local o = { list = { [0] = 1, 2, 3 }, n = 1 }
    return o.list
end

-- early(n: int): int, returns ok, value; fails with E
local function early(n)
    local t = { [0] = n, n }
    if n > 2 then
        return false, "big"
    end
    local ok, value = early(n + 1)
    if not ok then return false, value end
    local u = { v = value }
    return true, t[0] + u.v
end

-- loop(): int
local function loop()
    local sum = 0
    for i = 1, 50000 do
        local a = { x = i, y = 1 }
        local l = { [0] = i, a.x, 3 }
        if i % 3 == 0 then
            goto continue
        end
        local subject = i % 5
        if subject == 1 then
            local s = { [0] = i }
            sum = sum + s[0]
        elseif subject == 2 then
            local q = { k = 1 }
            sum = sum + q.k
            goto continue
        end
        sum = sum + (add(a, a).x + l[1] + V.sum(a))
        ::continue::
    end
    return sum
end

-- spread(): int
local function spread()
    local a = { x = 1, y = 2 }
    local b = { y = a.y, x = 5 }
    local w = { V = a, z = 3 }
    return b.x + b.y + w.V.x + w.V.y + w.z + V.sum(w.V)
end

-- again(): int
local function again()
    if 1 > 0 then
        local p = { x = 1 }
        if p.x > 5 then
            return 0
        end
    end
    local p = add({ x = 2, y = 0 }, { x = 3, y = 0 })
    return p.x
end

-- show(v: V): string
local function show(v)
    local junk = { [0] = 1, 2, 3 }
    return tostring(v.x) .. "," .. tostring(v.y) .. tostring(last_index(junk) + 1)
end

-- readTop(): int
local function readTop()
    return top.x
end

-- main()
local function main()
    print(show(alias()), show(pick(true)), show(pick(false)), show(coal()), show(via()), show(also()), show(arm(1)))
    local value_2 = part()[2]
    local value_3 = loop()
    local value_4 = spread()
    local value_5 = again()
    local ok, value = early(1)
    if not ok then
        print(value)
        value = nil
    end
    print(value_2, value_3, value_4, value_5, value)
    print(readTop())
end

top = { x = 1 }
main()
