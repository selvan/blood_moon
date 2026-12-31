-- Lists and structs for `moonbind package`. For tests/moonbind/lua.py.
require("parts.items")
local M = {}

---@class Thing
---@field name string
---@field weight? number

--- Someone who plays.
---@class Player: Thing
---@field name string what others see
---@field hp integer
---@field items Item[]
---@field best Item|nil
---@field match boolean a name that Blood uses itself
---@field bag table<string, integer>
---@field [integer] any
---@field hidden? string
local Player = { hp = 100, match = false, items = {} }
Player.__index = Player
---@class my.node
---@field v integer
---@field kids my.node[]

---@class Bare

---@param name string
---@return Player
function M.player(name) return setmetatable({ name = name }, Player) end
---@return Bare
function M.none() return { 1 } end

---@param p Player
---@return Player
function M.hit(p) p.hp = p.hp - 10; p.items[#p.items + 1] = { name = "stone", tags = { "grey", "hard" } }; p.best = p.items[1]; return p end
---@param p Player
---@return string
function M.keys(p) local t = {}; for k, v in pairs(p) do t[#t + 1] = k .. ":" .. type(v) end; table.sort(t); return table.concat(t, " ") end
---@param xs number[]
---@return number sum
---@return integer[] sizes
function M.sum(xs) local s = 0; for _, x in ipairs(xs) do s = s + x end; return s, { #xs, #xs * 2 } end
---@param rows string[][]
---@param more? string[]
---@return string[][]
function M.rows(rows, more) rows[#rows + 1] = more; return rows end
---@param n my.node
---@return my.node
function M.grow(n) n.kids[#n.kids + 1] = { v = n.v + 1, kids = {} }; return n end
---@param n integer
---@return my.node
function M.deep(n) local t = { v = 0, kids = {} }; for i = 1, n - 1 do t = { v = i, kids = { t } } end; return t end
---@param how integer
---@return Player
function M.wrong(how)
    local p = { name = "x", hp = 1, items = {}, match = true }
    if how == 1 then return 5 end
    if how == 2 then p.hp = nil end
    if how == 3 then p.items = { { name = "a", tags = {} }, { name = 1, tags = { true } } } end
    if how == 4 then p.items = { name = "not a list" } end
    if how == 5 then p.items = "text" end
    if how == 6 then p.hidden = {} end
    if how == 7 then return setmetatable({}, { __index = function() error("runs") end }) end
    if how == 8 then local loop = {}; loop.__index = loop; return setmetatable(loop, loop) end
    return p
end
---@return my.node
function M.round() local n = { v = 1 }; n.kids = { n }; return n end
---@param how integer
---@return integer[]
function M.holes(how)
    if how == 1 then return { 1, nil, 3 } end
    if how == 2 then return { 1, 2, [5] = 5 } end
    if how == 3 then return { [0] = 0, 1 } end
    local t = { 1, 2, 3, n = 3 }
    if how == 4 then t[2] = nil end
    if how == 5 then t[3] = nil end
    if how == 6 then t[1], t[2], t[3] = nil, nil, nil end
    return t
end

-- Without comments
function M.same(x) return x end
function M.count(x) return #x end
return M
