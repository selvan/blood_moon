# Pulse

Pulse translates [Blood](https://github.com/anomalyco/blood) to Lua. You write a script as an ordinary `.blood` file,
which Blood can also check and run natively, and get one readable Lua file for Blood Moon and C Lua 5.5.

It knows only a part of Blood so far.

```bash
tools/pulse/setup.sh
```

```bash
tools/pulse/pulse game.blood -o game.lua
```

The `.blood` file must be in a package: a folder with a `package.blood`. If the file has a `main`, the Lua file runs it.
Otherwise it returns a table of the file's `pub` functions.

`setup.sh` needs git, curl, Clang and LLD. It downloads the pinned Blood release and its source into
`blood-vm-perf-patches/.work` and builds Pulse with it. Pulse uses Blood's own compiler to load and check the program.

## What it translates

- Functions and methods, also from other files of the package, with `mut` parameters.
- `let`, assignment, `if`, blocks, `for` over a range or a list, `while`, `loop` with and without values, `break`, `continue`, `return`.
- `+ - * / %`, comparisons, `&& || !`, `& | ^ ~ << >>`, conversions between integers and between `i64`/`u64` and `f64`.
- `match` and `is`, with variants, numbers, text, tuples, `|` and guards.
- `const`, `assert`, text such as `"height $h"`, `std.sys.Stdio.write_out` and `std.f64.sqrt`.
- The operations on lists: `[a, b]`, `[x * 2 for x in xs]`, `xs[i]`, `xs.len()`, `is_empty`, `push`, `xs.pop() ?? d`, `clear`.
- `@derive` for `Copy`, `Eq` and `Show`, and `.clone()`.

| Blood | Lua |
|---|---|
| integers, `f64`, `bool`, `str` | numbers, booleans, strings |
| struct | a table: `{ x = 1.0, y = 2.0 }`. Local variables if the whole struct is never used, only its fields |
| tuple | several locals or results. A table if it is stored |
| enum without data | a text: `"Open"` |
| enum with data | a table with a `tag`: `{ tag = "Circle", radius = 2.0 }` |
| `Option<T>` | the value or `nil` |
| `Vec<T>`, `[T; N]` | a table that counts from 1 |

Blood copies a `Copy` struct, Lua shares its table. Pulse writes a copy, unless nothing can tell the difference.
A number, `bool` or text that a function changes through a `mut` parameter comes back as an extra result: `n = add(n)`.

For anything else, Pulse gives an error with the file and line, and writes no Lua.
That includes failures (`fail`, `try`, `?`), type parameters, closures, `Map`, `f32`, own `Eq` or `Show`, and lists of `Option`.

## Where Lua differs

Division and remainder round as in Blood, decimals print as in Blood, and `u64` works over its full range.

**Overflow is different.** Native Blood stops when a result doesn't fit its type. The Lua goes on: 64-bit results wrap
around, and smaller ones become too large for their type. If a program never overflows natively, this makes no difference.

**A wrong index, a failed `assert` and a wrong shift** stop the program, as in Blood, but with another message.

## Speed

The Lua is slower than good Lua written by hand, mostly because each small struct that a function returns is a new table.
In a small game with 60 ships (`tests/pulse/speed`), a frame took 0.78 ms in Blood Moon and 0.40 ms in C Lua. The same game
written by hand took 0.27 ms and 0.13 ms. It made almost no garbage, Pulse's Lua 170 KB a frame in C Lua.

## Tests

```bash
tests/pulse/run.py --blood blood-vm-perf-patches/.work/seed/blood --bloodmoon ./bloodmoon --lua lua5.5
```

```bash
tests/pulse/speed/speed.py --blood blood-vm-perf-patches/.work/seed/blood --bloodmoon ./bloodmoon --lua lua5.5 --pulse tools/pulse/pulse
```
