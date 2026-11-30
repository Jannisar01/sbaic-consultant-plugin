#!/usr/bin/env python3
"""PostToolUse lint for client-facing text in SBAIC workspaces.

Runs after Claude writes or edits a client-facing file:
  - anything under a meeting's brief/ folder
  - anything under outbox/ (email drafts)
  - files named *email*, *Email*, CLIENT_EMAILS_*, *_Brief.html, *final_report*, *recap*

Flags: em/en dashes, apologies, internal-only talk, and unlabeled certainty
words. It reports back to Claude so the text gets fixed before the consultant
sees it. Extra phrases can be added in .sbaic/config.json -> lint.extra_banned_phrases.
"""
import json
import re
import sys
from pathlib import Path

RULES = [
    (r"[—–]", "em or en dash (use a comma, period or plain hyphen)"),
    (r"\b(sorry|apologi[sz]e|apologies|my fault|my bad|i dropped the ball)\b", "apology (client emails never apologize)"),
    (r"\b(non[- ]?compete|paid work|side (gig|project)|internal only|between us)\b", "internal-only topic"),
    (r"\b(guarantee[sd]?|definitely will|will definitely|100% (sure|certain))\b", "overconfident claim (use 'to validate' language)"),
    (r"\b(seamless(ly)?|revolutionary|game[- ]changer|cutting[- ]edge)\b", "tool hype"),
]

CLIENT_FACING = re.compile(r"(email|recap|final_report|_brief\.html|client_emails_)", re.I)


def find_root(start: Path):
    for p in [start, *start.parents]:
        if (p / ".sbaic" / "config.json").is_file():
            return p
    return None


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return
    tin = data.get("tool_input", {}) or {}
    fp = tin.get("file_path")
    if not fp:
        return
    path = Path(fp)
    if not path.is_absolute():
        path = Path(data.get("cwd") or ".") / path
    root = find_root(path.parent.resolve())
    if not root or not path.is_file():
        return
    parts = [x.lower() for x in path.parts]
    facing = "brief" in parts[:-1] or "outbox" in parts[:-1] or CLIENT_FACING.search(path.name)
    if not facing or path.suffix.lower() not in (".md", ".txt", ".html", ".htm"):
        return
    text = path.read_text(encoding="utf-8", errors="ignore")
    if path.suffix.lower() in (".html", ".htm"):
        text = re.sub(r"<(style|script)[^>]*>.*?</\1>", " ", text, flags=re.S | re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        text = text.replace("&mdash;", "—").replace("&ndash;", "–")
    rules = list(RULES)
    try:
        cfg = json.loads((root / ".sbaic" / "config.json").read_text(encoding="utf-8"))
        for ph in cfg.get("lint", {}).get("extra_banned_phrases", []):
            rules.append((re.escape(ph), f"banned phrase '{ph}'"))
    except Exception:
        pass
    hits = []
    for i, line in enumerate(text.splitlines(), 1):
        for pat, why in rules:
            m = re.search(pat, line, re.I)
            if m:
                hits.append(f"line {i}: {why}: \"{line.strip()[:90]}\"")
    if hits:
        reason = (f"Client-text check on {path.name} found {len(hits)} issue(s). Fix them before showing "
                  "the consultant:\n" + "\n".join(hits[:15]))
        print(json.dumps({"decision": "block", "reason": reason}))


if __name__ == "__main__":
    main()
