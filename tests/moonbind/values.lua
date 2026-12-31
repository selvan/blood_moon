-- Every kind of value, right and wrong. The part after `--- native` prints what native.blood prints, too.
local values = require("blood/values")
local Vec2 = require("blood/values/Vec2")
assert(Vec2 == values.Vec2)

local function fails(want, f, ...)
    local ok, err = pcall(f, ...)
    assert(not ok, "worked, but wanted: " .. want)
    assert(tostring(err):find(want, 1, true), tostring(err) .. " / wanted: " .. want)
end

-- Numbers: the first and last of each type, and the ones next to them.
for _, t in ipairs {
    { "i8", -128, 127 }, { "i16", -32768, 32767 }, { "i32", -2 ^ 31 | 0, 2 ^ 31 - 1 | 0 }, { "u8", 0, 255 }, { "u16", 0, 65535 }, { "u32", 0, 2 ^ 32 - 1 | 0 },
} do
    local name, least, most = table.unpack(t)
    local f = values[name .. "s"]
    assert(f(least) == least and f(most) == most and math.type(f(most)) == "integer")
    fails("doesn't fit " .. name, f, least - 1)
    fails("doesn't fit " .. name, f, most + 1)
    fails("doesn't fit " .. name, f, math.mininteger)
end
assert(values.i64s(math.mininteger) == math.mininteger and values.i64s(math.maxinteger) == math.maxinteger)
assert(values.u64s(math.maxinteger) == math.maxinteger and values.u64s(0) == 0)
assert(values.five() == 5 and values.five("more") == 5 and values.hello() == "hello")
fails("-1 doesn't fit u64", values.u64s, -1)
fails("18446744073709551615 is too large for Lua", values.largest)
fails("no integer representation", values.u64s, 1.5)
fails("no integer representation", values.i64s, 1e300)
fails("no integer representation", values.i64s, 0 / 0)
fails("number expected, got nil", values.i64s, nil)
fails("number expected, got no value", values.i64s)
fails("number expected, got table", values.f64s, {})
fails("number expected, got string", values.f64s, "x")
fails("number expected, got boolean", values.u8s, true)
fails("bad argument #2 to", values.add_i8, 1)
assert(values.i64s(3.0) == 3 and values.i64s("0x10") == 16 and values.f64s(" 2.5 ") == 2.5)
assert(values.f64s(1) == 1.0 and math.type(values.f64s(1)) == "float")
assert(values.f64s(math.huge) == math.huge and values.f64s(-math.huge) == -math.huge)
local nan = values.f64s(0 / 0)
assert(nan ~= nan and 1 / values.f64s(-0.0) == -math.huge)
assert(values.f32s(0.1) ~= 0.1 and math.abs(values.f32s(0.1) - 0.1) < 1e-8 and values.f32s(math.huge) == math.huge)
fails("doesn't fit f32", values.f32s, 1e39)
fails("doesn't fit f32", values.f32s, -1e300)

-- `bool` and text
assert(values["not"](true) == false and values["not"](false) == true)
fails("boolean expected, got nil", values["not"], nil)
fails("boolean expected, got number", values["not"], 1)
assert(values.twice("") == "" and values.twice("ä€😀") == "ä€😀ä€😀" and values.twice("a\0b") == "a\0ba\0b" and values.twice(12) == "1212")
assert(values.bytes(("x"):rep(1000000)) == 1000000 and values.twice(("ab"):rep(50)) == ("ab"):rep(100))
fails("not UTF-8", values.twice, "a\xff")
fails("not UTF-8", values.twice, "\xed\xa0\x80")
fails("string expected, got table", values.twice, {})
assert(values.tail("ä|b€") == "b€" and values.tail("") == "")

-- Option
assert(values.next(1) == 2 and values.next(nil) == nil and values.next() == nil)
fails("number expected, got table", values.next, {})
assert(values.first_word("one two") == "one" and values.first_word("one") == nil)
assert(select("#", values.next(nil)) == 1)

-- Enums
assert(values.turn("Left") == "Right" and values.turn("Move") == "Move")
fails("'Up' is no values.Side (Left, Move, Right)", values.turn, "Up")
fails("string expected, got nil", values.turn, nil)
assert(values.maybe_turn(nil) == nil and values.maybe_turn("Right") == "Left")

