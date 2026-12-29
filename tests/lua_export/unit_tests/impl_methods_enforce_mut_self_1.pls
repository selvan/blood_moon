struct Counter { value: i64; }
impl Counter {
    fn make(start: i64): Counter { return { value: start }; }
    fn get(self): i64 { return self.value; }
    fn inc(mut self, by: i64): void { self.value += by; }
}
fn main(): i64 {
    let mut c: Counter = Counter.make(10);
    c.inc(5);
    return c.get();
}
