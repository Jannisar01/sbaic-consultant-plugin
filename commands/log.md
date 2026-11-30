---
description: Log a session, an email or other hours in the ledger using the billing rule.
argument-hint: "<client> <what happened>"
---

Log time from `$ARGUMENTS`. S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`.

Work out which of these it is and confirm the numbers in one line before running:
- Session held: `S log-session <client> --date <date> --session "<type>" --actual-min <minutes>` (rule: round to 0.5 + 0.5 prep + 0.5 post).
- No-show: `S log-session <client> --date <date> --session "<type>" --no-show --slot-min <booked minutes>` (slot + prep).
- Emails: `S log-email <client> --date <date> --count <n>` (0.25 each).
- Other client work (prep, building a deliverable): `S log-hours <client> <hours> "<activity>" --date <date>`.
- Non-client work (training, team meetings): `S log-hours admin <hours> "<activity>" --date <date>`.

Show the line the script printed.
