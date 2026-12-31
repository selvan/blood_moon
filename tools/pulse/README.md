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
Otherwise it returns a table of the file's functions, except those marked `priv`.

`setup.sh` needs git, curl, Clang and LLD. It downloads the pinned Blood release and its source into
`blood-vm-perf-patches/.work` and builds Pulse with it. Pulse uses Blood's own compiler to load and check the program.

## What it translates

- Functions and methods, also from other files of the package, with `mut` parameters.
- Functions with type parameters, such as `fn first<T: std.Clone>(xs: Vec<T>) -> Option<T>`: see below.
- `let`, assignment, `if`, blocks, `for` over a range or a list, `while`, `loop` with and without values, `break`, `continue`, `return`.
- `+ - * / %`, comparisons, `&& || !`, `& | ^ ~ << >>`, conversions between integers and between `i64`/`u64` and `f64`.
- `match` and `is`, with variants, numbers, text, tuples, `|` and guards.
- Failures: `fails`, `fail`, `?`, `??`, `try` with and without `catch`, `let .Some(x) = v else { ... }`, `defer` and `errdefer`.
- `const`, `assert`, text such as `"height $h"`, `write_out` and `eprintln` of `std.sys.Stdio`.
- The operations on lists: `[a, b]`, `[x * 2 for x in xs]`, `xs[i]`, `xs.len()`, `is_empty`, `push`, `xs.pop() ?? d`, `clear`.
- `@derive` for `Copy`, `Eq` and `Show`, and `.clone()`.
- These functions of `std`:

| For | Functions |
|---|---|
| `f64` | `abs floor ceil trunc round fract signum min max clamp lerp is_nan is_finite is_infinite`, `sqrt sin cos tan asin acos atan atan2 exp ln log2 log10 pow hypot`, constants such as `std.f64.PI` and `std.i64.MAX` |
| integers | `wrapping_add wrapping_sub wrapping_mul` |
| numbers and text | `std.num.min`, `std.num.max`, `std.num.clamp`, `a.cmp(b)` |
| text | `len is_empty contains starts_with ends_with find find_from trim split lines replace repeat`, `s[a..b]`, `<`, `std.text.join`, `std.num.parse_i64`, `std.num.parse_f64` |
| lists | `contains index_of get get_cloned insert remove swap_remove swap reverse truncate slice sort`, `Vec.filled`, `for x in xs[a..b]` |
| lists, with a closure | `map filter retain fold any all find_index sort_by` |
| `Map` | `new with_capacity len is_empty contains insert put replace remove shift_remove take_or clear get lookup get_cloned get_view keys values keys_view values_view entries` |
| `Map`, with a closure | `for_each for_each_mut retain modify update_or_insert get_or_insert_with` |
| `Set` | `new with_capacity len is_empty contains insert remove shift_remove clear items items_view for_each retain append union intersection difference symmetric_difference is_subset is_superset is_disjoint` |
| random numbers | `std.rand.seeded`, `next below unit range_i32 range_i64 range_u64 range_f64 normal shuffle` |

`sort` works for integers, `f64` and `str`; `contains` and `index_of` for everything with a derived `Eq`.

A function with type parameters is translated once for each set of types it is called with, because copying, comparing and
dividing are different in Lua. Types with the same Lua share a function. So this gives `largest_i64` and `largest_u64`, or
only `largest` if the program needs one:

```blood
fn largest<T: std.Ord + std.Clone>(xs: Vec<T>) -> Option<T> { ... }
```

A file without `main` doesn't export these, because their types aren't known. One that nothing calls is left out, and
Pulse says so. Structs with type parameters are refused.

A closure is written into the code that calls, as a loop. No function is made while the program runs:

```blood
g.shots.retain { s => s.life > 0 }
```

```lua
local shots = g.shots
local kept = 0
for i = 1, #shots do
  local s = shots[i]
  if s.life > 0 then
    kept = kept + 1
    shots[kept] = s
  end
end
list_truncate(shots, kept)
```

Only `sort_by` needs a Lua function. If it uses nothing from around it, it stands once at the top of the file.
A function's name can stand in place of a closure for a list, as in `xs.map(half)`.

A function of your own can take closures or other functions. Where it can, Pulse writes the function's code in place, with
the closure's code inside. That is faster, and makes no garbage for the closure:

