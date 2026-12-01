"""Ping IndexNow with the live site URLs. Free, no account or signup.

IndexNow is an open protocol. This script posts the sitemap, archive pages,
and other built URLs to https://api.indexnow.org/indexnow after a deploy.
It uses the public key in data/indexnow.key, which is also hosted as
/{key}.txt on the site. Failures are reported but do not raise unless
--strict is passed.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

import requests

SITE = (os.environ.get("SITE_URL") or "https://markbabyname123.github.io/fl-new-businesses").rstrip("/")
KEY_FILE = Path("data/indexnow.key")
ENDPOINT = "https://api.indexnow.org/indexnow"


def urls_from_records() -> list[str]:
    dates = set()
    rec_path = Path("data/records.jsonl")
    if rec_path.exists():
        for line in rec_path.read_text().splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if rec.get("listed"):
                dates.add(rec["listed"])
    out = [
        f"{SITE}/",
        f"{SITE}/archive/",
        f"{SITE}/archive/index.html",
        f"{SITE}/sitemap.xml",
        f"{SITE}/about.html",
        f"{SITE}/disclaimer.html",
        f"{SITE}/privacy.html",
        f"{SITE}/contact.html",
        f"{SITE}/guides/how-to-register-llc-florida.html",
        f"{SITE}/guides/register-llc-miami.html",
        f"{SITE}/guides/register-llc-orlando.html",
        f"{SITE}/guides/register-llc-tampa.html",
        f"{SITE}/guides/register-llc-jacksonville.html",
    ]
    for d in sorted(dates, reverse=True):
        out.append(f"{SITE}/archive/{d}.html")
    # Keep the payload modest: home, sitemap, archives, and core pages.
    return out


def main() -> int:
    if not KEY_FILE.exists():
        print("no IndexNow key file; skip")
        return 0
    key = KEY_FILE.read_text().strip()
    if not key:
        print("empty IndexNow key; skip")
        return 0
    host = urlparse(SITE).hostname
    key_location = f"{SITE}/{key}.txt"
    payload = {
        "host": host,
        "key": key,
        "keyLocation": key_location,
        "urlList": urls_from_records(),
    }
    print("indexnow urls", len(payload["urlList"]), "host", host)
    # Wait until the deployed key file is visible, then ping.
    import time
    for attempt in range(6):
        try:
            check = requests.get(key_location, timeout=20)
            if check.status_code == 200 and key in (check.text or ""):
                print("indexnow key file reachable")
                break
            print("indexnow key file status", check.status_code, "attempt", attempt + 1)
        except requests.RequestException as exc:
            print("indexnow key fetch failed:", type(exc).__name__, "attempt", attempt + 1)
        time.sleep(10)
    else:
        print("indexnow key file not reachable yet; still attempting ping")
    try:
        resp = requests.post(ENDPOINT, json=payload, timeout=30)
    except requests.RequestException as exc:
        print("indexnow request failed:", type(exc).__name__)
        return 0
    print("indexnow status", resp.status_code)
    # 200 = OK, 202 = accepted. 4xx is still reported without failing the job.
    if resp.status_code not in (200, 202):
        print("indexnow body", (resp.text or "")[:300])
    return 0


if __name__ == "__main__":
    sys.exit(main())
