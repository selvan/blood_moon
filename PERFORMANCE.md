# Blood Moon Performance

**Blood Moon** against **official C Lua 5.5.0**, and what calls between Lua and Blood cost.

Measured on January 2, 2027, on x86-64 Linux (a cloud machine with an Intel Xeon at 2.6 GHz), with Blood 0.0.30. Times are medians of wall-clock time and include starting the process. C Lua is conda-forge's build of 5.5.0 (`-O2`). Other machines and arm64 weren't measured. Earlier versions of this page used other machines, some of them faster, so only the ratios can be compared with those.

---

## Against C Lua 5.5.0

Scripts that run for 0.1 to 0.5 seconds, 11 runs each:

| Script | What it does | C Lua 5.5.0 | Blood Moon | Ratio |
| :--- | :--- | ---: | ---: | ---: |
| `strings` | `string.format`, `table.concat`, `gmatch`, `gsub` | 259 ms | **348 ms** | **1.3x** |
| `nbody` | floats in the fields of tables | 299 ms | **570 ms** | **1.9x** |
| `loop50m` | 50 million rounds with integers | 408 ms | **808 ms** | **2.0x** |
| `coroutines` | 2 million switches there and back | 209 ms | **412 ms** | **2.0x** |
| `sort` | `table.sort` with 200,000 numbers, without and with a Lua function | 242 ms | **478 ms** | **2.0x** |
| `objects` | 2 million method calls that each make a table with a metatable | 336 ms | **709 ms** | **2.1x** |
| `fib32` | recursion | 140 ms | **371 ms** | **2.6x** |

Short scripts, 50 runs each:

| Script | C Lua 5.5.0 | Blood Moon | Ratio |
| :--- | ---: | ---: | ---: |
| `empty`: starting and ending | 1.73 ms | **2.42 ms** | **1.4x** |
| `pairs5k`: `pairs` over 5,000 string keys, 20 times | 8.96 ms | **11.02 ms** | **1.2x** |
| `tables20k`: 20,000 small tables | 4.47 ms | **7.84 ms** | **1.8x** |
| `loop500k`: 500,000 rounds | 6.08 ms | **11.13 ms** | **1.8x** |
| `shared`: a loop, `fib(25)` and 5,000 tables | 9.06 ms | **20.28 ms** | **2.2x** |
| `fib25`: recursion | 6.89 ms | **15.96 ms** | **2.3x** |

The scripts are in [`bench`](bench). They are small and written for this, so a real program can have other ratios.

---

## Calls between Lua and Blood

For programs and packages made by [moonbind](tools/moonbind/README.md), on the same machine.

**Lua calls Blood** (`moonbind build`). Each is the time of one call, without that of the loop around it:

| Call | Time |
| :--- | ---: |
| For comparison: a Lua function, `b - a` | 47 ns |
| For comparison: `math.abs(x)` | 28 ns |
| Direct call with two numbers | 80 ns |
| Direct call that returns a text | 178 ns |
| Host call: a method of a handle, `w:count()` | 440 ns |
| Host call that makes a handle, which is freed later | 490 ns |
| Blood calls the Lua function it was given, in a direct call | 0.1 µs |
| The same in a host call that calls it 1,000 times | 0.75 µs |
| A host call that calls it once, all together | 3.8 µs |

**Blood calls Lua** (`moonbind package`):

| Call | Time |
| :--- | ---: |
| Numbers, with types from comments | 143 ns |
| Numbers, without comments | 112 ns |
| Text there and back | 570 ns |
| A small struct there and back | 2.8 to 3.0 µs |
| A list of 1,000 numbers | 115 to 120 µs |
| Into a script that uses Blood packages | 680 to 760 ns |
| The same, with three calls to Blood that use handles | 2.6 µs |

---

## What makes it fast

