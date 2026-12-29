let mut total: int = 0;
const STEP: int = 2;
const TABLE = { a: 1, b: 2 };
fn grow(): int { total += STEP; return total; }
fn even(n: int): bool { if (n == 0) { return true; } return odd(n - 1); }
fn odd(n: int): bool { if (n == 0) { return false; } return even(n - 1); }
fn counter(): any { let mut c: int = 0; return { up: () => { c += 1; return c; }, down: () => { c -= 1; return c; } }; }
fn later(): any { const hidden = { v: 42 }; const f = () => hidden.v; return f; }
fn reads(): int { return TABLE.a + TABLE.b + later_const; }
const later_const: int = 100;
fn top(): void needs { io } { io.println(STEP); }
io.println(grow(), grow(), total, even(10), odd(10), reads());
const a = counter(); const b = counter();
io.println(a.up(), a.up(), b.up(), a.down(), later()());
total = 50; io.println(grow(), total);
if (total > 1) { const total = 1; io.println(total, grow()); }
