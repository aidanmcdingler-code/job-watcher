"""Build data/history.csv and data/status.json from the raw files alone.

Run:  python -m job_watcher.build

The history depends only on data/raw/<date>/<source>.json.gz, so running
this again gives the same file, and a change to a rule (for example the
title rule) applies to every day of the history.
"""

import csv
import gzip
import json
import os
from datetime import datetime, timezone

from .rules import in_role
from .sources import normalize, source_by_name

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
RAW = os.path.join(DATA, "raw")
RUNS = os.path.join(DATA, "runs")
HISTORY = os.path.join(DATA, "history.csv")
STATUS = os.path.join(DATA, "status.json")

COLUMNS = [
    "posting_id", "source", "source_id", "employer", "title", "location",
    "department", "posted_date", "url", "in_role", "first_run",
    "first_seen", "last_seen", "status", "removed_date",
]


def raw_dates(raw_dir=RAW):
    """Dates (YYYY-MM-DD) that have at least one raw file, oldest first."""
    if not os.path.isdir(raw_dir):
        return []
    out = []
    for d in os.listdir(raw_dir):
        path = os.path.join(raw_dir, d)
        if os.path.isdir(path) and any(f.endswith(".json.gz") for f in os.listdir(path)):
            out.append(d)
    return sorted(out)


def load_raw(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def update_history(history, date, source_name, rows, is_first_file):
    """Apply one source's listing for one day to the history (a dict keyed by posting_id).

    rows: postings in common columns that the source listed that day.
    is_first_file: True when this is the earliest raw file for the source.
    """
    listed = set()
    for r in rows:
        pid = r["posting_id"]
        listed.add(pid)
        rec = history.get(pid)
        if rec is None:
            rec = dict(r)
            rec["first_run"] = is_first_file
            rec["first_seen"] = date
            rec["status"] = "open"
            rec["removed_date"] = ""
            history[pid] = rec
        else:
            # Keep the latest details the board shows, but never change first_seen or first_run.
            for k in ("employer", "title", "location", "department", "posted_date", "url"):
                rec[k] = r[k]
            if rec["status"] == "removed":
                rec["status"] = "open"
                rec["removed_date"] = ""
        rec["last_seen"] = date
    # Open postings from this source that it no longer lists are removed today.
    for pid, rec in history.items():
        if rec["source"] == source_name and rec["status"] == "open" and pid not in listed:
            rec["status"] = "removed"
            rec["removed_date"] = date


def build_history(raw_dir=RAW):
    """Replay every raw file, day by day, and return the history rows sorted by posting_id."""
    history = {}
    first_file_date = {}
    for date in raw_dates(raw_dir):
        day_dir = os.path.join(raw_dir, date)
        for fname in sorted(os.listdir(day_dir)):
            if not fname.endswith(".json.gz"):
                continue
            name = fname[: -len(".json.gz")]
            source = source_by_name(name)
            first_file_date.setdefault(name, date)
            rows = normalize(source, load_raw(os.path.join(day_dir, fname)))
            update_history(history, date, name, rows, first_file_date[name] == date)
    out = []
    for pid in sorted(history):
        rec = dict(history[pid])
        rec["in_role"] = in_role(rec["title"])
        out.append(rec)
    return out


def _fmt(value):
    if value is True:
        return "true"
    if value is False:
        return "false"
    return value


def write_history(rows, path=HISTORY):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({c: _fmt(r.get(c, "")) for c in COLUMNS})


def build_status(rows, run_results, run_time, dates, run_date=None):
    """Describe the latest run.

    run_results: list of {name, ok, count} for the latest run.
    run_date: the UTC date of the latest run. new_today and removed_today count that
    date only, so they are 0 when the run got no raw files.
    """
    if run_date is None:
        run_date = dates[-1] if dates else ""
    return {
        "run_time": run_time,
        "first_run_date": dates[0] if dates else "",
        "days_with_success": len(dates),
        "open": sum(1 for r in rows if r["status"] == "open"),
        "new_today": sum(1 for r in rows if r["first_seen"] == run_date and not r["first_run"]),
        "removed_today": sum(1 for r in rows if r["removed_date"] == run_date),
        "sources": run_results,
    }


def latest_run(runs_dir=RUNS):
    """The record the latest run wrote to data/runs/<date>.json (date, run_time, sources)."""
    if not os.path.isdir(runs_dir):
        return None
    files = sorted(f for f in os.listdir(runs_dir) if f.endswith(".json"))
    if not files:
        return None
    with open(os.path.join(runs_dir, files[-1]), encoding="utf-8") as f:
        return json.load(f)


def main():
    rows = build_history()
    write_history(rows)
    dates = raw_dates()
    run = latest_run()
    if run:
        status = build_status(rows, run["sources"], run["run_time"], dates, run["date"])
    else:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        status = build_status(rows, [], now, dates)
    with open(STATUS, "w", encoding="utf-8", newline="\n") as f:
        json.dump(status, f, indent=2)
        f.write("\n")
    print(f"history: {len(rows)} postings, {status['open']} open, "
          f"{status['new_today']} new today, {status['removed_today']} removed today")
    return rows, status


if __name__ == "__main__":
    main()
