#!/usr/bin/env python3
"""What one call costs in examples/moonbind/app: tests/moonbind/speed.py APP [--direct]

Each line runs a million times in a loop, seven times over. Shown is the median, less that of an empty loop.
With --direct, only what a program made by moonbind has, too: build it from a script that requires physics.
"""
import os
import statistics
import subprocess
import sys
import tempfile
import time

CALLS = 1000000
LINES = [
    ("Lua function, (b - a)", "f(1.0, 4.0)"),
    ("built-in, math.abs(x)", "abs(-3.0)"),
    ("built-in, math.fmod(a, b)", "fmod(1.0, 4.0)"),
    ("direct, two numbers", "distance(1.0, 4.0)"),
    ("direct, text", "describe('a ball', 2.5)"),
    ("direct, a failure", "speed(1.0, 0.0)"),
    ("host call that does nothing", "nothing()"),
    ("handle, w:count()", "w:count()"),
    ("handle, w:step(dt), one ball", "w:step(0.01)"),
    ("new handle, freed later", "new(10.0)"),
]
START = """local physics = require("blood/physics")
local distance, describe, speed = physics.distance, physics.describe, physics.speed
local abs, fmod = math.abs, math.fmod
local function f(a, b) return b - a end
"""
HANDLES = """local nothing, new = physics.nothing, physics.World.new
local w = new(10.0)
w:add(1.0)
"""


def main():
    app = os.path.abspath(sys.argv[1])
    direct = "--direct" in sys.argv
    lines = LINES[:6] if direct else LINES
    start_text = START + ("" if direct else HANDLES) + "for _ = 1, %d do %s end\n"
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "line.lua")
        times = {}
        for _ in range(7):
            for name, line in [("", "")] + lines:
                with open(path, "w") as out:
                    out.write(start_text % (CALLS, line))
                start = time.perf_counter()
                subprocess.run([app, path], check=True)
                times.setdefault(name, []).append(time.perf_counter() - start)
        empty = statistics.median(times[""])
        for name, _ in lines:
            each = [(t - empty) / CALLS * 1e9 for t in times[name]]
            print("%-32s %5.0f ns   (%.0f to %.0f)" % (name, statistics.median(each), min(each), max(each)))


main()
