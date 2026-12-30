#!/usr/bin/env python3
"""Tests the commands for C Lua 5.5 bytecode: `bloodmoon garbage`, `bloodmoon check` and `bloodmoon decompile`.

    tests/lift/run.py --bloodmoon ./bloodmoon --lua lua5.5 [--random N] [--damaged N] [--seed S] [--more DIR]

1. Every valid program is accepted, with and without debug information: the Lua conformance file, the PulseScript
   tests exported as Lua, N random ones, and the `.lua` files in DIR.
2. `traps.lua` marks what is avoidable and what is not. The report must say the same.
3. `check/plain.lua`, `check/hidden.lua` and `check/handed.lua` mark what `check` must find. In harmless programs it must find nothing.
4. What `check` works out about random expressions is what C Lua gives.
5. What `decompile` writes is the same bytecode again, or a program with the same output and exit status. That also
   holds for `decompile.lua`, N * 5 random programs, and code that was changed before in ways that must not matter.
6. Damaged files give a clear result: exit status 0, 1 or 2, and never a crash or an endless run. Source that
   `decompile` writes for one is valid Lua.
"""
import argparse
import concurrent.futures
import importlib.util
import os
import random
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
import decompile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DUMP = """local f, e = loadfile(arg[1])
if not f then io.stderr:write(e, "\\n") os.exit(3) end
local o = assert(io.open(arg[2], "wb")) o:write(string.dump(f, arg[3] == "1")) o:close()"""


def run(cmd, timeout=60, cwd=None):
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout, cwd=cwd)
    except subprocess.TimeoutExpired:
        return "timeout", "", ""
    return p.returncode, p.stdout.decode(errors="replace"), p.stderr.decode(errors="replace")


