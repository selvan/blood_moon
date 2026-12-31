-- Prices and discounts of a shop. The Blood program in src/main.blood calls this script, and the script uses Blood's `std.json`.
local json = require("blood/std/json")
local orders = {}

local prices = { apple = 0.5, bread = 3.2, cheese = 7.9 }

--- An order with one kind of goods, as the shop's website sends it.
---@class Order
---@field item string
---@field count integer
---@field code? string

---@param text string
---@return Order
function orders.read(text)
    local v = json.Value.parse(text)
    if not v then error("this is no JSON: " .. text, 0) end
    local item, count, code = v:get("item"), v:get("count"), v:get("code")
    if not (item and count) then error("an order needs `item` and `count`", 0) end
    return { item = item:as_str(), count = count:as_i64(), code = code and code:as_str() }
end

--- What the order costs.
---@param o Order
---@return number
function orders.total(o)
    local price = prices[o.item] or error("no price for " .. o.item, 0)
    local sum = price * o.count
    if o.count >= 10 then sum = sum * 0.9 end
    if o.code == "SPRING" then sum = sum - 1 end
    return math.max(sum, 0)
end

return orders
