---
description: Turn one filed meeting into analysis, a client brief, a claim check, HTML, Next Steps and a ledger entry.
argument-hint: "<client> [meeting folder or date]"
---
**Find your sources first.** S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`. Run `S where --client "<client>"` and use the places it prints, following `sbaic-rules` > Finding things. If a place you need shows NO LINK, NOT SET or BROWSER and the browser can't reach it, stop and tell the consultant which one and the fix it prints; don't conclude the thing doesn't exist.


Process one meeting for `$ARGUMENTS`. Follow `client-briefs` and `sbaic-rules`. S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`.

1. **Find the meeting.** Client from the ledger; meeting is the folder named or the one matching the date, else the newest. If the transcript is still in the inbox, run `S file-inbox` first. If there is no transcript, stop and ask.
2. **Analyze.** Give `analysis/transcript_clean_<date>.txt` to the `transcript-analyst` agent. Write its results into the `analysis/` files.
3. **Brief.** Write `brief/brief.md` from the analysis and the client's history (`03_Next_Steps/`, earlier briefs). Lean, warm, labeled.
4. **Check.** Run the `brief-checker` agent on the brief. Fix every Unsupported item and label every Needs-label item. Repeat once if it said FIX NEEDED.
5. **HTML.** Build `brief/<Business>_<Session>_Brief.html` from the `client-briefs` template.
6. **Next Steps.** Update `03_Next_Steps/client_homework.md`, `next_meeting_agenda.md`, `sbaic_deliverables.md`. Update `00_Client_Profile/` only with new confirmed facts.
7. **Hours.** Read `actual_min` from the meeting's `meeting.json` (or the transcript duration). Confirm with the consultant if it looks off, then `S log-session <client> --date <date> --session "<S3|Discovery|...>" --actual-min <n> --meeting "<folder>"`. For a no-show use `--no-show --slot-min <n>`.
8. **Status and card.** `S update-client <client> --step <code> --last-contact <date> --next-meeting "<date time>" --note "<one line>"`. Then rewrite the sections of the client's `CLIENT.md` card below the ledger block (who they are, the nine questions, decisions so far, open homework on both sides with dates, next agenda, contacts and preferences) so it stays one page and current. Leave the ledger block to the script (`S card <client>`).
9. **Follow-up email.** Draft it into `outbox/CLIENT_EMAILS_<today>.md` (numbered). Do not send.
10. **Hand back a checklist** of what still needs the consultant: approve the email, team sheet rows (give the paste-ready row: date, business, contact date, next meeting, summary, status, hours), roster note to append with " | ", dashboard update if they keep one.
