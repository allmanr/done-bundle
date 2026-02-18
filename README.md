# done-bundle

Portable `/done` installer for Codex, Claude Code, Gemini CLI, and Copilot CLI.

## One-line install

```bash
curl -fsSL https://raw.githubusercontent.com/allmanr/done-bundle/main/install.sh | bash -s -- --vault "/path/to/YourVault"
```

## Local install

```bash
./install.sh --vault "/path/to/YourVault"
```

If you skip `--vault`, installer writes `${XDG_CONFIG_HOME:-~/.config}/obsidian-done/config.env` with a default path you can edit.
