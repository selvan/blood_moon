struct Box<T> { value: T; }
impl<T> Box<T> {
    fn get(self): T { return self.value; }
}
enum Opt<T> {
    Some(value: T),
    None,
}
fn id<T>(x: T): T { return x; }
fn main(): int {
    const n: int = id<int>(42);
    const b: Box<int> = { value: n };
    return b.get();
}
fn printResult(): void needs { std.sys.Stdio } {
    print(main());
}
printResult();
