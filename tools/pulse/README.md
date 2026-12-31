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
- Failures: `fails`, `fail`, `?`, `??`, `try` with and without `catch`, `let .Some(x) = v else { ... }`, `defer` and `errdefer`.
- `const`, `assert`, text such as `"height $h"`, `write_out` and `eprintln` of `std.sys.Stdio`, and `std.f64.sqrt`.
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
| `Result<T, E>` | `{ tag = "Ok", value = v }` or `{ tag = "Err", error = e }` |

Blood copies a `Copy` struct, Lua shares its table. Pulse writes a copy, unless nothing can tell the difference.
A number, `bool` or text that a function changes through a `mut` parameter comes back as an extra result: `n = add(n)`.

A function that fails returns `nil` and the error. No table is made if it doesn't fail:

| Blood | Lua |
|---|---|
| `fail Bad { code: 4 }` | `return nil, { code = 4 }` |
| `let v = f()?` | `local v, err = f()`, then `if err then return nil, err end` |
| `let v = f() ?? 0` | `local v, err = f()`, then `if err then v = 0 end` |
| `try { ... } catch { ... }` | a block, which a failure leaves with `goto`, and `if err then ... end` after it |
| `defer`, `errdefer` | the action, written before each way out |

This also holds for the `pub` functions of a file without `main`. If a function can fail with several types, the type's
name follows: `return nil, err, "game.Bad"`. A function without a result returns only the error. Changed `mut` parameters
come last, also after a failure.

For anything else, Pulse gives an error with the file and line, and writes no Lua.
That includes type parameters, closures, `Map`, `f32`, own `Eq` or `Show`, and lists of `Option`.

## Where Lua differs

Division and remainder round as in Blood, decimals print as in Blood, and `u64` works over its full range.

**Overflow is different.** Native Blood stops when a result doesn't fit its type. The Lua goes on: 64-bit results wrap
around, and smaller ones become too large for their type. If a program never overflows natively, this makes no difference.

**A wrong index, a failed `assert` and a wrong shift** stop the program, as in Blood, but with another message.

**Output that can't be written**, as on a full disk, ends the program with the same message and status, but often later:
Lua collects output and writes it in larger parts. If some code looks at such a failure (`try`, `??`), or a `defer` could
show it, each write is done at once, as in native Blood. That is slower: about 20 µs for each write in Blood Moon.

## Speed

The Lua is slower than good Lua written by hand, mostly because each small struct that a function returns is a new table.
In a small game with 60 ships (`tests/pulse/speed`), a frame took 0.87 ms in Blood Moon and 0.39 ms in C Lua. The same game
written by hand took 0.29 ms and 0.12 ms. It made almost no garbage, Pulse's Lua 170 KB a frame in C Lua.

Failures add little. A loop of calls with `?` was 4% slower in Blood Moon and 2% slower in C Lua than Lua written by hand
that also rounds with `math.fmod`. With Lua's own `%`, which rounds negative numbers differently, the handwritten loop was
38% faster in Blood Moon and 14% faster in C Lua.

## Tests

```bash
tests/pulse/run.py --blood blood-vm-perf-patches/.work/seed/blood --bloodmoon ./bloodmoon --lua lua5.5
```

```bash
tests/pulse/speed/speed.py --blood blood-vm-perf-patches/.work/seed/blood --bloodmoon ./bloodmoon --lua lua5.5 --pulse tools/pulse/pulse
```
