struct Vec2 { x: float; y: float; }
fn add(a: int, b: i64): int { return a + b; }
fn main(): float {
    const n: int = add(20, 22);
    const v: Vec2 = { x: n, y: 1.5 };
    return v.x + v.y;
}
