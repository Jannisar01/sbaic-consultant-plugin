#!/usr/bin/env python3
"""dashboard.py: build the consultant's client dashboard from the workspace.

Reads only your own workspace: ledger/*.csv, each client's CLIENT.md card,
03_Next_Steps files and meeting folders. Writes one self-contained HTML file
(default reports/dashboard.html) that opens in any browser, offline.
Nothing is sent anywhere. Rerun it any time to refresh.

    python sbaic.py dashboard [--out PATH] [--portable] [--open]

--portable  leave out links to local files (use when you publish the page
            somewhere private, such as a claude.ai artifact)
--open      open the result in your default browser

Unless --portable is set it also writes reports/dashboard_data.json, which the
Client Desk desktop app reads to show your files live.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import webbrowser
from pathlib import Path

import sbaic as S

TEMPLATE = S.PLUGIN_ROOT / "templates" / "dashboard" / "dashboard.html"
PLACEHOLDER = "/*__SBAIC_DATA__*/null"
MAX_TEXT = 9000          # per file, so the page stays light
NEXT_STEP_FILES = [("next_meeting_agenda.md", "Next meeting agenda"),
                   ("client_homework.md", "Client homework"),
                   ("sbaic_deliverables.md", "What we owe them")]
SKIP_CARD_SECTIONS = {"contacts and preferences"}


def _num(v) -> float:
    try:
        return float(v or 0)
    except ValueError:
        return 0.0


def _read(p: Path, limit: int = MAX_TEXT) -> str:
    try:
        t = p.read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        return ""
    return t if len(t) <= limit else t[:limit].rstrip() + "\n\n_(cut here, open the file for the rest)_"


def local_now(cfg: dict) -> dt.datetime:
    """Now in the consultant's time zone (config 'timezone'), falling back to the machine clock."""
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo(cfg.get("timezone") or "UTC")).replace(tzinfo=None)
    except Exception:
        return dt.datetime.now()


TODAY = dt.date.today()


def _days_since(d: str) -> int | None:
    try:
        return (TODAY - S.parse_date(d[:10])).days
    except (SystemExit, ValueError):
        return None


def _is_blank_section(body: str) -> bool:
    """A card section with only labels, empty table heads or '1.' left from the template."""
    for line in body.splitlines():
        s = line.strip()
        if not s or re.fullmatch(r"\|?[\s|:-]*\|?", s):
            continue
        if s.startswith("|") and all(not c.strip() or c.strip() in ("Date", "Decision", "Who", "Item", "Since", "Due")
                                     for c in s.strip("|").split("|")):
            continue
        if re.fullmatch(r"(\d+\.|[-*])\s*([^:]{0,60}:)?\s*", s):
            continue
        return False
    return True


def split_row(h: dict) -> tuple[float, float, float]:
    """Engagement / prep / admin for one hours row. Uses the ledger columns when filled,
    otherwise reads the activity text (older rows)."""
    hrs = _num(h["hours"])
    e, p, a = (_num(h.get("engagement")), _num(h.get("prep")), _num(h.get("admin")))
    if any(h.get(k, "") != "" for k in ("engagement", "prep", "admin")) and abs(e + p + a - hrs) < 0.01:
        return e, p, a
    act = (h.get("activity") or "").lower()
    if h["client_id"] in ("", "admin"):
        return 0.0, 0.0, hrs
    if act.startswith("prep") or "meeting prep" in act:
        return 0.0, hrs, 0.0
    if act.startswith("client meeting") or "no-show" in act:
        return hrs, 0.0, 0.0
    if re.search(r"\b(session|discovery|deep dive)\b", act) and hrs >= 1.5:
        return hrs - 1.0, 0.5, 0.5
    return 0.0, 0.0, hrs


def summary_of(sections: list[dict]) -> str:
    """First plain line of the card's 'Where things stand' (or 'Who they are') section,
    skipping provenance notes, labels, lists and tables."""
    for want in ("where things stand", "who they are"):
        for sec in sections:
            if sec["title"].lower().startswith(want):
                for line in sec["md"].splitlines():
                    p = line.strip()
                    if p and not p.startswith(("_", "**", "-", "*", "|", "#", ">")):
                        return re.sub(r"\s+", " ", p)[:600]
    return ""


