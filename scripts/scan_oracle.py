"""Search companies' Oracle Cloud (HCM) career sites for entry-level SWE postings through Oracle's public API.

Usage (from the repo root):
  .venv/bin/python -I scripts/scan_oracle.py oracle_sites.txt

oracle_sites.txt has one site per line: <host> <siteNumber>, taken from a job link like
  https://eeho.fa.us2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_45001/job/12345
  -> eeho.fa.us2.oraclecloud.com CX_45001
Prints each site's matches with their apply links. Set TRACKER_DB to skip jobs already in your tracker
(default tracker/jobs.db, if it exists). Edit GOOD / BAD to change which titles count.
"""
import os,json,re,sys,urllib.request,urllib.parse,sqlite3,concurrent.futures as cf
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
sites=[l.split() for l in open(sys.argv[1]) if l.strip()]
DB=os.environ.get('TRACKER_DB','tracker/jobs.db')
known=set(r[0] for r in sqlite3.connect(DB).execute("select job_url from jobs")) if os.path.exists(DB) else set()
knownids=set()
for u in known:
    m=re.search(r'/job/(\d+)',u or '')
    if m: knownids.add(m.group(1))
GOOD=re.compile(r'(software|developer|full[- ]?stack|back[- ]?end|data engineer|application engineer|programmer|platform engineer|cloud engineer)',re.I)
BAD=re.compile(r'(senior|sr\.?|staff|principal|lead|manager|director|architect|\bIII\b|\bIV\b|\b3\b|\b4\b|\bII\b|\b2\b|machine learning|\bML\b|\bAI\b|security|cyber|clearance|data scien|research|PhD|test engineer|hardware|firmware|embedded|mechanical|electrical|sales|support|analyst)',re.I)
def q(host,site,kw):
    f=f"findReqs;siteNumber={site},keyword={kw},limit=200,locationId=300000000149325,sortBy=POSTING_DATES_DESC"
    url=f"https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitions?onlyData=true&expand=requisitionList.secondaryLocations&finder="+urllib.parse.quote(f,safe=';=,')
    try:
        r=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':UA,'Accept':'application/json'}),timeout=25)
        d=json.load(r)
        return d['items'][0].get('requisitionList',[]) if d.get('items') else []
    except Exception as e:
        return [{'_err':str(e)[:80]}]
def scan(hs):
    host,site=hs; out=[];errs=[]
    for kw in ('software','engineer','developer'):
        for j in q(host,site,kw):
            if '_err' in j: errs.append(j['_err']); continue
            t=j.get('Title',''); loc=j.get('PrimaryLocation','') or ''
            if not GOOD.search(t) or BAD.search(t): continue
            if not re.search(r'United States|, [A-Z]{2}\b|USA|US$',loc): continue
            jid=str(j.get('Id'))
            if jid in knownids: continue
            out.append((host,site,jid,t,loc,j.get('PostedDate')))
    return hs,sorted(set(out)),errs[:1]
with cf.ThreadPoolExecutor(8) as ex:
    for hs,out,errs in ex.map(scan,sites):
        print('##',hs[0],hs[1],len(out),errs)
        for o in out: print('  ',o[2],'|',o[3],'|',o[4],'|',o[5],f'| https://{o[0]}/hcmUI/CandidateExperience/en/sites/{o[1]}/job/{o[2]}')
