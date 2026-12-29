type DivErr = | { kind: "Zero" };
fn div(a: i64, b: i64): i64 fails { DivErr } {
    fail "wrong";
    return a;
}
