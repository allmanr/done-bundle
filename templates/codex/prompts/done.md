---
description: Wrap up the current session and save a handoff note to Obsidian
---

Create an end-of-session handoff note for this conversation.

Requirements:
1. Generate concise markdown with these sections:
- `## What Changed`
- `## Key Decisions`
- `## Open Questions`
- `## Next Steps`
- `## Risks or Watchouts`

2. Make the first bullet under `## What Changed` a one-line session summary.

3. Mention concrete PR numbers, issue numbers, and file paths when relevant.

4. If a section has nothing to report, write `- None.`

5. Persist it by running:

```bash
cat <<'EOF_DONE_NOTE' | $HOME/.local/bin/obsidian-done-note
<session summary markdown>
EOF_DONE_NOTE
```

6. Reply with only:
`Saved <absolute-path>`
