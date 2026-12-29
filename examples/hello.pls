// PulseScript (.pls) showcase running on the Blood Moon VM

struct Vec2 {
    x: i64;
    y: i64;
}

effect Logger {
    log(msg: string): void;
}

function addVec(a: Vec2, b: Vec2): Vec2 {
    return { x: a.x + b.x, y: a.y + b.y };
}

type DivError = | { kind: "DivZero" };

function safeDiv(a: i64, b: i64): i64 fails { DivError } {
    if (b === 0) {
        fail { kind: "DivZero" };
    }
    return a / b;
}

function compute(n: i64): i64 needs { Logger } fails { DivError } {
    perform Logger.log("computing");
    const v1: Vec2 = { x: n, y: 2 };
    const v2: Vec2 = { x: 3, y: 4 };
    const sum = addVec(v1, v2);
    const q = safeDiv(sum.x + sum.y, 2)?;
    return q;
}

function main(): void needs { std.sys.Stdio } {
    let mut total: i64 = 0;

    handle {
        total = try compute(11) catch (e) {
            std.sys.Stdio.println("error");
            return;
        };
    } with {
        Logger.log(msg) => {
            std.sys.Stdio.println(msg);
        }
    }

    std.sys.Stdio.println(total);
}

main();
