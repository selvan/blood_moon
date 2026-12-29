effect Log { msg(s: string): void; } fn f(): void needs { Log } { perform Log.msg(123); }
