enum Err { Low(by: int), Named(name: string, code: int) }
fn g(x: int): int fails { E } { if (x < 0) { fail "bad " + tostring(x); } return x + 1; }
fn sub(a: int, b: int = 4): int fails { E } { if (a > 100) { fail "big"; } return a - b; }
fn check(x: int): int fails { Err } { if (x < 10) { fail Err.Low(10 - x); } if (x > 99) { fail Err.Named("max", x); } return x; }
fn nothing(ok: bool): void fails { E } { if (!ok) { fail "no"; } }
struct Acc { v: int }
impl Acc { fn take(mut self, n: int): int fails { E } { if (n > self.v) { fail "poor"; } self.v -= n; return self.v; } }
fn args(): void needs { io } {
  io.println(try sub(b: 1, a: 10) catch (e) { return; }, try sub(10) catch (e) { return; }, try sub(a: 10) catch (e) { return; });
}
fn values(): void needs { io } {
  let mut a: Acc = { v: 5 };
  const p = try a.take(2) catch (e) { io.println("no"); };
  const q = try a.take(9) catch (e) { io.println("caught", e); };
  io.println(p, q, a.v);
  const r = try g(g(1)) catch (e) { return; };
  const s = try g(g(-1)) catch (e) { io.println("inner", e); };
  const t = try g(g(g(-5) + 1) + 1) catch (e) { io.println("deep", e); };
  io.println(r, s, t);
  let mut keep: any = [];
  for (const n of [-1, -2]) { const u = try g(n) catch (e) { keep[-n] = () => e; }; }
  io.println(keep[1](), keep[2]());
}
fn kinds(x: int): string {
  const v = try check(x) catch (e) {
    return match e { Err.Low(by) if by > 5 => "far below", Err.Low(by) => "below by " + tostring(by), Err.Named(n, c) => n + " " + tostring(c), };
  };
  return "ok " + tostring(v);
}
fn pass(x: int): int fails { E } {
  let mut t: int = 1;
  t += g(x)?;
  for (const n of [1, 2]) { const tmp = { a: n, b: t }; t = g(tmp.a + tmp.b)? + g(0)?; }
  nothing(x < 5)?;
  return t + g(g(5)?)?;
}
fn nested(): void needs { io } {
  const v = try g(-1) catch (e) { const w = try g(-2) catch (f) { io.println(e, f); }; io.println(w); };
  try nothing(false) catch (e) { io.println("void", e); };
  try nothing(true) catch (e) { io.println("wrong"); };
}
args(); values(); io.println(kinds(1), kinds(8), kinds(50), kinds(100));
for (const n of [1, 9, -3]) { const v = try pass(n) catch (e) { io.println("pass", e); }; io.println(v); }
nested();