def random_program(seed):
    spec = importlib.util.spec_from_file_location("fuzz", os.path.join(ROOT, "blood-vm-perf-patches/bench/fuzz.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return "\n".join(m.prog(seed, 20))


def sources(args, work):
    """Names and paths of the valid programs."""
    # C Lua wants the other globals declared too once a block declares one.
    conformance = os.path.join(work, "conformance.lua")
    with open(os.path.join(ROOT, "tests/lua55_conformance.lua")) as h, open(conformance, "w") as o:
        o.write(h.read().replace("    global conf_g1 = 123", "    global * global conf_g1 = 123"))
    out = [("conformance", conformance)]
    for f in ("game.lua", "traps.lua", "check/plain.lua", "check/hidden.lua", "check/handed.lua", "check/clean.lua"):
        out.append((f, os.path.join(HERE, f)))
    cases = os.path.join(ROOT, "tests/lua_export/cases")
    for f in sorted(os.listdir(cases)):
        if f.endswith(".pls"):
            lua = os.path.join(work, "pls_" + f[:-4], f[:-4] + ".lua")
            os.makedirs(os.path.dirname(lua))
            if run([args.bloodmoon, "export-lua", os.path.join(cases, f), lua])[0] == 0:
                out.append((f, lua))
    if args.more:
        for f in sorted(os.listdir(args.more)):
            if f.endswith(".lua"):
                out.append(("more " + f, os.path.join(args.more, f)))
    for s in range(args.seed, args.seed + args.random):
        path = os.path.join(work, f"random{s}.lua")
        with open(path, "w") as h:
            h.write(random_program(s))
        out.append((f"random {s}", path))
    return out


def accepted(args, work, item):
    """Errors for one valid program."""
    name, path = item
    errors = []
    for strip in "01":
        luac = os.path.join(work, re.sub(r"\W", "_", name) + strip + ".luac")
        c = run([args.lua, os.path.join(work, "dump.lua"), path, luac, strip])
        if c[0] == 3:
            return [f"{name}: C Lua does not compile it: {c[2].strip()}"]
        for command in ("garbage", "check"):
            r = run([args.bloodmoon, command, luac])
            # Only C Lua's own tests, the conformance file and the marked files do something suspicious.
            good = (0,) if command == "garbage" or is_harmless(name) else (0, 2) if name.startswith("more ") else (2,)
            if r[0] not in good:
                errors.append(f"{name}, {'no ' if strip == '1' else ''}debug information, {command}: status {r[0]}: "
                              + (r[2] or r[1]).strip()[:300])
    return errors


def is_harmless(name):
    return not name.startswith("more ") and name not in ("conformance", "check/plain.lua", "check/hidden.lua", "check/handed.lua")


def check_marks(args, work, name):
    """`--! text || text` marks what the findings for a line must contain, and that there are no others."""
    text = run([args.bloodmoon, "check", os.path.join(work, re.sub(r"\W", "_", name) + "0.luac")])[1]
    stripped = run([args.bloodmoon, "check", os.path.join(work, re.sub(r"\W", "_", name) + "1.luac")])[1]
    got, errors = {}, []
    for line in text.splitlines():
        m = re.match(r"  line (\d+): (.*)", line)
        if m:
            got.setdefault(int(m[1]), []).append(m[2])
    with open(os.path.join(HERE, name)) as h:
        for n, line in enumerate(h, 1):
            m = re.search(r"--! (.*)", line)
            want = [w.strip() for w in m[1].split("||")] if m else []
            found = got.get(n, [])
            if any(not any(w in f for f in found) for w in want) or any(not any(w in f for w in want) for f in found):
                errors.append(f"{name}:{n}: expected {want}, the report says {found}")
    # Without debug information a function has no name.
    kinds = [sorted({re.sub(r" to (\w+\(\)|the function at line \d+)$", " to a function", re.sub(r"^  .*?: ", "", x)) for x in t.splitlines() if x.startswith("  ")}) for t in (text, stripped)]
    if kinds[0] != kinds[1]:
        errors.append(f"{name}: other findings without debug information: {set(kinds[0]) ^ set(kinds[1])}")
    return errors


class Expressions:
    """Random expressions that always give the same."""

    def __init__(self, seed):
        self.r = random.Random(seed)

    def text(self, d):
        r = self.r
        if d <= 0:
            return r.choice(['"os"', '"exit"', '"a-b_c"', '""', '"12"', '"0x1F"', '" 7 "', '"Hello World"', '"\\0\\200x"', '"%d+"', '"aXbXc"'])
        t, n = lambda: self.text(d - 1), lambda: self.number(d - 1)
        small = lambda: str(r.randint(-9, 9))
        return r.choice([
            lambda: f"({t()} .. {t()})", lambda: f"({t()} .. {n()})", lambda: f"({t()}):reverse()", lambda: f"({t()}):upper()",
            lambda: f"({t()}):lower()", lambda: f"({t()}):sub({small()}, {small()})", lambda: f"({t()}):sub({small()})",
            lambda: f"({t()}):rep({r.randint(-1, 4)})", lambda: f"({t()}):rep({r.randint(0, 3)}, {t()})",
            lambda: f"string.char({r.randint(0, 255)}, {r.randint(32, 126)})", lambda: f"tostring({n()})",
            lambda: f"string.format('%s|%5d|%02x|%c', {t()}, {small()}, {r.randint(0, 300)}, {r.randint(1, 255)})",
            lambda: f"table.concat({{ {t()}, {n()}, {t()} }}, {t()})", lambda: f"utf8.char({r.randint(1, 60000 // 2)})",
            lambda: f"(({t()}):gsub({self.pattern()}, {r.choice([t(), chr(39) + '<%0>' + chr(39)])}))" if r.random() < .5
            else f"(({t()}):gsub({self.pattern()}, function(c) return c .. '.' end))",
            lambda: f"tostring(({t()}):match({self.pattern()}))", lambda: f"rev({t()})", lambda: f"shift({t()}, {small()})",
            lambda: f"join({t()}, {self.pattern()})", lambda: f"pick({r.randint(1, 3)}, {t()}, {t()}, {t()})",
            lambda: f"({self.test(d - 1)} and {t()} or {t()})",
        ])()

    def number(self, d):
        r = self.r
        if d <= 0:
            return r.choice(["0", "1", "2", "-3", "7", "255", "1.5", "-0.5", "1e15", "2.0", "1e100", "math.maxinteger", "math.mininteger", "0x7fffffff", "3.7"])
        t, n = lambda: self.text(d - 1), lambda: self.number(d - 1)
        i = lambda: str(r.randint(-70, 70))
        return r.choice([
            lambda: f"({n()} {r.choice(['+', '-', '*', '/', '//', '%'])} {n()})", lambda: f"({i()} {r.choice(['&', '|', '~', '<<', '>>'])} {i()})",
            lambda: f"#{t()}", lambda: f"(- {n()})", lambda: f"(~{i()})", lambda: f"({r.randint(-9, 9)} ^ {r.randint(0, 9)})",
            lambda: f"(({t()}):byte({r.randint(1, 3)}) or -1)", lambda: f"(tonumber({t()}) or 5)", lambda: f"(tonumber({t()}, 16) or 6)",
            lambda: f"math.floor({i()} / 7)", lambda: f"math.max({n()}, {n()})", lambda: f"math.min({n()}, {i()})", lambda: f"math.abs({n()})",
            lambda: f"(({t()}):find({self.pattern()}) or 0)", lambda: f"sum({r.randint(-3, 9)}, {r.randint(-3, 9)}, {r.choice(['1', '2', '-1', '0.5', '3'])})",
            lambda: f"select({r.randint(1, 2)}, {n()}, {n()})", lambda: f"({self.test(d - 1)} and {n()} or {n()})", lambda: f"fact({r.randint(0, 25)})",
        ])()

    def pattern(self):
        return self.r.choice(["'.'", "'%w'", "'%d+'", "'[a-m]+'", "'[^X]*'", "'^.'", "'.-b'", "'(%a)(%a)'", "'l?'", "'()o'", "'%s'", "'X'", "'.$'", "'%w*'", "'[%d_]'"])

    def test(self, d):
        t, n = lambda: self.text(d - 1), lambda: self.number(d - 1)
        return self.r.choice([lambda: f"({n()} {self.r.choice(['<', '<=', '>', '>=', '==', '~='])} {n()})", lambda: f"({t()} == {t()})",
                              lambda: f"({t()} < {t()})", lambda: f"(not ({t()}):find('o'))"])()


EXPRESSIONS = """local key, names = 3, { "x", "yy", "zzz" }
local function rev(s) local o = "" for i = #s, 1, -1 do o = o .. s:sub(i, i) end return o end
local function shift(s, by) local o = {} for i = 1, #s do o[i] = string.char((s:byte(i) + by) % 256) end return table.concat(o) end
local function join(s, p) local o = "" for w in s:gmatch(p) do o = o .. "," .. w .. key end return o end
local function pick(i, ...) local t = { ... } key = 3 return t[i] .. names[i] end
local function sum(a, b, c) local n = 0 for i = a, b, c do n = n + i end return n end
local function fact(n) if n < 2 then return 1 end return n * fact(n - 1) end
"""
RECORD = r"""os.execute = function(...)
  local v = ...
  local s = tostring(v)
  if type(v) == "string" then
    s = v:sub(1, 60):gsub('[^\32-\126]', "\0%0"):gsub('["\\]', "\\%0")
    s = s:gsub("%z(.)", function(c) return c == "\n" and "\\n" or "\\" .. c:byte() end)
    s = '"' .. s .. (#v > 60 and "..." or "") .. '"'
  end
  print(debug.getinfo(2, "l").currentline .. " " .. s)
end
assert(loadfile(arg[1]))()"""


def worked_out(args, work, seed):
    """Compares what `check` shows as the argument of a call with what C Lua passes. Gives errors, known and all."""
    x = Expressions(seed)
    lua, luac = os.path.join(work, f"expr{seed}.lua"), os.path.join(work, f"expr{seed}.bytecode")
    with open(lua, "w") as h:
        # An error in one line must not stop the others.
        body = [f"pcall(function() os.execute({x.text(3) if i % 3 else x.number(3)}) end)" for i in range(150)]
        h.write(EXPRESSIONS.replace("key = 3 ", "") + "\n".join(body))
    c = run([args.lua, os.path.join(work, "dump.lua"), lua, luac, "0"])
    if c[0]:
        return [f"expressions, seed {seed}: C Lua does not compile them: {c[2][:200]}"], 0, 0
    real = dict(line.split(" ", 1) for line in run([args.lua, os.path.join(work, "record.lua"), lua])[1].split("\n") if " " in line)
    errors, known = [], 0
    for m in re.finditer(r"^  line (\d+): uses os\.execute\((.*)\)$", run([args.bloodmoon, "check", luac])[1], re.M):
        # An error before the call keeps it from running.
        if m[2] == "?" or m[1] not in real:
            continue
        known += 1
        if real[m[1]] != m[2]:
            errors.append(f"expressions, seed {seed}, line {m[1]}: C Lua gives {real[m[1]]}, `check` says {m[2]}: "
                          + open(lua).read().split("\n")[int(m[1]) - 1][:200])
    return errors, known, len(real)


def check_traps(args, work):
    want = {}
    with open(os.path.join(HERE, "traps.lua")) as h:
        for n, line in enumerate(h, 1):
            marks = re.findall(r"--> (yes|no)", line)
            if marks:
                want[n] = marks
    text = run([args.bloodmoon, "garbage", os.path.join(work, "traps_lua0.luac")])[1]
    got = {}
    for line in text.splitlines():
        m = re.match(r"\s+line (\d+)\s+\w+\s+(avoidable|stays)", line)
        if m:
            got.setdefault(int(m[1]), []).append("yes" if m[2] == "avoidable" else "no")
    return [f"traps.lua:{n}: expected {want.get(n)}, the report says {got.get(n)}"
            for n in sorted(set(want) | set(got)) if want.get(n) != got.get(n)]


def damage(data, r):
    data = bytearray(data)
    for _ in range(r.choice([1, 1, 1, 2, 5])):
        i = r.randrange(41, len(data))
        c = r.random()
        if c < 0.5:
            data[i] ^= 1 << r.randrange(8)
        elif c < 0.8:
            data[i] = r.choice([0, 1, 0x7F, 0x80, 0xFF, r.randrange(256)])
        elif c < 0.9:
            del data[i:]
            if len(data) < 60:
                break
        else:
            data[i:i + 4] = data[(j := r.randrange(41, len(data))):j + 4]
    return bytes(data)


def survives(args, work, files, seed, tests):
    r = random.Random(seed)
    with open(r.choice(files), "rb") as h:
        data = damage(h.read(), r)
    path = os.path.join(work, f"damaged{seed}.luac")
    with open(path, "wb") as h:
        h.write(data)
    got = run([args.bloodmoon, ("garbage", "check")[seed % 2], path], 60)
    if got[0] in (0, 1, 2) and (got[0] != 1 or got[2]) and "went wrong" not in got[2]:
        bad, status = tests.damaged(path, f"damaged file, seed {seed}")
        if not bad:
            os.remove(path)
            return None, got[0], status
        got = (status, "", bad)
    keep = os.path.join(tempfile.gettempdir(), f"bloodmoon_damaged_{seed}.luac")
    os.replace(path, keep)
    return f"damaged file, seed {seed}: status {got[0]}: {got[2].strip()[:300]} ({keep})", got[0], 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bloodmoon", required=True)
    ap.add_argument("--lua", required=True)
    ap.add_argument("--random", type=int, default=100)
    ap.add_argument("--damaged", type=int, default=500)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--more")
    args = ap.parse_args()
    args.bloodmoon, args.lua = os.path.abspath(args.bloodmoon), os.path.abspath(args.lua)
    args.more = args.more and os.path.abspath(args.more)
    errors = []
    with tempfile.TemporaryDirectory() as work, concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        with open(os.path.join(work, "dump.lua"), "w") as h:
            h.write(DUMP)
        items = sources(args, work)
        for e in pool.map(lambda i: accepted(args, work, i), items):
            errors += e
        print(f"valid programs: {len(items)}, each with and without debug information")
        errors += check_traps(args, work)
        for f in ("check/plain.lua", "check/hidden.lua", "check/handed.lua"):
            errors += check_marks(args, work, f)
        with open(os.path.join(work, "record.lua"), "w") as h:
            h.write(RECORD)
        known = total = 0
        for e, k, n in pool.map(lambda s: worked_out(args, work, s), range(args.seed, args.seed + args.random // 4)):
            errors, known, total = errors + e, known + k, total + n
        print(f"expressions: {total}, {known} worked out")
        tests = decompile.Tests(args, work, run)
        errors += tests.all(pool, items)
        tests.report()
        files = [os.path.join(work, f) for f in sorted(os.listdir(work)) if f.endswith(".luac")]
        refused = written = 0
        for e, status, other in pool.map(lambda s: survives(args, work, files, s, tests), range(args.seed, args.seed + args.damaged)):
            refused += status != 0
            written += other == 0
            if e:
                errors.append(e)
        print(f"damaged files: {args.damaged}, {refused} refused, {written} written as Lua source")
    for e in errors[:40]:
        print("FAILED", e)
    print("OK" if not errors else f"{len(errors)} failures")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
