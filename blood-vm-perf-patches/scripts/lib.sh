# Shared by the scripts. WORK holds everything they download or build. The dot keeps Blood from reading it as source.
set -euo pipefail
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
MOON=$(cd "$ROOT/.." && pwd)
WORK=${WORK:-$ROOT/.work}
. "$ROOT/UPSTREAM"
mkdir -p "$WORK"
say() { printf '== %s\n' "$*" >&2; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }
sha256() { if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }

# checkout DIR REPO REF PATCHDIR...: a fresh clone of REF with the patches applied by `git am -3`.
checkout() {
  local dir=$1 series; shift
  [ ! -e "$dir" ] || die "$dir already exists; remove it or set WORK"
  say "cloning $1 at $2"
  git init -q "$dir"
  git -C "$dir" fetch -q --depth 1 "$1" "$2"
  git -C "$dir" checkout -q -b vm-perf FETCH_HEAD
  shift 2
  for series in "$@"; do
    git -C "$dir" -c user.name=patches -c user.email=patches@localhost am -3 "$series"/*.patch
  done
}
