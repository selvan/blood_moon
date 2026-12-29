import "mathx"
fn printResult(): void needs { std.sys.Stdio } {
    print(mathx.add(20, 22));
}
printResult();
