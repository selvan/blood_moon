"""Tests `bloodmoon lint --fix` with C Lua 5.5: a fixed program must print the same, and other lines must not change.

run.py --bloodmoon BLOODMOON --lua LUA [--random N] [--seed N] [--more DIR] [--in-place]
"""
import argparse, concurrent.futures, difflib, os, random, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lift"))
sys.dont_write_bytecode = True

HEAD = '''local out, step = {}, 0
local function show(v, d)
  if type(v) == "function" then return "function" end
  if type(v) ~= "table" then return math.type(v) == "float" and string.format("%.9g", v) or tostring(v) end
  if (d or 0) > 3 then return "..." end
  local keys = {}
  for k in pairs(v) do keys[#keys + 1] = k end
  table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
  local s = {}
  for i, k in ipairs(keys) do s[i] = tostring(k) .. "=" .. show(v[k], (d or 0) + 1) end
  return "{" .. table.concat(s, ",") .. "}"
end
function L(...)
  step = step + 1
  local s = {}
  for i = 1, select("#", ...) do s[i] = show((select(i, ...))) end
  out[#out + 1] = step .. ":" .. table.concat(s, " ")
  if step > 2000 then print(table.concat(out, "\\n")) os.exit(0) end
  return ...
end
function N(v) L("n", v) return step end
function Two(a) L("two", a) return a, step end
Kept = {}
function Keep(t) Kept[#Kept + 1] = t return t end
local function pick(t, i) return t[i] end
local function put(t, v) t.x = v return t end
local function twice(t, v) L(pick(t, 1), v) return v end
G = 5
'''


