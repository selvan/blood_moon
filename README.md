<p align="center">
  <img src="assets/bloodmoon.png" alt="Blood Moon — Lua 5.5 VM in Blood" width="180" />
</p>

<h1 align="center">Blood Moon</h1>

**Blood Moon** combines five traits that rarely exist together in a scripting engine: **Lua 5.5 semantics**, **deterministic zero-GC arenas (`mem.scope` / auto-`<close>`)**, **structured concurrency (`task.scope` with `s:spawn` & isolated `{ kind = "compute" }` workers)**, **checks for dangerous code before it runs (`check`) + sandboxing**, and **native + zero-import browser Wasm** from one memory-safe [Blood](https://github.com/anomalyco/blood) codebase. That unlocks several strong real-world use cases:

---

## Use Cases

- **Game Engines & Real-Time Interactive Apps**: wrap per-frame updates in `mem.scope(...)` with `<close>` and compiler loop-local auto-`<close>` so per-tick temporary tables, sprite batches, draw descriptors, and transient texture/GPU handles are released deterministically in O(1) inside tight 60–120 FPS game loops—eliminating GC stutter and VRAM/handle lag.
- **Safe Plugin & Extension Systems**: find dangerous code in untrusted plugins before they run with [`check`](#1-dangerous-code-check), restrict APIs with `StdlibConfig.sandbox()` or `StdlibConfig.embedded()`, and expose typed host functions via `ToLua` / `FromLua`.
- **Browser-Side Scripting & Edge Workers**: deploy `bloodmoon.wasm` (~805 KB, zero JS host imports) directly via `WebAssembly.instantiate` for client-side playgrounds, rule builders, and edge transforms.
- **Multi-Tenant Rules, Webhooks & Automation**: run untrusted user compute inside isolated `s:spawn({ kind = "compute" }, ...)` worker VMs (heap dropped wholesale on exit) and orchestrate cooperative I/O with `s:spawn` and `task.race`.
- **Dynamic / REPL-Driven UI & Live Configuration**: iterate on UI layouts, shaders, or app configs at runtime using ~2 ms startup, interactive `repl`, and dynamic host bindings.
- **Memory-Safe Scripting for Blood Applications**: native Blood-first Lua 5.5 scripting without C FFI impedance mismatch or raw-pointer UB.

---

## Highlights

- **Full Lua 5.5 ISA & Compiler**: all 85 opcodes, `ivABC` table hints, `global` / `global *` / `global<const>` declarations (`OP_ERRNNIL`), named varargs `...args` (`OP_GETVARG`), `<close>` variables, `goto` / `::label::`, stackful coroutines, weak tables, `__gc` finalizers, `debug.sethook`, and binary chunks (`string.dump` / `load`, including upstream `luac 5.5` LEB128 format).
- **Two-Tier Zero-GC Memory Model (`mem.*`)**: deterministic O(1) scoped arenas + compiler loop-local auto-`<close>`, backed by an incremental generational suspect tracer only for escaping cyclic graphs.
- **Structured Concurrency (`task.*`)**: `task.scope` with explicit `s:spawn` (cooperative coroutines) and `s:spawn({ kind = "compute" }, ...)` (isolated sandboxed worker VMs on other threads).
- **Finds dangerous code (`check`)**: in Lua source and in C Lua 5.5 bytecode, without running it, also when it is disguised. Finds broken bytecode, too. See [Checking Lua Code](#checking-lua-code).
- **Linter with fixes (`lint --fix`)**: finds tables and functions that Lua source creates again and again, and rewrites the lines so that it doesn't. See [below](#2-less-garbage-in-lua-source-lint).
- **Blood packages with `require`**: `require("blood/physics")` in a script is enough. [A tool](tools/moonbind/README.md) writes the wrappers and builds one program.
- **Lua functions in Blood**: `rules.hit(mut lua, ann, 30)` calls a function of `rules.lua`. With `---@param` comments, Blood checks the types when it compiles. Such a script can use Blood packages, too, and files or the network only if you allow it. See [Calling Lua Functions from Blood](#calling-lua-functions-from-blood).
- **Type-Safe Blood Host Bindings (`ToLua` / `FromLua`)**: in your own Blood program, expose Blood functions and pinned module tables directly to Lua via `vm.register_fn`, `vm.register_module_fn`, `vm.arg<T>`, and `vm.ret` — no manual C-style stack push/pop boilerplate.
- **Native + Zero-Import Browser Wasm**: single Blood codebase targeting macOS/Linux native (`--opt 3`) and freestanding `wasm32` (`--emit cdylib --opt z`, ~805 KB, zero JS host imports).

---

## Quick Start

### Build & Run (Native)

```bash
# Type-check & run all 120 Blood unit/e2e tests
blood check
blood test

# Build optimized native binary
blood build --opt 3 -o bloodmoon

# Run a script, inline code, or interactive REPL
./bloodmoon run examples/showcase.lua
./bloodmoon -e 'print("hello from Blood Moon", _VERSION)'
./bloodmoon repl
```

### Embedded in Blood

```blood
pub fn main() fails { bloodmoon.vm.VmError, bloodmoon.compiler.CompileError } {
    let vm = bloodmoon.vm.Vm.new(bloodmoon.vm.StdlibConfig.embedded())?
    let pid = bloodmoon.compiler.compile_chunk(mut vm, "print('Hello, World!')", "hello")?
    let _ = vm.run_proto(pid)?
}
```

### Build Browser WebAssembly (Zero JS Imports)

```bash
blood build bloodmoon.wasm --target wasm32 --emit cdylib --opt z -o bloodmoon.wasm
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
       return b.x + b.y -- primitive survives; `a` and `b` are freed on exit
   end)
   ```
   When `mem.scope` exits, the VM rolls back every `Scoped` allocation created inside that scope without scanning the heap. Numbers, strings and booleans can leave the scope. A table, function or array made inside is gone afterwards, also if it is returned or thrown with `error`. `tests/scopes.lua` tests this.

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

## Arrays and Matrices (`simd`)

`simd` calculates with whole arrays of numbers in one call, using the processor's SIMD instructions. Results go into arrays that exist already, so nothing is left for the collector:

```lua
local x, vx = simd.f32(10000), simd.f32(10000, 1.5)   -- size, start value
x:add_scaled(vx, dt):clamp(0, width)                  -- changes x and returns it

local points = simd.f32 { 1, 2, 3, 1,  4, 5, 6, 1 }   -- x, y, z, w of two points
local camera = simd.mat4():perspective(1, 16 / 9, 0.1, 100):translate(0, 0, -20)
points:transform(camera)
print(#points, points[1], points:sum())
```

One `add_scaled` call, compared with the same loop over a table (Blood Moon on an x86-64 server):

| Numbers | Lua loop | `simd.f32` | `simd.f64` |
| ---: | ---: | ---: | ---: |
| 10 | 0.5 µs | 0.1 µs | 0.1 µs |
| 100 | 4.6 µs | 0.15 µs | 0.2 µs |
| 1,000 | 47 µs | 0.56 µs | 1.0 µs |
| 10,000 | 420 µs | 4.4 µs | 8.4 µs |

| | |
| :--- | :--- |
| Create | `simd.f32(...)`, `simd.f64(...)`: a size with a start value, a table, or an array to copy |
| Change with an array or a number `b` | `add(b)`, `sub(b)`, `mul(b)`, `div(b)`, `min(b)`, `max(b)`, `add_scaled(b, k)`, `lerp(b, t)` |
| Change | `clamp(low, high)`, `neg()`, `abs()`, `sqrt()`, `floor()`, `fill(number)`, `copy(array)`, `transform(matrix)` |
| Read | `sum()`, `dot(array)`, `lowest()`, `highest()`, `#a`, `a[i]`, `ipairs(a)`, `to_table()` |
| Matrix, `simd.mat4(...)` | `identity()`, `mul(b)`, `mul(a, b)`, `translate(x, y, z)`, `rotate(angle, x, y, z)`, `scale(x, y, z)`, `invert()`, `perspective(angle, aspect, near, far)`, `ortho(left, right, bottom, top, near, far)`, `look_at(eye x, y, z, target x, y, z, up x, y, z)`, `copy(m)`, `m[i]` |

- Array functions take a last argument that limits them to the first numbers: `x:add(y, alive)`.
- Both arrays need the same type, and the same size unless there is a limit. Reading outside an array gives `nil`, writing there is an error.
- `f32` is faster and smaller but rounds: 0.1 reads back as 0.10000000149. `f64` is as exact as Lua's numbers.
- `sum` and `dot` add in a fixed order of their own, so their last digits can differ from a Lua loop.
- Reading or writing a single `a[i]` is slower than in a table. Use `simd` where one call does the work of a loop.
- Matrices are for column vectors and stored column after column: `m[13]`, `m[14]` and `m[15]` are the movement. `rotate` and the others apply before what `m` already does. Depth goes from -1 to 1, as in OpenGL. `invert` returns `nil` if there is no inverse.
- `mem.scope` frees arrays made inside it, `<close>` one array, and the collector the rest. Compute tasks get copies.
- C Lua doesn't have this library.

[`examples/particles.lua`](examples/particles.lua) moves 20,000 particles. `tests/simd.lua` compares every function with a plain loop.

---

## Structured Concurrency & Memory Isolation (`task`)

Blood Moon exposes structured concurrency via `task.scope`, separating **cooperative I/O** from **isolated parallel compute** so users control memory and isolation overhead explicitly:

```lua
local result = task.scope(function(s)
    -- Cooperative stackful coroutine on the same VM heap (lightweight, shared state)
    local io_job = s:spawn(function()
        task.yield()
        return "fetched"
    end)

    -- Isolated sandboxed worker VM on another thread (nothing shared; values are copied)
    local cpu_job = s:spawn({ kind = "compute" }, function(n)
        local sum = 0
        for i = 1, n do sum = sum + i end
        return sum
    end, 100000)

    return io_job:await(), cpu_job:await()
end)
```

| Primitive | Execution Model | Memory & GC Behavior |
| :--- | :--- | :--- |
| `s:spawn(fn, ...)` / `s:spawn({ kind = "io" }, fn, ...)` | Cooperative stackful coroutine on the parent VM | Zero VM spawn overhead; shares parent heap and `mem` arenas |
| `s:spawn({ kind = "compute" }, fn, ...)` | Fresh sandboxed worker `Vm` (`StdlibConfig.sandbox()`) on another thread | Complete memory isolation; worker heap is dropped wholesale on completion (zero cross-thread GC coordination) |
| `h:await()` / `h:cancel()` | Await result or cancel a spawned task | Guaranteed cleanup when `task.scope` exits (LIFO cancellation on error or early return) |
| `task.race({f1, f2, ...})` | Returns the results of the first function that ends | The others are closed, and their `<close>` variables with them |

Cooperative tasks start when something in their scope awaits, or at the end of the scope. A task that waits for a [host call](#4-calling-c-now-or-later) lets the others go on.

**Compute tasks** start at once and run in parallel. On 4 cores, four tasks of 0.4 s each take about 0.5 s together.

- A task gets copies: of its arguments, and of the local variables and functions that it uses from outside. Tables may be nested or lead back to themselves. Changes don't show outside, so return what you need.
- Coroutines, files, tables with a metatable and functions that aren't written in Lua can't be copied. The error names the value. Built-in functions such as `math.floor` can, if the task's libraries have them. Other globals of your program don't exist in the task.
- `h:cancel()`, an error in the scope and `os.exit` also stop an endless task. Only a single long built-in call has to end first.
- Starting a task and waiting for it takes about 50 µs, and copying large tables takes time too. Use them for work that takes longer than that.
- A scope can start 4 of them (`--workers`). There are never more threads for them than cores.
- In a browser, and in your own Blood program [without workers](#5-threads-for-compute-tasks), a task runs at once where it is started.

`tests/workers/run.py --bloodmoon ./bloodmoon` tests this.

---

## Exposing Blood Functions & Modules to Lua

For a script that uses Blood packages, `require` is all you write. Registering functions by hand is for Blood programs that run Lua themselves.

### 1. Use a Blood package with `require`

A script requires a Blood package by its name, and one command builds a program with both. For example, beside Blood Moon's folder you have a folder `mygame` with your script `game.lua` and a Blood package, here a copy of [`physics`](examples/moonbind/physics):

```text
mygame/
├── game.lua
└── physics/
    ├── package.blood
    └── physics.blood
```

```lua
-- mygame/game.lua
local physics = require("blood/physics")
local w = physics.World.new(10.0)
w:add(2.0)
w:step(0.1)
print(physics.distance(1.0, 4.0), w:height(0))
```

Build it, in Blood Moon's folder:

```bash
blood run moonbind.main -- build ../mygame/game.lua -o ../mygame/game
```

Run it:

```bash
../mygame/game
```

- `moonbind.main` is no file of yours, but the tool in [`tools/moonbind`](tools/moonbind/README.md) that writes the wrappers and builds the program.
- It looks for packages beside the script, and among Blood's own. `--path FOLDER` names another place. `blood/std/...` is Blood's `std`.
- Lua functions can be passed as closures. Functions that need files or the network are only there with `--allow fs,net`.
- Functions with lists or maps, generic ones and packages that run C code don't work yet. [The tool's README](tools/moonbind/README.md) has all the rules.

Register functions yourself, as shown below, if:

- your own Blood program runs Lua code that it gets only while it runs. For scripts that you have when you build it, see [Calling Lua Functions from Blood](#calling-lua-functions-from-blood).
- Lua has to reach something your program already has, such as a window or a game world.
- Lua has to call C, or needs values that the tool can't convert.

### 2. Register functions and modules in your own program

`vm.register_fn`, `vm.register_module_fn` and the `ToLua` / `FromLua` traits (`src/vm/convert.blood`) add typed functions, without a stack to push to and pop from as in C:

```blood
priv fn lua_greet(mut vm: bloodmoon.vm.Vm, args: Vec<bloodmoon.runtime.Value>) -> Result<Vec<bloodmoon.runtime.Value>, bloodmoon.vm.VmError> {
    let who: str = try vm.arg<str>(args, 0) catch { e => return .Err(e) }
    vm.ret("hello, $who!")
}

priv fn lua_add_vec(mut vm: bloodmoon.vm.Vm, args: Vec<bloodmoon.runtime.Value>) -> Result<Vec<bloodmoon.runtime.Value>, bloodmoon.vm.VmError> {
    let x: f64 = try vm.arg<f64>(args, 0) catch { e => return .Err(e) }
    let y: f64 = try vm.arg<f64>(args, 1) catch { e => return .Err(e) }
    vm.ret(x + y)
}

pub fn run_embedded() fails { bloodmoon.vm.VmError, bloodmoon.compiler.CompileError } {
    let vm = bloodmoon.vm.Vm.new(bloodmoon.vm.StdlibConfig.embedded())?

    // Expose as a global Lua function: `greet("world")`
    vm.register_fn("greet", lua_greet)?

    // Expose inside a Lua module table: `engine.add(1.5, 2.5)`
    // (automatically creates the pinned `engine` table in `_ENV` on first registration)
    vm.register_module_fn("engine", "add", lua_add_vec)?

    // Optionally expose pure-Lua modules for `require("utils")`
    vm.add_module_source("utils.lua", "return { double = function(n) return n * 2 end }")

    let pid = bloodmoon.compiler.compile_chunk(mut vm, """
        local utils = require("utils")
        print(greet("Blood Moon"))
        return utils.double(engine.add(10, 11))
    """, "host_demo")?
    let res = vm.run_proto(pid)?
}
```

### 3. Supported Conversions (`ToLua` / `FromLua`)

Built-in trait implementations cover `i64`, `f64`, `bool`, `str`, `Option<T>` (`None` ↔ `nil`), and raw `Value` (`vm.to_lua(x)?`, `vm.from_lua<T>(v)?`, `vm.arg<T>(args, idx)?`, `vm.ret(x)`). You can implement `ToLua` / `FromLua` for your own Blood structs to marshal custom host types directly across the Lua boundary.

### 4. Calling C, now or later

A function added with `register_fn` runs inside the VM, and the VM has no access to the machine, so it can't call C. A **host call** can: Lua waits, your program does the work and gives the answer, at once or many frames later.

```lua
engine.draw("player", x, y)            -- answered at once
local map = engine.load("map")         -- answered some frames later
```

```blood
vm.register_host_call("engine", "draw")?
vm.register_host_call("engine", "load")?
let job = vm.start_job(main_fn, [])?   // or start_main_job for a whole script

// In each frame:
for call in vm.run_jobs()? {
    match call.name {
        "engine.draw" => {
            Engine.draw(vm.arg<i64>(call.args, 1)?, vm.arg<i64>(call.args, 2)?) // your C function
            let _ = vm.answer(call.id, [])
        }
        _ => start_loading(call)       // for example on a thread. Call `vm.answer` when it is done
    }
}
```

- `run_jobs` runs each job until it ends, waits or yields, and returns the new calls. It never waits itself. After an answer, call it again to let Lua go on, in the same frame if you like.
- `answer_error` raises an error in Lua, which `pcall` catches. `job_result` tells how a job ended, and `cancel_job` ends it early.
- Only the job that called waits. In a `task.scope`, only the task does. Host calls also work inside `pcall`, metamethods, iterators and the script's own coroutines.
- They raise an error where Lua can't wait: outside a job, and in a `table.sort` comparison, a `string.gsub` function, a `__gc` method or a debug hook.
- Lua itself stays on one thread. A host call that is answered at once takes about 0.4 µs.

[`examples/host_calls`](examples/host_calls) is a complete program with a C file of its own. It loads two files and calculates on threads while a player keeps moving at 120 frames a second:

```bash
blood build game.main -o game
./game examples/host_calls/game.lua
```

There is no `lua.h` API: modules written in C for C Lua can't be loaded.

### 5. Threads for compute tasks

`run`, `-e` and `repl` have threads for `s:spawn({ kind = "compute" }, ...)`. In your own program you provide them, as the VM can't start any:

```blood
let tasks: std.sync.Channel<bloodmoon.vm.WorkerTask> = std.sync.Channel.new(0)
let results: std.sync.Channel<bloodmoon.vm.WorkerResult> = std.sync.Channel.new(0)
let done = results.sink()
vm.connect_workers(tasks.sink(), move results)
scope {
    let worker = fork { bloodmoon.vm.run_worker(tasks, done) }   // as many as you like
    // ... run Lua here ...
    vm.disconnect_workers()                                      // stops what still runs
    std.sync.Channel.close(tasks)
    std.tasks.Task.join_ok(move worker)
}
bloodmoon.vm.drop_tasks(move tasks)
std.sync.Sink.release(move done)
```

In a job, a task that isn't ready doesn't hold up your program: `run_jobs` returns, and a later call goes on with the result. If all jobs only wait for compute tasks, `vm.wait_for_worker()` waits until one ends. Outside a job, `await` waits itself. [`examples/host_calls`](examples/host_calls) shows this too.

---

## Calling Lua Functions from Blood

The other direction: keep rules, prices or settings in a Lua script, and call its functions from a Blood program like any other. [The same tool](tools/moonbind/README.md#lua-functions-in-blood) makes a Blood package of the script. Your program is in a folder of its own, here `myshop` beside Blood Moon's folder:

```lua
-- myshop/shop.lua
local json = require("blood/std/json")
local shop = {}

---@class Order
---@field item string
---@field count integer

---@param text string
---@return Order
function shop.read(text)
    local v = assert(json.Value.parse(text))
    return { item = v:get("item"):as_str(), count = v:get("count"):as_i64() }
end

return shop
```

```bash
blood run moonbind.main -- package ../myshop/shop.lua -o ../myshop/lua/shop
```

```blood
let lua = shop.new_lua()?
let order = shop.read(mut lua, "{\"item\": \"bread\", \"count\": 2}")?
std.sys.Stdio.eprintln("${order.count} ${order.item}")
```

- After a change in `shop.lua`, run the command again.
- **Types come from the comments**: `---@param`, `---@return` and `---@class` become Blood types, structs, lists and `Option`, and Blood checks each call when it compiles. Without comments, values are checked when the program runs. What Lua returns is always checked.
- **Errors** in Lua are failures in Blood, with file and line. The next call works as usual.
- **Blood packages** work in the script as [above](#1-use-a-blood-package-with-require). Such a package has a Lua of its own, made with its `new_lua()`. For all other scripts, it is `bloodmoon.bind.new_lua()`, and several can share one.
- **Files and the network** are there only with `--allow fs,net`, and only through Blood packages. All functions of the package then say so, such as `needs { std.sys.Fs }`, and Blood refuses a caller that doesn't.
- The command prints the lines to add to your `workspace.blood` and `package.blood`.
- Maps, methods, `...` and Blood closures for Lua functions don't work yet.

Two whole examples: [`rules`](examples/moonbind/rules) for a game, and [`orders`](examples/moonbind/orders) with `std.json`.

```bash
blood run orders_app.main
```

---

## Lua 5.5 Conformance Test Suite

Blood Moon ships with two layers of automated verification:

1. **Blood Unit & End-to-End Suite (`blood test` — 125 tests)**:
   Verifies ISA encoding/decoding, binary chunk serialization, generational handle ABA safety, Tier 0 rollback, Tier 1 cycle collection, write barriers, `StdlibConfig` sandboxing, checks for dangerous code, coroutines, `task.scope`, and `ToLua`/`FromLua` host bindings.
2. **Lua 5.5 Conformance Suite ([`tests/lua55_conformance.lua`](tests/lua55_conformance.lua) — 175 checks)**:
   Exercises end-to-end Lua 5.5 semantics across the entire language and standard library:
   - Lua 5.5 `global`, `global *`, `global<const>`, named varargs (`...args`), `table.create`
   - Numeric/generic `for`, `goto`/`::label::`, `<close>` LIFO unwinding, closures & upvalues
   - Metamethods (`__index`, `__newindex`, `__call`, `__len`, `__eq`, `__lt`, `__concat`, `__tostring`, `__close`, `__gc`, weak `__mode`)
   - Coroutines (`create`, `resume`, `yield`, `wrap`, `isyieldable`, `close`, cross-coroutine upvalues)
   - Full pattern engine (`%bxy`, `%f[set]`, captures, `gsub`/`gmatch`), `string.format`, `string.pack`/`unpack`/`packsize`, `string.dump` / `load`
   - `math.*`, `table.*`, `utf8.*`, `os.*`, `io.*`, `package.*`/`require`, `debug.*` (`getinfo`, `getlocal`, upvalues, `traceback`, hooks)

Known differences from C Lua 5.5:

- `io`, `loadfile` and `dofile` work on files in memory. A program gets files of the disk only from folders that you name (see [Files on the disk](#files-on-the-disk)).
- `string.dump` has a format of its own. `load` reads chunks of C Lua, but C Lua doesn't read these.
- A `__close` handler can't yield while an error is on its way.

Output, typed or piped input and processor time (`os.clock`) work as in C Lua. The VM itself still has no access to the machine: `run`, `-e` and `repl` answer what it asks for from a thread of their own, so one `os.clock` call takes about 10 µs. `io.flush`, and `io.write` after `setvbuf("no")`, wait until the output is written and return `nil`, a message and a number if that fails. A failed `print` ends the program with status 1. A VM that you create in Blood collects its output in `Vm.output`, unless you call `Vm.connect_console`. `tests/io/run.py` tests this with C Lua 5.5.

Run the full conformance suite:

```bash
./bloodmoon run tests/lua55_conformance.lua
# ALL LUA 5.5 CONFORMANCE CHECKS PASSED: 175
```

---

## Checking Lua Code

None of these run the program:

| Question | Command | Reads |
| :--- | :--- | :--- |
| Does it do something dangerous, or is it broken? | [`check`](#1-dangerous-code-check) | Lua source, and bytecode of C Lua 5.5 |
| Where does it create garbage, and how to change that? | [`lint`](#2-less-garbage-in-lua-source-lint) | Lua source |
| What does it compile to? | `./bloodmoon disasm plugin.lua` | Lua source |

`check` and `lint` end with status 0 if there is nothing to do, 2 if there is, and 1 for an error, so they fit into a build script. What a program can reach while it runs is up to the [sandbox](#3-sandbox-and-runtime-controls).

### 1. Dangerous Code (`check`)

`check` follows the values in a program to find code that one you don't trust should not have, also when it is disguised:

```lua
local function d(s) return (s:gsub(".", function(c) return string.char(c:byte() - 1) end)) end
_G[d("pt")][d("fyfdvuf")]("rm -rf /")
```

```bash
./bloodmoon check plugin.lua
```

```text
  line 2: uses os.execute("rm -rf /"), with a hidden name
```

It also reads bytecode, such as a plugin that you only get as `plugin.luac`, and finds the same in it. That has to be from C Lua 5.5 (`luac`, or `string.dump`).

It reports:

- `os`, `io`, `debug`, `package`, `require`, `load`, `loadfile` and `dofile`. `--allow os,io.write` takes libraries and single functions out of this. A program that may use `load`, `require`, `package` or `debug` can get at everything else.
- Globals whose name is only known while the program runs, and places where the table of globals can no longer be followed.
- Changes to Lua's own functions and libraries, and to the metatable of all texts.
- Loops that nothing can stop, and very large texts and tables.
- In bytecode: broken code, which can crash C Lua or worse.

| In the program | What `check` says |
| :--- | :--- |
| `local e = _ENV; e["o" .. "s"].execute("x")` | `uses os.execute("x"), with a hidden name` |
| `return _ENV[...]` | `reads a global whose name is only known while it runs` |
| `string.format = nil` | `changes string.format for everyone` |
| `while true do end` | `has a loop that nothing can stop` |
| `("x"):rep(1e10)` | `makes a very large text` |
| damaged bytecode | `broken bytecode, which can crash C Lua or worse: ... the code runs outside of the function` |

Blood Moon's own `mem`, `task` and `simd` are not reported in source, as they reach nothing outside of the VM.

**Nothing found does not mean that a program is safe:** loops that only end late, and what the globals of the host can do, are not found. Untrusted programs still need a host that gives them only safe functions and stops them after a while.

**Blood Moon's `load` checks bytecode for damage by itself**, from C Lua and from its own `string.dump`. If the code uses a register, constant, function or jump target that doesn't exist, `load` returns `nil` and `bad binary format (damaged code)`. Such code used to end the whole program. This doesn't look for dangerous code, and code that passes can still do the wrong thing, or run forever. For bytecode that you don't trust, use `check` first, or turn `load` off (`--deny load`; `--sandbox` does that). `check` doesn't read what Blood Moon's own `string.dump` makes. `tests/damaged_bytecode.lua` tests `load`.

#### In a Blood program

`bloodmoon.lift.check_code` is the same for your own program. It takes source or bytecode, a name for messages, and what is allowed:

```blood
let code = std.bytes.of_str("print('hi')\nos.remove('save.dat')")
match bloodmoon.lift.check_code(move code, "plugin.lua", ["os.time"]) {
    .Err(e) => std.sys.Stdio.eprintln("can't check it: $e")
    .Ok(report) => {
        for x in report.findings { std.sys.Stdio.eprintln("${x.line}: ${x.text}") }
    }
}
// 2: uses os.remove("save.dat")
```

`report.host` has the globals that neither Lua nor the program makes, `report.broken` says whether the bytecode is broken, and `report.to_text()` is what the command prints.

This replaces the command `caps` and the functions `inspect_capabilities` and `verify_capabilities`, which only looked at names and were easy to fool. `verify_capabilities` could also forbid `print`, `mem`, `setmetatable`, `coroutine`, `task` and compute workers. `check_code` doesn't report these, as they do no harm by themselves. [`StdlibConfig`](#3-sandbox-and-runtime-controls) turns them off while a script runs.

`tests/lift/run.py` tests `check` with C Lua 5.5: harmless, disguised and damaged programs, and that source and bytecode give the same findings.

### 2. Less Garbage in Lua Source (`lint`)

`lint` reads **Lua source** and suggests changes, line by line, for tables and functions that are created again and again in loops and in the functions that run every frame:

```bash
./bloodmoon lint game.lua --frame update,draw        # shows the changes
./bloodmoon lint game.lua --frame update,draw --fix  # makes them
./bloodmoon lint game.lua --frame update,draw --fix --in-place  # also the risky ones, see below
```

```text
game.lua:49: a table is created in the loop at line 48, in draw, which runs every frame
  use local variables for x and y
  @@ line 49 @@
  -    local corner = { x = e.pos.x - 8, y = e.pos.y - 8 }
  +    local corner_x, corner_y = e.pos.x - 8, e.pos.y - 8
```

The usual way is to look at the changes, apply them, and compare with your version control. Without `--frame`, only loops count.

- **What it fixes:** a table that only its own function uses becomes local variables. A table that is always the same, or a function that needs nothing from inside, is created once, in a new line above the loop or function.
- **Small functions** such as `Vec.add(a, b)` that create a table on every call are copied to where they are called, if that saves tables. They need to have only `local` lines and a `return`, to be in the same file, and to never change. If the file returns `Vec`, other files are trusted not to replace its functions. Methods (`a:add(b)`) and operators are left alone, because it is not certain which function runs.
- **Changes in place, only with `--in-place`:** `self.pos = { x = a.x + 1, y = a.y }` becomes `a.x, a.y = a.x + 1, a.y`, which creates no table. This is wrong if other code still has the old `self.pos`, or if its table is shared or has other fields. It is only offered if nothing in the file shows that, but other files cannot be checked.
- **What it only reports:** joined texts, and what other code may keep, with the reason.
- `--fix` changes only the lines shown and leaves all others as they are. One fix can make another possible, so it goes on until nothing is left to fix.
- It assumes that library functions such as `ipairs` are the original ones, unless the file itself changes them. Files that use `_ENV` are refused.
- Different after a fix can be: line numbers and variable names in error messages, and what a program sees that looks at itself with `debug`.
- For the exit status, changes in place only count with `--in-place`.

`tests/lint/run.py` tests it with C Lua 5.5: programs must print the same before and after. For ordinary mistakes, such as unused variables, use [luacheck](https://github.com/lunarmodules/luacheck).

### 3. Sandbox and Runtime Controls

You have fine-grained control over **which libraries**, **whether `s:spawn({ kind = "compute" }, ...)` worker VMs are allowed**, **how many workers a scope may spawn**, and **what libraries those workers receive** — both from the CLI and from Blood host code:

#### CLI Runtime Controls

```bash
# Preset-based sandboxing (no os, io, debug, load, mem, or compute worker VMs)
./bloodmoon run --sandbox untrusted_plugin.lua
./bloodmoon repl --preset embedded --workers 2

# Fine-grained library allow / deny on top of any preset
./bloodmoon run --deny os,io,debug --workers 2 script.lua
./bloodmoon run --sandbox --allow mem,console plugin.lua

# Strict whitelist: enable ONLY the listed libraries
./bloodmoon run --libs base,math,string,table,task --workers 1 rule.lua

# Control compute worker count and worker library policy (sandbox | embedded | inherit)
./bloodmoon run --workers 0 script.lua                      # disable compute workers
./bloodmoon run --workers 4 --worker-libs embedded job.lua  # allow up to 4 embedded workers
```

#### Files on the disk

A program can't touch the disk unless you name a folder, in front of the program's name:

```bash
./bloodmoon run --read assets script.lua                 # read the files in assets
./bloodmoon run --read assets --write saves script.lua   # and also change those in saves
```

The VM itself has no access to the disk. The folder is loaded before the program starts, and changes are saved when it ends, also after an error or `os.exit`. This means:

- If the program is killed, for example with Ctrl-C, its changes are lost.
- The program doesn't see what others change meanwhile. A file that another program changed isn't overwritten: Blood Moon reports it and ends with status 1.
- A folder can have up to 20,000 files and 256 MB.
- Everything outside gives `Permission denied`. Symbolic links inside the folder can't be used.
- `--sandbox`, `repl` and `-e` don't take these options, and compute workers don't get the files.

#### Blood Host API (`StdlibConfig`)

```blood
let cfg = bloodmoon.vm.StdlibConfig.sandbox()
cfg.set_lib("mem", true)        // selectively enable Zero-GC arenas
cfg.set_lib("compute", true)    // allow s:spawn({ kind = "compute" }, ...)
cfg.max_workers = 2             // cap compute workers per task.scope (0 = disabled)
cfg.worker_preset = 0           // 0 = sandbox, 1 = embedded, 2 = inherit parent

let vm = bloodmoon.vm.Vm.new(cfg)?
```

#### Preset Comparison (`full` vs. `embedded` vs. `sandbox`)

| Capability | `full` | `embedded` | `sandbox` |
| :--- | :---: | :---: | :---: |
| **Core** (`base`, `math`, `string`, `table`, `utf8`, `coroutine`, `package`, `simd`, `task` I/O) | Yes | Yes | Yes |
| **Metatables & raw ops** (`meta`: `setmetatable`, `rawget`, `rawset`) | Yes | Yes | **No** |
| **Dynamic code loading** (`load`, `loadfile`, `dofile`) | Yes | Yes | **No** |
| **Zero-GC Arena API** (`mem.scope`, `mem.collect`, `mem.stats`) | Yes | Yes | **No** |
| **Console output** (`console`: `print`) | Yes | Yes | **No** |
| **Compute workers** (`s:spawn({ kind = "compute" }, ...)`) | Yes (`max_workers = 4`) | Yes (`max_workers = 2`) | **No** (`max_workers = 0`) |
| **Host OS / Filesystem / Debug** (`os`, `io`, `debug`) | Yes | **No** | **No** |
| **Native C shared libs** (`package.loadlib`) | **No** *(opt-in)* | **No** | **No** |

- **`full`**: Standalone CLI scripting, local developer tools, and conformance tests where scripts are trusted and need `io`, `os`, and `debug`.
- **`embedded`**: Scripting inside a host app or game engine — keeps full Lua power (`meta`, `load`, `mem.scope`, `print`, up to 2 compute workers) while blocking direct host filesystem, OS, and debug access.
- **`sandbox`**: Untrusted user plugins, multi-tenant rules, and spawned compute workers — strips `io`, `os`, `debug`, `load`, `meta`, `mem`, `print`, and compute workers, leaving pure deterministic computation and cooperative `s:spawn` tasks.

#### Customizing Presets for Your Use Case

Every preset is just a starting point—you can start from `full`, `embedded`, `sandbox`, or `none` (`--libs`) and mix-and-match individual libraries, worker limits, and worker library policies to match your exact threat model:

- **Game engine per-frame scripts** (Zero-GC arenas + metatables + `print`, no OS/IO, up to 2 compute workers):
  ```bash
  ./bloodmoon run --preset embedded --deny load --workers 2 game_loop.lua
  ```
- **Multi-tenant SaaS rules engine** (strict whitelist, 1 sandboxed worker, no dynamic `load` or `meta`):
  ```bash
  ./bloodmoon run --libs base,math,string,table,task --workers 1 --worker-libs sandbox rule.lua
  ```
- **Untrusted plugin with Zero-GC arenas & logging** (start from `sandbox`, opt in `mem` and `console`):
  ```blood
  let cfg = bloodmoon.vm.StdlibConfig.sandbox()
  cfg.set_lib("mem", true)        // allow deterministic mem.scope(...)
  cfg.set_lib("console", true)    // capture print() into vm.output
  cfg.max_workers = 0             // keep compute workers disabled
  let vm = bloodmoon.vm.Vm.new(cfg)?
  ```
- **Trusted internal ETL / batch jobs** (full stdlib, 8 workers that inherit parent libraries):
  ```bash
  ./bloodmoon run --preset full --workers 8 --worker-libs inherit pipeline.lua
  ```

Disabled libraries are never registered into `_ENV` at all, so even dynamic `_G["os"]` lookups resolve to `nil`, and spawned compute workers always have nested compute spawns disabled to prevent fork bombs.

---

## Project Layout

```text
bloodmoon/
├── package.blood              # Package manifest & Wasm FFI exports
├── main.blood                 # CLI entry point (run, check, lint, disasm, -e, repl)
├── assets/
│   └── bloodmoon.png         # Project emblem
├── src/
│   ├── isa/                   # 85 opcodes, ivABC codec, disasm, binary chunks and their check
│   ├── mem/                   # Generational arena & Tier 1 suspect tracer
│   ├── runtime/               # Value, Table, Closure, StringPool, UserData
│   ├── compiler/              # Lexer, AST (auto-<close>), Parser, Codegen
│   ├── vm/                    # Dispatch loop, coroutines, host calls, task, stdlib, convert
│   ├── bind/                  # Lets Lua and Blood call each other: `new_lua`, `LuaError`, and what moonbind's wrappers use
│   ├── lift/                  # Analysis of Lua source and C Lua 5.5 bytecode: checks, SSA form, data flow, suspicious code
│   ├── lint/                  # Suggests and makes changes to Lua source that create less garbage
│   ├── cli/                   # REPL & script runner
│   └── wasm.blood             # Freestanding browser Wasm entry points
├── tests/
│   ├── disk/                  # Tests of `--read` and `--write`
│   ├── lift/                  # Tests of `check`, with C Lua 5.5
│   ├── lint/                  # Tests of `lint`, with C Lua 5.5
│   ├── moonbind/              # Tests of moonbind
│   ├── workers/               # Tests of compute tasks: what is copied, how they run, wait and stop
│   ├── builtin_calls.lua      # Built-in functions with all sorts of arguments, called in every way
│   ├── damaged_bytecode.lua   # Damaged bytecode, which must never end the program
│   ├── operators.lua          # Every operator with all sorts of operands, as variables and constants
│   ├── tables.lua             # Table reads and writes, metatables, methods and results, checked against a slow way
│   └── lua55_conformance.lua  # 175-check Lua 5.5 conformance suite
├── tools/
│   └── moonbind/              # Lets Lua scripts use Blood packages, and Blood call Lua scripts
├── examples/
│   ├── host_calls/            # A Blood program whose Lua code calls C, at once and in the background
│   ├── moonbind/              # A package for moonbind, a program with wrappers written by hand, and two with rules in Lua
│   └── showcase.lua           # Feature showcase
└── web/
    └── index.html             # Browser Wasm demo
```

---

## Performance

Most benchmark scripts take **1.2 to 2.5 times as long as with official C Lua 5.5.0**, measured on x86-64 Linux. A direct call from Lua to Blood takes about 60 ns, and a call from Blood to Lua about 90 ns.

All numbers, what makes it fast, why C Lua is still faster and how to measure it yourself are in **[PERFORMANCE.md](PERFORMANCE.md)**.

---

## License

MIT, see [LICENSE](LICENSE). The files in `blood-vm-perf-patches/` have [their own notice](blood-vm-perf-patches/LICENSE), because the compiler patches there modify Blood.
