"""Build a static, SEO-friendly site into docs/ from data/records.jsonl."""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import shutil
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse

SITE = (os.environ.get("SITE_URL") or "https://floridanewbusinessdirectory.com").rstrip("/")
NAME = "Florida New Business Directory"
KEEP_DAYS = 120
LEAD_URL = os.environ.get("LEAD_URL") or "mailto:daniel@drvstaffing.com"
PARSED = urlparse(SITE)
BASE = PARSED.path.rstrip("/")  # e.g. /fl-new-businesses, or "" for a custom domain root

slug = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
e = html.escape


def href(path: str = "") -> str:
    path = path.lstrip("/")
    if not path:
        return f"{BASE}/" if BASE else "/"
    return f"{BASE}/{path}"


def abs_url(path: str = "") -> str:
    path = path.lstrip("/")
    return f"{SITE}/{path}" if path else f"{SITE}/"


def is_florida_zip(z: str) -> bool:
    if not z or not z.isdigit() or len(z) < 5:
        return False
    n = int(z[:5])
    return 32000 <= n <= 34999


def clean_city(name: str) -> str:
    """Normalize messy principal-city strings so variants share one page."""
    s = re.sub(r"\s+", " ", (name or "")).strip()
    s = re.sub(r",?\s*(FL|Fl|Florida)\s*$", "", s, flags=re.I).strip().strip(",")
    s = re.sub(r"\bSt\.?\s+", "St. ", s, flags=re.I)
    s = re.sub(r"\bFt\.?\s+", "Fort ", s, flags=re.I)
    s = s.replace(chr(8217), "'")
    s = s.replace("Land O' ", "Land O ")
    s = s.replace(",", " ")
    return re.sub(r"\s+", " ", s).strip()



def rec_sort_key(r: dict) -> tuple[str, str]:
    return (r.get("listed") or r.get("filed") or "", r.get("filed") or "")


def listed_on(r: dict) -> str:
    return r.get("listed") or ""


all_recs: list[dict] = []
if os.path.exists("data/records.jsonl"):
    for line in open("data/records.jsonl"):
        if line.strip():
            rec = json.loads(line)
            if rec.get("city") and listed_on(rec):
                all_recs.append(rec)

all_recs = sorted(all_recs, key=rec_sort_key, reverse=True)
if not all_recs:
    raise SystemExit("refusing to build: data/records.jsonl has no records")
cut = (dt.date.today() - dt.timedelta(days=KEEP_DAYS)).isoformat()
# Home and city directories stay on a recent window so those pages stay usable.
recs = [r for r in all_recs if listed_on(r) >= cut]
florida_recs = [r for r in recs if is_florida_zip(r.get("zip") or "") or (r.get("state") or "").upper() == "FL"]
other_recs = [r for r in recs if r not in florida_recs]

today_s = dt.date.today().strftime("%B %d, %Y")
today_iso = dt.date.today().isoformat()
latest_listed = max((listed_on(r) for r in all_recs), default=today_iso)
# Editorial pages were last revised with this archive release.
STATIC_LASTMOD = "2026-12-01"

CSS = """
:root { --ink:#1a1a1a; --muted:#555; --line:#d8d8d8; --bg:#eef6ff; --link:#0a58ca; }
body{font:16px/1.55 system-ui,sans-serif;max-width:900px;margin:0 auto;padding:16px 18px 40px;color:var(--ink)}
header{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:baseline;margin-bottom:8px}
header nav{font-size:14px}
header nav a{margin-right:12px;white-space:nowrap}
table{width:100%;border-collapse:collapse}
td,th{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left;font-size:14px;vertical-align:top}
.cta{background:var(--bg);border:1px solid #bcd;padding:12px 16px;border-radius:8px;margin:16px 0}
a{color:var(--link)}
.tbl{overflow-x:auto}
small, .muted{color:var(--muted)}
footer{margin-top:32px}
footer nav a{margin-right:12px}
h1{font-size:1.7rem;margin:12px 0}
h2{font-size:1.25rem;margin-top:1.6em}
ul.guide{padding-left:1.2em}
.notice{background:#fff8e6;border:1px solid #e6d7a8;padding:12px 16px;border-radius:8px}
.pager{display:flex;flex-wrap:wrap;gap:8px 16px;margin:16px 0;font-size:15px}
.months{list-style:none;padding-left:0}
.months li{margin:4px 0}
""".strip()

NAV = (
    f'<a href="{href()}">Home</a>'
    f'<a href="{href("archive/")}">Archives</a>'
    f'<a href="{href("guides/how-to-register-llc-florida.html")}">Register an LLC</a>'
    f'<a href="{href("about.html")}">About</a>'
    f'<a href="{href("contact.html")}">Contact</a>'
)