-- Structs
local v = Vec2.new(3, 4)
assert(v.x == 3.0 and v.y == 4.0 and v:length() == 5.0 and Vec2.length({ x = 6, y = 8 }) == 10.0)
v:scale(2)
assert(v.x == 6.0 and v.y == 8.0)
v.x = "9"
assert(v:plus(v).x == 18.0 and v:plus(v):plus(v).y == 24.0)
local plain = { x = 1, y = 2, other = "kept" }
Vec2.scale(plain, 3)
assert(plain.x == 3.0 and plain.y == 6.0 and plain.other == "kept")
local a, b = Vec2.new(1, 2), Vec2.new(3, 4)
assert(a:swap(b) == true and a.x == 3.0 and b.y == 2.0)
fails("table for values.Vec2 expected, got number", Vec2.length, 1)
fails("table for values.Vec2 expected, got no value", Vec2.length)
fails("field 'y': number expected, got nil", Vec2.length, { x = 1 })
fails("field 'x': number expected, got table", Vec2.length, { x = {}, y = 1 })
fails("field 'x': number expected, got nil", Vec2.length, setmetatable({}, { __index = { x = 1, y = 1 } }))
fails("calling 'length' on bad self", function() v.x = nil; v:length() end)
local u = values.unit(5)
assert(u.at.y == 2.0 and u.side == "Move" and u.type == 7 and u.big == 5 and u.next == nil and u.on == true)
assert(u.at:length() == Vec2.new(1, 2):length())
assert(u:step() == 5 and u.at.x == 2.0 and u.next.x == 2.0)
assert(u:step() == 5 and u.next == nil)
u.on = false
local r, err = u:step()
assert(r == nil and err == "Move" and u.at.x == 4.0, "changes before a failure count, too")
u.at.x = "far"
fails("field 'at': field 'x': number expected, got string", u.step, u)
u.at.x, u.type = 1, 256
fails("field 'type': 256 doesn't fit u8", u.step, u)
fails("doesn't fit u64", values.unit, -1)
assert(next(values.nothing({})) == nil and type(values.nothing({ x = 1 })) == "table")
fails("table for values.Nothing expected", values.nothing, nil)
assert(values.same(Vec2.new(1, 2)):length() == Vec2.new(1, 2):length())
assert(values.maybe_vec(nil) == nil and values.maybe_vec({ x = 1, y = 1 }):length() > 1)
fails("table for values.Vec2 expected, got boolean", values.maybe_vec, false)

-- Keywords
assert(values.match(7, 2) == 3 and values["end"](1, 2, 3, 4, 5) == 15)

-- Failures
local function failure(n)
    local r, err, more = values.fail_as(n)
    assert(r == nil and err ~= nil and more == nil)
    return err
end
assert(values.fail_as(9) == 9 and select("#", values.fail_as(9)) == 1)
assert(failure(1) == "Left")
local e = failure(2)
assert(e.least == -1 and e.most == 5 and e.name == "n")
assert(failure(3).kind == "Empty" and next(failure(3), "kind") == nil)
e = failure(4)
assert(e.kind == "Number" and e.at == 3 and e.text == "x" and e.side == "Right")
e = failure(5)
assert(e.kind == "List" and e.items == nil and e.count == 1)
assert(failure(6) == "values.Silent or values.Gone" and failure(7) == failure(6))
fails("too large for Lua", values.fail_as, 8)
assert(values.part("abc") == "ab" and select(2, values.part("a")).size == 1)
assert(values.part_or_none("a b") == "a" and values.part_or_none("a") == nil and select(2, values.part_or_none("")).size == 0)
local _, printed = values.print_failure(0)
assert(printed:find("Printable") and printed:find("5"), printed)
assert(select("#", values.print_failure(1)) == 1 and values.print_failure(1) == nil and values.print_failure(2) == 2)
assert(values.only(1) == true and select(2, values.only(0)) == "values.Gone")
assert(values.std_failure("12") == 12 and select(2, values.std_failure("x")) ~= nil)

-- Conditions
assert(values.below(99, "ab") == 99)
fails("values.below requires n < 100 && s.len() > 1", values.below, 100, "ab")
fails("values.below requires", values.below, 1, "a")
fails("values.match requires", values.match, 1, 0)

-- Inside
assert(values.inner.std_option("a") == "a" and values.inner.deep(4) == 8 and require("blood/values/inner") == values.inner and values.inner.deep_side("Left"))

-- They work where host calls don't.
local list = { 3, 1, 2 }
table.sort(list, function(x, y) return values.f64s(x) < values.f64s(y) end)
assert(list[1] == 1 and ("abc"):gsub("b", function(s) return values.twice(s) end) == "abbc")
assert(mem.scope(function() return values.u8s(5) end) == 5)

--- native
local function bits(x) return ("%016x"):format(string.unpack("<i8", string.pack("<d", x))) end
for i = 0, 299 do
    local x = i * 0.37 - 50.5
    local p = Vec2.new(x, i / 7)
    p:scale(x)
    local parts = {
        bits(values.wave(x, values.f32s(x / 3))), bits(values.f32s(x)), values.mix(i * 1234567, i - 150), bits(p:plus(p):length()),
        values.twice("ä" .. i), values.turn(i % 2 == 0 and "Left" or "Right"), tostring(values.first_word(i % 3 == 0 and "a b" or "a")),
        tostring((values.std_failure(i % 5 == 0 and "-" or "18" .. i))),
    }
    print(table.concat(parts, " "))
end
