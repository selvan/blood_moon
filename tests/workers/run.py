"""Tests compute tasks: what goes to them and back, how they run in parallel, wait and stop.

run.py --bloodmoon BLOODMOON [--runs N]
"""
import argparse, os, subprocess, sys, tempfile, time

ap = argparse.ArgumentParser()
ap.add_argument("--bloodmoon", required=True)
ap.add_argument("--runs", type=int, default=5, help="how often to run the program with many tasks")
opts = ap.parse_args()
BM, HERE = os.path.abspath(opts.bloodmoon), os.path.dirname(os.path.abspath(__file__))
failures = 0


def run(*args, stdin="", limit=60):
    p = subprocess.run([BM, *args], input=stdin, capture_output=True, text=True, timeout=limit)
    return p.returncode, p.stdout, p.stderr


def script(code, *flags, args=()):
    with tempfile.TemporaryDirectory() as d:
        with open(d + "/main.lua", "w") as f: f.write(code)
        return run("run", *flags, d + "/main.lua", *args)


def check(name, got, want):
    global failures
    if got != want:
        failures += 1
        print(f"FAILED {name}\n  got  {got!r}\n  want {want!r}")


for n in range(opts.runs):
    check(f"tasks, run {n + 1}", run("run", HERE + "/tasks.lua"), (0, "tasks: OK\n", ""))
check("values", run("run", HERE + "/values.lua"), (0, "values: OK\n", ""))

LOOPS = 'task.scope(function(s) for _ = 1, 4 do s:spawn({ kind = "compute" }, function() while true do end end) end '

# The program can print, read and end while all workers are busy.
start = time.time()
check("os.exit", run("-e", LOOPS + 'print("a") io.write(io.read("l"), "\\n") os.exit(3) end)', stdin="b\n"), (3, "a\nb\n", ""))
code, out, err = run("-e", LOOPS + 'error("stop") end)')
check("an error", (code, "stop" in err), (1, True))
check("both end at once", time.time() - start < 5, True)

# What a task prints. By default it has no `print`.
PRINT = 'print("before") task.scope(function(s) s:spawn({ kind = "compute" }, function() print("inside") io.write("x") end):await() end) print("after")\n'
check("print", script(PRINT, "--worker-libs", "inherit"), (0, "before\ninside\nxafter\n", ""))
check("no print", script(PRINT)[0], 1)
code, out, err = script(PRINT, "--workers", "0")
check("no workers", (code, "compute spawn is disabled" in err), (1, True))

# In parallel: four tasks take less time than one after another. Only with more than one core.
SPEED = """
local function work(n) local s = 0 for i = 1, n do s = s + i % 7 end return s end
local n = 2e7
if ... == "all" then
    task.scope(function(s) for _ = 1, 4 do s:spawn({ kind = "compute" }, work, n) end end)
else
    for _ = 1, 4 do work(n) end
end
"""
if len(os.sched_getaffinity(0)) >= 4:
    best = {}
    for way in ("one", "all") * 3:
        start = time.time()
        check("speed", script(SPEED, args=(way,)), (0, "", ""))
        best[way] = min(best.get(way, 99), time.time() - start)
    check(f"parallel: {best}", best["all"] < best["one"] * 0.7, True)

print("workers: OK" if failures == 0 else f"{failures} failed")
sys.exit(failures > 0)
