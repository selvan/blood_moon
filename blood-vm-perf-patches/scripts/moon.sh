#!/usr/bin/env bash
# moon.sh: build this checkout of Blood Moon with the released Blood compiler, then run its tests. Needs git, curl,
# Clang and LLD 16+. The result is .work/bm-current.
. "$(dirname "$0")/lib.sh"
seed=$("$ROOT/scripts/seed.sh")
cd "$MOON"
say "building Blood Moon with $("$seed/blood" --version)"
"$seed/blood" build --opt 3 --lto thin -o "$WORK/bm-current"
"$seed/blood" test | tail -1
"$WORK/bm-current" run tests/lua55_conformance.lua | tail -1
"$WORK/bm-current" run tests/pls_conformance.pls | tail -1
say "done: $WORK/bm-current run file.lua"
