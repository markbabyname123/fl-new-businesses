# Florida New Business Directory

Free, auto-updating static site of recently added Florida LLCs, corporations and nonprofits, built from the Florida Division of Corporations public daily corporate files. Hosted on GitHub Pages at no cost.

Live site (after the first successful workflow run): https://markbabyname123.github.io/fl-new-businesses/

## What it publishes

Entity name, type, status, the date the record appeared in the state's daily file, the formation file date, city, state and ZIP. It does not publish registered-agent or officer names, street addresses or phone numbers from the file.

## Official data source

- Data downloads: https://dos.fl.gov/sunbiz/other-services/data-downloads/
- Daily files: https://dos.fl.gov/sunbiz/other-services/data-downloads/daily-data/ (`doc/cor`, `yyyymmddc.txt`)
- Field layout: https://dos.sunbiz.org/data-definitions/cor.html (Corporate Data File, 1,440 characters)

The Division posts a public login for its file server on those pages. Prefer environment variables `SUNBIZ_USER` and `SUNBIZ_PASS` if you override them. Files are generated on state work days only.

## Site variables

Repository variables (Settings > Secrets and variables > Actions > Variables):

- `SITE_URL` - the public site address, including the GitHub Pages project path
- `LEAD_URL` - contact link for the lead-list banner (`mailto:daniel@drvstaffing.com`)

## Local commands

```
python -m venv .venv && .venv/bin/pip install -r requirements.txt
python scripts/fetch_sunbiz.py
SITE_URL=https://markbabyname123.github.io/fl-new-businesses LEAD_URL=mailto:daniel@drvstaffing.com python scripts/build_site.py
```

`scripts/make_sample.py` writes clearly labeled SAMPLE rows for layout testing only. Do not publish sample rows as real filings.

## Archives and sitemap

Every listed date stored in `data/records.jsonl` has an archive page at `archive/YYYY-MM-DD.html`, plus an index at `archive/`. Home and city lists stay on a 120-day window. The sitemap at `https://markbabyname123.github.io/fl-new-businesses/sitemap.xml` includes every archive, city, guide and static page with a `lastmod` date. After each deploy the workflow pings IndexNow (free, no account) so participating engines can be notified of new or updated URLs. This project does not submit the sitemap to Google Search Console.

## Legal notes

This project is not affiliated with the State of Florida or the Division of Corporations. The Division offers the downloads for informational purposes, as is. Anyone using public records to contact businesses should review Florida and federal solicitation, telemarketing, email and texting rules before outreach. This repository does not submit a sitemap to Google Search Console; the sitemap URL is `/sitemap.xml` on the live site.
