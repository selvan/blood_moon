local t, s = { 1, 2 }, 0
for i = 1, 3000000 do s = s + t[1] end
print(s)
