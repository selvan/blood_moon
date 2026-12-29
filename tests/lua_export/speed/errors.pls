fn check(n: int): int fails { E } { if (n % 10 == 0) { fail "ten"; } return n; }
fn twice(n: int): int fails { E } { const v = check(n)?; return v * 2; }
fn main(): void needs { io } {
  let mut sum: int = 0; let mut bad: int = 0;
  for (let mut i: int = 1; i <= 5000000; i++) {
    const v = try twice(i) catch (e) { bad += 1; continue; };
    sum += v;
  }
  io.println(sum, bad);
}
main();
