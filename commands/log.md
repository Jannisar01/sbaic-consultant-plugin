---
description: Log a session, an email or other hours in the ledger using the billing rule.
argument-hint: "<client> <what happened>"
---
**Find your sources first.** S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`. Run `S where --client "<client>"` and use the places it prints, following `sbaic-rules` > Finding things. If a place you need shows NO LINK, NOT SET or BROWSER and the browser can't reach it, stop and tell the consultant which one and the fix it prints; don't conclude the thing doesn't exist.


Log time from `$ARGUMENTS`. S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`.

Work out which of these it is and confirm the numbers in one line before running:
- Session held: `S log-session <client> --date <date> --session "<type>" --actual-min <minutes>` (rule: round to 0.5 + 0.5 prep + 0.5 post).
- No-show: `S log-session <client> --date <date> --session "<type>" --no-show --slot-min <booked minutes>` (slot + prep).
- Emails: `S log-email <client> --date <date> --count <n>` (0.25 each).
- Other client work: `S log-hours <client> <hours> "<activity>" --date <date> --kind prep|admin|engagement` (prep = getting ready for a session; engagement = time with the client; admin = everything else, the default).
- Non-client work (training, team meetings): `S log-hours admin <hours> "<activity>" --date <date>`.

Every hours row carries an engagement / prep / admin split, so the dashboard can show where the time went. Show the line the script printed.
