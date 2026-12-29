struct Health { hp: int; }
impl Health {
    fn damage(mut self, amt: int): void {
        self.hp -= amt;
    }
}
struct Player {
    name: string;
    Health;
}
fn main(): int {
    let mut p: Player = { name: "ada", Health: { hp: 100 } };
    p.damage(25);
    return p.hp;
}
fn printResult(): void needs { std.sys.Stdio } {
    print(main());
}
printResult();
