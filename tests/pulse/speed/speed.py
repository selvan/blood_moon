#!/usr/bin/env python3
"""Compares Pulse's Lua with the same game written by hand, in Blood Moon and in C Lua.

usage: speed.py --blood BLOOD --bloodmoon BM --lua LUA5.5 --pulse PULSE [--runs N]

All four combinations take turns, so that a busy computer slows all of them alike. The time is that of the
whole program. The new memory is what the program asks for while the garbage collector is off,
as each of the two counts it.
"""

import argparse
import os
import statistics
import subprocess
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FRAMES = 600
COUNT = """collectgarbage("stop")
local before = collectgarbage("count")
; (function()
%s
end)()
print((collectgarbage("count") - before) / %d)
"""


def main():
    p = argparse.ArgumentParser()
    for name in ("blood", "bloodmoon", "lua", "pulse"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--runs", type=int, default=30)
    a = p.parse_args()
    paths = {n: os.path.abspath(getattr(a, n)) for n in ("blood", "bloodmoon", "lua", "pulse")}
    with tempfile.TemporaryDirectory() as work:
        made = os.path.join(work, "pulse.lua")
        subprocess.run([paths["pulse"], os.path.join(HERE, "ships.blood"), "-o", made, "--db", os.path.join(work, "db")], check=True, env={**os.environ, "PULSE_BLOOD": paths["blood"]})
        programs = {"Pulse": made, "by hand": os.path.join(HERE, "ships.lua")}
        vms = {"Blood Moon": [paths["bloodmoon"], "run"], "C Lua": [paths["lua"]]}
        want = subprocess.run([paths["lua"], programs["by hand"]], check=True, capture_output=True, text=True).stdout.split()
        times = {(v, n): [] for v in vms for n in programs}
        for _ in range(a.runs):
            for (v, n), found in times.items():
                start = time.perf_counter()
                got = subprocess.run(vms[v] + [programs[n]], check=True, capture_output=True, text=True).stdout.split()
                found.append((time.perf_counter() - start) * 1000 / FRAMES)
                if got != want:
                    raise SystemExit(f"{n} in {v}: {got} is not {want}")
        for v in vms:
            for n in programs:
                found = sorted(times[v, n])
                print(f"{v}, {n}: {statistics.median(found):.3f} ms a frame (fastest {found[0]:.3f}, slowest {found[-1]:.3f})")

        for v in vms:
            for n in programs:
                counter = os.path.join(work, "count.lua")
                with open(programs[n]) as r, open(counter, "w") as h:
                    h.write(COUNT % (r.read(), FRAMES))
                memory = float(subprocess.run(vms[v] + [counter], check=True, capture_output=True, text=True).stdout.split()[-1])
                print(f"{v}, {n}: {memory:.2f} KB new memory a frame")


main()
