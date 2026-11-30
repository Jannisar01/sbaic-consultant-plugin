---
description: Final wrap-up (step 18) - recap for the client and a closing email draft.
argument-hint: "<client>"
---

Wrap up the engagement with `$ARGUMENTS`. Follow `client-briefs` and `sbaic-rules`.

1. Read the client's profile, every brief, `03_Next_Steps/`, and their ledger rows (sessions and hours).
2. Fill `05_Final_Report/wrap_up_recap.md`: what we worked on, what they now have, what is working, their next three steps on their own, how to come back to SBAIC. Only confirmed items; label the rest.
3. Run the `brief-checker` agent on it and fix what it flags.
4. Draft the recap email into `outbox/CLIENT_EMAILS_<today>.md`. Do not send.
5. `sbaic.py update-client <client> --step 18 --note "wrap-up recap drafted"`.
6. Tell the consultant what's ready and that `/sbaic:final-report` comes next.
