type DivErr = | { kind: "Zero" } | { kind: "Neg"; v: i64 };
fn div(a: i64, b: i64): i64 fails { DivErr } {
    if (b === 0) { fail { kind: "Zero" }; }
    if (b < 0) { fail { kind: "Neg", v: b }; }
    return a / b;
}
fn main(): i64 {
    return try div(10, 2) catch (e) {
        switch (e.kind) {
            case "Zero": return -1;
            case "Neg": return e.v;
        }
        return 0;
    };
}
