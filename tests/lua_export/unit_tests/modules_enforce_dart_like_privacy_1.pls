import a = "mod_a"
import b = "mod_b"
const v = a.makeVault(5)
fn printResult(): void needs { std.sys.Stdio } {
    print(a.compute(20) + b.run(0) + a.PUBLIC_BASE + v.open_v);
}
printResult();
