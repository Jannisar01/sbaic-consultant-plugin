---
description: New client from their application - find the application (saved file or Teams), set up the client, research the business, write the pre-discovery brief.
argument-hint: "\"First Last\" [application file]"
---

Take a new client from application to pre-discovery brief for `$ARGUMENTS`. Follow the `sbaic-rules` and `client-briefs` skills. Never contact the client and never send anything.

1. **Find the application.** In order: the file named in the arguments; a file in `_intake/` whose name matches the client; the intake survey in the client's `01_Meetings/01_Pre_Discovery/source/`. If none is found and you can use the browser (`browser-workflows` skill), look in Teams for the application or intake form for this name, read it, and save it as `_intake/<First_Last>_application.md`. Read only in Teams: do not reply, react or forward. If there is still nothing, stop and list what you need under **Ask you**.
2. **Client.** If the client is not in `ledger/clients.csv`, run `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py" new-client "<Full Name>" --business "<Business>" --emails "<emails>"` using only what the application says. If the Client Desk already staged that row, do not create it again.
3. **File the application.** Create the pre-discovery meeting if missing (`sbaic.py new-meeting <client> Pre_Discovery`) and copy the application into its `source/` folder. Never edit or delete anything in `source/` afterwards.
4. **Intake notes.** Summarize the application into `00_Client_Profile/intake.md` and `client_overview.md`. Use only what it says; mark anything unclear as "to confirm".
5. **Research the business.** Look at public information only: the business website, listings (Google, Yelp, state registry), social pages and recent news. Cite every item with its link and keep it short. Never search for personal information about the owner.
6. **Pre-discovery brief.** Write `01_Meetings/01_Pre_Discovery/brief/pre_discovery_brief.md` from `01_TEMPLATES/pre_discovery_brief.md`: working hypotheses, discovery questions and a 60-minute agenda. Every item is an assumption until discovery.
7. **Status.** `sbaic.py update-client <client> --phase "2. Onboarding" --step 2.01 --note "Application filed, pre-discovery brief drafted"`, then `sbaic.py card <client>`.
8. **Report** in a few lines: what the application says, the top three hypotheses, the file paths, and anything missing under **Ask you**. Offer the start email (step 2.02) as a draft in `outbox/`; do not send it.
