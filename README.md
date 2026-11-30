# Job Watcher

[![Tests](https://github.com/aidanmcdingler-code/job-watcher/actions/workflows/tests.yml/badge.svg)](https://github.com/aidanmcdingler-code/job-watcher/actions/workflows/tests.yml)
[![Daily run](https://github.com/aidanmcdingler-code/job-watcher/actions/workflows/daily.yml/badge.svg)](https://github.com/aidanmcdingler-code/job-watcher/actions/workflows/daily.yml)

A tool that watches the job market for **financial analyst** roles. Every day, GitHub Actions
calls the job boards of 16 employers, saves what they return, compares it with the day before,
records what is new and what is gone, opens a GitHub Issue with the changes, and publishes the
result to a website.

- **Live site:** https://aidanmcdingler-code.github.io/job-watcher/
- **Author:** Aidan Dingler, Financial Data Analytics

## How it works

1. `python -m job_watcher.run` (run daily by `.github/workflows/daily.yml`) calls every source and
   saves each response, gzip-compressed, to `data/raw/<date>/<source>.json.gz`. A source that fails
   writes no raw file that day; the run keeps going, and every source's result (ok or failed, and the
   posting count) is recorded in `data/runs/<date>.json`.
2. It rebuilds `data/history.csv` from the raw files alone, then writes `data/status.json`.
3. It opens a GitHub Issue titled with the UTC date listing the new and removed postings, each with
   a link, and closes the previous day's issue. The issue is opened every day, even with no changes.
4. The workflow commits the raw files, run record, history, and status file.

A second run on the same UTC day replaces that day's raw files, rebuilds the history, and updates
that day's issue, so each day counts once. The workflow is scheduled twice a day (13:17 and 21:43 UTC)
so that a skipped scheduled run is covered, and it can also be started by hand.

### Rebuild the history from the raw files

```bash
python -m job_watcher.build
```

This replays every raw file, day by day, and rewrites `data/history.csv` and `data/status.json`.
Running it again produces the same files, and a change to a rule (such as the title rule) applies to
every day of the history.

### Run the tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## Sources

Every source is read from the public JSON API of the applicant tracking system (ATS) that hosts the
employer's job board. No login is needed and no HTML is read.

| Source | Employer | ATS | JSON endpoint |
|---|---|---|---|
| robinhood | Robinhood | Greenhouse | `https://boards-api.greenhouse.io/v1/boards/robinhood/jobs?content=true` |
| stripe | Stripe | Greenhouse | `https://boards-api.greenhouse.io/v1/boards/stripe/jobs?content=true` |
| coinbase | Coinbase | Greenhouse | `https://boards-api.greenhouse.io/v1/boards/coinbase/jobs?content=true` |
| affirm | Affirm | Greenhouse | `https://boards-api.greenhouse.io/v1/boards/affirm/jobs?content=true` |
| sofi | SoFi | Greenhouse | `https://boards-api.greenhouse.io/v1/boards/sofi/jobs?content=true` |
| brex | Brex | Greenhouse | `https://boards-api.greenhouse.io/v1/boards/brex/jobs?content=true` |
| chime | Chime | Greenhouse | `https://boards-api.greenhouse.io/v1/boards/chime/jobs?content=true` |
| point72 | Point72 | Greenhouse | `https://boards-api.greenhouse.io/v1/boards/point72/jobs?content=true` |
| janestreet | Jane Street | Greenhouse | `https://boards-api.greenhouse.io/v1/boards/janestreet/jobs?content=true` |
| carta | Carta | Greenhouse | `https://boards-api.greenhouse.io/v1/boards/carta/jobs?content=true` |
| toast | Toast | Greenhouse | `https://boards-api.greenhouse.io/v1/boards/toast/jobs?content=true` |
| gusto | Gusto | Greenhouse | `https://boards-api.greenhouse.io/v1/boards/gusto/jobs?content=true` |
| betterment | Betterment | Greenhouse | `https://boards-api.greenhouse.io/v1/boards/betterment/jobs?content=true` |
| palantir | Palantir | Lever | `https://api.lever.co/v0/postings/palantir?mode=json` |
| ramp | Ramp | Ashby | `https://api.ashbyhq.com/posting-api/job-board/ramp` |
| plaid | Plaid | Ashby | `https://api.ashbyhq.com/posting-api/job-board/plaid` |

**Search terms:** no board returns more than 5,000 postings (the largest, Stripe, lists about 770),
so every board is requested in full and no search term is used. Every posting a board returns is
kept, not only the ones in my role.

**Replacing a source:** if an employer blocks the tool, set `"active": False` on its entry in
`job_watcher/sources.py` and add the replacement. The retired entry stays in the list so its old raw
files still build into the history.

## Title rule

The role is **financial analyst**. A posting is in the role (`in_role = true`) when its title, in
lower case:

1. contains the word **"analyst"** (or "analysts"), **and**
2. contains **"financial"** or **"finance"**, **and**
3. does not contain *financial crime(s), fraud, systems,* or *sourcing* (these are compliance,
IT, or procurement jobs that happen to use finance words).

Other analyst roles, such as FP&A, credit, treasury, investment banking, or data analyst, are not
part of the role unless the title also says "financial" or "finance". The Browse page's "All
postings" switch still shows every posting.

The rule is in `job_watcher/rules.py` and tested in `tests/test_rules.py`.

## Data files

**`data/history.csv`**: one row per posting, sorted by `posting_id`.

| Column | Meaning |
|---|---|
| `posting_id` | `<source>:<source_id>` |
| `source`, `source_id` | the source name and the board's own ID for the posting |
| `employer`, `title`, `location`, `department`, `posted_date`, `url` | as the board lists them; empty when a board does not provide one |
| `in_role` | `true` when the title rule matches |
| `first_run` | `true` for a posting listed in the first raw file of its source |
| `first_seen`, `last_seen` | first and latest UTC dates the source listed the posting |
| `status` | `open`, or `removed` when the source has a raw file for a day and no longer lists it |
| `removed_date` | the day it was removed; cleared if the source lists it again |

Dates are UTC dates written `YYYY-MM-DD`.

**`data/status.json`**: the latest run: `run_time` (UTC), `first_run_date`, `days_with_success`
(dates with a raw file), `open`, `new_today` (first seen in the latest run, leaving out first-run
postings), `removed_today`, and `sources` (one entry per source with `name`, `ok`, and `count`).

## Site

The site has three pages that load `data/history.csv` and `data/status.json` in the browser and do
every calculation there.

- **Today** (`index.html`): last run time, every source's status, the four counts, and the new and
  removed postings in the latest run.
- **Browse** (`browse.html`): open postings with a role / all switch (role is the default), filters
  for employer, location, and days open, a title search, a sort by first-seen date, an Apply link,
  and a star that saves a posting to a shortlist kept in the browser's local storage.
- **Market** (`market.html`): computed from `data/history.csv` alone; six findings, each with a heading, an explanation, and a chart: new
  postings per day (all and in role), removed postings per day, open postings per employer, the
  median days open, the share removed within seven days, and the top locations.

The site is installable as an app (web app manifest and service worker). Online, pages load the data
files from the network; offline, the site opens with the last data it loaded.

## Files

| File | What it does |
|---|---|
| `README.md` | This file |
| `requirements-dev.txt` | Test dependency (pytest). The pipeline itself uses only the Python standard library. |
| `.gitignore`, `.gitattributes` | Files git ignores; store text with LF line endings |
| `job_watcher/__init__.py` | Marks the pipeline package |
| `job_watcher/sources.py` | The 16 sources, how to call each ATS, and the conversion of each ATS's JSON to the common columns |
| `job_watcher/rules.py` | The title rule that sets `in_role` |
| `job_watcher/build.py` | Builds `data/history.csv` and `data/status.json` from the raw files (`python -m job_watcher.build`) |
| `job_watcher/run.py` | The daily run: fetch every source, save raw files, record results, build, update the issue (`python -m job_watcher.run`) |
| `job_watcher/issues.py` | Opens or updates the day's GitHub Issue and closes the previous one |
| `tests/test_sources.py` | Tests the conversion of each of the 16 sources, and of each ATS format (Greenhouse, Lever, Ashby), to the common columns |
| `tests/test_rules.py` | Tests the title rule |
| `tests/test_history.py` | Tests first-seen, last-seen, removed, reopen, first-run, status counts, and rebuilding from raw files |
| `tests/test_issues.py` | Tests the daily issue text and how long reports are split |
| `.github/workflows/daily.yml` | Runs the pipeline on a daily schedule (or by hand), commits the data, and runs the tests |
| `.github/workflows/tests.yml` | Runs the tests on every push and after every daily run |
| `data/raw/<date>/<source>.json.gz` | What each source returned on each day, compressed |
| `data/runs/<date>.json` | Each run's time and every source's result (ok or failed, and count) |
| `data/history.csv` | One row per posting with its full history |
| `data/status.json` | Summary of the latest run |
| `index.html` | Today page |
| `browse.html` | Browse page |
| `market.html` | Market page |
| `assets/css/style.css` | Shared fonts, colors, and nav bar style for all pages |
| `assets/js/common.js` | Shared nav bar, data loading, CSV parsing, and date math |
| `assets/vendor/chart.umd.min.js` | Chart.js 4.4.7, kept locally so charts work offline |
| `assets/icons/*.png` | App icons |
| `manifest.webmanifest` | Web app manifest that makes the site installable |
| `sw.js` | Service worker: network first, last saved copy when offline |
