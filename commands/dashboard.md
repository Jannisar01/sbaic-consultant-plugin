---
description: Build (or refresh) your client dashboard - a session calendar, every client, hours vs cap, next steps, history, Workday and Zoho backlog - as one page you open in the browser.
argument-hint: "[open] [publish]"
---

S = `python "${CLAUDE_PLUGIN_ROOT}/scripts/sbaic.py"`.

1. Refresh the ledger blocks first so the cards match the ledger: `S card --all`.
2. Build the page: `S dashboard --open` (drop `--open` if `$ARGUMENTS` says not to open it). It reads only this workspace (`ledger/`, each `CLIENT.md`, `03_Next_Steps/` and meeting folders) and writes `reports/dashboard.html`, one self-contained file that works offline. Nothing is uploaded.
3. Show the two summary lines it prints, then the three things that most need attention from the page's data (run `S status` if useful): next session, hours not submitted in Workday, and any client gone quiet or near the hours cap.
4. Only if `$ARGUMENTS` contains "publish" and the Artifact tool is available: build a copy without local file links, `S dashboard --portable --out reports/dashboard_portable.html`, and publish that file as a **private** artifact (it holds client data: never share it, never publish it publicly). If `.sbaic/config.json` has `dashboard_artifact_url`, update that artifact instead of creating a new one, and save the URL there after the first publish.
5. Tell the consultant to rerun `/sbaic:dashboard` after logging sessions or hours; the page is a snapshot of the ledger at build time.
