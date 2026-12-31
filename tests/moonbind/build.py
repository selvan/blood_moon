#!/usr/bin/env python3
"""Tests the programs that moonbind builds: tests/moonbind/build.py MOONBIND BLOOD

- physics: one command makes a program that runs without the scripts. It also runs other scripts.
- values: every kind of value, right and wrong (values.lua). The same calls in native Blood give the same results,
  and memory stays level over a million calls that return text or tables.
- handles: the scripts of run.py do the same as with wrappers written by hand.
- bags: handles in all ways that a function can take or return them (bags.lua).
- calls: Lua functions that Blood calls, inside direct calls and host calls (calls.lua), and how fast they are.
- access: files and the network work only with --allow (access.lua), also in a package that another one needs.
- shapes: all functions that aren't skipped by --list work.
- std: all functions of eight modules of Blood's std that aren't skipped compile, and Lua gets each of them.
- json: Blood's std.json gives the same results in Lua (json.lua) and in native Blood.
- texts: scripts with all kinds of characters, and a large one.
- mistakes: errors have the file and line.
"""
import concurrent.futures
import os
import re
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "../..")
PHYSICS = os.path.join(ROOT, "examples/moonbind/physics")
MOONBIND, BLOOD = (os.path.abspath(a) for a in sys.argv[1:3])


