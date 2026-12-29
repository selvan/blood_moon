struct Box { v: any; n: int }
fn count(mut b: Box): Box { b.n += 1; return b; }
fn yes(mut b: Box): bool { b.n += 1; return true; }
fn coal(a: any): any { return a ?? 7; }
fn assigns(): void needs { io } {
  let mut a: bool = true; a &&= false;
  let mut b: bool = false; b ||= true;
  let mut c: bool = true; c ||= false;
  let mut d: bool = false; d &&= true;
  let mut n: any = null; n ??= 42; n ??= 43;
  let mut f: any = false; f ??= 1;
  io.println(a, b, c, d, n, f);
}
fn short(): void needs { io } {
  let mut b: Box = { v: null, n: 0 };
  const x = false && yes(mut b); const y = true || yes(mut b); const z: any = 1 ?? yes(mut b);
  io.println(x, y, z, b.n);
  const w = true && yes(mut b); const v = false || yes(mut b);
  io.println(w, v, b.n);
  yes(mut b) && yes(mut b); false && yes(mut b);
  io.println(b.n);
}
fn places(): void needs { io } {
  let mut b: Box = { v: 1, n: 0 };
  count(mut b).v += 1; count(mut b).v ??= 9; count(mut b).v = 5;
  io.println(b.v, b.n);
  const o: any = null;
  io.println(o?.x ?? "none", b?.v ?? "none", (o?.x) == null);
}
assigns(); io.println(coal(false), coal(null), coal(0)); short(); places();
