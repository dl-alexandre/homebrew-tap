#!/usr/bin/env bash
# check-ci-health.sh — Check GitHub Actions CI status across all remote repos
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OWNER="dl-alexandre"
DAYS=7

# Parse options
while [[ $# -gt 0 ]]; do
  case "$1" in
    --days|-d) DAYS="$2"; shift 2 ;;
    --failed-only|-f) FAILED_ONLY=1; shift ;;
    --help|-h) cat <<'USAGE'; exit 0 ;;
Usage: scripts/check-ci-health.sh [options]

Check recent GitHub Actions run status across all tool repos.

Options:
  -d, --days N         Look back N days (default: 7)
  -f, --failed-only    Only show repos with failed runs

Reports the most recent run for each workflow, flagging failures.
Requires: gh CLI authenticated.
USAGE
    *) echo "Unknown option: $1"; exit 1 ;;
  esac
done

# Collect all repo names from .gitmodules (filtering to actual tool repos)
REPOS=()
parent_url="$(git -C "$ROOT" remote get-url origin)"
parent_repo="${parent_url##*/}"
parent_repo="${parent_repo%.git}"
REPOS+=("$parent_repo")
while IFS= read -r line; do
  url="$(echo "$line" | awk '{print $2}')"
  if echo "$url" | grep -q "github.com/$OWNER"; then
    repo="$(echo "$url" | sed "s|https://github.com/$OWNER/||;s|git@github.com:$OWNER/||;s/.git$//")"
    REPOS+=("$repo")
  fi
done < <(
  git -C "$ROOT" config -f .gitmodules --get-regexp '^submodule\..*\.url$' | sort -u
)

echo "Checking ${#REPOS[@]} repos for runs in the last $DAYS days..."
echo ""

FAILURES=0

for repo in "${REPOS[@]}"; do
  # Get recent runs and inspect only the latest run for each workflow. Historical
  # failures are useful for debugging, but they should not keep fleet health red
  # after a newer run has passed.
  since="$(date -u -v-${DAYS}d +%Y-%m-%d 2>/dev/null || date -u -d "${DAYS} days ago" +%Y-%m-%d)"
  if ! runs_json="$(gh api --method GET "repos/$OWNER/$repo/actions/runs" -f created=">$since" -F per_page=100)"; then
    echo "❌ $repo — unable to fetch workflow runs" >&2
    FAILURES=$((FAILURES + 1))
    continue
  fi

  latest_runs="$(jq --arg repo "$repo" --arg parent_repo "$parent_repo" '
    [.workflow_runs[]
      # The event policy deliberately blocks other actors from this workflow.
      | select(
          (.path == ".github/workflows/dependabot-auto-merge.yml"
           and .event == "pull_request_target"
           and .actor.login != "dependabot[bot]"
           and .conclusion == "startup_failure") | not)
      # Fleet Health reports our failures and would carry its old status forward.
      | select(($repo == $parent_repo and .path == ".github/workflows/fleet-health.yml") | not)]
    | [group_by(.name)[] | max_by(.created_at)]
  ' <<< "$runs_json")"
  if [[ "$latest_runs" == "[]" ]]; then
    [[ "${FAILED_ONLY:-}" == "1" ]] || echo "    $repo  — no recent runs"
    continue
  fi

  failed_count="$(echo "$latest_runs" | jq '[.[] | select(.conclusion == "failure" or .conclusion == "timed_out" or .conclusion == "action_required" or .conclusion == "startup_failure")] | length')"

  if [[ "$failed_count" -gt 0 ]]; then
    echo "❌ $repo  ($failed_count workflow(s) currently failing)"
    echo "$latest_runs" | jq -r '.[] | select(.conclusion == "failure" or .conclusion == "timed_out" or .conclusion == "action_required" or .conclusion == "startup_failure") | "   \(.created_at) \(.event) \(.name) [\(.conclusion)]\n   \(.html_url)"'
    FAILURES=$((FAILURES + 1))
  else
    [[ "${FAILED_ONLY:-}" == "1" ]] || echo "✅ $repo  — no failures in latest runs"
  fi
done

echo ""
if [[ "$FAILURES" -eq 0 ]]; then
  echo "No failures detected across all repos."
else
  echo "$FAILURES repo(s) had failures in the last $DAYS days."
  exit 1
fi
