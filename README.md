# done-bundle

Portable `/done` installer for Codex, Claude Code, Gemini CLI, and Copilot CLI.

## What is done-bundle?

`done-bundle` provides a unified `/done` command across multiple AI coding assistants (Codex, Claude, Gemini, and GitHub Copilot CLI). When invoked at the end of a coding session, it captures session context and generates a structured handoff note saved directly to your Obsidian vault—helping you maintain continuity across sessions and projects.

## Features

- **Universal compatibility**: Works seamlessly with Codex, Claude Code, Gemini CLI, and Copilot CLI
- **Automatic context detection**: Auto-detects the AI agent, session ID, repository, branch, and commit information
- **Structured session notes**: Generates consistent markdown notes with sections for changes, decisions, questions, next steps, and risks
- **Obsidian integration**: Saves notes directly to your vault with rich metadata (tags, timestamps, git context)
- **Session indexing**: Maintains a searchable index of all AI sessions for easy reference
- **One-line installation**: Simple curl-based installer with support for pinned or latest versions

## How It Works

1. **Install**: Run the one-line installer to deploy the `/done` skill/prompt templates to each AI CLI's configuration directory and install the `obsidian-done-note` helper script
2. **Code**: Work with your AI assistant (Codex, Claude, Gemini, or Copilot) on any project
3. **Wrap up**: Invoke `/done` when you're ready to finish the session
4. **Capture**: The AI agent generates a structured handoff note summarizing what changed, key decisions, open questions, next steps, and risks
5. **Save**: The note is automatically written to your Obsidian vault at `AI Sessions/YYYY/YYYY-MM-DD/` with full session metadata
6. **Index**: An entry is added to `AI Sessions/INDEX.md` for quick navigation across all sessions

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
