struct Counter { value: int }
impl Counter {
    fn add(mut self, a: int, b: int = 10): int { self.value += a + b; return self.value }
}
fn main(): int {
    let mut c: Counter = { value: 1 }
    const f = Counter.add
    return f.call(mut c, a: 4)
}
fn printResult(): void needs { std.sys.Stdio } {
    print(main());
}
printResult();
