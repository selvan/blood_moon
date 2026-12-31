-- count(b: Box): Box
local function count(b)
    b.n = b.n + 1
    return b
end

-- yes(b: Box): bool
local function yes(b)
    b.n = b.n + 1
    return true
end

-- coal(a: any): any
local function coal(a)
    local value = a
    if value == nil then value = 7 end
    return value
end

-- assigns()
local function assigns()
    local a = true
    if a then a = false end
    local b = false
    if not b then b = true end
    local c = true
    if not c then c = false end
    local d = false
    if d then d = true end
    local n
    if n == nil then n = 42 end
    if n == nil then n = 43 end
    local f = false
    if f == nil then f = 1 end
    print(a, b, c, d, n, f)
end

-- short()
local function short()
    local b = { v = nil, n = 0 }
    local x = false and yes(b)
    local y = true or yes(b)
    local z = 1 or yes(b)
    print(x, y, z, b.n)
    local w = true and yes(b)
    local v = false or yes(b)
    print(w, v, b.n)
    if yes(b) then
        yes(b)
    end
    if false then
        yes(b)
    end
    print(b.n)
end

-- places()
local function places()
    local b = { v = 1, n = 0 }
    local object = count(b)
    object.v = object.v + 1
    local object_2 = count(b)
    if object_2.v == nil then object_2.v = 9 end
    count(b).v = 5
    print(b.v, b.n)
    local o
    local value = o
    if value ~= nil then value = value.x end
    local value_2 = value
    if value_2 == nil then value_2 = "none" end
    local value_3 = b and b.v
    if value_3 == nil then value_3 = "none" end
    local value_4 = o
    if value_4 ~= nil then value_4 = value_4.x end
    print(value_2, value_3, value_4 == nil)
end

assigns()
print(coal(false), coal(nil), coal(0))
short()
places()
