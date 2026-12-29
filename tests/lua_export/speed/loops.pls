fn work(n: int): int {
  let mut sum: int = 0;
  for (let mut i: int = 1; i <= n; i++) {
    if (i % 3 == 0) { continue; }
    let mut j: int = 0;
    while (j < 5) { sum = (sum + i * j) % 1000003; j += 1; }
  }
  return sum;
}
fn main(): void needs { io } { io.println(work(4000000)); }
main();
