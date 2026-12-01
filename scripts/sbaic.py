#!/usr/bin/env python3
"""sbaic.py: the deterministic half of the SBAIC consultant plugin.

Everything here is plain Python 3.8+ standard library, so it runs on any
consultant laptop without installs. Claude calls these subcommands from the
plugin's commands; you can also run them yourself.

    python sbaic.py <command> [options]

Commands
    init              scaffold a new workspace (never overwrites)
    config            show the workspace config
    new-client        create a client folder and ledger row
    new-meeting       create the next numbered meeting folder for a client
    clean-transcript  make a lean .txt from a Teams .txt/.vtt/.docx transcript
    file-inbox        file transcripts from the inbox into client meeting folders
    pull-recordings   copy new Teams recordings from your synced OneDrive folder
    log-session       log a session using the billing rule
    log-email         log client email time
    log-hours         log any other hours
    mark              mark hours as entered in Workday / Zoho / the team sheet
    week              build the weekly hours tables
    validate          report filing and logging gaps
    status            short status (also used by the SessionStart hook)
    update-client     update phase, step, contact dates or next meeting
    card              refresh the ledger block of a client's CLIENT.md card
    client-context    (hook) find client names in a prompt and point to their card
    dashboard         build reports/dashboard.html: all clients, hours, next steps, history
    autorun           after-meeting sweep: file recordings, stage session logs for Review, refresh the dashboard
    schedule          turn the after-meeting auto-run on or off (every 30 min, Windows Task Scheduler)
    claude            run a plugin workflow through Claude Code, draft only (or --window to approve each step)

The workspace is found by walking up from the current folder to the first
folder holding .sbaic/config.json (or by --root / the SBAIC_ROOT variable).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = PLUGIN_ROOT / "templates" / "workspace"

CLIENT_COLS = ["client_id", "folder", "name", "business", "emails", "aliases",
               "phase", "step", "last_contact", "next_meeting", "waiting_on",
               "status_note"]
SESSION_COLS = ["date", "client_id", "session", "slot_min", "actual_min",
                "no_show", "hours", "meeting_folder", "note"]
HOURS_COLS = ["date", "client_id", "activity", "hours", "engagement", "prep", "admin", "workday", "zoho",
              "team_sheet", "note"]

DEFAULT_CONFIG = {
    "consultant_name": "",
    "short_name": "",
    "work_email": "",
    "director_name": "",
    "timezone": "America/Chicago",
    "clients_dir": "03_CLIENTS",
    "inbox_dir": "_transcripts_inbox",
    "recordings_dir": "",
    "downloads_dir": "",
    "dashboard_path": "",
    "team_sheet": {"where": "", "hours_tab": "", "roster_tab": "",
                   "roster_rule": "Edit only rows where you are Lead Consultant. "
                                  "Append to the notes column with ' | ', never overwrite."},
    "systems": {"outlook_url": "https://outlook.office.com/mail/",
                "calendar_url": "https://outlook.office.com/calendar/",
                "teams_url": "https://teams.microsoft.com/",
                "workday_url": "", "zoho_url": ""},
    "billing": {"round_to": 0.5, "rounding": "nearest", "prep_hours": 0.5,
                "post_hours": 0.5, "email_hours": 0.25,
                "no_show_rule": "slot_plus_prep"},
    "intake_queue": {"where": "", "layout": "one folder per queued client, named after the business, application PDF inside",
                     "note": "Read only. Download the application; never move, rename or delete files in the queue."},
    "hours_cap_per_client": 20,
    "stale_contact_days": 14,
    "lint": {"extra_banned_phrases": []},
}


# ----------------------------------------------------------------- workspace
def find_root(explicit: str | None = None) -> Path | None:
    if explicit:
        return Path(explicit).expanduser().resolve()
    env = os.environ.get("SBAIC_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    here = Path.cwd().resolve()
    for p in [here, *here.parents]:
        if (p / ".sbaic" / "config.json").is_file():
            return p
    return None


def need_root(args) -> Path:
    root = find_root(getattr(args, "root", None))
    if not root or not (root / ".sbaic" / "config.json").is_file():
        sys.exit("No SBAIC workspace found. Run /sbaic:setup (or `sbaic.py init`) first.")
    return root


def load_config(root: Path) -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    try:
        user = json.loads((root / ".sbaic" / "config.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        user = {}
    for k, v in user.items():
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            cfg[k].update(v)
        else:
            cfg[k] = v
    return cfg


def load_state(root: Path) -> dict:
    p = root / ".sbaic" / "state.json"
    if p.is_file():
        return json.loads(p.read_text(encoding="utf-8"))
    return {}


def save_state(root: Path, state: dict) -> None:
    (root / ".sbaic" / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")


def read_csv(path: Path, cols) -> list[dict]:
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return [{c: (r.get(c) or "") for c in cols} for r in csv.DictReader(f)]


def write_csv(path: Path, cols, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})
    tmp.replace(path)


def append_csv(path: Path, cols, row) -> None:
    rows = read_csv(path, cols)
    rows.append(row)
    write_csv(path, cols, rows)


def ledger(root: Path, name: str) -> Path:
    return root / "ledger" / f"{name}.csv"


def inactive(phase: str) -> bool:
    """Closed (5.x), on hold (7x) and completed / no contact (9x) count as not active."""
    return phase.strip()[:1] in ("5", "7", "9")


def today() -> str:
    return dt.date.today().isoformat()


def parse_date(s: str) -> dt.date:
    s = s.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%Y%m%d"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise SystemExit(f"Could not read date '{s}'. Use YYYY-MM-DD.")


def slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", text.strip()).strip("_")


def copy_tree_no_overwrite(src: Path, dst: Path, created: list) -> None:
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        target = dst / rel
        if p.is_dir():
            if not target.exists():
                target.mkdir(parents=True)
                created.append(str(target))
        elif p.name == ".gitkeep":
            target.parent.mkdir(parents=True, exist_ok=True)
        elif not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, target)
            created.append(str(target))


def fill_placeholders(path: Path, cfg: dict) -> None:
    text = path.read_text(encoding="utf-8")
    repl = {
        "{{CONSULTANT_NAME}}": cfg.get("consultant_name") or "the consultant",
        "{{SHORT_NAME}}": cfg.get("short_name") or cfg.get("consultant_name") or "the consultant",
        "{{WORK_EMAIL}}": cfg.get("work_email") or "(set in .sbaic/config.json)",
        "{{DIRECTOR_NAME}}": cfg.get("director_name") or "your director",
        "{{TEAM_SHEET_WHERE}}": cfg["team_sheet"].get("where") or "(ask your director)",
        "{{HOURS_TAB}}": cfg["team_sheet"].get("hours_tab") or "(your hours tab)",
        "{{ROSTER_TAB}}": cfg["team_sheet"].get("roster_tab") or "(the roster tab)",
        "{{CLIENTS_DIR}}": cfg.get("clients_dir", "03_CLIENTS"),
        "{{INBOX_DIR}}": cfg.get("inbox_dir", "_transcripts_inbox"),
        "{{HOURS_CAP}}": str(cfg.get("hours_cap_per_client", 20)),
    }
    for k, v in repl.items():
        text = text.replace(k, v)
    path.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------- commands
def cmd_init(args):
    root = Path(args.root or ".").expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    (root / ".sbaic").mkdir(exist_ok=True)
    cfg_path = root / ".sbaic" / "config.json"
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if cfg_path.is_file():
        cfg = load_config(root)
    if args.config_json:
        incoming = json.loads(Path(args.config_json).read_text(encoding="utf-8"))
        for k, v in incoming.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    created: list[str] = []
    copy_tree_no_overwrite(TEMPLATES, root, created)
    # templates ship the client folder under the default name
    default_clients = root / "03_CLIENTS"
    wanted = root / cfg.get("clients_dir", "03_CLIENTS")
    if wanted != default_clients and default_clients.exists() and not wanted.exists():
        default_clients.rename(wanted)
    (root / cfg.get("inbox_dir", "_transcripts_inbox")).mkdir(exist_ok=True)
    for name, cols in (("clients", CLIENT_COLS), ("sessions", SESSION_COLS), ("hours", HOURS_COLS)):
        p = ledger(root, name)
        if not p.is_file():
            write_csv(p, cols, [])
            created.append(str(p))
    for rel in ("CLAUDE.md",):
        p = root / rel
        if str(p) in created:
            fill_placeholders(p, cfg)
    print(f"Workspace ready at {root}")
    print(f"Created {len(created)} new items; nothing existing was changed.")


def cmd_config(args):
    root = need_root(args)
    print(json.dumps(load_config(root), indent=2))


def next_client_id(rows) -> str:
    nums = [int(r["client_id"]) for r in rows if r["client_id"].isdigit()]
    return f"{(max(nums) + 1) if nums else 1:03d}"


def find_client(root: Path, key: str) -> dict:
    rows = read_csv(ledger(root, "clients"), CLIENT_COLS)
    k = key.strip().lower()
    hits = [r for r in rows if k in (r["client_id"].lower(), r["client_id"].lstrip("0"),
                                      r["folder"].lower(), r["name"].lower())]
    if not hits:
        hits = [r for r in rows if k in r["name"].lower() or k in r["business"].lower()
                or k in [a.strip().lower() for a in r["aliases"].split(";") if a.strip()]]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        sys.exit(f"No client matches '{key}'. Check ledger/clients.csv.")
    sys.exit("Several clients match '%s': %s" % (key, ", ".join(h["folder"] for h in hits)))


def cmd_new_client(args):
    root = need_root(args)
    cfg = load_config(root)
    rows = read_csv(ledger(root, "clients"), CLIENT_COLS)
    if any(r["name"].lower() == args.name.lower() for r in rows):
        sys.exit(f"A client named '{args.name}' already exists in the ledger.")
    cid = args.id or next_client_id(rows)
    folder = f"Client_{cid}_{slug(args.name)}"
    cdir = root / cfg["clients_dir"]
    src = cdir / "_CLIENT_TEMPLATE"
    dst = cdir / folder
    if dst.exists():
        sys.exit(f"{dst} already exists; not touching it.")
    shutil.copytree(src, dst)
    first = args.name.split()[0]
    aliases = ";".join(x for x in [first, args.aliases or ""] if x)
    rows.append({"client_id": cid, "folder": folder, "name": args.name,
                 "business": args.business or "", "emails": args.emails or "",
                 "aliases": aliases, "phase": "1. Intake", "step": "1.01",
                 "last_contact": "", "next_meeting": "", "waiting_on": "",
                 "status_note": ""})
    write_csv(ledger(root, "clients"), CLIENT_COLS, rows)
    write_card(root, cfg, rows[-1])
    print(f"Created {dst}")
    print(f"Ledger row {cid} added (phase 1. Intake, step 1.01).")


def meeting_dirs(client_dir: Path) -> list[Path]:
    m = client_dir / "01_Meetings"
    if not m.is_dir():
        return []
    return sorted([p for p in m.iterdir() if p.is_dir() and re.match(r"^\d{2}_", p.name)])


def new_meeting(root: Path, cfg: dict, client: dict, label: str) -> Path:
    cdir = root / cfg["clients_dir"] / client["folder"]
    existing = meeting_dirs(cdir)
    n = (max(int(p.name[:2]) for p in existing) + 1) if existing else 1
    dst = cdir / "01_Meetings" / f"{n:02d}_{slug(label)}"
    tmpl = cdir / "01_Meetings" / "_NEW_MEETING_TEMPLATE"
    if not tmpl.is_dir():
        tmpl = root / cfg["clients_dir"] / "_CLIENT_TEMPLATE" / "01_Meetings" / "_NEW_MEETING_TEMPLATE"
    shutil.copytree(tmpl, dst)
    return dst


def cmd_new_meeting(args):
    root = need_root(args)
    cfg = load_config(root)
    client = find_client(root, args.client)
    dst = new_meeting(root, cfg, client, args.label)
    print(dst)


# ------------------------------------------------------------- transcripts
SPEAKER_LINE = re.compile(r"^(?P<who>.+?)\s{2,}(?P<ts>\d{1,2}:\d{2}(?::\d{2})?)\s*$")
VTT_TS = re.compile(r"^\d{2}:\d{2}:\d{2}\.\d{3}\s+-->")
VTT_VOICE = re.compile(r"^<v\s+([^>]+)>(.*?)(</v>)?$")
FILLER = re.compile(r"^(um+|uh+|hmm+|mm+|okay|ok|yeah|right|so)[.,!?… ]*$", re.I)
DURATION = re.compile(r"^(?:(\d+)h\s*)?(?:(\d+)m\s*)?(?:(\d+)s)?$")


def docx_text(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", "ignore")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab/>", "\t", xml)
    text = re.sub(r"<[^>]+>", "", xml)
    for a, b in (("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&apos;", "'")):
        text = text.replace(a, b)
    return text


def raw_text(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        return docx_text(path)
    return path.read_text(encoding="utf-8", errors="ignore")


def clean_transcript(text: str) -> tuple[str, int | None]:
    """Merge same-speaker turns, drop timestamps and filler. Returns (text, minutes)."""
    lines = [l.rstrip() for l in text.replace("\r", "").split("\n")]
    minutes = None
    header: list[str] = []
    turns: list[list] = []
    who = None
    for i, line in enumerate(lines):
        s = line.strip()
        if not s or s == "WEBVTT" or VTT_TS.match(s) or s.isdigit():
            continue
        if minutes is None and i < 6:
            d = DURATION.match(s)
            if d and any(d.groups()):
                h, m, sec = (int(x) if x else 0 for x in d.groups())
                minutes = h * 60 + m + (1 if sec >= 30 else 0)
                header.append(f"Duration: {s}")
                continue
        v = VTT_VOICE.match(s)
        if v:
            who, s = v.group(1).strip(), v.group(2).strip()
        else:
            m = SPEAKER_LINE.match(line)
            if m:
                who = m.group("who").strip()
                continue
        if who is None:
            header.append(s)
            continue
        if FILLER.match(s):
            continue
        if turns and turns[-1][0] == who:
            turns[-1][1].append(s)
        else:
            turns.append([who, [s]])
    out = header[:4] + [""]
    for w, parts in turns:
        out.append(f"{w}: {' '.join(parts)}")
        out.append("")
    return "\n".join(out).strip() + "\n", minutes


def cmd_clean_transcript(args):
    src = Path(args.src)
    text, minutes = clean_transcript(raw_text(src))
    dst = Path(args.out) if args.out else src.with_name(src.stem + "_clean.txt")
    if dst.exists() and not args.force:
        sys.exit(f"{dst} exists; pass --force to replace it (never use this on a source/ file).")
    dst.write_text(text, encoding="utf-8")
    print(f"{dst}  ({len(text):,} chars, duration {minutes if minutes is not None else '?'} min)")


INBOX_NAME = re.compile(r"^(?P<name>.+?)[_ -](?P<date>\d{4}-\d{2}-\d{2})$")


def match_client_by_name(clients: list[dict], name: str) -> list[dict]:
    n = re.sub(r"[^a-z]", "", name.lower())
    hits = []
    for c in clients:
        keys = [c["name"], c["folder"], *c["aliases"].split(";"), *c["name"].split()]
        keys = [re.sub(r"[^a-z]", "", k.lower()) for k in keys if k.strip()]
        if n and any(n == k or (len(k) > 2 and k in n) for k in keys):
            hits.append(c)
    return hits


def meeting_for_date(client_dir: Path, date: str) -> Path | None:
    for m in meeting_dirs(client_dir):
        src = m / "source"
        if src.is_dir() and any(date in p.name or date.replace("-", "") in p.name for p in src.iterdir()):
            return m
        marker = m / "meeting.json"
        if marker.is_file() and json.loads(marker.read_text(encoding="utf-8")).get("date") == date:
            return m
    return None


def file_one(root: Path, cfg: dict, client: dict, date: str, files: list[Path],
             label: str | None, dry: bool) -> list[str]:
    cdir = root / cfg["clients_dir"] / client["folder"]
    report = []
    meeting = meeting_for_date(cdir, date)
    if meeting is None:
        lbl = label or f"Session_{date}"
        if dry:
            report.append(f"  would create meeting folder {lbl} for {client['folder']}")
            meeting = cdir / "01_Meetings" / f"NN_{lbl}"
        else:
            meeting = new_meeting(root, cfg, client, lbl)
            (meeting / "meeting.json").write_text(json.dumps({"date": date}), encoding="utf-8")
            report.append(f"  created {meeting.relative_to(root)}")
    src_dir = meeting / "source"
    minutes = None
    for f in files:
        target = src_dir / f.name
        if target.exists():
            report.append(f"  skip {f.name}: already in source/ (never overwritten)")
            continue
        if dry:
            report.append(f"  would copy {f.name} -> {target.relative_to(root)}")
        else:
            src_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, target)
            report.append(f"  copied {f.name} -> {target.relative_to(root)}")
    text_src = next((f for f in files if f.suffix.lower() in (".txt", ".vtt")), None) or \
        next((f for f in files if f.suffix.lower() == ".docx"), None)
    if text_src is not None:
        clean_path = meeting / "analysis" / f"transcript_clean_{date}.txt"
        if not clean_path.exists() and not dry:
            text, minutes = clean_transcript(raw_text(text_src))
            clean_path.parent.mkdir(parents=True, exist_ok=True)
            clean_path.write_text(text, encoding="utf-8")
            report.append(f"  clean transcript -> {clean_path.relative_to(root)}"
                          + (f" (duration {minutes} min)" if minutes else ""))
    if minutes and not dry:
        mj = meeting / "meeting.json"
        data = json.loads(mj.read_text(encoding="utf-8")) if mj.is_file() else {"date": date}
        data["actual_min"] = minutes
        mj.write_text(json.dumps(data), encoding="utf-8")
    return report


def cmd_file_inbox(args):
    root = need_root(args)
    cfg = load_config(root)
    inbox = root / cfg["inbox_dir"]
    clients = read_csv(ledger(root, "clients"), CLIENT_COLS)
    state = load_state(root)
    filed = set(state.get("filed_inbox", []))
    groups: dict[tuple, list[Path]] = {}
    unmatched, ambiguous = [], []
    for f in sorted(inbox.glob("*")):
        if not f.is_file() or f.suffix.lower() not in (".txt", ".docx", ".vtt") or f.name in filed:
            continue
        m = INBOX_NAME.match(f.stem)
        if not m:
            unmatched.append(f"{f.name}: name is not Name_YYYY-MM-DD")
            continue
        hits = match_client_by_name(clients, m.group("name"))
        if len(hits) != 1:
            (ambiguous if hits else unmatched).append(
                f"{f.name}: " + (("matches " + ", ".join(h['folder'] for h in hits)) if hits else "no client match"))
            continue
        groups.setdefault((hits[0]["client_id"], m.group("date")), []).append(f)
    by_id = {c["client_id"]: c for c in clients}
    print("Inbox filing" + (" (dry run)" if args.dry_run else ""))
    for (cid, date), files in sorted(groups.items()):
        print(f"- {by_id[cid]['folder']} {date}")
        for line in file_one(root, cfg, by_id[cid], date, files, None, args.dry_run):
            print(line)
        if not args.dry_run:
            filed.update(f.name for f in files)
            touch_contact(root, cid, date)
    for title, items in (("Ask the consultant (no match)", unmatched), ("Ask the consultant (ambiguous)", ambiguous)):
        if items:
            print(f"\n{title}:")
            for i in items:
                print(f"  {i}")
    if not args.dry_run:
        state["filed_inbox"] = sorted(filed)
        save_state(root, state)
    if groups and not args.dry_run:
        print("\nNext: run /sbaic:process-session for each filed meeting.")


TEAMS_REC = re.compile(r"^(?P<title>.+?)-(?P<d>\d{8})_(?P<t>\d{6})")


# ------------------------------------------------------------ recordings
def mp4_minutes(path: Path) -> float | None:
    """Length of an .mp4 in minutes from its mvhd box, standard library only."""
    try:
        with path.open("rb") as fh:
            def boxes(end):
                while fh.tell() + 8 <= end:
                    start = fh.tell()
                    hdr = fh.read(8)
                    size, kind = int.from_bytes(hdr[:4], "big"), hdr[4:8]
                    if size == 1:
                        size = int.from_bytes(fh.read(8), "big")
                    elif size == 0:
                        size = end - start
                    if size < 8:
                        return
                    yield kind, start, size
                    fh.seek(start + size)
            end = path.stat().st_size
            for kind, start, size in boxes(end):
                if kind != b"moov":
                    continue
                fh.seek(start + 8)
                for k2, s2, z2 in boxes(start + size):
                    if k2 == b"mvhd":
                        fh.seek(s2 + 8)
                        ver = fh.read(1)[0]
                        fh.read(3)
                        if ver == 1:
                            fh.read(16); scale = int.from_bytes(fh.read(4), "big"); dur = int.from_bytes(fh.read(8), "big")
                        else:
                            fh.read(8); scale = int.from_bytes(fh.read(4), "big"); dur = int.from_bytes(fh.read(4), "big")
                        return round(dur / scale / 60, 1) if scale else None
    except (OSError, IndexError, ValueError):
        return None
    return None


def cloud_only(path: Path) -> bool:
    """True for a OneDrive file that is not downloaded; reading it would pull the whole video."""
    try:
        a = getattr(path.stat(), "st_file_attributes", 0)
    except OSError:
        return True
    return bool(a & (0x400000 | 0x40000 | 0x1000))  # recall on data access, recall on open, offline


def rec_minutes(root: Path, path: Path) -> float | None:
    """mp4_minutes with a cache in .sbaic/rec_minutes.json; skips files that are only in the cloud."""
    cf = root / ".sbaic" / "rec_minutes.json"
    try:
        cache = json.loads(cf.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    try:
        key = f"{path.name}|{path.stat().st_size}"
    except OSError:
        return None
    if key in cache:
        return cache[key]
    if cloud_only(path):
        return None
    m = mp4_minutes(path)
    if m:
        cache[key] = m
        try:
            cf.write_text(json.dumps(cache, indent=1), encoding="utf-8")
        except OSError:
            pass
    return m


def client_keys(c: dict) -> set:
    ks = {c["name"].lower(), c["name"].split()[0].lower() if c["name"] else ""}
    ks |= {a.strip().lower() for a in c.get("aliases", "").split(";") if a.strip()}
    return {k for k in ks if len(k) >= 3}


def recording_client(clients: list[dict], title: str) -> list[dict]:
    t = re.sub(r"\s+", " ", title).lower()
    return [c for c in clients if any(re.search(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])", t) for k in client_keys(c))]


def rec_dir_of(cfg: dict, override: str | None = None) -> Path:
    return Path(override or os.environ.get("SBAIC_RECORDINGS_DIR") or cfg.get("recordings_dir") or "")


def dir_ok(p: Path) -> bool:
    try:
        return bool(str(p)) and str(p) != "." and p.is_dir()
    except OSError:
        return False


REC_FIX = ("is not reachable from here. Check that OneDrive is running and the Recordings folder is synced on this PC, "
           "or fix recordings_dir in .sbaic/config.json.")


def recordings(root: Path, cfg: dict, clients: list[dict], rec_dir: Path | None = None) -> list[dict]:
    """Teams recordings matched to one client each: [{client_id, date, start, file, path}]."""
    rec_dir = rec_dir or Path(os.environ.get("SBAIC_RECORDINGS_DIR") or cfg.get("recordings_dir") or "")
    out = []
    try:
        if not str(rec_dir) or not rec_dir.is_dir():
            return out
        files = sorted(rec_dir.glob("*.mp4"))
    except OSError:  # folder not reachable from here (another machine's path, no permission)
        return out
    for f in files:
        m = TEAMS_REC.match(f.stem)
        if not m:
            continue
        hits = recording_client(clients, m.group("title"))
        if len(hits) != 1:
            continue
        when = dt.datetime.strptime(m.group("d") + m.group("t")[:4], "%Y%m%d%H%M")
        out.append({"client_id": hits[0]["client_id"], "date": when.date().isoformat(),
                    "start": when.strftime("%H:%M"), "file": f.name, "path": f})
    return out


STAGED_COLS = ["time", "action", "client_id", "summary", "status", "detail"]


def stage_action(root: Path, action: dict) -> Path:
    """Write one action for the Client Desk Review panel; nothing is applied here."""
    sd = root / "ledger" / "_staged"
    sd.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc)
    action.setdefault("id", now.strftime("%Y-%m-%dT%H-%M-%S-") + f"{now.microsecond // 1000:03d}Z_{action['client_id']}_{action['kind']}")
    action.setdefault("created", now.strftime("%Y-%m-%dT%H:%M:%S.000Z"))
    p = sd / f"{action['id']}.json"
    p.write_text(json.dumps(action, indent=2), encoding="utf-8")
    log = root / "ledger" / "actions.csv"
    new = not log.is_file()
    with log.open("a", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(STAGED_COLS)
        w.writerow([action["created"], action["kind"], action["client_id"], action["summary"], "staged", action.get("source", "")])
    return p


def staged_keys(root: Path) -> set:
    keys = set()
    sd = root / "ledger" / "_staged"
    for sub in ("", "_done", "_discarded"):
        d = sd / sub if sub else sd
        if d.is_dir():
            for f in d.glob("*.json"):
                try:
                    k = json.loads(f.read_text(encoding="utf-8")).get("key")
                    if k:
                        keys.add(k)
                except (OSError, ValueError):
                    pass
    return keys


# ------------------------------------------------------------ Claude Code workflows
HEADLESS_RULES = ("You are running headless from Client Desk with nobody watching. Draft only: never send, "
                  "submit, book, delete or post anything, and never enter hours in Workday or Zoho. Anything that "
                  "would send goes into outbox/ as a numbered draft. Where the workflow says to ask the consultant, "
                  "write the question under a heading 'Ask you' at the end of your reply and carry on with what is "
                  "safe, or stop. Never edit, move or delete anything in a source/ folder. Before looking for any file, "
                  "run sbaic.py where (with --client for one client) and use the places it lists, in order. Say "
                  "something is missing only after checking every place; if a place is unreachable (wrong Microsoft "
                  "account, OneDrive not synced, no browser), say which one and the exact next step.")
HEADLESS_TOOLS = ["Read", "Glob", "Grep", "Edit", "Write", "Task", "Agent", "TodoWrite", "WebSearch", "WebFetch",
                  "Bash(py:*)", "Bash(python:*)", "Bash(python3:*)"]
WORKFLOWS = {  # name: (needs client, safe to run headless)
    "process-session": (True, True), "pre-discovery": (True, True), "client": (True, True),
    "wrap-up": (True, True), "final-report": (True, True), "check": (False, True), "week": (False, True),
    "after-meetings": (False, False), "catch-up": (False, False), "log": (True, True), "new-client": (False, True),
    "intake": (True, True),
}


def claude_bin(cfg: dict) -> str | None:
    c = cfg.get("claude_cmd") or "claude"
    return shutil.which(c) or (c if Path(c).is_file() else None)


def run_claude(root: Path, cfg: dict, prompt: str, name: str, timeout: int = 3600, echo: bool = True) -> int:
    """Run one plugin workflow through Claude Code without a window; save the reply to reports/runs/."""
    import subprocess
    exe = claude_bin(cfg)
    if not exe:
        print("Claude Code was not found on PATH. Install it, or set claude_cmd in .sbaic/config.json.")
        return 127
    runs = root / "reports" / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    out = runs / f"{dt.datetime.now():%Y-%m-%d_%H%M}_{re.sub(r'[^A-Za-z0-9_-]+', '_', name)[:60]}.md"
    cmd = [exe, "-p", prompt, "--permission-mode", "acceptEdits", "--append-system-prompt", HEADLESS_RULES,
           "--output-format", "stream-json", "--verbose", "--allowedTools", *HEADLESS_TOOLS]
    say = (lambda t: print(t, flush=True)) if echo else (lambda t: None)
    say(f"Running {prompt} with Claude Code (draft only). The reply is saved to reports/runs/{out.name}")
    changed, final, err = [], "", False
    with out.open("w", encoding="utf-8") as fh:
        fh.write(f"# {prompt}\n\nStarted {dt.datetime.now():%Y-%m-%d %H:%M}\n\n")
        try:
            pr = subprocess.Popen(cmd, cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as e:
            say(f"ERROR Could not start Claude Code: {e}")
            return 127
        try:
            for line in pr.stdout:
                ev = None
                if line.startswith("{"):
                    try:
                        ev = json.loads(line)
                    except ValueError:
                        ev = None
                if ev is None:  # not stream-json (older Claude Code, or an error message): pass it through
                    fh.write(line); fh.flush(); say(line.rstrip("\n"))
                    continue
                if ev.get("type") == "assistant":
                    for b in (ev.get("message") or {}).get("content") or []:
                        if b.get("type") == "tool_use":
                            st = _step_text(root, b.get("name", ""), b.get("input") or {})
                            if b.get("name") in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
                                f = _rel(root, (b.get("input") or {}).get("file_path", ""))
                                if f and f not in changed:
                                    changed.append(f)
                            say("STEP " + st)
                            fh.write(f"- {st}\n"); fh.flush()
                        elif b.get("type") == "text" and b.get("text", "").strip():
                            say("SAY " + b["text"].strip().splitlines()[0][:200])
                elif ev.get("type") == "result":
                    final = ev.get("result") or ""
                    err = bool(ev.get("is_error")) or ev.get("subtype") not in (None, "success")
            code = pr.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            pr.kill(); code = 124
            say("ERROR Stopped: it ran longer than an hour.")
        if err and code == 0:
            code = 1
        if final:
            fh.write("\n## Reply\n\n" + final.strip() + "\n")
            say("")
            say(final.strip())
        if changed:
            fh.write("\n## Files written\n\n" + "".join(f"- {f}\n" for f in changed))
            say("")
            say("CHANGED " + "; ".join(changed))
        fh.write(f"\n\nFinished {dt.datetime.now():%Y-%m-%d %H:%M}, exit {code}\n")
    say(f"REPORT reports/runs/{out.name}")
    return code


def _rel(root: Path, f: str) -> str:
    if not f:
        return ""
    try:
        return Path(f).resolve().relative_to(root.resolve()).as_posix()
    except (ValueError, OSError):
        return Path(f).name


def _step_text(root: Path, tool: str, inp: dict) -> str:
    """One plain line for each thing Claude does, for the desk's progress view."""
    f = _rel(root, inp.get("file_path") or inp.get("notebook_path") or "")
    if tool == "Read":
        return f"Reading {f}"
    if tool in ("Write",):
        return f"Writing {f}"
    if tool in ("Edit", "MultiEdit", "NotebookEdit"):
        return f"Updating {f}"
    if tool in ("Glob", "Grep"):
        return f"Searching for {str(inp.get('pattern', ''))[:60]}"
    if tool == "Bash":
        c = str(inp.get("command", ""))
        subs = set(re.findall(r'add_parser\("([a-z-]+)"', Path(__file__).read_text(encoding="utf-8")))
        m = [w for w in re.findall(r"sbaic\.py\"?\s+(?:--root\s+(?:\"[^\"]*\"|\S+)\s+)?([a-z][a-z-]*)", c) if w in subs]
        w = c.split()[0].strip('"') if c.split() else "a command"
        return f"Running sbaic {m[0]}" if m else f"Running {Path(w).name} ({c[:60]})" if len(c) > len(w) else f"Running {w}"
    if tool in ("WebSearch", "WebFetch"):
        return "Searching the web" if tool == "WebSearch" else f"Reading {str(inp.get('url', ''))[:80]}"
    if tool in ("Task", "Agent"):
        return f"Asking a helper: {str(inp.get('description', ''))[:60]}"
    if tool == "TodoWrite":
        return "Planning the steps"
    if tool == "Skill":
        return f"Loading {inp.get('skill', inp.get('command', 'a skill'))}"
    return f"Using {tool}"


