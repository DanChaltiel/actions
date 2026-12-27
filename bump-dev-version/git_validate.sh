#!/usr/bin/env bash
set -euo pipefail

fail() { echo "::error::$*" >&2; exit 1; }

case "$CREATE_TAG" in true|false) ;; *) fail "create-tag must be true or false";; esac
case "$UPDATE_README" in true|false) ;; *) fail "update-readme must be true or false";; esac
if [ "$UPDATE_README" = true ] && [ "$CREATE_TAG" != true ]; then
  fail "update-readme requires create-tag: true"
fi

[ -z "$(git rev-parse --show-prefix)" ] || fail "Run from the repository root"
branch=$(git symbolic-ref --quiet --short HEAD) || fail "Check out a named branch, not a detached HEAD"
remote_head=$(git ls-remote --symref origin HEAD)
default_branch=$(echo "$remote_head" | awk '$1 == "ref:" && $3 == "HEAD" { sub(/^refs\/heads\//, "", $2); print $2 }')
remote_sha=$(echo "$remote_head" | awk '$2 == "HEAD" && $1 != "ref:" { print $1 }')
[ -n "$default_branch" ] || fail "Cannot determine the default branch of origin"
[ "$branch" = "$default_branch" ] || fail "Expected default branch $default_branch, found $branch"
[ "$(git rev-parse HEAD)" = "$remote_sha" ] || fail "Local HEAD does not match origin HEAD"
[ -z "$(git status --porcelain --untracked-files=all)" ] || fail "Working tree and index must be clean"
git ls-files --error-unmatch DESCRIPTION >/dev/null || fail "DESCRIPTION must be tracked"
[ -f DESCRIPTION ] || fail "DESCRIPTION is missing"
if [ "$UPDATE_README" = true ]; then
  git ls-files --error-unmatch README.md >/dev/null || fail "README.md must be tracked"
  [ -f README.md ] || fail "README.md is missing"
fi

skip=false
if git log -1 --format=%B | git interpret-trailers --parse | grep -Fxq 'Bump-Dev-Version: true'; then
  skip=true
elif [ "$(git log -1 --format=%an)" = 'github-actions[bot]' ] &&
     git log -1 --format=%s | grep -Eq '^Update dev version( to v[0-9]+([.-][0-9]+)+)? \(Github Actions\)$'; then
  # Recognize existing v3 bump commits as well.
  skip=true
fi

if [ "$skip" = true ]; then
  echo "::notice::HEAD is already a version bump; leaving it unchanged."
fi
echo "skip=$skip" >> "$GITHUB_OUTPUT"
echo "branch=$branch" >> "$GITHUB_OUTPUT"
echo "sha=$remote_sha" >> "$GITHUB_OUTPUT"
