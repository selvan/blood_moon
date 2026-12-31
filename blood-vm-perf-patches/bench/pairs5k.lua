local t, n, s = {}, 0, 0
for i = 1, 5000 do t["key" .. i] = i end
for _ = 1, 20 do for k, v in pairs(t) do n = n + #k; s = s + v end end
print(n, s)
