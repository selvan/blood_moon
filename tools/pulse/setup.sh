#!/usr/bin/env bash
# setup.sh: build Pulse. It uses Blood's own compiler as a library, which Blood allows only inside the
# compiler's workspace. So this fetches the compiler's source and builds Pulse there, all in WORK
# (blood-vm-perf-patches/.work by default). Run it again after a change in src: only Pulse is rebuilt.
. "$(dirname "${BASH_SOURCE[0]}")/../../blood-vm-perf-patches/scripts/lib.sh"
here=$MOON/tools/pulse
seed=$("$ROOT/scripts/seed.sh")
dir=$WORK/pulse
mkdir -p "$dir"
if [ ! -e "$dir/workspace/workspace.blood" ]; then
  rm -rf "$dir/blood" "$dir/workspace"
  checkout "$dir/blood" "$BLOOD_REPO" "$BLOOD_COMMIT"
  sh "$dir/blood/tools/stage-bootstrap-ws.sh" "$dir/staged"
  sed -i.old 's/\] }/, "pulse"] }/' "$dir/staged/workspace.blood"
  grep -q '"pulse"' "$dir/staged/workspace.blood" || die "can't add Pulse to $dir/staged/workspace.blood"
  mv "$dir/staged" "$dir/workspace"
fi
rm -rf "$dir/workspace/pulse"
cp -R "$here/src" "$dir/workspace/pulse"
cd "$dir/workspace"
say "building Pulse"
# Not --release: Blood refuses that for a program that holds only a part of its compiler.
"$seed/blood" build --dev --opt 2 "$@" pulse.main -o "$dir/pulse"
say "ready: tools/pulse/pulse game.blood -o game.lua"
