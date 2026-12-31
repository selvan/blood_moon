-- a(): string
local function a()
    return "a"
end

-- glue(l: string, r: string): string
local function glue(l, r)
    return l .. r
end

-- add(l: int, r: int): int
local function add(l, r)
    return l + r
end

-- main()
local function main()
    local x = "x"
    local f = function() return x .. x end
    local s = "s"
    s = s .. a()
    s = s .. x .. a()
    print(f(), a() .. a(), glue(a(), "b") .. x, s, a() .. "q\"\\\n\t'" .. "é€", "t " .. tostring(x) .. " " .. tostring(add(1, 2)))
    print(string.len("\000a\000"), string.gsub("aaa", "a", "b"), string.upper("ab") .. "c", string.rep("ab", 3))
    print(1e+100, 0.1, 3.0, 1e+15, 1e+16, -0.0, 2 ^ 63, 1.5 + 1, 10 / 2, 7 % 3, -7 % 3, 5.5 % 2)
    print(-(-3), (0 - 2) ^ 2, 1 << 3, 5 & 3, 5 | 3, 5 ~ 3, ~0, 1 - (2 - 3), (1 + 2) * 3, 2 ^ 3 ^ 2, 7 - 2 - 1, 16 >> 2)
    print(9007199254740993, 4611686018427387904 + 4611686018427387904, 9223372036854775807, 0 - 9223372036854775807 - 1)
    print(1 < 2, 1 >= 2, "a" < "b", not (1 == 1), 1 ~= 2, not true or true, 1 == 1.0)
end

main()
