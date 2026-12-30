-- Functions that can be copied into their callers, where the order or the number of values matters.
local V = {}
function V.add(a, b) return { x = a.x + b.x, y = a.y + b.y } end
function V.with(n, m) return { x = n, y = m } end
function V.one(n) return { n } end
function V.scale(a, k) local len = a.x + a.y return V.with(a.x * k / len, a.y * k / len) end
function V.last(a, b) return b, a end
local function two(n) print("two", n) return n, n + 1 end
function V.sum(a) return two(a.x) + a.y end

local now = 1
local function bump() now = now + 1 return now end
local at = { x = 1, y = 2 }
local function swap() at = { x = at.y, y = at.x } return at end

for i = 1, 3 do
  -- `bump` changes the first argument after it was read.
  local a = V.with(now, bump())
  print(a.x, a.y)
  local b = V.add(at, swap())
  print(b.x, b.y)
  local c = V.one(two(i))
  print(c[1], c[2])
  local d = V.scale(V.add({ x = i, y = 1 }, { x = two(1), y = bump() }), 0.5)
  print(d.x, d.y)
  local e = V.with(two(i), two(i + 1))
  print(e.x, e.y)
  local f = V.with(i)
  print(f.x, f.y)
  local len, k = 7, 8
  local g = V.scale({ x = len, y = k }, len)
  print(g.x, g.y, len, k)
  -- The first call has to come first.
  local h = V.with(two(9), V.sum({ x = two(i), y = 5 }))
  print(h.x, h.y)
  print(V.last(i, 2))
end
return V