def card_sections(text: str) -> list[dict]:
    if S.CARD_START in text and S.CARD_END in text:
        a, rest = text.split(S.CARD_START, 1)
        text = a + rest.split(S.CARD_END, 1)[1]
    parts = re.split(r"(?m)^## +(.+)$", text)
    out = []
    for i in range(1, len(parts), 2):
        title, body = parts[i].strip(), parts[i + 1].strip()
        if title.lower() in SKIP_CARD_SECTIONS or _is_blank_section(body):
            continue
        out.append({"title": title, "md": body[:MAX_TEXT]})
    return out


def meeting_info(root: Path, mdir: Path, tmpl: Path, links: bool) -> dict:
    info = {"name": mdir.name, "date": "", "minutes": None, "has_source": False,
            "briefs": [], "brief_md": "", "path": ""}
    mj = mdir / "meeting.json"
    if mj.is_file():
        try:
            j = json.loads(mj.read_text(encoding="utf-8"))
            info["date"], info["minutes"] = j.get("date", ""), j.get("actual_min")
        except ValueError:
            pass
    if not info["date"]:
        m = re.search(r"(20\d\d)-(\d\d)-(\d\d)", mdir.name)
        info["date"] = m.group(0) if m else ""
    src = mdir / "source"
    info["has_source"] = src.is_dir() and any(src.iterdir())
    bdir = mdir / "brief"
    if bdir.is_dir():
        for f in sorted(bdir.iterdir()):
            if f.is_file() and not S.is_template_copy(f, tmpl / "brief" / f.name):
                info["briefs"].append({"name": f.name,
                                       "href": f.relative_to(root).as_posix() if links else ""})
                if f.suffix.lower() == ".md" and not info["brief_md"]:
                    info["brief_md"] = _read(f, 5000)
    if links:
        info["path"] = mdir.relative_to(root).as_posix()
    return info


