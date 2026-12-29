local total, n, parts = 0, 0, {}
for i = 1, 800000 do
  local s = "item " .. i .. ": " .. i % 7
  total = total + #s + #string.upper("ab" .. "cd")
  if i % 100 == 0 then n = n + 1; parts[n] = s end
end
print(total, #table.concat(parts, ","))
