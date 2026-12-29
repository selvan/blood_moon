struct Pt { x: int; y: int; }
fn run(): string {
    // 1. Exponentiation right-associative + **=
    let mut p: float = 2 ** 3 ** 2
    let mut sq: float = 3
    sq **= 2

    // 2. Logical assignments with short-circuit
    let mut n = null
    n ??= 42
    let mut z: int = 0
    z ??= 99
    let mut f: bool = false
    f ??= true
    f ||= true
    f &&= false

    // 3. Object & array destructuring
    const pt: Pt = { x: 10, y: 20 }
    const { x, y: py } = pt
    const arr = [5, 7, 9]
    const [a, b] = arr

    // 4. for..of over array with continue & break
    let mut sum: int = 0
    for (const v of arr) {
        if (v === 7) { continue }
        sum += v
    }

    // 5. do..while executes at least once even when cond is false
    let mut dw: int = 0
    do {
        dw += 1
    } while (false)

    // 6. Template literal
    return `${p}|${sq}|${n}|${z}|${f}|${x + py}|${a + b}|${sum}|${dw}`
}
fn printResult(): void needs { std.sys.Stdio } {
    print(run());
}
printResult();
