-- A JSON parser in plain Lua, to compare with Blood's: json_speed.py.
local find, sub, byte, char = string.find, string.sub, string.byte, string.char
local escapes = { ['"'] = '"', ["\\"] = "\\", ["/"] = "/", b = "\b", f = "\f", n = "\n", r = "\r", t = "\t" }
local value

local function skip(s, i) return find(s, "[^ \t\r\n]", i) or #s + 1 end

local function text(s, i)
    local stop = find(s, '["\\]', i + 1)
    if not stop then error("text without end") end
    if byte(s, stop) == 34 then return sub(s, i + 1, stop - 1), stop + 1 end
    local out, from = {}, i + 1
    while true do
        if not stop then error("text without end") end
        out[#out + 1] = sub(s, from, stop - 1)
        if byte(s, stop) == 34 then return table.concat(out), stop + 1 end
        local c = sub(s, stop + 1, stop + 1)
        if c == "u" then
            out[#out + 1] = utf8.char(tonumber(sub(s, stop + 2, stop + 5), 16))
            from = stop + 6
        else
            out[#out + 1] = escapes[c] or error("bad escape")
            from = stop + 2
        end
        stop = find(s, '["\\]', from)
    end
end

function value(s, i)
    i = skip(s, i)
    local c = byte(s, i)
    if c == 34 then return text(s, i) end
    if c == 123 then
        local out = {}
        i = skip(s, i + 1)
        if byte(s, i) == 125 then return out, i + 1 end
        while true do
            local k, v
            k, i = text(s, skip(s, i))
            i = skip(s, i)
            if byte(s, i) ~= 58 then error("':' expected at " .. i) end
            v, i = value(s, i + 1)
            out[k] = v
            i = skip(s, i)
            c = byte(s, i)
            if c == 125 then return out, i + 1 end
            if c ~= 44 then error("',' expected at " .. i) end
            i = i + 1
        end
    end
    if c == 91 then
        local out, n = {}, 0
        i = skip(s, i + 1)
        if byte(s, i) == 93 then return out, i + 1 end
        while true do
            n = n + 1
            out[n], i = value(s, i)
            i = skip(s, i)
            c = byte(s, i)
            if c == 93 then return out, i + 1 end
            if c ~= 44 then error("',' expected at " .. i) end
            i = i + 1
        end
    end
    local _, stop = find(s, "^-?%d+%.?%d*[eE]?[+-]?%d*", i)
    if stop then return tonumber(sub(s, i, stop)), stop + 1 end
    if sub(s, i, i + 3) == "true" then return true, i + 4 end
    if sub(s, i, i + 4) == "false" then return false, i + 5 end
    if sub(s, i, i + 3) == "null" then return nil, i + 4 end
    error("value expected at " .. i)
end

return function(s) return (value(s, 1)) end
