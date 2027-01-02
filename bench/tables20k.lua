local sum = 0
for i = 1, 20000 do
  local t = { i, i + 1, x = i }
  t[1] = t[1] + t.x
  sum = sum + t[1] + t[2]
end
print(sum)
