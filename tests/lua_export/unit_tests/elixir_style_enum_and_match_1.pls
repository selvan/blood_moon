enum Status {
    Idle,
    Running(pct: int),
    Failed(msg: string),
}
fn describe(s: Status): string {
    return match s {
        Status.Idle => "idle",
        Status.Running(pct) if pct >= 50 => "almost done",
        Status.Running(_) => "working",
        Status.Failed(msg) => msg,
    };
}
fn main(): string {
    const a = describe(Status.Idle);
    const b = describe(Status.Running(75));
    const c = describe(Status.Running(20));
    const d = describe(Status.Failed("boom"));
    return a;
}
fn printResult(): void needs { std.sys.Stdio } {
    print(describe(Status.Running(75)));
}
printResult();
