// End-to-end PulseScript (.pls) conformance test

struct Counter {
    val: i64;
}

struct OwnedBuf {
    size: i64;
}

function inc(mut c: Counter): void {
    c.val += 1;
}

function consumeBuf(move b: OwnedBuf): i64 {
    return b.size;
}

function fallible(x: i64): i64 fails { BadInput } {
    if (x < 0) {
        throw "BadInput";
    }
    return x * 2;
}

function callerProp(x: i64): i64 fails { BadInput } {
    const v = fallible(x)?;
    return v + 1;
}

function testAll(): i64 needs { std.sys.Stdio } {
    // 1. mut semantics
    let mut c: Counter = { val: 10 };
    inc(mut c);
    inc(mut c);
    if (c.val !== 12) { return 99; }

    // 2. move semantics
    const buf: OwnedBuf = { size: 64 };
    const sz = consumeBuf(move buf);
    if (sz !== 64) { return 1; }

    // 3. arrays (0-indexed)
    const arr = [10, 20, 30];
    if (arr[0] + arr[2] !== 40) { return 2; }

    // 4. typed errors + ? propagation + try/catch
    const okVal = try callerProp(5) catch (e) { return 3; };
    if (okVal !== 11) { return 4; }

    let mut caught: i64 = 0;
    const _bad = try callerProp(-1) catch (e) {
        caught = 1;
    };
    if (caught !== 1) { return 5; }

    // 5. loop + optional inner scope
    let mut acc: i64 = 0;
    scope {
        for (let mut i: i64 = 1; i <= 5; i++) {
            acc += i;
        }
    }
    if (acc !== 15) { return 6; }

    std.sys.Stdio.println("PLS_CONFORMANCE_OK");
    return 0;
}

testAll();
