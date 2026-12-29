struct Counter { value: int }
impl Counter {
    fn inc(mut self, by: int): int { self.value += by; return self.value }
}
fn main(): void {
    const c: Counter = { value: 1 }
    const f = Counter.inc
    f.call(mut c, 5)
}
