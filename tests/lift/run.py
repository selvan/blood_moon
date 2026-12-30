#!/usr/bin/env python3
"""Tests the analysis of C Lua 5.5 bytecode (`bloodmoon garbage`).

    tests/lift/run.py --bloodmoon ./bloodmoon --lua lua5.5 [--random N] [--damaged N] [--seed S] [--more DIR]

1. Every valid program is accepted, with and without debug information: the Lua conformance file, the PulseScript
   tests exported as Lua, N random ones, and the `.lua` files in DIR.
2. `traps.lua` marks what is avoidable and what is not. The report must say the same.
3. Damaged files give a clear result: exit status 0 or 1, and never a crash or an endless run.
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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DUMP = """local f, e = loadfile(arg[1])
if not f then io.stderr:write(e, "\\n") os.exit(3) end
local o = assert(io.open(arg[2], "wb")) o:write(string.dump(f, arg[3] == "1")) o:close()"""


def run(cmd, timeout=60):
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout)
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
    for f in ("game.lua", "traps.lua"):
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
        r = run([args.bloodmoon, "garbage", luac])
        if r[0] != 0:
            errors.append(f"{name}, {'no ' if strip == '1' else ''}debug information: status {r[0]}: {r[2].strip()[:300]}")
    return errors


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


def survives(args, work, files, seed):
    r = random.Random(seed)
    with open(r.choice(files), "rb") as h:
        data = damage(h.read(), r)
    path = os.path.join(work, f"damaged{seed}.luac")
    with open(path, "wb") as h:
        h.write(data)
    got = run([args.bloodmoon, "garbage", path], 60)
    if got[0] in (0, 1) and (got[0] == 0 or got[2]) and "went wrong" not in got[2]:
        os.remove(path)
        return None, got[0]
    keep = os.path.join(tempfile.gettempdir(), f"bloodmoon_damaged_{seed}.luac")
    os.replace(path, keep)
    return f"damaged file, seed {seed}: status {got[0]}: {got[2].strip()[:300]} ({keep})", got[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bloodmoon", required=True)
    ap.add_argument("--lua", required=True)
    ap.add_argument("--random", type=int, default=100)
    ap.add_argument("--damaged", type=int, default=500)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--more")
    args = ap.parse_args()
    args.bloodmoon = os.path.abspath(args.bloodmoon)
    errors = []
    with tempfile.TemporaryDirectory() as work, concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        with open(os.path.join(work, "dump.lua"), "w") as h:
            h.write(DUMP)
        items = sources(args, work)
        for e in pool.map(lambda i: accepted(args, work, i), items):
            errors += e
        print(f"valid programs: {len(items)}, each with and without debug information")
        errors += check_traps(args, work)
        files = [os.path.join(work, f) for f in sorted(os.listdir(work)) if f.endswith(".luac")]
        refused = 0
        for e, status in pool.map(lambda s: survives(args, work, files, s), range(args.seed, args.seed + args.damaged)):
            refused += status == 1
            if e:
                errors.append(e)
        print(f"damaged files: {args.damaged}, {refused} refused")
    for e in errors[:40]:
        print("FAILED", e)
    print("OK" if not errors else f"{len(errors)} failures")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
