-- The game of `ships.blood`, written by hand.
local WIDTH, HEIGHT, STEP = 800.0, 600.0, 0.0078125

local function random(g, limit)
  g.seed = (g.seed * 1103515245 + 12345) % 2147483648
  return g.seed // 65536 % limit + 0.0
end

local function new_ship(g)
  local x = random(g, 800)
  local y = random(g, 600)
  local vx = random(g, 200) - 100.0
  local vy = random(g, 200) - 100.0
  return { x = x, y = y, vx = vx, vy = vy, size = 4.0 + random(g, 6), state = "flying", left = 0 }
end

local function move(s)
  s.x = s.x + s.vx * STEP
  s.y = s.y + s.vy * STEP
  if s.x < 0.0 and s.vx < 0.0 or s.x > WIDTH and s.vx > 0.0 then s.vx = -s.vx end
  if s.y < 0.0 and s.vy < 0.0 or s.y > HEIGHT and s.vy > 0.0 then s.vy = -s.vy end
end

local function touch(a, b)
  local dx, dy = a.x - b.x, a.y - b.y
  local far = a.size + b.size
  return dx * dx + dy * dy < far * far
end

local function collide(g)
  local ships = g.ships
  for i = 1, #ships do
    local a = ships[i]
    if a.state ~= "gone" then
      for j = i + 1, #ships do
        local b = ships[j]
        if b.state ~= "gone" and touch(a, b) then
          a.vx, b.vx = b.vx, a.vx
          a.vy, b.vy = b.vy, a.vy
          a.state = "hit"
          a.left = 20
          g.hits = g.hits + 1
        end
      end
    end
  end
end

local function frame(g)
  local ships = g.ships
  for i = 1, #ships do move(ships[i]) end
  collide(g)
  for i = 1, #ships do
    local s = ships[i]
    if s.state == "flying" then
      g.score = g.score + s.size
    elseif s.left > 0 then
      s.left = s.left - 1
    elseif s.state == "hit" then
      s.state = "gone"
      s.left = 30
    else
      ships[i] = new_ship(g)
    end
  end
end

local g = { ships = {}, seed = 7, hits = 0, score = 0.0 }
for i = 1, 60 do g.ships[i] = new_ship(g) end
for _ = 1, 600 do frame(g) end
local sum = 0.0
for _, s in ipairs(g.ships) do sum = sum + (s.x + s.y * 3.0) end
print(g.hits, g.score, sum)
