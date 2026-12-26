#!/usr/bin/env python3
"""Build tracker/dashboard.html from jobs.db: a self-contained page, no server, no network.

  dashboard.py          # writes tracker/dashboard.html, re-run after any tracker change
"""
import json, sqlite3
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
con = sqlite3.connect(HERE / "jobs.db"); con.row_factory = sqlite3.Row
jobs = [dict(r) for r in con.execute(
    "SELECT id, company, role, job_id, job_url, location, source, also_seen_on, level, sponsors_visa, status,"
    " date_posted, date_found, applied_date, resume_used, followup_date, notes FROM jobs")]
contacts = [dict(r) for r in con.execute(
    "SELECT c.id, c.job, j.company, j.role, c.name, c.title, c.type, c.linkedin_url, c.status, c.sent_date,"
    " c.followup_date, c.message, c.notes FROM contacts c JOIN jobs j ON j.id = c.job ORDER BY c.id DESC")]
boards = [dict(r) for r in con.execute("SELECT name, url, last_synced FROM boards")]
held = [r[0] for r in con.execute("SELECT company FROM on_hold ORDER BY company")]

data = json.dumps({"jobs": jobs, "contacts": contacts, "boards": boards, "held": held,
                   "today": date.today().isoformat()}).replace("</", "<\\/")

HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Job Search Tracker</title>
<style>
:root{color-scheme:light;--bg:#f6f6f4;--surface:#fcfcfb;--border:#e4e3de;--ink:#0b0b0b;--ink2:#52514e;--ink3:#7a7974;
 --bar:#2a78d6;--track:#ecebe6;--accent:#2a78d6;--warn-bg:#fff4db;--warn-ink:#7a4b00}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){color-scheme:dark;--bg:#121211;--surface:#1a1a19;
 --border:#2e2e2c;--ink:#f0efec;--ink2:#c3c2b7;--ink3:#8f8e86;--bar:#3987e5;--track:#262624;--accent:#5a9ded;--warn-bg:#3a2c0c;--warn-ink:#f2c46a}}
:root[data-theme="dark"]{color-scheme:dark;--bg:#121211;--surface:#1a1a19;--border:#2e2e2c;--ink:#f0efec;--ink2:#c3c2b7;
 --ink3:#8f8e86;--bar:#3987e5;--track:#262624;--accent:#5a9ded;--warn-bg:#3a2c0c;--warn-ink:#f2c46a}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Inter,sans-serif}
main{max-width:1200px;margin:0 auto;padding:24px 16px 64px}
header{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:8px;margin-bottom:20px}
h1{font-size:22px;margin:0} h2{font-size:15px;margin:0 0 12px}
.muted{color:var(--ink3);font-size:12px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:16px}
.tile,.card{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:14px 16px}
.tile .v{font-size:28px;font-weight:600;font-variant-numeric:tabular-nums}
.tile .l{color:var(--ink2);font-size:12px}
.grid3{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px;margin-bottom:16px}
.bars{display:grid;gap:8px}
.row{display:grid;grid-template-columns:minmax(90px,130px) 1fr 44px;align-items:center;gap:8px;font-size:13px}
.row .n{color:var(--ink2)} .row .c{text-align:right;font-variant-numeric:tabular-nums}
.track{height:12px;background:var(--track);border-radius:4px;overflow:hidden}
.fill{height:100%;background:var(--bar);border-radius:0 4px 4px 0;min-width:2px}
.row:hover .fill{filter:brightness(1.15)}
.due{background:var(--warn-bg);color:var(--warn-ink);border-color:transparent}
.filters{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px}
input,select{font:inherit;color:var(--ink);background:var(--surface);border:1px solid var(--border);border-radius:6px;padding:6px 8px}
input[type=search]{flex:1 1 220px}
.tablewrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--border);white-space:nowrap}
td.role{white-space:normal;min-width:240px}
th{color:var(--ink2);font-weight:600;cursor:pointer;user-select:none;position:sticky;top:0;background:var(--surface)}
a{color:var(--accent);text-decoration:none} a:hover{text-decoration:underline}
.pill{display:inline-block;padding:1px 8px;border-radius:999px;border:1px solid var(--border);color:var(--ink2);font-size:12px}
.pill.applied,.pill.screen,.pill.interview,.pill.offer{border-color:var(--accent);color:var(--accent)}
.pager{display:flex;gap:8px;align-items:center;margin-top:10px}
button{font:inherit;color:var(--ink);background:var(--surface);border:1px solid var(--border);border-radius:6px;padding:5px 10px;cursor:pointer}
button:disabled{opacity:.4;cursor:default}
section{margin-bottom:16px}
</style></head>
<body><main>
<header><h1>Job Search Tracker</h1><span class="muted" id="gen"></span></header>

<div class="tiles" id="tiles"></div>
<div class="card due" id="duebox" hidden><h2>Follow-ups due</h2><div id="duelist"></div></div>

<div class="grid3" style="margin-top:16px">
  <div class="card"><h2>Pipeline</h2><div class="bars" id="b-status"></div></div>
  <div class="card"><h2>By job board</h2><div class="bars" id="b-board"></div></div>
  <div class="card"><h2>By level</h2><div class="bars" id="b-level"></div></div>
