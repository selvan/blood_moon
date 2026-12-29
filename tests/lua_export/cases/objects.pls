struct C { v: int }
impl C {
  fn get(self): int { return self.v; }
  fn add(self, n: int = 1, m: int = 100): int { return self.v + n * m; }
  fn bump(mut self): void { self.v += 1; }
  fn me(self): C { return self; }
  fn of(n: int): C { return { v: n }; }
}
struct D { C; name: string }
struct P { x: int; y: int }
enum St { Idle, Running(pct: int, label: string), Done(code: int) }
fn mk(): C { return { v: 5 }; }
fn st(s: St): string {
  return match s {
    St.Idle => "idle",
    St.Running(pct, label) if pct > 50 => label + " high " + tostring(pct),
    St.Running(pct, _) => "low " + tostring(pct),
    St.Done(code) => "done " + tostring(code),
  };
}
fn methods(): void needs { io } {
  const c = mk(); io.println(c.get(), c.add(), c.add(2), c.add(m: 2), C.get(c), mk().get(), c.me().get(), C.of(8).get());
  let mut c2 = mk(); c2.bump(); io.println(c2.v, c2.me().v);
  const d: D = { C: { v: 7 }, name: "dd" };
  io.println(d.v, d.get(), d.add(), d.name, d.C.v);
  const f = C.get; const g = C.add; const h = reflect.method(C, "add");
  io.println(f(c), g.call(c), g.call(c, m: 1), h.call(c, 2, 3));
}
fn copies(): void needs { io } {
  const p: P = { x: 1, y: 2 }; const q: P = { ...p, x: 10 }; const r: P = { x: 5, ...p };
  io.println(p.x, q.x, q.y, r.x, r.y);
  const { x, y: other } = q; const [a, b] = [5, 7, 9]; io.println(x, other, a, b);
}
fn arrays(): void needs { io } {
  const arr = [1, 2, ...[3, 4].filter((x) => x > 9), 5]; const big = (n: int): bool => n > 1;
  io.println(arr.len, arr[2], arr.map((x) => { return x * 2; })[2], arr.reduce(0, (acc, x) => acc + x), arr.find((x) => x > 1), arr.some(big), arr.every(big), arr.filter(big).len);
  const m = Map.new<string, int>(); m.set("k", 42); io.println(m.get("k"), m.has("k"), m.has("z")); m.delete("k"); io.println(m.has("k"), m.get("k"));
  const s = Set.new<int>(); s.add(3); io.println(s.has(3), s.has(4), Symbol() == Symbol());
  io.println(5.let((v) => v * 2), "q".also((v) => { io.println("also", v); }));
}
methods(); copies(); arrays();
io.println(st(St.Idle), st(St.Running(60, "r")), st(St.Running(5, "r")), st(St.Done(2)));
