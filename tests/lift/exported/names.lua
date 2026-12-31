-- Arrays start at 0 here. An empty array gives -1.
local function last_index(list)
    local n = #list
    if n == 0 and list[0] == nil then return -1 end
    return n
end

local print_

-- dual(end: int, local: int): int
local function dual(end_2, local_2)
    local nil_ = end_2 * 2
    local repeat_2 = nil_
    repeat_2 = repeat_2 + local_2
    return repeat_2
end

-- shadow(string: int, print: int): int
local function shadow(string_2, print_2)
    return string_2 + print_2
end

-- f(x: int): int
local function f(x)
    local x2 = x
    if x > 0 then
        local x_2 = x2 + 1
        if x_2 > 0 then
            local x_3 = x2 + 2
            if x_3 > 0 then
                return x_3
            end
        end
    end
    return 0
end

-- until_2(function: any, goto: any, elseif: any): any
local function until_2(function_2, goto_2, elseif_2)
    local value = function_2
    if value == nil then value = goto_2 end
    local value_2 = value
    if value_2 == nil then value_2 = elseif_2 end
    return value_2
end

-- m()
local function m()
    local l = { ["and"] = 1, ["then"] = 2, ok = 3 }
    local ok = 4
    local value = 5
    local list = 6
    local last_index_2 = 7
    local global_2 = 8
    local M = 9
    local _G2 = 1
    print(dual(1, 2), shadow(1, 2), f(1), until_2(nil, nil, 3), l["and"] + l["then"] + l.ok, ok + value + list + last_index_2 + global_2 + M)
    local list_2 = { [0] = 1 }
    for i = 0, last_index(list_2) do
        local x = list_2[i]
        print(x, ok, value, list, last_index_2)
    end
    local e = { ["end"] = 1 }
    print(e["end"], print_)
end

print_ = 3
m()
