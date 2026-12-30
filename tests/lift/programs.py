"""Random Lua programs for `bloodmoon decompile`."""
import random
def program(seed, size=30):
    """A random program without `and`/`or` as values and without `goto`. It prints what it does and always ends."""
    r = random.Random(seed); names = "a b c d e x y z i k v n t s f g self".split(); deep = [0]
    out = []
    def w(d, s): out.append('  ' * d + s)
    class C:  # what is in scope
        def __init__(s, vs, loop, func, va): s.vs, s.loop, s.func, s.va = vs, loop, func, va
        def sub(s, loop=None): return C(list(s.vs), s.loop if loop is None else loop, s.func, s.va)
    def name(): return r.choice(names) if r.random() < .8 else '_%d' % r.randrange(9)
    def num(): return r.choice(['0', '1', '2', '3', '-1', '7', '255', '256', '1.5', '-0.0', '1e999', '0x7fffffffffffffff', 'math.mininteger', '300', '70000', '0.1', '2^53', '1e15', '-127', '128'])
    def st(): return r.choice(['"a"', '"b"', '"x y"', "'\\0\\1\\n'", '"\\xff\\200"', '"\\u{20ac}"', '"end"', '""', '"10"', '"0x10"', '"' + 'long ' * 12 + '"', '"a\\\\\\"b"', '"\\r\\t\\27[0m"'])
    def atom(c):
        k = r.random()
        if k < .5 and c.vs: return r.choice(c.vs)
        if k < .7: return num()
        if k < .8: return st()
        return r.choice(['nil', 'true', 'false', 'G', 'H', 'T.x', 'T[1]', 'T.y'])
    def ex(c, d=0):
        k = r.random()
        if d > 2 or k < .3: return atom(c)
        e = lambda: ex(c, d + 1)
        if k < .5: return '(%s %s %s)' % (e(), r.choice(['+', '-', '*', '/', '//', '%', '^', '..', '&', '|', '~', '<<', '>>']), e())
        if k < .56: return '%s(%s)' % (r.choice(['-', '#', '~', '- -', '-']), e())
        if k < .58: return '(not %s)' % atom(c)
        if k < .75: return 'F(%s)' % ', '.join(e() for _ in range(r.randrange(4)))
        if k < .8: return 'M:m(%s)' % ', '.join(e() for _ in range(r.randrange(3)))
        if k < .85: return '(T)[%s]' % e()
        if k < .92: return table(c, d + 1)
        if k < .94 and c.va: return r.choice(['...', '(...)', 'select("#", ...)', '({...})[1]'])
        if k < .97 and deep[0] < 2: return '(%s)' % func(c, d + 1)
        return '(%s)' % e()
    def table(c, d):
        fs = []
        for _ in range(r.choice([0, 1, 2, 3, 5])):
            k = r.random(); v = ex(c, d + 1)
            fs.append(v if k < .5 else 'x = ' + v if k < .65 else '%s = %s' % (r.choice(names), v) if k < .8 else '["end"] = ' + v if k < .85 else '[%d] = %s' % (r.randrange(5), v) if k < .95 else '[F(%s, 1)] = %s' % (atom(c), v))
        if r.random() < .15: fs.append(r.choice(['F(1, 2)', 'R(4)', 'R(0)'] + (['...'] if c.va else [])))
        return '{ ' + r.choice([', ', '; ']).join(fs) + ' }'
    def func(c, d):
        ps = r.sample(names, r.randrange(4)); va = r.random() < .3
        n = C(c.vs[-30:] + ps, False, True, va); save = out[:]; del out[:]; deep[0] += 1
        block(n, 0, r.randrange(1, 4), 2 if r.random() < .3 else 4)
        if r.random() < .6: w(0, 'return ' + ', '.join(ex(n, 2) for _ in range(r.randrange(4))))
        s = ' '.join(out); out[:] = save; deep[0] -= 1
        return 'function(%s) %s end' % (', '.join(ps + ['...'] * va), s)
    def cond(c, d=0):
        k = r.random(); e = lambda: ex(c, 2)
        if d > 2 or k < .5: return r.choice(['%s == %s', '%s ~= %s', 'L(%s, %s)', '%s == %s']) % (e(), e()) if r.random() < .7 else r.choice(['N(%s) < N(%s)', 'N(%s) >= %s', 'N(%s) > %s', '%s <= N(%s)', '%s < N(%s)', '%s > N(%s)']) .replace('N(%s)', 'N(' + e().replace('%', '%%') + ')').replace('%s', str(r.randrange(-3, 300))).replace('%%', '%')
        if k < .6: return 'not (%s)' % cond(c, d + 1)
        if k < .7: return r.choice(['not ', '']) + atom(c)
        return '(%s %s %s)' % (cond(c, d + 1), r.choice(['and', 'or']), cond(c, d + 1))
    def block(c, d, n, depth=0):
        for _ in range(n):
            if c.func and r.random() < .3: w(d, 'S()')
            stmt(c, d, depth)
    def stmt(c, d, depth):
        k = r.random()
        if len(c.vs) > 60: k = max(k, .4)
        if k < .2:
            ns = [name() for _ in range(r.choice([1, 1, 1, 2, 3]))]
            es = [ex(c) for _ in range(r.choice([0, 1, 1, len(ns), len(ns)]))]
            at = r.choice(['', '', '', ' <const>']) if es and len(ns) == 1 else ''
            w(d, 'local ' + ', '.join(ns) + at + (' = ' + ', '.join(es) if es else '')); 
            if at: c.vs = [v for v in c.vs if v not in ns]; w(d, 'out(%s)' % ns[0]); w(d, 'local %s = %s' % (ns[0], ns[0]))
            c.vs += ns
        elif k < .35 and c.vs: w(d, '%s = %s' % (r.choice(c.vs), ex(c)))
        elif k < .39 and c.vs: w(d, '%s, %s = %s, %s' % (r.choice(c.vs), r.choice(c.vs + ['T.x']), ex(c), ex(c)))
        elif k < .5: w(d, 'out(%s)' % ', '.join(ex(c) for _ in range(r.randrange(1, 4))))
        elif k < .56: w(d, ';%s = %s' % (r.choice(['G', 'H', 'T.x', 'T.y', 'T[1]', 'T[F(1)]', '(T).x', 'F(T).x', 'M.q', 'T["end"]']), ex(c)))
        elif k < .6: w(d, 'F(%s)' % ex(c))
        elif k < .63 and deep[0] < 2:
            n = r.choice(['f', 'g']); c.vs.append(n); w(d, 'local function %s%s' % (n, func(c, 1)[8:]))
        elif k < .64 and deep[0] < 2: w(d, 'function T.%s%s' % (r.choice('xy'), func(c, 1)[8:]))
        elif depth > 3: w(d, 'out(%s)' % ex(c))
        elif k < .8:
            w(d, 'if %s then' % cond(c)); body(c, d, depth)
            while r.random() < .3: w(d, 'elseif %s then' % cond(c)); body(c, d, depth)
            if r.random() < .5: w(d, 'else'); body(c, d, depth)
            w(d, 'end')
        elif k < .84: w(d, 'while %s do' % cond(c)); body(c.sub(True), d, depth); w(d, 'end')
        elif k < .87: w(d, 'while true do'); w(d + 1, 'if C() then break end'); body(c.sub(True), d, depth); w(d, 'end')
        elif k < .91:
            w(d, 'repeat S()'); s = c.sub(True); block(s, d + 1, r.randrange(1, 4), depth + 1); w(d, 'until C() or ' + cond(s) if r.random() < .7 else 'until C()')
        elif k < .95:
            v = name(); s = c.sub(True); s.vs.append(v); w(d, 'for %s = %s do' % (v, r.choice(['1, 3', '3, 1, -1', 'N(%s), 4' % ex(c, 2), '0.5, 2', '1, 0', '1, N(3), N(2)']))); w(d + 1, 'local %s = %s' % (v, v)); body(s, d, depth); w(d, 'end')
        elif k < .98:
            v = name(); q = name(); s = c.sub(True); w(d, 'for %s, %s in %s do' % (v, q, r.choice(['ipairs(%s)' % table(c, 2), 'R(2)', 'IT(3)', 'IT(%s)' % ex(c, 3), 'pairs({ %s })' % ex(c, 3)]))); w(d + 1, 'local %s = %s' % (v, v)); s.vs += [q, v]; body(s, d, depth); w(d, 'end')
        else: w(d, 'do'); block(c.sub(), d + 1, r.randrange(1, 4), depth + 1); w(d, 'end')
    def body(c, d, depth):
        s = c.sub()
        if c.loop: w(d + 1, 'S()')
        block(s, d + 1, r.randrange(0, 4), depth + 1)
        k = r.random()
        if k < .12 and c.loop: w(d + 1, 'break')
        elif k < .22 and c.func: w(d + 1, 'return ' + ', '.join(ex(s, 1) for _ in range(r.randrange(3))))
    w(0, HEAD)
    for i in range(2):
        w(0, 'chunk(function(...)'); block(C([], False, True, True), 1, size // 4); w(0, 'end, %d)' % i)
    w(0, 'done()')
    return '\n'.join(out) + '\n'
HEAD = r'''
local steps, turns, log = 0, 0, {}
local function show(x)
  if type(x) == "table" or type(x) == "function" then return type(x) end
  if x ~= x then return "nan" end
  if math.type(x) == "float" then return string.format("%.14g", x) end
  return tostring(x)
end
function out(...) for i = 1, select("#", ...) do log[#log + 1] = show((select(i, ...))) end log[#log + 1] = "\n" end
function S() steps = steps + 1 if steps > 600 then error("steps", 0) end end
function C() turns = turns + 1 return turns % 3 == 0 end
local val = {}
local function op(n) return function(a, b) out(n, a, b) return n end end
local mt = { __index = function(t, k) out("index", k) return nil end, __newindex = function(t, k, v) out("newindex", k, v) rawset(t, k, v) end,
  __call = function(_, ...) out("call", ...) return ... end, __unm = op "unm", __len = op "len", __bnot = op "bnot", __concat = op "concat", __eq = function() out("eq") return true end }
for _, n in ipairs { "add", "sub", "mul", "div", "mod", "pow", "idiv", "band", "bor", "bxor", "shl", "shr" } do mt["__" .. n] = op(n) end
T = setmetatable({ 5 }, mt)
M = { m = function(self, ...) out("m", ...) return ... end }
function F(...) out("F", ...) return ... end
function R(n) return next, { 1, 2, 3, 4 } end
function N(x) out("N", x) if type(x) == "number" and x == x then return x end return 2 end
function L(a, b) return a == b end
function IT(n) local i = 0 return function() i = i + 1 if i < 4 then return i, i * 2 end end, nil, nil, setmetatable({}, { __close = function() out("closed") end }) end
for _, t in ipairs { nil, true, print } do debug.setmetatable(t, mt) end
debug.setmetatable(nil, mt) debug.setmetatable(true, mt) debug.setmetatable(print, setmetatable({}, { __index = function(_, k) if k ~= "__call" then return mt[k] end end }))
getmetatable("").__index = function(s, k) return string[k] end
getmetatable("").__call = mt.__call
for _, n in ipairs { "add", "sub", "mul", "div", "mod", "pow", "idiv", "band", "bor", "bxor", "shl", "shr", "unm", "bnot", "concat" } do getmetatable("")["__" .. n] = mt["__" .. n] end
debug.setmetatable(0, { __index = mt.__index, __newindex = function(t, k, v) out("set", k, v) end, __call = mt.__call, __concat = mt.__concat, __len = mt.__len, __band = mt.__band, __bor = mt.__bor, __bxor = mt.__bxor, __shl = mt.__shl, __shr = mt.__shr, __bnot = mt.__bnot })
function chunk(f, i) steps = 0 local r = table.pack(pcall(f, i, "va", 7))
  if not r[1] then r = { false, (tostring(r[2]):gsub("^.-:%d+: ", ""):gsub("%s*%(.-%)", ""):gsub("0x%x+", "PTR")), n = 2 } end out("chunk", table.unpack(r, 1, r.n)) end
function done() io.write(table.concat(log, " "), "\n") end
'''