1. **Main loop (`src/vm/vm.blood`)**: `pc`, `base` and the function are in local variables, and written back only for calls, returns, hooks and metamethods. It matches on the raw `u32` opcode. Integer math wraps around without overflow checks, as Lua wants it, and floats are calculated in the loop, too.
2. **Bytecode**: the compiler emits about as many instructions as C Lua. A comparison and its jump are done in one turn.
3. **Tables (`src/runtime/table.blood`)**: an array part, and a flat hash part that finds free places as C Lua does. They change in place, string keys are compared by handle, and `next` goes on from where the last key is, without a search from the start.
4. **Built-in functions**: `math.floor`, `type`, `select`, `string.sub`, `ipairs` and about 25 more read their arguments from the stack and put their results there, without lists.
5. **Calls and coroutines**: calls and returns between Lua functions need no lists. A coroutine switch doesn't copy its values twice.
6. **Names of metamethods and constants** are interned once.
7. **Memory**: scoped values are freed without the collector, and small collections look only at new values. See [Zero-GC Memory Management](README.md#zero-gc-memory-management-mem).

For work with many numbers, the [`simd` library](README.md#arrays-and-matrices-simd) and [compute tasks](README.md#structured-concurrency--memory-isolation-task) help: `simd` works on whole arrays at once, and tasks use other processor cores.

---

## Why C Lua is still faster

- **Each instruction costs more.** Blood checks bounds, and looks up code and constants through safe references. C Lua follows raw pointers. This shows most in `loop50m`.
- **Calls.** Each call copies its arguments and clears the other registers of the new frame. C Lua leaves the arguments where they are. This shows most in `fib32`.
- **Handles.** Tables and functions are reached through handles with a generation, so that a freed one is an error and never someone else's memory.

---

## Tail calls

Lua's own tail calls work as they should: `return f()` takes no extra stack. This section is about tail calls in Blood, which the main loop could use to get faster.

**The idea.** Today one big loop runs every instruction. Instead, each instruction can have a small function of its own that ends by jumping straight to the one for the next instruction. That only works if the compiler guarantees that such a call is a jump. If even one is an ordinary call, a long Lua loop overflows the stack.

**Blood has no such guarantee**, as of 0.0.30 (`blood guide traps`). [anomalyco/blood#9628](https://github.com/anomalyco/blood/issues/9628) asks for it.

**What was tried.** Until January 2027 this repository had patches for the Blood 0.0.26 compiler. They added a `@musttail` attribute, and copied 16-byte values in two halves. With them, and such functions for the most used instructions, compared with the same version of Blood Moon and the released compiler:

| Script | With the patches |
| :--- | ---: |
| `fib32` | 13% faster |
| `nbody` | 2% faster |
| `loop50m` | 4% slower |
| `coroutines` | 5% slower |
| `sort` | 10% slower |
| `objects` | 20% slower |

An early version of Blood Moon had gained much more from them. The functions were adapted to today's VM but not tuned for it, so better ones may do better. The patches didn't apply to Blood 0.0.30 and were removed, as Blood Moon never needed them.

**For another try**, once Blood guarantees tail calls:

- The patches, their scripts and their results are in the git history, in `blood-vm-perf-patches/` at commit `38ca479`.
- A call, a `__close` or a finalizer can run a coroutine, which changes the depth at which the loop has to stop (`stop_depth`). Put it back afterwards, or a `return` can skip the native code that called the function. `tests/scopes.lua` finds this.
- A call to a value with `__call` can start a Lua function, so go on from the newest frame afterwards.

---

## Measuring it yourself

```bash
blood build --opt 3 --lto thin -o bloodmoon
```

`lua` stands for the path of C Lua 5.5, from [lua.org](https://www.lua.org/ftp/) or a package manager.

```bash
python3 bench/bench.py -n 50 "C-Lua=lua" "bloodmoon=./bloodmoon run"
```

```bash
python3 bench/bench.py -n 11 --long "C-Lua=lua" "bloodmoon=./bloodmoon run"
```

Lua to Blood, with a program that moonbind makes. Blood to Lua is measured by `tests/moonbind/lua.py`, and functions given to Blood by `tests/moonbind/build.py`.

```bash
echo 'require("blood/physics")' > speed_app.lua
```

```bash
./moonbind build speed_app.lua --path examples/moonbind -o speed_app
```

```bash
python3 tests/moonbind/speed.py ./speed_app --made
```
