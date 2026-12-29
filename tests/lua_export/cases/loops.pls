fn empty(): void needs { io } {
  const e: Array<int> = []; const one = [7]; const two = [7, 8];
  let mut c: int = 0;
  for (const x of e) { c += 1; }
  for (const x of one) { c += 10; }
  for (const x of two) { c += 100; }
  io.println(c, e.len, one.len, two.len);
  const s = [...e, ...one, ...e, 9, ...two];
  io.println(s.len, s[0], s[1], s[2], s[3], s[4]);
  io.println(e.map((x) => x).len, one.filter((x) => x > 9).len, e.reduce(5, (a, x) => a + x), e.every((x) => false), e.some((x) => true), e.find((x) => true));
}
fn counting(): void needs { io } {
  for (let mut i: int = 1; i <= 5; i++) { io.println("i", i); i += 1; }
  let mut lim: int = 5; let mut c: int = 0;
  for (let mut i: int = 1; i <= lim; i++) { c += 1; if (i == 3) { lim = 3; } }
  io.println("limit", c);
  c = 0;
  for (let mut i: int = 5; i <= 1; i++) { c += 1; }
  for (let mut i: int = 0; i < 4; i++) { c += i; }
  for (let mut i: int = 10; i > 0; i -= 3) { c += i; }
  for (let mut i: int = 0; i < c; i += 7) { if (i > 14) { break; } }
  io.println("c", c);
}
fn jumps(): void needs { io } {
  let mut i: int = 0;
  do { const q = i; i += 1; if (i == 2) { continue; } io.println("do", i, q); } while (i < 4);
  for (let mut a: int = 0; a < 3; a++) {
    for (let mut b: int = 0; b < 3; b++) { if (b == 1) { continue; } if (a == 1) { break; } io.println("ab", a, b); }
  }
  let mut n: int = 5;
  while (true) { n -= 1; if (n == 3) { continue; } if (n < 2) { break; } io.println("n", n); }
  for (const x of [1, 2, 3, 4]) { if (x == 2) { continue; } if (x == 4) { break; } io.println("x", x); }
}
fn closures(): void needs { io } {
  let mut fs: any = [];
  for (let mut i: int = 1; i <= 3; i++) { fs[i] = () => i; }
  io.println(fs[1](), fs[2](), fs[3]());
  for (let mut i: int = 1; i <= 9; i += 4) { fs[i] = () => i; }
  io.println(fs[1](), fs[5](), fs[9]());
  for (const x of [4, 5]) { const y = x * 2; fs[x] = () => x + y; }
  io.println(fs[4](), fs[5]());
  let mut k: int = 0;
  while (k < 2) { let mut z = k; k += 1; fs[k] = () => { z += 10; return z; }; }
  io.println(fs[1](), fs[1](), fs[2]());
  const gs = [1, 2].map((v) => () => v * 3);
  io.println(gs[0](), gs[1]());
}
fn switches(x: int): string {
  switch (x) { default: return "other"; case 1: return "one"; case 2: return "two"; }
}
fn leave(): void needs { io } {
  for (let mut i: int = 1; i <= 4; i++) {
    switch (i) { case 1: break; case 2: continue; case 3: if (i == 3) { break; } io.println("never"); default: io.println("d", i); }
    io.println("after", i);
  }
}
empty(); counting(); jumps(); closures(); io.println(switches(1), switches(2), switches(3)); leave();
