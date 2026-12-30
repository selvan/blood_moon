-- Nothing in here may change, not even with --in-place: no call certainly runs a function that can be copied, or
-- copying it would do something else or save nothing.
local kept = {}
local function keep(t) kept[#kept + 1] = t return t end

local Vec = {}
function Vec.add(a, b) return { x = a.x + b.x, y = a.y + b.y } end
-- Replaced later.
function Vec.sub(a, b) return { x = a.x - b.x, y = a.y - b.y } end
Vec.sub = function(a, b) return { x = b.x, y = a.y } end

-- Another variable has the table.
local Open = {}
function Open.add(a, b) return { x = a.x + b.x, y = a.y + b.y } end
local other = Open
other.add = function(a, b) return { x = a.x * b.x, y = a.y * b.y } end

-- Calls itself.
local function deep(n) return n.x > 3 and { x = n.x } or deep({ x = n.x + 1 }) end

-- Set in a function.
local Late = {}
local function setup() function Late.add(a, b) return { x = a.x + b.x, y = 0 } end end
setup()

-- `scale` is another variable where it is called.
local scale = 2
local function scaled(a) return { x = a.x * scale, y = a.y * scale } end

-- Returns early.
local function half(a) if a.x > 5 then return { x = 5, y = 0 } end return { x = a.x / 2, y = a.y / 2 } end

local meta = { __add = function(a, b) return keep({ x = a.x + b.x }) end }
local function count(t) t.x = t.x + 1 return t.x end

local one = { x = 1, y = 2 }
for i = 1, 3 do
  local a = Vec.sub(one, one)
  local b = Open.add(one, one)
  local c = deep(one)
  local d = Late.add(one, one)
  print(a.x, a.y, b.x, b.y, c.x, d.x, d.y)
  do
    local scale = 10 * i
    local e = scaled(one)
    print(e.x, e.y, scale)
  end
  local f = half(one)
  print(f.x, f.y)
  -- The table is needed.
  local g = Vec.add(one, one)
  keep(g)
  print((setmetatable({ x = i }, meta) + one).x)
  -- Each argument changes what the other one reads.
  local h = { x = i, y = 1 }
  keep(Vec.add({ x = count(h), y = h.x }, { x = h.x, y = count(h) }))
end
print(#kept, kept[1].x, kept[3].x, kept[3].y)
