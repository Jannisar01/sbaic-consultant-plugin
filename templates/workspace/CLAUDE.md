# SBAIC consultant workspace

This is {{CONSULTANT_NAME}}'s workspace for Small Business AI Center (SBAIC) client work.
The `sbaic` plugin supplies the rules, commands and safety hooks. Run `/sbaic:help` to see them.

## Always
- Never send, book, submit or delete anything beyond what {{SHORT_NAME}} asked for in this conversation. Email sends and calendar invites need an approval by number ("send 1 and 3").
- Never edit or overwrite a file in any `source/` folder. Derived files go in `analysis/`.
- Nothing is stated as fact unless it is in a transcript, survey or client file. Otherwise label it To validate, Working assumption, Possible next step, or Not yet confirmed.
- Client text: lean, warm, plain. No em or en dashes, no apologies, nothing internal.
- Use the minimum client data. Never put SSNs, health, court, banking or card data into AI tools.
- Team spreadsheet: edit only rows where {{SHORT_NAME}} is Lead Consultant; append notes with " | ", never overwrite.

## Where things live
- `{{CLIENTS_DIR}}/Client_NNN_Name/` one folder per client (see its README).
- `{{INBOX_DIR}}/` raw transcripts waiting to be filed (`Name_YYYY-MM-DD.txt|docx`).
- `ledger/` clients.csv, sessions.csv, hours.csv: the one source of truth for hours and status.
- `outbox/` email drafts waiting for approval. `reports/` weekly, catch-up and check reports.
- `.sbaic/config.json` settings from `/sbaic:setup`.

## Systems
- Email, calendar, Teams: {{WORK_EMAIL}} through the browser (Claude in Chrome), or {{SHORT_NAME}} does it.
- Team spreadsheet: {{TEAM_SHEET_WHERE}}. Hours tab: {{HOURS_TAB}}. Roster tab: {{ROSTER_TAB}}.
- Hours cap per client: {{HOURS_CAP}} contact hours.
