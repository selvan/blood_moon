fn steps(n: int): int { let mut t: int = 0; for (let mut i: int = 0; i < n; i++) { yield(i); t += i; } return t; }
fn main(): void needs { io } {
  const h = spawn((n: int): int => { yield(n); yield(n + 1); return n + 2; }, 10);
  const k = spawn(steps, 5); const done = spawn(() => 7);
  io.println(h.await(), k.await(), done.await(), h.await());
}
main();
