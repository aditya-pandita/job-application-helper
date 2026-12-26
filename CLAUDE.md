# helper: rules for Claude Code sessions

This is a fork of Vatsal Patel's open-source helper tool. `CLAUDE.vatsal.md` keeps Vatsal's original notes: read it
for how each site adapter, the tailor loop and the handoff files work. **Where it states Vatsal's personal choices
(his name, auto-ticking consents, his sponsorship answer, his scheduled hunt), the rules below replace them.**

> **Owner: fill in the placeholders marked `<...>` below before the first session**, so Claude applies your rules.

## Source of truth
- The newest `data/master_list_v*.md` is the user's experience. Nothing outside it is claimable on a resume, cover
  letter or answer: no new tools, numbers, employers, dates or responsibilities. Re-run `helper convert` after
  editing it.
- `data/profile.yaml` holds the standard form answers (contact, address, work authorization, salary, EEO). Answers the
  user approved for other forms are in `data/answers.yaml`.
- Applications are recorded in `helper.db` (and the optional `tracker/jobs.db`). After a confirmed submit with the
  tracker in use, run `python3 tracker/tracker.py applied <id> --resume <pdf>` and `python3 tracker/dashboard.py`.

## The user's rules
- **Name:** `<Your Name>` (must match `header.name` in data/profile.yaml).
- **Work authorization:** `<e.g. "Authorized to work in the US: Yes">`.
- **Sponsorship:** `<e.g. "Always Yes (F-1 student: CPT now, OPT later, H-1B later)" or "Never needed: No">`.
  Skip postings whose requirements the user can't meet (for example U.S. citizenship, a security clearance, or "no
  sponsorship" when the user needs it).
- **Roles:** `<e.g. "SDE/SWE, backend, full-stack, platform, data engineering, and SWE internships. Skip AI/ML-specialist,
  security and research roles.">`
- **Salary:** `<e.g. "$X; if the posting's range tops out lower, its maximum; if its minimum is higher, its minimum.
  Internships with no posted range: $Y.">`
- **Start:** `<e.g. "full-time June 2027 (graduating May 2027)">`.
- **On hold:** `<companies to skip for now, e.g. waiting on a referral>`.

## How applications go out
- **Submit:** `submit_mode: review` in config.yaml. In a normal run helper never clicks the final Submit; the user does.
- **Consents:** terms, privacy, arbitration, attestations, e-signatures and "keep my profile for other roles" are left
  for the user in the window, unless the user approved them for that run (below). Marketing / SMS / talent-community
  opt-ins always stay No.
- **Batch auto-submit (the fast way):** build and fill runs review-free, then show the user ONE list (job, required
  consents, drafted free-text answers, anything odd). On their OK run `helper approve <run_id>... --consents` for exactly
  those runs, then `helper fill <run_id> --submit` (in the background is fine): helper submits each one itself.
  CAPTCHAs, eligibility flags, form errors and empty required fields still stop a run for the user. Never set
  `submit_mode: auto` in config.yaml unless the user asks.
- **Standing OK (optional):** if the user says "keep applying to whatever fits my rules", every job that passes the
  rules above may be approved and submitted without asking first. A CAPTCHA, sign-in or question only the user can
  answer gets an action-item email (`python3 tracker/ja_mail.py send "JA action: <company> - <what>" "<details>"`) and
  a `--keep-open` window; move on. Email a short summary after each batch. Action-item emails only ever go to the
  user's own GMAIL_ADDRESS.

## Volume and pacing
- See `docs/HIGH_VOLUME.md` for what works at scale: board-API scans, which job sites helper can and can't fill,
  and the Workday and Oracle pitfalls.
- **Workday:** one Workday run at a time (a single queue), with pauses. Workday rate-limits by IP address.
- **Parallel batches:** for many jobs, split them into a few parallel Claude sub-agents, each running ONE helper fill
  at a time, each with its own jobs. Don't let two batches touch the same run folder.
- Never use `git stash` while fills are running (it swaps the live code under them).

## Hard limits
- **Passwords:** the user writes `.env` themselves. Claude never reads, prints or edits `.env`, never types a password,
  and never creates accounts outside helper's own Workday / iCIMS / SuccessFactors flows that use the `.env` login.
  `HELPER_RESET_PASSWORD=1` lets helper reset a Workday account's password to the `.env` one through the site's own
  "Forgot your password?" email.
- **CAPTCHAs and emailed codes** in the window are the user's. helper reads verification codes from the user's Gmail
  only through `GMAIL_APP_PASSWORD`.
- **No em dashes** in anything written. **Never invent facts** in resumes, letters, essays or answers.
- **Never retry a submit.** An unclear result is logged as `submitted_unverified` for the user to check.
- **No LinkedIn Easy Apply or Handshake automation.**
- Don't commit or push unless the user asks; never commit `.env`, `data/profile.yaml`, `data/answers.yaml`,
  `data/grades.yaml`, `runs/`, `resumes/` or any `*.db`.

## Working conventions
- Python 3.12 venv at `.venv`: `.venv/bin/helper ...`, `.venv/bin/pytest`.
- LaTeX: `pdflatex` by default (`latex_engine` in config.yaml).
- Exit code 3 = waiting for Claude (helper names the input and output files); 4 = waiting for the user.
