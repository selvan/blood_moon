struct Pt { x: int; y: int; }
fn run(): string {
    // 1. Object spread (static field copy, explicit override wins)
    const p1: Pt = { x: 1, y: 2 }
    const p2: Pt = { ...p1, x: 10 }

    // 2. Array spread
    const a = [1, 2]
    const b = [4, 5]
    const merged = [...a, 3, ...b]

    // 3. Inline zero-closure array helpers
    const doubled = merged.map((x) => x * 2)
    const evens = merged.filter((x) => x % 2 === 0)
    const total = doubled.reduce(0, (acc, x) => acc + x)
    const found = merged.find((x) => x > 3)
    const hasBig = merged.some((x) => x === 5)
    const allPos = merged.every((x) => x > 0)

    // 4. Typed Map<K, V>
    const m = Map.new<string, int>()
    m.set("k", 42)
    const mv = m.get("k")
    const mh1 = m.has("k")
    m.delete("k")
    const mh2 = m.has("k")

    // 5. Typed Set<T>
    const s = Set.new<int>()
    s.add(7)
    const sh1 = s.has(7)
    s.delete(7)
    const sh2 = s.has(7)

    // 6. Symbol() reference identity
    const sym1 = Symbol()
    const sym2 = Symbol()
    const symEq = sym1 === sym2
    const symSelf = sym1 === sym1

    return `${p2.x},${p2.y}|${evens[0]},${evens[1]}|${total}|${found}|${hasBig},${allPos}|${mv},${mh1},${mh2}|${sh1},${sh2}|${symEq},${symSelf}`
}
fn printResult(): void needs { std.sys.Stdio } {
    print(run());
}
printResult();
