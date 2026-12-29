#!/usr/bin/env bash
# check.sh: build examples/tail.blood with the patched compiler and run ten million mutual tail
# calls on a 256 KB stack, optimised and --dev; build it for wasm32 and, with node, run that too.
. "$(dirname "$0")/lib.sh"
new=$WORK/blood-vm-perf
[ -x "$new" ] || die "run scripts/build.sh first"
export BLOOD_STD_STORE=$WORK/std-store
cd "$ROOT/examples/tail"
for mode in --release --dev; do
  "$new" build $mode tail.main -o "$WORK/tail"
  code=0; (ulimit -s 256; "$WORK/tail") || code=$?
  [ "$code" = 42 ] || die "$mode: exit code $code, wanted 42"
  say "$mode ok"
done
"$new" build --target wasm32-unknown-unknown tail.main -o "$WORK/tail.wasm"
if command -v node >/dev/null; then
  node -e '
    const m = new WebAssembly.Module(require("fs").readFileSync(process.argv[1]));
    const imports = {};
    for (const i of WebAssembly.Module.imports(m)) (imports[i.module] ??= {})[i.name] = () => 0;
    const x = new WebAssembly.Instance(m, imports).exports;
    const main = x.main ?? x._start ?? x.blood_main;
    if (!main) throw new Error("exports: " + Object.keys(x));
    const r = main();
    if (r !== 42) throw new Error("wasm returned " + r);
  ' "$WORK/tail.wasm"
  say "wasm32 ok (ran in node $(node --version))"
else
  say "wasm32 built; no node to run it"
fi
