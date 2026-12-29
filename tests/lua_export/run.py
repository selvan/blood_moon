#!/usr/bin/env python3
"""Runs PulseScript programs in Blood Moon and, exported as Lua source, in C Lua 5.5, and compares them.

    tests/lua_export/run.py --bloodmoon ./bloodmoon --lua lua5.5 [--speed] [name ...]

A program passes when both print the same and end with the same exit status, and when that is also what its
`.out` file says, if it has one. Programs in a `rejected` folder must be refused by both.
"""
import argparse
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
MODULES = {"base", "barrel", "barrel_all", "mod_a", "mod_b", "shapes", "deep"}


def run(cmd, cwd):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=300)
    return p.returncode, p.stdout, p.stderr


def show_diff(a, b):
    a, b = a.splitlines(), b.splitlines()
    for i in range(max(len(a), len(b))):
        x = a[i] if i < len(a) else "<nothing>"
        y = b[i] if i < len(b) else "<nothing>"
        if x != y:
            return f"line {i + 1}: {x!r} and {y!r}"
    return "same text"


def check(args, folder, name, rejected, work):
    """Gives an error text, or None if the program passes."""
    src = os.path.join(folder, name + ".pls")
    out = tempfile.mkdtemp(dir=work)
    # Lua modules are not exported, only copied along.
    for f in os.listdir(folder):
        if f.endswith(".lua"):
            shutil.copy(os.path.join(folder, f), out)
    lua = os.path.join(out, name + ".lua")
    bm = run([args.bloodmoon, "run", src], folder)
    ex = run([args.bloodmoon, "export-lua", src, lua], folder)
    if rejected:
        if "compile error" not in bm[2]:
            return "Blood Moon accepts it"
        if ex[0] == 0 or os.path.exists(lua):
            return "the export accepts it"
        return None
    if ex[0] != 0:
        return "not exported: " + ex[2].strip()
    c = run([args.lua, lua], out)
    if bm[1] != c[1]:
        return "output differs, Blood Moon and C Lua: " + show_diff(bm[1], c[1]) + "\n" + (bm[2] + c[2]).strip()
    if bm[0] != c[0]:
        return f"exit status {bm[0]} in Blood Moon, {c[0]} in C Lua\n" + (bm[2] + c[2]).strip()
    want = os.path.join(folder, name + ".out")
    if os.path.exists(want):
        with open(want) as f:
            expected = f.read()
        if bm[1] != expected:
            return "both differ from the .out file: " + show_diff(bm[1], expected)
    elif bm[0] != 0:
        return "fails in both: " + bm[2].strip()
    return None


def with_modules(folder, work):
    """A copy of a `rejected` folder with the modules one folder up, which its programs import."""
    copy = os.path.join(work, "rejected")
    shutil.copytree(folder, copy)
    up = os.path.dirname(folder)
    for m in os.listdir(up):
        if os.path.splitext(m)[0] in MODULES or m.endswith(".lua"):
            shutil.copy(os.path.join(up, m), copy)
    return copy


def compare(args, work):
    failed = total = 0
    for sub in ["..", "cases", "cases/modules", "unit_tests", "unit_tests/rejected"]:
        folder = os.path.normpath(os.path.join(HERE, sub))
        rejected = sub.endswith("rejected")
        where = with_modules(folder, work) if rejected else folder
        for f in sorted(os.listdir(folder)):
            name, ext = os.path.splitext(f)
            if ext != ".pls" or name in MODULES or (args.names and name not in args.names):
                continue
            total += 1
            err = check(args, where, name, rejected, work)
            failed += err is not None
            print(("FAIL  " if err else "ok    ") + os.path.normpath(os.path.join(sub, name)) + (": " + err if err else ""))
    print(f"{total - failed} of {total} programs pass")
    return failed == 0


def speed(args, work):
    """Times exported code against hand-written Lua that does the same work, both in C Lua."""
    folder = os.path.join(HERE, "speed")
    print(f"{'program':<16}{'exported':>10}{'by hand':>10}{'ratio':>8}")
    good = True
    for f in sorted(os.listdir(folder)):
        name, ext = os.path.splitext(f)
        if ext != ".pls" or (args.names and name not in args.names):
            continue
        lua = os.path.join(work, name + ".lua")
        hand = os.path.join(folder, name + ".lua")
        ex = run([args.bloodmoon, "export-lua", os.path.join(folder, f), lua], folder)
        if ex[0] != 0:
            print(f"FAIL  {name}: {ex[2].strip()}")
            good = False
            continue
        times = {lua: [], hand: []}
        outs = {}
        for _ in range(args.rounds):
            for path in times:
                start = time.perf_counter()
                outs[path] = run([args.lua, path], work)
                times[path].append(time.perf_counter() - start)
        if outs[lua] != outs[hand] or outs[lua][0] != 0:
            print(f"FAIL  {name}: results differ: {outs[lua]} and {outs[hand]}")
            good = False
            continue
        a, b = statistics.median(times[lua]), statistics.median(times[hand])
        print(f"{name:<16}{a:>9.3f}s{b:>9.3f}s{a / b:>8.2f}")
    return good


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bloodmoon", default="bloodmoon")
    ap.add_argument("--lua", default="lua5.5")
    ap.add_argument("--speed", action="store_true", help="time exported against hand-written Lua instead")
    ap.add_argument("--rounds", type=int, default=9)
    ap.add_argument("names", nargs="*")
    args = ap.parse_args()
    for key in ["bloodmoon", "lua"]:
        found = shutil.which(getattr(args, key))
        if not found:
            sys.exit(f"cannot find {getattr(args, key)}")
        setattr(args, key, os.path.abspath(found))
    with tempfile.TemporaryDirectory() as work:
        sys.exit(0 if (speed if args.speed else compare)(args, work) else 1)


main()
