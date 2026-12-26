# Applying at volume: what works

Notes from running helper on 100+ applications a day. Use them with the batch auto-submit flow in `CLAUDE.md`.

## Finding jobs

| Source | How | Notes |
|---|---|---|
| Greenhouse / Lever / Ashby boards | `scripts/scan_boards.py data/sources.yaml tracker/jobs.db out.json` | Public JSON APIs, no sign-in. `data/sources.yaml` lists 450+ US tech boards. The best source by far. |
| `helper find --hours 24` | built in | Reads every public source helper knows and checks eligibility. Slow (minutes), thorough. |
| Simplify lists | `python3 tracker/import_simplify.py --days 2` | New-grad and internship lists from GitHub, already filtered. |
| Other public GitHub lists | read the README tables (e.g. speedyapply, vanshb03) | Many rows are analytics, defense or non-US; filter hard. |
| Workday career sites | `scripts/scan_workday.py tenants.tsv` | Gentle: 10 s between requests, stops at the first 429. |
| Oracle Cloud career sites | `scripts/scan_oracle.py oracle_sites.txt` | Public REST API; many large non-tech employers. |
| Apple | `scripts/apple_apply.py` | Its own site; the script is an example to adapt. |

To find more boards, probe company slugs against each API (a 200 with jobs means the board exists) and add the hits
to `data/sources.yaml`. The yield drops fast after the first few hundred companies.

## Which job sites helper can fill

| Works end to end | Fills, but you finish | Doesn't work (apply by hand) |
|---|---|---|
| Greenhouse, Lever, Ashby | Oracle Cloud (emailed code; review-only) | Workable, BambooHR, Rippling: CAPTCHA or Cloudflare blocks the automated browser |
| Workday (with the `.env` login) | iCIMS, SuccessFactors (emailed passcodes) | Taleo, SmartRecruiters, UKG, ADP, Dayforce, Paycor: an account per company or a sign-in wall |
| Jobvite, Comeet, Breezy (generic adapter) | | Tesla (403), Avature, IBM: account walls or blocks |

A CAPTCHA after Submit is common on Lever, Ashby and Greenhouse for some companies: helper stops; the user finishes in
their own browser (the resume and letter are in `resumes/<run_id>/`).

## Workday pitfalls
- **"429 Too Many Requests"** has two causes. (1) Workday rejects the default python-requests User-Agent; helper's
  `fetch_job` now sends a browser User-Agent. (2) A real per-IP rate limit after many requests. After a real 429, stop
  all Workday traffic for an hour or more; each extra request extends the block.
- **403 with "S22 permission denied"** while other postings on Workday return 200 means that posting is closed.
- Workday's servers (wd1, wd5, ...) have maintenance windows that return an outage page; try again later.
- Some Workday sites need a password of 14+ characters: set `APPLICATION_PASSWORD_LONG` in `.env`.
- An older account that rejects the `.env` password: run with `HELPER_RESET_PASSWORD=1` to reset it by email.
- Required GPA boxes read `data/grades.yaml` in the form `gpa: {"School Name": "3.8"}`.

## Oracle pitfalls
- Oracle sends a one-time code by email at sign-in and sometimes after Submit. helper reads it from Gmail; if the
  email never arrives (it happens overnight), retry later rather than looping.
- Run Oracle fills without `--rescan`.
- Some Oracle sites (e.g. large banks) use search-as-you-type address and school boxes; check those runs' fill logs.

## Answer pitfalls worth checking in any batch
- Sponsorship questions come in many wordings ("file a petition", "help you obtain a visa", "unlimited time without
  sponsorship"). Spot-check drafted answers against your real situation.
- Hourly-pay boxes want an hourly number, not an annual one.
- "How many years of experience" must come from the master list's dates.
- "Are you local to <city>?" is a fact about where you live, not willingness to relocate.

## Pacing
- One helper fill at a time per batch; several batches in parallel is fine if each has its own jobs.
- One Workday queue overall.
- Keep the Mac awake during long runs (`caffeinate -i`); sleep stalls fills.
