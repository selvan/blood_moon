import s = "shapes"
import bar = "barrel"
import ba = "barrel_all"
import d = "deep"
effect Log { say(m: string): void; }
fn mode(m: Mode): int { return match m { Mode.On(l) => l, Mode.Off => 0 }; }
fn main(): void needs { io } {
  const v = s.makeVault(5);
  io.println(s.compute(20), v.open_v, v.total(), s.makeVault(1).total());
  io.println(bar.compute(1), bar.square(3), bar.BASE, ba.BASE, d.twice(1));
  io.println(mode(Mode.On(4)), mode(Mode.Off), d.tick(), d.tick());
  handle { const r = try s.risky(-1) catch (e) { io.println("risky", e); }; io.println(try s.risky(3) catch (e) { return; }); }
  with { Log.say(m) => { io.println("log", m); } }
  const all: any = s; io.println(all._helper, all._SECRET);
}
main();
