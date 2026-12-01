---
description: Build this week's hours tables for the team sheet, Workday and Zoho, and help enter them.
argument-hint: "[start YYYY-MM-DD] [end YYYY-MM-DD]"
---
**Find your sources first.** S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`. Run `S where` and use the places it prints, following `sbaic-rules` > Finding things. If a place you need shows NO LINK, NOT SET or BROWSER and the browser can't reach it, stop and tell the consultant which one and the fix it prints; don't conclude the thing doesn't exist.


S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`.

1. Run `S validate` first and mention any session that was held but not logged, so the week is complete.
2. Run `S week` (with `--start/--end` from `$ARGUMENTS` if given). It saves `reports/week_<start>.md`.
3. Show the three tables briefly and the Workday backlog total.
4. Offer, one at a time: add the rows to the team sheet hours tab (browser, or paste-ready); enter Workday (browser, stop before Submit); enter Zoho (browser, stop before Submit).
5. After the consultant confirms each one is done, run `S mark sheet|workday|zoho --start <start> --end <end>`.
