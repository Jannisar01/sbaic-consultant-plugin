---
description: First-time setup. Asks for your name, paths and systems, then builds your SBAIC workspace.
argument-hint: "[workspace folder]"
---

Set up an SBAIC consultant workspace. Be friendly and brief: this is often the consultant's first run.

1. **Where.** Workspace folder: `$ARGUMENTS` if given, else the current folder. If it already has `.sbaic/config.json`, say so and offer to update answers instead of starting over. If the folder already holds other files, list the top level and confirm before adding anything. Setup only adds files; it never changes or deletes existing ones.

2. **Ask these questions**, a few at a time, with the default in brackets. Skip any the consultant doesn't know yet; they can rerun setup later.
   - Your full name, and the short name used on the team spreadsheet (often a last name).
   - Your work email (the account clients write to).
   - Your director or supervisor's name (used only in internal reports).
   - Time zone [America/Chicago].
   - Client folder name [03_CLIENTS] and transcript inbox name [_transcripts_inbox].
   - Synced OneDrive Teams recordings folder, e.g. `C:\Users\<you>\OneDrive - <Your Organization>\Recordings` (optional).
   - Downloads folder for transcripts [your Downloads folder].
   - Where new client applications are queued (for example Teams > team > channel > Shared > Documents > ... > Queue, one folder per business). Saved as `intake_queue.where`.
   - Where the team client spreadsheet lives (Teams team, channel and tab, or a link), its hours tab name and roster tab name.
   - Workday URL and Zoho URL (optional).
   - Billing rule: confirm the defaults [session rounded to 0.5 h + 0.5 prep + 0.5 post; no-show = slot + prep; email = 0.25 h] or enter your director's numbers.
   - Contact-hour cap per client [20].
   - Do you already have clients? If yes, offer to add them with `/sbaic:new-client` right after setup.

3. **Write answers** to a temporary JSON file shaped like this (only keys that have answers), then run init:
   ```json
   {"consultant_name": "", "short_name": "", "work_email": "", "director_name": "", "timezone": "",
    "clients_dir": "", "inbox_dir": "", "recordings_dir": "", "downloads_dir": "",
    "team_sheet": {"where": "", "hours_tab": "", "roster_tab": ""},
    "intake_queue": {"where": ""},
    "systems": {"workday_url": "", "zoho_url": ""},
    "billing": {"round_to": 0.5, "prep_hours": 0.5, "post_hours": 0.5, "email_hours": 0.25},
    "hours_cap_per_client": 20}
   ```
   `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py" --root "<folder>" init --config-json "<tmp.json>"`
   Delete the temporary file afterwards.

4. **Check tools.** Confirm Python runs (`python --version`). If `python` is missing on Windows, try `py`; tell the consultant the hooks need `python` on PATH and how to fix it (install Python from python.org and tick "Add to PATH"). Check whether Claude in Chrome is available for the browser workflows; if not, explain they can still run everything else.

5. **Finish** with a short tour: the folder layout, then the five commands to know first: `/sbaic:new-client`, `/sbaic:after-meetings`, `/sbaic:process-session`, `/sbaic:catch-up`, `/sbaic:week`. Mention `/sbaic:help` for the rest.

Never put the consultant's answers anywhere except `.sbaic/config.json` and the workspace `CLAUDE.md`.
