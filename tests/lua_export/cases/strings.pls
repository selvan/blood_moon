fn a(): string { return "a"; }
fn glue(l: string, r: string): string { return l + r; }
fn add(l: int, r: int): int { return l + r; }
fn main(): void needs { io } {
  const x = "x"; const f = (): string => x + x; let mut s: string = "s"; s = s + a(); s = s + (x + a());
  io.println(f(), a() + a(), glue(a(), "b") + x, s, a() + "q\"\\\n\t'" + "é€", `t ${x} ${add(1, 2)}`);
  io.println(string.len("\0a\0"), string.gsub("aaa", "a", "b"), string.upper("ab") + "c", string.rep("ab", 3));
  io.println(1e100, 0.1, 3.0, 1e15, 1e16, -0.0, 2 ** 63, 1.5 + 1, 10 / 2, 7 % 3, -7 % 3, 5.5 % 2);
  io.println(-(-3), (0 - 2) ** 2, 1 << 3, 5 & 3, 5 | 3, 5 ^ 3, ~0, 1 - (2 - 3), (1 + 2) * 3, 2 ** 3 ** 2, 7 - 2 - 1, 16 >> 2);
  io.println(9007199254740993, 4611686018427387904 + 4611686018427387904, 9223372036854775807, 0 - 9223372036854775807 - 1);
  io.println(1 < 2, 1 >= 2, "a" < "b", !(1 == 1), 1 != 2, !true || true, 1 == 1.0);
}
main();
