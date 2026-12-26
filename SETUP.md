# Getting started

This is a fork of [Vatsal Patel's helper](https://github.com/vatsalp2008/helper_bot), plus a small job tracker in
`tracker/`. helper tailors a resume and cover letter to each posting from your own experience list, then fills the
application form in a browser window. You check the form and submit.

## 1. Install

Follow "Set up from scratch" in `README.md` (steps 1 to 6). In step 2, clone this repo instead of Vatsal's:

```
git clone https://github.com/aditya-pandita/job-application-helper.git
cd job-application-helper
```

## 2. Your settings

```
cp .env.example .env
```

Fill in `.env`. Every line has a comment saying what it's for. `.env` is git-ignored, so keep it that way and never
commit it.

- **WORKDAY_* / ICIMS_*:** the email and password helper uses to sign in to, or create, company accounts on those sites.
- **APPLICATION_PASSWORD_LONG:** for sites that need a password of 14+ characters.
- **GMAIL_ADDRESS / GMAIL_APP_PASSWORD:** a Gmail App Password (not your normal password), so helper can read emailed
  verification codes and `tracker/ja_mail.py` can email you reminders.
- **NOTION_*:** optional, only if you want the Notion tracker.

## 3. Your experience and answers

Your own details live in a few git-ignored files. Copy the examples and replace everything with your own:

```
cp data/profile.example.yaml data/profile.yaml   # name, contact, address, work authorization, EEO answers
cp data/answers.example.yaml data/answers.yaml   # your standard answers to common form questions
```

Then fill in your experience as `README.md` step 4 ("Fill in your profile") describes. It's the only source
helper may use for bullets, letters and answers. Don't put anything in it
that isn't true: helper won't add facts that aren't there.

## 4. Apply

```
helper apply <job link>      # tailor, build the PDFs, open the form and fill it; you submit
helper find --hours 24       # list new postings from the public job boards in data/sources.yaml
```

## 5. Tracker (optional)

`tracker/` keeps a local SQLite list of jobs and builds an HTML dashboard:

```
python3 tracker/tracker.py add ...        # see the script's help for commands
python3 tracker/import_simplify.py --days 1   # import new postings from the public Simplify lists
python3 tracker/dashboard.py              # writes tracker/dashboard.html
```

`tracker/jobs.db` and `dashboard.html` are git-ignored, because they hold your own applications.

## Ground rules

- helper stops before Submit by default. CAPTCHAs, emailed codes and consent boxes are yours.
- Only claim what's true. Every resume line, letter and answer has to come from your own experience list.
