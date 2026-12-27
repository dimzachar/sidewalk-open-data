#!/usr/bin/env bash
# Print "run=<id>" when a pull request of this repository was tested with exactly these files and passed. Print "run=" when none was, or when it is not sure.
# Usage: scripts/tested_run.sh <git tree>     Needs GH_TOKEN and GITHUB_REPOSITORY. The run holds the build, as build-<tree>.
set -uo pipefail
tree=$1 repo=repos/$GITHUB_REPOSITORY
runs=$(gh api "$repo/actions/artifacts?name=build-$tree&per_page=20" --jq '.artifacts[] | select(.expired | not) | .workflow_run.id') || runs=
for run in $runs; do
  # the same workflow, of a branch of this repository and not of a copy that somebody else changed
  ours=$(gh api "$repo/actions/runs/$run" --jq 'select(.path == ".github/workflows/publish.yml" and .event == "pull_request" and .head_repository.full_name == .repository.full_name) | .id') || continue
  [ "$ours" = "$run" ] || continue
  # the job "test" is green only when every part passed
  passed=$(gh api "$repo/actions/runs/$run/jobs?per_page=100" --jq '[.jobs[] | select(.name == "test") | .conclusion] == ["success"]') || continue
  if [ "$passed" = true ]; then echo "run=$run"; exit 0; fi
done
echo "run="
