struct Counter { value: int }
struct Other { x: int }
impl Counter {
    fn inc(mut self, by: int): int { self.value += by; return self.value }
}
fn main(): void {
    let mut o: Other = { x: 1 }
    const f = Counter.inc
    f.call(mut o, 5)
}
