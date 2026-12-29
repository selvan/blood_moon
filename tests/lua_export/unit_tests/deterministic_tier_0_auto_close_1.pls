fn run(): i64 {
    let mut sum: i64 = 0;
    for (let mut i: i64 = 1; i <= 2000; i++) {
        const t = { x: i, y: i + 1 };
        sum += t.x + t.y;
    }
    return sum;
}
fn printResult(): void needs { std.sys.Stdio } {
    print(run());
}
printResult();
