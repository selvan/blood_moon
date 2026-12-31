-- steps(n: int): int
local function steps(n)
    local t = 0
    do
        local i = 0
        while i < n do
            do
                coroutine.yield(i)
                t = t + i
            end
            i = i + 1
        end
    end
    return t
end

-- main()
local function main()
    local co = coroutine.create(function(n)
        coroutine.yield(n)
        coroutine.yield(n + 1)
        return n + 2
    end)
    local ok, value = coroutine.resume(co, 10)
    local h = { co = co, ok = ok, val = value, kind = "io" }
    local co_2 = coroutine.create(steps)
    local ok, value_2 = coroutine.resume(co_2, 5)
    local k = { co = co_2, ok = ok, val = value_2, kind = "io" }
    local co_3 = coroutine.create(function() return 7 end)
    local ok, value_3 = coroutine.resume(co_3)
    local done = { co = co_3, ok = ok, val = value_3, kind = "io" }
    while coroutine.status(h.co) == "suspended" do
        h.ok, h.val = coroutine.resume(h.co)
    end
    local value_4 = h.val
    while coroutine.status(k.co) == "suspended" do
        k.ok, k.val = coroutine.resume(k.co)
    end
    local value_5 = k.val
    while coroutine.status(done.co) == "suspended" do
        done.ok, done.val = coroutine.resume(done.co)
    end
    local value_6 = done.val
    while coroutine.status(h.co) == "suspended" do
        h.ok, h.val = coroutine.resume(h.co)
    end
    print(value_4, value_5, value_6, h.val)
end

main()
