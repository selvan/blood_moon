-- A stand-in for a game engine: each function writes a line that says how it was called.
--   lua engine.lua SCRIPT.lua
-- What a layer in engine.blood writes natively is the same.
local function say(...)
  local parts = { ... }
  for i = 1, select("#", ...) do parts[i] = tostring(parts[i]) end
  io.write(table.concat(parts, " "), "\n")
end

local graphics = {}

-- What a function without a result returns must not matter.
function graphics.circle(...) say("circle", ...) return "circle", 1, 2 end
function graphics.numbers(...) say("numbers", ...) return false end
function graphics.data(s, m, p, xs) say("data", s.name, s.x, #s.hits, m, p[1], p[2], #xs, xs[1]) return s end
function graphics.shape(s)
  if s.tag == "Dot" then say("shape Dot") elseif s.r then say("shape", s.tag, s.r) else say("shape", s.tag, s[1], s[2]) end
end
function graphics.maybe(a, b) say("maybe", a, b) return a, b end
function graphics.drawLine(n) say("drawLine", n) return n, n end
-- Whole numbers of the other kind, and results that nobody asked for.
function graphics.size() say("size") return 800, 600.5, "more" end
function graphics.echo(n) say("echo", n) return n + 0.0, "more" end
function graphics.echo_float(n) say("echo_float", n) return n, 3 end
function graphics.small(n) say("small", n) return n end
function graphics.signed(n) say("signed", n) return n + 0.0 end
function graphics.wide(n) say("wide", n) return n end
function graphics.even(n) say("even", n) return n % 2 == 0 end
function graphics.word(n) say("word", n) return n == 0 and "" or "w\u{e9}" .. n end
function graphics.at(n) say("at", n) if n <= 2 then return n end end
function graphics.known(n) say("known", n) if n <= 2 then return n == 1 end end
function graphics.many(n) say("many", n) return n, n <= 2 and "t" .. n or nil, n == 1, n / 2 end
function graphics.getSize(n) say("getSize", n) return n * 2 end

-- Images are objects with methods. There is one for each length of a name.
local images = {}
local image = {}
image.__index = image
local made = {}
local function image_of(id)
  made[id] = made[id] or setmetatable({ id = id }, image)
  return made[id]
end

function images.load(path) say("load", path) if path == "none" then error("no image none", 0) end return image_of(#path) end
function images.find(path) say("find", path) if path ~= "none" then return image_of(#path) end end
function images.first() say("first") return image_of(1) end
function images.same(a, b) say("same") return a == b end
function images.check(n) say("check", n) if n > 1 then error("too large: " .. n, 0) end return "junk" end
function images.maybe(n) say("maybe", n) if n > 2 then error("nothing", 0) end if n <= 1 then return n end end
function images.broken(n)
  say("broken", n)
  if n == 1 then error() end
  if n == 2 then error(setmetatable({}, { __tostring = function() return "an object" end })) end
  if n == 3 then error("a\xffb", 0) end
  error(12)
end
function image:width() say("width", self.id) return self.id * 2 end
function image:draw(x, y) say("draw", self.id, x, y) return self end
function image:size() say("size", self.id) return self.id, self.id > 3 and "big" or nil end
function image:save(path) say("save", self.id, path) if path == "" then error("no path", 0) end return path end
function image:getPart(n) say("getPart", self.id, n) if n < 0 then error("bad part", 0) end return image_of(n) end
function image:bounds(n) say("bounds", self.id, n) if n < 0 then error("bad bounds", 0) end return n, n <= 1 and 0.5 or nil end

-- For the random programs of run.py.
local probe = {}
function probe.echo(n) say("echo", n) return n + 0.0, "more" end
function probe.flip(b) say("flip", b) return not b end
function probe.pair(n) say("pair", n) return n, n > 3 end
function probe.maybe(n) say("maybe", n) if n % 2 ~= 0 then return n end end
function probe.risky(n) say("risky", n) if n % 3 == 0 then error("bad " .. n, 0) end return n end
function probe.risky_note(n) say("risky_note", n) if n % 4 == 0 then error(setmetatable({}, { __tostring = function() return "a table" end })) end return n end
function probe.seen(v, n) say("seen", v.a, v.b, n) return v end
function probe.sum(l, n) say("sum", #l, l[#l], n) return #l + n end
function probe.handle(n) say("handle", n) return image_of(n) end
function image:number(n) say("number", self.id, n) return self.id + n end

engine = { graphics = graphics, images = images, probe = probe, a1 = { r1 = function(a, b) return a + b end } }
package.preload["engine.words-2"] = function()
  return {
    join = function(a, b) say("join", a, b) return a .. "+" .. b end,
    note = function(a) say("note", a) return a end,
  }
end

-- Functions that return something else than their service says.
engine.wrong = {
  text_for_number = function() return "3" end,
  nothing = function() end,
  half = function() return 2.5 end,
  large = function() return 256 end,
  negative = function() return -1 end,
  number_for_bool = function() return 1 end,
  number_for_text = function() return 7 end,
  bytes = function() return "\xff" end,
  second = function() return 1, "x" end,
  in_option = function() return {} end,
  endless = function() return 1 / 0 end,
  no_value = function() end,
  caught = function() return "x" end,
  fails = function() error("engine broke", 0) end,
}

local script = arg[1]
arg = { [0] = script }
local made = dofile(script)
-- A script without `main` returns its functions. Each is called, and must give an error.
if type(made) == "table" then
  for name, f in pairs(made) do
    local _, why = pcall(f)
    print(name, why)
  end
end
