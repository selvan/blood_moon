extern module "mathx" {
    const BASE: int
    fn add(a: int, b: int): int
}
import mx = "mathx"
fn printResult(): void needs { std.sys.Stdio } {
    print(mx.add(40, mx.BASE));
}
printResult();
