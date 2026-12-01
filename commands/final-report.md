---
description: Final report (step 19) and close-out - report from the ledger, phase set to Closed.
argument-hint: "<client>"
---
**Find your sources first.** S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`. Run `S where --client "<client>"` and use the places it prints, following `sbaic-rules` > Finding things. If a place you need shows NO LINK, NOT SET or BROWSER and the browser can't reach it, stop and tell the consultant which one and the fix it prints; don't conclude the thing doesn't exist.


Write the final report for `$ARGUMENTS`. S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`.

1. Pull dates, session count and total contact hours from `ledger/sessions.csv` and `ledger/hours.csv`, never from memory.
2. Fill `05_Final_Report/final_report.md`. Outcomes only where the client confirmed them. The "Lessons for SBAIC" section is internal: keep it in a separate `final_report_internal.md` and leave it out of anything client-facing.
3. Run `brief-checker` on the client-facing report.
4. After the consultant approves: `S update-client <client> --phase "5. Closed" --step 19 --waiting-on "" --note "closed, final report done"`.
5. Hand back the checklist: team sheet roster row (phase 5. Closed, step 19, note appended with " | "), the hours tab, and any follow-up date the consultant wants (for example a check-in in a few months).
