"""First-seen, last-seen, removed, and reopen logic, and rebuilding from raw files."""

import gzip
import json

from job_watcher.build import build_history, build_status, update_history


def row(source, sid, title="Financial Analyst"):
    return {"posting_id": f"{source}:{sid}", "source": source, "source_id": str(sid),
            "employer": source.title(), "title": title, "location": "NY", "department": "",
            "posted_date": "", "url": f"https://example.com/{sid}"}


def test_first_seen_and_first_run():
    h = {}
    update_history(h, "2026-12-01", "stripe", [row("stripe", 1)], True)
    update_history(h, "2026-12-02", "stripe", [row("stripe", 1), row("stripe", 2)], False)
    assert h["stripe:1"]["first_seen"] == "2026-12-01"
    assert h["stripe:1"]["first_run"] is True
    assert h["stripe:2"]["first_seen"] == "2026-12-02"
    assert h["stripe:2"]["first_run"] is False
    assert h["stripe:1"]["last_seen"] == "2026-12-02"


def test_removed_when_no_longer_listed():
    h = {}
    update_history(h, "2026-12-01", "stripe", [row("stripe", 1), row("stripe", 2)], True)
    update_history(h, "2026-12-02", "stripe", [row("stripe", 1)], False)
    assert h["stripe:2"]["status"] == "removed"
    assert h["stripe:2"]["removed_date"] == "2026-12-02"
    assert h["stripe:2"]["last_seen"] == "2026-12-01"
    assert h["stripe:1"]["status"] == "open"


def test_other_sources_are_not_removed():
    h = {}
    update_history(h, "2026-12-01", "stripe", [row("stripe", 1)], True)
    update_history(h, "2026-12-01", "ramp", [row("ramp", "a")], True)
    update_history(h, "2026-12-02", "stripe", [row("stripe", 1)], False)
    # ramp had no raw file on 12-02 (it failed), so its posting stays open.
    assert h["ramp:a"]["status"] == "open"
    assert h["ramp:a"]["removed_date"] == ""


def test_reopen_clears_removed_date_and_keeps_first_seen():
    h = {}
    update_history(h, "2026-12-01", "stripe", [row("stripe", 1)], True)
    update_history(h, "2026-12-02", "stripe", [], False)
    assert h["stripe:1"]["status"] == "removed"
    update_history(h, "2026-12-03", "stripe", [row("stripe", 1)], False)
    assert h["stripe:1"]["status"] == "open"
    assert h["stripe:1"]["removed_date"] == ""
    assert h["stripe:1"]["first_seen"] == "2026-12-01"
    assert h["stripe:1"]["last_seen"] == "2026-12-03"


def write_raw(raw_dir, date, name, data):
    d = raw_dir / date
    d.mkdir(parents=True, exist_ok=True)
    with gzip.open(d / f"{name}.json.gz", "wt", encoding="utf-8") as f:
        json.dump(data, f)


def gh(*ids):
    return {"jobs": [{"id": i, "title": "Financial Analyst" if i == 1 else "Engineer",
                      "absolute_url": f"https://example.com/{i}", "location": {"name": "NY"}} for i in ids]}


def test_build_from_raw_files_is_repeatable_and_sorted(tmp_path):
    write_raw(tmp_path, "2026-12-01", "stripe", gh(3, 1))
    write_raw(tmp_path, "2026-12-01", "sofi", gh(9))
    write_raw(tmp_path, "2026-12-02", "stripe", gh(1, 2))
    write_raw(tmp_path, "2026-12-02", "sofi", gh(9))
    first = build_history(tmp_path)
    assert first == build_history(tmp_path)
    ids = [r["posting_id"] for r in first]
    assert ids == sorted(ids)
    by_id = {r["posting_id"]: r for r in first}
    assert by_id["stripe:1"]["in_role"] is True
    assert by_id["stripe:2"]["in_role"] is False
    assert by_id["stripe:3"]["status"] == "removed"
    assert by_id["stripe:3"]["removed_date"] == "2026-12-02"
    assert by_id["stripe:2"]["first_run"] is False

    status = build_status(first, [], "2026-12-02T13:00:00Z", ["2026-12-01", "2026-12-02"])
    assert status["first_run_date"] == "2026-12-01"
    assert status["days_with_success"] == 2
    assert status["open"] == 3
    assert status["new_today"] == 1
    assert status["removed_today"] == 1


def test_source_first_file_sets_first_run(tmp_path):
    # sofi only starts on 12-02, so its postings that day are first-run postings.
    write_raw(tmp_path, "2026-12-01", "stripe", gh(1))
    write_raw(tmp_path, "2026-12-02", "stripe", gh(1))
    write_raw(tmp_path, "2026-12-02", "sofi", gh(5))
    by_id = {r["posting_id"]: r for r in build_history(tmp_path)}
    assert by_id["sofi:5"]["first_run"] is True
    assert by_id["sofi:5"]["first_seen"] == "2026-12-02"


def test_status_counts_only_the_run_date():
    rows = [
        {"status": "open", "first_seen": "2026-12-02", "first_run": False, "removed_date": ""},
        {"status": "removed", "first_seen": "2026-12-01", "first_run": True, "removed_date": "2026-12-02"},
    ]
    # The 12-03 run got no raw files: nothing is new or removed that day.
    s = build_status(rows, [{"name": "stripe", "ok": False, "count": 0}],
                     "2026-12-03T13:00:00Z", ["2026-12-01", "2026-12-02"], "2026-12-03")
    assert s["new_today"] == 0 and s["removed_today"] == 0
    assert s["run_time"] == "2026-12-03T13:00:00Z"
    assert s["days_with_success"] == 2
    assert s["sources"][0]["ok"] is False
