fn main(): void needs { io } {
  let mut total: int = 0; let mut n: int = 0; let mut parts: any = [];
  for (let mut i: int = 1; i <= 800000; i++) {
    const s = `item ${i}: ${i % 7}`;
    total += string.len(s) + string.len(string.upper("ab" + "cd"));
    if (i % 100 == 0) { n += 1; parts[n] = s; }
  }
  io.println(total, string.len(table.concat(parts, ",")));
}
main();
