-- Arrays start at 0 here. An empty array gives -1.
local function last_index(list)
    local n = #list
    if n == 0 and list[0] == nil then return -1 end
    return n
end

-- empty()
local function empty()
    local e = {}
    local one = { [0] = 7 }
    local two = { [0] = 7, 8 }
    local c = 0
    for i = 0, last_index(e) do
        local x = e[i]
        c = c + 1
    end
    for i = 0, last_index(one) do
        local x = one[i]
        c = c + 10
    end
    for i = 0, last_index(two) do
        local x = two[i]
        c = c + 100
    end
    print(c, last_index(e) + 1, last_index(one) + 1, last_index(two) + 1)
    local s, n = {}, 0
    for i = 0, last_index(e) do
        s[n] = e[i]
        n = n + 1
    end
    for i = 0, last_index(one) do
        s[n] = one[i]
        n = n + 1
    end
    for i = 0, last_index(e) do
        s[n] = e[i]
        n = n + 1
    end
    s[n] = 9
    n = n + 1
    for i = 0, last_index(two) do
        s[n] = two[i]
        n = n + 1
    end
    print(last_index(s) + 1, s[0], s[1], s[2], s[3], s[4])
    local list = {}
    for i = 0, last_index(e) do
        local x = e[i]
        list[i] = x
    end
    local value = last_index(list) + 1
    local list_2, n_2 = {}, 0
    for i = 0, last_index(one) do
        local x = one[i]
        if x > 9 then
            list_2[n_2] = x
            n_2 = n_2 + 1
        end
    end
    local value_2 = last_index(list_2) + 1
    local total = 5
    for i = 0, last_index(e) do
        local x = e[i]
        total = total + x
    end
    local found = true
    for i = 0, last_index(e) do
        local x = e[i]
        if not false then found = false break end
    end
    local found_2 = false
    for i = 0, last_index(e) do
        local x = e[i]
        if true then found_2 = true break end
    end
    local found_3
    for i = 0, last_index(e) do
        local x = e[i]
        if true then found_3 = x break end
    end
    print(value, value_2, total, found, found_2, found_3)
end

-- counting()
local function counting()
    do
        local i = 1
        while i <= 5 do
            do
                print("i", i)
                i = i + 1
            end
            i = i + 1
        end
    end
    local lim = 5
    local c = 0
    do
        local i = 1
        while i <= lim do
            do
                c = c + 1
                if i == 3 then
                    lim = 3
                end
            end
            i = i + 1
        end
    end
    print("limit", c)
    c = 0
    for i = 5, 1 do
        c = c + 1
    end
    for i = 0, 3 do
        c = c + i
    end
    do
        local i = 10
        while i > 0 do
            do
                c = c + i
            end
            i = i - 3
        end
    end
    do
        local i = 0
        while i < c do
            do
                if i > 14 then
                    break
                end
            end
            i = i + 7
        end
    end
    print("c", c)
end

-- jumps()
local function jumps()
    local i = 0
    repeat
        do
            local q = i
            i = i + 1
            if i == 2 then
                goto continue
            end
            print("do", i, q)
        end
        ::continue::
    until not (i < 4)
    for a = 0, 2 do
        for b = 0, 2 do
            if b == 1 then
                goto continue_3
            end
            if a == 1 then
                break
            end
            print("ab", a, b)
            ::continue_3::
        end
    end
    local n = 5
    while true do
        n = n - 1
        if n == 3 then
            goto continue_3
        end
        if n < 2 then
            break
        end
        print("n", n)
        ::continue_3::
    end
    local list = { [0] = 1, 2, 3, 4 }
    for i_2 = 0, last_index(list) do
        local x = list[i_2]
        if x == 2 then
            goto continue_4
        end
        if x == 4 then
            break
        end
        print("x", x)
        ::continue_4::
    end
end

-- closures()
local function closures()
    local fs = {}
    for i = 1, 3 do
        fs[i] = function() return i end
    end
    print(fs[1](), fs[2](), (fs[3]()))
    do
        local i = 1
        while i <= 9 do
            local i_2 = i
            do
                fs[i_2] = function() return i_2 end
            end
            i = i_2
            i = i + 4
        end
    end
    print(fs[1](), fs[5](), (fs[9]()))
    local list = { [0] = 4, 5 }
    for i = 0, last_index(list) do
        local x = list[i]
        local y = x * 2
        fs[x] = function() return x + y end
    end
    print(fs[4](), (fs[5]()))
    local k = 0
    while k < 2 do
        local z = k
        k = k + 1
        fs[k] = function()
            z = z + 10
            return z
        end
    end
    print(fs[1](), fs[1](), (fs[2]()))
    local list_2 = { [0] = 1, 2 }
    local gs = {}
    for i = 0, last_index(list_2) do
        local v = list_2[i]
        gs[i] = function() return v * 3 end
    end
    print(gs[0](), (gs[1]()))
end

-- switches(x: int): string
local function switches(x)
    if x == 1 then
        return "one"
    elseif x == 2 then
        return "two"
    else
        return "other"
    end
end

-- leave()
local function leave()
    for i = 1, 4 do
        if i == 1 then
        elseif i == 2 then
            goto continue
        elseif i == 3 then
            if i == 3 then
                goto done
            end
            print("never")
        else
            print("d", i)
        end
        ::done::
        print("after", i)
        ::continue::
    end
end

empty()
counting()
jumps()
closures()
print(switches(1), switches(2), switches(3))
leave()
