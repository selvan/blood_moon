fn compute(): f64 {
    const r = math.sqrt(16.0) + math.abs(-2.5);
    const s = string.upper(string.sub("hello world", 1, 5));
    const n = utf8.len(s) + string.len(s);
    return r + (n as f64);
}
fn now(): i64 needs { os } {
    return os.time();
}
fn main(): void needs { io, os } {
    io.println(compute(), now());
}