def write(folder, name, text):
    path = os.path.join(folder, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as out:
        out.write(text if isinstance(text, bytes) else text.encode())
    return path


def run(*command, cwd=None):
    p = subprocess.run(command, capture_output=True, cwd=cwd)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def moonbind(script, *more, cwd=None):
    return run(MOONBIND, "build", script, "--blood", BLOOD, *more, cwd=cwd)


def good(result):
    assert result[0] == 0, result[1] + result[2]
    return result[1]


GAME = """local physics = require("blood/physics")
local helper = require("sub.helper")
print(physics.distance(1.0, 4.0), helper.double(4))
print(physics.describe("a ball", 2.5), physics.speed(10, 4))
local v, err = physics.speed(10, 0)
print(v, err.time)
print(pcall(physics.distance, "far", 1))
local w = physics.World.new(10.0)
print(w:add(2), w:count(), w:height(0), w:height(1))
physics.distance("far", 1)
"""


def physics(tmp):
    shutil.copytree(PHYSICS, os.path.join(tmp, "work/physics"))
    script = write(tmp, "work/game.lua", GAME)
    write(tmp, "work/sub/helper.lua", 'return { double = function(x) return require("blood/physics").distance(x, 3 * x) end }')
    status, out, err = moonbind("game.lua", cwd=os.path.join(tmp, "work"))
    assert status == 0, err
    assert err == "", err
    assert sorted(os.listdir(os.path.join(tmp, "work"))) == [".moonbind", "game", "game.lua", "physics", "sub"]
    os.mkdir(os.path.join(tmp, "away"))
    app = shutil.move(os.path.join(tmp, "work/game"), os.path.join(tmp, "away/game"))
    shutil.move(os.path.join(tmp, "work"), os.path.join(tmp, "gone"))
    status, out, err = run(app, cwd=os.path.join(tmp, "away"))
    assert out.split("\n") == [
        "3.0\t8.0", "a ball moves at 2.5 m/s\t2.5", "nil\t0.0",
        "false\tbad argument #1 to 'blood/physics.distance' (number expected, got string)", "0\t1\t2.0\tnil", ""], out
    assert status == 1 and "game.lua:10: bad argument #1 to 'distance' (number expected, got string)" in err, err

    # Another script: a file beside it, one inside the program, and the package.
    other = write(tmp, "other/other.lua", """local near, inside = require("near"), require("sub.helper")
print(near, inside.double(1), require("blood/physics").distance(1, 2))""")
    write(tmp, "other/near.lua", "return 'near'")
    assert good(run(app, other)) == "near\t2.0\t1.0\n"
    assert good(run(app, "other.lua", cwd=os.path.dirname(other))) == "near\t2.0\t1.0\n"
    status, _, err = run(app, "nowhere.lua", cwd=tmp)
    assert status == 1 and "nowhere.lua" in err, err


def handles(tmp):
    app = os.path.join(tmp, "app")
    script = write(tmp, "s.lua", "local physics = require('blood/physics')")
    assert moonbind(script, "-o", app, "--path", os.path.dirname(PHYSICS)) == (0, "", "")
    good(run(sys.executable, os.path.join(HERE, "run.py"), app, "--made"))


def bags(tmp):
    shutil.copytree(os.path.join(HERE, "bags"), os.path.join(tmp, "bags"))
    script = shutil.copy(os.path.join(HERE, "bags.lua"), tmp)
    assert moonbind(script, "-o", os.path.join(tmp, "b")) == (0, "", "")
    assert good(run(os.path.join(tmp, "b"))) == "ok\n"


SPEED = """local calls = require("blood/calls")
local n, mode = %d, "%s"
local t = calls.Tree.new("t")
for i = 1, 1000 do t:add(i) end
local count = 0
if mode == "direct" then calls.sum(n, function(i) count = count + 1; return i end)
elseif mode == "host call" then for i = 1, n // 1000 do t:for_each(function() count = count + 1 end) end
else local one = calls.Tree.new("one"); one:add(1); for i = 1, n do one:for_each(function() count = count + 1 end) end end
assert(count == n)
"""


def calls(tmp):
    shutil.copytree(os.path.join(HERE, "calls"), os.path.join(tmp, "calls"))
    script = shutil.copy(os.path.join(HERE, "calls.lua"), tmp)
    app = os.path.join(tmp, "c")
    assert moonbind(script, "-o", app) == (0, "", "")
    assert good(run(app)) == "ok\n"
    # A Blood function that never ends after an error has to end the program.
    status, _, err = run(app, write(tmp, "endless.lua", "require('blood/calls')['until'](function() error('x') end)"))
    assert status == 101 and "still_called_after_an_error" in err, err
    for mode in ["direct", "host call", "host call for each"]:
        took = {}
        for n in [1000, 1000000]:
            start = time.monotonic()
            p = subprocess.Popen([app, write(tmp, "speed.lua", SPEED % (n, mode))])
            _, status, usage = os.wait4(p.pid, 0)
            took[n] = time.monotonic() - start
            assert status == 0 and usage.ru_maxrss < 40000, usage.ru_maxrss
        print("%s: %.0f ns for each Lua function" % (mode, (took[1000000] - took[1000]) * 1000))


class Upper(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.sendall(self.request.recv(1000).upper())


def access(tmp):
    for name in ["outside", "inside"]:
        shutil.copytree(os.path.join(HERE, "access", name), os.path.join(tmp, name))
    text = open(os.path.join(HERE, "access.lua")).read()
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), Upper) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        for allowed in ["", "fs", "net", "fs,net"]:
            script = write(tmp, "access.lua", "local PORT, FOLDER, ALLOWED = %d, %r, %r " % (server.server_address[1], tmp, allowed) + text)
            app = os.path.join(tmp, "app")
            status, _, err = moonbind(script, "-o", app, *(["--allow", allowed] if allowed else []))
            assert status == 0, err
            assert ("outside.read: needs files. Allow them with --allow fs" in err) == ("fs" not in allowed), err
            assert ("outside.ask: needs the network. Allow it with --allow net" in err) == ("net" not in allowed), err
            assert "outside.now: needs std.sys.Clock" in err and "outside.home: needs std.sys.Env" in err, err
            assert good(run(app)) == "ok\n", allowed
            # Whatever another script says, the program can't do more.
            other = write(tmp, "other.lua", "local o = require('blood/outside') print(o.read ~= nil, o.ask ~= nil, #arg)")
            out = run(app, other, "--allow", "fs,net")[1]
            assert out.startswith("%s\t%s" % (str("fs" in allowed).lower(), str("net" in allowed).lower())) or out == "", out
        server.shutdown()


def json(tmp):
    shutil.copytree(os.path.join(HERE, "native_json"), os.path.join(tmp, "native_json"))
    script = shutil.copy(os.path.join(HERE, "json.lua"), tmp)
    write(tmp, "workspace.blood", 'Workspace { members: ["native_json"] }')
    good(run(BLOOD, "build", "native_json.main", "-o", "native", cwd=tmp))
    assert moonbind(script, "-o", os.path.join(tmp, "j")) == (0, "", "")
    got = good(run(os.path.join(tmp, "j")))
    assert got.count("\n") == 13 and got == good(run(os.path.join(tmp, "native"))), got


