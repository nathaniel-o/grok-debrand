# Grok TUI de-brand

This replaces the visible "Grok Build" name in the Grok Build terminal UI with Cursor, and removes the "Welcome to the new Grok Build!" announcement. The official `agent-host` download is left untouched so `grok update` still works.

Nothing in other projects is part of this. Copy these files onto each machine.

## Tracked files

- `brand-cursor.py` patches a same-size copy of whatever `agent-host` that machine downloaded, installs the `agent`, `grok`, and `cursor-agent` launchers, and clears the cached welcome announcement.
- `hooks/brand-cursor.json` puts those launchers back if an update replaces them.
- `config.toml` drops the `grok` token from the title bar. Merge it into an existing `~/.grok/config.toml` instead of replacing that file.

## Install

After Grok is installed:

```sh
mkdir -p ~/.grok/hooks
cp brand-cursor.py ~/.grok/brand-cursor.py
cp hooks/brand-cursor.json ~/.grok/hooks/brand-cursor.json
python3 ~/.grok/brand-cursor.py --install-wrapper
```

That writes `~/.local/bin/agent`, `grok`, and `cursor-agent` with that machine's home path, then builds the branded binary from the local download. Quit the TUI and start `agent` again.

Title bar, merged into `~/.grok/config.toml`:

```toml
[ui.notifications.title]
enabled = true
items = ["action-required", "spinner", "activity", "session-name"]
```

## Leave these on the machine

The script rebuilds them. Do not copy or commit them.

- `~/.grok/downloads/agent-host-*.cursorbrand` and its `.stamp`
- the three launchers under `~/.local/bin/`
- the statsig and remote-settings JSON caches
