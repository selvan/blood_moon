-- Arrays start at 0 here. An empty array gives -1.
local function last_index(list)
    local n = #list
    if n == 0 and list[0] == nil then return -1 end
    return n
end

local C = {}

-- C.get(self: C): int
function C.get(self)
    return self.v
end

-- C.add(self: C, n: int, m: int): int
function C.add(self, n, m)
    return self.v + n * m
end

-- C.bump(self: C)
function C.bump(self)
    self.v = self.v + 1
end

-- C.me(self: C): C
function C.me(self)
    return self
end

-- C.of(n: int): C
function C.of(n)
    return { v = n }
end

-- mk(): C
local function mk()
    return { v = 5 }
end

-- st(s: St): string
local function st(s)
    local value
    if s.kind == "Idle" then
        value = "idle"
    elseif s.kind == "Running" and s.pct > 50 then
        local pct = s.pct
        local label = s.label
        value = label .. " high " .. tostring(pct)
    elseif s.kind == "Running" then
        local pct = s.pct
        value = "low " .. tostring(pct)
    elseif s.kind == "Done" then
        local code = s.code
        value = "done " .. tostring(code)
    end
    return value
end

-- methods()
local function methods()
    local c = mk()
    print(C.get(c), C.add(c, 1, 100), C.add(c, 2, 100), C.add(c, 1, 2), C.get(c), C.get(mk()), C.get(C.me(c)), C.get(C.of(8)))
    local c2 = mk()
    C.bump(c2)
    print(c2.v, C.me(c2).v)
    local d = { C = { v = 7 }, name = "dd" }
    print(d.C.v, C.get(d.C), C.add(d.C, 1, 100), d.name, d.C.v)
    local f = C.get
    local g = C.add
    local h = C["add"]
    print(f(c), g(c, 1, 100), g(c, 1, 1), h(c, 2, 3))
end

-- copies()
local function copies()
    local p = { x = 1, y = 2 }
    local q = { y = p.y, x = 10 }
    local r = {}
    r.x = 5
    for k, v in next, p do r[k] = v end
    print(p.x, q.x, q.y, r.x, r.y)
    local __destr_0 = q
    local x = __destr_0.x
    local other = __destr_0.y
    local __destr_1 = { [0] = 5, 7, 9 }
    local a = __destr_1[0]
    local b = __destr_1[1]
    print(x, other, a, b)
end

-- arrays()
local function arrays()
    local list = { [0] = 3, 4 }
    local list_2, n = {}, 0
    for i = 0, last_index(list) do
        local x = list[i]
        if x > 9 then
            list_2[n] = x
            n = n + 1
        end
    end
    local arr, n_2 = {}, 0
    arr[n_2] = 1
    n_2 = n_2 + 1
    arr[n_2] = 2
    n_2 = n_2 + 1
    for i = 0, last_index(list_2) do
        arr[n_2] = list_2[i]
        n_2 = n_2 + 1
    end
    arr[n_2] = 5
    n_2 = n_2 + 1
    local big = function(n_3) return n_3 > 1 end
    local value = last_index(arr) + 1
    local value_2 = arr[2]
    local f = function(x) return x * 2 end
    local list_3 = {}
    for i = 0, last_index(arr) do
        local item = arr[i]
        list_3[i] = f(item)
    end
    local value_3 = list_3[2]
    local total = 0
    for i = 0, last_index(arr) do
        local x = arr[i]
        total = total + x
    end
    local found
    for i = 0, last_index(arr) do
        local x = arr[i]
        if x > 1 then found = x break end
    end
    local found_2 = false
    for i = 0, last_index(arr) do
        local item = arr[i]
        if big(item) then found_2 = true break end
    end
    local found_3 = true
    for i = 0, last_index(arr) do
        local item = arr[i]
        if not big(item) then found_3 = false break end
    end
    local list_4, n_3 = {}, 0
    for i = 0, last_index(arr) do
        local item = arr[i]
        if big(item) then
            list_4[n_3] = item
            n_3 = n_3 + 1
        end
    end
    print(value, value_2, value_3, total, found, found_2, found_3, last_index(list_4) + 1)
    local m = {}
    m["k"] = 42
    print(m["k"], m["k"] ~= nil, m["z"] ~= nil)
    m["k"] = nil
    print(m["k"] ~= nil, m["k"])
    local s = {}
    s[3] = true
    print(s[3] ~= nil, s[4] ~= nil, {} == {})
    local v = 5
    local value_5 = v * 2
    local value_4 = "q"
    ;(function(v_2) print("also", v_2) end)(value_4)
    print(value_5, value_4)
end

methods()
copies()
arrays()
print(st({ kind = "Idle" }), st({ kind = "Running", pct = 60, label = "r" }), st({ kind = "Running", pct = 5, label = "r" }), st({ kind = "Done", code = 2 }))
