"""Download recent daily corporate filing files from Florida Sunbiz and
append parsed records to data/records.jsonl.

Official source (verify if anything here drifts):
  https://dos.fl.gov/sunbiz/other-services/data-downloads/
  https://dos.fl.gov/sunbiz/other-services/data-downloads/daily-data/
  https://dos.sunbiz.org/data-definitions/cor.html

The Division publishes a public SFTP/HTTPS login on those pages. This script
prefers the values from SUNBIZ_USER / SUNBIZ_PASS if set; otherwise it uses
the publicly posted credentials. Do not log those values.

Only entity-level fields are stored (name, type, status, filing date, city,
ZIP, state). Registered-agent and officer names, addresses, and phone numbers
are not saved or published.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import tempfile
from typing import Iterable, Optional

HOST = "sftp.floridados.gov"
HTTPS_BASE = "https://sftp.floridados.gov"
# After login the official docs place you in the public directory, then
# doc > cor, files named yyyymmddc.txt. Absolute path is /Public/doc/cor/.
REMOTE_DIR = "/Public/doc/cor"
REMOTE_DIR_FALLBACKS = ("/Public/doc/cor", "doc/cor", "/doc/cor")
OUT = "data/records.jsonl"
DAYS_BACK = int(os.environ.get("DAYS_BACK", "10"))
RECORD_LEN = 1440

# Official filing-type codes (Corporate File Definitions, field 4).
TYPES = {
    "FLAL": "LLC",
    "DOMP": "Corporation",
    "DOMNP": "Nonprofit",
    "FORL": "Foreign LLC",
    "FORP": "Foreign Corporation",
    "FORNP": "Foreign Nonprofit",
}


def _creds() -> tuple[str, str]:
    user = os.environ.get("SUNBIZ_USER", "Public")
    # Default is the public password posted on the Division's Data Downloads page.
    password = os.environ.get("SUNBIZ_PASS", "PubAccess1845!")
    return user, password


def field(line: str, start: int, length: int) -> str:
    """Slice a 1-based official start position and length; trim whitespace."""
    a = start - 1
    return line[a : a + length].strip()


def parse(line: str, listed: str) -> Optional[dict]:
    line = line.rstrip("\r\n")
    if len(line) != RECORD_LEN:
        return None
    status = field(line, 205, 1)
    ftype = field(line, 206, 15)
    if status != "A" or ftype not in TYPES:
        return None
    raw_date = field(line, 473, 8)
    try:
        filed = dt.datetime.strptime(raw_date, "%m%d%Y").strftime("%Y-%m-%d")
    except ValueError:
        return None
    city = field(line, 305, 28).title()
    if not city:
        return None
    return {
        "id": field(line, 1, 12),
        "name": field(line, 13, 192),
        "type": TYPES[ftype],
        "status": "Active",
        "filed": filed,
        "listed": listed,
        "city": city,
        "zip": field(line, 335, 10)[:5],
        "state": field(line, 333, 2),
    }


def _candidate_dates() -> list[tuple[str, str]]:
    today = dt.date.today()
    out = []
    for i in range(DAYS_BACK):
        d = today - dt.timedelta(days=i)
        stamp = d.strftime("%Y%m%d")
        out.append((stamp, d.isoformat()))
    return out


def _parse_file(path: str, listed: str) -> list[dict]:
    rows = []
    with open(path, encoding="latin-1") as fh:
        for raw in fh:
            rec = parse(raw, listed)
            if rec:
                rows.append(rec)
    return rows


def fetch_via_sftp(dest_dir: str, stamps: Iterable[str]) -> dict[str, str]:
    import paramiko

    user, password = _creds()
    saved: dict[str, str] = {}
    transport = paramiko.Transport((HOST, 22))
    try:
        transport.connect(username=user, password=password)
        sftp = paramiko.SFTPClient.from_transport(transport)
        try:
            for stamp in stamps:
                filename = f"{stamp}c.txt"
                local = os.path.join(dest_dir, filename)
                last_err = None
                for folder in REMOTE_DIR_FALLBACKS:
                    remote = f"{folder.rstrip('/')}/{filename}"
                    try:
                        sftp.get(remote, local)
                        saved[stamp] = local
                        print("sftp downloaded", remote)
                        last_err = None
                        break
                    except IOError as exc:
                        last_err = exc
                if last_err and stamp not in saved:
                    print("sftp missing", filename)
        finally:
            sftp.close()
    finally:
        transport.close()
    return saved


def fetch_via_https(dest_dir: str, stamps: Iterable[str]) -> dict[str, str]:
    import requests
    from requests.auth import HTTPBasicAuth

    user, password = _creds()
    session = requests.Session()
    session.headers["User-Agent"] = "FloridaNewBusinessDirectory/1.0"
    session.auth = HTTPBasicAuth(user, password)
    saved: dict[str, str] = {}
    for stamp in stamps:
        filename = f"{stamp}c.txt"
        url = f"{HTTPS_BASE}{REMOTE_DIR}/{filename}"
        local = os.path.join(dest_dir, filename)
        try:
            resp = session.get(url, timeout=120, stream=True)
        except requests.RequestException as exc:
            print("https error", filename, type(exc).__name__)
            continue
        if resp.status_code == 404:
            print("https missing", filename)
            resp.close()
            continue
        if resp.status_code != 200:
            detail = ""
            try:
                detail = (resp.text or "").replace("\n", " ")[:180]
            except Exception:
                detail = ""
            print("https status", resp.status_code, filename, detail)
            resp.close()
            continue
        ctype = (resp.headers.get("content-type") or "").lower()
        # Guard against an HTML login page being saved as data.
        first = b""
        with open(local, "wb") as fh:
            for chunk in resp.iter_content(1 << 16):
                if not first:
                    first = chunk[:80]
                    if b"<!DOCTYPE html>" in first or b"<html" in first.lower():
                        break
                fh.write(chunk)
        resp.close()
        if b"<!DOCTYPE html>" in first or b"<html" in first.lower():
            if os.path.exists(local):
                os.remove(local)
            print("https got html instead of data", filename)
            continue
        if not os.path.exists(local) or os.path.getsize(local) < 100:
            print("https empty", filename)
            continue
        saved[stamp] = local
        print("https downloaded", filename, os.path.getsize(local), "bytes")
    return saved


def load_seen(path: str) -> tuple[set[str], list[dict]]:
    seen: set[str] = set()
    rows: list[dict] = []
    if not os.path.exists(path):
        return seen, rows
    with open(path) as fh:
        for line in fh:
            if not line.strip():
                continue
            rec = json.loads(line)
            seen.add(rec["id"])
            rows.append(rec)
    return seen, rows


def main() -> int:
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    date_pairs = _candidate_dates()
    stamps = [stamp for stamp, _ in date_pairs]
    listed_by = {stamp: iso for stamp, iso in date_pairs}

    saved: dict[str, str] = {}
    errors: list[str] = []
    with tempfile.TemporaryDirectory(prefix="sunbiz-") as tmp:
        try:
            saved = fetch_via_sftp(tmp, stamps)
        except Exception as exc:
            errors.append(f"sftp failed: {type(exc).__name__}: {exc}")
            print("sftp failed:", type(exc).__name__, exc, file=sys.stderr)

        missing = [s for s in stamps if s not in saved]
        if missing:
            try:
                saved.update(fetch_via_https(tmp, missing))
            except Exception as exc:
                errors.append(f"https failed: {type(exc).__name__}")
                print("https failed:", type(exc).__name__, file=sys.stderr)

        if not saved:
            print("no daily files downloaded")
            if errors:
                print("transport errors:", "; ".join(errors))
            # Weekends, holidays, and a temporarily unavailable Sunbiz feed
            # can all yield no files. Keep the records already on disk and
            # let the site rebuild from them. Never replace them with nothing.
            existing_count = 0
            if os.path.exists(OUT):
                with open(OUT) as fh:
                    existing_count = sum(1 for line in fh if line.strip())
            if existing_count:
                print(
                    "preserving",
                    existing_count,
                    "existing records; not publishing empty data",
                )
                return 0
            print("no existing records to preserve")
            return 1

        seen, existing = load_seen(OUT)
        new_rows: list[dict] = []
        for stamp, path in saved.items():
            listed = listed_by[stamp]
            parsed = _parse_file(path, listed)
            print("parsed", stamp, len(parsed), "in-scope records")
            for rec in parsed:
                if rec["id"] not in seen:
                    seen.add(rec["id"])
                    new_rows.append(rec)

        # Keep every listed date so archive pages can be rebuilt in full.
        all_rows = existing + new_rows
        os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
        with open(OUT, "w") as fh:
            for rec in all_rows:
                fh.write(json.dumps(rec, ensure_ascii=True) + "\n")
        print("added", len(new_rows), "total", len(all_rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
