const _SECRET: int = 1
const BASE: int = 10
struct Vault { open_v: int; _hid: int; }
impl Vault { fn total(self): int { return self.open_v + self._hid; } }
enum Shape { Circle(r: int), Square(side: int), Dot }
effect Log { say(m: string): void; }
fn _helper(x: int): int { return x * 2 + _SECRET; }
fn compute(x: int): int { return _helper(x); }
fn makeVault(v: int): Vault { return { open_v: v, _hid: v * 10 }; }
fn risky(x: int): int needs { Log } fails { Neg } { perform Log.say("risky"); if (x < 0) { fail "neg"; } return x; }
