struct V { x: int; y: int }
impl V { fn sum(self): int { return self.x + self.y; } fn me(self): V { return self; } }
struct W { V; z: int }
fn add(a: V, b: V): V { return { x: a.x + b.x, y: a.y + b.y }; }
fn alias(): V { const a: V = { x: 1, y: 2 }; const b = a; return b; }
fn pick(c: bool): V { const a: V = { x: 3, y: 4 }; const b: V = { x: 5, y: 6 }; const l = [a, b]; if (c) { return l[0]; } return l[1]; }
fn coal(): V { const a: V = { x: 7, y: 8 }; const n: any = null; return n ?? a; }
fn via(): V { const a: V = { x: 9, y: 10 }; return a.me(); }
fn also(): V { const a: V = { x: 11, y: 12 }; return a.also((v) => { return; }); }
fn arm(n: int): V { const a: V = { x: 13, y: 14 }; const b: V = { x: 0, y: 0 }; return match n { 1 => a, _ => b }; }
fn part(): Array<int> { const o = { list: [1, 2, 3], n: 1 }; return o.list; }
fn early(n: int): int fails { E } { const t = [n, n]; if (n > 2) { fail "big"; } const u = { v: early(n + 1)? }; return t[0] + u.v; }
fn loop(): int {
  let mut sum: int = 0;
  for (let mut i: int = 1; i <= 50000; i++) {
    const a: V = { x: i, y: 1 }; const l = [i, a.x, 3];
    if (i % 3 == 0) { continue; }
    switch (i % 5) { case 1: const s = [i]; sum += s[0]; break; case 2: const q = { k: 1 }; sum += q.k; continue; }
    sum += add(a, a).x + l[1] + a.sum();
  }
  return sum;
}
fn spread(): int { const a: V = { x: 1, y: 2 }; const b: V = { ...a, x: 5 }; const w: W = { V: a, z: 3 }; return b.x + b.y + w.x + w.y + w.z + w.sum(); }
fn again(): int { if (1 > 0) { const p = { x: 1 }; if (p.x > 5) { return 0; } } const p = add({ x: 2, y: 0 }, { x: 3, y: 0 }); return p.x; }
fn show(v: V): string { const junk = [1, 2, 3]; return tostring(v.x) + "," + tostring(v.y) + tostring(junk.len); }
const top = { x: 1 };
fn readTop(): int { return top.x; }
fn main(): void needs { io } {
io.println(show(alias()), show(pick(true)), show(pick(false)), show(coal()), show(via()), show(also()), show(arm(1)));
io.println(part()[2], loop(), spread(), again(), try early(1) catch (e) { io.println(e); });
io.println(readTop());
}
main();
