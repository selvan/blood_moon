fn main(): int {
    const h1 = spawn((n: int): int => {
        yield(1);
        return n * 2;
    }, 21);
    const h2 = spawn((a: int, b: int): int => a + b, 10, 5);
    return h1.await() + h2.await();
}
fn printResult(): void needs { std.sys.Stdio } {
    print(main());
}
printResult();
