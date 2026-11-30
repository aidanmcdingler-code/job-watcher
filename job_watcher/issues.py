"""Open (or update) the GitHub Issue for the day and close the previous day's issue.

Uses the gh command-line tool, which GitHub Actions provides, with GH_TOKEN set.
"""

import json
import os
import subprocess
import tempfile

LABEL = "daily-report"
MAX_LINES = 300  # keep the issue body under GitHub's size limit


def _gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def issue_body(date, rows):
    new = [r for r in rows if r["first_seen"] == date and not r["first_run"]]
    removed = [r for r in rows if r["removed_date"] == date]

    def lines(items):
        if not items:
            return ["_None._"]
        out = [f"- [{r['employer']}: {r['title']}]({r['url']})" + (" ⭐ in role" if r["in_role"] else "")
               for r in sorted(items, key=lambda r: (not r["in_role"], r["employer"], r["title"]))]
        if len(out) > MAX_LINES:
            extra = len(out) - MAX_LINES
            out = out[:MAX_LINES] + [f"- ...and {extra} more (see data/history.csv)"]
        return out

    parts = [f"Job Watcher report for {date} (UTC).", "",
             f"## New postings ({len(new)})", *lines(new), "",
             f"## Removed postings ({len(removed)})", *lines(removed)]
    return "\n".join(parts)


def update_daily_issue(date, rows):
    repo = os.environ["GITHUB_REPOSITORY"]
    subprocess.run(["gh", "label", "create", LABEL, "--repo", repo, "--color", "0E8A16",
                    "--description", "Daily Job Watcher report", "--force"], check=False)
    body = issue_body(date, rows)
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(body)
        body_file = f.name

    issues = json.loads(_gh("issue", "list", "--repo", repo, "--label", LABEL, "--state", "all",
                            "--limit", "100", "--json", "number,title,state"))
    today = [i for i in issues if i["title"] == date]
    if today:
        number = str(today[0]["number"])
        _gh("issue", "edit", number, "--repo", repo, "--body-file", body_file)
        if today[0]["state"] != "OPEN":
            _gh("issue", "reopen", number, "--repo", repo)
    else:
        url = _gh("issue", "create", "--repo", repo, "--title", date, "--label", LABEL,
                  "--body-file", body_file).strip()
        number = url.rstrip("/").split("/")[-1]

    for i in issues:
        if i["state"] == "OPEN" and i["title"] != date:
            _gh("issue", "close", str(i["number"]), "--repo", repo,
                "--comment", f"Closed by the {date} run.")
    print(f"issue #{number} updated for {date}")
