#!/usr/bin/env python3
"""Tests calls from Blood to Lua: tests/moonbind/lua.py MOONBIND BLOOD

- calls: right and wrong values, errors in Lua, memory and speed (lua/app), with the package that moonbind makes of rules.lua
- refused: calls that must not compile
- odd: unusual functions, names and comments, and a script that needs others (odd-names.lua, lua/odd)
- shapes: lists and structs (shapes.lua, lua/shapes)
- example: examples/moonbind/rules and orders work, and their packages are what moonbind makes of the scripts
- uses: a script that uses Blood packages itself (uses.lua, lua/uses), with handles, errors, memory and speed
- inside: the scripts for `moonbind build` do the same inside a function that Blood calls
- folders: packages inside and outside of the project that need each other, and one without handles
- access: with each --allow, which functions with files and the network there are, what Blood says about them, and errors
- own: a script with one of Blood's own packages. Needs the network once
- together: two packages in one program
- within: a project with Blood Moon in it
- again: a package is made anew, and folders of others stay as they are
- mistakes: what moonbind says to scripts that it can't use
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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
LUA = os.path.join(HERE, "lua")
MOONBIND, BLOOD = (os.path.abspath(a) for a in sys.argv[1:3])

# What `blood check` says to these calls
REFUSED = [
    ('let _ = rules.damage(mut lua, "ten", 3)?', "expected `f64`, found `str`"),
    ("let _ = rules.damage(mut lua, 10.0)?", "expected 3 arguments, got 2"),
    ("let s: str = rules.damage(mut lua, 10.0, 3)?", "expected `str`, found `f64`"),
    ("rules.damage(mut lua, 10.0, 3)", "raises `moonbind_run.LuaError`, which is not handled"),
    ("let _ = rules.dammage(mut lua, 10.0, 3)?", "did you mean rules.damage?"),
    ("let s: str = rules.greet(mut lua)?", "expected 2 arguments, got 1"),
    ('let v: Vec<fn() -> ()> = rules.greet(mut lua, "Ann")?', "rejected"),
]


# What moonbind says to the odd script
NOTES = """odd-names.lua:52: 'list' of 'unknown' is 'table<string, string>', which moonbind doesn't know. The type is checked when it runs
odd-names.lua:53: 'who' of 'unknown' is 'Player', which moonbind doesn't know. The type is checked when it runs
odd-names.lua:54: 'unknown' has no parameter 'nmae'
odd-names.lua:55: 'unknown' returns 'Player', which moonbind doesn't know. The type is checked when it runs
odd-names.lua:58: 'half' returns 'Player', which moonbind doesn't know. The type is checked when it runs
odd-names.lua:80: Blood doesn't get 'method': it is a method
odd-names.lua:81: Blood doesn't get 'dots': it takes `...`
odd-names.lua:82: Blood doesn't get 'main': in Blood, `main` is the start of a program
odd-names.lua:83: Blood doesn't get 'Option': in Blood, `Option` is something else
odd-names.lua:84: Blood doesn't get 'moonbind_run': in Blood, `moonbind_run` is something else
odd-names.lua:86: Blood doesn't get 'sub.f': it is in a table inside the table
"""

SHAPES = """shapes.lua:30: 'none' returns 'Bare', a class without ---@field. The type is checked when it runs
shapes.lua:16: 'Player' in Blood has no field 'bag': it is 'table<string, integer>', which moonbind doesn't know
shapes.lua:17: 'Player' in Blood has no field '[integer]': Blood can't have a name like that
shapes.lua:21: the class 'my.node' is 'my_node' in Blood
parts/items.lua:7: 'Item' in Blood has no field 'owner': a struct can't have itself inside, only in a list
"""

MISTAKES = [
    ("a.lua", "local M = {}\nfunction M.f( end\nreturn M", "a.lua:2: "),
    ("a.lua", "local M = {}\nlocal w = require('blood/nope')\nfunction M.f() end return M", "a.lua:2: no package 'nope'"),
    ("a.lua", "local w = require('blood/physics/Nope')\nreturn { f = function() end }", "a.lua:1: the package 'physics' has no public 'physics.Nope'"),
    ("physics.lua", "local w = require('blood/physics')\nreturn { f = function() end }", "physics.lua uses a Blood package that is named 'physics', too"),
    ("a.lua", "return 5", "a.lua doesn't end with `return` and a table of functions"),
    ("a.lua", "return { n = 1 }", "a.lua has no functions that Blood can call"),
    ("a.lua", "return { f = function(...) end }", "a.lua:1: Blood doesn't get 'f': it takes `...`\n"),
    ("a.lua", b"return { f = function() return '\xff' end }", "a.lua isn't UTF-8"),
    ("string.lua", "return { f = function() end }", "Lua has a library named 'string' already"),
    ("match.lua", "return { f = function() end }", "a Blood package can't be named 'match'"),
]


def run(folder, *args):
    p = subprocess.run(args, cwd=folder, capture_output=True, text=True, timeout=300)
    return p.returncode, p.stdout + p.stderr


def write(folder, name, text):
    path = os.path.join(folder, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(text if isinstance(text, bytes) else text.encode())
    return path


PACKAGES = ["--path", os.path.join(ROOT, "examples/moonbind"), "--path", HERE, "--blood", BLOOD]


def make(root, script, out, bloodmoon=ROOT, more=()):
    """Makes a package, and puts what moonbind prints into the workspace. Returns what it says."""
    status, text = run(root, MOONBIND, "package", script, "-o", out, "--bloodmoon", bloodmoon, *more)
    assert status == 0, text
    path = os.path.join(root, "workspace.blood")
    with open(path) as f:
        workspace = f.read()
    lines = re.search(r"In the `members` of (.*):\n    (.*)\n", text)
    assert os.path.samefile(lines[1], path), text
    write(root, "workspace.blood", workspace.replace("]", ", %s]" % lines[2]))
    return text


def project(root, app):
    shutil.copytree(os.path.join(LUA, app), os.path.join(root, "app"))
    write(root, "workspace.blood", 'Workspace { members: ["app"] }\n')


def start(root, name):
    status, text = run(root, BLOOD, "build", name + ".main", "--opt", "3", "-o", "a.out")
    assert status == 0, text
    status, text = run(root, os.path.join(root, "a.out"))
    assert status == 0 and text.endswith("ok\n"), text
    return text


def calls(root):
    project(root, "app")
    make(root, os.path.join(LUA, "rules.lua"), "lua/rules")
    return start(root, "lua_app")


def refused(root, line, want):
    project(root, "app")
    make(root, os.path.join(LUA, "rules.lua"), "lua/rules")
    path = os.path.join(root, "app/src/main.blood")
    with open(path) as f:
        source = f.read()
    first = "    let lua = moonbind_run.new_lua()?\n"
    assert first in source
    write(root, "app/src/main.blood", source.replace(first, first + "    " + line + "\n", 1))
    status, text = run(root, BLOOD, "check")
    assert status != 0 and want in text, text


def odd(root):
    project(root, "odd")
    text = make(root, os.path.join(LUA, "odd-names.lua"), "lua/odd")
    assert text.replace(LUA + "/", "").endswith("\n" + NOTES), text
    start(root, "odd_app")


def shapes(root):
    project(root, "shapes")
    text = make(root, os.path.join(LUA, "shapes.lua"), "lua/shapes")
    assert text.replace(LUA + "/", "").endswith("\n" + SHAPES), text
    return start(root, "shapes_app")


def uses(root):
    project(root, "uses")
    # The work folder is beside the script.
    shutil.copy(os.path.join(LUA, "uses.lua"), root)
    shutil.copytree(os.path.join(LUA, "parts"), os.path.join(root, "parts"))
    text = make(root, "uses.lua", "lua/uses", more=PACKAGES)
    assert "uses.lua:62: Blood doesn't get 'new_lua': the package has something else with this name\n" in text, text
    assert sorted(os.listdir(os.path.join(root, "lua"))) == ["bloodmoon", "moonbind_run", "physics", "uses"]
    return start(root, "uses_app")


INSIDE = """namespace app
pub fn main() -> u8 {
    provide { std.sys.Host } {
        try { let lua = whole.new_lua()?; whole.all(mut lua)?; std.sys.Stdio.eprintln("ok"); 0 } catch { moonbind_run.LuaError { message } => { std.sys.Stdio.eprintln(message); 1 } }
    }
}
"""


def inside(root, name):
    with open(os.path.join(HERE, name + ".lua")) as f:
        script = f.read().replace(name + ".lua:", "whole.lua:")
    # On the first line, so that all others keep their numbers.
    write(root, "whole.lua", "local M = {} function M.all() " + script + "\nend\nreturn M\n")
    write(root, "app/package.blood", 'Package { name: "app", entry: "app.main", deps: [Dep { name: "whole" }, Dep { name: "moonbind_run", allow_ffi: true }] }\n')
    write(root, "app/src/main.blood", INSIDE)
    write(root, "workspace.blood", 'Workspace { members: ["app"] }\n')
    make(root, "whole.lua", "lua/whole", more=PACKAGES)
    start(root, "app")


class Upper(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.sendall(self.request.recv(1000).upper())


ACCESS = """local o = require("blood/outside")
local M = {}
local function good(v, e) return v or error(e.path .. ": " .. e.kind, 0) end
---@param path string
---@return string
function M.read(path) return good(o.read(path)) end
---@param port integer
---@param line string
---@return string
function M.ask(port, line) return (o.ask(port, line)) or error("no answer", 0) end
---@return integer
function M.double() return o.double(4) end
---@return boolean
function M.never() return o.now == nil and o.home == nil end
return M
"""

ACCESS_APP = """namespace app
fn error_of(r: Result<str, moonbind_run.LuaError>) -> str { match r { .Ok(t) => t.clone(), .Err(e) => e.message.clone() } }
fn go()%s fails { moonbind_run.LuaError } {
    let lua = access.new_lua()?
    assert access.double(mut lua)? == 8 && access.never(mut lua)?
    std.sys.Stdio.eprintln(error_of(try access.read(mut lua, %s)))
    std.sys.Stdio.eprintln(error_of(try access.read(mut lua, "/nothing/there")))
    std.sys.Stdio.eprintln(error_of(try access.ask(mut lua, %d, "hello")))
    std.sys.Stdio.eprintln(error_of(try access.ask(mut lua, 1, "hello")))
    assert access.double(mut lua)? == 8
}
pub fn main() { provide { std.sys.Host } { try { go()? } catch { moonbind_run.LuaError { message } => std.sys.Stdio.eprintln(message) } } }
"""


def access(root, allow):
    fs, net = "fs" in allow, "net" in allow
    needs = [n for n, there in [("std.sys.Fs", fs), ("std.sys.Net", net), ("std.sys.Clock", fs and net)] if there]
    more = ["--path", os.path.join(HERE, "access"), "--blood", BLOOD] + (["--allow", allow] if allow else [])
    write(root, "access.lua", ACCESS)
    write(root, "text", "some text")
    write(root, "workspace.blood", 'Workspace { members: ["app"] }\n')
    text = make(root, "access.lua", "lua/access", more=more)
    assert ("Lua doesn't get outside.read: needs files. Allow them with --allow fs" in text) == (not fs), text
    assert ("Lua doesn't get outside.ask: needs the network. Allow it with --allow net" in text) == (not net), text
    dep = re.search(r'Dep { name: "access".*}', text)[0]
    assert dep == 'Dep { name: "access", caps: [.Clock, .Fs, .Net] }', text
    with open(os.path.join(root, "lua/access/src/access.blood")) as f:
        code = f.read()
    rows = re.findall(r"\npub fn (\w+)\(mut lua: Lua.*?(?: needs { (.*?) })? fails", code)
    assert [n for n, _ in rows] == ["read", "ask", "double", "never"], rows
    assert all(sorted(filter(None, r.split(", "))) == sorted(needs) for _, r in rows), rows
    assert "pub fn new_lua() -> Lua fails" in code
    write(root, "app/package.blood", 'Package { name: "app", entry: "app.main", deps: [%s, Dep { name: "moonbind_run", allow_ffi: true }] }\n' % dep)
    if "\n    blood pkg lock\n" in text:
        status, said = run(root, BLOOD, "pkg", "lock")
        assert status == 0, said
    none = "attempt to call a nil value (field '%s')"
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), Upper) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        values = '"%s"' % os.path.join(root, "text"), server.server_address[1]
        write(root, "app/src/main.blood", ACCESS_APP % (" needs { %s }" % ", ".join(needs + ["std.sys.Stdio"]), *values))
        status, said = run(root, BLOOD, "run", "app.main")
        server.shutdown()
    want = ["some text", "/nothing/there: No such file or directory"] if fs else ["access.lua:6: " + none % "read"] * 2
    want += ["HELLO", "no answer"] if net else ["access.lua:10: " + none % "ask"] * 2
    assert status == 0 and said.splitlines() == want, said
    for n in needs:
        write(root, "app/src/main.blood", ACCESS_APP % (" needs { %s }" % ", ".join([o for o in needs if o != n] + ["std.sys.Stdio"]), *values))
        status, said = run(root, BLOOD, "check")
        assert status != 0 and "this call needs `%s`" % n in said, said
    if allow:
        status, said = run(root, MOONBIND, "package", "access.lua", "-o", "lua/access", "--bloodmoon", ROOT, *more[:-2])
        assert status == 0, said
        for name in ["access", "blood_packages"]:
            with open(os.path.join(root, "lua/access/src/%s.blood" % name)) as f:
                assert " needs {" not in f.read(), name


def own(root):
    write(root, "whole.lua", """local v = require("blood/semver").Version
