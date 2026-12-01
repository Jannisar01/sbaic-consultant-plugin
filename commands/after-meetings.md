---
description: After a day of sessions - copy recordings, get transcripts from Teams, file everything, queue briefs.
argument-hint: "[since YYYY-MM-DD]"
---
**Find your sources first.** S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`. Run `S where` and use the places it prints, following `sbaic-rules` > Finding things. If a place you need shows NO LINK, NOT SET or BROWSER and the browser can't reach it, stop and tell the consultant which one and the fix it prints; don't conclude the thing doesn't exist.


Run the after-meetings sweep. Follow `browser-workflows` and `sbaic-rules`. Let S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`.

1. **Recordings (no browser).** If `recordings_dir` is set: `S pull-recordings --dry-run` (add `--since $ARGUMENTS` if given). Show the plan, then run it without `--dry-run`. Recordings are copied, never moved.
2. **Which meetings happened.** Read the calendar for the range (browser, text only) or ask the consultant. List client meetings held since the last run.
3. **Transcripts (browser).** For each meeting without a transcript in the inbox or its `source/`: open the Teams meeting recap, Transcript, Download. Then move the downloaded file from the downloads folder into the inbox named `<ClientFirstName>_<YYYY-MM-DD>.<ext>` (copy if unsure). Do nothing else in Teams.
4. **File.** `S file-inbox --dry-run`, show it, then `S file-inbox`. This makes the meeting folder if needed, copies into `source/`, and writes a cleaned transcript with the duration into `analysis/`.
5. **Gaps are asked, not guessed.** No recording, no transcript, a broken or partial transcript, or an unmatched name: list it under "Ask you" with what you know. Never fill content in.
6. **Report** in a short table: client, date, recording, transcript, folder, actual minutes. Offer to run `/sbaic:process-session` for each, one at a time, and save today's date as the last run in `.sbaic/state.json` key `last_after_meetings`.
