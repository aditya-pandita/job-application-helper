"""Example: apply to Apple roles (jobs.apple.com) in one persistent, signed-in Chromium window.

helper's adapters don't cover Apple's own careers site, so this script walks its steps directly:
Add Resume -> "use my existing profile" -> Profile Information (+ cover letter) -> Questions -> Review -> Submit.

Before using it:
1. Build each job's resume and cover letter with helper first (`helper resume <apple job link>`), so the run folder
   resumes/<run_id>/ holds <Name>_Resume.pdf and <Name>_CoverLetter.pdf.
2. Sign in to jobs.apple.com once in the persistent profile below (run the script; sign in in the window it opens;
   your Apple ID and any codes are yours to type). The sign-in is kept for later runs.
3. Check QA: the answers to Apple's yes/no questions. Set them from YOUR situation; the sponsorship answers below
   are placeholders and come from data/profile.yaml when it has them.

Usage (from the repo root):
  .venv/bin/python scripts/apple_apply.py <roleId>:<run_id> [<roleId>:<run_id> ...]
Unknown questions or errors skip that job and are logged; a submit that can't be confirmed stops the run.
Screenshots and report.json are written to runs/apple/.
"""
import glob, json, os, re, sys, time
from playwright.sync_api import sync_playwright

HB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # the repo root
OUT = os.path.join(HB, "runs", "apple")
os.makedirs(OUT, exist_ok=True)
PROF = os.path.expanduser("~/.helper/browser-profile-2")
JOBS: list[tuple[str, str]] = []  # (Apple roleId, helper run_id), or pass them as arguments


def _profile() -> dict:
    try:
        import yaml
        return yaml.safe_load(open(os.path.join(HB, "data", "profile.yaml"))) or {}
    except Exception:
        return {}


PROFILE = _profile()
_T2 = PROFILE.get("tier2") or {}


def _yes_no(item: str, default: str) -> str:
    v = str((_T2.get(item) or {}).get("value", default) if isinstance(_T2.get(item), dict) else _T2.get(item, default))
    return "Yes" if v.strip().lower() in ("yes", "true") else "No" if v.strip().lower() in ("no", "false") else default


SPONSOR = _yes_no("sponsorship", "No")             # set tier2.sponsorship in data/profile.yaml
AUTHORIZED = _yes_no("work_authorization", "Yes")  # set tier2.work_authorization in data/profile.yaml
# Apple's yes/no questions (a phrase in the question -> the answer). Check every line is true for you.
QA = [("18 years", "Yes"), ("ever been employed by apple", "No"), ("temporary agency worker", "No"),
      ("legally authorized to work", AUTHORIZED), ("require sponsorship", SPONSOR),
      ("require visa sponsorship", SPONSOR), ("sponsorship for employment", SPONSOR)]
STREET = (((PROFILE.get("tier1") or {}).get("address") or {}).get("street") or "")
TITLE_FIXES: dict[str, str] = {}  # employer name on the parsed profile -> job title to set, if Apple misreads one
GROUPS_JS = """() => { const nl = String.fromCharCode(10);
  const good = t => (t||'').split(nl).map(x=>x.trim()).filter(x=>x && !/^(yes|no|required|\\*)$/i.test(x));
  const names=[...new Set([...document.querySelectorAll('main input[type=radio]')].map(r=>r.name))];
  return names.map(n=>{ const rs=[...document.querySelectorAll('main input[name="'+n+'"]')]; let a=rs[0];
    while(a.parentElement && a.parentElement.querySelectorAll('input[type=radio]').length===rs.length) a=a.parentElement;
    let q = good(a.innerText)[0] || '';
    const fs = rs[0].closest('fieldset'); if(!q && fs){ const lg=fs.querySelector('legend'); if(lg) q=good(lg.innerText)[0]||''; }
    const lb = rs[0].closest('[aria-labelledby]'); if(!q && lb){ const el=document.getElementById(lb.getAttribute('aria-labelledby').split(' ')[0]); if(el) q=good(el.innerText)[0]||''; }
    let p=a; while(!q && p && p.previousElementSibling===null) p=p.parentElement;
    if(!q && p && p.previousElementSibling) q=good(p.previousElementSibling.innerText).slice(-1)[0]||'';
    return {name:n, q:q, opts:rs.map(x=>({id:x.id, checked:x.checked,
      label:(x.labels&&x.labels[0]?x.labels[0].innerText.trim():'')}))}; }); }"""


