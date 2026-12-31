#!/usr/bin/env python3
"""Tests Pulse, which translates Blood to Lua.

    tests/pulse/run.py --blood BLOOD --bloodmoon ./bloodmoon --lua lua5.5 [--pulse tools/pulse/pulse] [--random N] [--seed S]

1. Each program in `cases`, and N random functions, run natively, in Blood Moon and in C Lua, with equal output.
2. Each line in `refused` marked `refused: X` gives "Pulse can't translate X yet" at that line, and nothing else does.
3. A program that Blood refuses gives Blood's own error, and a file with two `main`s an error of Pulse's own.
   After any error, no Lua file is written.
"""
import argparse
import concurrent.futures
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CASES = ["numbers", "unsigned", "loops", "flow", "game"]


class Random:
    """Random functions that use everything Pulse translates, and never overflow."""

    def __init__(self, seed, count):
        self.r = random.Random(seed)
        self.count = count

    def pick(self, scope, ty):
        return self.r.choice([n for n, t in scope if t == ty] or [{"i64": "3i64", "f64": "1.5f64", "bool": "true"}[ty]])

    def expr(self, scope, ty, depth):
        r = self.r
        if depth <= 0 or r.random() < 0.15:
            if r.random() < 0.6:
                return self.pick(scope, ty)
            if ty == "i64":
                return f"({r.randint(-20, 20)}i64)"
            if ty == "f64":
                return r.choice(["0.0f64", "0.5f64", "3.25f64", "1e10f64", "(-7.75f64)", "0.1f64"])
            return r.choice(["true", "false"])
        e = lambda t, less=1: self.expr(scope, t, depth - less)
        k = r.random()
        if k < 0.12:
            return f"{{ let k = if {e('bool')} {{ {e(ty)} }} else {{ {e(ty)} }}; k }}"
        if k < 0.2:
            v = self.name()
            inner = [s for s in scope if s[0] != v] + [(v, ty)]
            return f"{{ let {v} = {e(ty)}; {v} = {self.expr(inner, ty, depth - 1)}; {self.expr(inner, ty, depth - 1)} }}"
        if k < 0.27 and self.at > 0:
            return self.small(f"f{r.randrange(self.at)}({e('i64', 2)}, {e('i64', 2)}, {e('f64', 2)}, {e('bool', 2)})", ty)
        if ty == "i64":
            a, b = e("i64"), e("i64")
            return r.choice([
                f"({a} + {b})", f"({a} - {b})", f"(({a} % 9973) * ({b} % 9973) % 10007)", f"({a} / ({b} % 7 + 11))",
                f"({a} / ({b} % 7 - 11))", f"({a} % ({b} % 7 - 11))", f"({a} % 13)", f"(-{a})", f"({a} & {b})", f"(({a} | {b}) % 100003)",
                f"({a} ^ {b})", f"(({e('f64')} / 3.0).to_i64() % 5003)", f"({a}.to_i32().to_i64())", f"({a}.to_u8().to_i64())", f"({a}.to_i16().to_i64())",
                f"(({a}.to_u64() / ({b} % 9 + 10).to_u64()) % 10007).to_i64()", f"({a}.to_u64() % 9).to_i64()"])
        if ty == "f64":
            a, b = e("f64"), e("f64")
            return r.choice([f"({a} + {b})", f"({a} - {b})", f"({a} * {b})", f"({a} / {b})", f"({a} % {b})", f"(-{a})", f"std.f64.sqrt({a})", f"{e('i64')}.to_f64()", f"{e('i64')}.to_u64().to_f64()"])
        t = r.choice(["i64", "f64"])
        a, b = e(t), e(t)
        op = r.choice(["<", "<=", ">", ">=", "==", "!="])
        p, q = e("bool"), e("bool")
        return r.choice([f"({a} {op} {b})", f"({p} && {q})", f"({p} || {q})", f"(!{p})", f"({p} == {q})", f"({e('i64')}.to_u64() {op} {e('i64')}.to_u64())"])

    def small(self, call, ty):
        return {"i64": call, "f64": f"{call}.to_f64()", "bool": f"({call} > 3)"}[ty]

    def name(self):
        return self.r.choice(["a", "b", "n", "sum", "end", "local", "math", "t", "div", "value"])

    def block(self, scope, depth, loop):
        """Statements, one text each."""
        r = self.r
        scope = list(scope)
        out = []
        for _ in range(r.randint(1, 4)):
            k = r.random()
            ty = r.choice(["i64", "f64", "bool"])
            if k < 0.3:
                v = self.name()
                out.append(f"let {v} = {self.fit(self.expr(scope, ty, 3), ty)}")
                scope = [s for s in scope if s[0] != v] + [(v, ty)]
            elif k < 0.55:
                v = r.choice([s for s in scope if s[0] not in self.fixed])
                out.append(f"{v[0]} = {self.fit(self.expr(scope, v[1], 3), v[1])}")
            elif k < 0.7:
                other = f" else {{ {self.text(scope, depth - 1, loop)} }}" if r.random() < 0.5 else ""
                out.append(f"if {self.expr(scope, 'bool', 2)} {{ {self.text(scope, depth - 1, loop)} }}{other}")
            elif k < 0.85 and depth > 0:
                kind = r.random()
                if kind < 0.5:
                    v = f"i{len(self.fixed)}"
                    self.fixed.append(v)
                    end = f"{self.expr(scope, 'i64', 1)} % 6"
                    out.append(f"for {v} in {r.randint(-3, 3)}{r.choice(['..', '..='])}({end}) {{ {self.text(scope + [(v, 'i64')], depth - 1, True)} }}")
                elif kind < 0.75:
                    v = f"w{len(self.fixed)}"
                    self.fixed.append(v)
                    out.append(f"let {v} = 0i64")
                    out.append(f"while {v} < {r.randint(1, 6)} {{ {v} += 1; {self.text(scope + [(v, 'i64')], depth - 1, True)} }}")
                else:
                    v, w = f"i{len(self.fixed)}", f"s{len(self.fixed)}"
                    self.fixed += [v, w]
                    s = scope + [(v, "i64"), (w, "f64")]
                    x = r.choice([z for z in scope if z[1] == "f64" and z[0] not in self.fixed] or [None])
                    jump = f"continue({v} + 1, {self.expr(s, 'f64', 2)})"
                    loop_text = f"loop ({v}: i64 = 0, {w}: f64 = {self.expr(scope, 'f64', 1)}) {{ if {v} > {r.randint(0, 5)} {{ break {self.expr(s, 'f64', 2)} }}; if {self.expr(s, 'bool', 2)} {{ {jump} }}; {jump} }}"
                    out.append(f"{x[0]} = {loop_text}" if x else f"let _ = {loop_text}")
            elif loop:
                out.append(f"if {self.expr(scope, 'bool', 2)} {{ {r.choice(['continue', 'break'])} }}")
            else:
                out.append(f"if {self.expr(scope, 'bool', 3)} {{ return {self.fit(self.expr(scope, 'i64', 2), 'i64')} }}")
        self.scope = scope
        return out

    def fit(self, e, ty):
        return f"({e}) % 100003" if ty == "i64" else e

    def text(self, scope, depth, loop):
        return "; ".join(self.block(scope, depth, loop))

    def program(self):
        out = ["namespace random"]
        for self.at in range(self.count):
            self.fixed = ["pa", "pb", "px", "pp"]
            scope = [("a", "i64"), ("b", "i64"), ("x", "f64"), ("p", "bool")]
            head = "let a = pa; let b = pb; let x = px; let p = pp"
            body = self.block(scope, 2, False)
            end = self.fit(self.expr(self.scope, "i64", 3), "i64")
            out.append(f"fn f{self.at}(pa: i64, pb: i64, px: f64, pp: bool) -> i64 {{\n    {head}\n    " + "\n    ".join(b + ";" for b in body) + f"\n    {end}\n}}")
        out.append("pub fn main() needs { std.sys.Stdio } fails { std.sys.IoError } {")
        for i in range(self.count):
            for a, b, x, p in ((0, 0, "0.0", "true"), (7, -3, "2.5", "false"), (-99999, 1234, "-0.75", "true"), (51, 50, "1e200", "false")):
                out.append(f'    std.sys.Stdio.write_out("{i} ${{f{i}({a}, {b}, {x}, {p})}}\\n")?')
        return "\n".join(out + ["}", ""])


