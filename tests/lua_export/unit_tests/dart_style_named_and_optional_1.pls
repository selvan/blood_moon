fn calc(a: int, b: int = 10, c: int = 100): int {
    return a * 1000 + b * 10 + c;
}
fn main(): int {
    const r1 = calc(1);                  // 1000 + 100 + 100 = 1200
    const r2 = calc(2, c: 5);            // 2000 + 100 + 5   = 2105
    const r3 = calc(c: 3, a: 4, b: 2);   // 4000 + 20 + 3    = 4023
    return r1 + r2 + r3;
}
fn printResult(): void needs { std.sys.Stdio } {
    print(main());
}
printResult();
