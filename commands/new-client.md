---
description: Start a new client - folder from the template, ledger row, intake notes.
argument-hint: "\"First Last\" [business]"
---
**Find your sources first.** S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`. Run `S where` and use the places it prints, following `sbaic-rules` > Finding things. If a place you need shows NO LINK, NOT SET or BROWSER and the browser can't reach it, stop and tell the consultant which one and the fix it prints; don't conclude the thing doesn't exist.


Create a new SBAIC client from `$ARGUMENTS`.

1. Get the client's full name, business name, contact email(s), and any other names they go by in email or Teams (aliases). Ask only for what is missing.
2. Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py" new-client "<Full Name>" --business "<Business>" --emails "<a@b.com;c@d.com>" --aliases "<alias1;alias2>"`.
3. Get the application (intake survey) from the intake queue if the consultant doesn't have it: see `browser-workflows` > Intake queue, or run `/sbaic:intake`. If the consultant has the intake survey, put the file in `01_Meetings/01_Pre_Discovery/source/` (create that meeting with `sbaic.py new-meeting <client> Pre_Discovery` first) and summarize the answers into `00_Client_Profile/intake.md` and `client_overview.md`. Use only what the survey says.
4. Tell the consultant what was created and offer the next steps: the start email (step 2.02, drafted into `outbox/` for approval), scheduling discovery (2.03), and `/sbaic:pre-discovery`.
5. When a step changes, record it: `sbaic.py update-client <client> --phase "2. Onboarding" --step 2.02`.
