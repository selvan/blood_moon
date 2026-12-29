#!/usr/bin/env bash
# rebase-check.sh [REF]: do the compiler patches still apply to upstream REF (default: the newest vX.Y.Z tag)?
. "$(dirname "$0")/lib.sh"
ref=${1:-$(git ls-remote --tags --refs "$BLOOD_REPO" 'v[0-9]*' | sed 's#.*refs/tags/##' | grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -1)}
[ -n "$ref" ] || die "no release tag found in $BLOOD_REPO"
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
git init -q "$dir"
# The pinned commit too: `git am -3` needs the blobs the patches were made from.
git -C "$dir" fetch -q --depth 1 "$BLOOD_REPO" "$BLOOD_COMMIT"
git -C "$dir" fetch -q --depth 1 "$BLOOD_REPO" "$ref"
git -C "$dir" checkout -q FETCH_HEAD
if git -C "$dir" -c user.name=check -c user.email=check@localhost am -3 "$ROOT"/patches/blood/*.patch; then
  say "the patches apply to $ref ($(git -C "$dir" rev-parse --short FETCH_HEAD))"
else
  git -C "$dir" diff --name-only --diff-filter=U | sed 's/^/conflict: /' >&2
  die "the patches need a rebase onto $ref"
fi
