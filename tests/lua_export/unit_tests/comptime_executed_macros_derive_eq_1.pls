struct User {
    id: int
    name: string
    active: bool
}
macro derive_eq(typeName) {
    const fields = comptime.fieldsOf(typeName)
    let mut cond = "true"
    for (let mut i = 0; i < fields.len; i++) {
        const f = fields[i].name
        cond = cond + " && a." + f + " === b." + f
    }
    return "impl " + typeName + " { fn eq(self, other: " + typeName + "): bool { const a = self; const b = other; return " + cond + " } }"
}
macro derive_getters(typeName) {
    const fields = comptime.fieldsOf(typeName)
    let mut code = ""
    for (let mut i = 0; i < fields.len; i++) {
        const f = fields[i].name
        const t = fields[i].type
        code = code + "fn get_" + f + "(self): " + t + " { return self." + f + " } "
    }
    return code
}
macro factorial(n) {
    let mut acc = 1
    for (let mut i = 2; i <= n; i++) {
        acc = acc * i
    }
    return acc.toString()
}
derive_eq!(User)
impl User {
    derive_getters!(User)
}
fn main(): int {
    const f5: int = factorial!(5)
    const u1: User = { id: 1, name: "ada", active: true }
    const u2: User = { id: 1, name: "ada", active: true }
    if (u1.eq(u2)) {
        return f5 + u1.get_id()!
    }
    return 0
}
fn printResult(): void needs { std.sys.Stdio } {
    print(main());
}
printResult();
