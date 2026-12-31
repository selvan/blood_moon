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

engine = { graphics = graphics }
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
