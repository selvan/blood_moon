local function add(a, b) return { x = a.x + b.x, y = a.y + b.y } end
local at, step = { x = 0.0, y = 0.0 }, { x = 1.0, y = 0.5 }
for _ = 1, 3000000 do at = add(at, step) end
local sum = 0
for r = 0, 29 do
  local list = {}
  for i = 1, 50000 do list[i] = (i - 1) * r end
  for i = 1, #list do sum = sum + list[i] end
  local doubled = {}
  for i = 1, #list do doubled[i] = list[i] * 2 end
  local kept = {}
  for i = 1, #doubled do if doubled[i] % 3 == 0 then kept[#kept + 1] = doubled[i] end end
  local total = 0
  for i = 1, #kept do total = total + kept[i] end
  sum = sum + total
end
print(at.x, at.y, sum)
