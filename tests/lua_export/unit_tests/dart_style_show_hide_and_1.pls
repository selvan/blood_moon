import b = "base" show add
import bar = "barrel"
import ba = "barrel_all"
fn printResult(): void needs { std.sys.Stdio } {
    print(b.add(10, 2) + bar.mul(3, 4) + bar.square(3) + ba.add(5, 2));
}
printResult();
