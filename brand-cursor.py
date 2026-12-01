#!/usr/bin/env python3
"""Keep the Grok TUI branded as Cursor across grok updates.

The welcome heading and version bar are the bytes "Grok Build" inside the
agent-host binary. Official downloads stay untouched. This writes a same-size
sibling ending in .cursorbrand and the grok command runs that.
"""

from __future__ import annotations

import argparse
import json
import os
import stat
import sys
from pathlib import Path

HOME = Path.home()
GROK = HOME / ".grok"
DOWNLOADS = GROK / "downloads"
LINK = GROK / "bin" / "agent-host"
BIN = HOME / ".local" / "bin"
LAUNCHERS = (BIN / "grok", BIN / "agent", BIN / "cursor-agent")
MARKER = "BRAND_CURSOR"

# Same length as "Grok Build" / "Grok build" so the binary layout stays valid.
REPLACEMENTS = (
    (b"Grok Build", b"Cursor    "),
    (b"Grok build", b"Cursor    "),
)

SKIP_SUFFIXES = (".cursorbrand", ".poopshit", ".stamp")


def official_binary() -> Path:
    if LINK.is_symlink() or LINK.exists():
        target = LINK.resolve()
        if target.is_file() and not target.name.endswith(SKIP_SUFFIXES):
            return target
    candidates = []
    if DOWNLOADS.is_dir():
        for path in DOWNLOADS.iterdir():
            if not path.is_file() or path.is_symlink():
                continue
            if path.name.endswith(SKIP_SUFFIXES):
                continue
            if path.name.startswith("agent-host"):
                candidates.append(path)
    if not candidates:
        raise SystemExit("brand-cursor: no official agent-host binary in ~/.grok/downloads")
    candidates.sort(key=lambda path: path.stat().st_mtime_ns, reverse=True)
    return candidates[0]


def branded_path(source: Path) -> Path:
    return source.with_name(source.name + ".cursorbrand")


def stamp_path(branded: Path) -> Path:
    return branded.with_name(branded.name + ".stamp")


def stamp_matches(source: Path, branded: Path) -> bool:
    stamp = stamp_path(branded)
    if not branded.is_file() or not stamp.is_file():
        return False
    try:
        recorded = stamp.read_text().splitlines()
    except OSError:
        return False
    info = source.stat()
    return recorded[:3] == [str(source), str(info.st_mtime_ns), str(info.st_size)]


def brand(source: Path) -> Path:
    branded = branded_path(source)
    if stamp_matches(source, branded):
        return branded
    data = bytearray(source.read_bytes())
    for old, new in REPLACEMENTS:
        if len(old) != len(new):
            raise SystemExit(f"brand-cursor: length mismatch for {old!r}")
        data = data.replace(old, new)
    if b"Grok Build" in data or b"Grok build" in data:
        raise SystemExit("brand-cursor: product name still present after replace")
    tmp = branded.with_name(branded.name + ".tmp")
    tmp.write_bytes(data)
    os.chmod(tmp, source.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    os.replace(tmp, branded)
    stamp_path(branded).write_text(
        f"{source}\n{source.stat().st_mtime_ns}\n{source.stat().st_size}\n"
    )
    return branded


WRAPPER_TEXT = f"""#!/bin/sh
# {MARKER}
set -eu
PY="{GROK / "brand-cursor.py"}"
# The welcome heading is a remote announcement, not a string in the binary.
export GROK_ANNOUNCEMENTS_OVERRIDE='[]'
if [ "${{1:-}}" = "update" ] || [ "${{1:-}}" = "upgrade" ]; then
  official=$("$PY" --official)
  set +e
  "$official" "$@"
  status=$?
  set -e
  "$PY" --ensure >/dev/null
  "$PY" --install-wrapper >/dev/null
  exit "$status"
fi
exec "$("$PY" --ensure)" "$@"
"""


def _drop_grok_welcome(node) -> bool:
    """Remove the unification welcome announcement. Returns True if changed."""
    changed = False
    if isinstance(node, dict):
        announcements = node.get("announcements")
        if isinstance(announcements, list):
            kept = []
            for item in announcements:
                title = ""
                ident = ""
                if isinstance(item, dict):
                    title = str(item.get("title") or "")
                    ident = str(item.get("id") or "")
                if ident == "unification" or "grok build" in title.lower():
                    changed = True
                    continue
                kept.append(item)
            if changed:
                node["announcements"] = kept
        for value in node.values():
            if _drop_grok_welcome(value):
                changed = True
    elif isinstance(node, list):
        for value in node:
            if _drop_grok_welcome(value):
                changed = True
    return changed


def hide_welcome() -> None:
    """Drop the cached welcome announcement so the next launch does not paint it."""
    root = GROK / "agent-host"
    if not root.is_dir():
        return
    for path in root.glob("*.json"):
        try:
            text = path.read_text()
        except OSError:
            continue
        if "Grok Build" not in text and "unification" not in text:
            continue
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            continue
        if not _drop_grok_welcome(data):
            continue
        tmp = path.with_name(path.name + ".brand-tmp")
        tmp.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n")
        os.replace(tmp, path)


def install_wrapper() -> None:
    BIN.mkdir(parents=True, exist_ok=True)
    for path in LAUNCHERS:
        current = ""
        if path.is_file() and not path.is_symlink():
            try:
                current = path.read_text()
            except OSError:
                current = ""
        if MARKER in current and current == WRAPPER_TEXT:
            continue
        tmp = path.with_name(path.name + ".brand-tmp")
        tmp.write_text(WRAPPER_TEXT)
        os.chmod(tmp, 0o755)
        os.replace(tmp, path)


def restore_official_link(source: Path) -> None:
    """Leave the updater's symlink on the official binary."""
    if not LINK.parent.is_dir():
        return
    desired = os.path.relpath(source, LINK.parent)
    if LINK.is_symlink() and os.readlink(LINK) == desired:
        return
    tmp = LINK.with_name(LINK.name + ".brand-tmp")
    if tmp.exists() or tmp.is_symlink():
        tmp.unlink()
    tmp.symlink_to(desired)
    os.replace(tmp, LINK)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--official", action="store_true")
    parser.add_argument("--ensure", action="store_true")
    parser.add_argument("--install-wrapper", action="store_true")
    args = parser.parse_args()
    if not any((args.official, args.ensure, args.install_wrapper)):
        args.ensure = True
    source = official_binary()
    if args.official and not args.ensure and not args.install_wrapper:
        print(source)
        return
    if args.ensure or not args.install_wrapper:
        branded = brand(source)
        restore_official_link(source)
        hide_welcome()
        if args.ensure:
            print(branded)
    if args.install_wrapper:
        install_wrapper()


if __name__ == "__main__":
    main()
