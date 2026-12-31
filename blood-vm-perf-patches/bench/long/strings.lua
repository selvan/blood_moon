local parts = {}
for i = 1, 200000 do parts[#parts + 1] = string.format("%d:%s", i, ("x"):rep(i % 10)) end
local text = table.concat(parts, ",")
local n = 0
for k, v in text:gmatch("(%d+):(x*)") do n = n + #v + k % 3 end
print(#text, n, (text:gsub("xx", "y")):len())
