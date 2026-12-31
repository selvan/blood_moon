# moonbind: Blood packages in Lua, and Lua in Blood

- `moonbind build`: a Lua script uses Blood packages. That is the first part of this page.
- `moonbind package`: a Blood program calls the functions of a Lua script, see [Lua functions in Blood](#lua-functions-in-blood).

A script in Blood Moon can use any Blood package. Write `require("blood/...")`, and build:

```lua
local physics = require("blood/physics")
local w = physics.World.new(10.0)
w:add(2.0)
w:step(0.1)
print(physics.distance(1.0, 4.0), w:height(0))
```

```bash
moonbind build game.lua -o game
```

```bash
./game
```

`moonbind` finds the package, writes the wrappers and builds one program with Blood Moon, the packages and the scripts inside.
The real Blood code runs in it. It works like gomobile, where Go code imports Java classes. Blood Moon only: C Lua can't use it.

## Build moonbind

In Blood Moon's folder, with [Blood](https://github.com/anomalyco/blood) 0.0.26 as `blood`:

```bash
blood build moonbind.main -o moonbind
```

It needs Blood Moon's folder later, too. If neither the tool nor the folder you are in is inside of that, use `--bloodmoon FOLDER`.

## Use

```
moonbind build SCRIPT.lua [-o PROGRAM] [--list] [--path FOLDER]... [--allow fs,net] [--blood FILE] [--bloodmoon FOLDER]
```

| Option | |
|---|---|
| `-o PROGRAM` | The program's name. Without it: `game` for `game.lua` |
| `--list` | Builds nothing. Shows for each function how Lua can call it, or why it can't |
| `--path FOLDER` | Another place to look for packages |
| `--allow fs,net` | Also functions that use files or the network, see [below](#files-and-the-network) |

- `blood/physics` is the package `physics`, and `blood/physics/World` only a type or a namespace in it.
- `blood/std/json` is part of Blood's `std`. Other packages are folders beside the script or in `--path`, or Blood's own, such as
  `blood/semver`.
- `./game other.lua` runs another script with the same packages, so a change in Lua needs no new build. After a change in Blood,
  build again.
- Work files are in `.moonbind`, beside the script. Your own folders aren't changed.
- If a script mentions a function that Lua doesn't get, `build` says why.

## What becomes what

| Blood | Lua |
|---|---|
| integers, `f32`, `f64` | numbers. One that doesn't fit is an error |
| `str`, `bool`, `Option` | text, `true`/`false`, a value or `nil` |
| enum without data | its name as text: `"Open"` |
| struct with `@derive(Copy)` whose fields are all public and in this table | a table with a copy, and with methods. `mut` changes are written back |
| any other struct, enum with data | a handle with methods: `w:step(0.1)`. Lua can't see its fields |
| failure | `nil` and the error: a table with the fields, or text. `true` if it worked and there is no result |
| closure `\|i64\| -> bool` | a Lua function |

These functions are skipped: generic ones, and those with lists, maps, tuples, memory of something else, or something that has to
be closed. Write a function in a package of your own that hides them.

- A function that gets a struct with `move` takes it from Lua. Its handle is an error afterwards.
- A struct is dropped once Lua has no handle to it.
- A wrong argument is a Lua error. A Blood **trap**, such as an overflow, ends the program, and `pcall` can't catch it.

## Direct calls and host calls

`--list` shows which one a function is:

- **Direct**: numbers, text and tables only. It works everywhere in Lua and takes about 60 ns.
- **Host call**: with a handle, files or the network. Lua waits while the program around it does the work, which takes about 280 ns.
  In a task, the others go on. It is an error where Lua can't wait: in `mem.scope`, a `table.sort` comparison, a `string.gsub`
  function, `__gc`, and the top level of a file that `require` loads. A program can have 1,000 of these functions.

## Lua functions for closures

```lua
local sum = 0
bag:each(function(n) sum = sum + n; return n < 10 end)
```

Captured variables and globals work as usual. The function can call other Blood functions.

- **Errors.** An error in the function comes back from the call, with the same value and position. The function isn't called again.
- If the Blood function passes failures on (`f: |i64| -> bool fails E`), it stops at the error. If not, it can't be stopped: it
  goes on and gets `0`, `""`, `false` or the like from each further call, and only then comes the error. It can have changed
  something with these. After a million such calls, the program ends (`still_called_after_an_error`).
- **The struct itself.** During `bag:each(f)`, `bag` is in use, and using it in `f` is an error. Other handles work.
- `f` gets a copy of a struct that Blood only lends it.
- **Yields.** `f` can't yield out of the Blood function, as in `table.sort`. Coroutines and tasks that begin and end in `f` work.
- **In a host call**, `f` runs in a coroutine of its own, so `coroutine.running()` is another one. In a direct call it is the same, and `f`
  can't make host calls there.
- **Depth.** A host call in `f` that calls a Lua function again, and so on, works 20 levels deep. Direct calls: 199. More is an error.
- Skipped: closures that change what they get (`|mut T|`) or return a handle, two closures in one function, and `fn(T) -> R`, which
  the package could keep.

## Files and the network

A function that needs files or the network says so in Blood: `needs { std.sys.Fs }`. Lua doesn't get it unless you allow it:

```bash
moonbind build game.lua --allow fs,net
```

- Blood checks `needs`, also through all packages below, so a package can't hide what it does.
- The choice is fixed in the program. No script can change it.
- **`fs` is the whole disk**, and `net` every address, not one folder or server.
- With one of them, a function can also wait, look at the time and use random numbers, as most network code does. All else, such as
  starting programs or reading the environment, can't be allowed.
- Packages that run C code can't be used, as no signature says what that does.
- The operations of a service itself, such as `std.sys.Fs.read_text`, aren't functions of a package. Write one that calls it. The same goes for
  the client of Blood's `http`, which needs a service of its own.
- A function with a type of another package, such as `html.Html` in `http`, is there only if the script requires that package, too.

## What it can't do

- Lists, maps, generic functions, Lua types that extend Blood's
- Names that a script puts together while it runs: `require("blood/" .. name)`
- `os`, `io.read`, `debug` and threads for compute tasks in the built program. `print` works, but its text appears when Lua waits
  or ends
- Bound functions in compute tasks, which run in a VM of their own
- Only Linux on x86-64 is tested

## Lua functions in Blood

```lua
-- rules.lua
local rules = {}

---@class Player
---@field name string
---@field hp integer

---@param p Player
---@param points integer
---@return Player
function rules.hit(p, points) p.hp = p.hp - points; return p end

function rules.greet(name) return "Hello " .. name end

return rules
```

```bash
moonbind package rules.lua -o lua/rules
```

```blood
let lua = bloodmoon.bind.new_lua()?
let ann = rules.hit(mut lua, rules.Player { name: "Ann", hp: 100 }, 30)?   // checked when it compiles
let text: str = rules.greet(mut lua, "Ann")?                              // no comments: checked when it runs
```

`moonbind package` writes an ordinary Blood package with the script inside, and prints the lines to add to your `workspace.blood` and
`package.blood`. A whole example is in [`examples/moonbind/rules`](../../examples/moonbind/rules): `blood run rules_app.main`.

- After a change in Lua, run it again. It overwrites only what it made itself.
- Blood takes only packages inside your project, so `bloodmoon` is copied beside the new package, unless it is in your project already.
- Scripts beside it that it gets with `require("utils")` are put inside, too.
- Scripts share one Lua as long as you pass the same `lua`. Each `new_lua()` has variables of its own. It has no files and no network, except [through Blood packages](#blood-packages-in-these-scripts).
- `lua.output()` returns what `print` has written.

### Blood packages in these scripts

A script that Blood calls can use Blood packages with `require("blood/...")`, as one for `moonbind build` can:

```lua
-- shop.lua
local json = require("blood/std/json")
local shop = {}

---@param text string
---@return string?
function shop.item(text) return json.Value.parse(text):get("item"):as_str() end

return shop
```

```bash
moonbind package shop.lua -o lua/shop
```

```blood
let lua = shop.new_lua()?                                // of the package, not of bloodmoon.bind
let item = shop.item(mut lua, "{\"item\": \"bread\"}")?
```

A whole example is in [`examples/moonbind/orders`](../../examples/moonbind/orders): `blood run orders_app.main`. All that is said above about
functions, values, handles, errors and closures holds here, too. What is different:

- **The package has a `Lua` of its own**, made with its `new_lua()`. It keeps the Blood values that Lua has handles to. So two such packages
  can't share one. Handles stay in Lua: Blood can't get one.
- `--path FOLDER` names the folder with your packages. Those outside your project are copied beside the new package.
- **`--allow fs,net`** lets Lua have functions with files and the network. Then every function of the package says `needs { std.sys.Fs }` or
  the like, also one that uses no files, as moonbind can't know what a Lua function calls. Blood refuses a caller that doesn't say it, too.
- `caps` in the `Dep` line that moonbind prints are what the Blood packages say they can do. Blood wants them there even if Lua gets no such
  function.
- With one of Blood's own packages, such as `blood/semver`, run `blood pkg lock` afterwards.
- While Blood reads a file or waits for a server, your program waits, too.
- The script can't have the name of a Blood package that it uses. Functions named `Lua`, `new_lua` and `blood_packages` are skipped.

A call takes about 450 ns. One in which Lua makes three calls with handles takes about 1.7 µs.

### Which functions

Those in the table that the script returns, if they are put there at the top level: `function rules.f`, `rules.f = f`, `{ f = f }`.
Skipped, with a message: methods (`rules:f`), functions with `...`, those in a table inside the table, and the names `main`, `Option`,
`Vec` and `bloodmoon`.

### Types

| Comment in Lua | Blood |
|---|---|
| `number`, `integer`, `string`, `boolean` | `f64`, `i64`, `str`, `bool` |
| `T?`, `T\|nil`, `---@param x? T` | `Option<T>`. At the end it can be left out of the call |
| `T[]` | `Vec<T>` |
| `---@class` with `---@field` | a struct with these fields, and those of its parents |
| several `---@return` | a tuple |
| none, or another type | anything that fits, checked when it runs |

- The comments have to be directly above the function. moonbind says which types it doesn't know, and where.
- **Comments aren't trusted.** Each result is checked. One that doesn't fit is a failure, such as
  `bad result of 'rules.hit' (field 'hp': number expected, got nil)`.
- **Without a comment**, Blood needs to know the types from your side: `5i64`, `["a", "b"].to_vec()`, `let s: str = ...`. For a result that
  you don't need: `let _: bloodmoon.bind.Unused = ...`.
- **Lists and structs are copies.** If Lua changes one, Blood sees that only in what the function returns.
- A struct has no methods in Lua, so `p:heal()` doesn't work on it. In the other direction, fields can come from the class, through tables in
  `__index`. `__index` functions don't run.
- A field with an unknown type is missing in the struct, and moonbind says so. Lua doesn't get it, either.
- A list with a gap is a failure, too: `{ 1, nil, 3 }`. Other fields in it, such as `n`, are ignored. Lists with `nil` (`string?[]`) have no type in Blood.
- A struct can have itself only in a list. Results can be 100 tables deep.

### Errors

Everything that goes wrong in Lua is a `bloodmoon.bind.LuaError`. `message` has the position: `rules.lua:23: Ann can't take -1 points`. The next
call works as usual.

### What it can't do

- Files and the network with Lua's own functions, such as `io.open`. Blood packages can do that, with `--allow`
- One Lua for two packages whose scripts use Blood packages
- Maps, methods, `...`, Blood closures for Lua functions, and Lua tables or functions that Blood keeps
- Two packages in one Lua whose scripts have the same name and different text. That is an error when the second one is called

A call takes about 95 ns, about 365 ns with text, and about 2.4 µs with a small struct there and back.

## Tests

```bash
python3 tests/moonbind/build.py ./moonbind "$(which blood)"
```

```bash
python3 tests/moonbind/list.py ./moonbind "$(which blood)"
```

```bash
python3 tests/moonbind/lua.py ./moonbind "$(which blood)"
```

The first one builds about 20 programs, and the last one tests `moonbind package`. [`run.py`](../../tests/moonbind/run.py) and `speed.py` test one program with the package
[`physics`](../../examples/moonbind/physics), which can also be [the one with wrappers written by hand](../../examples/moonbind/app).
