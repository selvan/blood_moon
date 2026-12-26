<p align="center">
  <img src="assets/blood_moon.png" alt="Blood Moon — Lua 5.5 VM in Blood" width="180" />
</p>

<h1 align="center">Blood Moon</h1>

**Blood Moon** combines five traits that rarely exist together in a scripting engine: **Lua 5.5 semantics**, **deterministic zero-GC arenas (`mem.scope` / auto-`<close>`)**, **structured concurrency (`task.scope` with `io_spawn` & isolated `compute_spawn`)**, **pre-execution bytecode capability auditing (`caps`) + sandboxing**, and **native + zero-import browser Wasm** from one memory-safe [Blood](https://github.com/anomalyco/blood) codebase. That unlocks several strong real-world use cases:

---

## Use Cases

- **Game Engines & Real-Time Interactive Apps**: wrap per-frame updates in `mem.scope(...)` with `<close>` and compiler loop-local auto-`<close>` so per-tick temporary tables, sprite batches, draw descriptors, and transient texture/GPU handles are released deterministically in O(1) inside tight 60–120 FPS game loops—eliminating GC stutter and VRAM/handle lag.
- **Safe Plugin & Extension Systems**: audit untrusted plugins before execution with `caps` / `verify_capabilities`, restrict APIs with `StdlibConfig.sandbox()` or `StdlibConfig.embedded()`, and expose typed host functions via `ToLua` / `FromLua`.
- **Browser-Side Scripting & Edge Workers**: deploy `blood_moon.wasm` (~571 KB, zero JS host imports) directly via `WebAssembly.instantiate` for client-side playgrounds, rule builders, and edge transforms.
- **Multi-Tenant Rules, Webhooks & Automation**: run untrusted user compute inside isolated `s:compute_spawn` worker VMs (heap dropped wholesale on exit) and orchestrate cooperative I/O with `s:io_spawn` and `task.race`.
- **Dynamic / REPL-Driven UI & Live Configuration**: iterate on UI layouts, shaders, or app configs at runtime using ~3 ms startup, interactive `repl`, and dynamic host bindings.
- **Memory-Safe Scripting for Blood Applications**: native Blood-first Lua 5.5 scripting without C FFI impedance mismatch or raw-pointer UB.

---

## Highlights

- **Full Lua 5.5 ISA & Compiler**: all 85 opcodes, `ivABC` table hints, `global` / `global *` / `global<const>` declarations (`OP_ERRNNIL`), named varargs `...args` (`OP_GETVARG`), `<close>` variables, `goto` / `::label::`, stackful coroutines, weak tables, `__gc` finalizers, `debug.sethook`, and binary chunks (`string.dump` / `load`, including upstream `luac 5.5` LEB128 format).
- **Two-Tier Zero-GC Memory Model (`mem.*`)**: deterministic O(1) scoped arenas + compiler loop-local auto-`<close>`, backed by an incremental generational suspect tracer only for escaping cyclic graphs.
- **Structured Concurrency (`task.*`)**: `task.scope` with explicit `s:io_spawn` (cooperative coroutines) and `s:compute_spawn` (isolated sandboxed worker VMs).
- **Pre-Execution Static Auditing (`caps`)**: statically inspect every reachable prototype and nested closure in compiled bytecode to see which globals, libraries, and methods a script touches *before* running a single instruction.
- **Type-Safe Blood Host Bindings (`ToLua` / `FromLua`)**: expose Blood functions and pinned module tables directly to Lua via `vm.register_fn`, `vm.register_module_fn`, `vm.arg<T>`, and `vm.ret` — no manual C-style stack push/pop boilerplate.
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

### Embedded in Blood

```blood
pub fn main() fails { blood_moon.vm.VmError, blood_moon.compiler.CompileError } {
    let vm = blood_moon.vm.Vm.new(blood_moon.vm.StdlibConfig.embedded())?
    let pid = blood_moon.compiler.compile_chunk(mut vm, "print('Hello, World!')", "hello")?
    let _ = vm.run_proto(pid)?
}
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

## Exposing Blood Functions & Modules to Lua

Blood Moon provides direct, type-safe host bindings via `vm.register_fn`, `vm.register_module_fn`, and the `ToLua` / `FromLua` traits (`src/vm/convert.blood`) — no C-style manual stack push/pop boilerplate required:

### 1. Register Global Functions & Modules from Blood

```blood
priv fn lua_greet(mut vm: blood_moon.vm.Vm, args: Vec<blood_moon.runtime.Value>) -> Result<Vec<blood_moon.runtime.Value>, blood_moon.vm.VmError> {
    let who: str = try vm.arg<str>(args, 0) catch { e => return .Err(e) }
    vm.ret("hello, $who!")
}

priv fn lua_add_vec(mut vm: blood_moon.vm.Vm, args: Vec<blood_moon.runtime.Value>) -> Result<Vec<blood_moon.runtime.Value>, blood_moon.vm.VmError> {
    let x: f64 = try vm.arg<f64>(args, 0) catch { e => return .Err(e) }
    let y: f64 = try vm.arg<f64>(args, 1) catch { e => return .Err(e) }
    vm.ret(x + y)
}

pub fn run_embedded() fails { blood_moon.vm.VmError, blood_moon.compiler.CompileError } {
    let vm = blood_moon.vm.Vm.new(blood_moon.vm.StdlibConfig.embedded())?

    // Expose as a global Lua function: `greet("world")`
    vm.register_fn("greet", lua_greet)?

    // Expose inside a Lua module table: `engine.add(1.5, 2.5)`
    // (automatically creates the pinned `engine` table in `_ENV` on first registration)
    vm.register_module_fn("engine", "add", lua_add_vec)?

    // Optionally expose pure-Lua modules for `require("utils")`
    vm.add_module_source("utils.lua", "return { double = function(n) return n * 2 end }")

    let pid = blood_moon.compiler.compile_chunk(mut vm, """
        local utils = require("utils")
        print(greet("Blood Moon"))
        return utils.double(engine.add(10, 11))
    """, "host_demo")?
    let res = vm.run_proto(pid)?
}
```

### 2. Supported Conversions (`ToLua` / `FromLua`)

Built-in trait implementations cover `i64`, `f64`, `bool`, `str`, `Option<T>` (`None` ↔ `nil`), and raw `Value` (`vm.to_lua(x)?`, `vm.from_lua<T>(v)?`, `vm.arg<T>(args, idx)?`, `vm.ret(x)`). You can implement `ToLua` / `FromLua` for your own Blood structs to marshal custom host types directly across the Lua boundary.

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

### 3. Pre-Execution Policy Verification & Runtime / Sandbox Controls

You have fine-grained control over **which libraries**, **whether `compute_spawn` worker VMs are allowed**, **how many workers a scope may spawn**, and **what libraries those workers receive** — both from the CLI and from Blood host code:

#### CLI Runtime Controls

```bash
# Preset-based sandboxing (no os, io, debug, load, mem, or compute_spawn workers)
./blood_moon run --sandbox untrusted_plugin.lua
./blood_moon repl --preset embedded --workers 2

# Fine-grained library allow / deny on top of any preset
./blood_moon run --deny os,io,debug --workers 2 script.lua
./blood_moon run --sandbox --allow mem,console plugin.lua

# Strict whitelist: enable ONLY the listed libraries
./blood_moon run --libs base,math,string,table,task --workers 1 rule.lua

# Control compute worker count and worker library policy (sandbox | embedded | inherit)
./blood_moon run --workers 0 script.lua                      # disable compute_spawn
./blood_moon run --workers 4 --worker-libs embedded job.lua  # allow up to 4 embedded workers
```

#### Blood Host API (`StdlibConfig`)

```blood
let cfg = blood_moon.vm.StdlibConfig.sandbox()
cfg.set_lib("mem", true)        // selectively enable Zero-GC arenas
cfg.set_lib("compute", true)    // allow s:compute_spawn
cfg.max_workers = 2             // cap compute workers per task.scope (0 = disabled)
cfg.worker_preset = 0           // 0 = sandbox, 1 = embedded, 2 = inherit parent

let vm = blood_moon.vm.Vm.new(cfg)?
```

#### Preset Comparison (`full` vs. `embedded` vs. `sandbox`)

| Capability | `full` | `embedded` | `sandbox` |
| :--- | :---: | :---: | :---: |
| **Core** (`base`, `math`, `string`, `table`, `utf8`, `coroutine`, `package`, `task` I/O) | Yes | Yes | Yes |
| **Metatables & raw ops** (`meta`: `setmetatable`, `rawget`, `rawset`) | Yes | Yes | **No** |
| **Dynamic code loading** (`load`, `loadfile`, `dofile`) | Yes | Yes | **No** |
| **Zero-GC Arena API** (`mem.scope`, `mem.collect`, `mem.stats`) | Yes | Yes | **No** |
| **Console output** (`console`: `print`) | Yes | Yes | **No** |
| **Compute workers** (`s:compute_spawn`) | Yes (`max_workers = 4`) | Yes (`max_workers = 2`) | **No** (`max_workers = 0`) |
| **Host OS / Filesystem / Debug** (`os`, `io`, `debug`) | Yes | **No** | **No** |
| **Native C shared libs** (`package.loadlib`) | **No** *(opt-in)* | **No** | **No** |

- **`full`**: Standalone CLI scripting, local developer tools, and conformance tests where scripts are trusted and need `io`, `os`, and `debug`.
- **`embedded`**: Scripting inside a host app or game engine — keeps full Lua power (`meta`, `load`, `mem.scope`, `print`, up to 2 compute workers) while blocking direct host filesystem, OS, and debug access.
- **`sandbox`**: Untrusted user plugins, multi-tenant rules, and spawned compute workers — strips `io`, `os`, `debug`, `load`, `meta`, `mem`, `print`, and `compute_spawn`, leaving pure deterministic computation and cooperative `io_spawn` tasks.

#### Customizing Presets for Your Use Case

Every preset is just a starting point—you can start from `full`, `embedded`, `sandbox`, or `none` (`--libs`) and mix-and-match individual libraries, worker limits, and worker library policies to match your exact threat model:

- **Game engine per-frame scripts** (Zero-GC arenas + metatables + `print`, no OS/IO, up to 2 compute workers):
  ```bash
  ./blood_moon run --preset embedded --deny load --workers 2 game_loop.lua
  ```
- **Multi-tenant SaaS rules engine** (strict whitelist, 1 sandboxed worker, no dynamic `load` or `meta`):
  ```bash
  ./blood_moon run --libs base,math,string,table,task --workers 1 --worker-libs sandbox rule.lua
  ```
- **Untrusted plugin with Zero-GC arenas & logging** (start from `sandbox`, opt in `mem` and `console`):
  ```blood
  let cfg = blood_moon.vm.StdlibConfig.sandbox()
  cfg.set_lib("mem", true)        // allow deterministic mem.scope(...)
  cfg.set_lib("console", true)    // capture print() into vm.output
  cfg.max_workers = 0             // keep compute_spawn disabled
  let vm = blood_moon.vm.Vm.new(cfg)?
  ```
- **Trusted internal ETL / batch jobs** (full stdlib, 8 workers that inherit parent libraries):
  ```bash
  ./blood_moon run --preset full --workers 8 --worker-libs inherit pipeline.lua
  ```

Disabled libraries are never registered into `_ENV` at all, so even dynamic `_G["os"]` lookups resolve to `nil`, and spawned compute workers always have nested `compute_spawn` disabled to prevent fork bombs.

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
