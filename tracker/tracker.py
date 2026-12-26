#!/usr/bin/env python3
"""Local job-application tracker (SQLite).

Usage (run from anywhere):
  tracker.py add --company "Microsoft" --role "Software Engineer II" --url URL [--job-id ID] [--location L] [--source notify|linkedin|gmail|other] [--sponsors yes|no|unknown] [--notes N]
  tracker.py list [--status S] [--level L] [--source BOARD] [--company C] [--limit N]
  tracker.py stats                                   # counts by board, level, status
  tracker.py boards [add NAME URL]                   # job boards we capture from
  tracker.py show ID                                 # one job + its contacts
  tracker.py set ID field=value [field=value ...]    # e.g. status=applied resume=resumes/applications/.../resume.pdf
  tracker.py applied ID --resume PATH [--followup-days 7]
  tracker.py contact ID --name N --title T --type recruiter|hiring_manager|alumni|engineer [--url LINKEDIN] [--message TEXT]
  tracker.py contact-set CONTACT_ID field=value ...  # e.g. status=sent sent_date=2026-12-01
  tracker.py due                                     # follow-ups due today or earlier
  tracker.py hold add|remove|list [COMPANY]          # companies on hold (skipped when adding)
  tracker.py export                                  # writes jobs.csv + contacts.csv next to the DB
"""
import argparse, csv, sqlite3, sys
from datetime import date, timedelta
from pathlib import Path

DB = Path(__file__).with_name("jobs.db")

JOB_STATUSES = ["new", "shortlisted", "drafting", "ready", "applied", "screen", "interview",
                "offer", "rejected", "withdrawn", "skipped"]
