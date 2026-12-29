struct end_ { nil_: int }
struct local { and: int; then: int; ok: int }
const print_: int = 3;
fn dual(end: int, local: int): int { const nil_ = end * 2; let mut repeat: int = nil_; repeat += local; return repeat; }
fn shadow(string: int, print: int): int { return string + print; }
fn f(x: int): int { const x2 = x; if (x > 0) { const x = x2 + 1; if (x > 0) { const x = x2 + 2; if (x > 0) { return x; } } } return 0; }
fn until(function: any, goto: any, elseif: any): any { return function ?? goto ?? elseif; }
fn m(): void needs { io } {
  const l: local = { and: 1, then: 2, ok: 3 };
  const ok = 4; const value = 5; const list = 6; const last_index = 7; const global = 8; const M = 9; const _G2 = 1;
  io.println(dual(1, 2), shadow(1, 2), f(1), until(null, null, 3), l.and + l.then + l.ok, ok + value + list + last_index + global + M);
  for (const x of [1]) { io.println(x, ok, value, list, last_index); }
  const e = { end: 1 }; io.println(e.end, print_);
}
m();
