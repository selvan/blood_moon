# Blood Moon Performance

Head-to-head benchmarks comparing **Blood Moon** (`--opt 3`, native arm64) against **official PUC-Rio C Lua 5.5.0** (`gcc -O2`), **LuaJIT `-joff`** (hand-written ARM64 assembly interpreter), and **LuaJIT** (tracing JIT).

All timings are **median wall-clock milliseconds across 7 runs** (including cold process startup) on Apple Silicon (macOS arm64).

---

## Summary vs. Official C Lua 5.5.0 (`-O2`)

| Benchmark | C Lua 5.5.0 (`-O2`) | Blood Moon (`--opt 3`) | Ratio (Blood / C) | LuaJIT `-joff` | LuaJIT (JIT) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **Micro: `fib(25)` recursion** | 4.69 ms | **19.98 ms** | **4.26x** | 3.78 ms | 2.88 ms |
| **Micro: 500k integer loop** | 4.60 ms | **20.34 ms** | **4.42x** | 4.63 ms | 3.61 ms |
| **Micro: 20k tables alloc + rw** | 4.32 ms | **21.57 ms** | **4.99x** | 3.43 ms | 3.49 ms |
| **Shared compute bench** (200k loop + `fib(25)` + 5k tables) | 5.83 ms | **31.78 ms** | **5.45x** | 5.31 ms | 3.87 ms |
| **Conformance suite (77 checks)** | — | **3.63 ms** | — | — | — |

---

## Optimization Journey

Starting from the first complete 85-opcode build (`--opt 3`), targeted VM and tracer optimizations delivered up to **18x speedups** while keeping 100% memory safety:

| Benchmark | Initial (`--opt 3`) | After Optimizations | Speedup |
| :--- | ---: | ---: | ---: |
| **Micro: 20k tables alloc + rw** | 389.09 ms | **21.57 ms** | **18.0x** |
| **Conformance suite (77 checks)** | 9.50 ms | **3.63 ms** | **2.6x** |
| **Shared compute bench** | 73.50 ms | **31.78 ms** | **2.31x** |
| **Micro: 500k integer loop** | 24.58 ms | **20.34 ms** | **1.21x** |
| **Micro: `fib(25)` recursion** | 23.27 ms | **19.98 ms** | **1.16x** |

### Key Optimizations Applied

1. **O(1) In-Place Table Mutation (`vm.blood`)**:
   Replaced `Table.clone()` + `replace` in `table_raw_set` and `table_set_metatable` with `std.mem.replace` + `move`, eliminating O(N²) copying on table writes.
2. **Zero-Allocation Call & Return Fast Paths (`vm.blood`)**:
   Added `push_closure_frame_from_stack`, `finish_frame_zero`, and `finish_frame_one` so `OP_CALL`, `OP_RETURN0`, and `OP_RETURN1` pass arguments and returns directly on `vm.stack` without temporary `Vec<Value>` allocations.
3. **Deduplicated Remembered Set & Adaptive Minor GC (`tracer.blood`, `vm.blood`)**:
   - Deduplicated `remembered_set` in `write_barrier` so an old parent table mutated N times per cycle is traced once instead of N times.
   - Changed `__gc` finalizer scanning in `tracer_collect_minor` from O(total heap) to O(young suspects).
   - Added adaptive `minor_threshold` scaling (`512` → up to `65,536` when ≥50% survive), cutting the 20k-table benchmark from **389 ms → 21.5 ms**.
4. **Pre-Interned Constant Pool (`vm.proto_consts`)**:
   Converted `Proto.consts` into `Vec<Value>` once at `add_proto` / binary load time, removing per-instruction string cloning and hash interning on `OP_LOADK`, `OP_GETFIELD`, `OP_SETFIELD`, and `OP_MODK`.
5. **Dispatch Loop Fast Paths (`vm.blood`)**:
   - No-metatable fast path in `table_set_val` (skips redundant `table_raw_get` + `get_metamethod` on plain tables).
   - Lazy `lines[pc]` lookup (computed only when hooks or errors fire).
   - Inline integer fast paths for `AddI`, `Add`/`Sub`/`Mul`, `AddK`/`SubK`/`MulK`/`ModK`, and `ForLoop`, plus raw `(inst & 0x7F)` companion `MmBin*` checks.

---

## Why C Lua 5.5 Is Still ~4.3x–5.5x Faster

PUC-Rio C Lua 5.5 (`lvm.c`, `lobject.h`, `ltable.c`) trades memory safety for bare-metal C tricks:

1. **Computed-goto dispatch (`goto *disptab[op]`)**: gives the CPU a distinct indirect branch predictor slot per opcode, whereas Blood uses a structured `match` loop.
2. **Raw register-pinned C pointers (`pc`, `base`, `k`)**: `*pc++` and `base[a]` compile to single loads with zero bounds checks.
3. **Direct heap pointers (`Table *`, `LClosure *`)**: Blood Moon routes container access through ABA-safe generational arena handles (`Handle { index, gen }`) to guarantee memory safety and O(1) Tier 0 arena rollback.
4. **Custom single-allocation open-addressing hash table**: C Lua's `Table` uses a bespoke Brent-variation hash array instead of generic hash maps.

---

## Reproducing the Benchmarks

```bash
# Build Blood Moon native binary
blood build --opt 3 -o blood_moon

# Run the 77-check conformance suite
./blood_moon run tests/lua55_conformance.lua

# Compare against C Lua 5.5.0 (after building lua-5.5.0 from lua.org/ftp)
time ./blood_moon run /tmp/lua_bench_shared.lua
time /tmp/lua-5.5.0/src/lua /tmp/lua_bench_shared.lua
```
