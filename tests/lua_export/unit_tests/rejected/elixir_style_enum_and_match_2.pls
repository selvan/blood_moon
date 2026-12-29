enum Status { Idle, Failed(msg: string) }
fn f(s: Status): string {
    return match s { Status.Idle => "idle" };
}
