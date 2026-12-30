-- Nothing in here may change: all fields of a table are copied, so two tables have the same `pos`.
local a, b = { pos = { x = 1, y = 2 } }, {}
for k, v in pairs(a) do b[k] = v end
for i = 1, 3 do a.pos = { x = a.pos.x + 1, y = a.pos.y } end
print(a.pos.x, b.pos.x)
