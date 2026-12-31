-- Blood Lua 5.5 Showcase:
-- Full 85-opcode Lua 5.5 ISA + Two-Tier Memory (Zero-GC Arenas + Incremental Suspect Tracer)

print("=== 1. Lua 5.5 global declaration & named varargs ===")
global<const> *  -- the names that Lua has, such as print. Without it, a `global` line hides them
global version_tag = "blood-lua-5.5"

local function sum_varargs(...args)
    local total = 0
    for i = 1, args.n do
        total = total + args[i]
    end
    return total, args.n
end

local s, n = sum_varargs(10, 20, 30, 40)
print("version:", version_tag, "sum:", s, "count:", n)

print("\n=== 2. OOP Metatables & Closures ===")
local Vec2 = {}
Vec2.__index = Vec2
Vec2.__add = function(a, b)
    return setmetatable({ x = a.x + b.x, y = a.y + b.y }, Vec2)
end
function Vec2:mag2()
    return self.x * self.x + self.y * self.y
end

local a = setmetatable({ x = 3, y = 4 }, Vec2)
local b = setmetatable({ x = 1, y = 2 }, Vec2)
local c = a + b
print("Vec2 (3,4)+(1,2) mag2 =", c:mag2())

print("\n=== 3. Tier 0 Zero-GC Unbounded Loop (Auto-<close>) ===")
mem.tracer(false)
local before = mem.stats()
local acc = 0
for i = 1, 10000 do
    local tmp = { x = i, y = i * 2 }
    acc = acc + tmp.x + tmp.y
end
local after = mem.stats()
print("10,000 loop sum =", acc)
print("tables delta =", after.tables - before.tables, "minor_cycles =", after.minor_cycles)

print("\n=== 4. Tier 1 Incremental Suspect Tracer (Escaping + Cycles) ===")
mem.tracer(true)
local function read_x(t) return t.x end
local esc_sum = 0
for i = 1, 400 do
    local t = { x = i }
    esc_sum = esc_sum + read_x(t)
end
for i = 1, 100 do
    local Dog = {}
    Dog.__index = Dog
end
local freed = mem.collect()
local final_st = mem.stats()
print("escaping loop sum =", esc_sum)
print("cycles freed =", freed, "minor_cycles =", final_st.minor_cycles, "live tables =", final_st.tables)
