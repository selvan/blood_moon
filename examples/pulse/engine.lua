-- Stands in for a game engine: it writes what it is asked to draw.
--   lua engine.lua stars.lua
local function round(x) return math.floor(x + 0.5) end

local image = {}
image.__index = image
function image:width() return 32 end

engine = {
  graphics = {
    size = function() return 800, 220 end,
    circle = function(mode, x, y, radius) print("  circle " .. mode .. " " .. round(x) .. " " .. round(y) .. " " .. round(radius)) end,
    print = function(text) print("  print " .. text) end,
    draw = function(picture, x, y) print("  image " .. picture.id .. " " .. round(x) .. " " .. round(y)) end,
  },
  images = { load = function(path) return setmetatable({ id = 1, path = path }, image) end },
  keyboard = { isDown = function(key) return key == "right" end },
  sound = { play = function(name) print("  sound " .. name) end },
}

local stars = dofile(arg[1])
local game = stars.start(7)
for frame = 1, 60 do
  stars.update(game, 1 / 30)
  if frame % 10 == 0 then
    print("frame " .. frame)
    stars.draw(game)
  end
end