LEVELS = ["intern", "new_grad", "mid", "senior", "unknown"]   # senior = SDE 3 / Senior SWE (the cap)
CONTACT_STATUSES = ["drafted", "approved", "sent", "replied", "no_reply"]

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS jobs (
  id            INTEGER PRIMARY KEY,
  company       TEXT NOT NULL,
  role          TEXT NOT NULL,
  job_id        TEXT,
  job_url       TEXT,
  location      TEXT,
  source        TEXT,             -- job board it was first captured from (see boards table)
  also_seen_on  TEXT,             -- other boards that listed the same posting, comma-separated
  level         TEXT DEFAULT 'unknown'
                CHECK (level IN ({",".join(repr(s) for s in LEVELS)})),
  sponsors_visa TEXT DEFAULT 'unknown',
  status        TEXT NOT NULL DEFAULT 'shortlisted'
                CHECK (status IN ({",".join(repr(s) for s in JOB_STATUSES)})),
  date_posted   TEXT,
  date_found    TEXT DEFAULT (date('now','localtime')),
  applied_date  TEXT,
  resume_used   TEXT,
  cover_letter  TEXT,
  app_folder    TEXT,
  followup_date TEXT,
  notes         TEXT,
  UNIQUE (company, role, job_id)
);
CREATE TABLE IF NOT EXISTS contacts (
  id            INTEGER PRIMARY KEY,
  job           INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  name          TEXT NOT NULL,
  title         TEXT,
  type          TEXT CHECK (type IN ('recruiter','hiring_manager','alumni','engineer')),
  linkedin_url  TEXT,
  message       TEXT,
  status        TEXT NOT NULL DEFAULT 'drafted'
                CHECK (status IN ({",".join(repr(s) for s in CONTACT_STATUSES)})),
  sent_date     TEXT,
  followup_date TEXT,
  notes         TEXT
);
CREATE TABLE IF NOT EXISTS on_hold (company TEXT PRIMARY KEY COLLATE NOCASE);
CREATE TABLE IF NOT EXISTS boards (
  name        TEXT PRIMARY KEY,   -- value used in jobs.source
  url         TEXT,
  last_synced TEXT
);
CREATE INDEX IF NOT EXISTS jobs_url ON jobs(job_url);
"""

JOB_FIELDS = ["company", "role", "job_id", "job_url", "location", "source", "also_seen_on", "level",
              "sponsors_visa", "status", "date_posted", "date_found", "applied_date", "resume_used",
              "cover_letter", "app_folder", "followup_date", "notes"]


def migrate(con):
    """Rebuild the jobs table if it predates the level/date_posted/also_seen_on columns."""
    cols = {r[1] for r in con.execute("PRAGMA table_info(jobs)")}
    if not cols or "level" in cols:
        return
    # legacy_alter_table keeps contacts' foreign key pointing at "jobs", not "jobs_old"
    con.executescript("PRAGMA legacy_alter_table = ON; ALTER TABLE jobs RENAME TO jobs_old;")
    con.executescript(SCHEMA)
    shared = [c for c in JOB_FIELDS if c in cols]
    con.execute(f"INSERT INTO jobs (id, {', '.join(shared)}) SELECT id, {', '.join(shared)} FROM jobs_old")
    con.executescript("DROP TABLE jobs_old;")
    con.commit()
CONTACT_FIELDS = ["name", "title", "type", "linkedin_url", "message", "status",
                  "sent_date", "followup_date", "notes"]


def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = OFF")   # off during migration so contacts survive the rebuild
    migrate(con)
    con.executescript(SCHEMA)
    con.execute("PRAGMA foreign_keys = ON")
    return con


def add_job(con, company, role, url=None, job_id=None, location=None, source="other",
            sponsors="unknown", level="unknown", date_posted=None, notes=None, status="shortlisted"):
    """Insert a job. Returns (id, 'added'|'duplicate'|'held'). A URL already in the DB from another
    board is recorded in also_seen_on instead of creating a second row."""
    if con.execute("SELECT 1 FROM on_hold WHERE company = ?", (company,)).fetchone():
        return None, "held"
    if url:
        row = con.execute("SELECT id, source, also_seen_on FROM jobs WHERE job_url = ?", (url,)).fetchone()
        if row:
            seen = {s for s in [row["source"], *(row["also_seen_on"] or "").split(",")] if s}
            if source not in seen:
                extra = ",".join(filter(None, [row["also_seen_on"], source]))
                con.execute("UPDATE jobs SET also_seen_on = ? WHERE id = ?", (extra, row["id"]))
            return row["id"], "duplicate"
    cur = con.execute(
        "INSERT OR IGNORE INTO jobs (company, role, job_id, job_url, location, source, sponsors_visa,"
        " level, date_posted, notes, status) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (company, role, job_id, url, location, source, sponsors, level, date_posted, notes, status))
    return (cur.lastrowid, "added") if cur.rowcount else (None, "duplicate")


def table(rows, cols):
    if not rows:
        print("(none)"); return
    w = {c: max(len(c), *(len(str(r[c] or "")[:40]) for r in rows)) for c in cols}
    print("  ".join(c.ljust(w[c]) for c in cols))
    print("  ".join("-" * w[c] for c in cols))
    for r in rows:
        print("  ".join(str(r[c] or "")[:40].ljust(w[c]) for c in cols))


def parse_kv(pairs, allowed):
    out = {}
    for p in pairs:
        k, sep, v = p.partition("=")
        if not sep or k not in allowed:
            sys.exit(f"bad field '{p}'. allowed: {', '.join(allowed)}")
        out[k] = v or None
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)

    a = sp.add_parser("add")
    a.add_argument("--company", required=True); a.add_argument("--role", required=True)
    a.add_argument("--url"); a.add_argument("--job-id"); a.add_argument("--location")
    a.add_argument("--source", default="other"); a.add_argument("--sponsors", default="unknown")
    a.add_argument("--notes"); a.add_argument("--level", default="unknown", choices=LEVELS)
    a.add_argument("--posted"); a.add_argument("--status", default="shortlisted", choices=JOB_STATUSES)

    l = sp.add_parser("list"); l.add_argument("--status"); l.add_argument("--company")
    l.add_argument("--level", choices=LEVELS); l.add_argument("--source"); l.add_argument("--limit", type=int)
    sp.add_parser("stats")
    b = sp.add_parser("boards"); b.add_argument("action", choices=["list", "add"], nargs="?", default="list")
    b.add_argument("name", nargs="?"); b.add_argument("url", nargs="?")
    s = sp.add_parser("show"); s.add_argument("id", type=int)
    st = sp.add_parser("set"); st.add_argument("id", type=int); st.add_argument("pairs", nargs="+")
    ad = sp.add_parser("applied"); ad.add_argument("id", type=int); ad.add_argument("--resume", required=True)
    ad.add_argument("--followup-days", type=int, default=7)
    c = sp.add_parser("contact"); c.add_argument("id", type=int)
    c.add_argument("--name", required=True); c.add_argument("--title")
    c.add_argument("--type", required=True, choices=["recruiter", "hiring_manager", "alumni", "engineer"])
    c.add_argument("--url"); c.add_argument("--message")
    cs = sp.add_parser("contact-set"); cs.add_argument("id", type=int); cs.add_argument("pairs", nargs="+")
    sp.add_parser("due")
    h = sp.add_parser("hold"); h.add_argument("action", choices=["add", "remove", "list"]); h.add_argument("company", nargs="?")
    sp.add_parser("export")

    x = ap.parse_args()
    con = db()

    if x.cmd == "add":
        jid, result = add_job(con, x.company, x.role, x.url, x.job_id, x.location, x.source, x.sponsors,
                              x.level, x.posted, x.notes, x.status)
        con.commit()
        print({"added": jid, "duplicate": f"duplicate of {jid}", "held": f"skip: {x.company} is on hold"}[result])

    elif x.cmd == "list":
        q, args = "SELECT * FROM jobs WHERE 1=1", []
        for col in ["status", "level", "source"]:
            if getattr(x, col): q += f" AND {col} = ?"; args.append(getattr(x, col))
        if x.company: q += " AND company LIKE ?"; args.append(f"%{x.company}%")
        q += " ORDER BY COALESCE(date_posted, date_found) DESC, id"
        if x.limit: q += f" LIMIT {int(x.limit)}"
        rows = con.execute(q, args).fetchall()
        table(rows, ["id", "company", "role", "level", "source", "date_posted", "status", "applied_date", "resume_used"])

    elif x.cmd == "stats":
        print("By board:")
        table(con.execute("SELECT source, COUNT(*) total, SUM(status='applied') applied,"
                          " SUM(also_seen_on IS NOT NULL) cross_listed FROM jobs GROUP BY source").fetchall(),
              ["source", "total", "applied", "cross_listed"])
        print("\nBy level:")
        table(con.execute("SELECT level, COUNT(*) total FROM jobs GROUP BY level ORDER BY total DESC").fetchall(),
              ["level", "total"])
        print("\nBy status:")
        table(con.execute("SELECT status, COUNT(*) total FROM jobs GROUP BY status ORDER BY total DESC").fetchall(),
              ["status", "total"])

    elif x.cmd == "boards":
        if x.action == "add":
            if not x.name: sys.exit("name required")
            con.execute("INSERT INTO boards (name, url) VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET url = excluded.url",
                        (x.name, x.url)); con.commit()
        table(con.execute("SELECT b.name, b.url, b.last_synced, COUNT(j.id) jobs FROM boards b"
                          " LEFT JOIN jobs j ON j.source = b.name GROUP BY b.name").fetchall(),
              ["name", "url", "last_synced", "jobs"])

    elif x.cmd == "show":
        r = con.execute("SELECT * FROM jobs WHERE id = ?", (x.id,)).fetchone()
        if not r: sys.exit("no such job")
        for k in r.keys(): print(f"{k:14} {r[k] or ''}")
        print("\ncontacts:")
        table(con.execute("SELECT * FROM contacts WHERE job = ?", (x.id,)).fetchall(),
              ["id", "name", "title", "type", "status", "sent_date", "followup_date"])

    elif x.cmd == "set":
        kv = parse_kv(x.pairs, JOB_FIELDS)
        con.execute(f"UPDATE jobs SET {', '.join(k + ' = ?' for k in kv)} WHERE id = ?", [*kv.values(), x.id])
        con.commit(); print("ok")

    elif x.cmd == "applied":
        today = date.today()
        con.execute("UPDATE jobs SET status='applied', applied_date=?, resume_used=?, followup_date=? WHERE id=?",
                    (today.isoformat(), x.resume, (today + timedelta(days=x.followup_days)).isoformat(), x.id))
        con.commit(); print("ok")

    elif x.cmd == "contact":
        cur = con.execute("INSERT INTO contacts (job, name, title, type, linkedin_url, message) VALUES (?,?,?,?,?,?)",
                          (x.id, x.name, x.title, x.type, x.url, x.message))
        con.commit(); print(cur.lastrowid)

    elif x.cmd == "contact-set":
        kv = parse_kv(x.pairs, CONTACT_FIELDS)
        if kv.get("status") == "sent" and "sent_date" not in kv:
            kv["sent_date"] = date.today().isoformat()
            kv.setdefault("followup_date", (date.today() + timedelta(days=7)).isoformat())
        con.execute(f"UPDATE contacts SET {', '.join(k + ' = ?' for k in kv)} WHERE id = ?", [*kv.values(), x.id])
        con.commit(); print("ok")

    elif x.cmd == "due":
        today = date.today().isoformat()
        print("Jobs to follow up:")
        table(con.execute("SELECT * FROM jobs WHERE followup_date <= ? AND status IN ('applied','screen','interview')"
                          " ORDER BY followup_date", (today,)).fetchall(),
              ["id", "company", "role", "status", "applied_date", "followup_date"])
        print("\nContacts to follow up:")
        table(con.execute("SELECT c.*, j.company FROM contacts c JOIN jobs j ON j.id = c.job"
                          " WHERE c.followup_date <= ? AND c.status = 'sent' ORDER BY c.followup_date",
                          (today,)).fetchall(),
              ["id", "company", "name", "type", "sent_date", "followup_date"])

    elif x.cmd == "hold":
        if x.action == "list":
            for r in con.execute("SELECT company FROM on_hold ORDER BY company"): print(r[0])
        else:
            if not x.company: sys.exit("company required")
            sql = "INSERT OR IGNORE INTO on_hold VALUES (?)" if x.action == "add" else "DELETE FROM on_hold WHERE company = ?"
            con.execute(sql, (x.company,)); con.commit(); print("ok")

    elif x.cmd == "export":
        for name in ["jobs", "contacts"]:
            rows = con.execute(f"SELECT * FROM {name}").fetchall()
            path = DB.with_name(f"{name}.csv")
            with open(path, "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(rows[0].keys() if rows else [d[1] for d in con.execute(f"PRAGMA table_info({name})")])
                w.writerows([tuple(r) for r in rows])
            print(path)


if __name__ == "__main__":
    main()