def cmd_claude(args):
    """Run a plugin workflow through Claude Code: headless (draft only) or in its own window."""
    root = need_root(args)
    cfg = load_config(root)
    if args.workflow not in WORKFLOWS:
        sys.exit(f"Unknown workflow {args.workflow}. Choose one of: {', '.join(WORKFLOWS)}")
    need_client, headless_ok = WORKFLOWS[args.workflow]
    if need_client and not args.rest:
        sys.exit(f"/sbaic:{args.workflow} needs a client.")
    prompt = " ".join([f"/sbaic:{args.workflow}", *args.rest]).strip()
    if args.window or not headless_ok:
        import subprocess
        exe = claude_bin(cfg)
        if not exe:
            sys.exit("Claude Code was not found on PATH. Install it, or set claude_cmd in .sbaic/config.json.")
        if os.name != "nt":
            sys.exit(f"Open a terminal in {root} and run: claude \"{prompt}\"")
        subprocess.Popen([exe, prompt], cwd=str(root), creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
        print(f"WINDOW Opened Claude Code in its own window with {prompt}. Approve each step there; it keeps running after this.")
        return
    sys.exit(run_claude(root, cfg, prompt, f"{args.workflow}_{'_'.join(args.rest)}"))


TASK_NAME = "SBAIC Client Desk auto-run"


def task_xml(exe: Path, arguments: str, workdir: Path) -> str:
    """Task Scheduler definition: every 30 minutes, also on battery, catches up after sleep, never two at once."""
    from xml.sax.saxutils import escape as x
    start = dt.datetime.now().replace(second=0, microsecond=0).isoformat()
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>SBAIC Client Desk after-meeting sweep</Description></RegistrationInfo>
  <Triggers><TimeTrigger><StartBoundary>{start}</StartBoundary><Enabled>true</Enabled>
    <Repetition><Interval>PT30M</Interval><StopAtDurationEnd>false</StopAtDurationEnd></Repetition></TimeTrigger></Triggers>
  <Principals><Principal id="Author"><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <IdleSettings><StopOnIdleEnd>false</StopOnIdleEnd><RestartOnIdle>false</RestartOnIdle></IdleSettings>
    <ExecutionTimeLimit>PT2H</ExecutionTimeLimit>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author"><Exec><Command>{x(str(exe))}</Command><Arguments>{x(arguments)}</Arguments><WorkingDirectory>{x(str(workdir))}</WorkingDirectory></Exec></Actions>
</Task>
"""


def cmd_schedule(args):
    """Turn the after-meeting auto-run on or off (Windows Task Scheduler, every 30 minutes)."""
    import subprocess
    root = need_root(args)
    cfg = load_config(root)
    script = Path(__file__).resolve()
    if os.name != "nt":
        line = f'*/30 * * * * "{sys.executable}" "{script}" --root "{root}" autorun' + (" --claude" if args.claude else "")
        if args.action == "status":
            print("Scheduling is set up from Windows. On this system add this line with crontab -e:\n" + line)
        else:
            print("This system is not Windows. Add this line with crontab -e:\n" + line)
        return
    q = subprocess.run(["schtasks", "/Query", "/TN", TASK_NAME], capture_output=True, text=True)
    if args.action == "status":
        print("on" if q.returncode == 0 else "off")
        return
    if args.action == "off":
        if q.returncode != 0:
            print("Auto-run was already off.")
            return
        r = subprocess.run(["schtasks", "/Delete", "/F", "/TN", TASK_NAME], capture_output=True, text=True)
        print("Auto-run is off." if r.returncode == 0 else "Could not turn it off: " + (r.stderr or r.stdout).strip())
        return
    pyw = Path(sys.executable).with_name("pythonw.exe")
    exe = pyw if pyw.is_file() else Path(sys.executable)
    xf = root / ".sbaic" / "autorun_task.xml"
    xf.write_text(task_xml(exe, f'"{script}" --root "{root}" autorun' + (" --claude" if args.claude else ""), root), encoding="utf-16")
    r = subprocess.run(["schtasks", "/Create", "/F", "/TN", TASK_NAME, "/XML", str(xf)], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("Could not schedule it: " + (r.stderr or r.stdout).strip())
    cf = root / ".sbaic" / "config.json"
    raw = json.loads(cf.read_text(encoding="utf-8"))
    raw["autorun_claude"] = bool(args.claude)
    cf.write_text(json.dumps(raw, indent=2), encoding="utf-8")
    print(f"Auto-run is on: every 30 minutes Windows checks for meetings that ended over "
          f"{cfg.get('autorun_delay_min', 60)} minutes ago, files the recording, stages the session log for Review "
          "and refreshes the desk" + (", then runs /sbaic:process-session for meetings with a transcript." if args.claude else "."))


def cmd_autorun(args):
    """The after-meeting sweep the desk schedules: file new recordings, stage the
    session logs for Review, file inbox transcripts, then rebuild the dashboard."""
    root = need_root(args)
    cfg = load_config(root)
    tz = None
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(cfg.get("timezone") or "America/Chicago")
    except Exception:
        pass
    now = dt.datetime.now(tz).replace(tzinfo=None) if tz else dt.datetime.now()
    delay = float(cfg.get("autorun_delay_min", 60))
    look = int(args.days or cfg.get("autorun_lookback_days", 14))
    clients = read_csv(ledger(root, "clients"), CLIENT_COLS)
    by_id = {c["client_id"]: c for c in clients}
    sessions = read_csv(ledger(root, "sessions"), SESSION_COLS)
    done = staged_keys(root)
    lines = [f"Auto-run {now:%Y-%m-%d %H:%M}"]
    rec_dir = Path(args.dir) if args.dir else None
    recs = recordings(root, cfg, clients, rec_dir)
    try:
        rec_ok = dir_ok(rec_dir or rec_dir_of(cfg))
    except OSError:
        rec_ok = False
    if not recs and not rec_ok:
        lines.append(f"  recordings folder {rec_dir or rec_dir_of(cfg)} {REC_FIX}")
    grouped = {}
    for r in recs:
        grouped.setdefault((r["client_id"], r["date"]), []).append(r)
    for (cid, date), rs in sorted(grouped.items()):
        d = dt.date.fromisoformat(date)
        if (now.date() - d).days > look:
            continue
        mins = sum(m for m in (rec_minutes(root, r["path"]) for r in rs) if m)
        start = dt.datetime.fromisoformat(f"{date}T{rs[0]['start']}")
        if now < start + dt.timedelta(minutes=(mins or 60) + delay):
            lines.append(f"  later: {by_id[cid]['name']} {date} (runs {delay:g} min after the meeting ends)")
            continue
        if any(s["client_id"] == cid and s["date"][:10] and abs((dt.date.fromisoformat(s["date"][:10]) - d).days) <= 1 for s in sessions):
            continue
        key = f"autorun:{cid}:{date}"
        if key in done:
            continue
        c = by_id[cid]
        for line in file_one(root, cfg, c, date, [r["path"] for r in rs], None, args.dry_run):
            lines.append(line)
        held = sum(1 for s in sessions if s["client_id"] == cid and s["no_show"] != "yes")
        nm = c["next_meeting"]
        bm = re.match(r"^(\d{4}-\d\d-\d\d)(?:[ T]\d\d:\d\d)?\s*(.*)$", nm or "")
        booked_here = bool(bm and bm.group(1) == date)
        lab = (bm.group(2).strip() if booked_here else "")
        label = lab if lab and len(lab) <= 24 and "(" not in lab else ("Discovery" if held == 0 else f"S{held + 1}")
        actual = max(5, round(mins or 0)) if mins else 60
        cmds = [["log-session", cid, "--date", date, "--session", label, "--actual-min", str(actual)]]
        if booked_here:
            cmds.append(["update-client", cid, "--next-meeting", ""])
        summary = (f"Log {label} with {c['name']} on {date} as held, {actual} min "
                   + ("from the recording" if mins else "(recording length unknown, check it)")
                   + (", and clear the booking" if booked_here else ""))
        if args.dry_run:
            lines.append(f"  would stage: {summary}")
        else:
            stage_action(root, {"kind": "log-held", "client_id": cid, "client": c["name"], "summary": summary,
                                "commands": cmds, "key": key, "source": "autorun"})
            lines.append(f"  staged: {summary}")
    for c in clients:
        bm = re.match(r"^(\d{4}-\d\d-\d\d)(?:[ T](\d\d):(\d\d))?", c["next_meeting"] or "")
        if not bm:
            continue
        start = dt.datetime.fromisoformat(bm.group(1) + (f"T{bm.group(2)}:{bm.group(3)}" if bm.group(2) else "T09:00"))
        if now > start + dt.timedelta(minutes=60 + delay) and (c["client_id"], bm.group(1)) not in grouped \
                and not any(s["client_id"] == c["client_id"] and s["date"][:10] == bm.group(1) for s in sessions):
            lines.append(f"  needs you: {c['name']} was booked {c['next_meeting']} and no recording or session was found")
    inbox = root / cfg.get("inbox_dir", "_transcripts_inbox")
    if not args.dry_run and inbox.is_dir() and any(p.is_file() and not p.name.startswith(".") for p in inbox.iterdir()):
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            try:
                cmd_file_inbox(argparse.Namespace(root=str(root), dry_run=False))
            except SystemExit as e:
                print(e)
        lines += ["  " + x for x in buf.getvalue().splitlines() if x.strip()]
    if not args.dry_run and (args.claude or cfg.get("autorun_claude")):
        st = load_state(root)
        doneset = set(st.get("autorun_processed", []))
        cdir = root / cfg.get("clients_dir", "03_CLIENTS")
        for c in clients:
            md = cdir / c.get("folder", "") / "01_Meetings"
            if not c.get("folder") or not md.is_dir():
                continue
            for m in sorted(md.iterdir()):
                dm = re.search(r"(\d{4})[-_](\d\d)[-_](\d\d)", m.name)
                if not m.is_dir() or m.name.startswith("_") or not dm:
                    continue
                mdate = "-".join(dm.groups())
                if (now.date() - dt.date.fromisoformat(mdate)).days > look:
                    continue
                key = f"{c['client_id']}:{mdate}"
                has_tx = any((m / "analysis").glob("transcript_clean_*")) if (m / "analysis").is_dir() else False
                bf, tf = m / "brief" / "brief.md", md / "_NEW_MEETING_TEMPLATE" / "brief" / "brief.md"
                has_brief = bf.is_file() and bf.stat().st_size > 0 and not (tf.is_file() and bf.read_bytes() == tf.read_bytes())
                if has_tx and not has_brief and key not in doneset:
                    code = run_claude(root, cfg, f"/sbaic:process-session {c['client_id']} {mdate}",
                                      f"process-session_{c['client_id']}_{mdate}", echo=False)
                    lines.append(f"  Claude process-session {c['name']} {mdate}: " + ("done, see reports/runs" if code == 0 else f"exit {code}, see reports/runs"))
                    doneset.add(key)
        st["autorun_processed"] = sorted(doneset)
        save_state(root, st)
    if not args.dry_run:
        import dashboard
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            dashboard.cmd_dashboard(argparse.Namespace(root=str(root), out=None, portable=False, open=False))
        lines.append("  dashboard refreshed")
        st = load_state(root)
        st["last_autorun"] = now.strftime("%Y-%m-%d %H:%M")
        save_state(root, st)
        (root / "reports").mkdir(exist_ok=True)
        with (root / "reports" / "autorun.log").open("a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


def cmd_pull_recordings(args):
    root = need_root(args)
    cfg = load_config(root)
    rec_dir = rec_dir_of(cfg, args.dir)
    if not str(rec_dir) or str(rec_dir) == ".":
        sys.exit("recordings_dir is not set. Set it with /sbaic:setup to the synced OneDrive Recordings folder.")
    if not dir_ok(rec_dir):
        sys.exit(f"The recordings folder {rec_dir} {REC_FIX}")
    clients = read_csv(ledger(root, "clients"), CLIENT_COLS)
    state = load_state(root)
    seen = set(state.get("pulled_recordings", []))
    since = parse_date(args.since) if args.since else None
    print("Recordings" + (" (dry run)" if args.dry_run else ""))
    asks = []
    for f in sorted(rec_dir.glob("*.mp4")):
        if f.name in seen:
            continue
        m = TEAMS_REC.match(f.stem)
        if not m:
            asks.append(f"{f.name}: not a Teams recording name")
            continue
        date = dt.datetime.strptime(m.group("d"), "%Y%m%d").date()
        if since and date < since:
            continue
        title = m.group("title")
        hits = []
        for c in clients:
            if c["name"] and c["name"].lower() in title.lower():
                hits.append(c)
        if not hits:
            hits = match_client_by_name(clients, title.split(" - ")[0])
        if len(hits) != 1:
            asks.append(f"{f.name}: " + ("ambiguous" if hits else "no client match"))
            continue
        print(f"- {hits[0]['folder']} {date}")
        for line in file_one(root, cfg, hits[0], date.isoformat(), [f], None, args.dry_run):
            print(line)
        if not args.dry_run:
            seen.add(f.name)
    if asks:
        print("\nAsk the consultant:")
        for a in asks:
            print(f"  {a}")
    if not args.dry_run:
        state["pulled_recordings"] = sorted(seen)
        save_state(root, state)
    print("\nRecordings are copied, never moved, so OneDrive stays intact.")


# ------------------------------------------------------------------- hours
def round_hours(minutes: float, cfg: dict) -> float:
    step = float(cfg["billing"].get("round_to", 0.5))
    h = minutes / 60.0
    if cfg["billing"].get("rounding") == "up":
        import math
        v = math.ceil(h / step - 1e-9) * step
    else:
        v = int(h / step + 0.5) * step
    return max(step, v)


def touch_contact(root: Path, cid: str, date: str) -> None:
    rows = read_csv(ledger(root, "clients"), CLIENT_COLS)
    for r in rows:
        if r["client_id"] == cid and (not r["last_contact"] or r["last_contact"] < date):
            r["last_contact"] = date
    write_csv(ledger(root, "clients"), CLIENT_COLS, rows)


def cmd_log_session(args):
    root = need_root(args)
    cfg = load_config(root)
    c = find_client(root, args.client)
    date = parse_date(args.date).isoformat() if args.date else today()
    b = cfg["billing"]
    dup = [s for s in read_csv(ledger(root, "sessions"), SESSION_COLS) if s["client_id"] == c["client_id"] and s["date"][:10] == date]
    if dup and not args.force:
        sys.exit(f"{c['name']} already has a session logged on {date} ({dup[0]['session'] or 'Session'}). "
                 "Nothing was logged. Add --force if this really is a second session that day.")
    if args.no_show:
        if not args.slot_min:
            sys.exit("--no-show needs --slot-min (the booked length).")
        core = round_hours(args.slot_min, cfg)
        hours = core + b["prep_hours"]
        split = (core, b["prep_hours"], 0)
        detail = f"no-show: slot {core} + prep {b['prep_hours']}"
    else:
        if not args.actual_min:
            sys.exit("Give --actual-min (from the transcript duration), or --no-show.")
        core = round_hours(args.actual_min, cfg)
        hours = core + b["prep_hours"] + b["post_hours"]
        split = (core, b["prep_hours"], b["post_hours"])
        detail = f"session {core} + prep {b['prep_hours']} + post {b['post_hours']}"
    append_csv(ledger(root, "sessions"), SESSION_COLS, {
        "date": date, "client_id": c["client_id"], "session": args.session or "",
        "slot_min": args.slot_min or "", "actual_min": args.actual_min or "",
        "no_show": "yes" if args.no_show else "", "hours": f"{split[0]:g}",
        "meeting_folder": args.meeting or "", "note": args.note or ""})
    append_csv(ledger(root, "hours"), HOURS_COLS, {
        "date": date, "client_id": c["client_id"],
        "activity": f"{args.session or 'Session'}" + (" (no-show)" if args.no_show else ""),
        "hours": f"{hours:g}", "engagement": f"{split[0]:g}", "prep": f"{split[1]:g}",
        "admin": f"{split[2]:g}", "workday": "", "zoho": "", "team_sheet": "",
        "note": detail})
    touch_contact(root, c["client_id"], date)
    refresh_card(root, c["client_id"])
    print(f"{c['folder']} {date}: {hours:g} h ({detail})")


def refresh_card(root: Path, cid: str) -> None:
    cfg = load_config(root)
    for c in read_csv(ledger(root, "clients"), CLIENT_COLS):
        if c["client_id"] == cid and (root / cfg["clients_dir"] / c["folder"]).is_dir():
            write_card(root, cfg, c)


def cmd_log_email(args):
    root = need_root(args)
    cfg = load_config(root)
    c = find_client(root, args.client)
    date = parse_date(args.date).isoformat() if args.date else today()
    hours = cfg["billing"]["email_hours"] * args.count
    append_csv(ledger(root, "hours"), HOURS_COLS, {
        "date": date, "client_id": c["client_id"], "activity": "Email",
        "hours": f"{hours:g}", "engagement": "0", "prep": "0", "admin": f"{hours:g}",
        "workday": "", "zoho": "", "team_sheet": "",
        "note": args.note or f"{args.count} email(s)"})
    touch_contact(root, c["client_id"], date)
    print(f"{c['folder']} {date}: {hours:g} h email")


def cmd_log_hours(args):
    root = need_root(args)
    c = find_client(root, args.client) if args.client not in ("-", "admin") else {"client_id": "admin", "folder": "admin"}
    date = parse_date(args.date).isoformat() if args.date else today()
    append_csv(ledger(root, "hours"), HOURS_COLS, {
        "date": date, "client_id": c["client_id"], "activity": args.activity,
        "hours": f"{args.hours:g}",
        **{k: (f"{args.hours:g}" if k == args.kind else "0") for k in ("engagement", "prep", "admin")},
        "workday": "", "zoho": "", "team_sheet": "",
        "note": args.note or ""})
    print(f"{c['folder']} {date}: {args.hours:g} h {args.activity}")


def in_range(d: str, start: dt.date | None, end: dt.date | None) -> bool:
    try:
        x = parse_date(d)
    except SystemExit:
        return False
    return (start is None or x >= start) and (end is None or x <= end)


def cmd_mark(args):
    root = need_root(args)
    field = {"workday": "workday", "zoho": "zoho", "sheet": "team_sheet"}[args.system]
    start = parse_date(args.start) if args.start else None
    end = parse_date(args.end) if args.end else None
    rows = read_csv(ledger(root, "hours"), HOURS_COLS)
    n = 0
    for r in rows:
        if in_range(r["date"], start, end) and (not args.client or r["client_id"] == find_client(root, args.client)["client_id"]):
            if r[field] != "yes":
                r[field] = "yes"
                n += 1
    write_csv(ledger(root, "hours"), HOURS_COLS, rows)
    print(f"Marked {n} rows as entered in {args.system}.")


def week_bounds(ref: dt.date) -> tuple[dt.date, dt.date]:
    start = ref - dt.timedelta(days=ref.weekday())
    return start, start + dt.timedelta(days=6)


def cmd_week(args):
    root = need_root(args)
    cfg = load_config(root)
    if args.start:
        start = parse_date(args.start)
        end = parse_date(args.end) if args.end else start + dt.timedelta(days=6)
    else:
        start, end = week_bounds(dt.date.today())
    clients = {c["client_id"]: c for c in read_csv(ledger(root, "clients"), CLIENT_COLS)}
    rows = [r for r in read_csv(ledger(root, "hours"), HOURS_COLS) if in_range(r["date"], start, end)]
    rows.sort(key=lambda r: (r["date"], r["client_id"]))
    name = lambda cid: clients.get(cid, {}).get("business") or clients.get(cid, {}).get("name") or cid
    out = [f"# Hours {start} to {end}", "",
           f"Billing rule: session rounded to {cfg['billing']['round_to']} h + {cfg['billing']['prep_hours']} prep "
           f"+ {cfg['billing']['post_hours']} post; no-show = slot + prep; email = {cfg['billing']['email_hours']} h.", "",
           "## Team sheet rows (hours tab)", "",
           "| Date | Client | Activity | Hours | Note | In sheet |", "|---|---|---|---:|---|---|"]
    for r in rows:
        out.append(f"| {r['date']} | {name(r['client_id'])} | {r['activity']} | {r['hours']} | {r['note']} | {r['team_sheet'] or 'no'} |")
    daily: dict[str, float] = {}
    for r in rows:
        daily[r["date"]] = daily.get(r["date"], 0) + float(r["hours"] or 0)
    out += ["", "## Workday (daily totals)", "", "| Date | Hours | Entered |", "|---|---:|---|"]
    for d in sorted(daily):
        entered = all(r["workday"] == "yes" for r in rows if r["date"] == d)
        out.append(f"| {d} | {daily[d]:g} | {'yes' if entered else 'no'} |")
    total = sum(daily.values())
    out += ["", f"**Total: {total:g} h**", "", "## Zoho (by client)", "", "| Client | Hours | Entered |", "|---|---:|---|"]
    per: dict[str, float] = {}
    for r in rows:
        per[r["client_id"]] = per.get(r["client_id"], 0) + float(r["hours"] or 0)
    for cid, h in sorted(per.items()):
        entered = all(r["zoho"] == "yes" for r in rows if r["client_id"] == cid)
        out.append(f"| {name(cid)} | {h:g} | {'yes' if entered else 'no'} |")
    all_rows = read_csv(ledger(root, "hours"), HOURS_COLS)
    backlog = sum(float(r["hours"] or 0) for r in all_rows if r["workday"] != "yes")
    out += ["", f"Not yet in Workday (all dates): {backlog:g} h", "",
            "Workday and Zoho are entered by hand or through the browser. Never press Submit without the consultant's OK."]
    text = "\n".join(out) + "\n"
    rep = root / "reports" / f"week_{start}.md"
    rep.parent.mkdir(exist_ok=True)
    rep.write_text(text, encoding="utf-8")
    print(text)
    print(f"Saved {rep.relative_to(root)}")


# ---------------------------------------------------------------- checking
def is_template_copy(path: Path, template: Path) -> bool:
    if not path.is_file():
        return True
    if template.is_file():
        return path.read_text(encoding="utf-8", errors="ignore").strip() == \
            template.read_text(encoding="utf-8", errors="ignore").strip()
    return path.stat().st_size < 80


def gaps(root: Path, cfg: dict) -> dict:
    cdir = root / cfg["clients_dir"]
    tmpl = cdir / "_CLIENT_TEMPLATE"
    tm = tmpl / "01_Meetings" / "_NEW_MEETING_TEMPLATE"
    state = load_state(root)
    filed = set(state.get("filed_inbox", []))
    inbox = root / cfg["inbox_dir"]
    res = {"unfiled_inbox": [], "meetings_without_source": [], "meetings_without_brief": [],
           "blank_next_steps": [], "sessions_without_hours": [], "clients_not_in_ledger": [],
           "over_cap": [], "stale_contact": []}
    if inbox.is_dir():
        res["unfiled_inbox"] = [p.name for p in sorted(inbox.iterdir())
                                if p.is_file() and p.suffix.lower() in (".txt", ".docx", ".vtt") and p.name not in filed]
    clients = read_csv(ledger(root, "clients"), CLIENT_COLS)
    known = {c["folder"] for c in clients}
    hours = read_csv(ledger(root, "hours"), HOURS_COLS)
    sessions = read_csv(ledger(root, "sessions"), SESSION_COLS)
    for d in sorted(cdir.glob("Client_*")) if cdir.is_dir() else []:
        if d.name not in known:
            res["clients_not_in_ledger"].append(d.name)
    for c in clients:
        d = cdir / c["folder"]
        if not d.is_dir():
            continue
        closed = inactive(c["phase"])
        for m in meeting_dirs(d):
            src = m / "source"
            if not src.is_dir() or not any(src.iterdir()):
                res["meetings_without_source"].append(f"{c['folder']}/{m.name}")
            bdir = m / "brief"
            has_brief = bdir.is_dir() and any(
                f.is_file() and not is_template_copy(f, tm / "brief" / f.name) for f in bdir.iterdir())
            if not has_brief:
                res["meetings_without_brief"].append(f"{c['folder']}/{m.name}")
            mj = m / "meeting.json"
            if mj.is_file():
                date = json.loads(mj.read_text(encoding="utf-8")).get("date")
                if date and not any(s["client_id"] == c["client_id"] and s["date"] == date for s in sessions):
                    res["sessions_without_hours"].append(f"{c['folder']} {date}")
        if not closed and meeting_dirs(d):
            ns = d / "03_Next_Steps" / "next_meeting_agenda.md"
            if is_template_copy(ns, tmpl / "03_Next_Steps" / "next_meeting_agenda.md"):
                res["blank_next_steps"].append(c["folder"])
        total = sum(float(h["hours"] or 0) for h in hours if h["client_id"] == c["client_id"])
        cap = float(cfg.get("hours_cap_per_client", 20))
        if total >= cap * 0.8:
            res["over_cap"].append(f"{c['folder']}: {total:g} of {cap:g} h")
        if not closed and c["last_contact"]:
            try:
                days = (dt.date.today() - parse_date(c["last_contact"])).days
                if days > int(cfg.get("stale_contact_days", 14)):
                    res["stale_contact"].append(f"{c['folder']}: {days} days")
            except SystemExit:
                pass
    return res


LABELS = {
    "unfiled_inbox": "Unfiled inbox transcripts",
    "meetings_without_source": "Meeting folders with an empty source/",
    "meetings_without_brief": "Meetings with no brief yet",
    "blank_next_steps": "Active clients with a blank Next Steps agenda",
    "sessions_without_hours": "Filed meetings with no session logged in the ledger",
    "clients_not_in_ledger": "Client folders missing from ledger/clients.csv",
    "over_cap": "Clients at 80% or more of the hours cap",
    "stale_contact": "Active clients with no contact recently",
}


def cmd_validate(args):
    root = need_root(args)
    cfg = load_config(root)
    res = gaps(root, cfg)
    out = [f"# Workspace check {today()}", ""]
    n = 0
    for k, label in LABELS.items():
        items = res[k]
        n += len(items)
        out.append(f"## {label}: {len(items)}")
        out += [f"- {i}" for i in items] or ["- none"]
        out.append("")
    hours = read_csv(ledger(root, "hours"), HOURS_COLS)
    wd = sum(float(h["hours"] or 0) for h in hours if h["workday"] != "yes")
    zo = sum(float(h["hours"] or 0) for h in hours if h["zoho"] != "yes")
    out += [f"## Hours not yet entered", f"- Workday: {wd:g} h", f"- Zoho: {zo:g} h", ""]
    text = "\n".join(out)
    rep = root / "reports" / f"validate_{today()}.md"
    rep.parent.mkdir(exist_ok=True)
    rep.write_text(text, encoding="utf-8")
    print(text)
    print(f"{n} gap(s). Saved {rep.relative_to(root)}")


def _app_files(root: Path, cfg: dict, c: dict) -> list[str]:
    """Application files already on disk for a client, in the order a workflow should use them."""
    keys = {slug(c["name"]).lower(), slug(c.get("business", "")).lower()} - {""}
    keys |= {k.replace("_", "") for k in keys}
    out = []
    intake = root / "_intake"
    if intake.is_dir():
        for f in sorted(intake.iterdir()):
            n = f.name.lower().replace("-", "_").replace(" ", "_")
            if f.is_file() and any(k and (k in n or k in n.replace("_", "")) for k in keys):
                out.append(f.relative_to(root).as_posix())
    d = root / cfg["clients_dir"] / c["folder"] / "01_Meetings"
    for m in sorted(d.glob("*Pre_Discovery*/source")) if d.is_dir() else []:
        out += [f.relative_to(root).as_posix() for f in sorted(m.iterdir()) if f.is_file()]
    return out


def where_map(root: Path, cfg: dict, client: dict | None = None) -> list[dict]:
    """Every source the workflows read, where it is, whether it is reachable, and what to do if not."""
    out = []

    def add(key, what, loc, status, detail="", fix=""):
        out.append({"key": key, "what": what, "where": str(loc), "status": status, "detail": detail, "next": fix})

    def folder(key, what, path: Path, pattern="*", fix=""):
        try:
            if path.is_dir():
                n = sum(1 for f in path.glob(pattern) if f.is_file())
                return add(key, what, path, "ok", f"{n} file{'s' if n != 1 else ''}")
        except OSError as e:
            return add(key, what, path, "unreachable", str(e), fix)
        add(key, what, path, "missing", "", fix)

    clients = read_csv(ledger(root, "clients"), CLIENT_COLS)
    lg = ledger(root, "clients")
    add("ledger", "Ledger (clients, sessions, hours: the only source for hours and dates)", lg.parent,
        "ok" if lg.is_file() else "missing", f"{len(clients)} clients" if lg.is_file() else "",
        "" if lg.is_file() else "Run /sbaic:setup in this folder.")
    folder("clients", "Client folders", root / cfg["clients_dir"], "Client_*/CLIENT.md", "Set clients_dir in .sbaic/config.json.")
    folder("templates", "Templates (briefs, emails)", root / "01_TEMPLATES", "*.md", "Copy 01_TEMPLATES from the plugin's templates/workspace.")
    folder("intake", "Saved applications", root / "_intake", "*", "Created on first use; drop downloaded application PDFs here.")
    folder("inbox", "Transcript inbox (sbaic.py file-inbox files these)", root / cfg["inbox_dir"], "*", "Set inbox_dir in .sbaic/config.json.")
    dl = cfg.get("downloads_dir") or ""
    if dl:
        folder("downloads", "Downloads (Teams transcripts land here)", Path(dl), "*", "Fix downloads_dir in .sbaic/config.json.")
    else:
        add("downloads", "Downloads (Teams transcripts land here)", "not set", "not set", "", "Set downloads_dir in .sbaic/config.json.")
    rd = os.environ.get("SBAIC_RECORDINGS_DIR") or cfg.get("recordings_dir") or ""
    if rd:
        try:
            ok = Path(rd).is_dir()
            mp4 = sorted(Path(rd).glob("*.mp4")) if ok else []
            dates = sorted(m.group("d") for m in (TEAMS_REC.match(f.stem) for f in mp4) if m)
            add("recordings", "Teams recordings (minutes only, never opened)", rd, "ok" if ok else "unreachable",
                f"{len(mp4)} recordings" + (f", newest {dates[-1][:4]}-{dates[-1][4:6]}-{dates[-1][6:]}" if dates else ""),
                "" if ok else "OneDrive is not synced on this PC, or recordings_dir is wrong. Open OneDrive, or fix the path.")
        except OSError as e:
            add("recordings", "Teams recordings", rd, "unreachable", str(e), "Check that OneDrive is running and signed in.")
    else:
        add("recordings", "Teams recordings", "not set", "not set", "", "Set recordings_dir to the synced OneDrive Recordings folder.")
    folder("outbox", "Drafts waiting for approval", root / "outbox", "*.md")
    sy = cfg.get("systems", {})
    who = cfg.get("work_email") or "the work account"
    q = cfg.get("intake_queue") or {}
    add("queue", "Intake queue: new client applications (browser, read only)", q.get("where") or "not set",
        "browser" if q.get("where") else "not set", q.get("layout", ""),
        f"Teams must be signed in as {who}. If the team is not listed, switch account, or download the PDF into _intake/."
        if q.get("where") else "Set intake_queue.where in .sbaic/config.json to the Teams folder path.")
    for k, what, url in (("email", "Client email (browser)", sy.get("outlook_url")), ("calendar", "Calendar (browser)", sy.get("calendar_url")),
                         ("teams", "Teams chats and meeting transcripts (browser)", sy.get("teams_url"))):
        add(k, what, url or "not set", "browser" if url else "not set", f"signed in as {who}",
            f"If it opens the wrong account, sign out and in as {who}." if url else f"Set systems.{k}_url.")
    ts = cfg.get("team_sheet", {}).get("where")
    add("team_sheet", "Team spreadsheet (browser)", ts or "not set", "browser" if ts else "not set", "",
        "" if ts else "Set team_sheet.where, or paste rows by hand.")
    for k in ("workday", "zoho"):
        u = sy.get(f"{k}_url")
        add(k, f"{k.title()} time entry (browser, stop before Submit)", u or "not set", "browser" if u else "not set", "",
            "" if u else f"Set systems.{k}_url.")
    if client:
        c = client
        d = root / cfg["clients_dir"] / c["folder"]
        add("client", f"{c['name']} ({c['client_id']}) folder", d.relative_to(root).as_posix(), "ok" if d.is_dir() else "missing",
            f"phase {c['phase'] or '?'}, step {c['step'] or '?'}", "" if d.is_dir() else "Run sbaic.py new-client, or fix folder in ledger/clients.csv.")
        apps = _app_files(root, cfg, c)
        add("application", "Application", "; ".join(apps) if apps else (q.get("where", "") + f" > {c.get('business') or c['name']}"),
            "ok" if apps else ("browser" if q.get("where") else "missing"),
            f"{len(apps)} file(s) on disk" if apps else "not on disk yet: get it from the intake queue folder named after the business",
            "" if apps else f"Open the queue folder '{c.get('business') or c['name']}', download the PDF to _intake/{slug(c['name'])}_application.pdf.")
        for m in meeting_dirs(d):
            src = [f.name for f in (m / "source").glob("*") if f.is_file()] if (m / "source").is_dir() else []
            tr = sorted((m / "analysis").glob("transcript_clean_*")) if (m / "analysis").is_dir() else []
            mj = json.loads((m / "meeting.json").read_text(encoding="utf-8")) if (m / "meeting.json").is_file() else {}
            add("meeting", f"Meeting {m.name}", m.relative_to(root).as_posix(), "ok" if (src or tr) else "empty",
                f"source {len(src)}, clean transcript {'yes' if tr else 'no'}" + (f", {mj.get('actual_min')} min" if mj.get("actual_min") else ""),
                "" if (src or tr) else "Transcript: inbox, downloads, then Teams meeting recap > Transcript.")
        try:
            recs = [r for r in recordings(root, cfg, clients) if r["client_id"] == c["client_id"]]
        except Exception:
            recs = []
        if recs:
            add("client_recordings", "Recordings matched to this client", rd, "ok", ", ".join(sorted({r["date"] for r in recs})[-6:]))
    return out


def cmd_where(args):
    """Print where every source is, so a workflow never concludes 'not found' after looking in one place."""
    root = need_root(args)
    cfg = load_config(root)
    c = find_client(root, args.client) if args.client else None
    rows = where_map(root, cfg, c)
    if args.json:
        print(json.dumps(rows, indent=1))
        return
    mark = {"ok": "OK     ", "browser": "BROWSER", "missing": "MISSING", "unreachable": "NO LINK", "not set": "NOT SET", "empty": "EMPTY  "}
    print(f"SBAIC sources for {root}" + (f", client {c['name']}" if c else ""))
    for r in rows:
        print(f"{mark.get(r['status'], r['status'])}  {r['what']}: {r['where']}" + (f"  ({r['detail']})" if r["detail"] else ""))
        if r["next"] and r["status"] != "ok":
            print(f"         next: {r['next']}")
    print("Rule: something is 'not found' only after every place for it was checked. Unreachable is not the same as missing.")


def cmd_doctor(args):
    """One health check for the desk and for you: every dependency the after-meeting loop needs."""
    import subprocess
    root = need_root(args)
    cfg = load_config(root)
    st = load_state(root)
    now = dt.datetime.now()
    out = []

    def add(key, label, level, detail):
        out.append({"key": key, "label": label, "level": level, "detail": detail})

    def age(p: Path):
        try:
            return (now - dt.datetime.fromtimestamp(p.stat().st_mtime)).total_seconds() / 3600
        except OSError:
            return None

    def ago(h):
        return "never" if h is None else f"{h * 60:.0f} min ago" if h < 1 else f"{h:.0f} h ago" if h < 48 else f"{h / 24:.0f} days ago"

    add("python", "Python", "ok", f"Python {sys.version.split()[0]}")
    exe = claude_bin(cfg)
    ver = ""
    if exe:
        try:
            ver = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30).stdout.strip().splitlines()[0]
        except Exception:
            ver = ""
    add("claude", "Claude Code", "ok" if exe else "bad",
        f"Claude Code {ver}".strip() if exe else "Not found. Install Claude Code, or set claude_cmd in .sbaic/config.json.")
    rd = Path(os.environ.get("SBAIC_RECORDINGS_DIR") or cfg.get("recordings_dir") or "")
    try:
        ok = bool(str(rd)) and str(rd) != "." and rd.is_dir()
        mp4 = list(rd.glob("*.mp4")) if ok else []
    except OSError:
        ok, mp4 = False, []
    cloud = sum(1 for f in mp4 if cloud_only(f))
    add("recordings", "Teams recordings", "ok" if ok else "warn",
        (f"{len(mp4)} recordings in {rd}" + (f", {cloud} only in OneDrive (minutes come from the cache)" if cloud else "")) if ok
        else "Folder not set or not reachable. Set recordings_dir in .sbaic/config.json.")
    if os.name == "nt":
        q = subprocess.run(["schtasks", "/Query", "/TN", TASK_NAME, "/V", "/FO", "LIST"], capture_output=True, text=True)
        on = q.returncode == 0
        last = st.get("last_autorun", "")
        lh = (now - dt.datetime.strptime(last, "%Y-%m-%d %H:%M")).total_seconds() / 3600 if last else None
        lvl = "ok" if on and lh is not None and lh < 2 else "warn"
        add("autorun", "Auto-run", lvl, ("On, every 30 minutes" if on else "Off") + f". Last sweep {ago(lh)}." + (" It should run every 30 minutes; check that the PC was awake." if on and (lh is None or lh >= 2) else ""))
    else:
        add("autorun", "Auto-run", "warn", "Scheduling is set up from Windows.")
    lh = min((h for h in (age(ledger(root, n)) for n in ("clients", "sessions", "hours")) if h is not None), default=None)
    add("ledger", "Ledger", "ok" if lh is not None else "bad", f"Last change {ago(lh)}" if lh is not None else "ledger/ files missing")
    dh = age(root / "reports" / "dashboard_data.json")
    add("desk", "Desk data", "ok" if dh is not None and dh < 1 else "warn", f"Built {ago(dh)}")
    sd = root / "ledger" / "_staged"
    n = len(list(sd.glob("*.json"))) if sd.is_dir() else 0
    add("staged", "Waiting in Review", "warn" if n else "ok", f"{n} change{'s' if n != 1 else ''}" if n else "Nothing waiting")
    g = gaps(root, cfg)
    ng = sum(len(v) for v in g.values())
    add("gaps", "Workspace gaps", "warn" if ng else "ok", f"{ng} found by validate" if ng else "None")
    if getattr(args, "json", False):
        print(json.dumps(out))
        return
    mark = {"ok": "OK  ", "warn": "WARN", "bad": "FAIL"}
    for c in out:
        print(f"{mark[c['level']]}  {c['label']}: {c['detail']}")


def cmd_status(args):
    root = find_root(getattr(args, "root", None))
    if not root:
        if args.hook:
            print("SBAIC plugin: no workspace in this folder. Run /sbaic:setup to create one.")
            return
        sys.exit("No SBAIC workspace found. Run /sbaic:setup first.")
    cfg = load_config(root)
    res = gaps(root, cfg)
    clients = read_csv(ledger(root, "clients"), CLIENT_COLS)
    hours = read_csv(ledger(root, "hours"), HOURS_COLS)
    upcoming = sorted([(c["next_meeting"], c["name"]) for c in clients
                       if c["next_meeting"] and c["next_meeting"][:10] >= today()])[:3]
    waiting = [c["name"] for c in clients if c["waiting_on"].strip()]
    wd = sum(float(h["hours"] or 0) for h in hours if h["workday"] != "yes")
    lines = [f"SBAIC workspace: {root}",
             f"Consultant: {cfg.get('consultant_name') or '(not set: run /sbaic:setup)'}",
             f"Clients: {len(clients)} ({sum(1 for c in clients if not inactive(c['phase']))} active)",
             f"Inbox to file: {len(res['unfiled_inbox'])} | Meetings without a brief: {len(res['meetings_without_brief'])}"
             f" | Sessions not logged: {len(res['sessions_without_hours'])}",
             f"Hours not in Workday: {wd:g}",
             "Next meetings: " + ("; ".join(f"{d} {n}" for d, n in upcoming) if upcoming else "none in ledger"),
             "Waiting on reply: " + (", ".join(waiting) if waiting else "none")]
    if args.hook:
        lines.append("Rules: never send, book or submit without the consultant's explicit OK; never overwrite source/ files.")
    print("\n".join(lines))


def cmd_update_client(args):
    root = need_root(args)
    c = find_client(root, args.client)
    rows = read_csv(ledger(root, "clients"), CLIENT_COLS)
    for r in rows:
        if r["client_id"] != c["client_id"]:
            continue
        for field in ("phase", "step", "last_contact", "next_meeting", "waiting_on", "business", "emails", "aliases"):
            v = getattr(args, field)
            if v is not None:
                r[field] = v
        if args.note:
            r["status_note"] = (r["status_note"] + " | " if r["status_note"] else "") + f"{today()}: {args.note}"
    write_csv(ledger(root, "clients"), CLIENT_COLS, rows)
    refresh_card(root, c["client_id"])
    print(f"Updated {c['folder']}")


# -------------------------------------------------------------- client card
CARD_START, CARD_END = "<!-- ledger:start -->", "<!-- ledger:end -->"


def card_block(root: Path, cfg: dict, c: dict) -> str:
    hours = read_csv(ledger(root, "hours"), HOURS_COLS)
    sessions = read_csv(ledger(root, "sessions"), SESSION_COLS)
    used = sum(float(h["hours"] or 0) for h in hours if h["client_id"] == c["client_id"])
    cap = float(cfg.get("hours_cap_per_client", 20))
    n = sum(1 for s in sessions if s["client_id"] == c["client_id"] and s["no_show"] != "yes")
    days = ""
    if c["last_contact"]:
        try:
            days = f" ({(dt.date.today() - parse_date(c['last_contact'])).days} days ago)"
        except SystemExit:
            pass
    flags = []
    if used >= cap * 0.8:
        flags.append(f"near the {cap:g} h cap")
    if days and not inactive(c["phase"]) and \
            (dt.date.today() - parse_date(c["last_contact"])).days > int(cfg.get("stale_contact_days", 14)):
        flags.append("no recent contact")
    lines = [CARD_START,
             f"| Ledger | as of {today()} |", "|---|---|",
             f"| Client | {c['name']} ({c['client_id']}) |",
             f"| Business | {c['business']} |",
             f"| Phase / step | {c['phase']} / {c['step']} |",
             f"| Sessions held | {n} |",
             f"| Hours used | {used:g} of {cap:g} |",
             f"| Last contact | {c['last_contact'] or 'none'}{days} |",
             f"| Next meeting | {c['next_meeting'] or 'not booked'} |",
             f"| Waiting on | {c['waiting_on'] or 'nothing'} |",
             f"| Emails | {c['emails']} |",
             f"| Flags | {', '.join(flags) if flags else 'none'} |",
             CARD_END]
    return "\n".join(lines)


def write_card(root: Path, cfg: dict, c: dict) -> Path:
    d = root / cfg["clients_dir"] / c["folder"]
    p = d / "CLIENT.md"
    if not p.is_file():
        tmpl = root / cfg["clients_dir"] / "_CLIENT_TEMPLATE" / "CLIENT.md"
        text = tmpl.read_text(encoding="utf-8") if tmpl.is_file() else f"# Client card\n\n{CARD_START}\n{CARD_END}\n"
        text = text.replace("# Client card", f"# Client card: {c['name']}", 1)
    else:
        text = p.read_text(encoding="utf-8")
    if text.startswith("# Client card\n"):
        text = text.replace("# Client card", f"# Client card: {c['name']}", 1)
    block = card_block(root, cfg, c)
    if CARD_START in text and CARD_END in text:
        a, rest = text.split(CARD_START, 1)
        _, b = rest.split(CARD_END, 1)
        text = a + block + b
    else:
        text = text.rstrip() + "\n\n" + block + "\n"
    p.write_text(text, encoding="utf-8")
    return p


def cmd_card(args):
    root = need_root(args)
    cfg = load_config(root)
    clients = read_csv(ledger(root, "clients"), CLIENT_COLS)
    targets = clients if args.all else [find_client(root, args.client)] if args.client else []
    if not targets:
        sys.exit("Give a client, or --all.")
    for c in targets:
        if (root / cfg["clients_dir"] / c["folder"]).is_dir():
            print(write_card(root, cfg, c).relative_to(root))


def cmd_client_context(args):
    """UserPromptSubmit hook: if the prompt names a client, point Claude to that card."""
    try:
        data = json.load(sys.stdin)
    except Exception:
        return
    cwd = data.get("cwd") or "."
    root = None
    for p in [Path(cwd).resolve(), *Path(cwd).resolve().parents]:
        if (p / ".sbaic" / "config.json").is_file():
            root = p
            break
    if not root:
        return
    cfg = load_config(root)
    prompt = (data.get("prompt") or "").lower()
    hits = []
    for c in read_csv(ledger(root, "clients"), CLIENT_COLS):
        keys = [c["name"], c["business"], *[a for a in c["aliases"].split(";")]]
        keys = [k.strip().lower() for k in keys if len(k.strip()) > 2]
        if any(re.search(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])", prompt) for k in keys):
            hits.append(c)
    if not hits or len(hits) > 3:
        return
    lines = []
    for c in hits:
        card = root / cfg["clients_dir"] / c["folder"] / "CLIENT.md"
        lines.append(f"Client mentioned: {c['name']} ({c['folder']}), phase {c['phase']}, step {c['step']}, "
                     f"last contact {c['last_contact'] or 'none'}, next meeting {c['next_meeting'] or 'not booked'}. "
                     f"Card: {card if card.is_file() else 'missing, run sbaic.py card ' + c['client_id']}.")
    lines.append("For questions about this client or prepping their next session, use the sbaic client-agent "
                 "with the card, latest brief and 03_Next_Steps only.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                             "additionalContext": "\n".join(lines)}}))


# --------------------------------------------------------------------- cli
def main(argv=None):
    for stream in (sys.stdout, sys.stderr):  # Windows pipes default to cp1252; never crash on a name or a dash
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(prog="sbaic", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", help="workspace folder (default: search upward from here)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init"); s.add_argument("--config-json", help="JSON file with answers from setup"); s.set_defaults(f=cmd_init)
    sub.add_parser("config").set_defaults(f=cmd_config)

    s = sub.add_parser("new-client"); s.add_argument("name"); s.add_argument("--business"); s.add_argument("--emails")
    s.add_argument("--aliases"); s.add_argument("--id"); s.set_defaults(f=cmd_new_client)

    s = sub.add_parser("new-meeting"); s.add_argument("client"); s.add_argument("label"); s.set_defaults(f=cmd_new_meeting)

    s = sub.add_parser("clean-transcript"); s.add_argument("src"); s.add_argument("--out"); s.add_argument("--force", action="store_true")
    s.set_defaults(f=cmd_clean_transcript)

    s = sub.add_parser("file-inbox"); s.add_argument("--dry-run", action="store_true"); s.set_defaults(f=cmd_file_inbox)

    s = sub.add_parser("pull-recordings"); s.add_argument("--dir"); s.add_argument("--since"); s.add_argument("--dry-run", action="store_true")
    s.set_defaults(f=cmd_pull_recordings)

    s = sub.add_parser("log-session"); s.add_argument("client"); s.add_argument("--date"); s.add_argument("--session", help="e.g. Discovery, S3")
    s.add_argument("--actual-min", type=float); s.add_argument("--slot-min", type=float); s.add_argument("--no-show", action="store_true")
    s.add_argument("--meeting"); s.add_argument("--note")
    s.add_argument("--force", action="store_true", help="log even if a session is already logged that day"); s.set_defaults(f=cmd_log_session)

    s = sub.add_parser("log-email"); s.add_argument("client"); s.add_argument("--date"); s.add_argument("--count", type=int, default=1)
    s.add_argument("--note"); s.set_defaults(f=cmd_log_email)

    s = sub.add_parser("log-hours"); s.add_argument("client", help="client, or 'admin' for non-client time"); s.add_argument("hours", type=float)
    s.add_argument("activity"); s.add_argument("--date"); s.add_argument("--note")
    s.add_argument("--kind", choices=["engagement", "prep", "admin"], default="admin",
                   help="engagement = time with the client, prep = getting ready, admin = everything else (default)")
    s.set_defaults(f=cmd_log_hours)

    s = sub.add_parser("mark"); s.add_argument("system", choices=["workday", "zoho", "sheet"]); s.add_argument("--start"); s.add_argument("--end")
    s.add_argument("--client"); s.set_defaults(f=cmd_mark)

    s = sub.add_parser("week"); s.add_argument("--start"); s.add_argument("--end"); s.set_defaults(f=cmd_week)
    sub.add_parser("validate").set_defaults(f=cmd_validate)
    s = sub.add_parser("autorun", help="after-meeting sweep: file recordings, stage session logs, refresh the dashboard")
    s.add_argument("--dir", help="recordings folder (default recordings_dir)"); s.add_argument("--days", type=int, help="look back this many days (default 14)")
    s.add_argument("--claude", action="store_true", help="also run /sbaic:process-session for filed meetings with no brief")
    s.add_argument("--dry-run", action="store_true"); s.set_defaults(f=cmd_autorun)
    s = sub.add_parser("claude", help="run a plugin workflow through Claude Code (draft only, or --window)")
    s.add_argument("workflow"); s.add_argument("rest", nargs="*"); s.add_argument("--window", action="store_true")
    s.set_defaults(f=cmd_claude)
    s = sub.add_parser("schedule", help="turn the after-meeting auto-run on or off (Windows Task Scheduler)")
    s.add_argument("action", choices=["on", "off", "status"]); s.add_argument("--claude", action="store_true")
    s.set_defaults(f=cmd_schedule)
    s = sub.add_parser("where", help="where every source is (ledger, recordings, inbox, intake queue, email...), with next steps")
    s.add_argument("--client"); s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_where)
    s = sub.add_parser("doctor", help="health check: Python, Claude Code, recordings, auto-run, ledger, desk data")
    s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_doctor)
    s = sub.add_parser("status"); s.add_argument("--hook", action="store_true"); s.set_defaults(f=cmd_status)

    s = sub.add_parser("update-client"); s.add_argument("client")
    for fld in ("phase", "step", "last_contact", "next_meeting", "waiting_on", "business", "emails", "aliases", "note"):
        s.add_argument("--" + fld.replace("_", "-"), dest=fld)
    s.set_defaults(f=cmd_update_client)

    s = sub.add_parser("card"); s.add_argument("client", nargs="?"); s.add_argument("--all", action="store_true"); s.set_defaults(f=cmd_card)
    sub.add_parser("client-context").set_defaults(f=cmd_client_context)
    s = sub.add_parser("dashboard"); s.add_argument("--out", help="output file (default reports/dashboard.html)")
    s.add_argument("--portable", action="store_true", help="leave out links to local files")
    s.add_argument("--open", action="store_true", help="open it in the browser")
    s.set_defaults(f=lambda a: __import__("dashboard").cmd_dashboard(a))

    args = p.parse_args(argv)
    args.f(args)


if __name__ == "__main__":
    main()