</div>

<section class="card">
  <h2>Jobs</h2>
  <div class="filters">
    <input type="search" id="q" placeholder="Search company or role…">
    <select id="f-status"></select><select id="f-level"></select><select id="f-board"></select>
  </div>
  <div class="tablewrap"><table id="jt"><thead><tr>
    <th data-k="company">Company</th><th data-k="role">Role</th><th data-k="level">Level</th><th data-k="status">Status</th>
    <th data-k="source">Board</th><th data-k="date_posted">Posted</th><th data-k="applied_date">Applied</th>
    <th data-k="followup_date">Follow up</th><th data-k="resume_used">Resume</th></tr></thead><tbody></tbody></table></div>
  <div class="pager"><button id="prev">Prev</button><span class="muted" id="pg"></span><button id="next">Next</button></div>
</section>

<section class="card">
  <h2>LinkedIn outreach log</h2>
  <div class="muted" id="c-sum" style="margin-bottom:8px"></div>
  <div class="filters">
    <input type="search" id="cq" placeholder="Search name, company or message…">
    <select id="c-status"><option value="">All messages</option><option value="drafted">Drafted (not sent)</option><option value="approved">Approved</option><option value="sent">Sent</option><option value="replied">Replied</option><option value="no_reply">No reply</option></select>
  </div>
  <div class="tablewrap"><table id="ct"><thead><tr><th>Company</th><th>Name / title</th><th>Status</th><th>Sent</th><th>Follow up</th><th>Message</th></tr></thead><tbody></tbody></table></div>
</section>

<section class="card"><h2>Boards &amp; holds</h2><div id="boards"></div></section>
</main>
<script>
const D = __DATA__;
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const STATUS = ["new","shortlisted","drafting","ready","applied","screen","interview","offer","rejected","withdrawn","skipped"];
const LEVEL = ["intern","new_grad","mid","senior","unknown"];
const LEVEL_NAME = {intern:"Intern",new_grad:"New grad / SDE 1",mid:"Mid / SDE 2",senior:"Senior / SDE 3",unknown:"Unknown"};
const count = (arr, k) => arr.reduce((m, x) => (m[x[k]] = (m[x[k]] || 0) + 1, m), {});
const J = D.jobs, C = D.contacts, today = D.today;
const active = ["applied","screen","interview"];
const dueJobs = J.filter(j => j.followup_date && j.followup_date <= today && active.includes(j.status));
const dueContacts = C.filter(c => c.followup_date && c.followup_date <= today && c.status === "sent");

$("#gen").textContent = `Data as of ${today} · run tracker/dashboard.py to refresh`;

const tiles = [
  ["Jobs tracked", J.length],
  ["To review (new)", J.filter(j => j.status === "new").length],
  ["Shortlisted", J.filter(j => ["shortlisted","drafting","ready"].includes(j.status)).length],
  ["Applied", J.filter(j => j.applied_date).length],
  ["Interviews", J.filter(j => ["screen","interview","offer"].includes(j.status)).length],
  ["Messages sent", C.filter(c => ["sent","replied","no_reply"].includes(c.status)).length],
  ["Replies", C.filter(c => c.status === "replied").length],
  ["Follow-ups due", dueJobs.length + dueContacts.length],
];
$("#tiles").innerHTML = tiles.map(([l, v]) => `<div class="tile"><div class="v">${v.toLocaleString()}</div><div class="l">${l}</div></div>`).join("");

if (dueJobs.length + dueContacts.length) {
  $("#duebox").hidden = false;
  $("#duelist").innerHTML = [
    ...dueJobs.map(j => `<div>Application · <b>${esc(j.company)}</b> ${esc(j.role)} (applied ${esc(j.applied_date)})</div>`),
    ...dueContacts.map(c => `<div>Message · <b>${esc(c.name)}</b> at ${esc(c.company)} (sent ${esc(c.sent_date)})</div>`)].join("");
}

function bars(el, counts, order, label = k => k) {
  const keys = (order || Object.keys(counts).sort((a, b) => counts[b] - counts[a])).filter(k => counts[k]);
  const max = Math.max(1, ...keys.map(k => counts[k]));
  $(el).innerHTML = keys.map(k => `<div class="row" title="${esc(label(k))}: ${counts[k]}">
    <span class="n">${esc(label(k))}</span><div class="track"><div class="fill" style="width:${counts[k] / max * 100}%"></div></div>
    <span class="c">${counts[k].toLocaleString()}</span></div>`).join("") || '<span class="muted">No data yet</span>';
}
bars("#b-status", count(J, "status"), STATUS);
bars("#b-board", count(J, "source"));
bars("#b-level", count(J, "level"), LEVEL, k => LEVEL_NAME[k] || k);

const opt = (el, name, vals, lab = v => v) => $(el).innerHTML = `<option value="">All ${name}</option>` + vals.map(v => `<option value="${esc(v)}">${esc(lab(v))}</option>`).join("");
opt("#f-status", "statuses", STATUS.filter(s => J.some(j => j.status === s)));
opt("#f-level", "levels", LEVEL.filter(s => J.some(j => j.level === s)), v => LEVEL_NAME[v]);
opt("#f-board", "boards", [...new Set(J.map(j => j.source))].sort());

