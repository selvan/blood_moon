struct Counter { value: int }
impl Counter {
    fn inc(mut self, by: int): int {
        self.value += by
        return self.value
    }
    fn dec(mut self, by: int): int {
        self.value -= by
        return self.value
    }
}
fn dispatch(mut c: Counter, methodName: string, amt: int): int {
    const f = reflect.method(Counter, methodName)!
    return f.call(mut c, amt) as int
}
fn main(): int {
    let mut c: Counter = { value: 10 }
    const addFn = Counter.inc
    addFn.call(mut c, 5)
    const name = "dec"
    return dispatch(mut c, name, 3)
}
fn printResult(): void needs { std.sys.Stdio } {
    print(main());
}
printResult();
