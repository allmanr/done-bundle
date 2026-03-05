# done-bundle

Portable `/done` + `/start` installer for Codex, Claude Code, Gemini CLI, and Copilot CLI.

## What is done-bundle?

`done-bundle` provides a unified `/done` and `/start` workflow across multiple AI coding assistants (Codex, Claude, Gemini, and GitHub Copilot CLI). `/done` captures a structured handoff note at the end of a session. `/start` loads the latest unresolved context for the current repo so you can resume quickly.

## Features

- **Universal compatibility**: Works seamlessly with Codex, Claude Code, Gemini CLI, and Copilot CLI
- **Automatic context detection**: Auto-detects the AI agent, session ID, repository, branch, and commit information
- **Structured session notes**: Generates consistent markdown notes with sections for changes, decisions, questions, next steps, and risks
- **Obsidian integration**: Saves notes directly to your vault with rich metadata (tags, timestamps, git context)
- **Index integrity automation**: Rebuilds `AI Sessions/INDEX.md` from source notes on every `/done` write
- **Open-loop rollups**: Maintains `AI Sessions/OPEN_LOOPS.md` from unresolved `Open Questions` + `Next Steps`
- **Resume context generation**: `obsidian-done-note --resume` produces repo-specific restart context for `/start`
- **One-line installation**: Simple curl-based installer with support for pinned or latest versions

## How It Works

1. **Install**: Run the one-line installer to deploy `/done` + `/start` skill/prompt templates to each AI CLI's configuration directory and install the `obsidian-done-note` helper script
2. **Code**: Work with your AI assistant (Codex, Claude, Gemini, or Copilot) on any project
3. **Wrap up**: Invoke `/done` when you're ready to finish the session
4. **Capture**: The AI agent generates a structured handoff note summarizing what changed, key decisions, open questions, next steps, and risks
5. **Save**: The note is automatically written to your Obsidian vault at `AI Sessions/YYYY/YYYY-MM-DD/` with full session metadata
6. **Rebuild**: `AI Sessions/INDEX.md` and `AI Sessions/OPEN_LOOPS.md` are refreshed automatically from note contents
7. **Resume**: Invoke `/start` next session to load unresolved context for the active repo

## Maintenance commands

```bash
# Rebuild INDEX.md from all session notes
$HOME/.local/bin/obsidian-done-note --reindex

# Rebuild OPEN_LOOPS.md from all session notes
$HOME/.local/bin/obsidian-done-note --refresh-open-loops

# Print repo-specific resume context (auto-detect repo from cwd)
$HOME/.local/bin/obsidian-done-note --resume

# Print resume context for an explicit repo
$HOME/.local/bin/obsidian-done-note --resume --repo greenlit
```

## One-line install (pinned, recommended)

```bash
curl -fsSL https://raw.githubusercontent.com/allmanr/done-bundle/v0.1.0/install.sh | bash -s -- --ref v0.1.0 --vault "/path/to/YourVault"
```

## One-line install (latest main)

```bash
curl -fsSL https://raw.githubusercontent.com/allmanr/done-bundle/main/install.sh | bash -s -- --vault "/path/to/YourVault"
```

## Local install

```bash
./install.sh --vault "/path/to/YourVault"
```

If you skip `--vault`, installer writes `${XDG_CONFIG_HOME:-~/.config}/obsidian-done/config.env` with a default path you can edit.