def collect(root: Path, links: bool = True) -> dict:
    global TODAY
    cfg = S.load_config(root)
    now = local_now(cfg)
    TODAY = now.date()
    cap = _num(cfg.get("hours_cap_per_client", 20)) or 20
    stale = int(cfg.get("stale_contact_days", 14))
    cdir = root / cfg["clients_dir"]
    tmpl = cdir / "_CLIENT_TEMPLATE"
    tm = tmpl / "01_Meetings" / "_NEW_MEETING_TEMPLATE"
    clients = S.read_csv(S.ledger(root, "clients"), S.CLIENT_COLS)
    sessions = S.read_csv(S.ledger(root, "sessions"), S.SESSION_COLS)
    hours = S.read_csv(S.ledger(root, "hours"), S.HOURS_COLS)
    gaps = S.gaps(root, cfg)

    out = []
    for c in clients:
        cid = c["client_id"]
        d = cdir / c["folder"]
        my_s = sorted([s for s in sessions if s["client_id"] == cid], key=lambda r: r["date"], reverse=True)
        my_h = sorted([h for h in hours if h["client_id"] == cid], key=lambda r: r["date"], reverse=True)
        used = sum(_num(h["hours"]) for h in my_h)
        active = not S.inactive(c["phase"])
        days = _days_since(c["last_contact"]) if c["last_contact"] else None
        flags = []
        if used >= cap * 0.8:
            flags.append("near cap" if used < cap else "over cap")
        if active and days is not None and days > stale:
            flags.append("gone quiet")
        if c["waiting_on"].strip():
            flags.append("waiting on reply")
        if c["folder"] in gaps["blank_next_steps"]:
            flags.append("blank next steps")
        card = d / "CLIENT.md"
        last_session = next((s["date"] for s in my_s if s["no_show"] != "yes"), "")
        next_steps = []
        for fname, label in NEXT_STEP_FILES:
            f = d / "03_Next_Steps" / fname
            if f.is_file() and not S.is_template_copy(f, tmpl / "03_Next_Steps" / fname):
                upd = dt.date.fromtimestamp(f.stat().st_mtime).isoformat()
                next_steps.append({"title": label, "md": _read(f), "updated": upd,
                                   "stale": bool(last_session and upd < last_session),
                                   "href": f.relative_to(root).as_posix() if links else ""})
        if next_steps and all(n["stale"] for n in next_steps):
            flags.append("next steps out of date")
        nm = c["next_meeting"][:10]
        if nm and nm < TODAY.isoformat():
            flags.append("booked date passed")
        split = [0.0, 0.0, 0.0]
        for h in my_h:
            for i, v in enumerate(split_row(h)):
                split[i] += v
        meetings = [meeting_info(root, m, tm, links) for m in S.meeting_dirs(d)] if d.is_dir() else []
        out.append({
            **{k: c[k].replace("\\$", "$") for k in ("client_id", "name", "business", "emails", "phase", "step",
                                                        "last_contact", "next_meeting", "waiting_on", "status_note")},
            "folder": c["folder"] if links else "",
            "card_href": card.relative_to(root).as_posix() if links and card.is_file() else "",
            "active": active,
            "hours_used": round(used, 2),
            "engagement": round(split[0], 2), "prep": round(split[1], 2), "admin": round(split[2], 2),
            "last_session": last_session,
            "sessions_held": sum(1 for s in my_s if s["no_show"] != "yes"),
            "days_since": days,
            "workday_backlog": round(sum(_num(h["hours"]) for h in my_h if h["workday"] != "yes"), 2),
            "zoho_backlog": round(sum(_num(h["hours"]) for h in my_h if h["zoho"] != "yes"), 2),
            "flags": flags,
            "sessions": my_s,
            "hours": [{**h, **dict(zip(("engagement", "prep", "admin"), map(lambda x: round(x, 2), split_row(h))))}
                      for h in my_h],
            "meetings": meetings,
            "card": (cs := card_sections(card.read_text(encoding="utf-8", errors="ignore")) if card.is_file() else []),
            "summary": summary_of(cs),
            "next_steps": next_steps,
        })

    # optional: ledger/locations.csv (client_id,place,lat,lon,confidence,source) for the map
    locs = {}
    lp = S.ledger(root, "locations")
    if lp.is_file():
        import csv
        with lp.open(encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh):
                try:
                    locs[r["client_id"].strip()] = {"place": r.get("place", ""), "lat": float(r["lat"]), "lon": float(r["lon"]),
                                                    "confidence": r.get("confidence", ""), "source": r.get("source", "")}
                except (KeyError, ValueError):
                    pass
    # Teams recordings (only when recordings_dir is reachable from this machine)
    recs = S.recordings(root, cfg, clients) if hasattr(S, "recordings") else []
    sess_all = {}
    for s_ in sessions:
        sess_all.setdefault(s_["client_id"], []).append(s_)
    for c in out:
        mine = [r for r in recs if r["client_id"] == c["client_id"]]
        days = {}
        for r in mine:
            days.setdefault(r["date"], []).append(r)
        c["recordings"] = [{"date": d, "start": rs[0]["start"], "parts": len(rs)} for d, rs in sorted(days.items())]
        near = lambda d: [x for x in sess_all.get(c["client_id"], []) if x["date"][:10] and abs((dt.date.fromisoformat(x["date"][:10]) - dt.date.fromisoformat(d)).days) <= 1]
        c["unlogged_recordings"] = [x for x in c["recordings"] if not near(x["date"])]
        for x in c["unlogged_recordings"]:  # length from the files (cached, recent only), for the log dialog
            recent = (dt.date.today() - dt.date.fromisoformat(x["date"])).days <= 30
            mins = [S.rec_minutes(root, r["path"]) for r in days[x["date"]]] if recent else []
            x["min"] = round(sum(m for m in mins if m)) or None
        c["noshow_with_recording"] = [x["date"] for x in c["recordings"] if near(x["date"]) and all(y["no_show"] == "yes" for y in near(x["date"]))]
        if c["unlogged_recordings"]:
            c["flags"].append("recording not logged")
        # the card's narrative count vs the ledger
        m = re.search(r"Meetings to date[^:\n]*:\**\s*(\d+)", "\n".join(x.get("md", "") for x in c["card"]))
        total = len(c["sessions"])
        if m and int(m.group(1)) not in (total, c["sessions_held"]):
            c["card_mismatch"] = f"Card text says {m.group(1)} meetings; the ledger has {c['sessions_held']} held" + (f" and {total - c['sessions_held']} no-show" if total > c['sessions_held'] else "")
            c["flags"].append("card out of date")
    faces = root / ".sbaic" / "faces"
    for c in out:
        c["location"] = locs.get(c["client_id"])
        # profile pictures stay on this machine: only linked in the local page, never in --portable
        f = faces / f"{c['client_id']}.jpg"
        c["photo"] = f.relative_to(root).as_posix() if links and f.is_file() else ""

    names = {c["client_id"]: c["name"] for c in clients}
    return {
        "generated": now.strftime("%Y-%m-%d %H:%M"),
        "today": TODAY.isoformat(),
        "consultant": cfg.get("consultant_name") or cfg.get("short_name") or "",
        "org": cfg.get("org_name") or "SBAIC",
        "cap": cap,
        "stale_days": stale,
        "links": links,
        "clients": out,
        "hours": [{**h, "client": names.get(h["client_id"], h["client_id"] or "admin"),
                   **dict(zip(("engagement", "prep", "admin"), map(lambda x: round(x, 2), split_row(h))))}
                  for h in hours],
        "gaps": {
            "unfiled_inbox": gaps["unfiled_inbox"],
            "meetings_without_brief": gaps["meetings_without_brief"],
            "sessions_without_hours": gaps["sessions_without_hours"],
            "meetings_without_source": gaps["meetings_without_source"],
            "clients_not_in_ledger": gaps["clients_not_in_ledger"],
        },
        "folder_of": {c["folder"]: c["client_id"] for c in clients},
        "last_autorun": S.load_state(root).get("last_autorun", ""),
        "recordings_found": bool(recs),
        "runs": [{"file": f"reports/runs/{f.name}", "name": f.stem} for f in
                 sorted((root / "reports" / "runs").glob("*.md"), reverse=True)[:12]] if (root / "reports" / "runs").is_dir() else [],
    }


