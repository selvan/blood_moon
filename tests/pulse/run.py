#!/usr/bin/env python3
"""Tests Pulse, which translates Blood to Lua.

    tests/pulse/run.py --blood BLOOD --bloodmoon ./bloodmoon --lua lua5.5 [--pulse tools/pulse/pulse] [--random N] [--seed S]

1. Each program in `cases`, and 3 * N random functions, run natively, in Blood Moon and in C Lua, with equal output.
   Those with closures run once more with every closure passed as a Lua function.
   Programs with a wrong index and the like stop in all three. Those that fail end with the same message and status.
2. Each line in `refused` marked `refused: X` gives "Pulse can't translate X yet" at that line, and nothing else does.
3. A program that Blood refuses gives Blood's own error, and a file with two `main`s an error of Pulse's own.
   After any error, no Lua file is written.
4. The programs in `services` call a stand-in game engine in Lua, natively a layer that writes the same lines.
   So does the game in `examples/pulse`, with its own engine; `dust.blood` there needs none. `services/arrays.blood` tries every function of the package's arrays. In `services/wrong.blood`, the engine returns wrong types, which gives the message in each comment.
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
CASES = ["numbers", "unsigned", "loops", "flow", "game", "data", "lists", "matches", "misc", "generic", "passed", "placed", "failures", "defers", "small", "options", "std_numbers", "std_exact", "std_text", "std_lists", "std_maps", "std_sets", "std_random", "std_normal", "std_mixed"]
# With this option, closures are always passed as Lua functions.
PASS = "--pass-closures"
# These call the stand-in game engine in services/engine.lua.
SERVICES = ["calls", "values", "clock", "arrays", "matrices", "turns"]
# C Lua has the C library's `sin` and so on, whose last digits differ.
ONLY_BLOODMOON = ["std_exact", "std_normal"]

# Each of these must stop the program, natively and in Lua. What they wrote before must be equal.
STOPS = {
    "read": "let v = xs[n]; say(v)?",
    "read_negative": "say(xs[(n.to_i64() - 4).to_u64()])?",
    "write": "xs[n] = 1; say(1)?",
    "add": "xs[n] += 1; say(1)?",
    "empty": "xs.clear(); say(xs[0])?",
    "boolean": "let bs: Vec<bool> = [true, false, true]; say(if bs[n] { 1 } else { 0 })?",
    "field": "let ds: Vec<D> = [D { x: 1 }]; say(ds[n].x)?",
    "field_write": "let ds: Vec<D> = [D { x: 1 }]; ds[n].x = 4; say(1)?",
    "changed": "let ds: Vec<D> = [D { x: 1 }]; change(mut ds[n]); say(1)?",
    "changed_number": "add(mut xs[n]); say(1)?",
    "nested": "let g: Vec<Vec<i64>> = [[1]]; say(g[0][n])?",
    "shrinking": "for i in 0..xs.len() { let _ = xs.pop() ?? 0; say(xs[i])? }",
    "assertion": "assert n < 3; say(1)?",
    "shift": "say(1 << (n * 22).to_i64())?",
    "part": "let s = \"abcd\"; let t = s[n..n * 2]; std.sys.Stdio.write_out(t)?",
    "part_backwards": "let s = \"abcd\"; let t = s[n..1]; std.sys.Stdio.write_out(t)?",
    "part_of_character": "let s = \"a\\u{e9}b\"; let t = s[0..n - 1]; std.sys.Stdio.write_out(t)?",
    "part_from_character": "let s = \"a\\u{e9}b\"; let t = s[n - 1..s.len()]; std.sys.Stdio.write_out(t)?",
    "slice": "say(xs.slice(1, n + 1).len().to_i64())?",
    "slice_backwards": "say(xs.slice(n, 1).len().to_i64())?",
    "loop_part": "for x in xs[1..n + 1] { say(x)? }",
    "swap": "xs.swap(0, n); say(1)?",
    "clamp": "say(std.num.clamp(5i64, n.to_i64(), 1))?",
    "clamp_float": "say(if (1.5f64).clamp(std.f64.NAN, n.to_f64()) > 0.0 { 1 } else { 0 })?",
    "random_below": "let r = std.rand.seeded(1); say(r.below(n - 3).to_i64())?",
    "missing_place": "let m: Map<i64, i64> = Map.new(); m.insert(1, 2); say(m.keys_view()[n - 2])?",
    "zero": "say(7 / (n.to_i64() - 3))?",
}
# The same with the arrays of the package. `a` has 3 numbers, `n` is 3.
ARRAY_STOPS = {
    "array_get": "say(a.get(n))?",
    "array_set": "a.set(n, 1.0); say(1.0)?",
    "array_set_double": "let d = pulse.F64s.new(n, 1.0); d.set(n, 1.0); say(1.0)?",
    "array_sizes": "a.add(pulse.F32s.new(n - 1, 1.0)); say(1.0)?",
    "array_sizes_dot": "say(a.dot(pulse.F32s.new(n + 1, 1.0)))?",
    "array_first": "a.neg_first(n + 1); say(1.0)?",
    "array_first_huge": "a.neg_first(0 - n * 0 + 18446744073709551615); say(1.0)?",
    "array_first_other": "a.copy_from_first(pulse.F32s.new(1, 1.0), n - 1); say(1.0)?",
    "array_first_sum": "say(a.sum_first(n + 1))?",
    "array_clamp": "a.clamp(n.to_f64(), 1.0); say(1.0)?",
    "array_clamp_nan": "a.clamp(std.f64.NAN, 1.0); say(1.0)?",
    "array_points": "a.transform(pulse.Mat4.identity()); say(1.0)?",
    "matrix_size": "let m = pulse.Mat4.from_list([1.0, 2.0]); say(m.get(0))?",
    "matrix_get": "let m = pulse.Mat4.identity(); say(m.get(n * 6))?",
    "matrix_axis": "let m = pulse.Mat4.identity(); m.rotate(1.0, 0.0, 0.0, 0.0); say(1.0)?",
    "matrix_look": "let m = pulse.Mat4.identity(); m.look_at(1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.0, 1.0, 0.0); say(1.0)?",
    "matrix_perspective": "let m = pulse.Mat4.identity(); m.perspective(1.0, 1.0, 5.0, 2.0); say(1.0)?",
    "matrix_ortho": "let m = pulse.Mat4.identity(); m.ortho(1.0, 1.0, 5.0, 2.0, 0.0, 1.0); say(1.0)?",
}
ARRAY_STOP_HEAD = """namespace array_stops.%s
fn say(n: f64) needs { std.sys.Stdio } fails { std.sys.IoError } { std.sys.Stdio.write_out("$n\\n")? }
fn go(mut a: pulse.F32s, n: u64) needs { std.sys.Stdio } fails { std.sys.IoError } { say(a.get(n - 1))?; %s }
pub fn main() needs { std.sys.Stdio } fails { std.sys.IoError } { let a = pulse.F32s.new(3, 0.5); go(mut a, 3)? }
"""
STOP_HEAD = """namespace stops.%s
@derive(Copy) struct D { x: i64 }
fn change(mut d: D) { d.x += 1 }
fn add(mut n: i64) { n += 1 }
fn say(n: i64) needs { std.sys.Stdio } fails { std.sys.IoError } { std.sys.Stdio.write_out("$n\\n")? }
fn go(mut xs: Vec<i64>, n: u64) needs { std.sys.Stdio } fails { std.sys.IoError } { say(0)?; %s }
pub fn main() needs { std.sys.Stdio } fails { std.sys.IoError } { let xs: Vec<i64> = [1, 2, 3]; go(mut xs, 3)? }
"""

# How programs end that fail or can't write: the same output, message and status, also with a full disk.
ENDS = {
    "uncaught": "fails { Bad, std.sys.IoError } { write(1)?; defer write(2)?; fail Bad { code: 1 } }",
    "one_type": "fails { Net } { let _ = try write(1); if true { fail Net.Slow { ms: 1 } } }",
    "number": "fails { std.Malformed, std.Overflow, std.sys.IoError } { write(std.num.parse_i64(\"12\")?)?; write(std.num.parse_i64(\"1x\")?)? }",
    "missing": "fails { std.NotFound, std.sys.IoError } { let xs: Vec<i64> = [1, 2]; write(xs.remove(1)?)?; xs.insert(1, 5)?; write(xs.index_of(5)?.to_i64())?; xs.insert(4, 1)? }",
    "missing_key": "fails { std.NotFound, std.sys.IoError } { let m: Map<str, i64> = Map.new(); m.insert(\"a\", 1); write(m.get(\"a\")?)?; let v = m.get(\"b\")?; write(v)? }",
    "with_status": "-> u8 fails { std.sys.IoError } { write(1)?; 7 }",
    "written": "fails { std.sys.IoError } { for i in 0i64..5 { write(i)? } }",
    "complains": "fails { std.sys.IoError } { defer std.sys.Stdio.eprintln(\"bye\"); write(1)?; std.sys.Stdio.eprintln(\"written\") }",
    "caught": """-> u8 {
    let lost = 0u8
    for i in 0i64..3 { try { write(i)? } catch { std.sys.IoError { path, kind } => { std.sys.Stdio.eprintln("lost $i: $path $kind"); lost += 1 } } }
    try { write(9)? } catch { e => std.sys.Stdio.eprintln("again: $e") }
    let r = try write(4)
    if r is .Err(e) && e.kind is .Other { code } { std.sys.Stdio.eprintln("code $code") }
    lost
}""",
}
ENDS_HEAD = """namespace ends.%s
struct Bad { code: i64 }
enum Net { Down, Slow { ms: i64 } }
fn write(n: i64) needs { std.sys.Stdio } fails { std.sys.IoError } { std.sys.Stdio.write_out("line $n\\n")? }
pub fn main() %s
"""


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
                f"std.num.min({a}, {b})", f"std.num.max({a}, {b})", f"std.num.clamp({a}, {r.randint(-9, 0)}, {r.randint(0, 9)})", f"({a}.wrapping_mul({b}) % 100003)", f"({a}.wrapping_add({b}) % 100003)",
                f"({a}.wrapping_sub({b}) % 100003)", f"(std.num.max({a}.to_u64(), {b}.to_u64()) % 99).to_i64()", f"(match {a}.cmp({b}) {{ .Less => 1i64, .Equal => 2, .Greater => 3 }})", f"(match {e('f64')}.cmp({e('f64')}) {{ .Less => 1i64, .Equal => 2, .Greater => 3 }})",
                f"(({a}.to_u64() / ({b} % 9 + 10).to_u64()) % 10007).to_i64()", f"({a}.to_u64() % 9).to_i64()"])
        if ty == "f64":
            a, b = e("f64"), e("f64")
            return r.choice([f"({a} + {b})", f"({a} - {b})", f"({a} * {b})", f"({a} / {b})", f"({a} % {b})", f"(-{a})", f"std.f64.sqrt({a})", f"({a}).{r.choice(['abs', 'floor', 'ceil', 'trunc', 'round', 'fract', 'signum'])}()", f"({a}).{r.choice(['min', 'max', 'hypot'])}({b})", f"({a}).lerp({b}, {r.choice(['0.25', '0.0', '1.0', '1.5'])})",
                             f"({a}).clamp(-2.5, 1e6)", f"std.num.{r.choice(['min', 'max'])}({a}, {b})", f"{e('i64')}.to_f64()", f"{e('i64')}.to_u64().to_f64()"])
        t = r.choice(["i64", "f64"])
        a, b = e(t), e(t)
        op = r.choice(["<", "<=", ">", ">=", "==", "!="])
        p, q = e("bool"), e("bool")
        return r.choice([f"({a} {op} {b})", f"({p} && {q})", f"({p} || {q})", f"(!{p})", f"({e('f64')}).{r.choice(['is_nan', 'is_finite', 'is_infinite'])}()", f"({p} == {q})", f"({e('i64')}.to_u64() {op} {e('i64')}.to_u64())"])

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


class RandomData:
    """Random functions that copy, change, compare and take apart structs, enums, options and lists."""

    NAME = "random_data"
    BUILD = False
    HEAD = """namespace random_data
