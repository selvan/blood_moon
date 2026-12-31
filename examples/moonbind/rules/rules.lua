-- Rules of a game, which the Blood program in src/main.blood calls.
local rules = {}

--- Someone who plays.
---@class Player
---@field name string
---@field hp integer points left
---@field max integer
---@field title? string

---@param name string
---@param max? integer 100 if there is none
---@return Player
function rules.new_player(name, max)
    return { name = name, hp = max or 100, max = max or 100 }
end

--- The player after a hit, or after a rest if `points` is left out.
---@param p Player
---@param points? integer
---@return Player
function rules.hit(p, points)
    if points and points < 0 then error(p.name .. " can't take " .. points .. " points") end
    p.hp = points and math.max(p.hp - points, 0) or p.max
    return p
end

--- One line for each player, the lowest score first.
---@param names string[]
---@param scores integer[]
---@return string[]
function rules.ranking(names, scores)
    local order, lines = {}, {}
    for i = 1, #names do order[i] = i end
    table.sort(order, function(a, b) return scores[a] < scores[b] end)
    for i, k in ipairs(order) do lines[i] = names[k] .. ": " .. scores[k] end
    return lines
end

return rules
