#!/usr/bin/env lua
-- Unusual functions for `moonbind package`. For tests/moonbind/lua.py.
local utils = require("parts.utils")
local again = require "parts.utils"
assert(utils == again)

--[[ Not about a function ]]

--- Adds one.
---
--- Costs $5 or ${five}, "quoted" and \ back.
---@param x number the value, with text
---@return number sum, and more text
local function plus(x) return x + 1 end

local M = {
    --- Inside the table
    ---@param a boolean
    ---@return boolean
    inside = function(a) return not a end,
    plus = plus,
    count = 5,
    ["with blank"] = function() end,
}

---@param match string
---@param self integer
---@return string
M.r = function(match, self, _) return match .. self end

---@param lua integer
---@param f integer
---@param r integer
---@param scripts integer
---@param T1 integer
---@param R integer
function M.scripts(lua, f, r, scripts, T1, R, unknown) return lua + f + r + scripts + T1 + R + #unknown end

---@param a? integer
---@param b integer|nil
---@param c string?
---@param d nil|number
---@return integer?, string? text
---@return number|nil
function M.maybe(a, b, c, d) return a or b, c, d end

---@param first? integer
---@param last integer
---@return integer
function M.gap(first, last) return (first or 0) + last end

---@param list table<string, string>
---@param who Player
---@param nmae string
---@return Player
function M.unknown(list, who, name) return list .. who .. name end

---@return string, Player
function M.half() return "a", 2 end

---@param x integer

function M.apart(x) return x end

function M.match(x) return x end
function M.std(str) return str end
function M.str(self) return self end
function M.R(moonbind_run) return moonbind_run end
function M.fn(i64) return i64 end
function M.UPPER(_) return _ end
function M.nested() local f = function() return 1 end end
function M.early(x) while x do if x == 1 then return "one" end x = nil end end
function M.text() return "$ ${x} \" \\ \n\t\0 ü 🌙 $$" end
function M.shout(s) return utils.shout(s) end
---@return string
function M.where() error("here") end
---@return string
function M.utils_where() return utils.fail() end

function M:method() end
function M.dots(...) end
function M.main() end
function M.Option(self) return self end
function M.moonbind_run() end
M.sub = {}
function M.sub.f() end
M.max = math.max
if M then function M.hidden() end end

return setmetatable(M, { __name = "odd" })
