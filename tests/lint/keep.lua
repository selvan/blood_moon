-- Nothing in here may change: each table or function is needed as it is.
local kept = {}
local function keep(t) kept[#kept + 1] = t end
local function change(t) t[1] = t[1] + 1 return t[1] end
for i = 1, 3 do
  local a = { x = 1 } keep(a)
  local b = { x = 1 }
  keep(function() b.x = b.x + 1 return b.x end)
  local c = { 1, 2 }
  c[i] = 9
  print(c[1], c[2], change({ 1 }))
  local d = { x = 1 }
  local e = { x = 1 }
  print(d == e, d.x == e.x)
  local f = { 1, 2, x = 3 }
  f[f.x] = i
  print(#f)
  table.sort(c, function(m, n) return m * i > n * i end)
  print(c[1], select("#", ipairs({ 1 })))
end
print(#kept, kept[2](), kept[2](), kept[4]())
