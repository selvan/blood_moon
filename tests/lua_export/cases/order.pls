let mut n: int = 1;
let mut trail: string = "";
struct T { v: int }
fn bump(): int { n += 10; return n; }
fn mark(s: string, v: int): int { trail = trail + s; return v; }
fn three(a: int, b: int, c: int): string { return tostring(a) + " " + tostring(b) + " " + tostring(c); }
fn risky(v: int): int fails { E } { n += 1; if (v < 0) { fail "neg"; } return v; }
fn inner(): void needs { io } {
  let mut m: int = 1;
  const up = (): int => { m += 10; return m; };
  io.println(m + up(), up() + m, m - up(), m < up(), m == up());
  m += up(); io.println(m);
  io.println(three(m, up(), m));
  let mut list: any = [0, 0, 0]; let mut i: int = 0; const step = (): int => { i += 1; return i; };
  list[i] = step(); list[i] += step(); io.println(list[0], list[1], list[2], i);
  let mut t: T = { v: 1 }; const twice = (): int => { t.v *= 2; return t.v; };
  t.v += twice(); io.println(t.v);
}
fn outer(): void needs { io } {
io.println(n + bump(), bump() + n, three(n, bump(), n));
let mut l: any = [1, 2, 3];
l[mark("k", 1)] = mark("v", 5); l[mark("K", 1)] += mark("V", 5);
io.println(trail, l[1], [mark("a", 1), mark("b", 2)][mark("c", 1)], trail);
io.println(n + (try risky(5) catch (e) { return; }), n);
const o = { a: mark("1", 1), b: mark("2", 2), c: n + bump() };
io.println(trail, o.c);
}
outer(); inner();
