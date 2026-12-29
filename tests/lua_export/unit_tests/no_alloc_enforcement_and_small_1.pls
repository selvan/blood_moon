struct Vec2 { x: int; y: int }
fn addVec(a: Vec2, b: Vec2): Vec2 no_alloc {
    return { x: a.x + b.x, y: a.y + b.y }
}
fn tick(n: int): int no_alloc {
    let mut sum: int = 0
    for (let mut i: int = 1; i <= n; i++) {
        const v1: Vec2 = { x: i, y: i + 1 }
        const v2: Vec2 = { x: 2, y: 3 }
        const s = addVec(v1, v2)
        sum += s.x + s.y
    }
    return sum
}
fn printResult(): void needs { std.sys.Stdio } {
    print(tick(500));
}
printResult();
