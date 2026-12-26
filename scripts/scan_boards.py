"""Scan the public Greenhouse, Lever and Ashby job boards in data/sources.yaml for entry-level / new-grad SWE roles.

Usage (from the repo root):
  .venv/bin/python scripts/scan_boards.py data/sources.yaml tracker/jobs.db candidates.json

- Reads every board in sources.yaml (greenhouse:, lever:, ashby: lists) through each system's public JSON API.
- Keeps US roles whose titles look entry-level (TITLE) and drops senior / ML / security / intern titles (BAD).
  Edit those two patterns to change what it keeps.
- Skips postings already in the tracker database (pass a path that doesn't exist to skip that check).
- Writes the candidates to the JSON file and prints one line each: company | role | location | date.
"""
import os, yaml, requests, re, json, sqlite3, sys
from concurrent.futures import ThreadPoolExecutor
src=yaml.safe_load(open(sys.argv[1]))
known=set()
if os.path.exists(sys.argv[2]):
    db=sqlite3.connect(sys.argv[2])
    known=set(u for (u,) in db.execute("select job_url from jobs where job_url is not null"))
TITLE=re.compile(r'(?i)new grad|new college|early career|entry[- ]level|university grad|recent grad|graduate|associate software|software engineer,? i\b|software engineer 1\b|engineer i\b|engineer 1\b|junior|\b2026\b|\b2027\b|software engineer$|software engineer,|backend engineer|full[- ]?stack engineer|data engineer')
BAD=re.compile(r'(?i)senior|sr\.|staff|principal|lead\b|manager|director|head of|machine learning|\bml\b|\bai\b|research|scientist|security|intern\b|internship|ios\b|android|embedded|firmware|hardware|sales|recruit|designer|counsel|account|marketing|phd|\bii\b|\biii\b|\b2\b|\b3\b')
US=re.compile(r'(?i)united states|\bus\b|usa|remote|new york|san francisco|seattle|bellevue|redmond|austin|boston|chicago|los angeles|denver|atlanta|mountain view|palo alto|menlo park|sunnyvale|san jose|washington|ca\b|ny\b|wa\b|tx\b|ma\b|nyc|bay area|portland|miami|dallas|pittsburgh|philadelphia|san diego|salt lake')
def gh(b):
    try:
        r=requests.get(f"https://boards-api.greenhouse.io/v1/boards/{b}/jobs",timeout=20).json()
        return [(b,j['title'],j.get('location',{}).get('name',''),j['absolute_url'],j.get('updated_at','')) for j in r.get('jobs',[])]
    except Exception: return []
def lever(c):
    try:
        r=requests.get(f"https://api.lever.co/v0/postings/{c}?mode=json",timeout=20).json()
        return [(c,j['text'],(j.get('categories') or {}).get('location',''),j['hostedUrl'],'') for j in r]
    except Exception: return []
def ashby(o):
    try:
        r=requests.get(f"https://api.ashbyhq.com/posting-api/job-board/{o}",timeout=20).json()
        return [(o,j['title'],j.get('location',''),j['jobUrl'],j.get('publishedAt','')) for j in r.get('jobs',[])]
    except Exception: return []
tasks=[(gh,b) for b in src.get('greenhouse') or []]+[(lever,c) for c in src.get('lever') or []]+[(ashby,o) for o in src.get('ashby') or []]
out=[]
with ThreadPoolExecutor(16) as ex:
    for res in ex.map(lambda t:t[0](t[1]),tasks): out+=res
keep=[]
for co,t,loc,u,d in out:
    if not TITLE.search(t) or BAD.search(t) or not US.search(loc or ''): continue
    if u in known or any(k and k in u for k in ()): continue
    keep.append(dict(company=co,role=t,location=loc,url=u,date=d[:10]))
print(len(out),'jobs scanned;',len(keep),'candidates',file=sys.stderr)
json.dump(keep,open(sys.argv[3],'w'),indent=1)
for k in keep: print(k['company'],'|',k['role'],'|',k['location'][:40],'|',k['date'])
