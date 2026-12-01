---
description: Ask about one client - status, prep the next session, draft a check-in, or check for drift.
argument-hint: "<client> [status|prep|check-in|drift]"
---
**Find your sources first.** S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`. Run `S where --client "<client>"` and use the places it prints, following `sbaic-rules` > Finding things. If a place you need shows NO LINK, NOT SET or BROWSER and the browser can't reach it, stop and tell the consultant which one and the fix it prints; don't conclude the thing doesn't exist.


S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`.

1. Find the client from `$ARGUMENTS` in `ledger/clients.csv`. Refresh its card's ledger block: `S card <client>`.
2. Hand the question to the `client-agent` with the client folder path and the mode (default: status; "prep" before a meeting; "check-in" for an email; "drift" for problems).
3. Show its answer. A check-in draft goes to `outbox/CLIENT_EMAILS_<today>.md`, numbered, and is sent only when the consultant approves its number.
