# Pulse

Pulse translates [Blood](https://github.com/anomalyco/blood) to Lua. You write a script as an ordinary `.blood` file,
which Blood can also check and run natively, and get one readable Lua file for Blood Moon and C Lua 5.5.

This is a first proof. It knows only a small part of Blood.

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

- Functions, also from other files of the package. Parameters and results are integers, `f64`, `bool` or `str`.
- `let`, assignment, `if`, blocks, `for` over a range, `while`, `loop` with and without values, `break`, `continue`, `return`.
- `+ - * / %`, comparisons, `&& || !`, `& | ^`, conversions between integers and between `i64`/`u64` and `f64`.
- Text such as `"height $h"`, `std.sys.Stdio.write_out` and `std.f64.sqrt`.

For anything else, Pulse gives an error with the file and line, and writes no Lua.

## Where Lua differs

Division and remainder round as in Blood, decimals print as in Blood, and `u64` works over its full range.

**Overflow is different.** Native Blood stops when a result doesn't fit its type. The Lua goes on: 64-bit results wrap
around, and smaller ones become too large for their type. If a program never overflows natively, this makes no difference.

## Tests

```bash
tests/pulse/run.py --blood blood-vm-perf-patches/.work/seed/blood --bloodmoon ./bloodmoon --lua lua5.5
```