@derive(Copy, Eq, Show) struct V { a: i64, b: f64 = 0.5 }
@derive(Copy, Eq, Show) struct Two { p: V, q: V, n: i64 }
@derive(Copy, Eq, Show) enum E { No, One(i64), Has { v: V, tag: i64 }, Both(V, bool) }
@derive(Eq, Show) struct W { v: V, l: Vec<i64>, e: E, o: Option<V> }
fn pick(l: Vec<i64>, i: i64) -> i64 { if l.len() == 0 { -1 } else { l[i.to_u64() % l.len()] } }
fn make(a: i64) -> V { V { a: a % 1000, b: (a % 8).to_f64() } }
fn same(v: V) -> V { v }
fn V.bump(mut v: V, by: i64) { v.a = (v.a + by) % 1000; v.b += 1.0 }
fn set(mut v: V, to: V) -> i64 { let old = v.a; if to.a % 3 == 0 { return old }; v = to; old - 1 }
fn add(mut n: i64, by: i64) -> i64 { n = (n + by) % 1000; n * 2 }
fn turn(mut e: E, v: V) { e = match e { .No => .One(v.a), .One(n) => .Has { v, tag: n % 1000 }, .Has { v: old, tag } if tag > 5 => .Both(old, true), .Has { .. } => .No, .Both(old, _) => .Both(old, v.a > 3) } }
fn grow(mut l: Vec<i64>, n: i64) { if l.len() > 6 { l.clear() } else { l.push(n % 1000) } }
fn total(l: [i64]) -> i64 { let s = 0i64; for x in l { s += x }; s % 1000 }
fn diff(v: V, w: V) -> V { V { a: (v.a - w.a) % 1000, b: v.b - w.b } }
fn near(v: V, w: V) -> i64 { let d = diff(v, w); let k = (d.a + v.a) % 1000; d.a * k % 997 }
fn mixed(v: V, by: i64) -> V { let m = diff(v, V { a: by }); V { b: m.b, ..diff(m, v) } }
fn moved(t: Two, v: V) -> Two { Two { p: diff(v, t.q), q: t.p, ..t } }
fn less(n: i64, m: i64) -> i64 { (n - m) % 1000 }
@derive(Eq, Show) struct Bag { l: Vec<i64>, n: i64, m: Map<(i64, i64), V> = Map.new() }
@derive(Copy, Eq, Hash, Show) struct Key { x: i64, on: bool }
fn feed(mut b: Bag, n: i64) { b.n = (b.n + 1) % 1000; if b.l.len() < 9 { b.l.push(n % 1000) } }
fn refill(mut w: W, n: i64) { if n % 2 == 0 { w.l = [n % 1000, 1, 2] } }
fn first(n: i64, m: i64) -> i64 { n }
fn mp_keys(mp: Map<i64, V>) -> Set<Key> { let s: Set<Key> = Set.new(); for k in mp.keys_view() { s.insert(Key { x: k, on: k > 1 }) }; s }
fn split(v: V) -> (i64, V) { (v.a % 10, V { a: 1, ..v }) }
fn worth(e: E) -> i64 { match e { .No => 0, .One(n) => n % 1000, .Has { v, tag: 0 } => v.a, .Has { v: V { a, .. }, tag } => (a - tag) % 1000, .Both(v, true) => v.a, .Both(v, _) => -v.a } }
"""

    def __init__(self, seed, count):
        self.r = random.Random(seed)
        self.count = count

    def map_int(self, d):
        """`mp`: a map from numbers to structs, `b.m`: from pairs, `st`: a set of structs, `rg`: random numbers."""
        r = self.r
        i = lambda: f"({self.int(d - 1)} % 7)"
        pair = lambda: f"({i()}, {self.int(0)} % 3)"
        return r.choice([
            lambda: f"(mp.get_cloned({i()}) ?? {self.v(d - 1)}).a", lambda: f"(mp.{r.choice(['remove', 'shift_remove'])}({i()}) ?? {self.v(d - 1)}).a", lambda: f"(mp.get({i()}) ?? {self.v(d - 1)}).a", lambda: "(mp.len() + st.len() + b.m.len()).to_i64()",
            lambda: f"(b.m.lookup({pair()}) ?? {self.v(d - 1)}).a", lambda: f"(b.m.take_or({pair()}, {self.v(d - 1)}).a % 1000)", lambda: f"(b.m.replace({pair()}, {self.v(d - 1)}) ?? {self.vplace()}).a",
            lambda: f"(mp.put({i()}, {self.v(d - 1)})).to_i64()", lambda: f"mp.get_or_insert_with({i()}, {{ => V {{ a: {self.calm('n')} }} }}).a", lambda: f"mp.update_or_insert({i()}, {{ => {self.vplace()} }}) {{ mut t => t.a = {self.calm('t.a')} }}.to_i64()",
            lambda: "rg.range_i64(-9, 99)", lambda: f"rg.below({r.choice(['7', '1000', '(l.len() + 1)'])}).to_i64()", lambda: "((rg.unit() * 100.0).to_i64())",
            lambda: f"(if {self.map_bool(d)} {{ {i()} }} else {{ {i()} }})", lambda: f"(match mp.get_view({i()}) {{ .Some(t) => t.a, .None => {i()} }})", lambda: f"{{ let t = mp.get_cloned({i()}) ?? {self.v(d - 1)}; t.a -= 1; t.a }}",
        ])()

    def key(self, d):
        return self.r.choice([f"(Key {{ x: {self.int(d - 1)} % 5, on: {self.r.choice(['true', 'false', 'n > m'])} }})", f"(Key {{ on: n > {self.int(0)}, x: m % 5 }})"])

    def map_bool(self, d):
        i = lambda: f"({self.int(d - 1)} % 7)"
        return self.r.choice([lambda: f"mp.contains({i()})", lambda: f"st.contains({self.key(d)})", lambda: f"st.{self.r.choice(['insert', 'remove', 'shift_remove'])}({self.key(d)})", lambda: f"b.m.contains(({i()}, {i()} % 3))",
            lambda: "mp.is_empty()", lambda: f"(mp.modify({i()}) {{ mut t => t.a = {self.calm('t.a')} }})", lambda: "(mp == mp.clone())", lambda: f"st.{self.r.choice(['is_subset', 'is_superset', 'is_disjoint'])}(st.clone())"])()

    def map_step(self, body):
        r = self.r
        i = lambda: f"({self.int(1)} % 7)"
        return r.choice([
            lambda: f"mp.insert({i()}, {self.v()})", lambda: f"b.m.insert(({i()}, {i()} % 3), {self.v()})", lambda: f"st.insert({self.key(1)})", lambda: f"let _ = mp.{r.choice(['remove', 'shift_remove'])}({i()})",
            lambda: f"let k = {self.v()}; mp.insert({i()}, k); k.a = {i()}; u = k", lambda: f"mp.retain {{ k, t => {self.calm_bool(r.choice(['k', 't.a']))} }}", lambda: f"st.retain {{ k => {self.calm_bool('k.x')} }}",
            lambda: f"mp.for_each {{ k, t => n = (n * 3 + k + {self.calm('t.a')}) % 1000 }}", lambda: f"mp.for_each_mut {{ k, mut t => t.a = {self.calm(r.choice(['k', 't.a']))} }}", lambda: f"b.m.for_each_mut {{ _, mut t => t = V {{ a: {self.calm('t.a')}, ..t }} }}",
            lambda: f"let k = w.o ?? {{ n = {self.int(1)}; {self.v()} }}; k.a -= 1; {r.choice(['u = k', 'mp.insert(4, k)', body()])}", lambda: f"let c = mp.clone(); c.modify({i()}) {{ mut t => t.bump({self.calm('t.a')}) }}; c.insert(3, {self.v()}); m = c.len().to_i64(); {r.choice(['mp = c', 'n = m'])}", lambda: f"let c = st.clone(); c.insert({self.key(1)}); st = c.{r.choice(['union', 'intersection', 'difference', 'symmetric_difference'])}(st.clone())",
            lambda: f"for (k, t) in mp.entries() {{ n = (n * 3 + k + t.a) % 1000; {body()} }}", lambda: f"for t in mp.values_view() {{ n = (n * 3 + t.a) % 1000; {r.choice(['m = n', 'u = t', body()])} }}", lambda: f"for k in mp.keys() {{ m = k; {body()} }}",
            lambda: f"for k in st.items() {{ m = (m + k.x) % 1000; {body()} }}", lambda: f"for i in 0i64..{r.randint(1, 5)} {{ mp.insert((m + i) % 7, {self.v(1)}); n = mp.len().to_i64(); {body()} }}", lambda: f"rg.shuffle(mut {r.choice(['l', 'w.l', 'vs'])})",
            lambda: f"for i in 0i64..{r.randint(1, 5)} {{ if b.m.get_cloned((i, 1)) is .Some(k) {{ let c = k; c.a += 1; b.m.insert((i, 2), c); u = k }} else {{ b.m.insert((i, 1), {self.v(1)}) }}; {body()} }}", lambda: r.choice(["mp.clear()", "st.clear()", "st = mp_keys(mp)"]),
        ])()

    def int(self, d=2):
        r = self.r
        if d <= 0 or r.random() < 0.2:
            return r.choice([str(r.randint(-9, 99)) + "i64", "n", "m", "a"])
        if r.random() < 0.12:
            return self.map_int(d)
        i = lambda: self.int(d - 1)
        return r.choice([
            lambda: f"(({i()} + {i()}) % 1000)", lambda: f"(({i()} - {i()}) % 1000)", lambda: f"(({i()} * {i()}) % 997)",
            lambda: f"{self.vplace()}.a", lambda: f"{self.v(d - 1)}.a", lambda: f"pick({self.list()}, {i()})", lambda: f"total({self.list()})",
            lambda: f"{self.list()}.len().to_i64()", lambda: f"worth({self.e(d - 1)})", lambda: f"(o ?? {i()})", lambda: f"add(mut {r.choice(['n', 'm', 'two.n'])}, {i()})",
            lambda: f"set(mut {self.vplace()}, {self.v(d - 1)})", lambda: f"(if {self.bool(d - 1)} {{ {i()} }} else {{ {i()} }})", lambda: f"split({self.v(d - 1)}).0",
            lambda: f"{{ {r.choice(['n', 'm'])} = {i()}; {i()} }}",
            lambda: f"({self.list()}.index_of({i()}) ?? 77).to_i64()", lambda: f"({self.list()}.{r.choice(['remove', 'swap_remove', 'get'])}({r.randint(0, 3)}) ?? {i()})", lambda: f"({self.list()}.get_cloned({i()}.to_u64()) ?? {i()})",
            lambda: f"{self.list()}.fold({i()}) {{ s, x => (s * 3 + {self.calm('x')}) % 1000 }}", lambda: f"({self.list()}.find_index({{ x => {self.calm_bool('x')} }}) ?? 55).to_i64()", lambda: f"total({self.list()}.map {{ x => {self.calm('x')} }})",
            lambda: f"total({self.list()}.filter {{ x => {self.calm_bool('x')} }})", lambda: f"vs.fold({i()}) {{ s, t => (s + {self.calm('t.a')}) % 1000 }}", lambda: f"(vs.index_of({self.v(d - 1)}) ?? 9).to_i64()",
            lambda: f'("{r.choice(["$v", "$l", "$e"])}".find("{r.choice(["1", ", ", "a: ", "9"])}") ?? 66).to_i64()', lambda: f'"$two".split("{r.choice(["1", ",", " "])}").len().to_i64()', lambda: f'(std.num.parse_i64("${{{i()}}}") ?? 5)',
            lambda: f"near({self.v(d - 1)}, {self.v(d - 1)})", lambda: f"less({i()}, {i()})", lambda: f"first({i()}, {i()})", lambda: f"{{ let k = diff({self.v(d - 1)}, {self.v(d - 1)}); near(k, k) + k.a }}",
            lambda: f"(match {self.e(d - 1)} {{ .One(k) if k % 2 == 0 => k % 1000, .Has {{ v: u, .. }} | .Both(u, _) if false => 1, .Both(u, f) => if f {{ u.a }} else {{ {i()} }}, _ => {i()} }})".replace(".Has { v: u, .. } | .Both(u, _) if false => 1, ", ""),
        ])()

    def bool(self, d=2):
        r = self.r
        if d > 0 and r.random() < 0.12:
            return self.map_bool(d)
        return r.choice([
            lambda: f"({self.int(d - 1)} {r.choice(['<', '>', '==', '!='])} {self.int(d - 1)})", lambda: f"({self.v(d - 1)} {r.choice(['==', '!='])} {self.v(d - 1)})",
            lambda: f"({self.e(d - 1)} == {self.e(d - 1)})", lambda: f"({self.e(d - 1)} is .Has {{ tag, .. }} && tag > {self.int(0)})", lambda: f"(o is .Some(k) && k > {self.int(0)})",
            lambda: "(o is .None)", lambda: f"({self.bool(d - 1)} && {self.bool(d - 1)})" if d > 0 else "true", lambda: f"(l == w.l || {self.list()}.is_empty())", lambda: "(two.p == two.q)",
            lambda: f"{self.list()}.contains({self.int(d - 1)})", lambda: f"{self.list()}.{r.choice(['any', 'all'])}({{ x => {self.calm_bool('x')} }})", lambda: f"vs.any({{ t => t.a == {self.calm('t.a')} }})", lambda: f"vs.contains({self.v(d - 1)})", lambda: f'"$w".contains("{r.randint(0, 99)}")',
        ])()

    def calm(self, x, d=1):
        """A number inside a closure: it can't fail, and `x` is the closure's own."""
        r = self.r
        if d <= 0 or r.random() < 0.2:
            return r.choice([x, x, "n", "m", "v.a", "two.n", f"{r.randint(-9, 99)}i64"])
        i = lambda: self.calm(x, d - 1)
        return r.choice([
            lambda: f"(({i()} + {i()}) % 1000)", lambda: f"(({i()} * {i()}) % 997)", lambda: f"{{ let k = {i()}; (k - {i()}) % 1000 }}", lambda: f"(if {self.calm_bool(x, d - 1)} {{ {i()} }} else {{ {i()} }})", lambda: f"less({i()}, {i()})",
            lambda: f"near(V {{ a: {i()} }}, {self.vplace()})", lambda: f"{self.list()}.fold({i()}) {{ s, y => (s + {self.calm('y', d - 1)}) % 1000 }}", lambda: f"std.num.max({i()}, {i()})",
        ])()

    def calm_bool(self, x, d=1):
        r = self.r
        return r.choice([lambda: f"({self.calm(x, d)} {r.choice(['<', '>', '==', '!='])} {self.calm(x, d)})", lambda: f"{self.list()}.contains({self.calm(x, 0)})", lambda: f"{self.list()}.{r.choice(['any', 'all'])}({{ y => y > {self.calm(x, 0)} }})"])()

    def order(self, a, b):
        """What a `sort_by` says. Many items are equal, so that their order shows."""
        k = self.r.choice([2, 3, 5, 1000])
        return self.r.choice([f"({a} % {k}).cmp({b} % {k})", f"({b} % {k}).cmp({a} % {k})", f"match ({a} % 2).cmp({b} % 2) {{ .Equal => {b}.cmp({a}), o => o }}", f"(({a} + n) % {k}).cmp(({b} + n) % {k})", f"{a}.to_f64().sin().cmp({b}.to_f64().sin())"])

    def list(self):
        return self.r.choice(["l", "w.l", "b.l"])

    def vplace(self):
        return self.r.choice(["v", "u", "w.v", "two.p", "two.q", "vs[0]", f"vs[{self.r.choice(['n', 'm'])}.to_u64() % 3]", "vs[2]"])

    def v(self, d=2):
        r = self.r
        if d <= 0 or r.random() < 0.3:
            return self.vplace()
        return r.choice([
            lambda: f"make({self.int(d - 1)})", lambda: f"(V {{ a: {self.int(d - 1)} }})", lambda: f"(V {{ a: {self.int(d - 1)}, ..{self.vplace()} }})", lambda: f"same({self.v(d - 1)})",
            lambda: f"diff({self.v(d - 1)}, {self.v(d - 1)})", lambda: f"mixed({self.v(d - 1)}, {self.int(d - 1)})", lambda: f"moved(two, {self.v(d - 1)}).{r.choice('pq')}",
            lambda: f"(if {self.bool(d - 1)} {{ {self.v(d - 1)} }} else {{ {self.v(d - 1)} }})", lambda: f"{{ {self.vplace()}.a = {self.int(d - 1)}; {self.v(d - 1)} }}",
            lambda: f"split({self.v(d - 1)}).1", lambda: f"(w.o ?? {self.v(d - 1)})", lambda: f"{{ let t = {self.v(d - 1)}; t.a -= 1; t }}",
            lambda: f"(match {self.e(d - 1)} {{ .Has {{ v: k, .. }} => k, .Both(k, _) => k, _ => {self.v(d - 1)} }})",
        ])()

    def e(self, d=2):
        r = self.r
        if d <= 0 or r.random() < 0.3:
            return r.choice(["e", "w.e"])
        return r.choice([lambda: "E.No", lambda: f"E.One({self.int(d - 1)})", lambda: f"(E.Has {{ v: {self.v(d - 1)}, tag: {self.int(d - 1)} }})", lambda: f"E.Both({self.v(d - 1)}, {self.bool(d - 1)})"])()

    def statement(self, d):
        r = self.r
        body = lambda: "; ".join(self.statement(d - 1) for _ in range(r.randint(1, 3)))
        if r.random() < 0.25:
            return self.map_step(body if d > 0 else lambda: "u.a = m")
        simple = [
            lambda: f"{r.choice(['n', 'm', 'two.n', self.vplace() + '.a'])} = {self.int()}", lambda: f"{self.vplace()} = {self.v()}", lambda: f"{self.vplace()}.bump({self.int()})",
            lambda: f"{r.choice(['e', 'w.e'])} = {self.e()}", lambda: f"turn(mut {r.choice(['e', 'w.e'])}, {self.v()})", lambda: f"grow(mut {self.list()}, {self.int(1)})",
            lambda: f"o = {r.choice(['.None', f'.Some({self.int()})'])}", lambda: f"w.o = {r.choice(['.None', f'.Some({self.v()})'])}", lambda: f"two = Two {{ p: {self.v()}, n: {self.int()}, ..two }}",
            lambda: f"let _ = set(mut {self.vplace()}, {self.v()})", lambda: f"let (c, t) = split({self.v()}); n = c; u = t", lambda: f"let old = {self.vplace()}; {self.vplace()}.a = {self.int(1)}; m = (m + old.a) % 1000; v = old",
            lambda: f"{self.list()}.sort()", lambda: f"{self.list()}.reverse()", lambda: f"{self.list()}.truncate({r.randint(1, 5)})", lambda: f"{self.list()}.sort_by {{ a, b => {self.order('a', 'b')} }}", lambda: f"vs.sort_by {{ p, q => {self.order('p.a', 'q.a')} }}",
            lambda: "vs.reverse()", lambda: f"u = vs.fold({self.v()}) {{ s, t => {self.r.choice(['diff(s, t)', 'V { a: (s.a + t.a) % 1000, ..s }', 'if s.a > t.a { s } else { t }'])} }}", lambda: f"let (lo, hi) = {self.list()}.fold(({self.int(1)}, 0i64)) {{ s, x => (std.num.min(s.0, x), std.num.max(s.1, x)) }}; n = lo; m = hi", lambda: f"vs.swap({r.randint(0, 2)}, {self.int(1)}.to_u64() % 3)", lambda: f"{self.list()}.retain {{ x => {self.calm_bool('x')} }}", lambda: f"if b.l.len() < 8 {{ let _ = try b.l.insert({r.randint(0, 5)}, {self.int()}) }}",
            lambda: f"l = {self.list()}.map {{ x => {self.calm('x')} }}", lambda: f"let k = {self.list()}.filter {{ x => {self.calm_bool('x')} }}; k.push(1); w.l = k.slice(0, (k.len() + 1) / 2)", lambda: f"let c = vs.filter {{ t => {self.calm_bool('t.a')} }}; for t in mut c {{ t.a = 7 }}; m = c.fold(m) {{ s, t => (s + t.a) % 1000 }}",
            lambda: f"let c = vs.map {{ t => V {{ a: {self.calm('t.a')}, ..t }} }}; c[1].a = {self.int(1)}; vs = c", lambda: f"let c = Vec.filled(3, {self.v()}); c[1].a = {self.int(1)}; vs = c", lambda: f"for x in l[0..(l.len() / 2)] {{ m = (m + x) % 1000 }}", lambda: f"let c = vs.get_cloned({r.randint(0, 4)}) ?? v; c.a = 3; u = c",
            lambda: f"for t in vs.slice(1, 3) {{ n = (n + t.a) % 1000 }}",
            lambda: "w.l = l.clone()", lambda: f"feed(mut b, {self.int()})", lambda: f"refill(mut w, {self.int()})", lambda: f"two = moved(two, {self.v()})", lambda: "l = w.clone().l", lambda: f"for x in mut {self.list()} {{ x = (x + {self.int(0)}) % 1000 }}", lambda: f"for t in mut vs {{ t.a = (t.a + 1) % 1000; {r.choice(['', 't.bump(3)', 't = make(t.a)'])} }}",
        ]
        if d <= 0 or r.random() < 0.6:
            return r.choice(simple)()
        return r.choice([
            lambda: f"if {self.bool()} {{ {body()} }} else {{ {body()} }}", lambda: f"if {self.e(1)} is .Both(k, f) && k.a > {self.int(0)} {{ n = k.a; {body()} }}",
            lambda: f"for i in 0..{r.randint(1, 4)} {{ {body()} }}", lambda: f"let c = vs.clone(); for t in c {{ m = (m + t.a) % 1000; {body()} }}",
            lambda: f"match {self.e()} {{ .No => {{ {body()} }}, .One(k) if k > 3 => {{ n = k % 1000; {body()} }}, .Has {{ v: k, tag }} => {{ {body()}; u = k; m = tag }}, _ => {{ {body()} }} }}",
            lambda: "for i in 0..l.len() { l[i] = (l[i] * 2 + 1) % 1000 }",
            lambda: f"for i in 0..b.l.len() {{ if i < b.l.len() {{ b.l[i] = (b.l[i] * 2 + b.l[b.l.len() - 1]) % 1000 }}; {r.choice(['n = m', f'feed(mut b, {self.int(1)})'])}; {body()} }}",
            lambda: f"for i in 0..{r.randint(1, 4)} {{ let k = {self.int(1)}; if i < w.l.len() {{ m = (m + w.l[i]) % 1000; w.l[i] = k }}; {r.choice(['n = m', f'refill(mut w, {self.int(1)})'])}; {body()} }}",
        ])()

    def program(self, blood, work):
        """Leaves out the functions that Blood itself refuses, such as a change of a list while it is read."""
        made = [self.function(i) for i in range(self.count)]
        for _ in range(12):
            text = self.whole(made)
            with open(os.path.join(work, self.NAME + ".blood"), "w") as h:
                h.write(text)
            said = "".join(run([blood, "check", "--db", os.path.join(work, "db"), "--all-errors"], cwd=work)[1:])
            if self.BUILD and "refused" not in said:
                said = "".join(run([blood, "build", "--db", os.path.join(work, "db"), self.NAME + ".main", "-o", os.path.join(work, "program")], cwd=work)[1:])
            bad = {int(n) for n in re.findall(self.NAME + r"[.:]g(\d+)\)", said)}
            if not bad:
                break
            made = [None if i in bad else f for i, f in enumerate(made)]
        self.kept = sum(f is not None for f in made)
        return text

    def whole(self, made):
        out = [self.HEAD] + [f for f in made if f]
        out.append("pub fn main() needs { std.sys.Stdio } fails { std.sys.IoError } {")
        for i, f in enumerate(made):
            for a in (0, 7, -4) if f else ():
                out.append(f'    std.sys.Stdio.write_out("{i} ${{g{i}({a}, V {{ a: {a + 1} }})}}\\n")?')
        return "\n".join(out + ["}", ""])

    def function(self, i):
        body = ";\n    ".join(self.statement(2) for _ in range(self.r.randint(4, 9)))
        return f"""fn g{i}(a: i64, v0: V) -> str {{
    let n = a; let m = 3i64; let v = v0; let u = v; let l: Vec<i64> = [a, 2, 3]; let e = E.One(a); let o: Option<i64> = .Some(a)
    let vs: Vec<V> = [v, make(a), V {{ a: 4 }}]; let two = Two {{ p: v, q: u, n: 0 }}; let w = W {{ v, l: [a], e: E.Has {{ v, tag: a }}, o: .None }}; let b = Bag {{ l: [a, 1], n: 0 }}
    let mp: Map<i64, V> = Map.new(); mp.insert(1, v); mp.insert(2, make(a)); let st: Set<Key> = Set.new(); st.insert(Key {{ x: a % 5, on: true }}); let rg = std.rand.seeded(a.to_u64())
    {body}
    "$n $m $v $u $l $e $o $vs $two $w $b $mp $st $rg"
}}"""


class RandomFails(RandomData):
    """The same, in functions that fail, catch and clean up. Each says how it ended and what its actions noted."""

    NAME = "random_fails"
    HEAD = RandomData.HEAD.replace("random_data", "random_fails") + """@derive(Copy, Eq, Show) struct X { c: i64, v: V }
