fn greet(name: string, title?: string): string {
    return title ?? name;
}
fn printResult(): void needs { std.sys.Stdio } {
    print(greet("ada"));
}
printResult();
