#!/usr/bin/env bash
# Stop on command errors, unset variables, or failed pipeline commands.
set -euo pipefail

# Report errors as GitHub Actions annotations.
fail() { echo "::error::$*" >&2; exit 1; }

# Recheck both HEADs to catch concurrent changes since validation.
remote_sha=$(git ls-remote --exit-code origin "refs/heads/$BRANCH" | cut -f1)
[ "$(git rev-parse HEAD)" = "$EXPECTED_SHA" ] && [ "$remote_sha" = "$EXPECTED_SHA" ] ||
  fail "Branch advanced during the action; refusing to publish"
[ "$(git symbolic-ref --quiet --short HEAD)" = "$BRANCH" ] || fail "Checked-out branch changed"

# Return the existing SHA without committing or pushing on a no-op.
if [ "$SKIP_BUMP" = true ]; then
  echo "sha=$EXPECTED_SHA" >> "$GITHUB_OUTPUT"
  echo "bumped=false" >> "$GITHUB_OUTPUT"
  exit 0
fi

# Stage only the intended files and ensure DESCRIPTION actually changed.
git diff --cached --quiet || fail "Unexpected staged changes"
git add -- DESCRIPTION
if [ "$UPDATE_README" = true ]; then
  git add -- README.md
fi
git diff --cached --quiet -- DESCRIPTION && fail "DESCRIPTION version did not change"

# Commit as the GitHub Actions bot and mark the commit for future no-ops.
# The identity applies only to this commit, not the repository configuration.
tag="v$VERSION"
git -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
    -c user.name="github-actions[bot]" commit \
    -m "Update dev version to $tag (GitHub Actions)" \
    -m "[skip ci]" \
    -m "Bump-Dev-Version: true"

# Publish only the intended branch and tag, without force or partial updates.
if [ "$CREATE_TAG" = true ]; then
  git tag "$tag"
  git push --atomic origin "HEAD:refs/heads/$BRANCH" "refs/tags/$tag:refs/tags/$tag"
else
  git push origin "HEAD:refs/heads/$BRANCH"
fi

# Report successful publication only after the push succeeds.
echo "sha=$(git rev-parse HEAD)" >> "$GITHUB_OUTPUT"
echo "bumped=true" >> "$GITHUB_OUTPUT"
