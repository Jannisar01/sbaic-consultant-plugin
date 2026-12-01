---
description: Read client email, calendar and Teams chats; reconcile meetings and hours; draft replies; send only what you approve by number.
argument-hint: "[since YYYY-MM-DD]"
---
**Find your sources first.** S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`. Run `S where` and use the places it prints, following `sbaic-rules` > Finding things. If a place you need shows NO LINK, NOT SET or BROWSER and the browser can't reach it, stop and tell the consultant which one and the fix it prints; don't conclude the thing doesn't exist.


Run a catch-up sweep. Follow `browser-workflows` closely; the send rule there is absolute. S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`.

**Range:** from `$ARGUMENTS`, else `last_catch_up` in `.sbaic/state.json`, else the last 7 days. Checkpoint raw notes to `reports/catch_up_raw_<today>.md` as you go.

1. **Read.** For each active client in `ledger/clients.csv` (phase not 5), search Outlook by every address in `emails` and by name/aliases. Read only threads in range. Then the calendar for the range, then Teams chats with clients and the director.
2. **Reconcile.** Compare calendar meetings with filed transcripts and ledger sessions. Held but not filed: send to `/sbaic:after-meetings`. Held but not logged: propose a `log-session` line (actual minutes beat the calendar slot; no-show = slot + prep). Unclear: ask.
3. **Update the ledger** (after showing the consultant): `S update-client` for last contact, next meeting and `--waiting-on` (set it when we are waiting on the client, clear it with `--waiting-on ""` when they reply). `S log-email` for each client email the consultant sent in range.
4. **Drift.** Run `S card --all`, then the `client-agent` in drift mode once per active client. Put what it flags in the report.
5. **Report** to `reports/catch_up_<today>.md` and in chat, short: who replied, who is waiting on us, meetings held, meetings coming up, hours to log, anything the director asked.
6. **Draft.** Replies, scheduling and nudge emails go into `outbox/CLIENT_EMAILS_<today>.md` using `01_TEMPLATES/email_drafts.md`, numbered, each with its thread and address. The lint hook checks them.
7. **Approve.** Ask: "Which drafts should I send? Reply with numbers." Send only those, each in its thread, from the work account, and log 0.25 h each. Scheduling: when a client offers a time, check the calendar and propose the invite; create it only after approval.
8. Save today as `last_catch_up` in `.sbaic/state.json`.
