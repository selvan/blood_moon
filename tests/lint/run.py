"""Tests `bloodmoon lint --fix` with C Lua 5.5: a fixed program must print the same, and other lines must not change.

run.py --bloodmoon BLOODMOON --lua LUA [--random N] [--seed N] [--more DIR]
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

    w(0, HEAD.rstrip("\n"))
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
    return re.sub(rb":\d+:", b":", data)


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
    r = run([args.bloodmoon, "lint", fixed, "--fix"])
    if r[0] not in (0, 2): return name, "FAILED", 0, "status %s: %s" % (r[0], r[2][-300:].decode(errors="replace"))
    m = re.search(rb"(\d+) fixed", r[1])
    n = int(m.group(1)) if m else 0
    new = open(fixed, "rb").read()
    if n == 0: return name, "FAILED" if new != old else "unchanged", 0, "changed without a fix" if new != old else ""
    # Nothing is left that a second run fixes.
    again = run([args.bloodmoon, "lint", fixed, "--fix"])
    if open(fixed, "rb").read() != new: return name, "FAILED", n, "a second run changes it again"
    a, b = (run([args.lua, os.path.basename(p)], cwd=os.path.dirname(p)) for p in (path, fixed))
    if a[0] == "timeout": return name, "too slow", n, ""
    if a[0] != b[0] or plain(a[1]) != plain(b[1]):
        x, y = plain(a[1]).splitlines(), plain(b[1]).splitlines()
        at = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
        return name, "FAILED", n, "status %s and %s, output line %d: %s and %s %s" % (a[0], b[0], at + 1, x[at:at + 1], y[at:at + 1], b[2][-300:].decode(errors="replace"))
    return name, "same", n, ""


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--bloodmoon", required=True)
    p.add_argument("--lua", required=True)
    p.add_argument("--random", type=int, default=300)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--more", help="a directory with other Lua programs")
    args = p.parse_args()
    args.bloodmoon, args.lua = os.path.abspath(args.bloodmoon), os.path.abspath(args.lua)
    with tempfile.TemporaryDirectory() as work:
        with open(os.path.join(work, "valid.lua"), "w") as h: h.write("assert(loadfile(...))")
        files = [(f, os.path.join(HERE, "..", f)) for f in ("lift/game.lua", "lift/traps.lua", "lift/decompile.lua", "lua55_conformance.lua", "lint/keep.lua")]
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
    for name, kind, _, why in results:
        if kind in ("FAILED", "error"): print(kind, name + ":", why[:600])
    failed = count.get("FAILED", 0)
    print("%d failures" % failed if failed else "OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
