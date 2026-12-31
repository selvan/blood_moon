-- Blood's own std.json, which wasn't written for Lua. native_json does the same in Blood and must print the same.
local json = require("blood/std/json")
local Value, Writer = json.Value, json.Writer

local function describe(text)
    local v, err = Value.parse(text)
    if not v then return "bad at " .. err.at .. ": " .. err.expected end
    return v:kind() .. " " .. v:len() .. " " .. v:encode()
end
for _, text in ipairs { "null", "[1, 2.50, -3e2]", '{"a": {"b": [true, false]}, "c": "\\u00e4\\n"}', "[1,", "{]", "", '"\\ud800"', "12345678901234567890", "[[[]]]", "tru" } do
    print(describe(text))
end

local w = Writer.new()
w:begin_array()
for i = 1, 1000 do
    w:begin_object()
    w:field_i64("id", i)
    w:field_str("name", "item \"" .. i .. "\" ä")
    w:field_f64("half", i / 2)
    w:key("tags")
    w:begin_array()
    for k = 1, i % 4 do w:str("t" .. k) end
    w:end_array()
    w:end_object()
end
w:end_array()
local text = w:finish()
print(#text, text:sub(1, 200))
local all = Value.parse(text)
local sum, tags = 0.0, 0
for i = 0, all:len() - 1 do
    local item = all:at(i)
    sum = sum + item:get("half"):as_f64()
    tags = tags + item:get_view("tags"):len()
end
print(all:len(), sum, tags, all:encode() == text)
print(all:get("x"), all:at_view(5000), all:at(3):get("name"):as_str(), all:at(3):get("id"):as_i64(), all:at(3):get("id"):as_str())