def render(data: dict) -> str:
    html = TEMPLATE.read_text(encoding="utf-8")
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--")
    if PLACEHOLDER not in html:
        raise SystemExit(f"Template is missing {PLACEHOLDER}")
    return html.replace(PLACEHOLDER, blob, 1)


def cmd_dashboard(args):
    root = S.need_root(args)
    data = collect(root, links=not args.portable)
    out = Path(args.out).expanduser() if args.out else root / "reports" / "dashboard.html"
    if not out.is_absolute():
        out = root / out
    try:  # links in the page are workspace-relative; prefix them from wherever the page is saved
        rel = os.path.relpath(root.resolve(), out.parent.resolve()).replace(os.sep, "/")
        data["link_base"] = "" if rel == "." else rel + "/"
    except ValueError:  # different drive on Windows
        data["link_base"] = root.resolve().as_uri() + "/"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(data), encoding="utf-8")
    if not args.portable:  # the desktop app reads this file live; it never leaves this machine
        live = {**data, "link_base": "", "root": str(root.resolve()), "script": str(Path(S.__file__).resolve())}
        (root / "reports").mkdir(exist_ok=True)
        (root / "reports" / "dashboard_data.json").write_text(json.dumps(live, ensure_ascii=False), encoding="utf-8")
    act = sum(1 for c in data["clients"] if c["active"])
    wd = sum(_num(h["hours"]) for h in data["hours"] if h["workday"] != "yes")
    print(f"Dashboard: {out}")
    print(f"{len(data['clients'])} clients ({act} active), {len(data['hours'])} hour rows, "
          f"{wd:g} h not in Workday. Generated {data['generated']}.")
    if args.open:
        webbrowser.open(out.resolve().as_uri())
