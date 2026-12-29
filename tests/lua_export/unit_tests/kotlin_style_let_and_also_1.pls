fn run(): int needs { std.sys.Stdio } {
    const x: int = 10;
    const doubled = x.let((v) => v * 2);
    const same = doubled.also((v) => {
        std.sys.Stdio.println(v);
    });
    return same + 1;
}
fn printResult(): void needs { std.sys.Stdio } {
    print(run());
}
printResult();
