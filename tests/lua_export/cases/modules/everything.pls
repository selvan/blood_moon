import s = "shapes"
import bar = "barrel"
import ba = "barrel_all"
struct C { v: int }
impl C {
  fn get(self): int { return self.v; }
  fn add(self, n: int = 1, m: int = 100): int { return self.v + n * m; }
  fn tryAdd(self, n: int): int fails { Neg } { if (n < 0) { fail "neg"; } return self.v + n; }
  fn bump(mut self): void { self.v += 1; }
}
struct D { C; name: string }
enum St { Idle, Running(pct: int, label: string), Done(code: int) }
effect Ask { ask(n: int): int; }
const K: int = 5;
let mut counter: int = 0;
fn p(needs_me: any): void needs { io } { io.println(needs_me); }
fn mk(): C { return { v: 5 }; }
fn even(n: int): bool { if (n == 0) { return true; } return odd(n - 1); }
fn odd(n: int): bool { if (n == 0) { return false; } return even(n - 1); }
fn readK(): int { counter += 1; return K; }
fn g(x: int): int fails { E } { if (x < 0) { fail "bad"; } return x + 1; }
fn sub(a: int, b: int = 4): int fails { E } { if (a > 100) { fail "big"; } return a - b; }
fn aS(): string { return "a"; }
fn dual(end: int, local: int): int { const not_ok = end * 2; return not_ok + local; }
fn st(s: St): string {
  return match s {
    St.Idle => "idle",
    St.Running(pct, label) if pct > 50 => label + " high " + tostring(pct),
    St.Running(pct, _) => "low " + tostring(pct),
    St.Done(code) => "done " + tostring(code),
  };
}
fn logic(): void needs { io } {
  let mut a: bool = true; a &&= false; let mut b: bool = false; b ||= true;
  let mut n: any = null; n ??= 42;
  io.println("logic", a, b, n);
}
fn coal(a: any): void needs { io } { io.println("coal", a ?? 7); }
fn loops(): void needs { io } {
  const e: Array<int> = [];
  let mut c: int = 0; for (const x of e) { c += 1; } io.println("empty", c);
  for (let mut i: int = 1; i <= 5; i++) { io.println("i", i); i += 1; }
  let mut lim: int = 5; c = 0;
  for (let mut i: int = 1; i <= lim; i++) { c += 1; if (i == 3) { lim = 3; } }
  io.println("limit", c);
  let mut i: int = 0; do { const q = i; i += 1; if (i == 2) { continue; } io.println("do", i, q); } while (i < 4);
  for (let mut i: int = 0; i < 6; i++) { if (i % 2 == 0) { continue; } if (i == 5) { break; } io.println("odd", i); }
  let mut fs: any = [];
  for (let mut i: int = 1; i <= 3; i++) { fs[i] = () => i; }
  io.println("cap", fs[1](), fs[2](), fs[3]());
  for (let mut i: int = 1; i <= c; i += 2) { fs[i] = () => i; }
  io.println("cap2", fs[1](), fs[3]());
  while (true) { if (c > 0) { c -= 1; continue; } break; }
  io.println("c", c, [1, 2, 3].len);
}
fn sw(x: int): void needs { io } {
  switch (x) { default: io.println("d"); case 1: io.println("one"); case 2: if (x == 2) { break; } io.println("never"); }
}
fn swl(): void needs { io } { for (let mut i: int = 1; i <= 3; i++) { switch (i) { case 1: break; case 2: continue; } io.println("swl", i); } }
fn tries(): void needs { io } {
  const v1 = try sub(b: 1, a: 10) catch (e) { return; };
  const v2 = try sub(10) catch (e) { return; };
  const c = mk();
  const v3 = try c.tryAdd(-1) catch (e) { io.println("caught", e); };
  const v4 = try g(g(1)) catch (e) { return; };
  const v5 = try g(g(-1)) catch (e) { io.println("inner", e); };
  let mut fns: any = [];
  const v6 = try g(-1) catch (e) { fns[0] = () => e; };
  io.println("tries", v1, v2, v3, v4, v5, v6, fns[0]());
}
fn propagate(): int fails { E } { let mut t: int = 1; t += g(1)?; return t + g(g(5)?)?; }
fn innerH(): void { handle { return; } with { Ask.ask(n) => { return; } } }
fn effects(): void needs { io } {
  const k: int = 3; let mut seen: int = 0;
  handle {
    innerH();
    perform Ask.ask(1);
    const r = try s.risky(-1) catch (e) { io.println("risky", e); };
  } with {
    Ask.ask(n) => { seen += n + k; }
    Log.say(m) => { io.println("log", m); }
  }
  io.println("seen", seen);
}
fn strs(): void needs { io } {
  const x = "x"; const f = () => x + x;
  io.println(f(), aS() + "q\"\\\n\t\0" + "1", `t ${x}`);
  io.println(1e100, 0.1, 3.0, 1e15, 1e16, -0.0, 2 ** 63, -(-3), (0 - 2) ** 2, -7 % 3, 7 / 2, 1 << 3, 5 & 3, 5 | 3, ~0, 1 - (2 - 3), (1 + 2) * 3);
}
fn objs(): void needs { io } {
  const d: D = { C: { v: 7 }, name: "dd" };
  io.println("emb", d.v, d.get(), d.name);
  const c = mk(); io.println("meth", c.get(), c.add(), c.add(m: 2), C.get(c));
  let mut c2 = mk(); c2.bump(); io.println(c2.v);
  const c3: C = { ...c2, v: 9 }; io.println(c3.v, K.let((v) => v * 2));
  const arr = [1, 2, ...[3, 4].filter((x) => x > 9), 5];
  io.println(arr.len, arr[2], arr.map((x) => { return x * 2; })[2], arr.reduce(0, (acc, x) => acc + x), arr.find((x) => x > 1), arr.some((x) => x > 4), arr.every((x) => x > 1));
  const m = Map.new<string, int>(); m.set("k", 42); io.println(m.get("k"), m.has("k"), m.has("z")); m.delete("k"); io.println(m.has("k"));
  const o: any = null; io.println(o?.x ?? "none", (c?.v) ?? 1);
  io.println(st(St.Idle), st(St.Running(60, "r")), st(St.Running(5, "r")), st(St.Done(2)));
  io.println(string.gsub("aaa", "a", "b"), string.gsub("aaa", "a", "b"));
  const mm = reflect.method(C, "add"); io.println(mm.call(c, 2, 3), dual(1, 2));
}
fn tasks(): void needs { io } {
  const h = spawn((n: int): int => { yield(n); yield(n + 1); return n + 2; }, 10);
  io.println(h.await());
}
fn mods(): void needs { io } {
  const v = s.makeVault(5); io.println(s.compute(20), v.open_v, v.total(), bar.compute(1), bar.square(3), bar.BASE, ba.BASE);
  io.println(s.BASE);
}
logic(); coal(false); coal(null); loops(); sw(1); sw(2); sw(3); swl(); tries();
const pr = try propagate() catch (e) { }; io.println("prop", pr);
effects(); strs(); objs(); tasks(); mods();
io.println(even(10), odd(7), readK(), counter);
