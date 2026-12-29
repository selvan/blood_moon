#!/usr/bin/env bash
# seed.sh: download the released compiler that builds the patched one, check its SHA-256, print its directory.
. "$(dirname "$0")/lib.sh"
case "$(uname -s)-$(uname -m)" in
  Linux-x86_64) p=linux-x86_64 ;;
  Linux-aarch64 | Linux-arm64) p=linux-arm64 ;;
  Darwin-arm64) p=macos-arm64 ;;
  *) die "no released compiler for $(uname -s) $(uname -m)" ;;
esac
f=blood-${BLOOD_TAG#v}-$p.tar.gz
want=$(awk -v f="$f" '{ n = $2; sub(/^\*/, "", n); if (n == f) print $1 }' "$ROOT/SEED_SHA256SUMS")
[ -n "$want" ] || die "no pinned SHA-256 for $f"
dir=$WORK/seed
mkdir -p "$dir"
if [ ! -x "$dir/blood" ]; then
  curl -fsSL --retry 3 -o "$dir/$f" "$BLOOD_REPO/releases/download/$BLOOD_TAG/$f"
  [ "$(sha256 "$dir/$f")" = "$want" ] || die "$f does not match its pinned SHA-256"
  tar -xzf "$dir/$f" -C "$dir"
  bin=$(find "$dir" -name blood -type f | head -1)
  [ -n "$bin" ] || die "$f holds no blood binary"
  [ "$bin" = "$dir/blood" ] || cp "$(dirname "$bin")"/blood* "$dir/"
fi
echo "$dir"
