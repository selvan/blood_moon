# Blood Moon Performance

Head-to-head benchmarks comparing **Blood Moon** (`--opt 3 --lto thin`, native arm64) against **official PUC-Rio C Lua 5.5.0** (`gcc -O2`).

All timings are **median wall-clock milliseconds across 7 runs** (including cold process startup) on Apple Silicon (macOS arm64).

---

## Summary vs. Official C Lua 5.5.0 (`-O2`)

| Benchmark | C Lua 5.5.0 (`-O2`) | Blood Moon (`--opt 3 --lto thin`) | Ratio (Blood / C) |
| :--- | ---: | ---: | ---: |
| **Micro: 20k tables alloc + rw** | 3.28 ms | **5.32 ms** | **1.62x** |
| **Micro: 500k integer loop** | 3.35 ms | **12.02 ms** | **3.59x** |
| **Micro: `fib(25)` recursion** | 4.29 ms | **17.13 ms** | **3.99x** |
| **Shared compute bench** (200k loop + `fib(25)` + 5k tables) | 4.75 ms | **21.36 ms** | **4.50x** |
| **Micro: `pairs` over 5k string keys** | 3.14 ms | **10.95 ms** | **3.48x** |

---

## Key Optimizations Applied

1. **Hoisted Dispatch State & Raw Opcode Matching (`vm.blood`)**:
   - Inner `execute_loop` hoists `pid`, `pid_u`, `base`, `pc`, `code_len`, and `has_hook` into locals (mirroring C Lua's `savepc` pattern), flushing `pc` back only around calls, returns, hooks, and metamethods.
   - Dispatches directly on raw `u32` opcodes (`inst & 0x7F`) instead of `Option<OpCode>`.
   - Uses direct `vm.stack[base + r]` register access inside validated frames.
2. **Wrapping Integer Math (`@overflow(wrap)`) (`vm.blood`)**:
   - Removes release-mode integer overflow trap branches in `execute_loop` and `try_arith`, matching Lua 5.5 two's-complement wrapping semantics.
3. **Pre-Interned Metamethod Names (`vm.tm_handles`)**:
   - Interns all 26 `__*` tag method names once at `Vm.new`, eliminating string-pool hash lookups on every metamethod check.
4. **Single-Map Table Hash Part (`table.blood`)**:
   - Merged `hash` and `hash_keys` into a single `Map<ValueKey, HashEntry>`, halving hash operations and removing a second `Map` allocation per table.
5. **Earlier Foundation Wins**:
   - O(1) in-place table mutation (`std.mem.replace` + `move` instead of `Table.clone()`).
   - Zero-allocation `OP_CALL`, `OP_RETURN0`, and `OP_RETURN1` stack fast paths.
   - Deduplicated remembered set, O(young) `__gc` scan, and adaptive `minor_threshold` scaling.
   - Pre-interned constant pool (`vm.proto_consts`) and lazy `lines[pc]` lookup.

---

## Why C Lua 5.5 Is Still Faster on Dispatch-Bound Workloads

PUC-Rio C Lua 5.5 (`lvm.c`, `lobject.h`, `ltable.c`) trades memory safety for bare-metal C tricks:

1. **Computed-goto dispatch (`goto *disptab[op]`)**: gives the CPU a distinct indirect branch predictor slot per opcode, whereas Blood uses a structured `match` loop.
2. **Raw register-pinned C pointers (`pc`, `base`, `k`)**: `*pc++` and `base[a]` compile to single loads with zero bounds checks.
3. **Direct heap pointers (`Table *`, `LClosure *`)**: Blood Moon routes container access through ABA-safe generational arena handles (`Handle { index, gen }`) to guarantee memory safety and O(1) Tier 0 arena rollback.
4. **Custom single-allocation open-addressing hash table**: C Lua's `Table` uses a flat Brent-variation node array instead of a generic hash map; `Table.next_entry` still scans `keys_view()` linearly on `pairs`.

---

## Reproducing the Benchmarks

```bash
# Build Blood Moon native binary
blood build --opt 3 --lto thin -o bloodmoon

# Run the 77-check conformance suite
./bloodmoon run tests/lua55_conformance.lua

# Compare against C Lua 5.5.0 (after building lua-5.5.0 from lua.org/ftp)
time ./bloodmoon run /tmp/lua_bench_shared.lua
time /tmp/lua-5.5.0/src/lua /tmp/lua_bench_shared.lua
```
