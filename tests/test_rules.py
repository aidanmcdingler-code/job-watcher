"""The title rule."""

import pytest

from job_watcher.rules import in_role


@pytest.mark.parametrize("title", [
    "Financial Analyst",
    "Senior Financial Analyst, FP&A",
    "Finance Analyst - Revenue",
    "Strategic Finance Analyst",
    "Finance & Strategy Analyst, Product",
    "Financial Analysts - Rotational Program",
])
def test_in_role(title):
    assert in_role(title)


@pytest.mark.parametrize("title", [
    "Software Engineer",
    "Data Analyst",
    "Treasury Analyst",
    "Credit Analyst II",
    "Investment Banking Analyst",
    "FP&A Associate",
    "Financial Planning Specialist",
    "Finance Manager",
    "Director, FP&A",
    "Manager, Financial Planning",
    "Head of FP&A",
    "Accounts Receivable Operations Analyst",
    "Lead Analyst, Financial Crimes",
    "Sr. Systems Analyst, Finance, Enterprise Apps",
    "Financial Services Strategic Sourcing Analyst",
    "Fraud Analyst, Credit Cards",
    "",
    None,
])
def test_not_in_role(title):
    assert not in_role(title)
