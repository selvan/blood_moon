-- Code that Blood Moon's compiler writes in another way than C Lua's. The marks are as in plain.lua.

local a_name_with_more_than_forty_characters_in_it = { a_field_with_more_than_forty_characters_in_it = 1 }
local t = a_name_with_more_than_forty_characters_in_it
t.a_field_with_more_than_forty_characters_in_it = t.a_field_with_more_than_forty_characters_in_it + 1
a_global_with_more_than_forty_characters_in_it = function(self) return self end
function t:a_method_with_more_than_forty_characters_in_it(x) return x or self end
print(t:a_method_with_more_than_forty_characters_in_it(), a_global_with_more_than_forty_characters_in_it(t))

-- Named extra arguments: on the stack, and in a table.
local function on_stack(a, ...args) return args[1], args.n, a end
local function in_table(a, ...args) args[1] = a return args, ... end
print(on_stack(1, 2), in_table(1, 2), ...)
local function passes(...args) args[1](args[2]) end
passes(os.execute, "a")                                --! uses os.execute

-- Tables and functions that Blood Moon frees at the end of each round.
for i = 1, 3 do
  local o = { i, x = i }
  local f = function() o.x = o.x + i return o end
  if i == 2 then goto continue end
  print(f().x)
  ::continue::
end
while #t < 3 do
  local o = { os = os }                                --! uses os
  o["o" .. "s"].exit(#t)                               --! uses os.exit
  if #t == 2 then break end
end

-- Calls at the end of a function that still has something to close.
local function each(x)
  for k, v in pairs(x) do
    if v then return tostring(k) end
  end
  return tostring(x)
end
local function closes(x)
  local c <close> = setmetatable({}, { __close = print })
  do return each(x) end
end
print(closes(t))

-- Tests, constants and all kinds of arithmetic.
local n, s = #t, "2"
print(n + 1, n - 1, n - 200, 1 - n, n * 2.5, n / 3, n // 2, n % 5, n % -5, n ^ 2, n & 7, n | 8, n ~ 1, ~n, n << 2, n >> 1, 2 << n, -n, s + 1)
print(n == 1, n == 1.5, n == "x", n < 3, n <= 3, n > 3, 3 >= n, n ~= nil, not n, n and s or t, (n or s) and t)
global<const> *
global counter = 1
