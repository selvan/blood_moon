struct Counter { value: i64; }
impl Counter {
    fn inc(mut self, by: i64): void { self.value += by; }
}
fn main(): void {
    const c: Counter = { value: 10 };
    c.inc(5);
}
