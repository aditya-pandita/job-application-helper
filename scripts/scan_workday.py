"""Scan companies' Workday career sites for recent entry-level SWE postings, gently.

Usage (from the repo root):
  .venv/bin/python -I scripts/scan_workday.py tenants.tsv [more.tsv ...] > found.jsonl

tenants.tsv has one site per line, tab-separated: host<TAB>tenant<TAB>site, for example
  nvidia.wd5.myworkdayjobs.com	nvidia	NVIDIAExternalCareerSite
(take them from any Workday job link: https://<host>/<site>/job/...; the tenant is usually the host's first part).

Workday rate-limits by IP address: this waits 10 seconds between requests and stops at the first 429. After a 429,
wait an hour or more before scanning again, and run only one Workday job (scan or fill) at a time.
Set TRACKER_DB to skip postings already in your tracker (default tracker/jobs.db, if it exists).
"""
import os, sys, re, time, json, requests, sqlite3
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept": "application/json", "Content-Type": "application/json"}
DB = os.environ.get("TRACKER_DB", "tracker/jobs.db")
have = ({(r[0] or "").split("?")[0].rstrip("/").lower() for r in sqlite3.connect(DB).execute("select job_url from jobs")}
        if os.path.exists(DB) else set())
have_paths = {re.sub(r".*/job/", "", u) for u in have}
GOOD = re.compile(r"software|developer|data engineer|backend|back end|full[- ]?stack|platform engineer|application engineer", re.I)
LVL_OK = re.compile(r"intern|new grad|graduate|entry|early career|associate|junior|\b(I|1)\b|engineer$|developer$|university|college|campus", re.I)
BAD = re.compile(r"distinguished|senior|sr\.?\b|staff|principal|lead|manager|director|architect|\b(II|III|IV|2|3|4|5)\b|machine learning|\bML\b|\bAI\b|security|cyber|scientist|research|clearance|phd|test|qa\b|embedded|firmware|hardware|sales", re.I)
def recent(p):
    s = (p or "").lower()
    if "today" in s or "yesterday" in s: return True
    m = re.search(r"(\d+)\+? days", s)
    return bool(m) and "30+" not in s and int(m.group(1)) <= 30

seen=set(); terms=["software"]
queue=[l.rstrip("\n").split("\t") for f in sys.argv[1:] for l in open(f) if l.strip()]
cool={}; tries={}
while queue:
    host,tenant,site=queue.pop(0)
    dc=host.split(".")[1]
    if cool.get(dc,0)>time.time():
        if all(cool.get(q[0].split(".")[1],0)>time.time() for q in queue+[[host]]):
            w=min(cool.values())-time.time()
            if w>0: print(f"# sleeping {int(w)}s", file=sys.stderr, flush=True); time.sleep(w)
        queue.append([host,tenant,site]); continue
    base=f"https://{host}/wday/cxs/{tenant}/{site}/jobs"; hit429=False
    for t in terms:
        try:
            r=requests.post(base,json={"appliedFacets":{},"limit":20,"offset":0,"searchText":t},headers=UA,timeout=25)
        except Exception as e:
            print(f"# ERR {host} {e}",file=sys.stderr); break
        time.sleep(10)
        if r.status_code==429:
            print("# ABORT on 429: Workday is rate-limiting this IP; wait an hour or more",file=sys.stderr,flush=True); sys.exit(3)
        if r.status_code!=200:
            print(f"# {r.status_code} {host}/{site}",file=sys.stderr); break
        for p in r.json().get("jobPostings",[]):
            title,path=p.get("title",""),p.get("externalPath","")
            if (host,path) in seen: continue
            seen.add((host,path))
            if not GOOD.search(title) or BAD.search(title) or not LVL_OK.search(title): continue
            if not recent(p.get("postedOn")): continue
            url=f"https://{host}/{site}{path}"
            if path.replace("/job/","",1) in have_paths or url.lower() in have: continue
            print(json.dumps({"tenant":tenant,"host":host,"site":site,"title":title,"loc":p.get("locationsText",""),"posted":p.get("postedOn"),"url":url}),flush=True)
    if hit429:
        tries[(host,site)]=tries.get((host,site),0)+1
        if tries[(host,site)]<3: queue.append([host,tenant,site])
        continue
    print(f"# done {tenant}/{site}",file=sys.stderr,flush=True)
print("# finished",file=sys.stderr)
