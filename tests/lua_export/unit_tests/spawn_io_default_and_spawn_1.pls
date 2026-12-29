fn main(): int needs { task.Compute } {
    const h_io = spawn<io>((x: int): int => x + 1, 10);
    const h_def = spawn((x: int): int => x + 2, 20);
    const h_cpu = spawn<compute>((x: int): int => x * 2, 30);
    return h_io.await() + h_def.await() + h_cpu.await();
}
fn printResult(): void needs { std.sys.Stdio, task.Compute } {
    print(main());
}
printResult();