def values(tmp):
    app = os.path.join(tmp, "values")
    for name in ["values", "native"]:
        shutil.copytree(os.path.join(HERE, name), os.path.join(tmp, "blood", name))
    shutil.copy(os.path.join(HERE, "values.lua"), os.path.join(tmp, "blood"))
    write(tmp, "blood/workspace.blood", 'Workspace { members: ["values", "native"] }')
    good(run(BLOOD, "build", "native.main", "-o", "native.out", cwd=os.path.join(tmp, "blood")))
    status, _, err = moonbind(os.path.join(tmp, "blood/values.lua"), "-o", app)
    assert status == 0 and err == "", err
    got = good(run(app))
    assert got.count("\n") == 300 and got == good(run(os.path.join(tmp, "blood/native.out")))
    memory(app, tmp)


SHAPES = """local shapes = require("blood/shapes")
assert(shapes.numbers(-1, 2, 0.5) == 1.5)
assert(select("#", shapes.nothing()) == 0)
assert(shapes.maybe("a", true) == "a" and shapes.maybe("a", false) == nil and shapes.maybe(nil, true) == nil)
assert(shapes.color("Green") == "Green")
local s = shapes.size({ w = 2, h = 3 })
assert(s:area() == 6 and shapes.Size.area({ w = 5 }) == 5)
shapes.grow(s)
assert(s.w == 3 and s:area() == 9)
local p = shapes.nested({ at = { x = 1, y = 2 }, color = "Red" })
assert(p.x == 1 and getmetatable(p) == nil, "its package isn't required, so it has no methods")
assert(shapes.first("abc") == "a")
assert(shapes.closure(function(a, b) return a + b end) == 3)
assert(shapes.half(4) == 2 and select(2, shapes.half(3)) == "Red" and not pcall(shapes.half, 100))
assert(shapes.shape(1) ~= shapes.find_shape(1) and shapes.secret() and shapes.list == nil)
assert(not pcall(shapes.pen, {}) and not pcall(shapes.use_up, {}) and not pcall(shapes.view_of, {}))
print("fine")
"""


def shapes(tmp):
    for name in ["shapes", "shared"]:
        shutil.copytree(os.path.join(HERE, "list", name), os.path.join(tmp, name))
    script = write(tmp, "s.lua", SHAPES)
    status, _, err = moonbind(script, "-o", os.path.join(tmp, "s"))
    assert status == 0, err
    assert re.findall(r":(\d+): Lua doesn't get shapes\.(\w+): (.*)", err) == [("15", "list", "`xs` is a list")], err
    assert good(run(os.path.join(tmp, "s"))) == "fine\n"
    bound = set(re.findall(r"^  (?:direct|host call) +([\w.]+)", good(moonbind(script, "--list")), re.M))
    unused = {n for n in bound if not re.search(r"[.:]%s\(|\.%s, " % ((n.split(".")[-1],) * 2), SHAPES)}
    assert len(bound) == 17 and not unused, unused


STD = ["json", "num", "text", "path", "time", "hash", "bytes", "url"]
COUNT = """local function count(t)
    local n = 0
    for k, f in pairs(t) do n = n + (type(f) == "function" and 1 or k ~= "__index" and count(f) or 0) end
    return n
end
"""


def std(tmp):
    lines = ["print('%s', count(require('blood/std/%s')))\n" % (m, m) for m in STD]
    script = write(tmp, "std.lua", COUNT + "".join(lines) + "local path = require('blood/std/path')\nprint(path.join('a', 'b'), path.parent('a/b'))")
    status, _, err = moonbind(script, "-o", os.path.join(tmp, "std"))
    assert status == 0, err
    listed = re.findall(r"^(\d+) direct, (\d+) host", good(moonbind(script, "--list")), re.M)
    want = ["%s\t%s" % m for m in zip(STD, [int(a) + int(b) for a, b in listed], strict=True)] + ["a/b\ta", ""]
    assert good(run(os.path.join(tmp, "std"))).split("\n") == want, want


