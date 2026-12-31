-- Arrays start at 0 here. An empty array gives -1.
local function last_index(list)
    local n = #list
    if n == 0 and list[0] == nil then return -1 end
    return n
end

-- deep(n: int)
local function deep(n)
    __pls_h_Log.say("deep " .. tostring(n))
    if n > 0 then
        deep(n - 1)
    end
end

-- may(n: int): int, returns ok, value; fails with E
local function may(n)
    __pls_h_Log.say("may")
    if n < 0 then
        return false, "neg"
    end
    return true, n
end

-- quits(): int
local function quits()
    local outer_Ask = __pls_h_Ask
    __pls_h_Ask = { ask = function(n) local y = n end }
    do
        local x = 1
        if x > 0 then
            __pls_h_Ask = outer_Ask
            return 1
        end
    end
    __pls_h_Ask = outer_Ask
    return 2
end

-- quitsLoop()
local function quitsLoop()
    local list = { [0] = 1, 2, 3 }
    for i = 0, last_index(list) do
        local x = list[i]
        local outer_Ask = __pls_h_Ask
        __pls_h_Ask = { ask = function(n) return end }
        do
            if x == 1 then
                __pls_h_Ask = outer_Ask
                goto continue
            end
            if x == 2 then
                __pls_h_Ask = outer_Ask
                break
            end
        end
        __pls_h_Ask = outer_Ask
        ::continue::
    end
end

-- fails_(n: int): int, returns ok, value; fails with E
local function fails_(n)
    local outer_Log = __pls_h_Log
    __pls_h_Log = { say = function(m) local y = m end }
    do
        local ok, v = may(n)
        if not ok then
            __pls_h_Log = outer_Log
            return false, v
        end
    end
    __pls_h_Log = outer_Log
    return true, 5
end

-- main()
local function main()
    local k = 3
    local seen = 0
    local outer_Ask = __pls_h_Ask
    __pls_h_Ask = { ask = function(n) seen = seen + (n + k) end }
    local outer_Log = __pls_h_Log
    __pls_h_Log = { say = function(m) print("log", m) end }
    do
        print(quits())
        __pls_h_Ask.ask(1)
        quitsLoop()
        __pls_h_Ask.ask(2)
        local ok, f = fails_(-1)
        if not ok then
            print("failed", f)
            f = nil
        end
        __pls_h_Log.say("still mine")
        local outer_Log_2 = __pls_h_Log
        __pls_h_Log = { say = function(m) print("inner", m, k) end }
        do
            deep(1)
            __pls_h_Ask.ask(3)
        end
        __pls_h_Log = outer_Log_2
        __pls_h_Log.say("back")
        local ok, r = may(-1)
        if not ok then
            print("may", r)
            r = nil
        end
    end
    __pls_h_Log = outer_Log
    __pls_h_Ask = outer_Ask
    print(seen)
end

main()
