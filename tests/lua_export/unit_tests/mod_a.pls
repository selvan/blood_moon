const _SECRET: int = 1
const PUBLIC_BASE: int = 10
struct Vault {
    open_v: int
    _hidden_v: int
}
fn _helper(x: int): int {
    return x * 2 + _SECRET
}
fn compute(x: int): int {
    return _helper(x)
}
fn makeVault(v: int): Vault {
    return { open_v: v, _hidden_v: v * 10 }
}