def texts(tmp):
    """Without a package, too: then it is just Blood Moon with a script."""
    odd = "".join(chr(c) for c in range(1, 0x180) if c not in (10, 13, 34, 92)) + "$x ${y} $$ {z} € 😀 \u2028"
    lines = ["local n = 0"] + ['n = n + #"%d: $a \\\\ \\"text\\""' % i for i in range(30000)] + ["print(n)"]
    script = write(tmp, "odd.lua", "#!/usr/bin/env lua\nlocal s = \"%s\"\r\nprint(#s, s)\n" % odd + "print(require('big'), ...)")
    write(tmp, "big.lua", "\n".join(lines).replace("print(n)", "return n"))
    status, _, err = moonbind(script, cwd=tmp)
    assert status == 0, err
    p = subprocess.run([os.path.join(tmp, "odd")], capture_output=True)
    want = "%d\t%s\n%d\n" % (len(odd.encode()), odd, sum(len('%d: $a \\ "text"' % i) for i in range(30000)))
    assert p.stdout == want.encode(), (p.stdout[-40:], p.stderr)


def mistakes(tmp):
    shutil.copytree(PHYSICS, os.path.join(tmp, "physics"))
    use = 'local p = require("blood/physics")\n'

    def refused(want, script, *more):
        status, _, err = moonbind(script, *more, cwd=tmp)
        assert status != 0 and want in err, (want, err)

    bad = write(tmp, "bad.lua", use.encode() + b"print('\xff')")
    refused("bad.lua isn't UTF-8", bad)
    plain = write(tmp, "plain.lua", use)
    refused("plain.lua is a script", plain, "-o", plain)
    assert open(plain).read() == use
    refused("is a folder", write(tmp, "physics.lua", use))
    refused("isn't Blood Moon's folder", plain, "--bloodmoon", tmp)
    refused("wrong.lua:2", write(tmp, "wrong.lua", use + "local = 1"))
    write(tmp, "many/package.blood", 'Package { name: "many" }')
    write(tmp, "many/many.blood", "namespace many\npub struct T { priv n: u64 }\n" + "".join("pub fn f%d() -> T { T { n: %d } }\n" % (i, i) for i in range(1001)))
    refused("1001 functions with handles, and a program can have 1000", write(tmp, "m.lua", 'require("blood/many")'))
    alone = shutil.copy(MOONBIND, os.path.join(tmp, "alone"))
    status, _, err = run(alone, "build", plain, "--blood", BLOOD, cwd=tmp)
    assert status == 1 and "--bloodmoon" in err, err


MEMORY = """local values = require("blood/values")
local new, unit, twice, fail = values.Vec2.new, values.unit, values.twice, values.fail_as
local keep
for i = 1, %d do
    keep = new(i, 1):plus({ x = 1, y = 2 })
    keep = unit(i)
    keep = twice("text number " .. i)
    keep = select(2, fail(4))
end
print(keep.at)
"""


def memory(app, tmp):
    used = {}
    for calls in [10000, 100000, 1000000]:
        p = subprocess.Popen([app, write(tmp, "m%d.lua" % calls, MEMORY % calls)], stdout=subprocess.DEVNULL)
        _, status, usage = os.wait4(p.pid, 0)
        assert status == 0
        used[calls] = usage.ru_maxrss / 1024
    print("memory after 10,000, 100,000 and 1,000,000 rounds: %s MB" % ", ".join("%.1f" % m for m in used.values()))
    assert used[1000000] < used[100000] + 5, used


def main():
    tests = [std, handles, bags, calls, access, json, physics, values, shapes, texts, mistakes]
    wanted = sys.argv[3:]
    failed = 0

    def one(test):
        start = time.monotonic()
        with tempfile.TemporaryDirectory() as tmp:
            test(tmp)
        return time.monotonic() - start

    # A build uses several cores itself.
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        jobs = [(t, pool.submit(one, t)) for t in tests if not wanted or t.__name__ in wanted]
        for test, job in jobs:
            try:
                took = job.result()
                print("ok   %s (%.0f s)" % (test.__name__, took))
            except Exception as e:
                failed += 1
                print("FAIL %s: %s: %s" % (test.__name__, type(e).__name__, e))
    sys.exit(1 if failed else 0)


main()
