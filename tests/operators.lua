-- Every operator with all sorts of operands, as variables and as constants, because these have instructions
-- of their own. All forms have to give the same. With any argument it prints each result, so that the output
-- can be compared with that of C Lua 5.5.

local verbose = ...
local meta = {}
for _, name in ipairs({ "add", "sub", "mul", "div", "mod", "pow", "idiv", "band", "bor", "bxor", "shl", "shr" }) do
    meta["__" .. name] = function(a, b) return name .. ":" .. type(a) .. ":" .. type(b) end
end
meta.__unm = function() return "unm" end
meta.__bnot = function() return "bnot" end
meta.__lt = function(a, b) return type(a) == "table" end
meta.__le = function(a, b) return type(b) == "table" end
meta.__eq = function() return true end
T, U = setmetatable({}, meta), setmetatable({}, meta)

local values = {
    "0", "1", "2", "-1", "3", "7", "-7", "64", "-64", "127", "128", "-128", "200", "100000", "9007199254740993",
    "0x7fffffffffffffff", "math.mininteger", "0.0", "-0.0", "0.5", "1.0", "2.0", "-1.5", "3.7", "100.0", "1e15", "2^53", "2^63",
    "-2^63", "1e308", "1/0", "-1/0", "0/0", "'10'", "'0x10'", "' 1.5 '", "'abc'", "''", "nil", "true", "T", "U", "print",
}
local ops = { "+", "-", "*", "/", "%", "^", "//", "&", "|", "~", "<<", ">>", "==", "~=", "<", "<=", ">", ">=" }

local function show(v)
    if v ~= v then return "nan" end
    if math.type(v) == "float" then return v == 0 and (1 / v < 0 and "-0.0" or "0.0") or string.format("%.17g f", v) end
    return tostring(v)
end
local function result(ok, v)
    if ok then return show(v) end
    -- Names of operands depend on the form.
    return "error " .. tostring(v):gsub("^.-:%d+: ", ""):gsub(" %(%a+ '[^']*'%)", "")
end

local count = 0
local function same(what, want, src)
    -- C Lua computes `x - 0` as `x + 0`, which loses this sign.
    if what[1] == "-0.0" and what[2] == "-" and what[3] == "0" then return end
    local f = assert(load(src))
    local got = result(pcall(f, load("return " .. what[1])(), load("return " .. what[3])()))
    if got ~= want then error(table.concat(what, " ") .. ": " .. got .. " instead of " .. want .. " in " .. src, 0) end
    count = count + 1
end
for _, op in ipairs(ops) do
    local compares = op:find("[<>=]=") or op == "~=" or op == "<" or op == ">"
    local both = load("local a, b = ... return a " .. op .. " b")
    for _, a in ipairs(values) do
        for _, b in ipairs(values) do
            local what = { a, op, b }
            local want = result(pcall(both, load("return " .. a)(), load("return " .. b)()))
            if verbose then print(a, op, b, want) end
            same(what, want, "local a, b = ... local r = a " .. op .. " (" .. b .. ") return r")
            same(what, want, "local a, b = ... local r = (" .. a .. ") " .. op .. " b return r")
            -- In a loop, onto an operand.
            same(what, want, "local a, b = ... for i = 1, 1 do a = a " .. op .. " b end return a")
            if compares then
                same(what, want, "local a, b = ... if a " .. op .. " b then return true else return false end")
                same(what, want, "local a, b = ... if a " .. op .. " (" .. b .. ") then return true end return false")
                same(what, want, "local a, b = ... local n = 0 while a " .. op .. " (" .. b .. ") and n < 2 do n = n + 1 end return n == 2")
                same(what, want, "local a, b = ... return not not ((" .. a .. ") " .. op .. " b and true)")
            end
        end
    end
end
for _, a in ipairs(values) do
    for _, op in ipairs({ "-", "~", "not " }) do
        local want = result(pcall(load("local a = ... return " .. op .. "a"), load("return " .. a)()))
        if verbose then print(op, a, want) end
        same({ a, op, "nil" }, want, "local a = ... local r = " .. op .. "(" .. a .. ") return r")
    end
end
print("ALL OPERATORS AGREE:", count)
