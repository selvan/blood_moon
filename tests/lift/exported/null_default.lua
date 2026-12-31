local K

-- f(a: int, b: int): int
local function f(a, b)
    return a * b
end

-- main()
local function main()
    print(f(2, K), f(1, 5))
end

K = 3
main()