def page(title: str, desc: str, body: str, path: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{abs_url(path)}">
<script async src="https://www.googletagmanager.com/gtag/js?id=G-VWMFZGVVMV"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','G-VWMFZGVVMV');</script>
<style>{CSS}</style>
</head>
<body>
<header>
  <a href="{href()}"><b>{e(NAME)}</b></a>
  <nav>{NAV}</nav>
</header>
{body}
<footer>
<hr>
<nav>
<a href="{href("archive/")}">Archives</a>
<a href="{href("about.html")}">About</a>
<a href="{href("disclaimer.html")}">Disclaimer</a>
<a href="{href("privacy.html")}">Privacy</a>
<a href="{href("contact.html")}">Contact</a>
</nav>
<p><small>Source: Florida Department of State, Division of Corporations public records
(<a href="https://dos.fl.gov/sunbiz/other-services/data-downloads/">Sunbiz data downloads</a>).
Updated from the state's daily files when they are published on state work days.
This site is not affiliated with, endorsed by, or maintained by the State of Florida
or the Division of Corporations. Informational only; not legal, tax, or business advice.
Verify any record on <a href="https://search.sunbiz.org/">search.sunbiz.org</a>
before you rely on it.</small></p>
</footer>
</body>
</html>
"""


def table(rows: list[dict]) -> str:
    if not rows:
        return "<p class='muted'>No filings in this list yet.</p>"
    parts = []
    for r in rows:
        listed = r.get("listed") or ""
        filed = r.get("filed") or ""
        loc = e(r.get("city") or "")
        if (r.get("state") or "").strip():
            loc += f", {e(r['state'])}"
        elif is_florida_zip(r.get("zip") or ""):
            loc += ", FL"
        parts.append(
            "<tr>"
            f"<td>{e(r['name'])}</td>"
            f"<td>{e(r['type'])}</td>"
            f"<td>{loc}</td>"
            f"<td>{e(listed)}</td>"
            f"<td>{e(filed)}</td>"
            "</tr>"
        )
    return (
        "<div class='tbl'><table>"
        "<tr><th>Business</th><th>Type</th><th>City</th><th>Listed</th><th>Filed</th></tr>"
        + "".join(parts)
        + "</table></div>"
        "<p class='muted'><small>Listed is the date the Division of Corporations entered the record "
        "into its daily public file. Filed is the formation file date on that record, which may be an "
        "effective date up to 90 days after (or up to five business days before) the Division received "
        "the document.</small></p>"
    )


def cta(city: str | None = None) -> str:
    where = f" in {e(city)}" if city else " in Florida"
    return (
        f"<div class='cta'><b>Serve new businesses{where}?</b> Insurance agents, accountants, lawyers, "
        f"payroll providers and marketing agencies: <a href='{e(LEAD_URL)}'>ask about daily lead lists</a>.</div>"
    )


out = "docs"
shutil.rmtree(out, ignore_errors=True)
os.makedirs(f"{out}/city", exist_ok=True)
os.makedirs(f"{out}/guides", exist_ok=True)
os.makedirs(f"{out}/archive", exist_ok=True)

# path -> lastmod (YYYY-MM-DD) for the sitemap
sitemap_entries: list[tuple[str, str]] = []

def note(path: str, lastmod: str) -> str:
    sitemap_entries.append((path, lastmod))
    return path

by_city: dict[str, list[dict]] = defaultdict(list)
city_label: dict[str, str] = {}
city_label_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
for r in florida_recs:
    label = clean_city(r["city"]) or r["city"]
    key = slug(label)
    by_city[key].append(r)
    city_label_counts[key][label] += 1
for key, counts in city_label_counts.items():
    city_label[key] = max(counts.items(), key=lambda kv: kv[1])[0]

note("", latest_listed)
for static_path in (
    "about.html", "privacy.html", "contact.html", "disclaimer.html",
    "guides/how-to-register-llc-florida.html",
    "guides/register-llc-miami.html",
    "guides/register-llc-orlando.html",
    "guides/register-llc-tampa.html",
    "guides/register-llc-jacksonville.html",
):
    note(static_path, STATIC_LASTMOD)

for s, rows in by_city.items():
    city = city_label[s]
    path = note(f"city/{s}.html", max((listed_on(r) for r in rows), default=latest_listed))
    body = (
        f"<h1>New businesses in {e(city)}, FL</h1>"
        f"<p>{len(rows)} Florida LLCs, corporations and nonprofits in the last {KEEP_DAYS} days "
        f"with a principal-address city of {e(city)} and a Florida ZIP code, as published in the "
        f"Division of Corporations daily corporate files.</p>"
        + cta(city)
        + table(rows[:500])
        + "<p>See also: "
        f"<a href='{href('guides/how-to-register-llc-florida.html')}'>How to register an LLC in Florida</a>."
        "</p>"
    )
    with open(f"{out}/{path}", "w") as fh:
        fh.write(page(
            f"New Businesses in {city}, FL - Newly Registered LLCs and Corporations",
            f"Newly registered LLCs, corporations and nonprofits in {city}, Florida, from official Sunbiz daily filings.",
            body,
            path,
        ))

top = sorted(by_city.items(), key=lambda kv: -len(kv[1]))
cities = " · ".join(
    f"<a href='{href(f'city/{s}.html')}'>{e(city_label[s])}</a> ({len(r)})" for s, r in top[:150]
) or "<span class='muted'>City pages will appear after the first daily files are loaded.</span>"

if recs:
    latest_section = "<h2>Latest filings</h2>" + table(recs[:100])
else:
    latest_section = (
        "<div class='notice'><p>No daily filings have been loaded yet. This directory is filled from "
        "the Florida Division of Corporations public daily corporate files, which are generated on "
        "state work days. Check back after the daily update runs, and confirm any name on "
        "<a href='https://search.sunbiz.org/'>Sunbiz</a>.</p></div>"
    )

home_body = (
    f"<h1>Newly registered businesses in Florida</h1>"
    f"<p>Updated {today_s}. This directory lists recently added Florida LLCs, corporations and "
    f"nonprofits from the state's public daily corporate files. {len(recs)} records from the last "
    f"{KEEP_DAYS} days are on file"
    + (f", including {len(florida_recs)} with a Florida principal ZIP code" if recs else "")
    + ".</p>"
    + cta()
    + latest_section
    + "<h2>Browse by city</h2><p>" + cities + "</p>"
    + "<h2>Daily archives</h2>"
    f"<p>Every listed date we have stored is kept in the <a href='{href('archive/')}'>daily archive</a>, including dates older than the {KEEP_DAYS}-day city and home lists.</p>"
    + "<h2>Guides</h2><ul class='guide'>"
    f"<li><a href='{href('guides/how-to-register-llc-florida.html')}'>How to register an LLC in Florida</a></li>"
    f"<li><a href='{href('guides/register-llc-miami.html')}'>How to register an LLC in Miami</a></li>"
    f"<li><a href='{href('guides/register-llc-orlando.html')}'>How to register an LLC in Orlando</a></li>"
    f"<li><a href='{href('guides/register-llc-tampa.html')}'>How to register an LLC in Tampa</a></li>"
    f"<li><a href='{href('guides/register-llc-jacksonville.html')}'>How to register an LLC in Jacksonville</a></li>"
    + "</ul>"
)

with open(f"{out}/index.html", "w") as fh:
    fh.write(page(
        f"{NAME} - New Florida LLCs and Corporations",
        "Daily-updated directory of newly registered Florida LLCs, corporations and nonprofits by city, drawn from official Sunbiz public records.",
        home_body,
        "",
    ))

# ---- static informational pages ----

about_body = f"""
<h1>About this site</h1>
<p>{e(NAME)} is a free, United States-only directory of recently added Florida limited liability
companies, corporations and nonprofit corporations. It is built from the Florida Department of
State, Division of Corporations public daily corporate data files, which the Division describes
as containing the filings added to its records that day.</p>
<p>Each state work day, a scheduled job downloads the official daily file
(<code>yyyymmddc.txt</code> in the Division's <code>doc/cor</code> folder) and rebuilds these
pages. Weekends, holidays and office closures usually have no file. The date in the file name is
the date the information was entered into the Division's database, which can differ from the
formation file date on the record.</p>
<p>We publish only entity-level fields: business name, entity type, status, filing date, the date
the record appeared in the daily file, city, state and ZIP. We do not publish registered-agent or
officer names, street addresses or phone numbers from the file.</p>
<p>This site is not affiliated with the Florida Department of State, the Division of Corporations,
or Sunbiz. For the official record, search <a href="https://search.sunbiz.org/">search.sunbiz.org</a>.</p>
<p>Daily files are also kept as a permanent <a href="{href('archive/')}">date archive</a>, even after a date drops off the 120-day home and city lists.</p>
<p>See the <a href="{href('disclaimer.html')}">disclaimer</a> and <a href="{href('privacy.html')}">privacy notice</a>.</p>
"""

disclaimer_body = f"""
<h1>Disclaimer</h1>
<p>This website is an independent informational project. It is <strong>not affiliated with,
endorsed by, sponsored by, or maintained by</strong> the State of Florida, the Florida Department
of State, the Division of Corporations, or Sunbiz.</p>
<p>Data comes from the Division of Corporations' public data downloads, which the Division offers
for informational purposes, as is, and which may be changed, replaced or deleted at any time.
Files can contain typographical or formatting errors. A record on this site is not a certificate
of status and is not legal evidence of a filing.</p>
<p>Nothing on this site is legal, tax, financial or professional advice. Filing an LLC or other
entity has legal consequences. The Division of Corporations is a filing office and does not give
legal, accounting or tax advice, and neither do we. Consider talking with a Florida-licensed
attorney or a qualified tax professional, and confirm every fact against official sources:</p>
<ul class="guide">
<li><a href="https://search.sunbiz.org/">Sunbiz official search</a></li>
<li><a href="https://dos.fl.gov/sunbiz/start-business/">Start a business (Division of Corporations)</a></li>
<li><a href="https://dos.fl.gov/sunbiz/other-services/data-downloads/">Sunbiz data downloads</a></li>
</ul>
<p>City pages group records by the principal-address city and Florida ZIP code in the public file.
A principal address can be a registered-agent or virtual office, and it may not be where the
business actually operates.</p>
<p>If you use public records to contact businesses, you are responsible for complying with
Florida and federal law, including rules on telemarketing, texting, email and commercial
solicitation. This site does not provide a license or consent for outreach.</p>
"""

privacy_body = f"""
<h1>Privacy</h1>
<p>This is a static website. We do not ask you to create an account, and we do not run a
user-data form on these pages.</p>
<p>If you choose to email us from the contact page, we receive whatever you send in that message
(including your email address) and will use it only to respond or to discuss the lead-list
inquiry you initiated.</p>
<p>The business records shown here are copied from Florida public records. They include entity
name, type, status, dates, city and ZIP. They do not include officer or registered-agent personal
street addresses or phone numbers from the state's file.</p>
<p>The site is hosted on GitHub Pages. The host and content-delivery network may collect ordinary
server logs (such as IP address, browser type, and the pages requested) under their own privacy
policies. We do not use advertising cookies or third-party ad networks on this site.</p>
<p>Questions: <a href="{href('contact.html')}">contact</a>.</p>
"""

contact_body = f"""
<h1>Contact</h1>
<p>For questions about this directory, or to ask about filtered daily lists of newly listed
Florida entities, email <a href="mailto:daniel@drvstaffing.com">daniel@drvstaffing.com</a>.</p>
<p>This site does not take payments, process orders, or complete a purchase. Any conversation
about lists starts by email.</p>
<p>For official filing questions, contact the Division of Corporations, not this site. The
Division's Corporations Internet Help Desk is listed on the state's file server as
<a href="mailto:corphelp@dos.myflorida.com">corphelp@dos.myflorida.com</a>. Start at
<a href="https://dos.fl.gov/sunbiz/">dos.fl.gov/sunbiz</a>.</p>
"""

with open(f"{out}/about.html", "w") as fh:
    fh.write(page("About - Florida New Business Directory",
                  "How this free Florida new-business directory is built from official Sunbiz public records.",
                  about_body, "about.html"))
with open(f"{out}/disclaimer.html", "w") as fh:
    fh.write(page("Disclaimer - Florida New Business Directory",
                  "This site is not affiliated with the Florida Division of Corporations. Data is provided as is from public records.",
                  disclaimer_body, "disclaimer.html"))
with open(f"{out}/privacy.html", "w") as fh:
    fh.write(page("Privacy - Florida New Business Directory",
                  "Privacy notice for the Florida New Business Directory.",
                  privacy_body, "privacy.html"))
with open(f"{out}/contact.html", "w") as fh:
    fh.write(page("Contact - Florida New Business Directory",
                  "Contact the Florida New Business Directory.",
                  contact_body, "contact.html"))

# ---- guides (official sources only) ----

def guide_page(title, desc, path, body):
    with open(f"{out}/{path}", "w") as fh:
        fh.write(page(title, desc, body + cta(), path))


guide_page(
    "How to Register an LLC in Florida - Official Steps and Fees",
    "How to file Florida Articles of Organization with the Division of Corporations, including official fees and registered-agent rules.",
    "guides/how-to-register-llc-florida.html",
    f"""
<h1>How to register an LLC in Florida</h1>
<p>This page summarizes official instructions from the Florida Department of State, Division of
Corporations. It is not legal advice. The Division is a filing office and cannot give legal,
accounting, or tax advice. Read the Division's own instructions before you file, and consider
having a Florida-licensed attorney review your documents.</p>

<h2>1. Check the name</h2>
<p>The LLC name must be distinguishable on the Division's records and must include
"Limited Liability Company", "LLC" or "L.L.C." (professional LLCs use the professional endings
described in the official instructions). Search the official records first, and do not assume the
name is approved until you receive a filing acknowledgment.</p>
<p>Official search: <a href="https://search.sunbiz.org/">search.sunbiz.org</a>.</p>

<h2>2. Designate a Florida registered agent</h2>
<p>Every Florida LLC must designate a registered agent who will accept service of process. The
agent must have a physical street address in Florida (not a P.O. Box). A business entity with an
active Florida filing or registration may serve as registered agent, but an entity cannot serve
as its own registered agent. An individual associated with the business may serve. The registered
agent must sign, accepting the obligations in s. 605.0113(3), Florida Statutes.</p>

<h2>3. File Articles of Organization</h2>
<p>Florida LLCs are formed by filing Articles of Organization under s. 605.0201, Florida Statutes.
You may file online through Sunbiz or print the official form and mail it with a check or money
order. Credit and debit card payments are accepted only on the online application.</p>
<ul class="guide">
<li>Official e-file page: <a href="https://dos.fl.gov/sunbiz/start-business/efile/fl-llc/">Florida Limited Liability Company</a></li>
<li>Official instructions: <a href="https://dos.fl.gov/sunbiz/start-business/efile/fl-llc/instructions">Instructions for Articles of Organization</a></li>
</ul>
<p>The Articles may list an effective date no more than five business days before, or 90 days
after, the Division receives the document. If you form an LLC between October 1 and December 31
and do not expect to transact business until the next calendar year, the Division explains that
listing an effective date of January 1 can postpone the first annual-report year. Existence
begins on the date the Division files the Articles unless a valid alternate effective date is
stated.</p>

<h2>4. Official state filing fees</h2>
<p>The Division's LLC fee schedule lists these required amounts for a new Florida or foreign LLC:</p>
<ul class="guide">
<li>Articles of Organization filing fee: $100.00 (required)</li>
<li>Registered agent designation: $25.00 (required)</li>
<li>Required total: $125.00</li>
</ul>
<p>Optional items listed on the same official pages include a certified copy ($30.00) and a
certificate of status ($5.00). The e-file page shows $160.00 if both optional items are added to
the required $125.00. Confirm current amounts on the
<a href="https://dos.fl.gov/sunbiz/forms/fees/llc-fees/">official LLC fees page</a> before you pay.
The Division's online payments are processed by a third-party vendor; the official page describes
the charge on a card statement as "NIC DOS DIVISION OF CORP".</p>

<h2>5. After the state filing</h2>
<ul class="guide">
<li><strong>Annual report.</strong> Every LLC must file an annual report to keep an active status.
The filing period is January 1 through May 1 of the calendar year following the LLC's date of
filing or, if listed, its effective date. The official LLC fee schedule lists $138.75 for the
annual report, or $538.75 if it is received after May 1. Failure to file can lead to
administrative dissolution. The annual report is not a financial statement; it updates the
Division's records.</li>
<li><strong>Federal Employer Identification Number.</strong> The IRS issues EINs. See
<a href="https://www.irs.gov/businesses/small-businesses-self-employed/apply-for-an-employer-identification-number-ein-online">the IRS EIN page</a>.</li>
<li><strong>Florida taxes.</strong> Register with the
<a href="https://floridarevenue.com/">Florida Department of Revenue</a> for any state taxes that
apply to your activity.</li>
<li><strong>Licenses and local tax.</strong> Many professions also register with the
<a href="https://www.myfloridalicense.com/">Department of Business and Professional Regulation</a>.
Cities and counties typically require a local business tax receipt (sometimes still called an
occupational license). See our notes for
<a href="{href('guides/register-llc-miami.html')}">Miami</a>,
<a href="{href('guides/register-llc-orlando.html')}">Orlando</a>,
<a href="{href('guides/register-llc-tampa.html')}">Tampa</a> and
<a href="{href('guides/register-llc-jacksonville.html')}">Jacksonville</a>.</li>
<li><strong>Beneficial ownership reports.</strong> Sunbiz still posts a notice about federal
beneficial ownership information reporting and points to the U.S. Treasury. A FinCEN final rule
announced August 11, 2026, generally removed the requirement for U.S. companies and U.S. persons
to report beneficial ownership information under the Corporate Transparency Act; FinCEN stated
that foreign entities that are reporting companies still have reporting duties for foreign
individuals. Check current rules at
<a href="https://www.fincen.gov/boi-faqs">FinCEN's BOI FAQ</a> rather than relying on an older
notice.</li>
</ul>
<p>Corporations and nonprofit corporations use different Sunbiz forms and fee schedules. Start at
the Division's <a href="https://dos.fl.gov/sunbiz/start-business/">Start a Business</a> page.</p>
<p>More official background is on
<a href="https://dos.fl.gov/sunbiz/start-business/know-before-starting/">General Information and Available Resources</a>.</p>
""",
)

guide_page(
    "How to Register an LLC in Miami, Florida",
    "Official state filing steps plus City of Miami and Miami-Dade County local business tax requirements.",
    "guides/register-llc-miami.html",
    f"""
<h1>How to register an LLC in Miami, Florida</h1>
<p>Start with the statewide Sunbiz filing described in
<a href="{href('guides/how-to-register-llc-florida.html')}">How to register an LLC in Florida</a>.
A state filing alone is not a City of Miami or Miami-Dade County license to operate.</p>
<h2>City of Miami business tax receipt</h2>
<p>The City of Miami states that every business needs a Business Tax Receipt (also known as an
occupational license) to operate in the city. Most businesses must finish a Certificate of Use
first and present it when applying for the receipt. The city lists exceptions that may go
directly to the business tax application, including peddlers, food trucks, and businesses that
do not have a physical location in the City of Miami but are doing business there.</p>
<p>The city's official page asks applicants to have a federal Employer Identification Number
(or a Social Security number if using a legal personal name as the business name) and any
required State of Florida licenses. Apply through the city's process at
<a href="https://www.miami.gov/Business-Licenses/Business-Licensing/Get-a-Business-Tax-Receipt-BTR">Get a Business Tax Receipt (BTR)</a>.
The city also publishes a
<a href="https://www.miami.gov/Business-Licenses/Business-Licensing/Guide-to-Opening-a-Business-in-The-City-of-Miami">Guide to Opening a Business in the City of Miami</a>.</p>
<h2>Miami-Dade County local business tax</h2>
<p>The City of Miami states that every business is also required to obtain a Miami-Dade County
Local Business Tax Receipt (formerly called an occupational license). The county Tax Collector
explains that process at
<a href="https://mdctaxcollector.gov/services/local-business-tax-receipt">Local Business Tax Receipt</a>.</p>
<p>Confirm current steps, documents and amounts with the city and county. Zoning, health,
fire and professional licenses can apply depending on the activity and the address.</p>
<p>Browse recent state filings: <a href="{href('city/miami.html')}">new businesses in Miami, FL</a>.</p>
""",
)

guide_page(
    "How to Register an LLC in Orlando, Florida",
    "Official state filing steps plus City of Orlando and Orange County business tax receipt requirements.",
    "guides/register-llc-orlando.html",
    f"""
<h1>How to register an LLC in Orlando, Florida</h1>
<p>File the LLC with the Florida Division of Corporations first. See
<a href="{href('guides/how-to-register-llc-florida.html')}">How to register an LLC in Florida</a>.</p>
<h2>City of Orlando business tax receipt</h2>
<p>The City of Orlando states that you must pay a tax to operate any business within city limits,
and that a business tax receipt is required before a business opens. The city's official page
says all businesses will be required to obtain a Certificate of Use in conjunction with a
Business Tax Receipt, and that churches require a Certificate of Use only. The city also lists
categories for which a Certificate of Use is not required, including certain state-regulated
professionals in a professional office, residential uses, government uses, temporary uses,
mobile businesses, and some congregate living facilities.</p>
<p>The city tells applicants to use its zoning check to confirm the address is inside city
limits and that the use is allowed. Materials the city lists include your Sunbiz registration,
EIN or SSN, and a state license or certification if applicable. After you apply, the city says
it will send a billing summary within 10 business days, and that the receipt and certificate of
use (if applicable) are mailed after payment.</p>
<p>Official page:
<a href="https://www.orlando.gov/Building-Development/Permits-Inspections/Other/Get-a-Permit-for-Your-Business/Get-a-Business-Tax-Receipt">Get a Business Tax Receipt - City of Orlando</a>.</p>
<p>The city states that all business tax receipts expire September 30, and that invoices are
mailed or emailed during the week of July 1.</p>
<h2>Orange County business tax receipt</h2>
<p>The City of Orlando states that all businesses must have both city and county business tax
receipts. The Orange County Tax Collector's business tax information is at
<a href="https://octaxcol.com/taxes/business-taxes/">Orange County business taxes</a>.
The city's page lists the Tax Collector's office number as 407.434.0312.</p>
<p>Browse recent state filings: <a href="{href('city/orlando.html')}">new businesses in Orlando, FL</a>.</p>
""",
)

guide_page(
    "How to Register an LLC in Tampa, Florida",
    "Official state filing steps and City of Tampa local business tax receipt information.",
    "guides/register-llc-tampa.html",
    f"""
<h1>How to register an LLC in Tampa, Florida</h1>
<p>File the LLC with the Florida Division of Corporations first. See
<a href="{href('guides/how-to-register-llc-florida.html')}">How to register an LLC in Florida</a>.</p>
<h2>City of Tampa business tax receipt</h2>
<p>The City of Tampa's Business Tax division assists businesses and property owners with
obtaining and maintaining the local Business Tax Receipts required to operate within the City of
Tampa. The division is part of Neighborhood and Community Affairs and operates under Chapter 24
of the City of Tampa Code. The city notes that Chapter 205 of the Florida Statutes authorizes
municipalities to impose and collect local business taxes.</p>
<p>Start at the official
<a href="https://www.tampa.gov/departments/business-tax">City of Tampa Business Tax</a> page.
The city also provides a
<a href="https://www.tampa.gov/service/new-business-tax-receipt-application">new Business Tax Receipt application</a>
and a way to check whether an address is inside city limits. Confirm current documents and fees
with the city before you apply.</p>
<h2>Hillsborough County</h2>
<p>If the business location is in Hillsborough County, also check the
<a href="https://www.hillstaxfl.gov/">Hillsborough County Tax Collector</a> for any county local
business tax that applies. City and county requirements can both apply, depending on the
address. Do not assume a city receipt covers the county, or the reverse, until you confirm it
with those offices.</p>
<p>Browse recent state filings: <a href="{href('city/tampa.html')}">new businesses in Tampa, FL</a>.</p>
""",
)

guide_page(
    "How to Register an LLC in Jacksonville, Florida",
    "Official state filing steps and Jacksonville/Duval County local business tax receipt requirements.",
    "guides/register-llc-jacksonville.html",
    f"""
<h1>How to register an LLC in Jacksonville, Florida</h1>
<p>File the LLC with the Florida Division of Corporations first. See
<a href="{href('guides/how-to-register-llc-florida.html')}">How to register an LLC in Florida</a>.</p>
<h2>Jacksonville / Duval County local business tax receipt</h2>
<p>The Duval County Tax Collector states that if you own or operate a business in
Jacksonville/Duval County, you must obtain a Local Business Tax Receipt (called an occupational
license before 2007). The tax is authorized by Chapter 205, Florida Statutes. The Tax Collector
says the tax applies to most businesses, including home-based and one-person operations, and
that you must obtain the receipt before starting a business if you sell goods or services to the
public, operate from home or commercial space, or are self-employed or an independent contractor.</p>
<p>Receipts are valid October 1 through September 30 each year. The official page describes
renewals beginning July 1 and delinquency penalties after September 30. Apply in person at the
Duval County Tax Collector, Yates Branch, 231 E. Forsyth St., Suite 130, Jacksonville, FL 32202,
or online through the Tax Collector's BTExpress link on
<a href="https://taxcollector.jacksonville.gov/taxes/local-business-tax">the official Local Business Tax Receipt page</a>.</p>
<p>The Tax Collector notes that businesses in Jacksonville Beach, Atlantic Beach, Neptune Beach
or the Town of Baldwin must also obtain a municipal local business tax for those cities. A
City of Jacksonville certificate of use is required for new or expanding commercial businesses,
but the Tax Collector says it is not a requirement to obtain the Local Business Tax Receipt.
Florida law (s. 559.955, F.S.) is cited there as exempting home-based businesses from the city's
certificate of use, while still requiring the local business tax receipt.</p>
<p>Browse recent state filings: <a href="{href('city/jacksonville.html')}">new businesses in Jacksonville, FL</a>.</p>
""",
)

# ---- daily archives (all stored listed dates, not limited by KEEP_DAYS) ----

by_listed: dict[str, list[dict]] = defaultdict(list)
for r in all_recs:
    by_listed[listed_on(r)].append(r)

archive_dates = sorted(by_listed.keys())  # oldest first for prev/next
archive_dates_newest = list(reversed(archive_dates))


def pretty_date(iso: str) -> str:
    return dt.date.fromisoformat(iso).strftime("%B %-d, %Y")


for i, d in enumerate(archive_dates):
    rows = sorted(by_listed[d], key=rec_sort_key, reverse=True)
    path = note(f"archive/{d}.html", d)
    prev_d = archive_dates[i - 1] if i > 0 else None
    next_d = archive_dates[i + 1] if i + 1 < len(archive_dates) else None
    pretty = pretty_date(d)
    pager_parts = [f'<a href="{href("archive/")}">All archives</a>']
    if prev_d:
        pager_parts.append(
            f'<a href="{href(f"archive/{prev_d}.html")}">Previous: {e(pretty_date(prev_d))}</a>'
        )
    if next_d:
        pager_parts.append(
            f'<a href="{href(f"archive/{next_d}.html")}">Next: {e(pretty_date(next_d))}</a>'
        )
    pager = "<nav class='pager'>" + " · ".join(pager_parts) + "</nav>"
    body = (
        f"<h1>New Florida businesses filed/listed on {e(pretty)}</h1>"
        f"<p>{len(rows)} Florida LLCs, corporations and nonprofits appeared in the Division of "
        f"Corporations daily corporate file for {e(pretty)}. Listed is that file date. Filed is "
        f"the formation file date on each record.</p>"
        + pager
        + cta()
        + table(rows)
        + pager
    )
    with open(f"{out}/{path}", "w") as fh:
        fh.write(page(
            f"New Florida businesses filed/listed on {pretty}",
            f"{len(rows)} newly listed Florida LLCs, corporations and nonprofits from the official Sunbiz daily file dated {pretty}.",
            body,
            path,
        ))

# Archive index grouped by month, newest month first
month_groups: dict[str, list[str]] = defaultdict(list)
for d in archive_dates_newest:
    month_groups[d[:7]].append(d)

month_blocks = []
for month in sorted(month_groups.keys(), reverse=True):
    label = dt.datetime.strptime(month, "%Y-%m").strftime("%B %Y")
    items = "".join(
        f"<li><a href='{href(f'archive/{d}.html')}'>{e(pretty_date(d))}</a> ({len(by_listed[d])} filings)</li>"
        for d in month_groups[month]
    )
    month_blocks.append(f"<h2>{e(label)}</h2><ul class='months'>{items}</ul>")

note("archive/", latest_listed)
if all_recs:
    intro = (
        f"<h1>Daily archives of new Florida businesses</h1>"
        f"<p>{len(all_recs)} stored filings across {len(archive_dates)} listed dates. "
        f"Every date kept in the data file has an archive page, including dates older than "
        f"the {KEEP_DAYS}-day window used on the home and city pages.</p>"
    )
else:
    intro = (
        "<h1>Daily archives of new Florida businesses</h1>"
        "<div class='notice'><p>No daily filings have been loaded yet.</p></div>"
    )
archive_index_body = intro + cta() + "".join(month_blocks)
with open(f"{out}/archive/index.html", "w") as fh:
    fh.write(page(
        "Daily archives of new Florida businesses",
        "Archive of daily Florida LLC, corporation and nonprofit filings from official Sunbiz public records, grouped by date.",
        archive_index_body,
        "archive/",
    ))

# Add recent archive dates to the homepage now that dates are known.
if archive_dates_newest:
    recent_archive_links = " · ".join(
        f"<a href='{href(f'archive/{d}.html')}'>{e(pretty_date(d))}</a> ({len(by_listed[d])})"
        for d in archive_dates_newest[:14]
    )
    home_path = f"{out}/index.html"
    home_html = open(home_path).read()
    needle = "<h2>Guides</h2>"
    insert = f"<p>{recent_archive_links}</p>\n"
    if needle in home_html:
        open(home_path, "w").write(home_html.replace(needle, insert + needle, 1))

# "Related free tools" block on the homepage only
_rel = os.path.join(os.path.dirname(os.path.abspath(__file__)), "related.html")
if os.path.exists(_rel):
    _hp = f"{out}/index.html"
    _hh = open(_hp).read()
    if "RELATED-TOOLS:START" not in _hh and "<footer>" in _hh:
        open(_hp, "w").write(_hh.replace("<footer>", open(_rel, encoding="utf-8").read().strip() + "\n<footer>", 1))

# sitemap and robots
parts = [
    "<?xml version='1.0' encoding='UTF-8'?>",
    "<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>",
]
seen_locs = set()
for path, lastmod in sitemap_entries:
    loc = abs_url(path)
    if loc in seen_locs:
        continue
    seen_locs.add(loc)
    parts.append(f"  <url><loc>{loc}</loc><lastmod>{lastmod}</lastmod></url>")
parts.append("</urlset>")
with open(f"{out}/sitemap.xml", "w") as fh:
    fh.write("\n".join(parts) + "\n")

# Copy static verification files (e.g. Google Search Console) into the site root.
for _f in Path("static").glob("*") if Path("static").is_dir() else []:
    if _f.is_file():
        shutil.copy(_f, f"{out}/{_f.name}")

with open(f"{out}/robots.txt", "w") as fh:
    fh.write(f"User-agent: *\nAllow: /\nSitemap: {abs_url('sitemap.xml')}\n")

# Public IndexNow key file (no account required).
key_path = Path("data/indexnow.key")
if key_path.exists():
    indexnow_key = key_path.read_text().strip()
    if indexnow_key:
        with open(f"{out}/{indexnow_key}.txt", "w") as fh:
            fh.write(indexnow_key + "\n")

print(
    len(recs), "recent records,",
    len(all_recs), "archived records,",
    len(by_city), "Florida cities,",
    len(archive_dates), "archive dates,",
    len(seen_locs), "sitemap URLs,",
    len(other_recs), "non-Florida-ZIP records in the recent window",
)
