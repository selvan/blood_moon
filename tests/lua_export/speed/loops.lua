local function work(n)
  local sum = 0
  for i = 1, n do
    if i % 3 ~= 0 then
      local j = 0
      while j < 5 do sum = (sum + i * j) % 1000003; j = j + 1 end
    end
  end
  return sum
end
print(work(4000000))
