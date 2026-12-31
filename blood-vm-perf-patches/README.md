# Blood Moon performance work

This folder goes with a series of 20 commits to Blood Moon that make it faster, correct where it differed from C Lua, and safe on long runs. The commits build with the released [Blood](https://github.com/anomalyco/blood) compiler, `v0.0.26`, and need nothing from this folder.

The folder holds what isn't part of Blood Moon itself: two patches for the Blood compiler, a patch for Blood Moon that needs them, and the scripts that build, compare and measure. The patches are optional and make Blood Moon faster still.

**The compiler patches are unofficial. They are not affiliated with or endorsed by Anomaly, who make Blood.** Upstream doesn't take outside pull requests and asks for issues instead, so the patches live here in a form that can be applied, rebased or linked from an issue.

On x86-64 Linux, on four small benchmarks. "Stock" is commit `cdd9d94` with only the fix it needs to build, commit 1 below:

| Build | Faster than stock | Time against C Lua 5.5.0 |
|---|---:|---:|
| Stock | | 2.5x to 6.0x |
| With the commits, released compiler | 14% to 51% | 2.2x to 2.9x |
| With the patched compiler and `@musttail` handlers too | 21% to 71% | 1.7x to 2.0x |

[RESULTS.md](RESULTS.md) has the numbers, the bugs that were fixed, and the ideas that were measured and dropped.

## The commits

In order, after `cdd9d94`. `RESULTS.md` uses the same numbers.

| Commit | What it does |
|---|---|
| 1 | Lets Blood `v0.0.26` build it: that compiler refuses eight lines of `src/pls/macro.blood` |
| 2 | Fixes `repeat ... until`, which never ended if its body declared a local |
| 3 | Fixes closures that capture a block or loop local, which read whatever reused its register |
| 4 | Makes the Lua compiler emit about as many instructions as C Lua |
| 5 | Fixes integer, `%` and `for` edge cases, and arithmetic on numeric strings |
| 6 | Fixes calls and `...` that should give several values, and the order of an assignment |
| 7 | Fixes locals that were freed while still in use |
| 8 | Makes `string.format` write numbers exactly as C does |
| 9 | Makes Lua calls about 30% faster, and fixes values and `__close` handlers that calls lost |
| 10 | Matches C Lua's order when an assignment changes its own index, and stops an overflow trap |
| 11 | Gives labels and `goto` their block scope. Two loops with the same label used to jump into each other |
| 12 | Errors keep the value given to `error`, such as a table |
| 13 | `string.byte` returns its whole range, and floats print as in C Lua |
| 14 | Lua functions can nest 200,000 deep instead of 256, and coroutine switches no longer copy stacks |
| 15 | Runs `xpcall` and `__close` handlers when C Lua does, and stops the collector freeing what a local table holds |
| 16 | Reclaims old objects and closures, which was never done, and fixes `__gc` and weak tables |
| 17 | Frees strings and coroutines, which was never done, and keeps functions added to library tables |
| 18 | Puts `file:line:` in front of error messages, with `error`'s level, and uses C Lua's wording. PulseScript errors get their file and line too |
| 19 | Gives each part of a multi-line statement its own line in messages |
| 20 | Compares an integer with a float exactly. `2^53 < (1 << 53) + 1` was false |

## The patches

| Patch | What it does |
|---|---|
| `blood/0001` | Adds `@musttail`: every call the function returns is a guaranteed tail call, or the build fails and says why |
| `blood/0002` | Copies 16-byte values as two 8-byte halves on x86-64, so a value just written in two parts can be read back without a store-forwarding stall |
| `musttail/0001` | Runs Blood Moon's hot opcodes in `@musttail` handlers. Needs `blood/0001`. Changes to the VM's main loop can make it need a rebase |
| `build_fix/0001` | A copy of commit 1, so that `scripts/bench.sh` can build the stock version |

## `@musttail`

```blood
@musttail
fn even(mut vm: Vm, pc: u64) -> u64 fails { Halt } {
    if pc == 0 { return vm.steps }
    return odd(mut vm, pc - 1)?
}

@musttail
fn odd(mut vm: Vm, pc: u64) -> u64 fails { Halt } {
    vm.steps += 1
    return even(mut vm, pc)?
}
```

The build refuses a returned call when:

- the callee's parameter types, result or `fails` set differ from the caller's
- a `defer` or drop still has to run after the call
- the call receives a pointer into this function's own frame
- the call goes through a function value

Things to know:

- These refusals come from `blood build`, not `blood check`.
- Calls the function doesn't return are ordinary calls.
- On wasm32 a function that uses `@musttail` needs WebAssembly tail calls: about Chrome 112, Firefox 121 and Safari 18.2. Modules that don't use it are unchanged.
- Blood's compile-time interpreter still uses one heap frame per call, limited by its step budget.
- Tail recursion has no loop back-edge, so cooperative interruption isn't checked inside it.

## Build and try it

You need git, curl, Python 3, and Clang and LLD 16 or later. Run these in this folder.

```bash
scripts/moon.sh    # fetch the released compiler, build this checkout of Blood Moon and test it
```

```bash
.work/bm-current run file.lua
```

```bash
scripts/bench.sh    # stock against this checkout; LUA=/path/to/lua adds C Lua
```

```bash
python3 bench/fuzz.py 1 500 ref=/path/to/lua "new=.work/bm-current run"    # random programs against C Lua 5.5
```

`python3 bench/bench.py --long NAME=COMMAND ...` runs the longer scripts in `bench/long`. [PERFORMANCE.md](../PERFORMANCE.md) has current numbers.

For the patched compiler, which takes about 5 GB of free RAM to build:

```bash
scripts/build.sh    # fetch Blood, apply the patches, build the compiler into .work/
```

```bash
scripts/check.sh    # ten million tail calls on a 256 KB stack; wasm32 too if node is installed
```

After that, `scripts/bench.sh` also builds and measures Blood Moon with the handlers. To add them to your own checkout:

```bash
git am -3 blood-vm-perf-patches/patches/musttail/*.patch    # from the root of Blood Moon
```

## Newer versions of Blood

```bash
scripts/rebase-check.sh        # the newest release
```

```bash
scripts/rebase-check.sh dev    # upstream's development branch
```

The second lists 17 conflicting files as of 29 December 2026. Two are real code overlaps, in `compiler/cfg/cfg.blood` and `compiler/check/types/traits/impl_ops.blood`. The rest are docs, version numbers and pinned hashes that both sides changed: `blood/0001` adds a field to the saved function format, so it bumps the wire, cache and digest versions. To rebase, apply with `git am -3`, set each version to upstream's number plus one, then run the tests in the conflicting files and update the pinned values they print.

Patch `blood/0001` changes the compiler's intermediate and cache formats, so a patched compiler needs its own standard-library store. `scripts/build.sh` makes one and prints the `BLOOD_STD_STORE` line to use.

## Licence

The compiler patches modify Blood, which is MIT, copyright (c) 2026 Anomaly. [LICENSE](LICENSE) covers this folder. The rest of Blood Moon is MIT too, under [its own licence](../LICENSE).
