#!/usr/bin/env python3
"""Import jobs from the SimplifyJobs GitHub boards into the tracker.

  import_simplify.py [--days 30] [--dry-run]

Boards (stored in jobs.source):
  simplify-intern-2027  https://github.com/SimplifyJobs/Summer2027-Internships
  simplify-newgrad      https://github.com/SimplifyJobs/New-Grad-Positions

Keeps: active US software / AI / ML / data roles posted in the last --days days, from intern up to
SDE 3 / Senior. Skips: Staff+ and management titles, PhD-only roles, "no sponsorship" or
"citizenship required" flags, defense/ITAR employers, companies on hold, and internship terms
that have already passed. New rows get status 'new' (found, not reviewed yet).
"""
import argparse, json, re, sys, time, urllib.request
from datetime import date, datetime, timezone

sys.path.insert(0, __import__("os").path.dirname(__file__))
from tracker import db, add_job  # noqa: E402

BOARDS = {
    "simplify-intern-2027": ("https://github.com/SimplifyJobs/Summer2027-Internships", "Summer2027-Internships", "intern"),
    "simplify-newgrad": ("https://github.com/SimplifyJobs/New-Grad-Positions", "New-Grad-Positions", None),
}
RAW = "https://raw.githubusercontent.com/SimplifyJobs/{repo}/dev/.github/scripts/listings.json"

CATEGORIES = {"Software", "Software Engineering", "AI/ML/Data", "Data Science, AI & Machine Learning"}
TOO_SENIOR = re.compile(r"\b(staff|principal|distinguished|fellow|director|manager|head of|vp|vice president|"
                        r"architect|lead)\b|\b(iv|v|4|5)\s*$|\bsde\s*(iv|4)\b|engineer\s+(iv|4)\b", re.I)
NOT_SWE = re.compile(r"\b(sales|support|recruit|marketing|account|technician|mechanical|electrical|hardware|"
                     r"clearance|ts/sci|secret|polygraph|phd)\b", re.I)
ITAR = re.compile(r"spacex|lockheed|raytheon|\brtx\b|blue origin|northrop|boeing|general dynamics|l3harris|"
                  r"\bbae\b|caci|leidos|anduril|saic|booz allen|mitre|lawrence livermore|sandia|los alamos|red alpha|peraton|parsons|clearance|aerospace corporation|mitre|jhu apl|applied physics lab|mit lincoln|amentum|mantech|noblis|phoenix defense|red arch|shield ai|sierra nevada|v2x|wyetech|everwatch|intelliforce|qinetiq|space dynamics|synectic|applied research associates|markon|tcom|sierra space|integration innovation|techstra|cwill", re.I)
NON_US = re.compile(r"\b(canada|toronto|vancouver|montreal|ottawa|waterloo|calgary|ON|BC|QC|uk|united kingdom|"
                    r"london|england|india|bengaluru|bangalore|hyderabad|pune|mumbai|delhi|chennai|germany|berlin|"
                    r"munich|ireland|dublin|singapore|japan|tokyo|china|beijing|shanghai|shenzhen|hong kong|mexico|"
                    r"poland|warsaw|netherlands|amsterdam|france|paris|israel|tel aviv|australia|sydney|brazil|"
                    r"spain|madrid|switzerland|zurich|taiwan|taipei|korea|seoul|sweden|stockholm|denmark|"
                    r"portugal|lisbon|romania|czech|prague|philippines|vietnam|argentina|colombia|costa rica)\b", re.I)
SWE_TITLE = re.compile(r"(software|\bsde\b|\bswe\b|developer|programmer|full[- ]?stack|back[- ]?end|front[- ]?end|"
                       r"machine learning|\bml\b|\bai\b|deep learning|data (engineer|scien)|platform engineer|"
                       r"cloud engineer|infrastructure engineer|devops|site reliability|\bsre\b|distributed systems|"
                       r"member of technical staff|applications? engineer|computer vision|\bllm\b|robot learning)", re.I)
NOT_SWE_ROLE = re.compile(r"\b(analyst|consultant|delivery|operations|performance|annuities|actuar|clinical|"
                          r"leadership development|scientist(?! *[,-]? *(ml|ai|machine)))\b", re.I)
PAST_TERMS = re.compile(r"(2025|summer 2026|fall 2026|winter 2026)", re.I)


def level_from_title(title, default="unknown"):
    t = title.lower()
    if re.search(r"\bintern(ship)?\b|\bco-?op\b", t): return "intern"
    if re.search(r"\b(senior|sr\.?)\b|\b(iii|3)\b|sde\s*3|\bengineer\s+iii\b", t): return "senior"
    if re.search(r"\b(ii|2)\b|mid[- ]level|sde\s*2", t): return "mid"
    if re.search(r"new grad|new college grad|early career|entry|junior|jr\.?\b|\b(i|1)\b|associate|university grad", t):
        return "new_grad"
    return default


def is_us(locations):
    if not locations: return True
    return any(not NON_US.search(loc) for loc in locations)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--days", type=int, default=30); ap.add_argument("--dry-run", action="store_true")
    x = ap.parse_args()
    con = db()
    held = {r[0].lower() for r in con.execute("SELECT company FROM on_hold")}
    cutoff = time.time() - x.days * 86400

    for board, (url, repo, fixed_level) in BOARDS.items():
        with urllib.request.urlopen(RAW.format(repo=repo), timeout=60) as r:
            listings = json.load(r)
        counts = {"added": 0, "duplicate": 0, "held": 0, "filtered": 0}
        for j in listings:
            title, company = j.get("title", "").strip(), j.get("company_name", "").strip()
            keep = (j.get("active") and j.get("is_visible", True)
                    and j.get("category") in CATEGORIES
                    and (j.get("date_posted") or 0) >= cutoff
                    and is_us(j.get("locations"))
                    and j.get("sponsorship") not in ("Does Not Offer Sponsorship", "U.S. Citizenship is Required")
                    and not ITAR.search(company)
                    and SWE_TITLE.search(title) and not TOO_SENIOR.search(title) and not NOT_SWE.search(title)
                    and (not NOT_SWE_ROLE.search(title) or re.search(r"software|developer|engineer", title, re.I))
                    and j.get("degrees") != ["PhD"]
                    and not (fixed_level == "intern" and any(PAST_TERMS.search(t) for t in j.get("terms") or [])))
            if not keep:
                counts["filtered"] += 1; continue
            if company.lower() in held:
                counts["held"] += 1; continue
            level = fixed_level or level_from_title(title, default="new_grad")
            posted = datetime.fromtimestamp(j["date_posted"], timezone.utc).date().isoformat()
            terms = ", ".join(t for t in j.get("terms") or [] if t != "N/A")
            if x.dry_run:
                counts["added"] += 1; continue
            _, result = add_job(con, company, title, j.get("url"), None, "; ".join(j.get("locations") or [])[:200],
                                board, "yes" if j.get("sponsorship") == "Offers Sponsorship" else "unknown",
                                level, posted, terms or None, status="new")
            counts[result] += 1
        if not x.dry_run:
            con.execute("INSERT INTO boards (name, url, last_synced) VALUES (?,?,?) ON CONFLICT(name) DO UPDATE"
                        " SET url = excluded.url, last_synced = excluded.last_synced", (board, url, date.today().isoformat()))
            con.commit()
        print(f"{board}: {counts}")


if __name__ == "__main__":
    main()
