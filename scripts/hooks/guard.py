#!/usr/bin/env python3
"""PreToolUse guard for SBAIC workspaces.

1. Blocks any Write/Edit that would change an existing file inside a
   meeting's source/ folder (the raw record is never overwritten).
2. Blocks shell commands that delete or move things inside source/ folders
   or the client folders.
3. Before the director dashboard (config dashboard_path, or any
   *Dashboard*.html) is edited, saves <name>_backup_YYYY-MM-DD.html once a day.

Outside an SBAIC workspace it does nothing.
"""
import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path


def find_root(start: Path):
    for p in [start, *start.parents]:
        if (p / ".sbaic" / "config.json").is_file():
            return p
    return None


def deny(reason: str):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason}}))
    sys.exit(0)


def in_source(path: Path) -> bool:
    parts = [x.lower() for x in path.parts]
    return "source" in parts[:-1]


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return
    tool = data.get("tool_name", "")
    tin = data.get("tool_input", {}) or {}
    cwd = Path(data.get("cwd") or ".").resolve()
    root = find_root(cwd)

    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        fp = tin.get("file_path") or tin.get("notebook_path")
        if not fp:
            return
        path = Path(fp)
        if not path.is_absolute():
            path = (cwd / path)
        root = root or find_root(path.parent.resolve())
        if not root:
            return
        if in_source(path) and path.exists():
            deny(f"{path.name} is in a source/ folder. Source files are the raw record and are never "
                 "overwritten or edited. Write cleaned or derived versions to analysis/ instead.")
        cfg = {}
        try:
            cfg = json.loads((root / ".sbaic" / "config.json").read_text(encoding="utf-8"))
        except Exception:
            pass
        dash = cfg.get("dashboard_path") or ""
        is_dash = (dash and Path(dash).name.lower() == path.name.lower()) or \
            re.search(r"dashboard.*\.html$", path.name, re.I)
        if is_dash and path.exists() and "_backup_" not in path.name:
            backup = path.with_name(f"{path.stem}_backup_{dt.date.today().isoformat()}{path.suffix}")
            if not backup.exists():
                shutil.copy2(path, backup)
                print(json.dumps({"hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "additionalContext": f"Backed up {path.name} to {backup.name} before editing."}}))
        return

    if tool in ("Bash", "PowerShell"):
        if not root:
            return
        cmd = tin.get("command", "")
        destructive = re.search(r"(^|[\s;&|(])(rm|rmdir|del|erase|rd|mv|move|Remove-Item|Move-Item|ren|rename)(\s|$)", cmd, re.I)
        if destructive and re.search(r"[\\/]source([\\/\s\"']|$)", cmd, re.I):
            deny("This command deletes or moves something in a source/ folder. Source files are never "
                 "deleted or moved. Ask the consultant to do it by hand if it is really needed.")
        if re.search(r"(^|[\s;&|(])(rm|del|Remove-Item)\s.*(-r|-rf|/s|-Recurse)", cmd, re.I) and \
                re.search(r"(03_CLIENTS|Client_\d{3})", cmd):
            deny("Recursive delete inside the client folders is blocked by the SBAIC plugin.")


if __name__ == "__main__":
    main()
