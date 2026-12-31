local odd, total, STEP, TABLE, later_const

-- grow(): int
local function grow()
    total = total + STEP
    return total
end

-- even(n: int): bool
local function even(n)
    if n == 0 then
        return true
    end
    return odd(n - 1)
end

-- odd(n: int): bool
function odd(n)
    if n == 0 then
        return false
    end
    return even(n - 1)
end

-- counter(): any
local function counter()
    local c = 0
    return {
        up = function()
            c = c + 1
            return c
        end,
        down = function()
            c = c - 1
            return c
        end,
    }
end

-- later(): any
local function later()
    local hidden = { v = 42 }
    local f = function() return hidden.v end
    return f
end

-- reads(): int
local function reads()
    return TABLE.a + TABLE.b + later_const
end

-- top()
local function top()
    print(STEP)
end

total = 0
STEP = 2
TABLE = { a = 1, b = 2 }
later_const = 100
print(grow(), grow(), total, even(10), odd(10), reads())
local a = counter()
local b = counter()
print(a.up(), a.up(), b.up(), a.down(), (later()()))
total = 50
print(grow(), total)
if total > 1 then
    local total_2 = 1
    print(total_2, grow())
end
