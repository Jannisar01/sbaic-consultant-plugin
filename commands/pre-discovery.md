---
description: Write the internal pre-discovery brief for a client from the intake survey and public info.
argument-hint: "<client>"
---
**Find your sources first.** S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`. Run `S where --client "<client>"` and use the places it prints, following `sbaic-rules` > Finding things. If a place you need shows NO LINK, NOT SET or BROWSER and the browser can't reach it, stop and tell the consultant which one and the fix it prints; don't conclude the thing doesn't exist.


Write a pre-discovery brief for client `$ARGUMENTS`. Follow the `client-briefs` and `sbaic-rules` skills.

1. Find the client folder (`sbaic.py config` gives the clients folder; `ledger/clients.csv` maps names to folders).
2. Read `00_Client_Profile/` and the intake survey in `01_Meetings/01_Pre_Discovery/source/`.
3. If the consultant agrees, look at the client's public website or listings for context. Cite each public item and keep it short. Never search for personal information about the owner.
4. Fill `01_TEMPLATES/pre_discovery_brief.md` into `01_Meetings/01_Pre_Discovery/brief/pre_discovery_brief.md`. Every item is a working assumption until discovery. Include discovery questions and a 60-minute agenda.
5. Create the discovery meeting folder: `sbaic.py new-meeting <client> Discovery`.
6. Update the client: `sbaic.py update-client <client> --phase "2. Onboarding" --step 2.03` if discovery is being scheduled.
7. Show the consultant the top hypotheses and questions in a few lines, with the file path.