def program(seed):
    """A program full of tables and functions in loops, some that a fix can change and some that it must not."""
    r = random.Random(seed)
    out, serial = [], [0]
    names = "a b p box compare values color items callback x y a_x a_y b_1".split()
    fields = "x y z w size".split()

    def w(d, s):
        for part in s.split("\n"):
            out.append("  " * d + part)

    def const():
        return r.choice(["1", "2", "-3", "0.5", "1 / 4", '"red"', "true", "nil", "'a b'", "2^3", "-(1)", "[[q]]"])

    def ex(vs, d=0):
        k = r.random()
        if d > 2 or k < .3:
            return r.choice(vs) if vs and r.random() < .7 else const()
        if k < .45: return "N(%s)" % ex(vs, d + 1)
        if k < .55: return "(L(%s))" % ex(vs, d + 1)
        if k < .62: return "Two(%s)" % ex(vs, d + 1)
        if k < .7: return "%s == %s" % (ex(vs, 3), ex(vs, 3))
        if k < .78: return "(%s) == nil and %s or %s" % (ex(vs, 3), ex(vs, 3), ex(vs, 3))
        if k < .84: return "#tostring(%s)" % ex(vs, 3)
        if k < .9: return "show(%s) .. %s" % (ex(vs, d + 1), '"!"')
        return "(%s)" % ex(vs, d + 1)

    def table(vs, fixed):
        v = const if fixed else lambda: ex(vs, 1)
        form = r.random()
        if form < .5:
            items = ["%s = %s" % (f, v()) for f in r.sample(fields, r.randrange(4))]
        elif form < .8:
            items = [v() for _ in range(r.randrange(1, 4))]
        else:
            items = [r.choice(["%s = %s" % (r.choice(fields), v()), v(), '["%s"] = %s' % (r.choice(fields), v()), "[%d] = %s" % (r.randrange(4), v())]) for _ in range(3)]
        sep = r.choice([", ", ", ", "; ", ",\n    ", ", --[[ c ]] ", ", -- c\n    "])
        end = r.choice(["", "", "", ",", " -- last\n   "]) if items else ""
        return r.choice(["{ %s%s }", "{%s%s}"]) % (sep.join(items), end)

    def func(vs):
        ps = r.sample(["m", "n", "x", "a"], 2)
        inner = r.choice([vs, vs, ["G"], []])
        return "function(%s) return %s end" % (", ".join(ps), ex(inner + ps, 1))

    def field(t):
        f = r.choice(fields)
        return r.choice(["%s.%s" % (t, f), "%s.%s" % (t, f), '%s["%s"]' % (t, f), "%s[%d]" % (t, r.randrange(1, 3))])

    def use(d, t, vs, wild):
        k = r.random()
        if k < .4: w(d, "L(%s, %s)" % (field(t), ex(vs, 1)))
        elif k < .55: w(d, "%s = %s" % (field(t), ex(vs + [field(t)], 1)))
        elif k < .62: w(d, "%s, %s = %s, %s" % (t + ".x", t + ".y", t + ".y", t + ".x"))
        elif k < .68: w(d, "if %s then L(1)else L(%s)end" % (field(t), field(t)))
        elif k < .72: w(d, "%s.w = function(s) return s end L(%s.w(4))" % (t, t))
        elif not wild: w(d, "L(%s)" % field(t))
        else:
            w(d, r.choice([
                "Keep(%s)", "L(%s)", "L(#%s)", "for i, v in ipairs(%s) do L(i, v) end", "for k, v in pairs(%s) do N(k ~= nil) end",
                "L(pick(%s, 2))", "L(put(%s, 3))", "L(twice(%s, 3))", "L(function() return %s.x end)", "local q = function() %s.x = 9 end q()",
                "L(%s == nil)", "local other = %s other.x = 4", "L(next(%s) == nil)", "L(select('#', table.unpack(%s)))", "Kept.t = %s",
                "function %s.f(v) return v end", "function %s:x(v) return self, v end", "L({ %s })", "if %s then L(2) end", "%s = { x = 3 }",
                "Kept[%s] = 1", "local f, s = ipairs(%s) L(s)", "L(%s and 1)", "L(select(2, pcall(ipairs, %s)))"]) % t)

    def block(d, vs, loop, depth):
        for _ in range(r.randrange(2, 6)):
            stmt(d, list(vs), vs, loop, depth)

    def stmt(d, before, vs, loop, depth):
        k = r.random()
        if with_helpers and r.random() < .5:
            helped(d, before + (["o.pos"] if r.random() < .2 else []))
            return
        if r.random() < .1: w(d, r.choice(["-- about the next", "--[[ long\n comment ]]", "-- { x = 1 }"]))
        if k < .4:
            t = r.choice(names)
            fixed = r.random() < .5
            w(d, r.choice(["local %s = %s", "local %s = %s", "local %s = %s;", "local %s <const> = %s", "L(0) local %s = %s", "local %s = %s L(0)"]) % (t, table(before, fixed)))
            wild = r.random() < .5
            for _ in range(r.randrange(1, 4)): use(d, t, before, wild)
            vs.append(t)
        elif k < .5:
            w(d, r.choice(["for _, v in ipairs(%s) do L(v) end", "for _, v in ipairs%s do L(v) end", "L(pick(%s, 1))", "L((%s)[1])", "L(#%s)", "L(twice(%s, 2))",
                "Keep(%s)", "L(%s)", "L(put(%s, 1))", "L(table.concat(%s and {}))", "L(pick%s)", "pick(%s, 1) L(1)", "local z = { %s } L(z)"]) % table(before, r.random() < .8))
        elif k < .6:
            f = func(before)
            serial[0] += 1
            fn = "f%d" % serial[0]
            w(d, r.choice([
                "do local t = { 3, 1, 2 } table.sort(t, function(a, b) return a > b end) L(t) end", "L(pcall(%s, 1, 2))", "L((string.gsub('abc', '%%w', %s)))",
                "local " + fn + " = %s L(" + fn + "(1, 2))", "Keep(%s)", "L((%s)(1, 2))", "local " + fn + " = %s Keep(" + fn + ")",
                "do local t = Keep({ 3, 1, 2 }) table.sort(t, function(a, b) return a + G > b + G end) L(t) end"]).replace("%s", f).replace("%%", "%"))
        elif k < .65:
            serial[0] += 1
            w(d, "local function g%d(n) if n > 0 then return g%d(n - 1) end return %s end L(g%d(2))" % (serial[0], serial[0], ex(before, 1), serial[0]))
        elif k < .7: w(d, "L(%s)" % ex(before))
        elif k < .74 and before:
            v = r.choice(before)
            w(d, "do local %s = %s L(%s) end" % (v, ex(before, 1), v))
        elif k < .78:
            w(d, "local text = '' for i = 1, 2 do text = text .. i end L(text)")
        elif depth > 0:
            head = r.choice(["for i = 1, 2 do", "for i, v in ipairs({ 4, 5 }) do", "while N(0) % 3 ~= 0 do", "repeat", "do", "if N(1) % 2 == 0 then", "local function h(p, ...)", "function H(q)"])
            w(d, head)
            inside = before + (["i"] if head.startswith("for") else ["p"] if "h(p" in head else ["q"] if "H(q" in head else [])
            looped = head.startswith(("for", "while", "repeat"))
            skip = looped and head != "repeat" and r.random() < .3
            if skip: w(d + 1, "if N(2) % 2 == 0 then goto continue end")
            block(d + 1, inside, looped, depth - 1)
            if skip: w(d + 1, "::continue::")
            w(d, "until N(0) % 3 == 0" if head == "repeat" else "end")
            if "h(p" in head: w(d, "for i = 1, 2 do h(i, 7) end")
            if "H(q" in head: w(d, r.choice(["H(1)", "for i = 1, 2 do H(i) end", "L(pcall(H, 2))"]))
        else: w(d, "L(1)")

    helpers = []

    def helper(i):
        """A short function, in `V` or a variable of its own. Some cannot be copied, or not safely."""
        ps = r.sample(["a", "b", "k", "v", "x"], r.choice([0, 1, 2, 2, 2, 3, 4]))
        name = r.choice(["V.h%d", "V.h%d", "V.h%d", "h%d"]) % i
        outer = ["scale", "G", "base"]
        num = lambda vs: r.choice(["%s.x" % r.choice(ps) if ps else "1", "%s.y" % r.choice(ps) if ps else "2", "N(%s)" % (r.choice(ps) if ps else "3"), r.choice(outer), r.choice(vs + ["7"]), "%s.x + %s" % (r.choice(ps), r.choice(outer)) if ps else "4"])
        body, own = [], []
        for _ in range(r.choice([0, 0, 0, 1, 2])):
            n = r.choice(["len", "t", "scale", "a", "s"])
            body.append("local %s = %s" % (n, r.choice([num(own), num(own), "{ x = %s, y = %s }" % (num(own), num(own)), call(own + ps)])))
            if n in ps: ps.remove(n)
            own.append(n)
        k = r.random()
        vals = own + ps
        if k < .5: res = "{ x = %s, y = %s }" % (num(own), num(own))
        elif k < .6: res = "{ %s }" % ", ".join("%s = %s" % (f, p) if r.random() < .7 else p for f, p in zip("xyzw", vals or ["1"]))
        elif k < .75: res = call(vals)
        elif k < .9: res = num(own)
        else: res = r.choice(["Two(%s)" % num(own), r.choice(vals or ["nil"]), "scale, 1", "function() return %s end" % num(own)])
        if r.random() < .08: body.insert(0, r.choice(["if G == 9 then return nil end", "scale = scale + 1", "L(0)", "-- a comment"]))
        return ps, name, body + ["return " + res]

    def call(vs):
        if not helpers: return "{ x = 1, y = 2 }"
        name, n = r.choice(helpers[-6:])
        n = max(0, n + r.choice([0] * 8 + [1, -1]))
        return "%s(%s)" % (name, ", ".join(arg(vs) for _ in range(n)))

    def arg(vs, d=[0]):
        k = r.random()
        if k < .45 and vs: return r.choice(vs)
        if k < .6: return "{ x = %s, y = %s }" % (const(), "N(%s)" % (r.choice(vs) if vs else 1))
        if k < .7 and d[0] < 2:
            d[0] += 1
            out = call(vs)
            d[0] -= 1
            return out
        if k < .8: return "o.pos"
        if k < .9: return const()
        return r.choice(["Two({ x = 4, y = 5 })", "(Two(3))", "N(1)", "G", "o.vel"])

    def helped(d, vs):
        """Statements that call helpers."""
        n = r.choice(["p", "q", "a", "b", "scale", "len", "base", "x"])
        k = r.random()
        if k < .4:
            w(d, "local %s = %s" % (n, call(vs)))
            w(d, r.choice(["L(%s.x, %s.y)", "L(%s.x, %s.y)", "L(%s, %s)", "%s.x = 3 L(%s.x)", "Keep(%s) L(%s)"]) % (n, n))
        elif k < .5:
            w(d, "local %s = { x = N(1), y = 2 }" % n)
            w(d, "o.pos = %s" % call(vs + [n, n, n]))
        elif k < .7: w(d, r.choice(["o.pos = %s", "o.vel = %s", "o.pos = %s;", "o.in_.pos = %s", "OO.vel = %s", "G = %s G = 5"]) % call(vs))
        elif k < .8 and vs: w(d, "%s = %s" % (r.choice([v for v in vs if v != "i"] or ["G"]), call(vs)))
        elif k < .87: w(d, "local function made(m) return %s end L(made(2))" % call(vs + ["m"]))
        elif k < .94:
            a = r.choice(["o.pos", "o.vel"])
            w(d, r.choice(["%s = { x = %s.x + 1, y = %s.y }", "local e = %s %s = { x = e.x + 1, y = %s.x + e.y }", "local e = %s %s = { x = e.y, y = e.x } L(e.x, %s.x)",
                "local e = %s L(e.x) %s = { x = e.x, y = N(e.y) } L(%s)", "for j = 1, 2 do %s = { y = %s.y - 1, x = %s.x * 2 } end"]) % (a, a, a))
        else:
            w(d, r.choice(["Keep(o.pos)", "local was = o.pos V.h0() L(was.x)", "o.vel = o.pos", "L(o.pos == o.vel)", "o.pos = { x = 1, y = 2, z = 3 }", "L(o.pos.x, o.vel.y)", "o.pos.x = 3", "Kept.p = { pos = o.vel }"]))

    w(0, HEAD.rstrip("\n"))
    with_helpers = r.random() < .7
    if with_helpers:
        w(0, "local V, scale, base = {}, 2, 3" if r.random() < .1 else "local scale, base = 2, 3\nlocal V = {}")
        w(0, "local o = { pos = { x = 1, y = 2 }, vel = { x = 0.5, y = 1 }, in_ = {} } OO = o")
        for i in range(r.randrange(2, 7)):
            ps, name, body = helper(i)
            head = "local function " if name[0] == "h" else "function "
            glue = r.choice(["\n  ", " "]) if "-- a comment" not in body else "\n  "
            w(0, "%s%s(%s)%s%s%send" % (head, name, ", ".join(ps), glue, glue.join(body), glue.rstrip(" ") or " "))
            helpers.append((name, len(ps)))
        if r.random() < .1: w(0, r.choice(["V.h0 = function(a) return { x = 8, y = a } end", "if G then V.h1 = nil end", "Keep(V)", "for k in pairs(V) do N(1) end", "V[1] = 2"]))
    for i in range(r.randrange(1, 4)):
        w(0, "-- part %d" % i)
        w(0, "local function part%d(n)" % i)
        block(1, ["n"], False, 3)
        w(0, "end")
        w(0, "for i = 1, 3 do L((pcall(part%d, i))) end" % i)
    w(0, "for i, v in ipairs(Kept) do L(v) end")
    w(0, "print(table.concat(out, '\\n'))")
    end = r.choice(["\n", "\n", "\n", "\r\n"])
    return end.join("\n".join(out).split("\n")) + r.choice([end, ""])


