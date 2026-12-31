-- A Lua script that Blood calls. For tests/moonbind/lua.py.
local rules = {}
local calls = 0

---@param base number
---@param level integer
---@return number
function rules.damage(base, level) calls = calls + 1; return base * level end

---@return integer
function rules.calls() return calls end

---@param name string
---@param title? string
---@return string
---@return integer
function rules.greeting(name, title)
    local s = "Hello " .. (title and title .. " " or "") .. name
    return s, #s
end

---@param n integer
---@return integer
function rules.wrong(n) return n == 0 and "text" or n end

-- Without comments
function rules.greet(name) return "Hello " .. name end
function rules.same(x) return x end
function rules.log(text) print("log", text) end
function rules.fail(how)
    if how == 1 then error("stop") end
    if how == 2 then error("plain", 0) end
    if how == 3 then error({ code = 1 }) end
    if how == 4 then error(setmetatable({}, { __tostring = function() return "own text" end })) end
    if how == 5 then return how.x.y end
    if how == 6 then return rules.fail(6) + 1 end
    if how == 7 then coroutine.yield(1) end
    if how == 8 then local t <close> = setmetatable({}, { __close = function() calls = -1 end }); error("closed") end
    return "fine"
end
function rules.tasks(n)
    local sum = 0
    task.scope(function(s) for i = 1, n do s:spawn(function() task.yield(); sum = sum + i end) end end)
    local co = coroutine.wrap(function() for i = 1, n do coroutine.yield(i) end end)
    for _ = 1, n do sum = sum + co() end
    return sum
end
function rules.garbage(n) local t = {}; for i = 1, n do t[i] = { i } end; return #t end
function rules.remove() rules.greet = nil end

return rules
