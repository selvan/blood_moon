#!/usr/bin/env bash
# bench.sh [RUNS]: Blood Moon before the fixes (STOCK_COMMIT), then this checkout; same optimisation flags for all.
# Run scripts/moon.sh first. After scripts/build.sh there is one more column: the @musttail handlers and the patched
# compiler. Set LUA=/path/to/lua5.5 to put C Lua in the first column.
. "$(dirname "$0")/lib.sh"
runs=${1:-15}
seed=$("$ROOT/scripts/seed.sh")
new=$WORK/blood-vm-perf
[ -x "$WORK/bm-current" ] || die "run scripts/moon.sh first"
if [ ! -d "$WORK/moon-stock" ]; then
  # The one patch it needs to build with this compiler.
  checkout "$WORK/moon-stock" "$MOON" "$STOCK_COMMIT" "$ROOT/patches/build_fix"
fi
flags="--opt 3 --lto thin"
(cd "$WORK/moon-stock" && "$seed/blood" build $flags -o "$WORK/bm-stock")
builds=("stock=$WORK/bm-stock run" "current=$WORK/bm-current run")
if [ -x "$new" ]; then
  # Always from the current commit. Uncommitted changes are not in it.
  rm -rf "$WORK/moon-musttail"
  checkout "$WORK/moon-musttail" "$MOON" "$(git -C "$MOON" rev-parse HEAD)" "$ROOT/patches/musttail"
  (cd "$WORK/moon-musttail" && BLOOD_STD_STORE=$WORK/std-store "$new" build $flags -o "$WORK/bm-musttail")
  "$WORK/bm-musttail" run "$WORK/moon-musttail/tests/lua55_conformance.lua" | tail -1
  # 3 million iterations on a small stack: fails if a handler's tail call were an ordinary call.
  (ulimit -s 512; "$WORK/bm-musttail" run "$ROOT/bench/tabloop.lua")
  builds+=("+musttail=$WORK/bm-musttail run")
fi
python3 -I "$ROOT/bench/bench.py" -n "$runs" ${LUA:+"C-Lua=$LUA"} "${builds[@]}"
