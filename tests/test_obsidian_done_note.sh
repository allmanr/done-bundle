#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

export HOME="$TMP_DIR/home"
mkdir -p "$HOME"
VAULT="$TMP_DIR/vault"
mkdir -p "$VAULT"

REPO="$TMP_DIR/greenlit"
mkdir -p "$REPO"

git init "$REPO" >/dev/null
git -C "$REPO" config user.email "test@example.com"
git -C "$REPO" config user.name "Test User"
printf 'root\n' > "$REPO/README.md"
git -C "$REPO" add README.md
git -C "$REPO" commit -m "init" >/dev/null
mkdir -p "$REPO/.worktrees"
git -C "$REPO" worktree add "$REPO/.worktrees/task-ci-previews" >/dev/null 2>&1

pushd "$REPO/.worktrees/task-ci-previews" >/dev/null
cat <<'EOF_NOTE' | "$ROOT/bin/obsidian-done-note" --vault "$VAULT" --agent codex --session-id thread-1 >/dev/null
## What Changed
- Added preview environment plumbing for customer demos.

## Key Decisions
- Keep Vercel preview deploys on pull requests.

## Open Questions
- Should demo mode also seed history?

## Next Steps
- Validate the next preview build.

## Risks or Watchouts
- Preview credentials can drift from production.
EOF_NOTE
popd >/dev/null

pushd "$REPO" >/dev/null
cat <<'EOF_NOTE' | "$ROOT/bin/obsidian-done-note" --vault "$VAULT" --agent codex --session-id thread-1 >/dev/null
## What Changed
- Reviewed the preview changes and documented rollout notes.

## Key Decisions
- Keep rollout notes in the repo.

## Open Questions
- None.

## Next Steps
- None.

## Risks or Watchouts
- None.
EOF_NOTE
popd >/dev/null

INDEX="$VAULT/AI Sessions/INDEX.md"
OPEN_LOOPS="$VAULT/AI Sessions/OPEN-LOOPS.md"
THREADS="$VAULT/AI Sessions/THREADS.md"
BY_REPO="$VAULT/AI Sessions/By Repo/greenlit.md"
BY_AGENT="$VAULT/AI Sessions/By Agent/codex.md"
JSONL="$VAULT/AI Sessions/sessions.jsonl"
SQLITE="$VAULT/AI Sessions/sessions.sqlite"

test -f "$INDEX"
test -f "$OPEN_LOOPS"
test -f "$THREADS"
test -f "$BY_REPO"
test -f "$BY_AGENT"
test -f "$JSONL"
test -f "$SQLITE"

rg -q 'status:`open`' "$INDEX"
rg -q 'thread-1' "$THREADS"
rg -q 'demo mode also seed history' "$OPEN_LOOPS"
rg -q '"repo": "greenlit"' "$JSONL"
rg -q '"conversation_id": "thread-1"' "$JSONL"
rg -q 'worktree_name: "task-ci-previews"' "$VAULT/AI Sessions"/20*/*/*.md

python3 - "$SQLITE" <<'PY'
import sqlite3
import sys

db = sqlite3.connect(sys.argv[1])
session_count = db.execute("select count(*) from sessions").fetchone()[0]
loop_count = db.execute("select count(*) from open_loops").fetchone()[0]
assert session_count == 2, session_count
assert loop_count == 3, loop_count
PY
