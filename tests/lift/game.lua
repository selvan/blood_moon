-- A small game loop, as a program for the analysis. Runs 120 frames for each second it is asked for.

local Vec = {}

function Vec.new(x, y)
  return { x = x, y = y }
end

function Vec.add(a, b)
  return Vec.new(a.x + b.x, a.y + b.y)
end

local Enemy = {}
Enemy.__index = Enemy

function Enemy.new(x, y)
  return setmetatable({ pos = Vec.new(x, y), speed = Vec.new(1, 0.5), hp = 100 }, Enemy)
end

function Enemy:update(dt)
  local step = { x = self.speed.x * dt, y = self.speed.y * dt }
  self.pos = Vec.add(self.pos, step)
  local wall = { left = 0, right = 640 }
  if self.pos.x < wall.left or self.pos.x > wall.right then
    self.speed.x = -self.speed.x
  end
end

local enemies = {}
for i = 1, 50 do
  enemies[i] = Enemy.new(i * 10, i * 5)
end

local drawn = 0

local function draw_box(x, y, color)
  drawn = drawn + x + y + color[1]
end

function update(dt)
  for _, e in ipairs(enemies) do
    e:update(dt)
  end
  table.sort(enemies, function(a, b) return a.pos.x < b.pos.x end)
end

function draw()
  for i, e in ipairs(enemies) do
    local corner = { x = e.pos.x - 8, y = e.pos.y - 8 }
    local label = "enemy " .. i
    draw_box(corner.x, corner.y, { 255, 64, 64 })
    if #label > 9 then drawn = drawn + 1 end
  end
end

local seconds = tonumber(arg and arg[1]) or 1
for _ = 1, seconds * 120 do
  update(1 / 120)
  draw()
end

local sum = 0
for _, e in ipairs(enemies) do sum = sum + e.pos.x + e.pos.y end
print(string.format("%.6f %.3f", sum, drawn))
