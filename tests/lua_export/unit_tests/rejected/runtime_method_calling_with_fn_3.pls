struct Counter { value: int }
impl Counter {
    fn inc(mut self, by: int): int { self.value += by; return self.value }
}
fn main(): void {
    const f = reflect.method(Counter, "nope")
}