def run(cmd, cwd=None, env=None):
    p = subprocess.run(cmd, capture_output=True, cwd=cwd, env=env, timeout=600)
    return p.returncode, p.stdout.decode(errors="replace"), p.stderr.decode(errors="replace")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blood", required=True)
    ap.add_argument("--bloodmoon", required=True)
    ap.add_argument("--lua", required=True)
    ap.add_argument("--pulse", default=os.path.join(ROOT, "tools/pulse/pulse"))
    ap.add_argument("--random", type=int, default=40)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--keep", help="write everything to this folder and leave it there")
    a = ap.parse_args()
    blood, moon, lua, pulse = (shutil.which(p) or os.path.abspath(p) for p in (a.blood, a.bloodmoon, a.lua, a.pulse))
    env = dict(os.environ, PULSE_BLOOD=os.path.realpath(blood))
    work = a.keep or tempfile.mkdtemp()
    os.makedirs(work, exist_ok=True)
    failed = []

    def fail(name, text):
        failed.append(name)
        print(f"FAIL {name}: {text[:1500]}")

    def translate(path, db):
        out = os.path.join(work, os.path.basename(path)[:-6] + ".lua")
        if os.path.exists(out):
            os.remove(out)
        code, _, err = run([pulse, path, "-o", out, "--db", os.path.join(work, db)], env=env)
        return code, err, out

    def native(folder, names):
        for n in names:
            code, out, err = run([blood, "build", "--db", os.path.join(work, "db-native-" + os.path.basename(folder)), f"{n}.main", "-o", os.path.join(work, n)], cwd=folder)
            if code:
                return fail(n, "native build: " + out + err)

    def compare(path, db, name):
        code, err, out = translate(path, db)
        if code:
            return fail(name, err)
        return out

    cases = os.path.join(HERE, "cases")
    made = os.path.join(work, "random-source")
    os.makedirs(made, exist_ok=True)
    with open(os.path.join(made, "package.blood"), "w") as h:
        h.write('Package { name: "random" }\n')
    with open(os.path.join(made, "random.blood"), "w") as h:
        h.write(Random(a.seed, a.random).program())

    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        builds = [pool.submit(native, cases, ["cases." + n for n in CASES]), pool.submit(native, made, ["random"])]
        luas = pool.submit(lambda: [(f"cases.{n}", compare(os.path.join(cases, n + ".blood"), "db-cases", n)) for n in CASES])
        for b in builds:
            b.result()
        programs = luas.result() + [("random", compare(os.path.join(made, "random.blood"), "db-random", "random"))]
    for name, path in programs:
        if not path or not os.path.exists(os.path.join(work, name)):
            continue
        want = run([os.path.join(work, name)])
        if want[0]:
            fail(name, "native: " + want[2])
            continue
        for who, cmd in (("Blood Moon", [moon, "run", path]), ("C Lua", [lua, path])):
            got = run(cmd)
            if got[:2] != want[:2]:
                lines = [f"native {x!r}, {who} {y!r}" for x, y in zip(want[1].split("\n"), got[1].split("\n")) if x != y]
                fail(f"{name} in {who}", "\n".join(lines[:3]) + got[2])
            else:
                print(f"ok {name} in {who}: {want[1].count(chr(10))} equal lines")

    path = os.path.join(HERE, "refused/refused.blood")
    with open(path) as h:
        want = [(i + 1, m[1]) for i, l in enumerate(h) for m in [re.search(r"// refused: (.+)$", l)] if m]
    code, err, out = translate(path, "db-refused")
    got = [(int(m[1]), m[2]) for m in re.finditer(r"^refused\.blood:(\d+):\d+: Pulse can't translate (.+) yet$", err, re.M)]
    if code != 1 or got != want or len(got) != len(err.strip().split("\n")) or os.path.exists(out):
        fail("refused", f"missing {sorted(set(want) - set(got))}, unexpected {sorted(set(got) - set(want))}\n{err}")
    else:
        print(f"ok refused: {len(want)} lines")

    for name, text, line in (
        ("wrong", "namespace wrong\n\nfn f(a: i64) -> bool {\n    a + 1\n}\n", "wrong.blood:4"),
        ("mains", "namespace mains.a\npub fn main() {}\nnamespace mains.b\npub fn main() {}\n", "more than one `main`"),
    ):
        bad = os.path.join(work, name)
        os.makedirs(bad, exist_ok=True)
        with open(os.path.join(bad, "package.blood"), "w") as h:
            h.write(f'Package {{ name: "{name}" }}\n')
        with open(os.path.join(bad, name + ".blood"), "w") as h:
            h.write(text)
        code, err, out = translate(os.path.join(bad, name + ".blood"), "db-" + name)
        if code != 1 or line not in err or os.path.exists(out):
            fail(name, err)
        else:
            print(f"ok {name}: refused")

    if not a.keep:
        shutil.rmtree(work)
    print(f"{len(failed)} failed" if failed else "all passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
