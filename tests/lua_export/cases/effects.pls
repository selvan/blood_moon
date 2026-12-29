effect Ask { ask(n: int): int; }
effect Log { say(m: string): void; }
fn deep(n: int): void needs { Log } { perform Log.say("deep " + tostring(n)); if (n > 0) { deep(n - 1); } }
fn may(n: int): int needs { Log } fails { E } { perform Log.say("may"); if (n < 0) { fail "neg"; } return n; }
fn quits(): int { handle { const x = 1; if (x > 0) { return 1; } } with { Ask.ask(n) => { const y = n; } } return 2; }
fn quitsLoop(): void { for (const x of [1, 2, 3]) { handle { if (x == 1) { continue; } if (x == 2) { break; } } with { Ask.ask(n) => { return; } } } }
fn fails_(n: int): int fails { E } { handle { const v = may(n)?; } with { Log.say(m) => { const y = m; } } return 5; }
fn main(): void needs { io } {
  const k: int = 3; let mut seen: int = 0;
  handle {
    io.println(quits());
    perform Ask.ask(1);
    quitsLoop();
    perform Ask.ask(2);
    const f = try fails_(-1) catch (e) { io.println("failed", e); };
    perform Log.say("still mine");
    handle { deep(1); perform Ask.ask(3); } with { Log.say(m) => { io.println("inner", m, k); } }
    perform Log.say("back");
    const r = try may(-1) catch (e) { io.println("may", e); };
  } with {
    Ask.ask(n) => { seen += n + k; }
    Log.say(m) => { io.println("log", m); }
  }
  io.println(seen);
}
main();
