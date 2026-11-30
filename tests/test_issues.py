"""The daily issue lists every new and removed posting with its link."""

from job_watcher.issues import chunk, report_lines


def rec(i, **kw):
    base = {"employer": "Stripe", "title": f"Job {i}", "url": f"https://example.com/{i}",
            "in_role": False, "first_seen": "2026-12-01", "first_run": False, "removed_date": ""}
    base.update(kw)
    return base


def test_report_lists_new_and_removed_with_links():
    rows = [rec(1, first_seen="2026-12-02"),
            rec(2, first_seen="2026-12-02", first_run=True),  # first-run postings are not "new"
            rec(3, removed_date="2026-12-02")]
    text = "\n".join(report_lines("2026-12-02", rows))
    assert "## New postings (1)" in text and "(https://example.com/1)" in text
    assert "https://example.com/2" not in text
    assert "## Removed postings (1)" in text and "(https://example.com/3)" in text


def test_empty_day_still_has_a_report():
    text = "\n".join(report_lines("2026-12-02", []))
    assert "## New postings (0)" in text and "_None._" in text


def test_long_report_is_split_without_losing_lines():
    lines = [f"- line {i} " + "x" * 100 for i in range(2000)]
    parts = chunk(lines, limit=60000)
    assert len(parts) > 1
    assert all(len(p) <= 60000 for p in parts)
    assert "\n".join(parts).split("\n") == lines
