#!/usr/bin/env python3
"""Tests the wrappers of examples/moonbind/app: tests/moonbind/run.py APP [--made]

With --made, APP is a program that moonbind made from a script that requires physics. It must do the same.

- game.lua uses each function of the package.
- handles.lua uses handles wrongly, after they were freed, and in many tasks at once.
- limits.lua shows where in Lua a call works.
- The garbage tests make up to 3.2 GB of structs. Lua must have none at the end, and little memory at any time.
"""
import concurrent.futures
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = """3.0
a ball moves at 2.5 m/s
2.5
nil	0.0
1	1.6078999999999999	nil
false	bad argument #1 to 'blood/physics.distance' (number expected, got string)
false	bad argument #1 to '?' (physics.World expected, got table)
"""
MADE = GAME.replace("argument #1 to '?'", "argument 'w' to 'blood/physics/World.step'")
# Handles don't work here. Direct calls do.
NO_HANDLES = ["mem.scope", "table.sort", "string.gsub", "require, top level", "__gc"]


def run(app, path):
    """The status, output, errors and most memory in MB of a run."""
    p = subprocess.Popen([app, path, "count"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    out, err = p.stdout.read(), p.stderr.read()
    _, status, usage = os.wait4(p.pid, 0)
    p.returncode = os.waitstatus_to_exitcode(status)
    return p.returncode, out, err, usage.ru_maxrss // (1 << 20 if sys.platform == "darwin" else 1 << 10)


def limits_right(out):
    for line in out.splitlines():
        name, kind, *rest = line.split("\t")
        want = kind == "direct" or name not in NO_HANDLES
        if name == "compute task":
            if "can't be copied" not in line:
                return False
        elif (rest == ["works"]) != want or not want and "attempt to wait" not in rest[0]:
            return False
    return len(out.splitlines()) == 30


def main():
    app = os.path.abspath(sys.argv[1])
    made = "--made" in sys.argv
    game = os.path.join(HERE, "../../examples/moonbind/app/game.lua")
    small = lambda out: out == "100 kept, 0 wrong\n"
    tests = [
        (game, lambda out: out == (MADE if made else GAME), 100),
        ("handles.lua", lambda out: out == "ok\n", 100),
        ("limits.lua", limits_right, 100),
        ("garbage.lua", small, 100),
        ("garbage_large.lua", lambda out: out == "done\n", 200),
        ("garbage_mixed.lua", lambda out: out == "40000 kept, 0 wrong\n", 200),
    ]
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        runs = [pool.submit(run, app, os.path.join(HERE, t[0])) for t in tests]
        for (name, right, most), r in zip(tests, runs):
            status, out, err, memory = r.result()
            left = 1 if name == "limits.lua" else 0
            ok = status == 0 and right(out) and memory <= most and err == ("" if made else "%d structs left\n" % left)
            print("%s %s, %d MB" % ("ok  " if ok else "FAIL", os.path.basename(name), memory))
            if not ok:
                bad += 1
                print(out + err)
    sys.exit(bad > 0)


main()
