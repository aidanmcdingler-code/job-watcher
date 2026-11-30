"""Conversion of each source to the common columns."""

import pytest

from job_watcher.sources import SOURCES, normalize, source_by_name

COMMON = {"posting_id", "source", "source_id", "employer", "title", "location",
          "department", "posted_date", "url"}

GREENHOUSE = {"jobs": [{
    "id": 123, "title": " Financial Analyst ", "absolute_url": "https://example.com/gh/123",
    "location": {"name": "New York, NY"}, "first_published": "2026-11-03T14:05:00-05:00",
    "departments": [{"name": "Finance"}, {"name": "FP&A"}],
}, {
    "id": 124, "title": "Engineer", "absolute_url": "https://example.com/gh/124",
    "location": {"name": "Remote"}, "departments": [],
}]}

LEVER = [{
    "id": "abc-1", "text": "Strategic Finance Analyst", "hostedUrl": "https://jobs.lever.co/x/abc-1",
    "createdAt": 1764547200000, "categories": {"location": "Denver, CO", "team": "Finance"},
}]

ASHBY = {"jobs": [{
    "id": "u-1", "title": "Credit Analyst", "location": "San Francisco, CA", "department": "Risk",
    "jobUrl": "https://jobs.ashbyhq.com/x/u-1", "publishedAt": "2026-10-01T08:00:00.000+00:00",
    "isListed": True,
}, {
    "id": "u-2", "title": "Hidden role", "location": "", "jobUrl": "https://jobs.ashbyhq.com/x/u-2",
    "isListed": False,
}]}


def test_greenhouse_conversion():
    rows = normalize(source_by_name("stripe"), GREENHOUSE)
    assert len(rows) == 2
    r = rows[0]
    assert set(r) == COMMON
    assert r["posting_id"] == "stripe:123"
    assert r["source_id"] == "123"
    assert r["employer"] == "Stripe"
    assert r["title"] == "Financial Analyst"
    assert r["location"] == "New York, NY"
    assert r["department"] == "Finance, FP&A"
    assert r["posted_date"] == "2026-11-03"  # converted to a UTC date
    assert r["url"] == "https://example.com/gh/123"
    # A missing field is left empty.
    assert rows[1]["posted_date"] == "" and rows[1]["department"] == ""


def test_lever_conversion():
    r = normalize(source_by_name("palantir"), LEVER)[0]
    assert set(r) == COMMON
    assert r["posting_id"] == "palantir:abc-1"
    assert r["title"] == "Strategic Finance Analyst"
    assert r["location"] == "Denver, CO"
    assert r["department"] == "Finance"
    assert r["posted_date"] == "2025-12-01"
    assert r["url"] == "https://jobs.lever.co/x/abc-1"


def test_ashby_conversion_keeps_every_posting():
    rows = normalize(source_by_name("ramp"), ASHBY)
    assert [r["posting_id"] for r in rows] == ["ramp:u-1", "ramp:u-2"]
    r = rows[0]
    assert set(r) == COMMON
    assert r["department"] == "Risk"
    assert r["posted_date"] == "2026-10-01"


def test_duplicate_ids_are_kept_once():
    data = {"jobs": GREENHOUSE["jobs"] + GREENHOUSE["jobs"][:1]}
    assert len(normalize(source_by_name("stripe"), data)) == 2


def test_at_least_15_sources_with_unique_names():
    names = [s["name"] for s in SOURCES]
    assert len(names) >= 15
    assert len(set(names)) == len(names)


SAMPLE_BY_ATS = {"greenhouse": GREENHOUSE, "lever": LEVER, "ashby": ASHBY}
EXPECTED_FIRST = {
    "greenhouse": {"source_id": "123", "title": "Financial Analyst", "location": "New York, NY",
                   "department": "Finance, FP&A", "posted_date": "2026-11-03", "url": "https://example.com/gh/123"},
    "lever": {"source_id": "abc-1", "title": "Strategic Finance Analyst", "location": "Denver, CO",
              "department": "Finance", "posted_date": "2025-12-01", "url": "https://jobs.lever.co/x/abc-1"},
    "ashby": {"source_id": "u-1", "title": "Credit Analyst", "location": "San Francisco, CA",
              "department": "Risk", "posted_date": "2026-10-01", "url": "https://jobs.ashbyhq.com/x/u-1"},
}


@pytest.mark.parametrize("source", SOURCES, ids=[s["name"] for s in SOURCES])
def test_each_source_converts_to_common_columns(source):
    """Every watched source, read with its own ATS format, gives the common columns."""
    rows = normalize(source, SAMPLE_BY_ATS[source["ats"]])
    assert rows, f"{source['name']} produced no rows"
    for r in rows:
        assert set(r) == COMMON
        assert r["source"] == source["name"]
        assert r["employer"] == source["employer"]
        assert r["posting_id"] == f"{source['name']}:{r['source_id']}"
    first = rows[0]
    for key, value in EXPECTED_FIRST[source["ats"]].items():
        assert first[key] == value
