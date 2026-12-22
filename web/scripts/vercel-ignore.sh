#!/usr/bin/env bash
# Vercel "Ignored Build Step". Exit 0 = skip the build, exit 1 = build.
# The site reads snapshot data at runtime, so commits that touch only data/
# (the collection bot) do not need a deploy. Anything else builds.
set -u
prev="${VERCEL_GIT_PREVIOUS_SHA:-}"
curr="${VERCEL_GIT_COMMIT_SHA:-HEAD}"
if [ -z "$prev" ]; then
  echo "No previous deployment SHA: building."
  exit 1
fi
# Vercel clones shallowly; fetch the previous deployment's commit if needed.
if ! git cat-file -e "$prev^{commit}" 2>/dev/null; then
  git fetch --quiet --depth=200 origin "$prev" 2>/dev/null || true
fi
if ! git cat-file -e "$prev^{commit}" 2>/dev/null; then
  echo "Previous deployment commit $prev not available: building."
  exit 1
fi
# Paths are relative to the repo root.
code_changes="$(git diff --name-only "$prev" "$curr" | grep -v '^data/' || true)"
if [ -z "$code_changes" ]; then
  echo "Only data/ changed since $prev: skipping build."
  exit 0
fi
echo "Code or content changed since $prev:"
echo "$code_changes" | head -20
exit 1
