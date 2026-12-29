struct Vec2 { x: i64; y: i64; }
fn dot(a: Vec2, b: Vec2): i64 {
    return a.x * b.x + a.y * b.y;
}
fn safeDiv(a: i64, b: i64): i64 fails { DivZero } {
    if (b === 0) { fail "DivZero"; }
    return a / b;
}
fn run(): i64 needs { std.sys.Stdio } {
    const v1: Vec2 = { x: 3, y: 4 };
    const v2: Vec2 = { x: 5, y: 6 };
    const d = dot(v1, v2);
    const _q = try safeDiv(10, 0) catch (e) { print(e); };
    print(d);
    return d;
}
fn printResult(): void needs { std.sys.Stdio } {
    print(run());
}
printResult();
