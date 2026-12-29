struct Counter { value: int }
impl Counter {
    fn inc(mut self, by: int): int { self.value += by; return self.value }
}
fn main(): int {
    let mut c: Counter = { value: 1 }
    const f = Counter.inc
    return f.call(mut c, "wrong")
}