def run(cmd, **more):
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=5, **more)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return "timeout", b"", b""


def plain(data):
    """Without addresses, lines and random numbers, which may differ."""
    data = re.sub(rb"0x[0-9a-f]+", b"0x", data)
    data = re.sub(rb"(random seeds:|msec|time).*", b"", data)
    # A copied function has other variables, and an error message names them.
    data = re.sub(rb" \((local|field|upvalue|global|constant|method) '[^']*'\)", b"", data)
    return re.sub(rb":\d+:", b":", data)


# Nothing may change in these, and with --in-place neither.
KEEP = ("lint/helpers_keep.lua", "lint/in_place_keep.lua", "lint/in_place_copy.lua")


def one(job):
    args, name, path, work = job
    fixed = os.path.join(work, re.sub(r"\W", "_", name) + "_fixed", os.path.basename(path))
    os.makedirs(os.path.dirname(fixed), exist_ok=True)
    old = open(path, "rb").read()
    with open(fixed, "wb") as h: h.write(old)
    if run([args.lua, os.path.join(work, "valid.lua"), path])[0]:
        return name, "invalid", 0, ""
    report = run([args.bloodmoon, "lint", path])
    if report[0] == 1: return name, "error", 0, report[2].decode(errors="replace").strip()
    if open(path, "rb").read() != old: return name, "FAILED", 0, "the report changed the file"
    extra = ["--fix", "--in-place"] if args.in_place or name in KEEP else ["--fix"]
    r = run([args.bloodmoon, "lint", fixed] + extra)
    if r[0] not in (0, 2): return name, "FAILED", 0, "status %s: %s" % (r[0], r[2][-300:].decode(errors="replace"))
    m = re.search(rb"(\d+) fixed", r[1])
    n = int(m.group(1)) if m else 0
    new = open(fixed, "rb").read()
    if n and name in KEEP + ("lint/keep.lua",): return name, "FAILED", n, "it was changed"
    if n == 0: return name, "FAILED" if new != old else "unchanged", 0, "changed without a fix" if new != old else ""
    # Nothing is left that a second run fixes.
    again = run([args.bloodmoon, "lint", fixed] + extra)
    if open(fixed, "rb").read() != new: return name, "FAILED", n, "a second run changes it again"
    a, b = (run([args.lua, os.path.basename(p)], cwd=os.path.dirname(p)) for p in (path, fixed))
    if a[0] == "timeout": return name, "too slow", n, ""
    if a[0] != b[0] or plain(a[1]) != plain(b[1]):
        x, y = plain(a[1]).splitlines(), plain(b[1]).splitlines()
        at = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
        return name, "FAILED", n, "status %s and %s, output line %d: %s and %s %s" % (a[0], b[0], at + 1, x[at:at + 1], y[at:at + 1], b[2][-300:].decode(errors="replace"))
    kinds = [k for k, t in (("copied", rb"are created by calling"), ("in place", rb"only with --in-place")) if t in report[1]]
    return name, "same", n, ", ".join(kinds)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--bloodmoon", required=True)
    p.add_argument("--lua", required=True)
    p.add_argument("--random", type=int, default=300)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--more", help="a directory with other Lua programs")
    p.add_argument("--in-place", action="store_true", help="also test changes in place, in programs that show who has each table")
    args = p.parse_args()
    args.bloodmoon, args.lua = os.path.abspath(args.bloodmoon), os.path.abspath(args.lua)
    with tempfile.TemporaryDirectory() as work:
        with open(os.path.join(work, "valid.lua"), "w") as h: h.write("assert(loadfile(...))")
        files = [(f, os.path.join(HERE, "..", f)) for f in ("lift/game.lua", "lift/traps.lua", "lift/decompile.lua", "lua55_conformance.lua", "lint/keep.lua", "lint/helpers.lua") + KEEP]
        if args.more:
            files += [("more " + f, os.path.join(args.more, f)) for f in sorted(os.listdir(args.more)) if f.endswith(".lua")]
        for s in range(args.seed, args.seed + args.random):
            path = os.path.join(work, "random.%d" % s, "random.lua")
            os.makedirs(os.path.dirname(path))
            with open(path, "w", newline="") as h: h.write(program(s))
            files.append(("random %d" % s, path))
        jobs = [(args, n, os.path.abspath(f), work) for n, f in files]
        with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
            results = list(pool.map(one, jobs))
    count = {}
    for _, kind, n, _ in results: count[kind] = count.get(kind, 0) + 1
    print(", ".join("%d %s" % (v, k) for k, v in sorted(count.items())), "- %d fixes" % sum(n for _, _, n, _ in results))
    for k in ("copied", "in place"): print("  %s: %d programs" % (k, sum(1 for x in results if x[1] == "same" and k in x[3])))
    for name, kind, _, why in results:
        if kind in ("FAILED", "error"): print(kind, name + ":", why[:600])
    failed = count.get("FAILED", 0)
    print("%d failures" % failed if failed else "OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
