import s = "shapes"
fn twice(v: int): int { return s.makeVault(v).total() * 2 }
enum Mode { On(level: int), Off }
let mut calls: int = 0
fn tick(): int { calls += 1; return calls }