```blood
fn each_near(w: World, at: f64, r: f64, f: Enemy -> ()) { for e in w.enemies { if (e.at - at).abs() < r { f(e) } } }

each_near(w, 2.0, 5.0) { e => hits += e.power }
```

```lua
local enemies = w.enemies
for i = 1, #enemies do
  local e = enemies[i]
  if math_abs(e.at - 2.0) < 5.0 then
    hits = hits + e.power
  end
end
```

This is done if all of these hold:

- The closure uses something from around it, or the function is short (40 nodes of Blood's syntax tree).
- The function calls the closure in one place, not from inside another closure, and doesn't hand it on.
- The function doesn't call itself, and has at most 200 nodes.
- Neither has `return`, `fail`, `try` or `defer`, or a `?` that can leave.

Otherwise the closure is passed as a Lua function, with the same result: `has(xs, function(x) ... end)`. The option
`--pass-closures` always does that. Then:

- A closure that uses nothing from around it stands once at the top of the file, as `main_step`.
- Otherwise Lua makes the function at each call, which is some garbage.
- `mut` parameters of a closure come back as results, as for other functions.
- A closure that can fail (`f: T -> U fails E`) returns nil and the error. The function that takes it is translated once
  for each set of errors, so one that gets a closure that can't fail has no checks for it.

Refused: a closure in a variable, struct or list, or as a result; one that can fail in a call of Blood's own library; and
types like `fn(i64) -> bool`.

A `Map` keeps its items in Blood's order, which a Lua table doesn't. So it is three tables, and a `Set` two (`keys`, `at`):

```lua
{ keys = { "ann", "bob" }, values = { 3, 5 }, at = { ann = 1, bob = 2 } }
```

```blood
let hp = m.get_cloned(name) ?? 0
```

```lua
local hp = m.values[m.at[name]] or 0
```

Integers, `bool`, text and enums without data are keys as they are. A struct, tuple or enum with data becomes a text for
`at`, such as `"3,-7"`. Text in it gets its length in front (`"3:a,b,1:c"`), so different keys never give the same text.
A key can't have an `f64`, a list, or an `Eq` or `Hash` of your own.

A seed gives the same random numbers in Blood and in Lua. `std.sys.Random`, the system's own, is refused: see `pulse.Os` below.

| Blood | Lua |
|---|---|
| integers, `f64`, `bool`, `str` | numbers, booleans, strings |
| struct | a table: `{ x = 1.0, y = 2.0 }`. Local variables if the whole struct is never used, only its fields |
| tuple | several locals or results. A table if it is stored |
| enum without data | a text: `"Open"` |
| enum with data | a table with a `tag`: `{ tag = "Circle", radius = 2.0 }` |
| `Option<T>` | the value or `nil` |
| `Vec<T>`, `[T; N]` | a table that counts from 1 |
| `Map<K, V>`, `Set<K>` | `{ keys = ..., values = ..., at = ... }`, `{ keys = ..., at = ... }` |
| `std.rand.Rng` | `{ state = 42 }` |
| `pulse.F32s`, `pulse.F64s`, `pulse.Mat4` | an array or a matrix of the `simd` library |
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

This also holds for the functions that a file without `main` returns. If a function can fail with several types, the type's
name follows: `return nil, err, "game.Bad"`. A function without a result returns only the error. Changed `mut` parameters
come last, also after a failure.

For anything else, Pulse gives an error with the file and line, and writes no Lua.
That includes type parameters, other closures, `f32`, the other kinds of map (`OrderedMap`, `SortedMap`), own `Eq` or `Show`, and lists of `Option`.

## Calling the engine

A game engine is a set of Lua functions. In Blood, describe the ones you use as a `service`, with the package `pulse`:

```blood
@pulse.lua("engine.graphics")
service Graphics default NoGraphics {
    fn circle(mode: str, x: f64, y: f64, radius: f64)
    fn size() -> (f64, f64)
}

pub fn draw(ships: Vec<Ship>) needs { Graphics } {
    let (w, h) = Graphics.size()
    for s in ships { if s.x < w && s.y < h { Graphics.circle("fill", s.x, s.y, 4.0) } }
}
```

```lua
local graphics = engine.graphics
...
    graphics.circle("fill", s.x, s.y, 4.0)
```

The engine's table must be there when the script is loaded. Blood checks each call. For native Blood, a layer stands in for the engine, for example one that does nothing:

```blood
layer NoGraphics: Graphics {
    fn circle(mode: str, x: f64, y: f64, radius: f64) {}
    fn size() -> (f64, f64) { (800.0, 600.0) }
}
```

Pulse translates every function in the file that you give it. So functions that only a layer uses belong in another file.

| In Blood | In Lua |
|---|---|
| `@pulse.lua("a.b")` before a service | its functions are in the global table `a.b` |
| `@pulse.require("json")` before a service | they are in what `require("json")` returns |
| `@pulse.name("drawLine")` before a function | the function's name in Lua, if it is another one |
| `@pulse.method` before a function | it is called on its first argument: `image:width()` |

**Arguments** can be anything that Pulse translates, except `mut` ones. A list or struct is the script's own table, not a
copy: the engine must not change it, and must copy what it wants to keep.

**Results** can be numbers, `bool`, `str`, `pulse.Value`, an `Option` of these (`nil` is `.None`), or a tuple if Lua returns several.
They are checked, because Lua can return anything. `3` becomes `3.0` for an `f64`, and `3.0` becomes `3` for an integer.
Anything else stops the program: `engine.graphics.size gave nil instead of a number`. A `u64` can't be negative.

**The engine's own objects**, such as an image, are a `pulse.Value`. A script can keep one, pass it on and compare it:

```blood
@pulse.lua("engine.images")
service Images default NoImages {
    fn load(path: str) -> pulse.Value fails { pulse.LuaError }
    @pulse.method fn width(image: pulse.Value) -> f64
}
```

In a layer, `pulse.Value.stand_in(1)` makes one and `v.id()` gives the number back. Both exist only in native Blood.

**Errors:** with `fails { pulse.LuaError }`, an error in Lua's function is a failure that the script can catch. It has a
`message`. Without it, an error stops the program. A result of the wrong type always does.

**The time** is in the ready service `pulse.Os`: `time()` gives the seconds since 1970, `clock()` seconds for measuring.
For other random numbers in each game, use `std.rand.seeded(pulse.Os.time().to_u64())`.

`examples/pulse` is a small game with a stand-in engine. These two write the same frames:

```bash
mkdir -p build && tools/pulse/pulse examples/pulse/stars.blood -o build/stars.lua && ./bloodmoon run --read build examples/pulse/engine.lua build/stars.lua
```

```bash
blood run stars.native.main
```

The engine calls the script's functions, as in `stars.update(game, dt)`. A script can't give a function to the engine.

The package is the folder `tools/pulse/package`. Copy it beside your game, and name both in a `workspace.blood` above them:

```blood
Workspace { members: ["pulse", "game"] }
```

```blood
Package { name: "game", deps: [Dep { name: "pulse", source: .Path { path: "../pulse" } }] }
```

Or let `blood pkg lock` fetch it. `.Clock` is for `pulse.Os`, and `rev` a commit of this repository:

```blood
Dep { name: "pulse", source: .Git { url: "https://github.com/selvan/bloodmoon.git", rev: "...", path: "tools/pulse/package" }, caps: [.Clock] }
```

## Arrays of numbers

`pulse.F32s` and `pulse.F64s`, from the same package, work on all their numbers in one call:

```blood
struct Dust { x: pulse.F32s, vx: pulse.F32s }

fn Dust.update(mut d: Dust, dt: f64) {
    d.x.add_scaled(d.vx, dt)      // each x += vx * dt
    d.x.clamp(0.0, 800.0)
}
```

Native Blood does this with SIMD instructions, and Blood Moon with its own `simd` library, which these calls become:
`d.x:add_scaled(d.vx, dt)`. C Lua has no such library. There the file brings the functions that it uses, with plain loops.
All three give exactly the same numbers.

| | |
|---|---|
| Make | `F32s.new(size, start)`, `F32s.from_list(list)`, `a.clone()` |
| With an array of the same size | `add(b)`, `sub(b)`, `mul(b)`, `div(b)`, `min(b)`, `max(b)`, `add_scaled(b, k)`, `lerp(b, t)`, `copy_from(b)` |
| With a number | `add_number(k)`, `sub_number`, `mul_number`, `div_number`, `min_number`, `max_number`, `lerp_number(k, t)`, `fill(k)` |
| Each number by itself | `clamp(low, high)`, `neg()`, `abs()`, `sqrt()`, `floor()` |
| Results | `sum()`, `dot(b)`, `lowest()`, `highest()` (`.None` for an empty array), `len()`, `to_list()` |
| One number | `get(i)`, `set(i, x)` |

- To work on only the first `n` numbers, put `_first` after the name and `n` at the end: `x.add_scaled_first(vx, dt, alive)`.
  This goes for all functions in the rows from "With an array" to "Each number", and for `sum`, `dot`, `lowest` and `highest`.
- Numbers go in and out as `f64`. `F32s` rounds them to about 7 digits, needs half the memory and is faster, except in C Lua.
- A wrong size, count or index stops the program, and so does a `clamp` whose lower limit is not below or equal to the upper one.
- An array can't go to a function of the engine, because it is something else in each Lua. Give it `a.to_list()`.

`pulse.Mat4` is a 4x4 matrix, for points and cameras:

```blood
let camera = pulse.Mat4.identity()
camera.perspective(1.0, 16.0 / 9.0, 0.1, 500.0)
camera.translate(0.0, 0.0, -20.0)
points.transform(camera)          // points: x, y, z, 1.0 of each
```

| | |
|---|---|
| Make | `Mat4.identity()`, `Mat4.from_list(list)`, `m.clone()` |
| Give it a new value | `reset()`, `copy_from(a)`, `set_product(a, b)`, `perspective(angle, aspect, near, far)`, `ortho(left, right, bottom, top, near, far)`, `look_at(eye x, y, z, target x, y, z, up x, y, z)` |
| Apply something before what it does already | `mul(b)`, `translate(x, y, z)`, `scale(x, y, z)`, `rotate(angle, x, y, z)` |
| Undo | `invert()`: `false` if that is impossible, and then the matrix stays as it is |
| Read | `get(i)`, `to_list()`: the numbers stand column after column, `get(12)` to `get(14)` are the movement |

`examples/pulse/dust.blood` moves 10,000 particles over a floor, with a camera. A frame takes 0.04 ms in Blood Moon and
about 3 ms in C Lua, and makes no garbage.

`rotate` and `perspective` use `sin` and `cos`, so their last digits can differ in C Lua (see below).

## Where Lua differs

Division and remainder round as in Blood, decimals print as in Blood, and `u64` works over its full range.

**Overflow is different.** Native Blood stops when a result doesn't fit its type. The Lua goes on: 64-bit results wrap
around, and smaller ones become too large for their type. If a program never overflows natively, this makes no difference.

**A wrong index, a failed `assert` and a wrong shift** stop the program, as in Blood, but with another message.

**`sin` and similar functions** give the same as Blood in Blood Moon. C Lua has the C library's, whose last digits can
differ: of 20,000 values, 3 to 6% of `sin`, `cos`, `tan`, `atan`, `atan2` and `ln`, and less than 1% of `exp` and `pow`.
The same goes for `normal` of the random numbers, which uses `ln`.
This matters if a replay or a network game must agree with a native one. `sqrt`, `hypot` and `lerp` are exact in both.
Only a `lerp` whose own steps get too large for an `f64` may differ in its last digits.

**Output that can't be written**, as on a full disk, ends the program with the same message and status, but often later:
Lua collects output and writes it in larger parts. If some code looks at such a failure (`try`, `??`), or a `defer` could
show it, each write is done at once, as in native Blood. That is slower: about 20 µs for each write in Blood Moon.

## Speed

In a small game with 60 ships (`tests/pulse/speed`), a frame took 0.33 ms in Blood Moon and 0.15 ms in C Lua. The same game
written by hand took 0.29 ms and 0.12 ms. It made almost no garbage, Pulse's Lua 7 KB a frame in C Lua.

A call of an engine function without a result costs the same as one written by hand. Checking a result adds about
75 ns in Blood Moon and 20 to 35 ns in C Lua, and catching errors about as much on top of a `pcall`.

Two things help most. Pulse writes small functions into the code that calls them, so a struct whose fields are only read
needs no table. And a list that a loop reaches through a field gets a local:

```lua
local ships = g.ships
for i = 0, #ships - 1 do
  for j = i + 1, #ships - 1 do
    local a, b = ships[i + 1], ships[j + 1]
    local a_2, b_2 = a.pos, b.pos
    local d_x, d_y = a_2.x - b_2.x, a_2.y - b_2.y   -- let d = a.pos.sub(b.pos)
```

A small function is some `let`s and one result, without `mut` parameters, branches with statements, loops or failures.

Closures for functions of your own, written in place or passed as Lua functions (`--pass-closures`), each call with its garbage:

| | Blood Moon, in place | passed | C Lua, in place | passed |
|---|---|---|---|---|
| `each(xs) { x => n += x }`, 100 numbers | 1.7 µs, none | 6.1 µs, 256 bytes | 0.65 µs, none | 2.7 µs, 80 bytes |
| `sum(xs) { x => x.to_f64() * 2.0 }`, 100 numbers | 2.4 µs, none | 5.6 µs, none | 1.3 µs, none | 2.5 µs, none |
| a frame with 60 enemies and 10 shots | 63 µs, none | 73 µs, 3,968 bytes | 32 µs, 960 bytes | 34 µs, 1,609 bytes |

The 960 bytes are the shots' positions, made as structs for a call.

Failures add little. A loop of calls with `?` was 4% slower in Blood Moon and 2% slower in C Lua than Lua written by hand
that also rounds with `math.fmod`. With Lua's own `%`, which rounds negative numbers differently, the handwritten loop was
38% faster in Blood Moon and 14% faster in C Lua.

Blood's sort keeps equal items in order, and `table.sort` does not, so `sort_by`, and `sort` for `f64`, use a merge sort
written in Lua. For 1,000 structs in random order it took 1.4 ms in Blood Moon and 0.55 ms in C Lua, `table.sort` with the
same comparison 1.0 ms and 0.46 ms. For a list that is already in order it took a sixth of `table.sort`'s time.

One operation on a map with 1,000 text keys, next to a plain Lua table written by hand:

| | Blood Moon | by hand | C Lua | by hand |
|---|---|---|---|---|
| look up | 55 ns | 39 ns | 26 ns | 17 ns |
| `insert`, new key | 259 ns | 79 ns | 97 ns | 33 ns |
| `insert`, key that is there | 114 ns | 34 ns | 46 ns | 13 ns |
| count up with `update_or_insert` | 72 ns | 53 ns | 35 ns | 22 ns |
| `insert` and `remove` | 660 ns | 147 ns | 170 ns | 54 ns |
| one step of a loop over all items | 17 ns | 37 ns | 5 ns | 25 ns |
| look up a struct of two numbers | 203 ns | | 128 ns | |

One `x.add_scaled(vx, dt)`, next to the same loop over a `Vec<f64>`, in µs:

| Numbers | Blood Moon: loop | `F32s` | `F64s` | C Lua: loop | `F32s` | `F64s` |
|---|---|---|---|---|---|---|
| 3 | 0.22 | 0.16 | 0.15 | 0.09 | 0.26 | 0.13 |
| 10 | 0.56 | 0.16 | 0.16 | 0.25 | 0.58 | 0.24 |
| 100 | 4.7 | 0.22 | 0.26 | 2.1 | 4.5 | 1.7 |
| 1,000 | 46 | 0.7 | 1.1 | 21 | 44 | 19 |
| 10,000 | 460 | 5.2 | 9.3 | 290 | 630 | 190 |

So in Blood Moon arrays pay off from about 3 numbers. C Lua has no SIMD: `F64s` is a little faster there than the loop, and
`F32s` takes twice as long, because each number is rounded to 32 bits. Use `F64s` if the script must run well in C Lua.
Reading or writing a single number is slower than in a `Vec`.

If you don't need the order and keys are numbers from 0, a list is faster than a map. A random number takes 0.12 µs
(`next`), 0.17 µs (`unit`), 0.48 µs (`range_i64`) and 0.69 µs (`normal`) in Blood Moon, and 0.04 to 0.19 µs in C Lua.

## Tests

```bash
tests/pulse/run.py --blood blood-vm-perf-patches/.work/seed/blood --bloodmoon ./bloodmoon --lua lua5.5
```

```bash
tests/pulse/speed/speed.py --blood blood-vm-perf-patches/.work/seed/blood --bloodmoon ./bloodmoon --lua lua5.5 --pulse tools/pulse/pulse
```
