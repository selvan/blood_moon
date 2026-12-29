#!/usr/bin/env bash
# build.sh: fetch Blood, apply the patches, build the compiler. Needs git, curl, Clang and LLD 16+ and about 5 GB
# of free RAM. BLOOD_BUILD_FLAGS=--release builds a faster compiler; that was killed on a busy 15 GB machine.
. "$(dirname "$0")/lib.sh"
seed=$("$ROOT/scripts/seed.sh")
[ -d "$WORK/blood" ] || checkout "$WORK/blood" "$BLOOD_REPO" "$BLOOD_COMMIT" "$ROOT/patches/blood"
cd "$WORK/blood"
say "building the patched compiler"
"$seed/blood" build ${BLOOD_BUILD_FLAGS:---dev} blood.drive.main -o "$WORK/blood-vm-perf"
# The patched compiler reads std/ from this store: the released one holds an older wire format.
rm -rf "$WORK/std-store" && mkdir -p "$WORK/std-store"
"$WORK/blood-vm-perf" build --std-store "$WORK/std-store"
say "done. To use it anywhere:"
echo "export BLOOD_STD_STORE='$WORK/std-store'"
echo "'$WORK/blood-vm-perf' build ..."
