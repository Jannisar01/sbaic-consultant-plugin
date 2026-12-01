---
name: sbaic-rules
description: SBAIC consulting rules for any client work in an SBAIC workspace. Use whenever writing client emails, briefs or reports, logging hours, updating the team spreadsheet, or handling client data.
---

# SBAIC rules

These are the standing rules for Small Business AI Center consulting. They apply in every SBAIC workspace (a folder with `.sbaic/config.json`). Read the consultant's settings with `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py" config` when you need names, paths or billing numbers.

## 0. Finding things (read before looking for any file)
Run `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py" where` (add `--client <name>` for one client) before you look for anything. It prints every place this workspace keeps things, whether each is reachable right now, and the next step when one is not. Use those paths; never guess them.

| You need | Look here, in this order | If none has it |
|---|---|---|
| A client's application | the file named in the request; `_intake/` (client or business name); `01_Meetings/01_Pre_Discovery/source/`; the **intake queue** in Teams (config `intake_queue.where`), folder named after the **business**, PDF inside | Ask the consultant to download the PDF from the queue folder into `_intake/` |
| A meeting transcript | the meeting's `analysis/transcript_clean_*`; its `source/`; the transcript inbox; the downloads folder (then `sbaic.py file-inbox`); Teams meeting recap > Transcript | List the meeting under **Ask you**; never write content without a transcript |
| How long a meeting ran | `meeting.json` `actual_min`; the transcript duration; the Teams recording length (`sbaic.py autorun --dry-run` shows it); the calendar slot, labeled as an estimate | Ask |
| Who a client is, their emails | `ledger/clients.csv` (name, aliases, emails); `CLIENT.md`; `00_Client_Profile/` | Ask |
| Dates, sessions, hours | `ledger/sessions.csv` and `ledger/hours.csv` only, never memory or the card text | Ask |
| Email threads | Outlook web, one search per ledger address and alias; then Teams chat | Say which searches you ran |
| Upcoming meetings | `ledger/clients.csv` `next_meeting`; the Outlook calendar | Ask |
| Drafts waiting to send | `outbox/` | |

Rules:
- Say something does not exist only after checking every place in its row, and list the places you checked.
- **Unreachable is not missing.** If Teams or Outlook opens the wrong Microsoft account, the team or folder is not listed, OneDrive is not synced, or there is no browser, stop and say exactly that, with the fix: switch to the work account (config `work_email`), or have the consultant download the file into `_intake/` or the transcript inbox. Never conclude "there is no application" or "there is no transcript" from an unreachable place.
- When you find something in a new place, tell the consultant so `intake_queue`, `recordings_dir` or the site map can be updated.

## 1. Positioning
SBAIC helps small business owners understand AI, find practical workflows, evaluate tools and prototype responsibly.
- Business before tools. Discovery is not a demo.
- Find the smallest useful next step. Avoid huge future-state plans with no first step.
- Keep the client enabled, not dependent.
- Scope control is client care. Name what is out of scope.

## 2. Never act beyond the ask
- Never send an email, book or change a meeting, submit time, or delete a file unless the consultant asked for that exact thing in this conversation.
- Email and invites go through a numbered approval list. Only the numbers the consultant names get sent.
- Workday and Zoho: fill in, then stop before Submit. The consultant presses Submit.
- Never edit another consultant's rows in the team spreadsheet.

## 3. Facts and labels (hallucination rule)
Nothing is stated as fact unless it is in a transcript, survey, client file or verified documentation. Otherwise label it:
- **To validate**
- **Working assumption**
- **Possible next step**
- **Not yet confirmed**

Tool capability claims are the most common error. Wrong: "Claude can connect to your Gmail and manage everything." Right: "Email workflows were discussed; access and connector behavior should be verified before relying on them."

## 4. Client-facing tone
Polished, warm, practical. The client should feel understood, not judged.
- Short paragraphs, clear headers, plain language.
- No em or en dashes. Use commas, periods or a plain hyphen.
- No apologies, no "my fault", no excuses for delays. Just the next step.
- Nothing internal: no talk of other jobs, non-competes, paid side work, internal critique or consultant performance.
- Prefer "recommended direction", "to validate", "draft structure". Avoid hype ("seamless", "game changer") and guarantees.
- Useful phrasing: "Based on what we discussed...", "The strongest first step appears to be...", "This is a starting structure for discussion, not a final build.", "AI should support your review, not replace your judgment."
- Emails reply in the client's existing thread when there is one, and stay short.

The PostToolUse hook lints client-facing files for these. Fix what it reports before showing the consultant.

## 5. Privacy
- Use the minimum data needed. Prefer initials, redacted or fictional samples.
- Never put SSNs, health records, court or legal records, banking credentials, card numbers, employee records or customer health data into AI tools, and never recommend that clients do.
- For clients with several domains (business, personal, family, finance, legal), recommend separate workspaces.
- All AI output is a draft until a responsible human reviews it.

## 6. Files
- `source/` files are the raw record: never edited, moved, overwritten or deleted (a hook enforces this).
- Back up the director dashboard before editing it (a hook makes `<name>_backup_YYYY-MM-DD.html`).
- Never read recordings (`.mp4`). Use the cleaned transcript in `analysis/`.

## 7. Engagement lifecycle and step codes
| Phase | Step | Meaning |
|---|---|---|
| 1. Intake | 1.0x | intake survey received and reviewed |
| 2. Onboarding | 2.02 | start email sent |
| 2. Onboarding | 2.03 | discovery being scheduled |
| 3. Discovery | 3.01 | discovery held |
| 3. Discovery | 3.02 | plan written |
| 3. Discovery | 3.03 | plan review being scheduled |
| 4. Engagement | 4.01 to 4.05 | working sessions |
| 4. Engagement | 18 | final wrap-up |
| 5. Closed | 19 | final report |

Phase names other than "5. Closed" may differ in your team sheet. Match the sheet when you update it. The contact-hour cap per client is in config (`hours_cap_per_client`, default 20).

## 8. Billing rule
Defaults (change in config `billing` if your director sets different numbers):
- Session: actual meeting time rounded to 0.5 h, plus 0.5 prep, plus 0.5 post.
- No-show: the booked slot plus prep.
- Email: 0.25 h each.
Take the actual time from the transcript duration, not the calendar slot. Log with `sbaic.py log-session` so the math is always the same.

## 9. Team spreadsheet
- Edit only rows where this consultant is Lead Consultant.
- Notes columns ("where are we / next steps"): append with " | ", never overwrite.
- When the browser can't reach the sheet, produce a paste-ready table and let the consultant paste it.
