struct C { v: i64; } fn swap(mut a: C, mut b: C): void {} fn f(): void { let mut x: C = { v: 1 }; swap(mut x, mut x); }