def log(*a):
    print(*a, flush=True)


def cont(page):
    page.locator("#apply-step-continue-button").click()
    page.wait_for_timeout(7000)


def step(page):
    m = re.search(r"stepName=(\w+)", page.url)
    return m.group(1) if m else page.url


def pick_radio(page, rid):
    page.locator(f"label[for='{rid}']").first.click(force=True)


def apply_one(page, jobid, run):
    pdfs = glob.glob(f"{HB}/resumes/{run}/*_Resume.pdf")
    cls = glob.glob(f"{HB}/resumes/{run}/*_CoverLetter.pdf")
    if not pdfs or not cls:
        return "skipped", f"no resume/cover letter PDF in resumes/{run}/ (build it with helper first)"
    pdf, cl = pdfs[0], cls[0]
    resume_name, letter_name = os.path.basename(pdf), os.path.basename(cl)
    page.goto(f"https://jobs.apple.com/app/en-us/apply/{jobid}?stepName=resume", wait_until="domcontentloaded")
    page.wait_for_timeout(5000)
    try:
        page.wait_for_selector("#apply-step-continue-button", timeout=45000)
    except Exception:
        pass
    page.wait_for_timeout(2000)
    if "stepName=" not in page.url:
        return "skipped", f"apply page didn't open (landed on {page.url}); maybe already applied"
    # 1. resume: this job's tailored resume, never the old internship one
    # always replace: every tailored resume has the same file name, so a saved one may be another job's
    if page.locator("#resume-remove").count():
        page.locator("#resume-remove").click(); page.wait_for_timeout(3000)
    page.locator("input[type=file]").first.set_input_files(pdf); page.wait_for_timeout(9000)
    if resume_name not in page.locator("main").inner_text():
        return "skipped", "resume upload didn't show"
    cont(page)
    # 2. use existing profile
    if page.locator("#manualOption").count():
        pick_radio(page, "manualOption"); page.wait_for_timeout(800); cont(page)
    # 3. profile fixes + cover letter
    if page.locator("#profile-field-line1").count():
        if STREET:
            page.locator("#profile-field-line1").fill(STREET)
        for i in range(8):
            e = page.locator(f"#parsedmodal-employer-{i}-suggestion-textbox")
            if not e.count():
                break
            fix = TITLE_FIXES.get(e.input_value().strip())
            if fix:
                page.locator(f"#parsedmodal-jobtitle-{i}").fill(fix)
        # remove any saved supporting file (an earlier job's cover letter), then attach this job's letter
        page.wait_for_timeout(5000)
        try:
            page.locator(f"main button[aria-label^='Remove {letter_name.rsplit('.', 1)[0]}']").first.wait_for(timeout=15000)
        except Exception:
            pass
        for _ in range(6):
            btns = [b for b in page.locator("main button:visible").all()
                    if b.get_attribute("id") != "resume-remove"
                    and re.search(r"(?i)remove|delete", (b.get_attribute("aria-label") or "") + " " + (b.inner_text() or ""))
                    and b.evaluate("e => !!e.closest('[id*=supportfile], [class*=supportfile], [class*=support-file]') || /coverletter|\\.pdf/i.test(e.getAttribute('aria-label')||'')")]
            if not btns:
                break
            log("   removing saved file:", btns[0].get_attribute("aria-label") or btns[0].inner_text())
            btns[0].click(); page.wait_for_timeout(2500)
        page.locator("#attachfile-resume-supportfile").set_input_files(cl); page.wait_for_timeout(6000)
        for i in range(4):
            sel = page.locator(f"#resume-supportfile-category-{i}")
            if not sel.count():
                break
            opts = sel.locator("option").all_inner_texts()
            pick = next((o for o in opts if "cover" in o.lower()), None)
            if pick:
                sel.select_option(label=pick)
        cont(page)
    if step(page) == "resumeParsedinfo":
        page.screenshot(path=f"{OUT}/stuck-profile-{jobid}.png", full_page=True)
        errs = [t for t in page.locator("[class*=error]:visible").all_inner_texts() if t.strip()]
        return "skipped", f"profile page wouldn't continue: {errs[:5]}"
    # 4. questions
    for _ in range(3):
        groups = page.evaluate(GROUPS_JS)
        if not groups:
            break
        unknown = []
        for g in groups:
            ans = next((v for k, v in QA if k in g["q"].lower()), None)
            opt = next((o for o in g["opts"] if o["label"] == ans), None) if ans else None
            log(f"   Q: {g['q'][:90]!r} -> {ans}")
            if not opt:
                unknown.append(g["q"]); continue
            if not opt["checked"]:
                pick_radio(page, opt["id"])
        others = page.evaluate("""() => [...document.querySelectorAll('main select, main textarea, main input[type=text], main input[type=checkbox]')]
            .filter(e=>e.offsetParent!==null && (e.required||e.getAttribute('aria-required')==='true') && !e.value).map(e=>e.id)""")
        if unknown or others:
            page.screenshot(path=f"{OUT}/stuck-questions-{jobid}.png", full_page=True)
            return "skipped", f"unknown questions {unknown} / empty required fields {others}"
        before = step(page)
        cont(page)
        if step(page) == before:
            page.screenshot(path=f"{OUT}/stuck-questions-{jobid}.png", full_page=True)
            return "skipped", "questions page wouldn't continue"
        if "review" in page.locator("main").inner_text()[:400].lower() and not page.evaluate(GROUPS_JS):
            break
    # 5. review and submit
    text = page.locator("main").inner_text()
    open(f"{OUT}/review-{jobid}.txt", "w").write(text)
    page.screenshot(path=f"{OUT}/review-{jobid}.png", full_page=True)
    if resume_name.rsplit(".", 1)[0] not in text:
        log("  note: resume file name not shown on review page")
    ticked = []
    for cb in page.locator("main input[type=checkbox]:visible").all():
        lab = cb.evaluate("e => (e.labels&&e.labels[0]?e.labels[0].innerText:'')")
        if not cb.is_checked() and re.search(r"(?i)certif|acknowledg|agree|attest|true and complete", lab):
            cb.evaluate("e => e.labels && e.labels[0] && e.labels[0].click()"); ticked.append(lab[:120])
    btn = page.locator("main button:visible").filter(has_text=re.compile(r"^\s*Submit", re.I))
    if not btn.count():
        return "skipped", f"no Submit button on review page (step {step(page)})"
    btn.last.click()
    page.wait_for_timeout(12000)
    after = page.locator("body").inner_text()
    page.screenshot(path=f"{OUT}/confirm-{jobid}.png", full_page=True)
    ok = bool(re.search(r"(?i)has been submitted", after))
    return ("submitted" if ok else "unverified"), f"consents ticked: {ticked}; after: {after[:300]!r}"


def main():
    global JOBS
    pairs = [a.split(":", 1) for a in sys.argv[1:] if ":" in a]
    if pairs:
        JOBS = [(j, r) for j, r in pairs]
    only = set() if pairs else set(sys.argv[1:])
    report = []
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(PROF, headless=False, viewport={"width": 1280, "height": 900})
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        for jobid, run in JOBS:
            if only and jobid not in only:
                continue
            log(f"== {jobid} {run}")
            try:
                status, detail = apply_one(page, jobid, run)
            except Exception as exc:
                status, detail = "error", str(exc).splitlines()[0][:300]
                try:
                    page.screenshot(path=f"{OUT}/error-{jobid}.png", full_page=True)
                except Exception:
                    pass
            log(f"   {status}: {detail}")
            report.append({"jobid": jobid, "run": run, "status": status, "detail": detail})
            json.dump(report, open(f"{OUT}/report.json", "w"), indent=2)
            if status == "unverified":
                log("   stopping: a submit couldn't be confirmed; check before going on")
                break
        ctx.close()


if __name__ == "__main__":
    main()