let sortK = "date_posted", sortDir = -1, page = 0; const PER = 50;
try { const s = JSON.parse(localStorage.getItem("jt-filters") || "{}"); for (const k of ["q","f-status","f-level","f-board"]) if (s[k]) $("#" + k).value = s[k]; } catch {}
function render() {
  const q = $("#q").value.toLowerCase(), st = $("#f-status").value, lv = $("#f-level").value, bd = $("#f-board").value;
  try { localStorage.setItem("jt-filters", JSON.stringify({q: $("#q").value, "f-status": st, "f-level": lv, "f-board": bd})); } catch {}
  const rows = J.filter(j => (!q || (j.company + " " + j.role).toLowerCase().includes(q)) && (!st || j.status === st)
      && (!lv || j.level === lv) && (!bd || j.source === bd || (j.also_seen_on || "").includes(bd)))
    .sort((a, b) => String(a[sortK] ?? "").localeCompare(String(b[sortK] ?? "")) * sortDir);
  const pages = Math.max(1, Math.ceil(rows.length / PER)); page = Math.min(page, pages - 1);
  $("#jt tbody").innerHTML = rows.slice(page * PER, page * PER + PER).map(j => `<tr>
    <td>${esc(j.company)}</td>
    <td class="role">${j.job_url ? `<a href="${esc(j.job_url)}" target="_blank" rel="noopener">${esc(j.role)}</a>` : esc(j.role)}${j.job_id ? ` <span class="muted">#${esc(j.job_id)}</span>` : ""}</td>
    <td>${esc(LEVEL_NAME[j.level] || j.level)}</td><td><span class="pill ${esc(j.status)}">${esc(j.status)}</span></td>
    <td>${esc(j.source)}${j.also_seen_on ? ` <span class="muted">+${esc(j.also_seen_on)}</span>` : ""}</td>
    <td>${esc(j.date_posted || "")}</td><td>${esc(j.applied_date || "")}</td><td>${esc(j.followup_date || "")}</td>
    <td class="muted">${esc((j.resume_used || "").split("/").slice(-2).join("/"))}</td></tr>`).join("")
    || '<tr><td colspan="9" class="muted">No jobs match these filters</td></tr>';
  $("#pg").textContent = `${rows.length.toLocaleString()} jobs · page ${page + 1} of ${pages}`;
  $("#prev").disabled = page === 0; $("#next").disabled = page >= pages - 1;
}
for (const id of ["#q","#f-status","#f-level","#f-board"]) $(id).addEventListener("input", () => { page = 0; render(); });
$("#prev").onclick = () => { page--; render(); }; $("#next").onclick = () => { page++; render(); };
document.querySelectorAll("#jt th").forEach(th => th.onclick = () => { const k = th.dataset.k; sortDir = sortK === k ? -sortDir : 1; sortK = k; render(); });
render();

const cc = count(C, "status");
$("#c-sum").textContent = `${C.length} notes · ${cc.drafted || 0} drafted, not sent · ${cc.approved || 0} approved · ${cc.sent || 0} sent · ${cc.replied || 0} replied`;
function renderC() {
  const q = $("#cq").value.toLowerCase(), st = $("#c-status").value;
  const rows = C.filter(c => (!st || c.status === st) && (!q || [c.name, c.company, c.message, c.title].join(" ").toLowerCase().includes(q)));
  $("#ct tbody").innerHTML = rows.map(c => `<tr><td>${esc(c.company)}</td>
    <td class="role">${c.linkedin_url ? `<a href="${esc(c.linkedin_url)}" target="_blank" rel="noopener">${esc(c.name)}</a>` : esc(c.name)}<div class="muted">${esc(c.title || c.type || "")}</div></td>
    <td><span class="pill ${c.status === "sent" || c.status === "replied" ? "applied" : ""}">${esc(c.status)}</span></td>
    <td>${esc(c.sent_date || "")}</td><td>${esc(c.followup_date || "")}</td>
    <td class="role" style="min-width:320px">${esc(c.message || "")}${c.notes ? `<div class="muted">${esc(c.notes)}</div>` : ""}</td></tr>`).join("")
    || '<tr><td colspan="6" class="muted">No notes match. Drafted notes appear here before anything is sent.</td></tr>';
}
for (const id of ["#cq","#c-status"]) $(id).addEventListener("input", renderC);
renderC();

$("#boards").innerHTML = D.boards.map(b => `<div><a href="${esc(b.url)}" target="_blank" rel="noopener">${esc(b.name)}</a>
  <span class="muted">· ${J.filter(j => j.source === b.name).length} jobs · last synced ${esc(b.last_synced || "manually")}</span></div>`).join("")
  + `<div class="muted" style="margin-top:8px">On hold: ${D.held.map(esc).join(", ") || "none"}</div>`;
</script></body></html>"""

out = HERE / "dashboard.html"
out.write_text(HTML.replace("__DATA__", data))
print(out)
