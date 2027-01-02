#!/usr/bin/env python3
"""bench.py [-n RUNS] [--long] label=cmd-prefix ... : median wall ms incl. startup, interleaved runs. --long: the scripts in long/."""
import subprocess, sys, time, statistics as st, os
a = sys.argv[1:]; n = 7
if a and a[0] == "-n": n = int(a[1]); a = a[2:]
here = os.path.dirname(os.path.abspath(__file__))
long = bool(a) and a[0] == "--long"
if long: a = a[1:]; here += "/long"
bins = [x.split("=", 1) for x in a]; names = ["empty", "tables20k", "loop500k", "fib25", "shared", "pairs5k"]
if long: names = sorted(f[:-4] for f in os.listdir(here))
print(f"{'bench':<11}" + "".join(f"{l:>20}" for l, _ in bins))
for b in names:
    t = {l: [] for l, _ in bins}; outs = {}
    for _ in range(n):
        for l, c in bins:
            s = time.perf_counter()
            r = subprocess.run(c.split() + [f"{here}/{b}.lua"], capture_output=True)
            t[l].append((time.perf_counter() - s) * 1e3); outs[l] = (r.returncode, r.stdout)
    assert len(set(outs.values())) == 1 and next(iter(outs.values()))[0] == 0, (b, outs)
    m = [st.median(t[l]) for l, _ in bins]
    print(f"{b:<11}" + "".join(f"{x:>11.2f} ({x/m[0]:.2f}x)" for x in m))
