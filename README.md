# SBAIC consultant plugin (`sbaic`)

A Claude Code plugin for Small Business AI Center consultants. Install it, run `/sbaic:setup`, and you get an organized workspace plus commands for the whole engagement: intake, pre-discovery, discovery, working sessions, wrap-up and final report, with hours tracking and browser-based Outlook and Teams workflows.

It ships with **no client data, names or hours**. Everything personal comes from your own answers in setup and lives only in your workspace.

![SBAIC plugin guide: setup, lifecycle commands, weekly commands, safety rails and the client card](docs/plugin-guide.png)

The same guide as an editable whiteboard: [SBAIC Plugin Guide](https://claude.ai/artifact/PqNFKDiwURQMHyCKVXfc7G). A copy of the board's content is in [`docs/whiteboard.json`](docs/whiteboard.json), and [`docs/plugin-guide.html`](docs/plugin-guide.html) is the page the image above was made from.

## Install

1. Make sure Python 3 is installed and `python` works in a terminal (Windows: python.org installer, tick "Add python.exe to PATH").
2. In Claude Code, add this repository as a plugin marketplace and install the plugin:
   ```
   /plugin marketplace add Jannisar01/sbaic-consultant-plugin
   /plugin install sbaic@sbaic-local
   ```
   No GitHub access? Download the repository as a ZIP, unzip it, and use the folder path instead: `/plugin marketplace add C:\path\to\sbaic-consultant`.
   Restart Claude Code if asked.
3. Open Claude Code in the folder you want as your workspace (an empty folder is best) and run `/sbaic:setup`.

Optional: install the Claude in Chrome extension so Claude can work in Outlook web, Teams web, Workday and Zoho. Without it, everything else still works and Claude will give you steps or paste-ready tables for those systems.

## What setup creates

```
<your workspace>/
  CLAUDE.md                 short rules Claude reads every session
  .sbaic/config.json        your answers (name, email, paths, billing rule)
  .claude/settings.json     blocks reading recordings, asks before deletes
  01_TEMPLATES/             pre-discovery, discovery analysis, self-review, email drafts
  03_CLIENTS/_CLIENT_TEMPLATE/   copied for each new client
  _transcripts_inbox/       drop Teams transcripts here (Name_YYYY-MM-DD.txt/.docx)
  ledger/                   clients.csv, sessions.csv, hours.csv (your one source of truth)
  outbox/                   email drafts waiting for your approval
  reports/                  weekly hours, catch-up and gap reports
```

Setup only adds files. It never changes or deletes anything already in the folder.

## Commands

| When | Command | What it does |
|---|---|---|
| Once | `/sbaic:setup` | Asks for your name, paths and systems; builds the workspace |
| New client | `/sbaic:new-client` | Client folder, ledger row, intake notes |
| Before discovery | `/sbaic:pre-discovery` | Internal brief from the intake survey |
| After meetings | `/sbaic:after-meetings` | Copies recordings from OneDrive, downloads Teams transcripts, files them |
| Per meeting | `/sbaic:process-session` | Analysis, client brief, claim check, HTML brief, Next Steps, hours |
| Any time | `/sbaic:catch-up` | Reads email, calendar, chats; drafts replies; sends only the numbers you approve |
| Any time | `/sbaic:client` | Status, next-session prep, check-in draft or drift check for one client |
| Any time | `/sbaic:dashboard` | One page for everything: all clients, hours vs cap, next steps, session history, Workday and Zoho backlog |
| Any time | `/sbaic:log` | Log a session, email or other hours |
| Weekly | `/sbaic:week` | Hours tables for the team sheet, Workday and Zoho |
| Weekly | `/sbaic:check` | Finds filing and logging gaps |
| End | `/sbaic:wrap-up` | Step 18 recap and closing email draft |
| End | `/sbaic:final-report` | Step 19 report from the ledger, phase set to Closed |
| Any time | `/sbaic:help` | This list plus your current status |

## Client dashboard

`/sbaic:dashboard` builds `reports/dashboard.html` from your own `ledger/` and client cards. The overview opens on a month calendar: held sessions, booked ones, dates that passed without a logged session and no-shows, with the hours logged each day. Hover a session for its time, length, hours split and Workday status, or pick a day (arrow keys work) for the full list. Below it: four figures (sessions this month, billable hours this month vs the same days last month, hours not yet in Workday, and the share of client time spent in meetings), a "needs you" list grouped by urgency, hours by week, and a card per active client with its status, cap meter and next booking. Each client opens into tabs: overview, next steps, history with briefs, hours, and the client card. Every logged hour is treated as billable and split into meetings, prep, follow-up and build, or internal time. Optional extras: a map of Wisconsin with a marker per client when `ledger/locations.csv` exists (`client_id,place,lat,lon,confidence,source`), and a profile picture on each client card when `.sbaic/faces/<client_id>.jpg` exists. Pictures are only linked in your local page and are always left out of a `--portable` copy. It is one offline HTML file; nothing leaves your machine. Rerun the command to refresh it. Run it yourself with `python scripts/sbaic.py dashboard --open`.

**Desktop app (live mode).** Publish the page as a private claude.ai artifact with the `desktop` capability, open it in the Claude desktop app and choose Install as app. After you allow full access, it reads `reports/dashboard_data.json` (written by every non-portable `dashboard` run) from your SBAIC folder, reruns the script on open so the data is current, and shows your profile pictures locally. Sessions whose booked date passed get a **Log or rebook** button: held, no-show or rebook. Each change is staged as a file in `ledger/_staged/`, and nothing touches your ledger until you press Apply in **Review**, which runs the plugin command shown on screen. Every staged, applied or discarded change is logged in `ledger/actions.csv`. **Settings** sets the SBAIC folder and the path to `sbaic.py`, and shows whether Python and Claude Code were found. Anywhere else (a browser, the artifact panel, a phone) the page stays a read-only snapshot.

**Start-up and runs.** On open the app checks, in order: that it is the installed app, file access (it asks for it itself when a new version needs it, and waits while the Claude app is still signing in), the SBAIC folder, Python 3 (the `py` launcher, PATH, `where`, then the usual install folders, never the Microsoft Store alias), `sbaic.py`, and a fresh data build. If any step fails the page says which one and shows the one button that fixes it, and the result is saved to `.sbaic/desk_diag.json`. A run shows at once: the button spins, a Runs panel on every screen shows each step Claude takes (`claude -p --output-format stream-json`), elapsed time, a Stop button, then the files it wrote, the saved reply and a fix for common errors.

**Workflows and auto-run.** In the desktop app a **Workflows** tab runs the plugin from the page. Desk tasks call the script directly (after-meeting sweep, file the inbox, this week's hours, update client cards, check the ledger). Claude workflows run Claude Code on your PC with `sbaic claude <workflow> [client] [args]`: process a meeting, prep the next session, draft a check-in, pre-discovery brief, wrap-up, final report, find gaps, prepare hours entry. They run headless and draft only (nothing is sent, booked or entered), and each reply is saved in `reports/runs/`. After-meetings and catch-up need the browser and your approval, so they open a Claude Code window instead. **Turn on** auto-run (`sbaic schedule on`) adds a Windows scheduled task that runs `sbaic autorun` every 30 minutes: one hour after a recorded meeting ends it files the Teams recording into the meeting folder, stages the session log with the recorded minutes for Review, files new transcripts and refreshes the desk. With `--claude` it also runs `/sbaic:process-session` for filed meetings that have a transcript and no brief. `log-session` refuses a second session for the same client and date unless you add `--force`, so the sweep and a manual log can never double count.

**New client and themes.** **New client** (Clients page, or Workflows) takes the name, business, email and the application, either pasted or found in Teams, and adds the client through Review. If your director queues clients in a shared folder (one folder per business with the application PDF), set `intake_queue.where` in `.sbaic/config.json` and the desk and `/sbaic:intake` look there first, read only. Applying it runs `/sbaic:intake`, which files the application, researches the business from public sources and drafts the pre-discovery brief. The header has a theme picker: Tactical, Daylight, Volt, Paper and High contrast, each checked for 4.5:1 text contrast. Opened anywhere other than the desktop app, the page still shows every button; pressing one explains how to turn on the live app.

**Health check and activity.** `python scripts/sbaic.py doctor` checks Python, Claude Code, the recordings folder, auto-run, the ledger, desk data, Review and workspace gaps. The Workflows tab shows the same checks under System, and an Activity log of every staged, applied, discarded or failed change from `ledger/actions.csv`. Auto-run is registered from a Task Scheduler definition that also runs on battery, catches up after sleep and never starts twice at once. Keyboard: `g` then `o`, `c`, `h`, `w` or `r` to move, `n` for a new client, `?` for the list.

![Dashboard overview built from a sample workspace with made-up clients](docs/dashboard-sample.png)

## Client card and client agent

Every client folder has a one-page `CLIENT.md` card: goals, the nine START_HERE questions answered, decisions, open homework on both sides, the next agenda, contacts and tone notes. Its ledger block (step, sessions held, hours used against the cap, last contact, next meeting, flags) is filled by `sbaic.py card`. `/sbaic:process-session` rewrites the card after every meeting.

One shared `client-agent` reads only that card, the latest brief and Next Steps, never the whole folder or raw transcripts. Use it through `/sbaic:client`, or just name a client in a message: a hook points Claude at that client's card. `/sbaic:catch-up` runs it once per active client to flag drift (no contact in 14 days, near the hours cap, overdue homework, a decision contradicted later, no next meeting booked).

## Safety rails (hooks)

- **Source files are protected.** Claude can't edit, overwrite, move or delete anything in a meeting's `source/` folder.
- **Dashboard backup.** Before any `*Dashboard*.html` (or the dashboard path in config) is edited, a dated `_backup_` copy is saved.
- **Client-text lint.** After Claude writes a brief, recap, report or email draft, it is checked for em or en dashes, apologies, internal talk, hype and guarantees, and Claude fixes them.
- **Client lookup.** When a message names a client, Claude is pointed to that client's card.
- **Session start status.** Each session opens with inbox count, unlogged sessions, hours not in Workday, next meetings and who you're waiting on.
- **Send and submit.** Emails and invites go out only when you name the draft numbers ("send 1 and 3"). Workday and Zoho stop before Submit. A hook can't see browser clicks, so this rule lives in the commands and skills.

All hooks do nothing outside a folder with `.sbaic/config.json`.

## Hours and billing

Default rule (edit `billing` in `.sbaic/config.json` if your director uses different numbers):
- Session: actual time rounded to 0.5 h, plus 0.5 prep and 0.5 post
- No-show: booked slot plus prep
- Email: 0.25 h

The actual time comes from the transcript duration, which `file-inbox` reads automatically. `/sbaic:week` turns the ledger into rows for the team sheet, daily Workday totals and per-client Zoho totals, and tracks what has been entered.

## The script

`scripts/sbaic.py` does the deterministic work with Python's standard library only. You can run it yourself:

```
python scripts/sbaic.py --help
python scripts/sbaic.py status
python scripts/sbaic.py log-session "Client Name" --date 2026-01-15 --session S2 --actual-min 55
```

## Privacy

- The plugin contains no client data. Keep it that way if you change it: no names, emails, transcripts or hours in the plugin folder.
- Your workspace holds client data. Don't put it in a public repository or a shared drive without your director's OK.
- Never put SSNs, health, court, banking or card data into AI tools.

## Customizing

- Banned phrases for client text: `lint.extra_banned_phrases` in `.sbaic/config.json`.
- Browser click paths: `skills/browser-workflows/references/site-map.md`. Claude updates it as it learns your screens. Keep it generic.
- Brief look: `skills/client-briefs/references/brief_template.html`.

## License

MIT. See [LICENSE](LICENSE).
