<p align="center">
  <img src="assets/blood_moon.png" alt="Blood Moon — Lua 5.5 VM in Blood" width="180" />
</p>

<h1 align="center">Blood Moon</h1>

**Blood Moon** is a memory-safe, register-based **Lua 5.5** bytecode compiler and virtual machine written in the [Blood](https://github.com/anomalyco/blood) programming language. It implements all **85 Lua 5.5 opcodes**, compiles to both a standalone native binary and a **freestanding zero-import browser WebAssembly module**, and replaces stop-the-world global GC with a **Two-Tier Zero-GC Arena + Incremental Generational Suspect Tracer** architecture.

---

## Highlights

- **Full Lua 5.5 ISA & Compiler**: all 85 opcodes, `ivABC` table hints, `global` / `global *` / `global<const>` declarations (`OP_ERRNNIL`), named varargs `...args` (`OP_GETVARG`), `<close>` variables, `goto` / `::label::`, stackful coroutines, weak tables, `__gc` finalizers, `debug.sethook`, and binary chunks (`string.dump` / `load`, including upstream `luac 5.5` LEB128 format).
- **Two-Tier Zero-GC Memory Model (`mem.*`)**: deterministic O(1) scoped arenas + compiler loop-local auto-`<close>`, backed by an incremental generational suspect tracer only for escaping cyclic graphs.
- **Structured Concurrency (`task.*`)**: `task.scope` with explicit `s:io_spawn` (cooperative coroutines) and `s:compute_spawn` (isolated sandboxed worker VMs).
- **Pre-Execution Static Auditing (`caps`)**: statically inspect every reachable prototype and nested closure in compiled bytecode to see which globals, libraries, and methods a script touches *before* running a single instruction.
- **Native + Zero-Import Browser Wasm**: single Blood codebase targeting macOS/Linux native (`--opt 3`) and freestanding `wasm32` (`--emit cdylib --opt z`, ~571 KB, zero JS host imports).

---

## Quick Start

### Build & Run (Native)

```bash
# Type-check & run all 30 Blood unit/e2e tests
blood check
blood test

# Build optimized native binary
blood build --opt 3 -o blood_moon

# Run a script, inline code, or interactive REPL
./blood_moon run examples/showcase.lua
./blood_moon -e 'print("hello from Blood Moon", _VERSION)'
./blood_moon repl
```

### Build Browser WebAssembly (Zero JS Imports)

```bash
blood build blood_moon.wasm --target wasm32 --emit cdylib --opt z -o blood_moon.wasm
```

Open `web/index.html` via any static HTTP server to run and disassemble Lua 5.5 directly in the browser.

---

## Zero-GC Memory Management (`mem`)

Blood Moon avoids global stop-the-world pauses by splitting heap objects into **two tiers** backed by generational, ABA-safe arena handles (`Handle { index, gen }`):

### Tier 0 — Deterministic Zero-GC (`mem.scope`, `<close>`, Auto-`<close>`)

Objects allocated in Tier 0 live in the `Scoped` tier, **never enter the tracer**, and are reclaimed deterministically with zero GC overhead:

1. **Scoped Arenas (`mem.scope`)**:
   ```lua
   local sum = mem.scope(function()
       local a = { 10, 20, 30 }
       local b = { x = a[1] + a[2], y = a[3] }
       return b.x + b.y -- primitive survives; `a` and `b` are freed in O(1) on exit
   end)
   ```
   When `mem.scope` exits, the VM rolls back every `Scoped` allocation created inside that scope in O(1) without scanning the heap.

2. **Loop-Local Auto-`<close>` Escape Analysis**:
   At compile time (`src/compiler/ast.blood` + `codegen.blood`), the compiler analyzes local variables declared inside loops. If a loop-local table or closure does not escape the iteration, the compiler automatically attaches deterministic close/release semantics so temporary per-iteration tables are freed immediately on each iteration without ever waking the tracer.

3. **Explicit `<close>` Variables**:
   Standard Lua 5.4/5.5 `<close>` variables run `__close` metamethods in strict LIFO order on scope exit or error unwind, and immediately release `Scoped` handles.

### Tier 1 — Incremental Generational Suspect Tracer

Only objects that escape Tier 0 (e.g., long-lived globals, closures captured across scopes, or cyclic OOP tables like `Dog.__index = Dog`) enter Tier 1 (`YoungSuspect` → `Old`):

- **Deduplicated Write Barrier**: container mutations (`SETTABLE`, `SETFIELD`, `SETI`, `SETTABUP`, `SETUPVAL`) record `Old`/`Pinned`/`Scoped` → `YoungSuspect` edges into a deduplicated `remembered_set`. Reads, moves, and calls have zero barrier cost.
- **Adaptive Minor Threshold**: starts at 512 young suspects and doubles dynamically (up to 65,536) when survival rate is high, keeping table-heavy workloads linear.
- **Explicit Control & Telemetry**:
  ```lua
  local freed = mem.collect()     -- run major cycle (YoungSuspect + Old; skips Scoped/Pinned)
  local st = mem.stats()          -- { minor_cycles, major_cycles, total_reclaimed, ... }
  ```

---

## Structured Concurrency & Memory Isolation (`task`)

Blood Moon exposes structured concurrency via `task.scope`, separating **cooperative I/O** from **isolated parallel compute** so users control memory and isolation overhead explicitly:

```lua
local result = task.scope(function(s)
    -- Cooperative stackful coroutine on the same VM heap (lightweight, shared state)
    local io_job = s:io_spawn(function()
        task.yield()
        return "fetched"
    end)

    -- Isolated sandboxed worker VM (zero shared mutable state; values marshaled across)
    local cpu_job = s:compute_spawn(function(n)
        local sum = 0
        for i = 1, n do sum = sum + i end
        return sum
    end, 100000)

    return io_job:await(), cpu_job:await()
end)
```

| Primitive | Execution Model | Memory & GC Behavior |
| :--- | :--- | :--- |
| `s:io_spawn(fn, ...)` | Cooperative stackful coroutine on the parent VM | Zero VM spawn overhead; shares parent heap and `mem` arenas |
| `s:compute_spawn(fn, ...)` | Fresh sandboxed worker `Vm` (`StdlibConfig.sandbox()`) | Complete memory isolation; worker heap is dropped wholesale on completion (zero cross-thread GC coordination) |
| `h:await()` / `h:cancel()` | Await result or cancel a spawned task | Guaranteed cleanup when `task.scope` exits (LIFO cancellation on error or early return) |
| `task.race(h1, h2, ...)` | Returns first completed handle | Remaining tasks can be cancelled deterministically |

---

## Lua 5.5 Conformance Test Suite

Blood Moon ships with two layers of automated verification:

1. **Blood Unit & End-to-End Suite (`blood test` — 30 tests)**:
   Verifies ISA encoding/decoding, binary chunk serialization, generational handle ABA safety, Tier 0 rollback, Tier 1 cycle collection, write barriers, `StdlibConfig` sandboxing, static capability auditing, coroutines, `task.scope`, and `ToLua`/`FromLua` host bindings.
2. **Lua 5.5 Conformance Suite ([`tests/lua55_conformance.lua`](tests/lua55_conformance.lua) — 77 checks)**:
   Exercises end-to-end Lua 5.5 semantics across the entire language and standard library:
   - Lua 5.5 `global`, `global *`, `global<const>`, named varargs (`...args`), `table.create`
   - Numeric/generic `for`, `goto`/`::label::`, `<close>` LIFO unwinding, closures & upvalues
   - Metamethods (`__index`, `__newindex`, `__call`, `__len`, `__eq`, `__lt`, `__concat`, `__tostring`, `__close`, `__gc`, weak `__mode`)
   - Coroutines (`create`, `resume`, `yield`, `wrap`, `isyieldable`, `close`, cross-coroutine upvalues)
   - Full pattern engine (`%bxy`, `%f[set]`, captures, `gsub`/`gmatch`), `string.format`, `string.pack`/`unpack`/`packsize`, `string.dump` / `load`
   - `math.*`, `table.*`, `utf8.*`, `os.*`, `io.*`, `package.*`/`require`, `debug.sethook` (call/return/line/count)

Run the full conformance suite:

```bash
./blood_moon run tests/lua55_conformance.lua
# ALL LUA 5.5 CONFORMANCE CHECKS PASSED: 77
```

---

## Auditing Lua Code with Blood Moon

Before executing untrusted or plugin Lua scripts, Blood Moon lets you **statically audit compiled bytecode** and **enforce capability sandboxes**:

### 1. CLI Capability Inspection (`caps`)

```bash
./blood_moon caps untrusted_plugin.lua
```

`caps` compiles the script into Lua 5.5 bytecode **without executing it**, then walks **every prototype** (top-level chunk + every nested closure and callback) via `inspect_capabilities` (`src/isa/verify.blood`):

- Reports every `_ENV` global symbol read or written (`OP_GETTABUP` / `OP_SETTABUP`) — even when hidden inside deeply nested helper functions or callbacks.
- Reports every method name invoked (`OP_SELF`).
- Flags **`uses_dynamic_env`** if the script touches `_G`, `_ENV`, or `load` (which could construct dynamic lookups at runtime).

### 2. Disassembly Inspection (`disasm`)

```bash
./blood_moon disasm untrusted_plugin.lua
```

Prints the full Lua 5.5 instruction listing, constants, and upvalue table for every prototype.

### 3. Pre-Execution Policy Verification & Sandboxed Execution

From Blood host code, pair `verify_capabilities` with `StdlibConfig` presets (`full`, `sandbox`, `embedded`) or use the CLI `--sandbox` flag:

```bash
# Run with OS, IO, debug, and compute-spawn disabled
./blood_moon run --sandbox untrusted_plugin.lua
./blood_moon repl --sandbox
```

In `--sandbox` mode, restricted modules (`os`, `io`, `debug`, `package.loadlib`, `dofile`/`loadfile`) are never registered into `_ENV` at all, so even dynamic `_G["os"]` lookups resolve to `nil`.

---

## Project Layout

```text
blood_moon/
├── package.blood              # Package manifest & Wasm FFI exports
├── main.blood                 # CLI entry point (run, disasm, caps, -e, repl)
├── assets/
│   └── blood_moon.png         # Project emblem
├── src/
│   ├── isa/                   # 85 opcodes, ivABC codec, disasm, binary chunks, verifier
│   ├── mem/                   # Generational arena & Tier 1 suspect tracer
│   ├── runtime/               # Value, Table, Closure, StringPool, UserData
│   ├── compiler/              # Lexer, AST (auto-<close>), Parser, Codegen
│   ├── vm/                    # Dispatch loop, coroutines, task, stdlib, convert
│   ├── cli/                   # REPL & script runner
│   └── wasm.blood             # Freestanding browser Wasm entry points
├── tests/
│   └── lua55_conformance.lua  # 77-check Lua 5.5 conformance suite
├── examples/
│   └── showcase.lua           # Feature showcase
└── web/
    └── index.html             # Browser Wasm demo
```

---

## Performance

Blood Moon achieves **~4.3x–5.5x of official PUC-Rio C Lua 5.5.0 (`-O2`)** across loops, recursion, and heavy table allocation while maintaining 100% memory safety and zero-GC scoped arenas.

Read the full benchmark methodology, optimization breakdown, and C Lua 5.5.0 / LuaJIT comparisons in **[PERFORMANCE.md](PERFORMANCE.md)**.
