---
description: List the SBAIC commands and what each one does.
---

Show this table, then run `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py" status` and show the result (or suggest `/sbaic:setup` if there is no workspace).

| When | Command | What it does |
|---|---|---|
| Once | `/sbaic:setup` | Builds your workspace and asks for your name, paths and systems |
| New client | `/sbaic:new-client` | Client folder, ledger row, intake notes |
| Before discovery | `/sbaic:pre-discovery` | Internal pre-discovery brief from the intake survey |
| New client from an application | `/sbaic:intake` | Finds the application (file or Teams), sets up the client, researches the business, writes the pre-discovery brief |
| After meetings | `/sbaic:after-meetings` | Copies recordings, downloads transcripts from Teams, files them |
| Per meeting | `/sbaic:process-session` | Analysis, brief, claim check, HTML, Next Steps, hours |
| Any time | `/sbaic:catch-up` | Reads email, calendar and chats; drafts replies; sends only what you approve |
| Any time | `/sbaic:client` | Status, next-session prep, check-in draft or drift check for one client |
| Any time | `/sbaic:dashboard` | Builds your client dashboard page (clients, hours, next steps, history) |
| Any time | `/sbaic:log` | Log a session, email or other hours |
| Weekly | `/sbaic:week` | Hours tables for the team sheet, Workday and Zoho |
| Weekly | `/sbaic:check` | Finds filing and logging gaps |
| End | `/sbaic:wrap-up` | Step 18 recap and closing email draft |
| End | `/sbaic:final-report` | Step 19 final report and close-out |