@derive(Copy, Eq, Show) enum Y { Zero, Big { n: i64 } }
fn risk(n: i64) -> i64 fails { X } { if n % 3 == 0 { fail X { c: n % 1000, v: make(n) } }; n % 1000 }
fn risky(mut n: i64, k: i64) -> i64 fails { X, Y } { n = (n + 1) % 1000; if k % 5 == 0 { fail .Zero }; if k % 7 == 1 { fail Y.Big { n } }; let r = risk(k)?; n = (n + r) % 1000; r }
fn risk_v(v: V, mut u: V) -> V fails { Y } { u.a = (u.a + 1) % 1000; if v.a % 4 == 0 { fail Y.Big { n: v.a } }; V { b: 2.0, ..v } }
fn risk_two(n: i64) -> (i64, V) fails { X } { (risk(n)?, make(n + 1)) }
fn risk_no(mut l: Vec<i64>, n: i64) fails { Y } { grow(mut l, n); if n % 4 == 1 { fail Y.Zero } }
fn maybe(n: i64) -> Option<i64> { if n % 2 == 0 { .Some(n % 1000) } else { .None } }
fn note(mut l: Vec<i64>, n: i64) { l.push(n % 1000) }
"""
    ARMS = ["X { c, .. } if c > 5 => {0}, _ => {1}", "_ => {0}", "X { c, v: k } => { u = k; {0} }, Y.Zero => {1}, Y.Big { n: k } => k", "Y.Big { .. } | X { c: 3 } => {0}, _ => ?", "Y.Zero => {0}, q => fail q", "X { c, .. } => fail Y.Big { n: c }, _ => {1}"]

    def int(self, d=2):
        r = self.r
        if d <= 0 or r.random() < 0.55:
            return super().int(d)
        i = lambda: self.int(d - 1)
        some = lambda: r.choice(["n", "m", "two.n"])
        return r.choice([
            lambda: f"risk({i()})?", lambda: f"risky(mut {some()}, {i()})?", lambda: f"(risk({i()}) ?? {i()})", lambda: f"(risky(mut {some()}, {i()}) ?? {i()})",
            lambda: f"risk_v({self.v(d - 1)}, mut {self.vplace()})?.a", lambda: f"(match try risk({i()}) {{ .Ok(k) => k, .Err(X {{ c, .. }}) => -c }})", lambda: f"({self.list()}.pop() ?? {i()})",
            lambda: f"{{ let (k, t) = risk_two({i()})?; (k + t.a) % 1000 }}", lambda: f"{{ let (k, t) = risk_two({i()}) ?? (1, v); (k + t.a) % 1000 }}", lambda: f"(try {{ {i()} + risky(mut {some()}, {i()})? }} catch {{ {self.arms(d)} }})",
            lambda: f"{{ let .Some(k) = maybe({i()}) else {{ fail Y.Zero }}; k }}", lambda: f"{{ let k: Option<i64> = try risk({i()}); k ?? {i()} }}", lambda: f"{{ defer note(mut log, {self.int(0)}); {i()} }}",
        ])()

    def arms(self, d):
        text = self.r.choice(self.ARMS)
        return text.replace("{0}", self.int(d - 1)).replace("{1}", self.int(d - 1))

    def statement(self, d):
        r = self.r
        if r.random() < 0.5:
            return super().statement(d)
        body = lambda: "; ".join(self.statement(d - 1) for _ in range(r.randint(1, 3)))
        simple = [
            lambda: f"defer note(mut log, {r.choice(['n', 'm', 'v.a'])})", lambda: f"errdefer note(mut log, {r.choice(['n', '-m', 'u.a'])})", lambda: f"defer {{ {r.choice(['n', 'm', 'v.a'])} = {self.int(1)}; note(mut log, n) }}",
            lambda: f"defer {{ let _ = {self.int(1)}; note(mut log, 7) }}", lambda: f"risk_no(mut {self.list()}, {self.int()})?", lambda: f"let _ = try risk_no(mut {self.list()}, {self.int()})", lambda: f"if {self.bool()} {{ fail {r.choice(['Y.Zero', f'X {{ c: {self.int(1)}, v: {self.v(1)} }}'])} }}",
            lambda: f"if {self.bool()} {{ return \"early $n $v\" }}", lambda: f"let k = {self.int()}; m = k", lambda: f"let k = risk_v({self.v()}, mut {self.vplace()})?; k.a += 1; u = k",
            lambda: f"let k = try risk({self.int()}); note(mut log, if k is .Err(X {{ c, .. }}) {{ c }} else {{ 1 }})",
        ]
        if d <= 0 or r.random() < 0.6:
            return r.choice(simple)()
        jump = lambda: f"if {self.bool(1)} {{ {r.choice(['continue', 'break'])} }}"
        return r.choice([
            lambda: f"try {{ {body()}; let _ = risky(mut n, {self.int(1)})?; {body()} }} catch {{ X {{ c, v: k }} => {{ m = c; v = k; {body()} }}, Y.Zero => {{ {body()} }}, {r.choice(['_ => {}', '_ => ?', 'q => fail q', 'Y.Big { n: k } => { n = k }'])} }}",
            lambda: f"for i in 0..{r.randint(1, 4)} {{ defer note(mut log, n); {body()}; {jump()}; {body()} }}", lambda: f"for i in 0..{r.randint(1, 4)} {{ try {{ {jump()}; {body()}; m = risky(mut n, {self.int(1)})? }} catch {{ X {{ .. }} => {jump()}, _ => {{ {body()} }} }} }}",
            lambda: f"{{ {body()}; errdefer note(mut log, m); {body()} }}",
        ])()

    def whole(self, made):
        text = super().whole(made)
        head, main = text.split("pub fn main()")
        for i in range(self.count):
            main = re.sub(r'\$\{g%d\((\S+), (.*?\})\)\}' % i, r'${told_%d(\1, \2)}' % i, main)
        tellers = [f"""fn told_{i}(a: i64, v: V) -> str {{
    let log: Vec<i64> = []; let count = 0i64
    let end = try {{ g{i}(a, v, mut log, mut count)? }} catch {{ X {{ c, v }} => "X $c $v", Y.Zero => "Zero", Y.Big {{ n }} => "Big $n" }}
    "$end $log $count"
}}""" for i, f in enumerate(made) if f]
        return head + "\n".join(tellers) + "\npub fn main()" + main

    def function(self, i):
        return super().function(i).replace("v0: V) -> str {", "v0: V, mut log: Vec<i64>, mut count: i64) -> str fails { X, Y } {\n    count = a; defer { count += 1 }")


PROBE = """
@pulse.lua("engine.probe")
service Probe default Probe.Log {
    fn echo(n: i64) -> i64
    fn flip(b: bool) -> bool
    fn pair(n: i64) -> (i64, bool)
    fn maybe(n: i64) -> Option<i64>
    fn risky(n: i64) -> i64 fails { pulse.LuaError }
    fn risky_note(n: i64) fails { pulse.LuaError }
    fn seen(v: V, n: i64)
    fn sum(l: Vec<i64>, n: i64) -> i64
    fn handle(n: i64) -> pulse.Value
    @pulse.method fn number(v: pulse.Value, n: i64) -> i64
}
layer Probe.Log: Probe needs { std.sys.Stdio } {
    fn echo(n: i64) -> i64 { let _ = try std.sys.Stdio.write_out("echo $n\\n"); n }
    fn flip(b: bool) -> bool { let _ = try std.sys.Stdio.write_out("flip $b\\n"); !b }
    fn pair(n: i64) -> (i64, bool) { let _ = try std.sys.Stdio.write_out("pair $n\\n"); (n, n > 3) }
    fn maybe(n: i64) -> Option<i64> { let _ = try std.sys.Stdio.write_out("maybe $n\\n"); if n % 2 != 0 { .Some(n) } else { .None } }
    fn risky(n: i64) -> i64 fails { pulse.LuaError } { let _ = try std.sys.Stdio.write_out("risky $n\\n"); if n % 3 == 0 { fail pulse.LuaError { message: "bad $n" } }; n }
    fn risky_note(n: i64) fails { pulse.LuaError } { let _ = try std.sys.Stdio.write_out("risky_note $n\\n"); if n % 4 == 0 { fail pulse.LuaError { message: "a table" } } }
    fn seen(v: V, n: i64) { let _ = try std.sys.Stdio.write_out("seen ${v.a} ${v.b} $n\\n") }
    fn sum(l: Vec<i64>, n: i64) -> i64 { let _ = try std.sys.Stdio.write_out("sum ${l.len()} ${if l.is_empty() { "nil" } else { "${l[l.len() - 1]}" }} $n\\n"); l.len().to_i64() + n }
    fn handle(n: i64) -> pulse.Value { let _ = try std.sys.Stdio.write_out("handle $n\\n"); pulse.Value.stand_in(n.to_u64()) }
    fn number(v: pulse.Value, n: i64) -> i64 { let _ = try std.sys.Stdio.write_out("number ${v.id()} $n\\n"); v.id().to_i64() + n }
}
fn passed(n: i64) -> i64 needs { Probe } fails { pulse.LuaError } { Probe.risky_note(n)?; Probe.risky(n)? }
fn through(n: i64) -> i64 needs { Probe } { Probe.echo(n) - 1 }
"""


def with_engine(base):
    """The same random functions, which also call the engine. It writes a line for each call."""

    class Engine(base):
        NAME = base.NAME + "_engine"
        # Blood's check accepts a few functions that its build then refuses.
        BUILD = True
        HEAD = base.HEAD.replace("namespace " + base.NAME, "namespace " + base.NAME + "_engine") + PROBE

        def int(self, d=2):
            r = self.r
            if d <= 0 or r.random() < 0.75:
                return super().int(d)
            i = lambda: self.int(d - 1)
            return r.choice([
                lambda: f"Probe.echo({i()})", lambda: f"Probe.pair({i()}).0", lambda: f"(if Probe.pair({i()}).1 {{ {i()} }} else {{ {i()} }})", lambda: f"(Probe.maybe({i()}) ?? {i()})", lambda: f"(Probe.risky({i()}) ?? {i()})", lambda: f"through({i()})",
                lambda: f"Probe.sum({self.list()}, {i()})", lambda: f"(passed({i()}) ?? {i()})", lambda: f"(try {{ {self.calm('m')} + Probe.risky({i()})? + passed(n)? }} catch {{ pulse.LuaError {{ message }} => message.len().to_i64() }})", lambda: f"Probe.number(Probe.handle({r.randint(1, 9)}), {i()})",
                lambda: f"(match try Probe.risky({i()}) {{ .Ok(k) => k, .Err(k) => k.message.len().to_i64() }})", lambda: f"{{ let (k, f) = Probe.pair({i()}); if f {{ k }} else {{ {i()} }} }}",
            ])()

        def bool(self, d=2):
            return self.r.choice([lambda: f"Probe.flip({self.bool(d - 1)})", lambda: f"(Probe.handle({self.r.randint(1, 3)}) == Probe.handle(2))", lambda: f"(Probe.maybe({self.int(d - 1)}) is .Some(k) && k > 9)"])() if d > 0 and self.r.random() < 0.15 else super().bool(d)

        def statement(self, d):
            r = self.r
            if r.random() < 0.8:
                return super().statement(d)
            return r.choice([
                lambda: f"Probe.seen({self.v()}, {self.int()})", lambda: f"Probe.seen({self.vplace()}, {self.int(1)})", lambda: f"defer Probe.seen({self.vplace()}, {r.choice(['n', 'm'])})", lambda: f"let _ = Probe.echo({self.int()})", lambda: f"let _ = try Probe.risky_note({self.int()})",
                lambda: f"let k = Probe.handle({r.randint(1, 5)}); m = Probe.number(k, {self.int(1)})", lambda: f"let (k, f) = Probe.pair({self.int()}); if f {{ n = k }}", lambda: f"try {{ Probe.risky_note({self.int()})?; m = passed({self.int(1)})? }} catch {{ _ => n = {self.int(1)} }}",
                lambda: f"{self.list()} = {self.list()}.map {{ x => Probe.echo({self.calm('x')}) }}", lambda: f"vs.retain {{ t => Probe.flip({self.calm_bool('t.a')}) }}; vs.push(v); vs.push(u); vs.push(v)", lambda: f"for i in 0i64..Probe.echo({r.randint(1, 4)}) {{ {self.statement(0)}; Probe.seen(u, i) }}",
            ])()

        def whole(self, made):
            return re.sub(r"(fn told_.*? -> str|fn main\(\) needs \{ std.sys.Stdio)( \})?", lambda m: m[1] + (", Probe }" if m[2] else " needs { Probe }"), super().whole(made))

        def function(self, i):
            text = super().function(i)
            return re.sub(r"-> str( fails .*?\})? \{\n", lambda m: f"-> str needs {{ Probe }}{m[1] or ''} {{\n", text, count=1)

    return Engine


ARRAYS = """
struct Field { x: pulse.F32s, y: pulse.F64s, parts: Vec<pulse.F32s>, kept: Option<pulse.F64s>, m: pulse.Mat4 }
fn whole(x: f64) -> i64 { if x > -1e6 && x < 1e6 { x.to_i64() % 1000 } else { 5 } }
fn ramp(n: i64) -> pulse.F32s { let a = pulse.F32s.new(5, n.to_f64()); for i in 0u64..5 { a.set(i, (n + i.to_i64()).to_f64() * 0.3) }; a }
fn double(l: Vec<i64>) -> pulse.F64s { let out: Vec<f64> = []; for i in 0u64..5 { out.push(if i < l.len() { l[i].to_f64() * 0.7 } else { 1.5 }) }; pulse.F64s.from_list(out) }
fn push_on(mut a: pulse.F32s, by: i64) -> i64 { a.add_number(by.to_f64() * 0.1); whole(a.sum()) }
fn Field.move_on(mut f: Field, k: i64) { f.x.add_scaled(f.parts[0], k.to_f64() * 0.01); f.y.lerp_number(k.to_f64(), 0.25); f.x.clamp(-900.0, 900.0) }
fn bigger(a: pulse.F32s, b: pulse.F32s) -> pulse.F32s { let c = a.clone(); c.max(b); c }
"""


def with_arrays(base):
    """The same random functions, which also work on arrays of the package."""

    class Arrays(base):
        NAME = base.NAME + "_arrays"
        BUILD = True
        HEAD = base.HEAD.replace("namespace " + base.NAME, "namespace " + base.NAME + "_arrays") + ARRAYS

        def single(self):
            return self.r.choice(["fa", "fb", "fl.x", "fl.parts[0]", f"fl.parts[{self.r.choice('nm')}.to_u64() % 2]"])

        def single_value(self, d):
            r = self.r
            return r.choice([self.single, self.single, lambda: f"ramp({self.int(d - 1)})", lambda: f"bigger({self.single()}, {self.single()})", lambda: f"pulse.F32s.new(5, {self.number(d - 1)})", lambda: f"(if {self.bool(0)} {{ ramp(n) }} else {{ {self.single()}.clone() }})"])()

        def double(self):
            return self.r.choice(["fd", "fl.y"])

        def number(self, d):
            return self.r.choice([lambda: f"({self.int(d)}.to_f64() * 0.1)", lambda: f"{self.single()}.get({self.r.randint(0, 4)})", lambda: f"{self.double()}.get({self.int(0)}.to_u64() % 5)", lambda: f"({self.single()}.{self.r.choice(['lowest', 'highest'])}() ?? 0.5)"])()

        def change(self, d):
            """A call that changes an array, sometimes only its first numbers."""
            r = self.r
            first, count = r.choice([("", ""), ("_first", str(r.randint(0, 5)))])
            comma = lambda s: ", ".join(p for p in (s, count) if p)
            a, b = r.choice([(self.single(), lambda: self.single_value(d)), (self.double(), lambda: r.choice(["fd", "fl.y", f"double({self.list()})"]))])
            return r.choice([
                lambda: f"{a}.{r.choice(['add', 'sub', 'mul', 'min', 'max', 'copy_from'])}{first}({comma(b())})", lambda: f"{a}.{r.choice(['add_scaled', 'lerp'])}{first}({b()}, {comma(self.number(d))})",
                lambda: f"{a}.{r.choice(['add', 'sub', 'mul', 'div', 'min', 'max'])}_number{first}({comma(self.number(d))})", lambda: f"{a}.{r.choice(['neg', 'abs', 'floor', 'sqrt'])}{first}({comma('')})", lambda: f"{a}.fill{first}({comma(self.number(d))})",
                lambda: f"{a}.clamp{first}(-50.0, {comma('70.5')})", lambda: f"{a}.set({self.int(1)}.to_u64() % 5, {self.number(d)})",
            ])()

        def int(self, d=2):
            r = self.r
            if d <= 0 or r.random() < 0.75:
                return super().int(d)
            return r.choice([
                lambda: f"whole({self.number(d - 1)})", lambda: f"whole({self.single_value(d)}.sum())", lambda: f"whole({self.single()}.dot({self.single_value(d)}))", lambda: f"push_on(mut {self.single()}, {self.int(d - 1)})",
                lambda: f"whole({self.double()}.dot(double({self.list()})))", lambda: f"{{ {self.change(d - 1)}; {self.int(d - 1)} }}", lambda: f"whole({self.single_value(d)}.get({self.int(d - 1)}.to_u64() % 5))",
                lambda: f"(match {self.single()}.lowest_first({r.randint(0, 2)}) {{ .Some(k) => whole(k), .None => {self.int(d - 1)} }})", lambda: f"(if fl.kept is .Some(k) {{ whole(k.get(1)) }} else {{ {self.int(d - 1)} }})",
            ])()

        def statement(self, d):
            r = self.r
            if r.random() < 0.7:
                return super().statement(d)
            return r.choice([
                lambda: self.change(2), lambda: self.change(2), lambda: self.change(1), lambda: f"fl.move_on({self.int()})", lambda: f"let c = {self.single()}.clone(); {self.change(1)}; m = whole(c.sum()); {self.single()} = c",
                lambda: f"{self.single()} = {r.choice(['fa.clone()', 'bigger(fa, fb)', 'ramp(m)'])}", lambda: f"fl.parts = [ramp({self.int(1)}), {self.single()}.clone(), fb.clone()]", lambda: f"fl.kept = {r.choice(['.None', '.Some(fd.clone())', '.Some(double(l))'])}",
                lambda: f"for a in mut fl.parts {{ a.add_number({self.calm('n', 0)}.to_f64()); {r.choice(['', 'm = whole(a.sum())'])} }}", lambda: f"for a in fl.parts {{ m = (m + whole(a.get(2))) % 1000 }}", lambda: f"for i in 0..fa.len() {{ {self.change(1)}; fa.set(i, fb.get(i) * 0.5) }}",
                lambda: f"{r.choice(['mt', 'fl.m'])}.{r.choice(['translate', 'scale'])}({self.number(1)}, {self.number(0)}, 0.5)", lambda: r.choice(["fl.m.mul(mt)", "mt.mul(fl.m)", "mt.copy_from(fl.m)", "mt.set_product(fl.m, fl.m)", "mt = fl.m.clone()", "mt.reset()", "let _ = mt.invert()", "if !fl.m.invert() { fl.m = mt.clone() }"]),
                lambda: f"{r.choice([self.single, self.double])()}.transform_first({r.choice(['mt', 'fl.m'])}, 4)", lambda: f"m = whole(mt.get({self.int(1)}.to_u64() % 16))",
                lambda: f"let c = Vec.filled(2, {self.single()}.clone()); c[1].neg(); fl.parts = c",
            ])()

        def function(self, i):
            start = "\n    let fa = ramp(a); let fb = pulse.F32s.new(5, 0.1); let fd = double(l); let fl = Field { x: ramp(3), y: double([a]), parts: [fa.clone(), ramp(1)], kept: .None, m: pulse.Mat4.identity() }; let mt = fl.m.clone()\n"
            text = re.sub(r"(let rg = std\.rand\.seeded\([^\n]*\n)", lambda m: m[1] + start[1:], super().function(i), count=1)
            assert "let fa" in text
            return re.sub(r'"\$n \$m', '"${mt.to_list()} ${fl.m.to_list()} ${fa.to_list()} ${fb.to_list()} ${fd.to_list()} ${fl.x.to_list()} ${fl.y.to_list()} ${fl.parts[1].to_list()} $n $m', text)

    return Arrays


GENERICS = """
fn t_same<T>(move a: T) -> T { a }
fn t_at<T: std.Clone>(l: Vec<T>, i: i64, or: T) -> T { if l.len() == 0 { or.clone() } else { l[i.to_u64() % l.len()].clone() } }
fn t_or<T>(move a: Option<T>, move b: T) -> T { match a { .Some(k) => k, .None => b } }
fn t_put<T>(mut l: Vec<T>, move a: T) -> i64 { if l.len() > 6 { l.clear() }; l.push(a); l.len().to_i64() }
fn t_set<T: std.Clone + std.Eq>(mut a: T, b: T) -> bool { if a == b { return false }; a = b.clone(); true }
fn t_count<T: std.Eq>(l: Vec<T>, a: T) -> i64 { let k = 0i64; for x in l { if x == a { k += 1 } }; k }
fn t_most<T: std.Ord + std.Clone>(l: Vec<T>, or: T) -> T { let k = or.clone(); for x in l { if x > k { k = x.clone() } }; k }
fn t_swap<A, B>(move a: A, move b: B) -> (B, A) { (b, a) }
fn t_show<T: std.Show + std.Clone>(l: Vec<T>) -> i64 { let k = ""; for x in l { k.push("$x,") }; k.len().to_i64() }
fn t_twice<T: std.Clone>(a: T) -> Vec<T> { let k = t_same(a.clone()); [k, a.clone()] }
fn t_deep<T: std.Clone + std.Eq>(l: Vec<T>, a: T, n: i64) -> i64 { if n <= 0 { t_count(l, a) } else { let k = t_twice(a); (t_deep(k, a, n - 1) + t_deep(l, k[0], n - 2)) % 1000 } }
"""


def with_passing(base):
    """The same random functions, which also call functions with type parameters."""

    class Passing(base):
        NAME = base.NAME + "_passing"
        BUILD = True
        HEAD = base.HEAD.replace("namespace " + base.NAME, "namespace " + base.NAME + "_passing") + GENERICS

        def int(self, d=2):
            r = self.r
            if d <= 0 or r.random() < 0.7:
                return super().int(d)
            i = lambda: self.int(d - 1)
            return r.choice([
                lambda: f"t_same({i()})", lambda: f"t_at({self.list()}, {i()}, {i()})", lambda: f"t_at(vs, {i()}, {self.v(d - 1)}).a", lambda: f"t_or(o, {i()})", lambda: f"t_or(w.o, {self.v(d - 1)}).a",
                lambda: f"t_put(mut {self.list()}, {i()})", lambda: f"t_put(mut vs, {self.v(d - 1)})", lambda: f"t_count({self.list()}, {i()})", lambda: f"t_count(vs, {self.v(d - 1)})", lambda: f"t_most({self.list()}, {i()})",
                lambda: f"t_swap({i()}, {self.v(d - 1)}).{r.choice(['0.a', '1'])}", lambda: f"{{ let (k, t) = t_swap({self.v(d - 1)}, {i()}); t.a += k; t.a % 1000 }}", lambda: f"t_show({r.choice([self.list(), 'vs'])})",
                lambda: f"t_deep({self.list()}, {i()}, {r.randint(0, 3)})", lambda: f"t_deep(vs, {self.v(d - 1)}, {r.randint(0, 3)})", lambda: f"{{ let k = t_twice({self.v(d - 1)}); k[0].a += 1; (k[0].a + k[1].a) % 1000 }}",
                lambda: f"t_twice(w)[{r.randint(0, 1)}].v.a", lambda: f"V.kept({self.v(d - 1)}, {i()}, {i()})",
            ])()

        def bool(self, d=2):
            r = self.r
            if d <= 0 or r.random() < 0.8:
                return super().bool(d)
            return r.choice([lambda: f"t_set(mut {r.choice(['n', 'm'])}, {self.int(d - 1)})", lambda: f"t_set(mut {self.vplace()}, {self.v(d - 1)})", lambda: f"t_set(mut {self.list()}, {self.list()}.clone())", lambda: f"t_set(mut e, {self.e(d - 1)})"])()

        def statement(self, d):
            r = self.r
            if r.random() < 0.75:
                return super().statement(d)
            return r.choice([
                lambda: f"{self.vplace()} = t_same({self.v()})", lambda: f"let k = t_same({self.vplace()}); k.a = {self.int(1)}; m = k.a", lambda: f"vs = t_twice({self.v()}); vs.push(v)", lambda: f"let k = t_twice(w); k[0].l.push(1); k[1].v.a = 5; w = k[{r.randint(0, 1)}].clone()",
                lambda: f"let _ = t_set(mut {self.vplace()}, {self.v()})", lambda: f"let (k, t) = t_swap({self.v()}, l.clone()); l = k; u = t", lambda: f"let _ = t_put(mut {self.list()}, {self.int()})", lambda: f"{r.choice(['e', 'w.e'])} = t_or(.Some({self.e(1)}), e)",
            ])()

    Passing.HEAD += "fn V.kept<T>(v: V, move a: T, move b: T) -> T { if v.a % 2 == 0 { a } else { b } }\n"
    return Passing


CLOSURES = """
fn c_each<T>(l: Vec<T>, f: T -> ()) { for x in l { f(x) } }
fn c_each_at<T>(l: Vec<T>, f: (i64, T) -> ()) { for i in 0..l.len() { f(i.to_i64(), l[i]) } }
fn c_sum<T>(l: Vec<T>, f: T -> i64) -> i64 { let s = 0i64; for x in l { s = (s * 3 + f(x)) % 1000 }; s }
fn c_has<T>(l: Vec<T>, f: T -> bool) -> bool { for x in l { if f(x) { return true } }; false }
fn c_change<T>(mut l: Vec<T>, f: (mut T) -> ()) { for i in 0..l.len() { f(mut l[i]) } }
fn c_change_all<T>(mut l: Vec<T>, f: (mut T) -> i64) -> i64 { let s = 0i64; for x in mut l { s = (s + f(mut x)) % 1000 }; s }
fn c_make<T>(n: i64, f: i64 -> T) -> Vec<T> { let l: Vec<T> = []; for i in 0i64..n { l.push(f(i)) }; l }
fn c_twice(f: () -> i64) -> i64 { let k = f(); (k * 7 - f()) % 1000 }
fn c_step(mut n: i64, f: (mut i64, i64) -> i64) -> i64 { let k = f(mut n, 3); n = (n + 1) % 1000; (k + f(mut n, k)) % 1000 }
fn c_on(mut v: V, by: i64, f: (mut V, i64) -> i64) -> i64 { if v.a > 500 { return by % 1000 }; let k = f(mut v, by); v.a = (v.a + k) % 1000; k }
fn c_deep(l: Vec<i64>, n: i64, f: i64 -> i64) -> i64 { if n <= 0 { c_sum(l, f) } else { c_deep(l, n - 1) { x => (f(x) + n) % 1000 } } }
fn c_pair(n: i64, f: i64 -> (i64, V)) -> i64 { let (k, v) = f(n); (k - v.a) % 1000 }
fn c_best<T: std.Clone>(l: Vec<T>, or: T, f: (T, T) -> bool) -> T { let k = or.clone(); for x in l { if f(x, k) { k = x.clone() } }; k }
fn c_until(n: i64, f: i64 -> bool) -> i64 { let k = 0i64; for i in 0i64..n { if i == 1 { continue }; if f(i) { break }; k += i + 1 }; k }
fn c_two(n: i64, f: i64 -> i64, g: i64 -> i64) -> i64 { (g(f(n)) - f(g(n))) % 1000 }
fn c_line(n: i64, f: i64 -> i64) -> i64 { f(n) }
"""

FAILING_CLOSURES = """
fn f_sum<T>(l: Vec<T>, f: T -> i64 fails E) -> i64 fails E { let s = 0i64; for x in l { s = (s * 3 + f(x)?) % 1000 }; s }
fn f_own(l: Vec<i64>, f: i64 -> i64 fails E) -> i64 fails { Y, E } { let s = 0i64; for x in l { if x == 5 { fail Y.Big { n: s } }; s = (s + f(x)?) % 1000 }; s }
fn f_change<T>(mut l: Vec<T>, f: (mut T) -> () fails E) fails E { for i in 0..l.len() { f(mut l[i])? } }
fn f_step(mut n: i64, mut l: Vec<i64>, f: (mut i64, i64) -> i64 fails E) -> i64 fails E { defer note(mut l, n); errdefer note(mut l, -n); let k = f(mut n, 3)?; n = (n + k) % 1000; k }
fn f_wrap(l: Vec<i64>, f: i64 -> i64 fails E) -> i64 fails { Y, E } { (f_own(l) { x => (f(x)? + 1) % 1000 }? + f_sum(l, f)?) % 1000 }
fn f_pair(n: i64, f: i64 -> (i64, V) fails E) -> i64 fails E { let (k, v) = f(n)?; (k - v.a) % 1000 }
"""


def with_closures(base):
    """The same random functions, which also call functions that take closures."""
    fails = base is RandomFails

    class Closures(base):
        NAME = base.NAME + "_closures"
        BUILD = True
        HEAD = base.HEAD.replace("namespace " + base.NAME, "namespace " + base.NAME + "_closures") + CLOSURES + (FAILING_CLOSURES if fails else "")

        def step(self, x, result, bad, d):
            """A statement of a closure with the number `x`. `result`: what it can return early. `bad`: it can fail."""
            r = self.r
            c = lambda: self.calm(x)
            if bad and r.random() < 0.3:
                return r.choice([lambda: f"let _ = risk({c()})?", lambda: f"if {self.calm_bool(x)} {{ fail {r.choice(['Y.Zero', f'Y.Big {{ n: {c()} }}'])} }}", lambda: f"m = risky(mut n, {c()})?", lambda: f"let k = risk_v(v, mut u)?; m = k.a", lambda: f"defer {{ m = ({c()} + 1) % 1000 }}", lambda: f"errdefer {{ n = {c()} }}"])()
            return r.choice([
                lambda: f"n = {c()}", lambda: f"m = (m + {c()}) % 1000", lambda: f"u = V {{ a: {c()} }}", lambda: f"u.a = {c()}", lambda: f"w.v.a = {c()}", lambda: f"{self.list()}.push({c()})", lambda: f"let k = {c()}; n = (k - n) % 1000", lambda: f"two.q = V {{ a: {c()}, ..two.p }}",
                lambda: f"if {self.calm_bool(x)} {{ {self.step(x, result, bad, d - 1)} }}" if d > 0 else "n = 1", lambda: f"if {self.calm_bool(x)} {{ return {result()} }}",
                lambda: f"for i in 0i64..{r.randint(1, 4)} {{ if {self.calm_bool('i')} {{ {r.choice(['continue', 'break'])} }}; {self.step('i', result, bad, d - 1)} }}" if d > 0 else "m = 2",
                lambda: f"c_each({self.list()}) {{ y => {self.step('y', lambda: '()', False, d - 1)} }}" if d > 0 else "u.a = 3", lambda: f"e = {r.choice(['E.No', f'E.One({c()})', f'E.Has {{ v: u, tag: {c()} }}'])}", lambda: f"let _ = add(mut {r.choice(['n', 'm'])}, {c()})",
            ])()

        def body(self, x, result, bad=False):
            r = self.r
            steps = [self.step(x, result, bad, 1) for _ in range(r.choice([0, 0, 1, 1, 2, 3]))]
            if bad:
                steps.append(r.choice([f"let _ = risk({self.calm(x)})?", f"n = risky(mut m, {self.calm(x)})?", f"if {self.calm_bool(x)} {{ fail Y.Zero }}"]))
            return "; ".join(steps + [result()])

        def num(self, x, bad=False):
            return self.body(x, lambda: self.calm(x), bad)

        def int(self, d=2):
            r = self.r
            if d <= 0 or r.random() < 0.65:
                return super().int(d)
            i = lambda: self.int(d - 1)
            if fails and r.random() < 0.4:
                end = r.choice(["?", f" ?? {i()}"])
                return "(" + r.choice([
                    lambda: f"f_sum({self.list()}) {{ x => {self.num('x', True)} }}", lambda: f"f_sum(vs) {{ t => {self.num('t.a', True)} }}", lambda: f"f_own({self.list()}) {{ x => {self.num('x', True)} }}", lambda: f"f_wrap({self.list()}) {{ x => {self.num('x', True)} }}",
                    lambda: f"f_step(mut {r.choice(['n', 'm', 'two.n'])}, mut log) {{ mut t, k => {r.choice(['t = (t + k) % 1000', 't = 5', 't = risk(k)?'])}; {self.num(r.choice(['t', 'k']), True)} }}", lambda: f"f_pair({i()}) {{ x => {self.body('x', lambda: f'({self.calm(chr(120))}, u)', True)} }}",
                    lambda: f"f_sum({self.list()}, risk)", lambda: f"f_own({self.list()}, risk)", lambda: f"f_pair({i()}, risk_two)", lambda: f"f_step(mut n, mut log, risky)",
                ])() + end + ")"
            return "(" + r.choice([
                lambda: f"c_sum({self.list()}) {{ x => {self.num('x')} }}", lambda: f"c_sum(vs) {{ t => {self.num('t.a')} }}", lambda: f"c_change_all(mut {self.list()}) {{ mut x => {r.choice(['x = (x * 2) % 1000', 'x += 1; if x > 5 { return 3 }'])}; {self.num('x')} }}", lambda: f"c_change_all(mut vs) {{ mut t => {r.choice(['t.a = (t.a * 2) % 1000', 't = V { a: 7, ..t }'])}; {self.num('t.a')} }}",
                lambda: f"total(c_make({r.randint(0, 5)}) {{ x => {self.num('x')} }})", lambda: f"c_twice() {{ {self.num('m')} }}", lambda: f"c_step(mut {r.choice(['n', 'm', 'two.n'])}) {{ mut t, k => {r.choice(['t = (t + k) % 1000', 't = 5', 'if k > 5 { t = 1 }'])}; {self.num(r.choice(['t', 'k']))} }}",
                lambda: f"c_on(mut {self.vplace()}, {i()}) {{ mut t, k => {r.choice(['t.a = k % 1000', 't = V { a: 7, ..t }', 't.bump(k)'])}; {self.num(r.choice(['t.a', 'k']))} }}", lambda: f"c_deep({self.list()}, {r.randint(0, 3)}) {{ x => {self.num('x')} }}", lambda: f"c_pair({i()}) {{ x => {self.body('x', lambda: f'({self.calm(chr(120))}, {self.vplace()})')} }}",
                lambda: f"c_until({r.randint(0, 6)}) {{ x => {self.body('x', lambda: self.calm_bool('x'))} }}", lambda: f"c_two({i()}, {{ x => {self.num('x')} }}, {{ x => {self.calm('x')} }})", lambda: f"c_line({i()}) {{ x => {self.num('x')} }}", lambda: f"({i()} + c_line({i()}) {{ x => {self.num('x')} }} - {i()}) % 1000",
                lambda: f"c_best({self.list()}, {i()}) {{ x, y => {self.calm('x')} > {self.calm('y')} }}", lambda: f"c_best(vs, {self.v(d - 1)}) {{ x, y => {self.calm('x.a')} > {self.calm('y.a')} }}.a",
                lambda: f"c_two({i()}, worth_of, {{ x => {self.calm('x')} }})", lambda: f"c_step(mut {r.choice(['n', 'm'])}, add)", lambda: f"c_pair({i()}) {{ x => split(make(x)) }}", lambda: f"c_on(mut {self.vplace()}, {i()}, bumped)", lambda: f"total({self.list()}.map(worth_of))",
            ])() + ")"

        def bool(self, d=2):
            if d <= 0 or self.r.random() < 0.85:
                return super().bool(d)
            return f"(c_has({self.list()}) {{ x => {self.body('x', lambda: self.calm_bool('x'))} }})"

        def statement(self, d):
            r = self.r
            if r.random() < 0.65:
                return super().statement(d)
            none = lambda: "()"
            if fails and r.random() < 0.3:
                return r.choice([lambda: f"f_change(mut {self.list()}) {{ mut x => x = risk(x)?; {self.body('x', none, True)} }}?", lambda: f"f_change(mut vs) {{ mut t => t.bump(3); {self.body('t.a', none, True)} }}?"])()
            return r.choice([
                lambda: f"c_each({self.list()}) {{ x => {self.body('x', none)} }}", lambda: f"c_each(vs) {{ t => {self.body('t.a', none)} }}", lambda: f"c_each_at({self.list()}) {{ i, x => {self.body(r.choice(['i', 'x']), none)} }}", lambda: f"c_each_at(vs) {{ i, t => {self.body(r.choice(['i', 't.a']), none)} }}",
                lambda: f"c_change(mut {self.list()}) {{ mut x => x = (x * 3) % 1000; {self.body('x', none)} }}", lambda: f"c_change(mut vs) {{ mut t => {r.choice(['t = V { a: t.a, b: 1.5 }', 't.a -= 1', 't.bump(2)'])}; {self.body('t.a', none)} }}",
                lambda: f"for i in 0i64..{r.randint(1, 4)} {{ if {self.bool(1)} {{ {r.choice(['continue', 'break'])} }}; c_each({self.list()}) {{ x => {self.body(r.choice(['i', 'x']), none)} }} }}",
                lambda: f"vs = c_make(3) {{ x => {self.body('x', lambda: f'V {{ a: {self.calm(chr(120))} }}')} }}", lambda: f"l = c_make({r.randint(0, 5)}) {{ x => {self.num('x')} }}",
            ])()

    Closures.HEAD += "fn worth_of(n: i64) -> i64 { (n * 3) % 1000 }\nfn bumped(mut v: V, n: i64) -> i64 { v.bump(n); n % 10 }\n"
    return Closures


def run(cmd, cwd=None, env=None, stdout=None):
    if stdout:
        with open(stdout, "w") as out:
            p = subprocess.run(cmd, stdout=out, stderr=subprocess.PIPE, cwd=cwd, env=env, timeout=600)
        return p.returncode, "", p.stderr.decode(errors="replace")
    p = subprocess.run(cmd, capture_output=True, cwd=cwd, env=env, timeout=600)
    return p.returncode, p.stdout.decode(errors="replace"), p.stderr.decode(errors="replace")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blood", required=True)
    ap.add_argument("--bloodmoon", required=True)
    ap.add_argument("--lua", required=True)
    ap.add_argument("--pulse", default=os.path.join(ROOT, "tools/pulse/pulse"))
    ap.add_argument("--random", type=int, default=100)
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

    def translate(path, db, *options):
        out = os.path.join(work, os.path.basename(path)[:-6] + "".join(options) + ".lua")
        if os.path.exists(out):
            os.remove(out)
        code, _, err = run([pulse, path, "-o", out, "--db", os.path.join(work, db), *options], env=env)
        return code, err, out

    def native(folder, names):
        for n in names:
            code, out, err = run([blood, "build", "--db", os.path.join(work, "db-native-" + os.path.basename(folder)), f"{n}.main", "-o", os.path.join(work, n)], cwd=folder)
            if code:
                return fail(n, "native build: " + out + err)

    def compare(path, db, name, *options):
        code, err, out = translate(path, db, *options)
        if code:
            return fail(name, err)
        return out

    cases = os.path.join(HERE, "cases")

    def package(name, files):
        folder = os.path.join(work, name + "-source")
        os.makedirs(folder, exist_ok=True)
        for file, text in [("package", f'Package {{ name: "{name}" }}\n')] + files:
            with open(os.path.join(folder, file + ".blood"), "w") as h:
                h.write(text)
        return folder

    # Games with the package `pulse` beside them, in one workspace.
    game = os.path.join(work, "game")
    for part, source in (("services", os.path.join(HERE, "services")), ("pulse", os.path.join(ROOT, "tools/pulse/package")), ("stars", os.path.join(ROOT, "examples/pulse"))):
        shutil.rmtree(os.path.join(game, part), ignore_errors=True)
        shutil.copytree(source, os.path.join(game, part))
    with open(os.path.join(game, "workspace.blood"), "w") as h:
        h.write('Workspace { members: ["pulse", "services", "stars"] }\n')
    for part in ("services", "stars"):
        with open(os.path.join(game, part, "package.blood")) as h:
            text = re.sub(r'"[./]+tools/pulse/package"', '"../pulse"', h.read())
        with open(os.path.join(game, part, "package.blood"), "w") as h:
            h.write(text)
    engine = os.path.join(game, "services/engine.lua")
    random_engine = [extra(kind)(a.seed, min(a.random, most)) for extra in (with_engine, with_arrays, with_passing, with_closures) for kind, most in ((RandomData, 40), (RandomFails, 34))]

    def member(name):
        """A package in a workspace of its own, with a copy of `pulse`. So several can be checked at once."""
        space = os.path.join(work, name + "-game")
        shutil.rmtree(os.path.join(space, "pulse"), ignore_errors=True)
        shutil.copytree(os.path.join(game, "pulse"), os.path.join(space, "pulse"))
        folder = os.path.join(space, name)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "package.blood"), "w") as h:
            h.write(f'Package {{ name: "{name}", deps: [Dep {{ name: "pulse", source: .Path {{ path: "../pulse" }} }}] }}\n')
        with open(os.path.join(space, "workspace.blood"), "w") as h:
            h.write(f'Workspace {{ members: ["pulse", "{name}"] }}\n')
        return folder

    folders = {kind.NAME: member(kind.NAME) for kind in random_engine}
    array_stops = member("array_stops")
    for n, body in ARRAY_STOPS.items():
        with open(os.path.join(array_stops, n + ".blood"), "w") as h:
            h.write(ARRAY_STOP_HEAD % (n, body))

    def in_engine(path, engine=engine):
        """Runs the Lua file with the engine. Blood Moon may read only a folder that is named."""
        folder = os.path.join(work, "lua-" + os.path.basename(path)[:-4])
        os.makedirs(folder, exist_ok=True)
        path = shutil.copy(path, folder)
        return ("Blood Moon", run([moon, "run", "--read", folder, engine, path])), ("C Lua", run([lua, engine, path]))

    made = package("random", [("random", Random(a.seed, a.random).program())])
    data = package("random_data", [])
    kinds = RandomData(a.seed, min(a.random, 70))
    failing = package("random_fails", [])
    # Each of these is two functions, and one Lua file holds about 190.
    fails = RandomFails(a.seed, min(a.random, 40))
    folders.update({kinds.NAME: data, fails.NAME: failing})
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda k: k.program(blood, folders[k.NAME]), random_engine + [kinds, fails]))
    last = package("ends", [(n, ENDS_HEAD % (n, "needs { std.sys.Stdio } " + text if not text.startswith("-> u8") else "-> u8 needs { std.sys.Stdio }" + text[5:])) for n, text in ENDS.items()])
    stops = package("stops", [(n, STOP_HEAD % (n, body)) for n, body in STOPS.items()])

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        builds = [pool.submit(native, cases, ["cases." + n for n in CASES]), pool.submit(native, made, ["random"]), pool.submit(native, data, ["random_data"]), pool.submit(native, failing, ["random_fails"]), pool.submit(native, last, ["ends." + n for n in ENDS]), pool.submit(native, stops, ["stops." + n for n in STOPS])]
        builds += [pool.submit(native, os.path.join(game, "services"), ["services." + n for n in SERVICES])]
        services = [pool.submit(lambda n: (n, compare(os.path.join(game, "services", n + ".blood"), "db-services-" + n, n)), n) for n in SERVICES + ["wrong"]]
        builds += [pool.submit(native, os.path.join(game, "stars"), ["stars.native", "stars.dust"])]
        stars = pool.submit(compare, os.path.join(game, "stars/stars.blood"), "db-stars", "stars")
        builds += [pool.submit(native, folders[k.NAME], [k.NAME]) for k in random_engine]
        builds += [pool.submit(native, array_stops, ["array_stops." + n for n in ARRAY_STOPS])] if ARRAY_STOPS else []
        services += [pool.submit(lambda n: (n, compare(os.path.join(folders[n], n + ".blood"), "db-" + n, n)), k.NAME) for k in random_engine]
        # The same with every closure passed as a Lua function.
        services += [pool.submit(lambda n: (n, compare(os.path.join(folders[n], n + ".blood"), "db-passed-" + n, n, PASS)), k.NAME) for k in random_engine if k.NAME.endswith("_closures")]
        for b in builds:
            b.result()
        luas = [pool.submit(lambda n, db, path: (n, compare(path, db, n)), n, db, path) for n, db, path in
                [("cases." + n, "db-" + n, os.path.join(cases, n + ".blood")) for n in CASES] + [("random", "db-random", os.path.join(made, "random.blood")), ("random_data", "db-random-data", os.path.join(data, "random_data.blood")), ("random_fails", "db-random-fails", os.path.join(failing, "random_fails.blood")), ("stars.dust", "db-dust", os.path.join(game, "stars/dust.blood"))]]
        luas += [pool.submit(lambda n: ("cases." + n, compare(os.path.join(cases, n + ".blood"), "db-passed-" + n, n, PASS)), n) for n in ("passed", "placed", "generic") if n in CASES]
        ends = [pool.submit(lambda n: ("stops." + n, compare(os.path.join(stops, n + ".blood"), "db-stop-" + n, n)), n) for n in STOPS]
        ends += [pool.submit(lambda n: ("array_stops." + n, compare(os.path.join(array_stops, n + ".blood"), "db-stop-" + n, n)), n) for n in ARRAY_STOPS]
        finals = [pool.submit(lambda n: (n, compare(os.path.join(last, n + ".blood"), "db-end-" + n, n)), n) for n in ENDS]
        finals = [f.result() for f in finals]
        programs = [l.result() for l in luas]
        ends = [e.result() for e in ends]
        services = [s.result() for s in services]
        stars = stars.result()
    stopped = 0
    for name, path in ends:
        if not path or not os.path.exists(os.path.join(work, name)):
            continue
        want = run([os.path.join(work, name)])
        got = [run([moon, "run", path]), run([lua, path])]
        if want[0] == 0 or any(g[0] == 0 or g[1] != want[1] for g in got):
            fail(name, f"native {want[:2]}, Blood Moon {got[0]}, C Lua {got[1]}")
        else:
            stopped += 1
    ended = 0
    for name, path in finals:
        if not path or not os.path.exists(os.path.join(work, "ends." + name)):
            continue
        for full in [None] + ["/dev/full"] * os.path.exists("/dev/full"):
            want, *got = [run(cmd, stdout=full) for cmd in ([os.path.join(work, "ends." + name)], [moon, "run", path], [lua, path])]
            if any(g != want for g in got):
                fail(f"ends.{name}", f"with {full or 'a pipe'}: native {want}, Blood Moon {got[0]}, C Lua {got[1]}")
            else:
                ended += 1
    print(f"ok ends: {ended} equal ends")
    for k in random_engine:
        print(f"ok {k.NAME}: {k.kept} of {k.count} functions, the others Blood refuses")
    print(f"ok random_fails: {fails.kept} of {fails.count} functions, the others Blood refuses")
    print(f"ok random_data: {kinds.kept} of {kinds.count} functions, the others Blood refuses")
    print(f"ok stops: {stopped} programs")
    for name, path in programs:
        if not path or not os.path.exists(os.path.join(work, name)):
            continue
        want = run([os.path.join(work, name)])
        if want[2]:
            fail(name, "native: " + want[2])
            continue
        for who, cmd in (("Blood Moon", [moon, "run", path]), ("C Lua", [lua, path])):
            if who == "C Lua" and name[6:] in ONLY_BLOODMOON:
                continue
            got = run(cmd)
            if got[:2] != want[:2]:
                lines = [f"native {x!r}, {who} {y!r}" for x, y in zip(want[1].split("\n"), got[1].split("\n")) if x != y]
                fail(f"{name}{PASS * (PASS in path)} in {who}", "\n".join(lines[:3]) + got[2])
            else:
                print(f"ok {name}{PASS * (PASS in path)} in {who}: {want[1].count(chr(10))} equal lines")

    def comments(path, word):
        with open(path) as h:
            return [(i + 1, m[1]) for i, l in enumerate(h) for m in [re.search(rf"// {word}: (.+)$", l)] if m]

    for name, path in services:
        program = os.path.join(work, name if name.startswith("random") else "services." + name)
        if not path or name != "wrong" and not os.path.exists(program):
            continue
        if name == "wrong":
            want = sorted(text for _, text in comments(os.path.join(game, "services/wrong.blood"), "gives"))
            for who, (code, out, err) in in_engine(path):
                got = [l.split("\t")[1] for l in out.strip().split("\n")]
                missing = [w for w in want if not any(w in g for g in got)]
                if code or missing or len(got) != len(want):
                    fail(f"wrong in {who}", f"missing {missing}, got {got}\n{err}")
                else:
                    print(f"ok wrong in {who}: {len(want)} messages")
            continue
        want = run([program])
        for who, got in in_engine(path):
            if got != want:
                lines = [f"native {x!r}, {who} {y!r}" for x, y in zip(want[1].split("\n"), got[1].split("\n")) if x != y]
                fail(f"{os.path.basename(program)}{PASS * (PASS in path)} in {who}", "\n".join(lines[:3]) + got[2])
            else:
                print(f"ok {os.path.basename(program)}{PASS * (PASS in path)} in {who}: {want[1].count(chr(10))} equal lines")

    if stars and os.path.exists(os.path.join(work, "stars.native")):
        want = run([os.path.join(work, "stars.native")])
        for who, got in in_engine(stars, os.path.join(game, "stars/engine.lua")):
            if got != want:
                fail(f"examples/pulse in {who}", f"native {want}, {who} {got}")
            else:
                print(f"ok examples/pulse in {who}: {want[1].count(chr(10))} equal lines")

    for path in (os.path.join(HERE, "refused/refused.blood"), os.path.join(game, "services/refused.blood")):
        want = comments(path, "refused")
        code, err, out = translate(path, "db-refused-" + os.path.basename(os.path.dirname(path)))
        got = [(int(m[1]), m[2]) for m in re.finditer(r"^(?:services/)?refused\.blood:(\d+):\d+: Pulse can't translate (.+) yet$", err, re.M)]
        if code != 1 or sorted(got) != sorted(want) or len(got) != len(err.strip().split("\n")) or os.path.exists(out):
            fail("refused", f"missing {sorted(set(want) - set(got))}, unexpected {sorted(set(got) - set(want))}\n{err}")
        else:
            print(f"ok refused: {len(want)} lines")

    for name, text, line in (
        ("wrong", "namespace wrong\n\nfn f(a: i64) -> bool {\n    a + 1\n}\n", "wrong.blood:4"),
        ("mains", "namespace mains.a\npub fn main() {}\nnamespace mains.b\npub fn main() {}\n", "more than one `main`"),
        ("status", "namespace status\npub fn main() -> i32 { 3 }\n", "`main` returns nothing or a u8"),
        ("locals", "namespace locals\npub fn f(a: i64) -> i64 {\n" + "".join(f"    let v{i} = a + {i}\n" for i in range(230)) + "    " + " + ".join(f"v{i}" for i in range(230)) + "\n}\n", "locals.blood:2"),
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
