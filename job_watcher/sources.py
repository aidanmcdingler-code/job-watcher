"""The employers the tool watches and how to read each applicant tracking system.

Every source is read from a public JSON API that needs no login.
Each ATS has one fetch function (returns the parsed JSON) and one
normalize function (turns that JSON into rows with the common columns).
"""

import json
import urllib.request
from datetime import datetime, timezone

USER_AGENT = "job-watcher (student project; GitHub Actions)"

# name: short id used in file names and posting_id
# employer: display name
# ats: which applicant tracking system hosts the board
# token: the board's name on that ATS
# Set "active": False to stop calling a source (for example after it blocks the tool).
# Keep it in this list so its old raw files still build into the history.
SOURCES = [
    {"name": "robinhood", "employer": "Robinhood", "ats": "greenhouse", "token": "robinhood"},
    {"name": "stripe", "employer": "Stripe", "ats": "greenhouse", "token": "stripe"},
    {"name": "coinbase", "employer": "Coinbase", "ats": "greenhouse", "token": "coinbase"},
    {"name": "affirm", "employer": "Affirm", "ats": "greenhouse", "token": "affirm"},
    {"name": "sofi", "employer": "SoFi", "ats": "greenhouse", "token": "sofi"},
    {"name": "brex", "employer": "Brex", "ats": "greenhouse", "token": "brex"},
    {"name": "chime", "employer": "Chime", "ats": "greenhouse", "token": "chime"},
    {"name": "point72", "employer": "Point72", "ats": "greenhouse", "token": "point72"},
    {"name": "janestreet", "employer": "Jane Street", "ats": "greenhouse", "token": "janestreet"},
    {"name": "carta", "employer": "Carta", "ats": "greenhouse", "token": "carta"},
    {"name": "toast", "employer": "Toast", "ats": "greenhouse", "token": "toast"},
    {"name": "gusto", "employer": "Gusto", "ats": "greenhouse", "token": "gusto"},
    {"name": "betterment", "employer": "Betterment", "ats": "greenhouse", "token": "betterment"},
    {"name": "palantir", "employer": "Palantir", "ats": "lever", "token": "palantir"},
    {"name": "ramp", "employer": "Ramp", "ats": "ashby", "token": "ramp"},
    {"name": "plaid", "employer": "Plaid", "ats": "ashby", "token": "plaid"},
]

URLS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{token}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{token}",
}


def fetch(source, timeout=60):
    """Call the source's job board and return the parsed JSON."""
    url = URLS[source["ats"]].format(token=source["token"])
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _date_from_iso(value):
    """'2026-11-03T14:05:00-05:00' -> '2026-11-03' in UTC. Empty if missing."""
    if not value:
        return ""
    text = str(value).replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d")


def _date_from_ms(value):
    """Milliseconds since 1970 -> UTC date. Empty if missing."""
    if value in (None, ""):
        return ""
    return datetime.fromtimestamp(int(value) / 1000, tz=timezone.utc).strftime("%Y-%m-%d")


def _row(source, source_id, title, location, department, posted_date, url):
    return {
        "posting_id": f"{source['name']}:{source_id}",
        "source": source["name"],
        "source_id": str(source_id),
        "employer": source["employer"],
        "title": (title or "").strip(),
        "location": (location or "").strip(),
        "department": (department or "").strip(),
        "posted_date": posted_date or "",
        "url": url or "",
    }


def normalize_greenhouse(source, data):
    rows = []
    for job in data.get("jobs", []):
        depts = job.get("departments") or []
        dept = ", ".join(d.get("name", "") for d in depts if d.get("name"))
        loc = (job.get("location") or {}).get("name", "")
        posted = _date_from_iso(job.get("first_published"))
        rows.append(_row(source, job["id"], job.get("title"), loc, dept, posted, job.get("absolute_url")))
    return rows


def normalize_lever(source, data):
    rows = []
    for job in data:
        cats = job.get("categories") or {}
        dept = cats.get("department") or cats.get("team") or ""
        posted = _date_from_ms(job.get("createdAt"))
        rows.append(_row(source, job["id"], job.get("text"), cats.get("location", ""), dept, posted, job.get("hostedUrl")))
    return rows


def normalize_ashby(source, data):
    rows = []
    for job in data.get("jobs", []):
        dept = job.get("department") or job.get("team") or ""
        posted = _date_from_iso(job.get("publishedAt"))
        rows.append(_row(source, job["id"], job.get("title"), job.get("location", ""), dept, posted, job.get("jobUrl")))
    return rows


NORMALIZERS = {
    "greenhouse": normalize_greenhouse,
    "lever": normalize_lever,
    "ashby": normalize_ashby,
}


def normalize(source, data):
    """Convert one raw response into common-column rows, one per posting (deduplicated by ID)."""
    rows = NORMALIZERS[source["ats"]](source, data)
    seen = {}
    for r in rows:
        seen.setdefault(r["posting_id"], r)
    return list(seen.values())


def active_sources():
    """Sources the daily run calls."""
    return [s for s in SOURCES if s.get("active", True)]


def source_by_name(name):
    for s in SOURCES:
        if s["name"] == name:
            return s
    raise KeyError(name)
