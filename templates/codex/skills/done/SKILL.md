---
name: done
description: Save a durable end-of-session handoff note to Obsidian. Use when the user invokes /done or asks to wrap up a coding session and capture what changed, decisions, open questions, and follow-ups.
---

# /done

1. Build a concise markdown handoff with these sections:
- `## What Changed`
- `## Key Decisions`
- `## Open Questions`
- `## Next Steps`
- `## Risks or Watchouts`

2. Keep content factual and specific to this session.
3. Make the first bullet under `## What Changed` a one-line session summary.
4. Mention concrete PR numbers, issue numbers, and file paths when relevant.
5. If a section has nothing to report, write `- None.`

6. Write the handoff to Obsidian by running this shell command with the generated markdown body:

```bash
cat <<'EOF_DONE_NOTE' | $HOME/.local/bin/obsidian-done-note
<session summary markdown>
EOF_DONE_NOTE
```

7. Reply with:
- The saved file path.
- A one-line summary.
