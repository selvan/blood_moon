local function check(n) if n % 10 == 0 then return nil, "ten" end return n end
local function twice(n)
  local v, err = check(n)
  if err then return nil, err end
  return v * 2
end
local sum, bad = 0, 0
for i = 1, 5000000 do
  local v, err = twice(i)
  if err then bad = bad + 1 else sum = sum + v end
end
print(sum, bad)