local M = {}
function M.all() assert(v.parse("1.2.3-a"):is_prerelease() and v.parse("1.2.3"):formatted_len() == 5) end
return M""")
    write(root, "app/package.blood", 'Package { name: "app", entry: "app.main", deps: [Dep { name: "whole" }, Dep { name: "moonbind_run", allow_ffi: true }] }\n')
    write(root, "app/src/main.blood", INSIDE)
    write(root, "workspace.blood", 'Workspace { members: ["app"] }\n')
    text = make(root, "whole.lua", "lua/whole", more=["--blood", BLOOD, "--allow", "fs"])
    assert text.endswith("\nThen, as it needs one of Blood's own packages:\n    blood pkg lock\n"), text
    status, text = run(root, BLOOD, "pkg", "lock")
    assert status == 0, text
    start(root, "app")
    write(root, "plain.lua", "return { f = function() end }")
    status, text = run(root, MOONBIND, "package", "plain.lua", "-o", "lua/plain", "--bloodmoon", ROOT, "--allow", "fs")
    assert status == 0 and "--allow does nothing: plain.lua uses no Blood package\n" in text, text


def folders(root):
    here = os.path.join(root, "project")
    write(root, "far/util/package.blood", 'Package { name: "util", caps: [], deps: [Dep { name: "base", source: .Path { path: "../base" } }, Dep { name: "near", source: .Path { path: "../../project/near" } }] }\n')
    write(root, "far/util/util.blood", "namespace util\npub fn six() -> i64 { base.two() * near.three() }\n")
    write(root, "far/base/package.blood", 'Package { name: "base", caps: [] }\n')
    write(root, "far/base/base.blood", "namespace base\npub fn two() -> i64 { 2 }\n")
    write(here, "near/package.blood", 'Package { name: "near", caps: [] }\n')
    write(here, "near/near.blood", "namespace near\npub fn three() -> i64 { 3 }\n")
    write(here, "whole.lua", 'local u = require("blood/util")\nlocal M = {}\nfunction M.all() assert(u.six() == 6) end\nreturn M')
    write(here, "app/package.blood", 'Package { name: "app", entry: "app.main", deps: [Dep { name: "whole" }, Dep { name: "moonbind_run", allow_ffi: true }] }\n')
    write(here, "app/src/main.blood", INSIDE)
    write(here, "workspace.blood", 'Workspace { members: ["app"] }\n')
    more = ["--path", os.path.join(root, "far"), "--blood", BLOOD]
    make(here, "whole.lua", "lua/whole", more=more)
    assert sorted(os.listdir(os.path.join(here, "lua"))) == ["base", "bloodmoon", "moonbind_run", "util", "whole"]
    start(here, "app")
    status, text = run(here, MOONBIND, "package", "whole.lua", "-o", "lua/whole", "--bloodmoon", ROOT, *more)
    assert status == 0 and text == "whole: 1 function\n", text
    # Without Blood packages, nothing of them is left.
    write(here, "whole.lua", "return { all = function() end }")
    status, text = run(here, MOONBIND, "package", "whole.lua", "-o", "lua/whole", "--bloodmoon", ROOT)
    assert status == 0 and os.listdir(os.path.join(here, "lua/whole/src")) == ["whole.blood"], text


def example(root, name, functions, want, *more):
    folder = os.path.join(ROOT, "examples/moonbind", name)
    for part in ["src", "tools/moonbind/run/src"]:
        shutil.copytree(os.path.join(ROOT, part), os.path.join(root, part))
    # The work folder of moonbind isn't in git.
    shutil.copytree(folder, os.path.join(root, "examples/moonbind", name), ignore=shutil.ignore_patterns(".moonbind"))
    for part in ["package.blood", "tools/moonbind/run/package.blood"]:
        shutil.copy(os.path.join(ROOT, part), os.path.join(root, part))
    write(root, "workspace.blood", 'Workspace { members: [".", "tools/moonbind/run", "examples/moonbind/%s", "examples/moonbind/%s/lua"] }\n' % (name, name))
    path = os.path.join(root, "examples/moonbind", name)
    status, text = run(path, MOONBIND, "package", name + ".lua", "-o", "lua", "--bloodmoon", root, *more)
    assert status == 0 and text == "%s: %d functions\n" % (name, functions), text
    files = ["package.blood"] + ["src/" + f for f in os.listdir(os.path.join(path, "lua/src"))]
    assert sorted(os.listdir(os.path.join(folder, "lua/src"))) == sorted(os.listdir(os.path.join(path, "lua/src")))
    for f in files:
        with open(os.path.join(folder, "lua", f)) as old, open(os.path.join(path, "lua", f)) as new:
            assert old.read() == new.read(), f + " is old. Run moonbind package again"
    status, text = run(root, BLOOD, "run", name + "_app.main")
    assert status == 0 and text == want, text


ORDERS = """2 bread: 6.4
20 apple: 8.0
no price for tea
this is no JSON: {"item"
"""

EXAMPLE = """Ann has 70 of 100 points
Ann has 100 of 100 points
Bob: 5
Ann: 12
rules.lua:23: Ann can't take -1 points
"""

TOGETHER = """namespace app
pub fn main() -> u8 {
    provide { std.sys.Host } {
        try {
            let lua = moonbind_run.new_lua()?
            let a: str = one.f(mut lua)?
            let b: str = %s.f(mut lua)?
            std.sys.Stdio.eprintln("$a $b")
            0
        } catch { moonbind_run.LuaError { message } => { std.sys.Stdio.eprintln(message); 1 } }
    }
}
"""


def together(root):
    deps = 'Package { name: "app", entry: "app.main", deps: [Dep { name: "one" }, Dep { name: "%s" }, Dep { name: "moonbind_run", allow_ffi: true }] }\n'
    get = "local h = require('help')\nreturn { f = function() return h.name() end }"
    write(root, "a/one.lua", get)
    write(root, "a/two.lua", get)
    write(root, "a/help.lua", "return { name = function() return 'a' end }")
    write(root, "b/three.lua", get)
    write(root, "b/help.lua", "return { name = function() return 'b' end }")
    write(root, "workspace.blood", 'Workspace { members: ["app"] }\n')
    write(root, "app/package.blood", deps % "two")
    write(root, "app/src/main.blood", TOGETHER % "two")
    make(root, "a/one.lua", "lua/one")
    make(root, "a/two.lua", "lua/two")
    make(root, "b/three.lua", "lua/three")
    status, text = run(root, BLOOD, "run", "app.main")
    assert status == 0 and text == "a a\n", text
    write(root, "app/package.blood", deps % "three")
    write(root, "app/src/main.blood", TOGETHER % "three")
    status, text = run(root, BLOOD, "run", "app.main")
    assert status == 1 and "two packages have different scripts named help.lua" in text, text


def within(root):
    """A project that has Blood Moon in it, which then isn't copied."""
    moon = os.path.join(root, "moon")
    shutil.copytree(os.path.join(ROOT, "src"), os.path.join(moon, "src"))
    shutil.copytree(os.path.join(ROOT, "tools/moonbind/run"), os.path.join(moon, "tools/moonbind/run"))
    shutil.copy(os.path.join(ROOT, "package.blood"), moon)
    project(root, "odd")
    make(root, os.path.join(LUA, "odd-names.lua"), "lua/odd", moon)
    assert os.listdir(os.path.join(root, "lua")) == ["odd"]
    start(root, "odd_app")


def again(root):
    write(root, "workspace.blood", "Workspace { members: [\"x\"] }\n")
    write(root, "a.lua", "return { f = function() end }")
    write(root, "b.lua", "return { g = function() end }")
    make(root, "a.lua", "lua/x")
    status, text = run(root, MOONBIND, "package", "a.lua", "-o", "lua/x", "--bloodmoon", ROOT)
    assert status == 0 and text == "a: 1 function\n", text
    write(root, "lua/x/src/own.blood", "namespace a\n")
    status, text = run(root, MOONBIND, "package", "b.lua", "-o", "lua/x", "--bloodmoon", ROOT)
    assert status == 0 and sorted(os.listdir(os.path.join(root, "lua/x/src"))) == ["b.blood", "own.blood"], text
    for folder in ["own", "lua2/bloodmoon"]:
        write(root, folder + "/notes.txt", "mine")
        out = "own" if folder == "own" else "lua2/x"
        status, text = run(root, MOONBIND, "package", "a.lua", "-o", out, "--bloodmoon", ROOT)
        assert status == 1 and "exists, and moonbind didn't make it" in text, text
        assert os.listdir(os.path.join(root, folder)) == ["notes.txt"]
    assert os.listdir(os.path.join(root, "lua2")) == ["bloodmoon"]


def mistake(root, name, script, want):
    write(root, name, script)
    status, text = run(root, MOONBIND, "package", name, "-o", "out", "--bloodmoon", ROOT, *PACKAGES)
    assert status == 1 and want in text and sorted(set(os.listdir(root)) - {".moonbind"}) == [name], text


def attempt(test):
    name, f, *args = test
    with tempfile.TemporaryDirectory() as root:
        try:
            return name, True, f(os.path.realpath(root), *args) or ""
        except Exception as e:
            return name, False, "%s: %s\n" % (type(e).__name__, e)


def main():
    # What measures the speed runs alone.
    results = [attempt(("calls", calls)), attempt(("uses", uses))]
    tests = [("odd", odd), ("shapes", shapes), ("example: rules", example, "rules", 3, EXAMPLE), ("example: orders", example, "orders", 2, ORDERS, "--blood", BLOOD), ("together", together), ("within", within), ("again", again)]
    tests += [("folders", folders), ("own", own)]
    tests += [("access: " + (allow or "nothing"), access, allow) for allow in ["", "fs", "net", "fs,net"]]
    tests += [("inside: " + name, inside, name) for name in ["calls", "bags", "handles", "values", "json"]]
    tests += [("refused: " + line, refused, line, want) for line, want in REFUSED]
    tests += [("mistake: " + want.strip(), mistake, name, text, want) for name, text, want in MISTAKES]
    with concurrent.futures.ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        results += pool.map(attempt, tests)
    for name, good, text in results:
        print("%s %s%s" % ("ok  " if good else "FAIL", name, "\n" + text.rstrip() if text else ""))
    sys.exit(not all(good for _, good, _ in results))


main()
