-- What a program can do that was built with --allow, and what it can't without. PORT, FOLDER and ALLOWED come first.
local outside = require("blood/outside")
assert(outside.double(4) == 8)
assert(outside.now == nil and outside.home == nil, "never")
local file = FOLDER .. "/text"
assert((outside.read ~= nil) == (ALLOWED:find("fs") ~= nil))
assert((outside.ask ~= nil) == (ALLOWED:find("net") ~= nil))
assert((outside.both ~= nil) == (ALLOWED == "fs,net"))
if outside.read then
    assert(outside.write(file, "one\ntwo\nthree") == true)
    assert(outside.read(file) == "one\ntwo\nthree" and outside.size(file) == 13)
    local none, err = outside.read(FOLDER .. "/nothing")
    assert(none == nil and err.path == FOLDER .. "/nothing" and err.kind == "No such file or directory", "a missing file is a failure, not an error")
    local seen = {}
    assert(outside.lines(file, function(line) seen[#seen + 1] = line .. outside.size(file); return line ~= "two" end) == 2)
    assert(table.concat(seen, " ") == "one13 two13")
    local mine = {}
    assert(select(2, pcall(outside.lines, file, function() error(mine) end)) == mine)
    assert(not pcall(outside.read, {}))
    -- Other tasks go on.
    task.scope(function(scope) for i = 1, 5 do scope:spawn(function() assert(outside.size(file) == 13) end) end end)
end
if outside.ask then
    assert(outside.ask(PORT, "hello") == "HELLO")
    assert(outside.ask(1, "x") == nil)
end
if outside.both then assert(outside.both(PORT, file) == "ONE\nTWO\nTHREE") end
print("ok")
