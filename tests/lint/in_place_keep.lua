-- Nothing in here may change, not even with --in-place: the file shows that something else can have the old table, or that
-- it can have other fields.
local kept = {}
local function keep(t) kept[#kept + 1] = t end
local o = {
  stored = { x = 1, y = 2 }, given = { x = 1, y = 2 }, compared = { x = 1, y = 2 }, returned = { x = 1, y = 2 },
  wide = { x = 1, y = 2, z = 3 }, meta = setmetatable({ x = 1, y = 2 }, {}), unread = { x = 1, y = 2 },
  called = { x = 1, y = 2 }, late = { x = 1, y = 2 }, looped = { x = 1, y = 2 }, replaced = { x = 1, y = 2 }, odd = { x = 1, y = 2 }, walked = { x = 1, y = 2 },
}
local copy = { was = o.stored }
local function get() return o.returned end
local first = get()
local compared = o.compared
local function step(t) o.called = { x = 9, y = 9 } return t end
local function replace()
  for _ = 1, 2 do o.replaced = { x = o.replaced.x + 1, y = o.replaced.y } end
  return 50
end
-- All enemies start with the same table.
local Enemy = { place = { x = 1, y = 2 } }
Enemy.__index = Enemy
Enemy.size = { x = 1, y = 2 }
function Enemy:update()
  self.place = { x = self.place.x + 1, y = self.place.y }
  self.size = { x = self.size.x + 1, y = self.size.y }
end
local enemies = { setmetatable({}, Enemy), setmetatable({}, Enemy) }
for i = 1, 4 do enemies[i % 2 + 1]:update() end
print(enemies[1].place.x, enemies[2].size.x, Enemy.place.x, Enemy.size.x)
o.odd = { x = 1, y = 2, z = 3 }
for i = 1, 3 do
  o.odd = { x = o.odd.x + 1, y = o.odd.y }
  o.stored = { x = o.stored.x + 1, y = o.stored.y }
  keep(o.given)
  o.given = { x = o.given.x + 1, y = o.given.y }
  o.compared = { x = o.compared.x + 1, y = o.compared.y }
  print(o.compared == compared)
  o.returned = { x = o.returned.x + 1, y = o.returned.y }
  o.wide = { x = o.wide.x + 1, y = o.wide.y }
  o.meta = { x = o.meta.x + 1, y = o.meta.y }
  -- Nothing shows that there is an old one.
  o.unread = { x = i, y = 3 }
  o.called = { x = step(o.called.x), y = o.called.y }
  -- The old one is read after that.
  local a = o.late
  o.late = { x = a.x + 1, y = a.y }
  print(a.x, o.late.x)
  for k, v in pairs(o.walked) do
    print(#k, v > 0)
    o.walked = { x = o.walked.x + 1, y = o.walked.y }
  end
  -- The old table gets the new value.
  o.replaced.x = replace()
  print(o.replaced.x)
end
local last
for i = 1, 3 do
  local now = o.looped
  if last then print(last.x) end
  last = now
  o.looped = { x = now.x + 1, y = now.y }
end
print(copy.was.x, o.odd.z, o.stored.x, kept[1].x, kept[2].x, first.x, o.returned.x, o.wide.z, getmetatable(o.meta), o.unread.x, o.called.x)
