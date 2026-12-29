struct Vec2 { x: i64; y: i64; }
effect Log { msg(s: string): void; }
fn dot(a: Vec2, b: Vec2): i64 { return a.x * b.x + a.y * b.y; }
fn main(): i64 needs { Log } {
    perform Log.msg("hi");
    const arr = [1, 2, 3];
    return dot({ x: arr[0], y: arr[1] }, { x: 4, y: 5 });
}
