-- Comprehensive Lua 5.5 Conformance Test Suite
-- Covers every chapter of the Lua 5.5 Reference Manual

local passed = 0
local function check(cond, name)
    if not cond then
        error("CONFORMANCE FAIL: " .. tostring(name))
    end
    passed = passed + 1
end

-- ============================================================
-- 1. Lexical & Literals (numbers, hex floats, escapes, long strings)
-- ============================================================
check(0xFF == 255, "hex int")
check(0x1.8p2 == 6.0, "hex float positive exp")
check(0x1p-2 == 0.25, "hex float negative exp")
check("\065\066\x43\u{44}" == "ABCD", "decimal/hex/unicode escapes")
check("a\z   b" == "ab", "\\z skip whitespace")
check([=[a [[b]] c]=] == "a [[b]] c", "leveled long string")
check(1 == 1.0 and 0 == -0.0, "int/float equality")
check(not (nil or false), "falsy values")
check((0 and "" and {} and true) == true, "truthy values")

-- ============================================================
-- 2. Arithmetic, Floor Division, Modulo & Bitwise Operators
-- ============================================================
check(7 // 2 == 3 and -7 // 2 == -4 and 7 // -2 == -4 and -7 // -2 == 3, "lua floor idiv")
check(7 % 2 == 1 and -7 % 2 == 1 and 7 % -2 == -1 and -7 % -2 == -1, "lua floor mod")
check(2 ^ 10 == 1024.0, "pow")
check((0xF0 & 0x3C) == 0x30, "band")
check((0xF0 | 0x0F) == 0xFF, "bor")
check((0xFF ~ 0x0F) == 0xF0, "bxor")
check((~0) == -1, "bnot")
check((1 << 10) == 1024 and (1024 >> 10) == 1, "shifts")
check((1 << 64) == 0 and (1 >> 64) == 0, "oversize shifts")
check((16 << -2) == 4 and (4 >> -2) == 16, "negative shifts")
check(math.type(5) == "integer" and math.type(5.0) == "float", "math.type")
check(math.ult(1, -1) == true and math.ult(-1, 1) == false, "math.ult")

-- ============================================================
-- 3. Control Flow, Loops (Numeric & Generic), Break, Goto/Labels
-- ============================================================
do
    local s = 0
    for i = 1, 10, 2 do s = s + i end
    check(s == 25, "numeric for step +2")

    local d = 0
    for i = 10, 1, -3 do d = d + i end
    check(d == 22, "numeric for negative step")

    local f = 0.0
    for x = 0.5, 2.0, 0.5 do f = f + x end
    check(f == 5.0, "float numeric for")

    local r = 0
    repeat
        r = r + 1
    until r == 5
    check(r == 5, "repeat until")

    local gsum = 0
    local k = 0
    ::loop_top::
    k = k + 1
    if k == 3 then goto loop_top end
    gsum = gsum + k
    if k < 5 then goto loop_top end
    check(gsum == 12, "goto continue pattern")

    local bad_g, _ = load("goto into\nlocal a = 1\n::into::\nreturn a")
    check(bad_g == nil, "goto into local scope rejected")
end

-- ============================================================
-- 4. Lua 5.5 Globals (`global`, `global *`, `global<const>`) & `<const>`
-- ============================================================
do
    global *
    global conf_g1 = 123
    check(conf_g1 == 123, "global decl")
    local dup_ok = pcall(function() global conf_g1 = 456 end)
    check(dup_ok == false, "OP_ERRNNIL rejects duplicate global")

    local c_err, _ = load("local x <const> = 10\nx = 20")
    check(c_err == nil, "local <const> rejects reassignment")

    local gc_err, _ = load("global<const> CG = 10\nCG = 20")
    check(gc_err == nil, "global<const> rejects reassignment")

    local ga_err, _ = load("global known\nnot_declared = 1")
    check(ga_err == nil, "global declaration rejects undeclared global")
end

-- ============================================================
-- 5. Closures, Upvalues, Tail Calls & Named Varargs (`...args`)
-- ============================================================
do
    local function adder(base)
        local n = base
        return function(d)
            n = n + d
            return n
        end
    end
    local a1 = adder(10)
    local a2 = adder(100)
    check(a1(5) == 15 and a1(5) == 20 and a2(1) == 101, "independent closures")

    -- Tail recursion (deep call without stack overflow)
    local function tail_sum(n, acc)
        if n <= 0 then return acc end
        return tail_sum(n - 1, acc + n)
    end
    check(tail_sum(200, 0) == 20100, "tail call recursion")

    -- Lua 5.5 named varargs (OP_GETVARG)
    local function va_info(first, ...rest)
        local s = first
        for i = 1, rest.n do s = s + rest[i] end
        return s, rest.n, rest[2]
    end
    local s, n, second = va_info(1, 10, 20, 30)
    check(s == 61 and n == 3 and second == 20, "named varargs OP_GETVARG")

    -- Multi-return expansion in table & return
    local function two() return 7, 8 end
    local tbl = { 6, two() }
    check(tbl[1] == 6 and tbl[2] == 7 and tbl[3] == 8 and #tbl == 3, "table multi-return")
    local function three() return 5, two() end
    local x, y, z = three()
    check(x == 5 and y == 7 and z == 8, "return multi-return")
end

-- ============================================================
-- 6. Tables, `table.create`, `table.sort`, `table.move`, `pairs`/`ipairs`
-- ============================================================
do
    local t = table.create(10, 4)
    for i = 1, 5 do t[i] = 6 - i end
    check(#t == 5, "table len")
    table.sort(t)
    check(t[1] == 1 and t[5] == 5, "table.sort ascending")
    table.sort(t, function(a, b) return a > b end)
    check(t[1] == 5 and t[5] == 1, "table.sort custom comparator")

    local t2 = {}
    table.move(t, 2, 4, 1, t2)
    check(table.concat(t2, "-") == "4-3-2", "table.move + concat")

    table.insert(t2, 2, 99)
    check(t2[2] == 99 and #t2 == 4, "table.insert at pos")
    local rem = table.remove(t2, 2)
    check(rem == 99 and #t2 == 3, "table.remove at pos")

    local sum_ip = 0
    for i, v in ipairs({ 10, 20, 30 }) do sum_ip = sum_ip + i * v end
    check(sum_ip == 140, "ipairs")

    local sum_p = 0
    for _, v in pairs({ a = 3, b = 4, c = 5 }) do sum_p = sum_p + v end
    check(sum_p == 12, "pairs")
end

-- ============================================================
-- 7. Metatables (__add, __index, __newindex, __call, __len, __eq, __lt, __tostring)
-- ============================================================
do
    local Vec = {}
    Vec.__index = Vec
    Vec.__add = function(a, b) return setmetatable({ x = a.x + b.x, y = a.y + b.y }, Vec) end
    Vec.__eq = function(a, b) return a.x == b.x and a.y == b.y end
    Vec.__lt = function(a, b) return (a.x + a.y) < (b.x + b.y) end
    Vec.__len = function(a) return a.x + a.y end
    Vec.__tostring = function(a) return "(" .. a.x .. "," .. a.y .. ")" end
    Vec.__call = function(a, k) return a.x * k + a.y * k end

    local v1 = setmetatable({ x = 2, y = 3 }, Vec)
    local v2 = setmetatable({ x = 4, y = 5 }, Vec)
    local v3 = v1 + v2
    check(v3 == setmetatable({ x = 6, y = 8 }, Vec), "mm __add and __eq")
    check(v1 < v2 and not (v2 < v1), "mm __lt")
    check(#v1 == 5, "mm __len")
    check(tostring(v1) == "(2,3)", "mm __tostring")
    check(v1(10) == 50, "mm __call")

    local writes = 0
    local proxy = setmetatable({}, {
        __newindex = function(t, k, v)
            writes = writes + 1
            rawset(t, k, v * 2)
        end
    })
    proxy.a = 21
    check(writes == 1 and proxy.a == 42, "mm __newindex + rawset")
end

-- ============================================================
-- 8. To-Be-Closed (<close>) Normal Exit & Error Unwind
-- ============================================================
do
    local log = ""
    local function mk(tag)
        return setmetatable({}, {
            __close = function() log = log .. tag end
        })
    end
    do
        local a <close> = mk("A")
        local b <close> = mk("B")
    end
    check(log == "BA", "<close> LIFO order")

    log = ""
    local ok, err = pcall(function()
        local x <close> = mk("X")
        local y <close> = mk("Y")
        error("boom")
    end)
    check(not ok and string.find(err, "boom", 1, true) ~= nil, "pcall catches error")
    check(log == "YX", "<close> unwinds LIFO on error")
end

-- ============================================================
-- 9. Strings (Metatable, Patterns, Format, Pack/Unpack, Dump/Load)
-- ============================================================
do
    check(("hello"):upper() == "HELLO", "string metatable :upper")
    check(("abcdef"):sub(2, -2) == "bcde", "string metatable :sub")
    check(string.reverse("lua55") == "55aul", "string.reverse")
    check(string.rep("ab", 3, "-") == "ab-ab-ab", "string.rep with sep")
    check(string.byte("ABC", 2) == 66 and string.char(65, 66) == "AB", "byte/char")

    check(string.format("%04d %x %o %.2f", 9, 255, 8, 1.5) == "0009 ff 10 1.50", "string.format")
    local a, b = string.match("key=value", "(%a+)=(%a+)")
    check(a == "key" and b == "value", "string.match captures")
    local s_sub, cnt = string.gsub("1a 2b 3c", "(%d)(%a)", "%2%1")
    check(s_sub == "a1 b2 c3" and cnt == 3, "string.gsub")
    check(string.match("x (1 (2) 3) y", "%b()") == "(1 (2) 3)", "pattern %b()")
    check(string.find("999abc", "%f[%a]") == 4, "pattern %f[set]")

    local pk = string.pack("<hIfxs2z", -5, 1000, 1.25, "hi", "end")
    local u1, u2, u3, u4, u5 = string.unpack("<hIfxs2z", pk)
    check(u1 == -5 and u2 == 1000 and u3 == 1.25 and u4 == "hi" and u5 == "end", "string.pack/unpack")

    local function cube(n) return n * n * n end
    local dumped = string.dump(cube)
    local reloaded = load(dumped, "cube", "b")
    check(reloaded(3) == 27, "string.dump + load binary")

    local custom = load("return x + 1", "c", "t", { x = 41 })
    check(custom() == 42, "load with custom env")
end

-- ============================================================
-- 10. Coroutines (Stackful Yield, Wrap, Close)
-- ============================================================
do
    local function helper(v)
        return coroutine.yield(v + 1)
    end
    local co = coroutine.create(function(x)
        local r1 = helper(x)
        local r2 = helper(r1)
        return r2 * 2
    end)
    local ok1, y1 = coroutine.resume(co, 10)
    local ok2, y2 = coroutine.resume(co, 20)
    local ok3, fin = coroutine.resume(co, 30)
    check(ok1 and y1 == 11 and ok2 and y2 == 21 and ok3 and fin == 60, "stackful coroutine")
    check(coroutine.status(co) == "dead", "coroutine dead")

    local w = coroutine.wrap(function()
        coroutine.yield("a")
        coroutine.yield("b")
    end)
    check(w() == "a" and w() == "b", "coroutine.wrap")
end

-- ============================================================
-- 11. UTF-8, Debug, Weak Tables, __gc, IO & OS
-- ============================================================
do
    check(utf8.len("hello") == 5 and utf8.char(65, 66) == "AB", "utf8.len/char")
    local cps = 0
    for _, cp in utf8.codes("AB") do cps = cps + cp end
    check(cps == 131, "utf8.codes")

    local hook_hits = 0
    debug.sethook(function() hook_hits = hook_hits + 1 end, "cr")
    local function id(x) return x end
    check(id(7) == 7 and hook_hits >= 2, "debug.sethook cr")
    debug.sethook()

    local tf <close> = io.tmpfile()
    tf:write("abc123")
    tf:seek("set", 3)
    check(tf:read("a") == "123", "io.tmpfile + seek + read")

    check(os.date("!%Y-%m-%d", 0) == "1970-01-01", "os.date UTC epoch")
    check(os.difftime(100, 40) == 60.0, "os.difftime")

    -- Weak value table + __gc
    local gc_fired = 0
    local weak = setmetatable({}, { __mode = "v" })
    local function populate()
        local o = setmetatable({}, { __gc = function() gc_fired = gc_fired + 1 end })
        weak.k = o
    end
    populate()
    collectgarbage("collect")
    check(weak.k == nil and gc_fired == 1, "weak table + __gc")
end

-- ============================================================
-- 12. Yields Through Library Functions, Metamethods & Iterators
-- ============================================================
do
    local yield = coroutine.yield
    -- Runs `f` as a coroutine that gets 1, 2, 3, ... and lists what it yields and returns.
    local function run(f)
        local co, out, i = coroutine.create(f), {}, 0
        repeat
            i = i + 1
            local r = table.pack(coroutine.resume(co, i))
            for k = 2, r.n do out[#out + 1] = tostring(r[k]) end
            if i % 2 == 0 then collectgarbage() end
        until coroutine.status(co) == "dead"
        return table.concat(out, " ")
    end

    check(run(function() return pcall(function(...) return yield("a"), ... end, "x") end) == "a true 2 x", "yield in pcall")
    check(run(function() return pcall(pcall, yield, "a") end) == "a true true 2", "pcall(pcall, yield)")
    check(run(function()
        local ok, e = pcall(function()
            local _, inner = pcall(function() yield("a") error("in", 0) end)
            yield(inner)
            error("out", 0)
        end)
        return e, yield("b")
    end) == "a in b out 4", "errors after a yield in nested pcalls")
    check(run(function()
        return xpcall(function() yield("a") error("e", 0) end, function(m) return "<" .. m .. ">" end)
    end) == "a false <e>", "yield in xpcall")

    local mt = {}
    for _, name in ipairs { "add", "sub", "idiv", "shl", "unm", "len", "index", "call" } do
        mt["__" .. name] = function() return yield(name) end
    end
    local m = setmetatable({}, mt)
    check(run(function() return m + 1, 5 - m, m // m, m << 2, -m, #m, m.x, (m(1)) end)
        == "add sub idiv shl unm len index call 2 3 4 5 6 7 8 9", "yield in operators")
    local text = setmetatable({}, { __concat = function(a, b)
        yield("c")
        return (type(a) == "table" and "T" or a) .. (type(b) == "table" and "T" or b)
    end })
    check(run(function() return "a" .. 1 .. text .. "b" .. text .. "c" end) == "c c a1TbTc", "yield in a long concat")
    local set = setmetatable({}, { __newindex = function(t, k, v) rawset(t, k, v + yield(k)) end })
    check(run(function() set.x = 5 return set.x end) == "x 7", "yield in __newindex")
    local cmp = { __lt = function() return yield("lt") == 2 end, __le = function() return yield("le") == 2 end,
        __eq = function() return yield("eq") == 4 end }
    local p, q = setmetatable({}, cmp), setmetatable({}, cmp)
    check(run(function() return p < q, p <= q, p == q, not (p > 1) end) == "lt le eq lt true false true true", "yield in comparisons")

    check(run(function()
        local sum = 0
        for a, b in function(s) return yield(s), 10 end, "s" do
            sum = sum + a * b
            if a > 3 then break end
        end
        return sum
    end) == "s s s 90", "yield in a for iterator")
    check(run(function()
        local a <close> = setmetatable({}, { __close = function() yield("a") end })
        local b <close> = setmetatable({}, { __close = function() yield("b") yield("b2") end })
        return "r1", "r2"
    end) == "b b2 a r1 r2", "yield in __close")

    local ok, e = coroutine.resume(coroutine.create(function() table.sort({ 3, 2, 1 }, function() yield() end) end))
    check(not ok and e:find("attempt to yield across a C-call boundary", 1, true), "no yield in a sort function")
    local able
    coroutine.wrap(function() table.sort({ 2, 1 }, function() able = coroutine.isyieldable() return true end) end)()
    check(able == false, "isyieldable in a sort function")
end

-- ============================================================
-- 13. Sorting & Extreme Library Arguments
-- ============================================================
do
    for _, f in ipairs { function(i) return i end, function(i) return -i end, function(i) return i % 3 end,
        function(i) return i * 7919 % 10007 end, function() return 1 end } do
        local t = {}
        for i = 1, 20000 do t[i] = f(i) end
        table.sort(t)
        local sorted = #t == 20000
        for i = 2, #t do sorted = sorted and t[i - 1] <= t[i] end
        check(sorted, "sort 20000 numbers")
    end
    local t = {}
    for i = 1, 12 do t[i] = { i % 3, i } end
    table.sort(t, function(a, b) return a[1] < b[1] end)
    local order = {}
    for i = 1, 12 do order[i] = t[i][2] end
    check(table.concat(order, " ") == "12 9 3 6 1 4 7 10 2 8 11 5", "equal values in C Lua's order")
    check(not pcall(table.sort, { 1, 2, 3, 4, 5 }, function() return true end), "invalid order function")

    local max, min = math.maxinteger, math.mininteger
    local at = setmetatable({}, { __index = function(_, k) if k == max or k == min then return k end end })
    local step = ipairs(at)
    local i, v = step(at, max - 1)
    check(i == max and v == max and step(at, max) == min, "ipairs at the largest integer")
    check(table.unpack({ [max] = 7 }, max, max) == 7 and table.concat({ [max] = 7 }, "", max, max) == "7", "unpack/concat at the largest integer")
    for name, f in pairs {
        unpack = function() table.unpack({}, min, max) end, insert = function() table.insert({ 1 }, min, 1) end,
        remove = function() table.remove({ 1 }, min) end, concat = function() table.concat({}, "", 1, max) end,
        move = function() table.move({}, min, max, 1) end, create = function() table.create(1 << 40) end,
        random = function() math.random(2, 1) end, fmod = function() math.fmod(1, 0) end, ult = function() math.ult(1) end,
    } do check(not pcall(f), name .. " with impossible arguments") end
    local r = math.random(min, max)
    check(math.type(r) == "integer" and math.random(max, max) == max, "random over all integers")
    check(math.fmod(-7, 3) == -1 and math.type(math.fmod(7, 3)) == "integer" and math.fmod(min, -1) == 0, "fmod of integers")
end

-- 14. Values that the program is done with: a loop that waits for the collector must end.
do
    -- As many rounds as any collector needs here, so that a failure is not a hang.
    local LIMIT = 3000000
    local function weak() return setmetatable({ {} }, { __mode = "kv" }) end
    local function id(v) return v end
    local function make() return {} end

    local x, n, s = weak(), 0, "a"
    while x[1] and n < LIMIT do
        local a = s .. s .. s .. s
        s = n .. "b"
        n = n + 1
    end
    check(x[1] == nil, "collected while a loop joins strings")
    x, n = weak(), 0
    while x[1] and n < LIMIT do
        s = { s }
        s = n
        n = n + 1
    end
    check(x[1] == nil, "collected while a loop makes tables")
    x, n = weak(), 0
    while id(x[1]) ~= nil and n < LIMIT do
        local f = function() return n end
        n = n + 1
    end
    check(x[1] == nil, "collected while a loop makes functions")
    x, n = weak(), 0
    repeat
        make()
        n = n + 1
    until not x[1] or n >= LIMIT
    check(x[1] == nil, "collected while a loop calls a function")
    x, n = weak(), 0
    while n < LIMIT do
        local size = #tostring(x[1])
        if size == 3 then break end
        s = { size }
        n = n + 1
    end
    check(x[1] == nil, "collected after a call that used the value")

    -- What is still in use must stay, also when a metamethod collects in the middle of an expression.
    local mt = { __add = function() collectgarbage() local y = {} for i = 1, 20 do y[i] = { -i } end return 1 end }
    local o = setmetatable({}, mt)
    local t = { { 1 }, { 2 }, o + 1, { 3 } }
    local kept = { 4 }
    local co = coroutine.wrap(function() local a = { 5 } coroutine.yield(o + 1) return a[1] end)
    co()
    collectgarbage()
    check(t[1][1] + t[2][1] + t[4][1] + kept[1] + co() == 15, "values in use stay")
end

-- ============================================================
-- 15. What C Lua's own library tests check
-- ============================================================
do
    local function message(src, ...)
        local f, err = load(src, "=t")
        if not f then return err end
        local _, msg = pcall(f, ...)
        return tostring(msg)
    end
    local function has(text, part, name) check(text:find(part, 1, true) ~= nil, name .. ": " .. text) end

    -- `require` and `package`
    for _, name in ipairs({ "string", "table", "math", "utf8", "coroutine", "os", "io", "debug" }) do
        check(require(name) == _G[name] and package.loaded[name] == _G[name], "require " .. name)
    end
    check(require("_G") == _G, "require _G")
    has(select(2, pcall(require, "no.such")), "module 'no.such' not found", "require without a module")

    -- `_ENV` and `global`
    check(load([[
        local function f(_ENV) return a + b end
        local sum = f({ a = 1, b = 2 })
        local _ENV <const> = { x = 11 }
        x = x + 1
        return sum + x
    ]])() == 15, "local _ENV")
    has(message("global x; y = 1"), "variable 'y'", "undeclared global")

    -- Names in messages
    has(message("local a = nil; return a.b"), "t:1: attempt to index a nil value (local 'a')", "local name")
    has(message("return zz.b"), "(global 'zz')", "global name")
    has(message("local t = {} ; return t.x.y"), "(field 'x')", "field name")
    has(message("local t = {} ; t:go()"), "(method 'go')", "method name")
    has(message("local u ; return (function() return u + 1 end)()"), "(upvalue 'u')", "upvalue name")
    has(message("return 1 .. {}"), "attempt to concatenate a table value", "concat message")
    has(message("return math.floor()"), "bad argument #1 to 'floor' (number expected, got no value)", "missing argument")
    has(message("return ('x'):rep({})"), "bad argument #1 to 'rep'", "argument of a method")
    has(message("return 2^53 | 1.5"), "number has no integer representation", "integer message")

    -- Compiler messages
    has(message("if x then"), "'end' expected near <eof>", "unfinished block")
    has(message("x x"), "syntax error near 'x'", "statement message")
    has(message("goto z"), "no visible label 'z'", "goto message")
    has(message("local x <const> = 1; x = 2"), "attempt to assign to const variable 'x'", "const message")
    has(message("return " .. ("("):rep(500)), "C stack overflow", "nesting")
    has(message("return '\\400'"), "decimal escape too large", "escape message")

    -- Numbers of values
    check(select("#", table.unpack({}, 1, 200)) == 200, "200 values")
    has(message("return table.unpack({}, 1, 1e8)"), "too many results to unpack", "unpack limit")

    -- string
    check(string.pack("<i4z", 7, "ab") == "\7\0\0\0ab\0" and string.unpack("<i4", "\7\0\0\0") == 7, "pack and unpack")
    check(string.packsize("<!8 i1 i8") == 16, "packsize")
    check(string.format("%q %5.1f %-4d| %a", "a\n", 2.25, 7, 1) == '"a\\\n"   2.2 7   | 0x1p+0', "format")
    check(("abc"):gsub("%w", { a = "1", b = true and "2" }) == "12c", "gsub with a table")
    check(#string.char(255, 0, 128) == 3 and ("\xff"):byte() == 255, "bytes that aren't UTF-8")
    check(load(string.dump(function() return 42 end, true))() == 42, "dump")

    -- os
    check(math.type(os.time()) == "integer" and os.time() > 1600000000, "os.time")
    check(os.time({ year = 2020, month = 14, day = -3, hour = 12 }) == os.time({ year = 2021, month = 1, day = 28, hour = 12 }), "os.time normalizes")
    check(os.date("!%Y-%m-%d %H:%M:%S", 86400) == "1970-01-02 00:00:00", "os.date")
    check(os.date("!*t", 0).yday == 1, "os.date table")
    check(type(os.clock()) == "number" and os.clock() >= 0, "os.clock")

    -- io
    local name = os.tmpname()
    local f = assert(io.open(name, "w"))
    check(f:write("12 0x1F\nline\n", "rest"):seek("cur") == 17, "write and seek")
    check(f:close() and io.type(f) == "closed file", "close")
    f = io.open(name)
    local a, b, c, d, e = f:read("n", "n", "l", "L", "a")
    check(a == 12 and b == 31 and c == "" and d == "line\n" and e == "rest", "read formats")
    f:close()
    local lines = {}
    for l in io.lines(name) do lines[#lines + 1] = l end
    check(#lines == 3 and lines[2] == "line", "io.lines")
    check(os.remove(name) and io.open(name) == nil, "os.remove")
    has(select(2, io.open("/no/such/file")), "No such file or directory", "io.open message")

    -- debug
    local info = debug.getinfo(1, "Sl")
    check(info.currentline > 0 and info.what == "main", "getinfo")
    do
        local first, second = 10, 20
        local names, i = {}, 1
        while debug.getlocal(1, i) do names[debug.getlocal(1, i)] = i; i = i + 1 end
        check(names.first and names.second and select(2, debug.getlocal(1, names.second)) == 20, "getlocal")
        debug.setlocal(1, names.first, 30)
        check(first == 30, "setlocal")
        local g = function() return second end
        check(debug.getupvalue(g, 1) == "second" and debug.setupvalue(g, 1, 5) == "second" and second == 5, "upvalues")
        has(debug.traceback("msg"), "msg\nstack traceback:\n", "traceback")
        local calls = 0
        debug.sethook(function() calls = calls + 1 end, "l")
        local z = 1
        z = 2
        debug.sethook()
        check(calls >= 3 and debug.gethook() == nil, "line hook")
    end
    check(debug.getmetatable("").__index == string, "getmetatable")

    do
        local calls = 0
        debug.sethook(function() calls = calls + 1 end, "c")
        local a = math.abs(-1)
        local b = type(a)
        debug.sethook()
        check(calls == 3, "hooks see calls of built-in functions")
    end
    check(select("#", string.byte("ab", 0)) == 0, "byte at 0")

    -- Closing variables
    local log = {}
    local function closer(id, err) return setmetatable({}, { __close = function(_, m) log[#log + 1] = id .. "=" .. tostring(m) if err then error(err, 0) end end }) end
    local ok, msg = pcall(function()
        local x <close> = closer("x")
        local y <close> = closer("y", "late")
        error("early", 0)
    end)
    check(not ok and msg == "late" and table.concat(log, " ") == "y=early x=late", "errors while closing")

    -- Coroutines
    local co = coroutine.create(function(...) for _, v in ipairs({ ... }) do coroutine.yield(v) end error("end", 0) end)
    check(select(2, coroutine.resume(co, 1)) == 1 and select(2, coroutine.resume(co)) == "end", "error in a coroutine")
    check(coroutine.close(coroutine.create(print)) == true, "close a coroutine that hasn't started")
    local sorted = coroutine.wrap(function() return pcall(table.sort, { 3, 2, 1 }, function(p, q) coroutine.yield() end) end)
    check(select(2, sorted()):find("attempt to yield across a C-call boundary", 1, true) ~= nil, "yield in a comparison")
    local meta = coroutine.wrap(function() return setmetatable({}, { __index = function(_, k) return coroutine.yield(k) end }).key end)
    check(meta() == "key" and meta(7) == 7, "yield in a metamethod")
end

print("ALL LUA 5.5 CONFORMANCE CHECKS PASSED:", passed)
