struct V { x: float; y: float }
fn add(a: V, b: V): V { return { x: a.x + b.x, y: a.y + b.y }; }
fn main(): void needs { io } {
  let mut at: V = { x: 0.0, y: 0.0 }; const step: V = { x: 1.0, y: 0.5 };
  for (let mut i: int = 0; i < 3000000; i++) { at = add(at, step); }
  let mut sum: int = 0;
  for (let mut r: int = 0; r < 30; r++) {
    let mut list: Array<int> = [];
    for (let mut i: int = 0; i < 50000; i++) { list[i] = i * r; }
    for (const v of list) { sum += v; }
    sum += list.map((v) => v * 2).filter((v) => v % 3 == 0).reduce(0, (a, v) => a + v);
  }
  io.println(at.x, at.y, sum);
}
main();
