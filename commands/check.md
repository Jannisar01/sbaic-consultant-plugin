---
description: Find filing, brief, Next Steps and hours gaps across all clients.
---
**Find your sources first.** S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`. Run `S where` and use the places it prints, following `sbaic-rules` > Finding things. If a place you need shows NO LINK, NOT SET or BROWSER and the browser can't reach it, stop and tell the consultant which one and the fix it prints; don't conclude the thing doesn't exist.


Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py" validate`. Summarize the gaps in a few lines, most urgent first (unfiled transcripts, sessions not logged, active clients with a blank agenda, clients near the hours cap, stale contact). Offer the command that fixes each kind. Do not fix anything without asking.
