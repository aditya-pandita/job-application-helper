# Setup guide: how this works and how to make it yours

This guide takes you from nothing to your first application. Read part 1 once, then follow parts 2 to 6 in order.
Plan on about 1 to 2 hours, most of it spent writing your experience list (part 4).

- [Part 1: How it works](#part-1-how-it-works)
- [Part 2: Install](#part-2-install-about-20-minutes)
- [Part 3: Your settings file (.env)](#part-3-your-settings-file-env)
- [Part 4: Make it yours (the important part)](#part-4-make-it-yours-the-important-part)
- [Part 5: Check that it works](#part-5-check-that-it-works)
- [Part 6: Applying to jobs, day to day](#part-6-applying-to-jobs-day-to-day) (including [auto-submit](#auto-submit-let-helper-click-submit-for-you))
- [Part 7: The job tracker](#part-7-the-job-tracker-optional)
- [Part 8: When something goes wrong](#part-8-when-something-goes-wrong)
- [Part 9: Ground rules](#part-9-ground-rules)

This repo is a fork of [Vatsal Patel's helper](https://github.com/vatsalp2008/helper_bot), plus a small job tracker in
`tracker/`. `README.md` is Vatsal's own reference: the full command list and every site helper supports.

---

## Part 1: How it works

helper has two halves.

1. **helper, the Python program.** It does all the mechanical work: reads the job posting, checks whether you're
   eligible, renders the resume and cover letter as PDFs with LaTeX, opens a Chromium browser window, fills the
   application form, and records the application.
2. **Claude Code, the writer.** helper never calls an AI API itself. Every step that needs judgment is done by
   Claude Code running in this folder: choosing which of your projects fit the job, writing the resume bullets,
   writing the cover letter, and drafting answers to free-text questions.

They hand work to each other through files. For each application helper makes a folder `runs/<run_id>/`, writes an
input file there (for example `tailor_input.json`) and stops. Claude reads it and writes the matching output file
(`tailor_output.json`). helper then **checks Claude's work against your experience list** before using it. A bullet
that mentions a tool, number or employer that isn't in your list is rejected and goes back to Claude. That's what
keeps every resume honest.

### What happens when you apply

```
job link
  -> 1. read the posting and the form's questions      (helper)
  -> 2. eligibility check                              (helper: work authorization, degree, dates, duplicates)
  -> 3. pick projects, write bullets                    (Claude)  -> validated against your list (helper)
  -> 4. render the one-page resume PDF                  (helper, LaTeX)  -> checked: one page, no overflow
  -> 5. write the cover letter                          (Claude)  -> validated, rendered to PDF (helper)
  -> 6. answer the form's questions                     (helper from your profile; Claude drafts the rest)
  -> 7. fill the form in a Chromium window              (helper)
  -> 8. you review and click Submit                     (you)
  -> 9. confirmation screenshot + record the application (helper)
```

### Where things live

| Path | What it is | Yours to edit? |
|---|---|---|
| `data/master_list_v23.md` | Your experience list: jobs, projects, skills, numbers. The only source of facts. | **Yes, replace it** |
| `data/master.yaml` | Built from the master list by `helper convert`. | Never by hand |
| `data/profile.yaml` | Name, contact info, address, work authorization, salary, EEO answers. | **Yes** (git-ignored) |
| `data/answers.yaml` | Answers you approved, reused when another form asks the same question. | Yes (git-ignored) |
| `data/grades.yaml` | GPA by school, for forms only. Never printed on a resume. | Yes (git-ignored) |
| `data/project_sets.yaml` | Which projects to start from for each role type. | **Yes** |
| `data/resume_meta.yaml` | Display names and locations the master list doesn't hold. | **Yes** |
| `data/courses.yaml` | Courses you've actually taken, for Relevant Coursework. | **Yes** |
| `data/sources.yaml` | Public job boards that `helper find` scans. | Optional |
| `templates/resume.tex.j2` | The resume layout. The Education section is written here. | **Yes, your schools** |
| `templates/cover_letter.tex.j2` | The cover letter layout. | Check it |
| `config.yaml` | Settings: graduation dates, submit mode, projects per resume. | **Yes** |
| `CLAUDE.md` | The rules Claude follows in this folder. | **Yes, your rules** |
| `.env` | Logins and app passwords. | **Yes** (git-ignored) |
| `runs/`, `resumes/`, `helper.db` | Created per application. | No (git-ignored) |
| `tracker/` | Optional local job list and dashboard. | No |

---

## Part 2: Install (about 20 minutes)

You need a Mac (Linux works too), [Homebrew](https://brew.sh), and
[Claude Code](https://claude.com/claude-code) with a Claude subscription.

```bash
# Tools: Python manager, PDF tools, LaTeX
brew install uv poppler
brew install --cask basictex
eval "$(/usr/libexec/path_helper)"          # or open a new terminal so pdflatex is found
sudo tlmgr update --self
sudo tlmgr install enumitem fancyhdr fontawesome5 preprint marvosym parskip titlesec

# The code
git clone https://github.com/aditya-pandita/job-application-helper.git
cd job-application-helper
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/playwright install chromium        # the browser helper fills forms in

# Create folders, the database and your private files
.venv/bin/helper setup
```

`helper setup` prints one line per check. On a fresh clone it reports problems until you finish parts 3 and 4.
That's expected.

Tip: add `alias helper="$PWD/.venv/bin/helper"` to your `~/.zshrc`, so you can type `helper` instead of
`.venv/bin/helper`.

---

## Part 3: Your settings file (.env)

```bash
cp .env.example .env
open -e .env        # or open it in your editor
```

`.env` holds your logins. It's in `.gitignore`, so it never goes to GitHub. **Never commit it, and never paste it
into a chat.** helper only types these values on the matching sites' own pages, and never prints or logs them.

| Setting | What it's for | How to get it |
|---|---|---|
| `WORKDAY_EMAIL`, `WORKDAY_PASSWORD` | Signing in to, or creating, your account on each company's Workday site (also used for SuccessFactors). | Pick one email and one strong password for all job applications. Workday creates a separate account per company, all with this same login. |
| `ICIMS_EMAIL`, `ICIMS_PASSWORD`, `ICIMS_USERNAME` | The same, for iCIMS sites. | Usually the same email and password. The username is only for iCIMS sites that ask for one. |
| `APPLICATION_PASSWORD_LONG` | Sites that demand 14+ characters, with a capital letter, a number and a symbol. | Make one that meets those rules. |
| `GMAIL_ADDRESS` | The Gmail inbox your job sites send emails to. helper reads verification codes from it (Workday, Oracle, SuccessFactors, Greenhouse), and the tracker sends you reminders. | Your Gmail address. |
| `GMAIL_APP_PASSWORD` | Lets helper log in to that Gmail to read codes. **Not your normal password.** | Google Account, then Security, then turn on 2-Step Verification, then search "App passwords", create one named `helper`, and copy the 16 characters. You can revoke it at any time. |
| `NOTION_TOKEN`, `NOTION_DATABASE_ID` | Optional: mirror your applications into a Notion database. | Follow the comments in `.env.example`. Skip both if you don't use Notion. |

---

## Part 4: Make it yours (the important part)

Out of the box this repo is set up for **Vatsal**: his experience list, his project names, his schools, his rules.
Until you replace them, every resume it builds would be his. Do these steps in order.

### 4.1 Your profile: `data/profile.yaml`

Open it next to `data/profile.example.yaml`, which explains every field, and fill in:

- **header:** your name, city, phone, email and links, exactly as your resume should show them.
- **tier1:** name, address, phone, school, degree and links, as forms ask for them.
- **education:** each school with degree, major, location and dates.
- **tier2:** work authorization, sponsorship, salary, start date and EEO answers. Each item has `auto_answer`: `true`
  means helper fills it automatically, `false` means it asks you every time. A value of `ask` means "ask every time".

Be accurate about **work authorization and sponsorship**. Those answers go on every application.

`helper setup --interactive` (run in your own terminal) prompts you for every empty value.

### 4.2 Your experience list: `data/master_list_v23.md`

This is the heart of it. Everything helper puts on a resume, cover letter or answer has to trace back to this file.

1. Read Vatsal's file to see the format: an overview table of projects, then a `### PROJECT N: Name - Subtitle`
   section per project (technologies, bullets, metrics, links), then a Professional Experience section with each
   job (title, company, location, dates, bullets).
2. Write yours in the same format, with every job, internship, project and skill you'd want on a resume. More is
   better: helper picks what fits each job. Use real numbers only. If a bullet has no metric, leave it without one.
3. Save it as `data/master_list_v1.md` (or any `master_list_v*.md` name), and **delete Vatsal's
   `master_list_v23.md`**. helper uses the newest-numbered file.

### 4.3 Tell the code your project and job names

`helper convert` turns the master list into `data/master.yaml`. It recognizes projects and jobs through two tables
in `src/helper/convert.py`, which currently hold Vatsal's names:

- `PROJECT_IDS`: one line per project, `("short_id", r"^Project Name\b")`.
- `EXPERIENCE_IDS`: one line per job, `("short_id", r"^Job Title\b.*Company")`.
- `KNOWN_RULES`: Vatsal's per-project special cases. Empty it: `KNOWN_RULES: dict[str, list[KnownRule]] = {}`.

Replace them with your own projects and jobs, then update the files that use those IDs:

- `data/project_sets.yaml`: which projects to start with for each role type (backend, full-stack, data, ...).
- `data/resume_meta.yaml`: each job's location as it should print, and each project's display name.
- `data/courses.yaml`: only courses you've actually taken.

Then run:

```bash
.venv/bin/helper convert          # rebuilds data/master.yaml; read any warnings it prints
.venv/bin/helper convert --show <project_id>   # see what it understood for one project
```

### 4.4 Resume and cover letter templates

- `templates/resume.tex.j2`: the **Education** section is written straight into the template (Vatsal's schools).
  Replace those `\resumeSubheading{...}` lines with your schools, degrees, locations and dates.
- `templates/cover_letter.tex.j2`: check the header and sign-off use your profile, and remove anything of Vatsal's.
- The resume file is named after `header.name` in your profile, so it becomes `YourName_Resume.pdf` automatically.

### 4.5 Settings: `config.yaml`

- `default_grad_date`, `alt_grad_date`, `immediate_start_target`, `free_from`: your graduation and availability.
- `projects_per_resume`, `bullets_per_item`: how much goes on each resume.
- `submit_mode: review`: helper fills the form and **you** click Submit. This fork ships with review on, and keeping
  it that way while you start out is strongly recommended. Part 6 explains how to turn on auto-submit later.
- `latex_engine`: leave `pdflatex` unless your template uses custom fonts (then `xelatex`).

### 4.6 Claude's rules: `CLAUDE.md`

Claude Code reads `CLAUDE.md` in this folder before doing anything. It's written as Vatsal's rules (his name, his
sponsorship answer, his preferences). Rewrite the parts that are about him: your name, your work authorization and
sponsorship rule, which roles you want and don't want, your salary rule, and anything you never want claimed. Keep
the general safety rules (no invented facts, no CAPTCHAs, never retry a submit).

### Shortcut: let Claude Code do part 4 with you

Open Claude Code in the repo folder (`cd job-application-helper && claude`) and paste:

> This repo is set up for Vatsal Patel. Make it mine. Here is my resume and experience: [paste or attach it].
> 1. Write my experience list as data/master_list_v1.md in the same format as data/master_list_v23.md, using only
>    facts I gave you, then delete master_list_v23.md.
> 2. Replace PROJECT_IDS, EXPERIENCE_IDS and KNOWN_RULES in src/helper/convert.py with my projects and jobs.
> 3. Update data/project_sets.yaml, data/resume_meta.yaml and data/courses.yaml to match.
> 4. Put my schools in the Education section of templates/resume.tex.j2 and check the cover letter template.
> 5. Set my graduation dates in config.yaml and keep submit_mode: review.
> 6. Rewrite the personal parts of CLAUDE.md for me: [your work authorization, sponsorship, target roles, salary].
> 7. Run helper convert and helper setup, and fix what they report.
> Ask me before inventing anything. Don't commit .env or my personal files.

Then read what it wrote, especially the experience list, and correct anything that isn't exactly true.

---

## Part 5: Check that it works

```bash
.venv/bin/helper setup               # should end with "0 problem(s)"
.venv/bin/helper template-check      # renders a sample resume to catch LaTeX problems
.venv/bin/helper resume --jd-file some_job.txt --company "Acme" --role "Software Engineer"
```

The last command builds a resume and cover letter only, with no browser, from a job description you saved as text.
Open the PDFs in `resumes/<run_id>/` and read them. This is the best test that part 4 is right.

`.venv/bin/pytest` runs the test suite. Some tests check Vatsal's own data, so after part 4 those may fail. That's
fine as long as `helper setup` is clean and the resumes look right.

If LaTeX says "File `something.sty' not found", run `sudo tlmgr install something` (`fullpage.sty` comes in
`preprint`).

---

## Part 6: Applying to jobs, day to day

Open Claude Code in the repo folder and give it a link:

```
apply to https://job-boards.greenhouse.io/acme/jobs/123
```

Claude runs helper, writes the tailored resume, cover letter and answers, and helper opens a Chromium window and
fills the form. Then:

- **Check the form** in the window, especially the drafted answers.
- **Click Submit yourself.** helper saves a screenshot once the site confirms, and records the application.
- **CAPTCHAs, verification codes and sign-ins are yours.** helper stops and waits for you.

Useful requests to Claude: "find new software engineering jobs from the last day" (`helper find --hours 24`),
"build just the resume for this link" (`helper resume <link>`), "I applied to 12 by hand, mark it applied"
(`helper mark 12 applied`).

### What helper can fill

| Site | What happens |
|---|---|
| Greenhouse, Lever, Ashby | Fills the form, stops before Submit. |
| Workday | Signs in or creates the account with your `.env` login, fills every page, stops on Review. |
| iCIMS, SuccessFactors | Same idea, with your `.env` login. Emailed codes are read from Gmail. |
| Oracle Cloud (many large companies) | Fills the form, enters the emailed code, stops before Submit. |
| Jobvite, Comeet, Breezy, and other simple forms | Usually fills by reading the form's labels. |
| Taleo, SmartRecruiters, UKG, ADP | Need a separate account per company, so you apply by hand. `helper resume <link>` still builds the documents. |
| Workable, BambooHR, Rippling | Usually show a CAPTCHA or block automated browsers, so finish those by hand. |
| LinkedIn Easy Apply, Handshake | Not automated. Find the job on the company's own site. |

### Auto-submit: let helper click Submit for you

By default helper fills the form and **you** click Submit. Once you trust it, helper can click Submit itself. It
does so exactly once per application, and only when it's safe.

**helper only auto-submits when all of these hold** (otherwise it falls back to review and says why):

- The site has enough **clean runs**: applications you submitted in review mode where helper filled every field
  and nothing needed fixing by hand. The default is 5 per site type (Greenhouse, Lever, Ashby, Workday, company
  sites).
- Every required answer came from your profile, a fixed rule, or an answer you approved (`data/answers.yaml`).
- No drafted answer is still waiting for your review.
- No eligibility warning and no possible duplicate.
- No CAPTCHA or verification step appeared.
- The form shows no errors before Submit.

**Sites that can auto-submit:** Greenhouse, Lever, Ashby, Workday and company career sites (Jobvite and similar
simple forms). **Always review-only:** iCIMS, Oracle and SuccessFactors. Those stop at Submit for you.

**How to turn it on:**

1. Apply to a handful of jobs in review mode first. `helper stats` shows each site's clean-run count.
2. To auto-submit **one** application: `helper apply <link> --mode auto`, or tell Claude "apply to <link> with auto
   submit".
3. To auto-submit **everything that qualifies**, edit `config.yaml`:

   ```yaml
   submit_mode: auto                 # helper clicks Submit when every condition above holds
   drafts_need_review: false         # Claude's drafted free-text answers count as approved (see the warning below)
   auto_submit_min_clean_runs: 5     # clean review runs a site needs first; lower it once you trust a site
   auto_submit_min_clean_runs_by_site: {greenhouse: 3, workday: 5}   # optional per-site numbers
   ```

4. Then hand Claude a list: "apply to these 10 links" or "find new SWE jobs from the last day and apply". helper
   submits the ones that pass every check and leaves the rest open for you, telling you why each one stopped.

**Before you turn it on, know this:**

- With `drafts_need_review: false`, answers Claude **writes** for free-text questions ("Why do you want to work
  here?") go in without you seeing them first. They still come only from your experience list, but if you'd rather
  read them, keep `drafts_need_review: true`. helper will then auto-submit only forms whose answers all came from your
  profile or approved answers.
- Auto-submit doesn't change your answers, so get `data/profile.yaml` right first, especially work authorization,
  sponsorship and salary. A wrong answer there goes out on every application.
- Read a few of your auto-submitted applications (screenshots in `runs/<run_id>/`) during the first days.
- To switch it off, set `submit_mode: review` again.

### Applying fast: batches and `helper approve`

This is the setup used to send 100+ applications in a day. The full playbook is in
[docs/HIGH_VOLUME.md](docs/HIGH_VOLUME.md).

1. **Find jobs in bulk.** Ask Claude to "find new entry-level SWE jobs from the last 2 days and apply". It uses
   `helper find`, the Simplify import (`tracker/import_simplify.py`) and the board scanners in `scripts/`:
   `scan_boards.py` (Greenhouse/Lever/Ashby boards in `data/sources.yaml`), `scan_oracle.py` (Oracle career sites)
   and `scan_workday.py` (Workday company sites, slow and gentle).
2. **Batch approval.** Claude prepares a batch (tailored resume, letter and answers for each job) and shows you one
   list. When you OK it, `helper approve <run_id> <run_id> ... --consents` marks exactly those runs as approved, and
   `helper fill <run_id> --submit` lets helper submit each one itself. Anything odd (a CAPTCHA, an essay only you
   can write, an empty required field) still stops for you.
3. **Standing OK.** If you tell Claude "keep applying to whatever fits my rules", it can approve and submit batches
   without asking each time, and email you (`tracker/ja_mail.py`) only what needs you. Your rules live in
   `CLAUDE.md`: fill in your roles, sponsorship and salary there first.
4. **Workday one at a time.** Workday limits requests from one internet connection, so keep Workday applications
   in a single slow queue. Run the other sites in parallel.

### Exit codes (what helper is telling Claude)

| Code | Meaning |
|---|---|
| 0 | Done. |
| 1 | Error. The message says what to fix. |
| 3 | Waiting for Claude to write a file, then `helper continue <run_id>`. |
| 4 | Waiting for **you**: an eligibility problem, a CAPTCHA, a question only you can answer, or answers to review. |

---

## Part 7: The job tracker (optional)

`tracker/` is a separate, simple list of jobs you've found and applied to, with a dashboard page. Your data stays in
`tracker/jobs.db` (git-ignored).

```bash
python3 tracker/import_simplify.py --days 2      # import new postings from the public Simplify lists
python3 tracker/tracker.py list --status new      # what's waiting
python3 tracker/tracker.py add --company "Acme" --role "Software Engineer" --url <link>
python3 tracker/tracker.py applied <id> --resume resumes/<run_id>/YourName_Resume.pdf
python3 tracker/tracker.py set <id> status=interview
python3 tracker/tracker.py hold add "Some Company"   # skip a company when importing
python3 tracker/tracker.py stats
python3 tracker/dashboard.py && open tracker/dashboard.html
```

`tracker/ja_mail.py` emails **you** (only your own `GMAIL_ADDRESS`) a reminder labelled `JA_ActionItem`, for things
only you can do (a CAPTCHA, an assessment):

```bash
python3 tracker/ja_mail.py send "JA action: Acme - solve CAPTCHA" "details..."
python3 tracker/ja_mail.py trash "JA action: Acme - solve CAPTCHA"
```

`import_simplify.py` filters for US software, data and ML roles and skips Staff+ titles, "no sponsorship" postings
and defense employers. Edit the patterns at the top of the file to change what it keeps.

---

## Part 8: When something goes wrong

- **"helper's browser profile is in use":** another `helper fill` window is still open. Close it, or let it finish.
  Run one fill at a time.
- **"Playwright's Chromium isn't installed":** `.venv/bin/playwright install chromium`.
- **"couldn't read a job description":** the site blocked helper or the job is closed. Save the description as text
  and use `--jd-file`.
- **A resume keeps getting rejected:** `runs/<run_id>/validation.json` lists every problem. Usually the bullet
  claims something that isn't in your experience list. Add it to the list (if it's true) and run `helper convert`.
- **After editing the experience list:** always run `helper convert`.
- **Workday returns errors (429) after many applications:** Workday limits how many requests one internet
  connection can make. Slow down, apply to Workday jobs one at a time, and if it keeps happening, wait a few hours.
- **Verification code never arrives:** check `GMAIL_ADDRESS` / `GMAIL_APP_PASSWORD`, and that the job site emails
  that inbox. Some codes just arrive late, so retry later.
- **"helper hit an unexpected error":** details are in `~/.helper/last_error.txt`. Show them to Claude.
  `HELPER_DEBUG=1 helper ...` prints them in the terminal.

---

## Part 9: Ground rules

- **Only claim what's true.** helper enforces it: every resume line, letter sentence and answer must come from your
  experience list. Don't add things to the list that you haven't done.
- **You submit, unless you turn on auto-submit.** Review mode is the default. With auto-submit on (part 6), helper
  submits only forms that pass every check, and you should still spot-check what went out.
- **CAPTCHAs, emailed codes, consent boxes and sign-ins are yours.** helper never solves CAPTCHAs or gets around a
  site's bot checks.
- **Keep `.env`, `data/profile.yaml`, `data/answers.yaml`, `data/grades.yaml` and `tracker/jobs.db` private.** They're
  git-ignored. Check `git status` before any `git push`.
