fn fib(n: int): int { if (n < 2) { return n; } return fib(n - 1) + fib(n - 2); }
struct Point { x: int; y: int }
impl Point { fn sum(self, k: int): int { return self.x + self.y * k; } }
fn main(): void needs { io } {
  const p: Point = { x: 1, y: 2 }; let mut t: int = 0;
  for (let mut i: int = 0; i < 5000000; i++) { t += p.sum(i); }
  io.println(fib(32), t);
}
main();
