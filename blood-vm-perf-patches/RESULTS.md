# Results

Measured on one x86-64 Linux cloud machine (Intel Xeon, 4 cores, Clang 18.1.3). Times are medians of 50 runs in milliseconds and include process start. All Blood Moon builds use `--opt 3 --lto thin`. arm64 and Apple Silicon were not measured.

## What the changes do

| Benchmark | C Lua 5.5.0 | Stock | New, released compiler | Faster | + patched compiler and handlers | Faster |
|---|---:|---:|---:|---:|---:|---:|
| tables20k | 3.03 | 7.71 | 6.61 | 14% | 6.12 | 21% |
| loop500k | 4.21 | 25.05 | 12.30 | 51% | 7.35 | 71% |
| fib25 | 5.13 | 21.76 | 13.63 | 37% | 9.67 | 56% |
| shared | 6.76 | 32.28 | 18.80 | 42% | 12.84 | 60% |

With the released compiler, Blood Moon takes 2.2x, 2.9x, 2.7x and 2.8x as long as C Lua. With the compiler patches it takes 2.0x, 1.7x, 1.9x and 1.9x. Stock takes 2.5x, 6.0x, 4.2x and 4.8x.

Stock is Blood Moon `cdd9d94` with commit 1, which it needs to build with Blood `v0.0.26`.

Most of the gain comes from commit 4, and on `fib25` also from commit 9. The later commits fix bugs, and cost up to about 2% together. Commits 17 to 20 made no difference above the noise between runs.

An earlier run on the same machine, with Blood Moon `a13d6ef`, separates the two compiler patches (stock, then `blood/0001` with the handlers, then `blood/0002`, all without the commits): tables20k 8.04, 8.07, 7.65; loop500k 26.33, 15.75, 13.69; fib25 20.85, 18.35, 18.07; shared 32.36, 25.41, 24.29.

These benchmarks are short scripts written for this work (in `bench/`), so their ratios won't match figures from other scripts or machines.

Patch `blood/0002` also helps the original loop, without the handlers: 7.74, 17.96, 19.81 and 27.84 ms.

`@musttail` is needed for more than speed. The same handlers without the attribute overflow the stack: `bench/tabloop.lua`, 3 million iterations, crashed on a 256 KB stack and passes with it.

## What was measured and dropped

The rule was to build an idea only if a prototype gained at least 5%.

| Idea | Measured | Decision |
|---|---|---|
| Threaded dispatch with `indirectbr` in the original loop | Against the handlers: loop500k 27-28% slower, fib25 7% slower, shared 12% slower, tables20k 2% faster | Dropped |
| Dispatch through a table of handler pointers | tables20k 6% faster, fib25 6%, shared 3%; loop500k 12% slower | Dropped, mixed |
| Alias facts that separate `Vec` headers from elements | 0% to 10% slower | Dropped |
| Removing bounds checks | 5% to 8% faster with every check removed, which is unsafe. Only a few can be proved unnecessary | Dropped |
| Hoisting arena handle checks | About 3% of tables20k's instructions in total | Dropped |

## Bytecode

Commit 4 changes what the Lua compiler emits, and commit 9 makes calls cheaper. Machine instructions executed, in millions, counted with callgrind. These are from an earlier run, with the handlers and before commit 17, on Blood Moon `a13d6ef`:

| Benchmark | C Lua | Before commit 4 | After commit 4 | After commit 16 |
|---|---:|---:|---:|---:|
| loop500k | 61 | 298 | 135 | 133 |
| fib25 | 61 | 376 | 260 | 171 |
| tables20k | 35 | 125 | 104 | 98 |

One pass of `loop500k` was 9 bytecode instructions and is now 3, the same as C Lua.

One behaviour changes. In `a + f()`, if `f` assigns the local `a`, the sum now uses the new value. C Lua does the same.

## Where the remaining time goes

- **Each instruction costs more than in C Lua.** Handlers check bounds and copy-on-write state, and look up the code and constants again.
- **Calls.** Each call copies its arguments and clears the rest of the new frame's registers. C Lua leaves the arguments where they are.
- **Tables.** Allocating and freeing table storage.

## Blood Moon bugs fixed

Commits 2 and 3 fix endless `repeat` loops and closures that read the wrong local. The rest came from comparing with C Lua. All of these fixes work with the released compiler.

