type MathErr = | { kind: "Zero" } | { kind: "Overflow"; code: i64 };
fn handleErr(e: MathErr): i64 {
    switch (e.kind) {
        case "Zero": return 0;
        case "Overflow": return e.code;
    }
    return -1;
}
