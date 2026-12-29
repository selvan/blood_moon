struct Buf { n: i64; } fn take(move b: Buf): i64 { return b.n; } fn f(): i64 { const b: Buf = { n: 1 }; const a = take(move b); return b.n; }