| Commit | Before | Now, as in C Lua |
|---|---|---|
| 5 | `math.mininteger % -1`, `// -1`, `1 << math.mininteger` and `math.abs(math.mininteger)` stopped the program | Give 0, wrap, 0 and wrap |
| 5 | `for i = 1, 2.5` was refused | It works |
| 5 | `1e17 % 300` gave 96 | 100 |
| 5 | `"10" + 5` raised an error | 15 |
| 6 | `return ...`, `a, b = ...`, `a, b = obj:method()` and `f(obj:method())` lost values | All values arrive |
| 6 | `i, a[i] = i + 1, 20` stored at the new `i` | Stores at the old one |
| 7 | `local t = {}; return t or x`, and closures that read `t`, failed with "stale table handle" | The table lives as long as something uses it |
| 8 | `string.format` cut or misrounded `%g`, `%e` and `%f` | Exact digits, ties to even, and the `+`, space, `#` and `0` flags |
| 9 | After `f(g())`, the collector freed tables in use, and the next call could overwrite the caller's `...` | Neither happens |
| 9 | More than 255 arguments or results wrapped around | They work |
| 9 | One failing `__close` stopped the older ones, and `return f()` closed before calling `f` | All run, after the call |
| 11 | Two loops that both use `::continue::` jumped to the wrong one | Labels belong to their block |
| 11 | `goto` back out of a block didn't give closures their own locals or run `__close` | It does both |
| 12 | `error({...})` reached `pcall`, `xpcall` and coroutines as a string | The value itself arrives, also in `__close` handlers |
| 13 | `("abc"):byte(1, -1)` returned only the first byte | All of them |
| 13 | `1e100` printed as `1e100`, and `1/3` with 16 digits | `1e+100`, and 17 digits |
| 14 | Recursion stopped at 256 calls. Endless nesting through coroutines crashed | 200,000 calls, then an error that `pcall` can catch |
| 15 | `local t = { { 7 } }` could lose the inner table ("stale table handle") | It keeps it |
| 15 | `xpcall` ran its handler after `__close` handlers, and `coroutine.resume` closed a failed coroutine | The handler runs first, and `coroutine.close` closes it |
| 16 | Memory only grew: 105 MB for a loop that replaces 20,000 small tables, and 378 MB for one that makes 3 million closures | 24 MB and 13 MB (C Lua: 12 and 12) |
| 16 | `__gc` was skipped or lost what it kept, and reading a dead weak entry stopped the program | Both work, and `__gc` also runs at exit |
| 16 | A `<close>` variable's value was freed with its scope, even if still in use | It lives as long as something uses it |
| 17 | Strings were never freed: a million different ones took 128 MB | 13 MB (C Lua: 12) |
| 17 | Coroutines were never freed: 100,000 of them took 39 MB | 13 MB (C Lua: 12) |
| 17 | After `function string.trim(s) ... end`, a full collection freed the function ("stale closure handle"). `table.sort` could lose an element if its comparison function allocated | Both stay |
| 18 | Error messages said what happened but not where: `error("x")` gave `x` | `main.lua:3: x`, also with `error`'s level, `assert`, coroutines, and native functions |
| 18 | `("x"):rep(1e10)` stopped the program, and `load("x x")` was accepted | Both are errors that a program can catch |
| 19 | An error in a statement over several lines named its first line | Names the line it happened on |
| 19 | `a <= b` used `__lt` if there was no `__le` | An error, as since Lua 5.4 |
| 20 | An integer was rounded before it was compared with a float: `2^53 < (1 << 53) + 1` was false, and `math.max` could pick the smaller number | Compared exactly |

Calls that go through native code, such as a metamethod or a coroutine inside a coroutine, can nest 200 deep, as in C Lua. An optimised build needs up to 4 MB of stack for that. A program that embeds Blood Moon with a smaller stack, or an unoptimised build, should lower `vm.max_native_depth`. The WebAssembly entry points set it to 40.

## Blood Moon bugs found and not fixed

- Messages don't name variables: C Lua adds `(local 't')` or `(field 'x')`. Those for a wrong argument to a native function are worded differently, such as `string.rep expects string`.
- Functions from `load` are freed, but not their bytecode and constants. A program that keeps loading new source keeps growing: 100,000 one-line chunks take 66 MB (stock: 77).
- `bloodmoon compile` writes `.luac` files that C Lua accepts but mostly runs wrongly, because C Lua skips an instruction after each `+` or `*` that Blood Moon's Lua compiler doesn't emit. Stock has the same problem: 26 of 58 small programs gave the right output, and 28 do now. Files made from PulseScript are byte for byte what stock writes.
- `%#g` writes `1.00000e+06` for 999999.5, as the C standard says. glibc writes `1.e+06`.

A program that embeds Blood Moon must keep any string or coroutine it holds across a call into Lua in `vm.held` or in a table. Tables already had this rule.

## Tests

Run on x86-64 Linux against Blood `v0.0.26`, with Clang 23.1.0 for the folders that check emitted code.

- **Blood's own tests, with both patches:** every test folder in `compiler/`, plus `pkg/core`. 13 tests fail, and the same 13 fail on unpatched `v0.0.26` on this machine. The patches change some pinned values in the tests: format versions, digests, and the text of 16-byte copies.
- **`blood/0001` alone:** type-checks, and the `llvm`, `bir`, `codec` and `print` folders pass.
- **Self-build:** the patched compiler builds itself, and the result compiles and runs `examples/tail`.
- **Blood Moon:** all 61 original tests pass, plus 32 added here, 77 of 77 Lua conformance checks and the PulseScript suite. That holds for the build with the released compiler and for the one with the handlers. Conformance with the released compiler is also clean under AddressSanitizer.
- **Random programs:** `bench/fuzz.py` runs small programs through C Lua and Blood Moon and compares their output. It covers `goto`, `__close`, strings and coroutines that die or live on, and the text of errors with file and line. Names of variables are left out of the comparison, and so is the wording for wrong arguments. The final code gave the same output in 70,000 programs with the released compiler and 60,000 with the handlers. So did 8,000 under AddressSanitizer, and 28,000 with builds that collect garbage at every third chance. Earlier versions, on Blood Moon `a13d6ef`, passed over 450,000 more.
- **Floats:** 20,000 random numbers print as in C Lua.
- **`string.format`:** 24,000 random numbers and formats. 5 differ, all the `%#g` case above.
- **Tail calls:** `examples/tail` makes ten million mutual calls on a 256 KB stack, optimised and `--dev`, and runs on wasm32 in Node 22.

Not run here: arm64 Linux, macOS and Windows. The build workflow covers the first two.
