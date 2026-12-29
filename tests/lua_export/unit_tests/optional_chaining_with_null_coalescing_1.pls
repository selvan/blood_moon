struct User { name: string; }
fn getName(u: User): string {
    return u?.name ?? "anon";
}
fn getMissing(): string {
    const b = null;
    return b?.name ?? "anon";
}
fn testSome(): string {
    const a: User = { name: "ada" };
    return getName(a);
}
fn printResult(): void needs { std.sys.Stdio } {
    print(getMissing());
}
printResult();
